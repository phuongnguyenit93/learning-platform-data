# Choosing Rate-Limiting Keys by IP, Account, or Trusted Metadata

In the **NETWORK_PROXY_NGINX** module, Nginx typically receives requests from many clients before forwarding them to backends. When applying rate limiting, the first question is not merely how many requests per second to allow, but **which requests belong to the same entity being limited**. That entity is determined by the zone's key.

The **limit_req_zone** directive creates a shared memory area and binds a key to a processing rate. Keys can be based on IP address, account, tenant, API key ID, or a combination of identifiers. Picking the wrong key can force many legitimate users to share one quota, allow one user to create many keys to bypass limits, or let an attacker supply arbitrary values that exhaust the zone.

Nginx can limit by IP right at the proxy layer using the **$binary_remote_addr** variable. Limiting by account requires an authenticated and trustworthy identifier. A client-supplied header like **X-User-ID** is not a verified identity. If Nginx receives identity from an upstream authentication gateway, that gateway must overwrite client-supplied headers and Nginx must accept traffic only from trusted gateways.

An easily misconfigured detail is request processing order: **limit_req runs in the preaccess phase, whereas auth_request runs in the access phase**. Consequently, a variable assigned by **auth_request_set** after the auth subrequest completes is generally not ready when `limit_req` evaluates the key for that request. Do not use such a variable as an account-limit key within the same request. With the NGINX Plus JWT module as well, verify when claim variables become available in your release; do not assume claims are verified before preaccess. You can authenticate at a gateway in front of Nginx or enforce per-account quotas in the auth/application service.

This lesson focuses on **designing rate-limiting keys by IP, account, and trusted metadata**, determining real client IPs behind a reverse proxy, building composite keys, managing cardinality and shared memory, and testing behavior with Nginx. The content ties into rate limiting, reverse proxying, authentication, upstreams, logging, and API operations.

After this lesson, you can:

- Explain the role of keys in **limit_req_zone** and the leaky bucket algorithm.
- Choose **$binary_remote_addr** for IP-based limiting.
- Distinguish connection peer address from client IP restored via a trusted proxy.
- Safely configure **real_ip_header**, **set_real_ip_from**, and **real_ip_recursive**.
- Identify risks of trusting `X-Forwarded-For` or client-supplied identity headers.
- Select verified account ID, tenant ID, or API key ID as keys.
- Create composite keys to isolate tenants, accounts, virtual hosts, or API groups.
- Distinguish limits by IP, account, tenant, and IP-account pairs.
- Understand why `auth_request_set` is not a safe account key source for `limit_req` in the same request.
- Estimate cardinality, shared memory sizing, and impact of high-variance keys.
- Combine multiple limit zones, burst, dry-run, and logging.
- Build a lab with a simulated trusted gateway to test per-account and per-tenant limits.

## 1. The Rate Limit Key Decides Who Shares a Quota

Nginx rate limiting does not inherently understand users, accounts, or tenants. It receives a key string from a configuration variable and stores state for that key in a shared memory zone.

```nginx
limit_req_zone $binary_remote_addr zone=per_ip:20m rate=10r/s;
```

In this example, every request having the same IP address after real-IP processing shares the same state. A request from another IP uses a different state.

If the key is an account ID:

```nginx
limit_req_zone $trusted_account_id zone=per_account:20m rate=5r/s;
```

then requests carrying the same account ID share a quota. However, **$trusted_account_id** must come from a trustworthy source and be available when Nginx evaluates the limit key.

### 1.1. Keys Are Not Display Names

A good key is typically a stable, short identifier containing no unnecessary personal data:

- Binary IP address.
- Opaque subject ID.
- Internal tenant ID.
- API key ID, not the secret API key.
- Combination of tenant ID and subject ID.

Do not use email addresses, display names, bearer tokens, session cookies, or long query strings as keys. Those values can be sensitive, mutable, or generate excessive keys.

### 1.2. Multiple Requests with the Same Key Share State

If one account opens multiple connections or uses multiple devices, all requests sharing the same account key consume the same quota. This is usually desirable when protecting backends per account.

Conversely, if using an IP key, many users behind the same NAT can be grouped together. An office, campus, mobile network, or carrier-grade NAT can place huge numbers of users behind one public IP.

### 1.3. One Request Can Be Subject to Multiple Limits

You can simultaneously apply an aggregate IP limit, per-account limit, per-tenant limit, and per-service limit. Each zone protects a different scope. If any zone rejects the request, the request is rejected.

For example, IP limits curb edge floods; account limits prevent one account from bypassing quotas by rotating IPs; tenant limits protect a tenant's shared resources.

## 2. limit_req Mechanism and Shared Memory Zone

### 2.1. limit_req_zone

The **limit_req_zone** directive declares the memory zone and rate:

```nginx
limit_req_zone KEY zone=ZONE_NAME:SIZE rate=RATE;
```

| Component | Role |
|---|---|
| KEY | Identifier string grouping requests together |
| ZONE_NAME | Shared memory zone name |
| SIZE | Shared memory size |
| RATE | Rate per key, e.g., `10r/s` or `600r/m` |

This directive can only be placed in the **http** context. The zone is shared among worker processes of the same Nginx instance.

### 2.2. limit_req

```nginx
limit_req_zone $binary_remote_addr zone=per_ip:20m rate=10r/s;

server {
    location /api/ {
        limit_req zone=per_ip burst=20 nodelay;
        proxy_pass http://api_backend;
    }
}
```

**limit_req** uses the leaky bucket algorithm to throttle request rates. Rate sets the processing pace per key; burst permits a number of requests above the average pace in short intervals.

### 2.3. rate, burst, and nodelay

For example, `10r/s` allows an average pace of 10 requests per second per key. **burst=20** allows up to 20 requests exceeding the baseline pace to be queued/throttled.

```nginx
limit_req zone=per_ip burst=20;
```

Without `nodelay`, requests exceeding the rate can be delayed to maintain the pace. With:

```nginx
limit_req zone=per_ip burst=20 nodelay;
```

requests within the burst range are forwarded immediately instead of waiting for the leak pace. They are still counted against bucket state, so subsequent requests can be delayed or rejected until the bucket recovers.

Do not enable `nodelay` solely to lower latency. It lets the backend receive an instantaneous burst; choose burst based on actual load capacity.

### 2.4. Status Code and Logging

By default, Nginx returns 503 when a request is rejected by `limit_req`. APIs typically want to return 429:

```nginx
limit_req_status 429;
limit_req_log_level notice;
```

Clients can handle 429 with backoff. Nginx does not automatically know the exact wait duration for every situation; if `Retry-After` is needed, the application or policy gateway must supply an appropriate value.

### 2.5. Multiple Zones in the Same Location

```nginx
location /api/ {
    limit_req zone=per_ip burst=30 nodelay;
    limit_req zone=per_account burst=10;
    limit_req zone=per_tenant burst=100;
    proxy_pass http://api_backend;
}
```

Each request must satisfy all applicable limits.

### 2.6. limit_req Inheritance Rules

Parent-level **limit_req** directives are inherited only if the current level declares no `limit_req` directives at all. If a location declares one `limit_req`, do not assume it still automatically inherits other `limit_req` directives from the `server` context.

When multiple policies are needed, declare all required zones in the same context or intentionally include configs and verify with **nginx -T**.

## 3. Choosing Keys by IP

IP address is the simplest key and can be applied before user authentication.

### 3.1. Using $binary_remote_addr

```nginx
limit_req_zone $binary_remote_addr zone=per_ip:20m rate=10r/s;
```

**$binary_remote_addr** represents the client address in fixed-length binary form: 4 bytes for IPv4 and 16 bytes for IPv6. It saves key space compared to textual **$remote_addr**.

Nginx uses the current `$remote_addr` value to produce the corresponding binary variable. If the Real IP module changes the remote address based on a trusted proxy, the binary value reflects the restored address.

### 3.2. Using $remote_addr

```nginx
limit_req_zone $remote_addr zone=per_ip_text:20m rate=10r/s;
```

This is easier to read when inspecting keys, but textual keys have variable length. For large zones with many IPs, binary addresses are usually more compact.

### 3.3. Limitations of IP Keys

An IP does not always represent one user:

- Many users may share a single NAT IP.
- Mobile users may change IPs when switching networks.
- IPv6 privacy addresses may change per device/OS policy.
- Distributed botnets can send from many IPs.
- VPNs/proxies can make many users appear from a single egress IP.
- An attacker can use many distinct source IPs.

IP-based limiting fits reducing edge abuse, but does not replace account-level quotas, authentication, or anti-abuse controls.

### 3.4. IPv4, IPv6, and Virtual Hosts

**$binary_remote_addr** supports both IPv4 and IPv6. If you want to group IPv6 addresses by prefix, design explicitly and test with real IP/address normalization; do not arbitrarily truncate address strings. Grouping by prefix can lump together many legitimate users on the same network.

If the same Nginx instance serves multiple virtual hosts with independent policies, you can create a composite key:

```nginx
limit_req_zone "$server_name|$binary_remote_addr"
    zone=per_vhost_ip:30m
    rate=10r/s;
```

The same IP across two `server_name` values will have two distinct keys. If you want an IP quota shared instance-wide, use only the binary remote address.

## 4. Determining Real IP Behind a Load Balancer or Reverse Proxy

When Nginx sits behind a load balancer, **$remote_addr** defaults to the load balancer's IP. If all requests arrive from one proxy address, IP-based limiting collapses all clients into one key.

To restore client IP, configure the Real IP module and trust only known proxies.

### 4.1. X-Forwarded-For

A proxy typically sends:

```http
X-Forwarded-For: 198.51.100.24, 10.10.0.12
```

The header can contain a chain of addresses across multiple hops. However, clients can also send `X-Forwarded-For` themselves. Thus, never trust a header merely because of its name.

### 4.2. Declaring Trusted Proxies

```nginx
http {
    set_real_ip_from 10.20.0.0/16;
    set_real_ip_from 192.0.2.10;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    limit_req_zone $binary_remote_addr
        zone=per_client_ip:20m
        rate=10r/s;
}
```

The addresses above are examples. Replace them with the actual subnets/IPs of your managed load balancers or reverse proxies.

- **set_real_ip_from** specifies trusted proxy addresses or networks.
- **real_ip_header** selects the header containing the address to restore.
- **real_ip_recursive on** finds the last client address in the chain not belonging to trusted proxies.

The Real IP module might not be compiled into every binary. Check your package/build before using it.

### 4.3. Why Must set_real_ip_from Be Restricted?

Do not arbitrarily configure trusting every source. If any client can supply `X-Forwarded-For` and Nginx trusts that header, an attacker can change the IP key on every request to bypass limits.

Trust only the IPs/subnets of proxies that genuinely control the header.

### 4.4. Upstream Proxies Must Sanitize Headers

Load balancers should strip client-supplied `X-Forwarded-For` or normalize the chain by a clear rule before appending the real connection address. If the proxy passes through spoofable client data untouched, Nginx cannot deduce the real address merely by reading the header.

Network restrictions also matter: the Nginx origin should accept traffic only from trusted proxies if the architecture requires proxies to be the sole entry point.

### 4.5. $realip_remote_addr

After the Real IP module updates **$remote_addr**, the **$realip_remote_addr** variable preserves the original peer address that connected to Nginx. You can log both:

```nginx
log_format client_ip
    'client="$remote_addr" '
    'peer="$realip_remote_addr" '
    'request="$request" '
    'status=$status';
```

If the remote address and peer address are identical, the request may have arrived directly or proxy rules were not applied. If they differ, verify the trusted proxy chain and headers.

### 4.6. X-Real-IP and PROXY Protocol

Some load balancers send `X-Real-IP` or PROXY protocol instead of `X-Forwarded-For`. Use the matching **real_ip_header** and configure the listener accordingly. With PROXY protocol, the listener must enable `proxy_protocol` and the Real IP module must read from the matching source. Do not mix header/protocol settings without checking the actual upstream setup.

## 5. Choosing Keys by Account

Account-level limits protect backends per authenticated principal, regardless of whether the user changes IPs or uses multiple devices.

### 5.1. Account Identifiers Should Be Stable

Use a stable internal ID such as a subject ID or account ID verified by the auth system. Avoid using:

- Emails, which can change.
- Usernames, which can change or collide across tenants.
- Display names.
- Raw bearer tokens.
- Session cookies.
- JWT `jti` if you want limits across multiple tokens for the same account.

When tokens are refreshed or rotated, the account ID remains unchanged so the quota continues applying to the same principal.

### 5.2. Do Not Trust Client-Supplied Headers

The following example is unsafe if Nginx accepts traffic directly from the Internet:

```nginx
limit_req_zone $http_x_user_id zone=per_user:20m rate=5r/s;
```

A client can send `X-User-ID: alice`, then send `X-User-ID: bob` or a random string on the next request. Because the attacker picks the key, they can bypass quotas or inflate key counts.

Headers may be used as account keys only when generated/overwritten by a trusted component after authentication and inbound access to Nginx is properly restricted.

### 5.3. Trusted Identity Gateway

```mermaid
flowchart LR
    C[Client] --> G[Trusted authentication gateway]
    G -->|Verify token and policy| G
    G -->|Overwrite verified tenant and subject headers| N[Nginx rate limiter]
    N -->|Apply IP and account zones| B[API backend]
    N -->|Reject 429| C
```

The gateway verifies tokens before forwarding requests. It strips client-supplied identity headers and sets verified values itself. Nginx accepts traffic only from the gateway—for instance via a private network, firewall, or mTLS.

### 5.4. Account Key Example from a Trusted Gateway

Suppose the gateway sends:

```http
X-Edge-Tenant: tenant-a
X-Edge-Subject: user-42
```

Nginx can construct a composite key:

```nginx
map "$http_x_edge_tenant:$http_x_edge_subject" $account_limit_key {
    default "";
    ~^([A-Za-z0-9_-]+):([A-Za-z0-9_-]+)$ "$1:$2";
}

limit_req_zone $account_limit_key
    zone=per_account:20m
    rate=5r/s;
```

The `map` only accepts IDs matching the defined alphabet. Empty or invalid headers yield an empty key and are not counted by the account zone. This is safe only when Nginx receives requests exclusively from the authenticated gateway; if clients can call Nginx directly and send headers themselves, the account limit can be bypassed.

### 5.5. Why Include tenant + subject?

A subject may only be unique within one issuer or tenant. If two tenants both have user ID `42` and the key is just `42`, they unintentionally share a quota.

```text
tenant-a:user-42
tenant-b:user-42
```

Use controlled delimiters and alphabets to avoid ambiguity when concatenating strings.

### 5.6. API Keys

If an API uses API keys, limit by the verified **API key ID** or the customer/account owning the key. Do not use the raw secret key as a zone key. Secrets can leak via configs/logs/debugging and are often rotated; IDs are more stable.

The API gateway must verify the key before assigning identity. A client-supplied header containing a key ID is likewise untrustworthy unless verified.

## 6. Phase Boundary: auth_request_set and limit_req

This is a critical detail when combining authentication with rate limiting inside the same Nginx request.

### 6.1. Relevant Phase Order

Nginx processes requests through phases. For two commonly used modules:

- **limit_req** checks limits during the `preaccess` phase.
- **auth_request** invokes the auth subrequest during the `access` phase.
- **auth_request_set** assigns variables from the subrequest result after the auth request completes.

Because `preaccess` runs before `access`, variables assigned by `auth_request_set` in the `access` phase generally do not yet have values when `limit_req` evaluates the zone key.

### 6.2. Error-Prone Example

```nginx
http {
    limit_req_zone $auth_user zone=per_account:20m rate=5r/s;

    server {
        location /api/ {
            auth_request /_auth;
            auth_request_set $auth_user $upstream_http_x_auth_user;

            limit_req zone=per_account burst=10;
            proxy_pass http://api_backend;
        }
    }
}
```

Do not rely on this configuration to enforce limits per authenticated user. `limit_req` may evaluate the key before `$auth_user` is assigned; an empty key will not be counted. Consequently, the account limit fails to work as intended.

### 6.3. Safe Approaches

1. **Authenticate at a gateway in front of Nginx.** The gateway verifies the JWT, overwrites tenant/account headers, and forwards the request to Nginx over a trusted network. By the time the request enters Nginx, identity is already available before `preaccess`.
2. **Place account quotas in the auth service or application.** After authentication, the service uses the account ID and a shared store like Redis/database to track quotas.
3. **Use a gateway/API management layer that supports authenticated identity rate limiting.** Explicitly verify the phase and behavior of the product/version.

You can still apply IP rate limiting in Nginx before authentication to curb floods and protect the auth service.

### 6.4. NGINX Plus JWT Variables

The NGINX Plus JWT module may expose claim variables depending on release. However, do not assume claim variables are verified and ready before `preaccess`. Check module documentation, phase behavior, and test on the exact release. If ordering cannot be proven, enforce account quotas at an authenticated layer in front of Nginx or in the application.

### 6.5. Never Use Decoded Payloads as Identity

Do not Base64URL-decode a JWT payload yourself and use `sub` as a rate key before verifying the signature. Attackers can forge token payloads with arbitrary `sub` values. Keying on unverified data can allow limit evasion or fill up zones.

## 7. Composite Keys and Limit Scopes

### 7.1. IP + Virtual Host

```nginx
limit_req_zone "$server_name|$binary_remote_addr"
    zone=ip_per_vhost:30m
    rate=10r/s;
```

The same IP across two virtual hosts uses two distinct states.

### 7.2. Tenant + Account

```nginx
map "$http_x_edge_tenant:$http_x_edge_subject" $tenant_account_key {
    default "";
    ~^([A-Za-z0-9_-]+):([A-Za-z0-9_-]+)$ "$1:$2";
}

limit_req_zone $tenant_account_key
    zone=tenant_account:30m
    rate=5r/s;
```

Used when quota policy applies per account within a tenant.

### 7.3. Tenant Only

```nginx
map $http_x_edge_tenant $tenant_key {
    default "";
    ~^[A-Za-z0-9_-]+$ $http_x_edge_tenant;
}

limit_req_zone $tenant_key
    zone=per_tenant:20m
    rate=100r/s;
```

Tenant limits protect shared resources of a large customer. Separate account-level limits remain necessary so one account cannot consume the entire tenant quota.

### 7.4. One Composite Key Does Not Replace Multiple Zones

If you create a `tenant+account` key, each pair gets its own quota. It does not automatically cap total tenant traffic. A tenant can create many accounts and push total traffic past intended bounds.

To limit both tenant and account, create two separate zones and apply both:

```nginx
limit_req_zone $tenant_key
    zone=per_tenant:20m
    rate=100r/s;

limit_req_zone $tenant_account_key
    zone=per_account:30m
    rate=5r/s;

location /api/ {
    limit_req zone=per_tenant burst=200 nodelay;
    limit_req zone=per_account burst=10 nodelay;
    proxy_pass http://api_backend;
}
```

### 7.5. Route Class Instead of Full URI

If you want different policies per endpoint group, use a route-class variable with a finite set of values. Do not include full URIs or query strings in keys when URIs contain random IDs.

```nginx
map $uri $route_class {
    default "general";
    ~^/api/login "login";
    ~^/api/search "search";
    ~^/api/export "export";
}
```

You can combine route class with an account key if policy truly requires it. Each route class creates a new key per account, increasing state count.

## 8. Keys You Should Not Use

| Key | Risk |
|---|---|
| Raw `X-Forwarded-For` from the Internet | Clients can alter it to evade limits |
| Client-supplied `X-User-ID` | Spoofs account identity |
| Raw `Authorization`/JWT | Every token can create a new key; stores credentials in shared memory |
| Session cookie | Sensitive, changes per session, inflates cardinality |
| Query string | May contain tokens, search terms, or random IDs |
| Full request URI | Many keys per resource ID and query |
| `User-Agent` | Client-modifiable, does not identify users |
| `Referer` | May be missing or forged |
| `$request_id` | Every request is a different key, disabling rate limiting |
| `$connection` | Changes per connection; not a stable principal |

### 8.1. Raw Tokens Are Not Account IDs

If you use the entire bearer token as the key, each token refresh/rotation creates a new key. One user can hold multiple concurrent tokens and receive multiple quotas. Moreover, the zone holds credential values in memory.

Use a verified subject/account ID or let the auth/application service manage quotas.

### 8.2. Client-Supplied Headers Do Not Become Trusted Automatically

Naming a header `X-Verified-User` does not make it trustworthy. Trust it only when a gateway genuinely verifies, overwrites the header, and Nginx is protected by a network boundary.

### 8.3. Excessively High-Cardinality Keys

If a key can take millions of random values, an attacker can continuously create new states. The shared zone consumes memory and may suffer eviction or fail to allocate new states.

Constrain the alphabet, length, and key generation source. Use `map` to restrict the value set where appropriate, while rejecting or handling requests missing identity according to policy.

## 9. Shared Memory, Cardinality, and Sizing

### 9.1. Zones Are Shared Across Workers

```nginx
limit_req_zone $binary_remote_addr
    zone=per_ip:20m
    rate=10r/s;
```

The `per_ip` zone is shared among worker processes within the same Nginx instance. With 8 workers, you do not get 8 independent 20 MB zones.

### 9.2. Memory per Key

Nginx stores state for each key. Actual size depends on architecture and metadata; Nginx documentation describes state size as roughly 64 bytes on 32-bit systems and 128 bytes on 64-bit systems, excluding total memory-structure overhead.

Do not treat this number as an exact calculation. Use it for initial estimation, then measure under your version and real load.

### 9.3. Estimating Cardinality

Questions to answer:

- How many keys are active concurrently?
- At what rate do new keys appear?
- How long does a key persist after the last request?
- Can an attacker generate random keys?
- Is the zone shared across multiple routes?
- Are there multiple independent Nginx nodes?

An IP zone may hold hundreds of thousands of active IPs; an account zone may hold millions of accounts. Size according to real cardinality and overhead, not just rate.

### 9.4. Zone Exhaustion

When a zone runs low on memory, Nginx may evict least recently used states to free space. If a state still cannot be allocated, requests may fail with errors. High-cardinality key designs can make rate limiting unstable even with reasonable rate/burst values.

Monitor error logs and unusual rejection counts. Do not solve this by growing the zone indefinitely if the root cause is an attacker-controlled key.

### 9.5. Zones Are Not Shared Across Multiple Machines

Shared memory is shared only within one Nginx instance on one machine/process group. With three independent Nginx nodes, each node has its own zone. One account can receive a separate allowance on each node.

If you need a global quota across nodes/regions, use an API gateway with distributed rate limiting or an application/auth service with a distributed store. Never assume identical zone names across machines share one store.

## 10. Applying IP and Account Limits Together

The illustrative production configuration assumes requests already passed through a trusted authentication gateway. The gateway overwrites identity headers and Nginx accepts traffic only from the gateway subnet.

```nginx
http {
    set_real_ip_from 10.20.0.0/16;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    map "$http_x_edge_tenant:$http_x_edge_subject" $account_limit_key {
        default "";
        ~^([A-Za-z0-9_-]+):([A-Za-z0-9_-]+)$ "$1:$2";
    }

    limit_req_zone $binary_remote_addr
        zone=per_client_ip:30m
        rate=20r/s;

    limit_req_zone $account_limit_key
        zone=per_account:30m
        rate=5r/s;

    limit_req_zone $http_x_edge_tenant
        zone=per_tenant:20m
        rate=100r/s;

    limit_req_status 429;
    limit_req_log_level notice;

    upstream api_backend {
        server 10.30.0.11:8080;
        server 10.30.0.12:8080;
    }

    server {
        listen 443 ssl;
        server_name api.example.test;

        ssl_certificate /etc/nginx/tls/api/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/api/privkey.pem;

        location /api/ {
            limit_req zone=per_client_ip burst=40 nodelay;
            limit_req zone=per_tenant burst=200 nodelay;
            limit_req zone=per_account burst=10 nodelay;

            proxy_set_header Host $host;
            proxy_set_header X-Authenticated-Tenant $http_x_edge_tenant;
            proxy_set_header X-Authenticated-Subject $http_x_edge_subject;
            proxy_set_header Authorization "";

            proxy_pass http://api_backend;
        }
    }
}
```

Configuration is illustrative only. In production, firewalls/security groups must restrict inbound sources to Nginx, or mTLS must be used between gateway and Nginx. If Nginx can receive direct requests from clients, `X-Edge` headers are untrusted and account/tenant zones can be spoofed.

### 10.1. Why Still Keep an IP Zone?

The IP zone protects prior to authentication and caps one source from generating excessive requests. The account zone protects principals after gateway verification. Both layers solve distinct problems.

### 10.2. Why Have a Tenant Zone?

One tenant can have many accounts. A per-account limit does not stop a tenant's aggregate traffic from exceeding its quota. The tenant zone enforces an aggregate ceiling, while the account zone maintains fairness among users within the tenant.

### 10.3. Backends Trust Identity Only from Gateways

Nginx should overwrite identity headers sent to the backend. Backends must accept traffic only from Nginx or trusted gateways. If clients can call the backend directly and inject `X-Authenticated-Subject`, proxy rate limiting and authorization can be bypassed.

## 11. Dry-Run, Logging, and Observability

### 11.1. Dry-Run

```nginx
limit_req_dry_run on;
```

In dry-run, Nginx records requests exceeding limits without actually rejecting them under that zone. This is useful when evaluating rate/burst on real traffic before enabling enforcement. Check your Nginx version for support of this directive.

### 11.2. limit_req Status

The **$limit_req_status** variable can record processing status, including:

| Status | Meaning |
|---|---|
| `PASSED` | Request passed within limits |
| `DELAYED` | Request was delayed |
| `REJECTED` | Request was rejected |
| `DELAYED_DRY_RUN` | Would have been delayed, running in dry-run |
| `REJECTED_DRY_RUN` | Would have been rejected, running in dry-run |

This variable was added in newer Nginx versions; verify your release before adding it to log formats.

### 11.3. Keep Credentials Out of Logs

```nginx
log_format rate_limit
    'time="$time_iso8601" '
    'client="$remote_addr" '
    'peer="$realip_remote_addr" '
    'host="$server_name" '
    'request="$request" '
    'status=$status '
    'limit="$limit_req_status" '
    'request_time=$request_time';

access_log /var/log/nginx/rate-limit.log rate_limit;
```

Do not log `Authorization`, cookies, raw JWTs, API secrets, or full identity headers. If account-level throttling analysis is needed, use request IDs, protected pseudonymous tenant/account IDs, or aggregated metrics.

### 11.4. Metrics

Track total requests, 2xx/4xx/5xx rates, 429/503 counts caused by rate limiting, delayed/rejected counts, backend/auth gateway latency, shared zone pressure, ratio of requests missing trusted account identity, and throttling breakdown by tenant/route group.

Do not use account ID as an unbounded-cardinality metrics label. Metric labels with millions of accounts can overwhelm monitoring systems.

## 12. Bursts and Fairness Across Client Groups

### 12.1. Burst Is Not a Daily/Monthly Quota

Rate limits throttle requests over short time windows. They do not replace quotas like 10,000 requests/day or monthly billing quotas. Long-term quotas normally require an application/gateway and persistent storage.

### 12.2. Burst Too Low

If burst is too low, legitimate users opening parallel requests can hit 429, especially web pages loading multiple API calls simultaneously.

### 12.3. Burst Too High

If burst is too high, backends can receive a heavy wave of requests. `nodelay` lets requests in the burst pass right away; check backend concurrency and connection pools.

### 12.4. Account and IP Have Different Scales

For example:

- IP: 30 requests/second to curb floods from one source.
- Account: 5 requests/second to protect workload per principal.
- Tenant: 100 requests/second to protect total tenant resources.

Numbers are illustrative only. Read, write, search, export, and login APIs have vastly different costs; you may need route classes with separate rates/bursts.

### 12.5. Login and Password Reset

Login, OTP, and password reset endpoints often require dedicated limits by IP and by normalized account identifier. For unauthenticated accounts, client-entered account identifiers may be used in application-level anti-abuse logic but should not be treated as authenticated identity. Prevent enumeration and avoid letting attackers lock out others' accounts by intentionally exhausting quotas.

## 13. Multiple Nginx Nodes and Distributed Quotas

### 13.1. Each Node Has Its Own State

Suppose an account has a `5r/s` rate and a load balancer distributes requests evenly across two Nginx nodes. Each node has an independent shared zone; total throughput can exceed `5r/s` when requests are split evenly.

### 13.2. Sticky Routing Does Not Guarantee Global Quotas

Sticky sessions can keep a client's requests hitting the same node most of the time, yet failover, rebalancing, or multiple devices still scatter traffic. Do not treat sticky routing as a distributed rate limiter.

### 13.3. When Is a Distributed Store Needed?

Use a gateway/application with a shared store when you need global per-account quotas across Nginx nodes, cross-region tenant quotas, daily/monthly limits, atomic accounting for billing, or immediate quota revocation across nodes.

Redis or a database can back quota logic, but you must design atomic operations, expiry, failure modes, and latency. Avoid calling a remote store on every request without measuring impact.

### 13.4. Fail-Open or Fail-Closed When the Quota Store Fails?

Policy depends on risk:

- For resource protection against abuse, fail-open preserves availability but opens the door to floods during store outages.
- For billing quotas or regulatory limits, fail-open can permit over-quota usage.
- For account authorization, auth failures must fail-closed; rate limits do not replace auth.

Make an explicit decision per policy type and set alerts. Never use one blanket fallback across every limit type.

## 14. Lab: Account and Tenant Limits from a Trusted Gateway

The lab simulates an authentication gateway sitting in front of Nginx. The gateway accepts a few static lab-only tokens, maps them to tenant/subject, and overwrites identity headers before calling Nginx. Nginx uses the gateway-generated headers as keys.

The lab demonstrates trust boundaries and key design. Static tokens are not a JWT verifier, not an identity provider, and not for production use.

**Objectives:**

- Requests without valid tokens are rejected by the gateway.
- Alice's account exceeding burst receives 429 from Nginx.
- Bob has a separate key and therefore an independent quota.
- Two different tokens for Alice in the same tenant share the same account key.
- Alice in a different tenant has a separate key.
- Clients cannot spoof `X-Edge-Subject` to switch accounts.
- The backend receives gateway-provided identity, not the bearer token.

**Requirements:** Linux lab with Nginx including `limit_req` module, Python 3, and `curl`. Uses loopback: gateway `19000`, Nginx `18080`, backend `19002`. Lab files reside in `/tmp/nginx-rate-key-lab`.

### 14.1. Create Directory

```bash
mkdir -p /tmp/nginx-rate-key-lab/logs
```

### 14.2. Create Simulated Gateway and Backend

Save `/tmp/nginx-rate-key-lab/services.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from http.client import HTTPConnection
import json
import threading

# Lab token fixtures, not JWTs.
TOKENS = {
    "alice-token": ("tenant-a", "alice"),
    "alice-token-rotated": ("tenant-a", "alice"),
    "bob-token": ("tenant-a", "bob"),
    "alice-tenant-b-token": ("tenant-b", "alice"),
}

class GatewayHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        authorization = self.headers.get("Authorization", "")
        if not authorization.startswith("Bearer "):
            self.deny()
            return

        token = authorization[len("Bearer "):].strip()
        identity = TOKENS.get(token)
        if identity is None:
            self.deny()
            return

        tenant, subject = identity

        # Do not forward client-supplied X-Edge-* headers.
        headers = {
            "Host": "rate-limit-lab.local",
            "X-Edge-Tenant": tenant,
            "X-Edge-Subject": subject,
            "X-Forwarded-For": self.client_address[0],
        }

        conn = HTTPConnection("127.0.0.1", 18080, timeout=5)
        try:
            conn.request("GET", self.path, headers=headers)
            response = conn.getresponse()
            body = response.read()

            self.send_response(response.status)
            for name, value in response.getheaders():
                if name.lower() not in (
                    "connection", "transfer-encoding", "content-length",
                    "date", "server"
                ):
                    self.send_header(name, value)

            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except Exception:
            self.send_error(502)
        finally:
            conn.close()

    def deny(self):
        body = json.dumps({"error": "invalid_token"}).encode("utf-8")
        self.send_response(401)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print("gateway:", self.command, urlsplit(self.path).path,
              "request", flush=True)

class ApiHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        tenant = self.headers.get("X-Authenticated-Tenant", "")
        subject = self.headers.get("X-Authenticated-Subject", "")
        forwarded_token = "yes" if self.headers.get("Authorization") else "no"

        body = (
            "RATE LIMIT BACKEND\n"
            f"tenant={tenant}\n"
            f"subject={subject}\n"
            f"authorization_forwarded={forwarded_token}\n"
        ).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print("api-backend:", self.command, self.path, flush=True)

def serve(server):
    server.serve_forever()

gateway = ThreadingHTTPServer(("127.0.0.1", 19000), GatewayHandler)
backend = ThreadingHTTPServer(("127.0.0.1", 19002), ApiHandler)

threading.Thread(target=serve, args=(gateway,), daemon=True).start()
print("Trusted lab gateway: 127.0.0.1:19000", flush=True)
print("API backend: 127.0.0.1:19002", flush=True)
backend.serve_forever()
```

The gateway accepts only declared fixture tokens. It does not forward client-supplied identity headers; it regenerates `X-Edge-Tenant` and `X-Edge-Subject` from the mapping table. In the lab, all clients go through the loopback gateway.

### 14.3. Start Gateway and Backend

Open a dedicated terminal:

```bash
python3 /tmp/nginx-rate-key-lab/services.py
```

Keep the terminal open to observe logs. Both gateway and backend bind only to loopback.

### 14.4. Configure Nginx

Save `/tmp/nginx-rate-key-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-rate-key-lab/nginx.pid;
error_log /tmp/nginx-rate-key-lab/logs/error.log notice;

events {
    worker_connections 512;
}

http {
    map "$http_x_edge_tenant:$http_x_edge_subject" $account_limit_key {
        default "";
        ~^([A-Za-z0-9_-]+):([A-Za-z0-9_-]+)$ "$1:$2";
    }

    limit_req_zone $binary_remote_addr
        zone=lab_per_ip:10m
        rate=100r/s;

    limit_req_zone $account_limit_key
        zone=lab_per_account:10m
        rate=2r/s;

    limit_req_zone $http_x_edge_tenant
        zone=lab_per_tenant:10m
        rate=20r/s;

    limit_req_status 429;

    log_format rate_lab
        'client="$remote_addr" '
        'request="$request" '
        'status=$status '
        'limit="$limit_req_status" '
        'account_key="$account_limit_key"';

    access_log /tmp/nginx-rate-key-lab/logs/access.log rate_lab;

    upstream rate_backend {
        server 127.0.0.1:19002;
    }

    server {
        listen 127.0.0.1:18080;
        server_name rate-limit-lab.local;

        location /api/ {
            limit_req zone=lab_per_ip burst=100 nodelay;
            limit_req zone=lab_per_tenant burst=20 nodelay;
            limit_req zone=lab_per_account burst=1 nodelay;

            proxy_set_header Host $host;
            proxy_set_header X-Authenticated-Tenant $http_x_edge_tenant;
            proxy_set_header X-Authenticated-Subject $http_x_edge_subject;
            proxy_set_header Authorization "";

            proxy_pass http://rate_backend;
        }
    }
}
```

Nginx binds only `127.0.0.1:18080`; the gateway is the entry point for clients in the lab. The account key combines tenant and subject. The IP zone is set high so account tests are not dominated by the IP zone.

### 14.5. Test and Start Nginx

```bash
nginx -t \
  -c /tmp/nginx-rate-key-lab/nginx.conf \
  -p /tmp/nginx-rate-key-lab/
```

If valid:

```bash
nginx \
  -c /tmp/nginx-rate-key-lab/nginx.conf \
  -p /tmp/nginx-rate-key-lab/
```

Use this exact config/prefix when starting/reloading/stopping. Do not affect production Nginx.

### 14.6. Invalid Token

```bash
curl -i http://127.0.0.1:19000/api/ping
```

Expected: gateway returns 401. Nginx and the API backend receive no request.

### 14.7. Valid Alice Request

```bash
curl -i \
  -H 'Authorization: Bearer alice-token' \
  http://127.0.0.1:19000/api/ping
```

Expected 200; backend prints:

```text
tenant=tenant-a
subject=alice
authorization_forwarded=no
```

This shows the gateway creates identity headers and Nginx strips the bearer token before forwarding to the backend.

### 14.8. Send Burst for Alice

```bash
for i in 1 2 3 4; do
  curl -sS -o /dev/null -w '%{http_code}\n' \
    -H 'Authorization: Bearer alice-token' \
    http://127.0.0.1:19000/api/ping
done
```

With account rate `2r/s`, burst `1`, and `nodelay`, the first request can pass immediately, one over-pace request can be accepted in burst; remaining excess requests can receive 429. Results depend on timing between calls and execution duration.

Repeat after waiting for the bucket to recover. Do not put `sleep` between individual requests if your goal is to generate a burst.

### 14.9. Bob Has a Separate Quota

```bash
curl -i \
  -H 'Authorization: Bearer bob-token' \
  http://127.0.0.1:19000/api/ping
```

Bob has key `tenant-a:bob` so he does not share an account bucket with Alice. As long as the tenant zone has not exceeded its limit, Bob can still be allowed even when Alice just hit the account limit.

### 14.10. Rotated Alice Token Still Uses the Same Key

```bash
curl -i \
  -H 'Authorization: Bearer alice-token-rotated' \
  http://127.0.0.1:19000/api/ping
```

The fixture token differs yet maps to `tenant-a/alice`. It shares the same account key as `alice-token`. This is why you should limit by stable account ID rather than raw token.

### 14.11. Same Subject in Another Tenant

```bash
curl -i \
  -H 'Authorization: Bearer alice-tenant-b-token' \
  http://127.0.0.1:19000/api/ping
```

This token maps to `tenant-b/alice`, producing a different key from `tenant-a/alice`. The two tenants do not share an account bucket.

### 14.12. Attempting Identity Header Spoofing

```bash
curl -i \
  -H 'Authorization: Bearer alice-token' \
  -H 'X-Edge-Tenant: tenant-b' \
  -H 'X-Edge-Subject: admin' \
  http://127.0.0.1:19000/api/ping
```

Expected: backend still receives `tenant-a/alice`. The gateway does not forward client-supplied identity headers and instead resets them according to the fixture token.

### 14.13. Read Access Log

```bash
tail -n 30 /tmp/nginx-rate-key-lab/logs/access.log
```

Cross-check HTTP statuses and limit statuses. If your version supports it, `PASSED`/`REJECTED` may appear. Do not log tokens.

### 14.14. Stop Lab

```bash
nginx -s quit \
  -c /tmp/nginx-rate-key-lab/nginx.conf \
  -p /tmp/nginx-rate-key-lab/
```

Stop the Python gateway/backend in the lab terminal. Confirm processes have stopped before removing the directory. Do not run the default stop command against production Nginx.

## 15. Troubleshooting and Remediation

| Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| All clients limited as one user | Nginx sees the load balancer's IP | Real IP module, headers, trusted proxy list |
| Clients change XFF to bypass limits | Trusting `X-Forwarded-For` from untrusted sources | `set_real_ip_from`, firewall, header sanitization |
| Account limit does not work | Empty key or missing identity header | Log sanitized key, inspect gateway |
| All accounts share one bucket | Key contains only tenant or wrong account variable | Composite `tenant+subject` |
| One user gets multiple quotas | Using raw token/session instead of stable subject | Switch to verified account ID |
| Clients change `X-User-ID` to evade limit | Using client-sent header as key | Use only gateway-overwritten identity |
| Zone fills rapidly | High key cardinality or attacker creates arbitrary keys | Remove query/token/random headers, restrict alphabet |
| 429 despite normal traffic | Rate/burst too low or NAT groups many users | Adjust policy, combine with account key |
| Backend receives huge bursts | High burst with `nodelay` | Measure concurrency, lower burst or drop `nodelay` |
| One Nginx node limits while another lets traffic pass | Shared zones are not shared across hosts | Distributed quota in gateway/application |
| `auth_request_set` account key is empty | `limit_req` runs before `auth_request` | Pre-auth gateway or application quota |
| Nginx returns 503 instead of 429 | `limit_req_status` not set | Configure API-appropriate status code |
| Nginx reports unknown directive `real_ip_header` | Real IP module missing | Inspect build/package |
| Nginx fails to load dynamic module | Module incompatible with binary | Package, ABI, path, and version |
| Log lacks limit status | Version lacks variable or `log_format` omits it | Check version and `log_format` |
| Account key has unexpected characters | Identity header not normalized | Allowlist format/length, gateway validation |
| Large tenant impacts other accounts | Tenant zone too low or burst unreasonable | Allocate quotas per tenant and account |

### 15.1. Inspecting IP and Peer

Log simultaneously:

- **$remote_addr:** address Nginx uses as client after real-IP processing.
- **$realip_remote_addr:** original peer that connected to Nginx.

If all requests show the same remote address, verify the proxy chain and trusted IPs. Do not rush to switch to raw XFF.

### 15.2. Inspecting Empty Keys

In Nginx, empty keys are not counted in the zone. If an account map returns an empty string due to a missing header or unmatched regex, the account limiter bypasses the request.

Log keys only in test environments with pseudonymous IDs; avoid logging PII or secrets. Check whether the gateway always sets both tenant and subject.

### 15.3. Checking Phase Ordering

If an account key relies on `auth_request_set`, review phases. Putting `limit_req` in the same location does not make `auth_request` run earlier than `preaccess`. Move account quotas to a gateway/application or ensure identity exists from a trusted upstream before Nginx receives the request.

### 15.4. Verifying Effective Configuration

```bash
nginx -T
nginx -t
```

Confirm zones are in the `http` context, keys use the right variables, all required `limit_req` directives apply together, `map` has a `default` and valid conditions, the Real IP module trusts only exact proxies, locations are not unexpectedly overridden, and status/log formats match your version.

Never reload if `nginx -t` fails.

## 16. Practice Exercises with Answers

### Exercise 1. IP Key

Why does Nginx typically use `$binary_remote_addr` instead of `$remote_addr`?

**Answer:** Binary addresses have fixed length and are more compact than textual strings, reducing key storage overhead in shared memory.

### Exercise 2. NAT

An office of 200 employees shares one public IP. If limited to `10r/s` by IP, what happens?

**Answer:** All employees share one bucket. This can cause unintended throttling; combine with account-level limits from a trusted identity.

### Exercise 3. X-Forwarded-For

Should `X-Forwarded-For` be trusted from any client?

**Answer:** No. Trust the header only from proxies declared with `set_real_ip_from`, and proxies must sanitize/overwrite inbound headers.

### Exercise 4. Real IP

What is the role of `real_ip_recursive on`?

**Answer:** When processing an address chain from trusted proxies, Nginx locates the last address not belonging to trusted proxies according to Real IP module rules.

### Exercise 5. Account Key

Should you use email or a stable account ID?

**Answer:** A stable opaque account ID. Emails can change and are unnecessary personal data in keys.

### Exercise 6. Token Rotation

One user has two valid JWTs with the same subject. What problem arises from using raw JWTs as keys?

**Answer:** Two tokens create two separate buckets, letting the user obtain multiple quotas. Use the verified subject/account ID.

### Exercise 7. Tenant Isolation

Two tenants both have subject ID `42`. Is a key containing only subject suitable?

**Answer:** No, if quotas must be isolated per tenant. Use `tenant ID + subject ID`.

### Exercise 8. Client Spoofing

A client sends `X-User-ID: admin`. Can Nginx directly use this header as the key?

**Answer:** No. Headers must be verified and overwritten by an auth gateway; clients must not choose their own identity.

### Exercise 9. auth_request_set

Why should a variable assigned by `auth_request_set` not be used as a `limit_req` key in the same request?

**Answer:** `limit_req` runs in `preaccess`, while `auth_request` runs in `access`. Variables from `auth_request_set` are usually assigned only after `limit_req` has already evaluated the key.

### Exercise 10. JWT Payload

Can you decode a JWT payload and use the `sub` claim as a rate key before verifying the signature?

**Answer:** No. An attacker can craft an arbitrary `sub` payload. Use only verified identities ready before the `limit_req` phase.

### Exercise 11. Empty Key

A `map` returns an empty string for the account key. What happens?

**Answer:** The request is not counted in that zone. Determine whether this is a request without valid account identity or a gateway error.

### Exercise 12. Multiple Zones

Can per-IP and per-account limits be applied together?

**Answer:** Yes. Declare separate `limit_req_zone` zones and apply multiple `limit_req` directives in the location; requests must satisfy all of them.

### Exercise 13. Tenant Quota

Does a per-account limit replace a per-tenant limit?

**Answer:** No. One tenant can have multiple accounts; a separate tenant zone is needed to cap total tenant traffic.

### Exercise 14. Burst and nodelay

Does `nodelay` mean requests exceeding the rate are not counted?

**Answer:** No. Requests within burst are forwarded immediately yet still increase bucket state, affecting subsequent requests.

### Exercise 15. 429 and 503

What status does Nginx return by default when `limit_req` rejects? How do you return 429?

**Answer:** Default is 503. Configure `limit_req_status 429`.

### Exercise 16. High-Key-Count Zones

What is the risk of using a full request URI with random query strings as the key?

**Answer:** Cardinality spikes quickly; each request can create a new key, putting memory pressure on the zone and breaking rate limiting.

### Exercise 17. Multiple Nginx Nodes

Does a `20m` zone with the same name on three machines share state?

**Answer:** No. Shared memory is shared only within the same Nginx instance. Global quotas require a distributed store or gateway/application service.

### Exercise 18. Dry-Run

When `limit_req_dry_run on` is enabled, how are requests exceeding the rate handled?

**Answer:** Nginx records the over-limit state without actually rejecting under that policy. Used to measure before enforcing.

## 17. Key Design and Deployment Checklist

### Identifying the Limited Entity

- [ ] Determined whether limits are needed by IP, account, tenant, or multiple dimensions.
- [ ] Distinguished short-term rate limits from long-term quotas.
- [ ] Evaluated NAT, VPN, mobile IP, and IPv6.
- [ ] Determined whether limits apply before or after authentication.
- [ ] Chose a stable account ID instead of email/token/session.

### Key Trustworthiness

- [ ] Client IP behind reverse proxies is restored from trusted proxies.
- [ ] `set_real_ip_from` contains only real proxies.
- [ ] Load balancers sanitize `X-Forwarded-For`.
- [ ] Client-supplied identity headers are never trusted.
- [ ] Gateway overwrites tenant/account headers after authentication.
- [ ] Nginx origin accepts traffic only from the gateway or authenticates the gateway via mTLS.
- [ ] Unverified or phase-unready JWT claims are not used.
- [ ] `auth_request_set` is not misused as a `limit_req` key in the wrong phase.

### Zone and Key Design

- [ ] IP keys prefer `$binary_remote_addr`.
- [ ] Account keys are verified opaque stable IDs.
- [ ] Multi-tenant keys concatenate tenant and subject when needed.
- [ ] API key limits use key ID, not raw secrets.
- [ ] Key alphabet/length is controlled.
- [ ] Empty keys are handled intentionally.
- [ ] Full URIs, queries, `User-Agent`, raw tokens, or request IDs are not used as keys.
- [ ] Separate zones protect accounts, tenants, and IPs with clear goals.

### Memory and Distribution

- [ ] Zone size is estimated from concurrent key counts.
- [ ] Memory overhead is evaluated per architecture/version.
- [ ] Cardinality and attacker key-creation risks are monitored.
- [ ] Understood that shared zones are not shared across multiple Nginx hosts.
- [ ] Global quotas use a gateway/application store if required.
- [ ] Policy defined for distributed quota store failures.

### Rate and Operations

- [ ] Rate, burst, and `nodelay` are chosen based on backend load.
- [ ] Required `limit_req` directives are declared in the same context.
- [ ] `limit_req` inheritance rules are understood.
- [ ] API returns an appropriate status, typically 429.
- [ ] Dry-run is used when observation is needed before enforcement.
- [ ] Logs include limit status and proper client/peer IPs.
- [ ] Credentials and unnecessary PII are not logged.
- [ ] Tested NAT/shared IPs, token rotation, tenant isolation, and spoofed headers.
- [ ] Ran `nginx -t` and verified actual responses.

## 18. Summary

The **limit_req_zone** key determines which requests share the same bucket. **$binary_remote_addr** is a compact option for IP-based limiting, yet an IP can represent many users behind NAT or shift across networks. When Nginx sits behind a load balancer, restore client IPs only from trusted proxies using the Real IP module; never trust `X-Forwarded-For` from arbitrary sources.

Account-based limiting requires a stable authenticated identifier, ideally an opaque subject/account ID. In multi-tenant systems, combine tenant and subject so two accounts with the same ID do not share a bucket. Never use raw JWTs, cookies, query strings, or client-supplied identity headers as keys. High-cardinality keys can also place heavy pressure on shared memory zones.

In particular, **limit_req runs in preaccess before auth_request in access**. Variables assigned by `auth_request_set` are generally not ready to act as keys in the same request. Authenticate at a trusted gateway before requests enter Nginx, or enforce account quotas in the auth/application service. IP limits at Nginx can protect the edge layer while account quotas are handled post-authentication.

A complete design typically combines IP, account, and tenant zones, sets appropriate rates/bursts, observes statuses, and tests scenarios involving spoofing, NAT, token rotation, and multiple Nginx nodes. Rate limiting protects resources over time; it does not replace authentication, authorization, or long-term business quotas.

## References

- [NGINX — ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html)
- [NGINX — ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html)
- [NGINX — Request processing phases](https://nginx.org/en/docs/dev/development_guide.html#http_phases)
- [NGINX — Embedded Variables](https://nginx.org/en/docs/varindex.html)
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
