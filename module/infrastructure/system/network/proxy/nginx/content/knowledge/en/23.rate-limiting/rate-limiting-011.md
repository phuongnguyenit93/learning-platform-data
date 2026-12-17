# Impact of NAT, CDNs, and Shared IPs on Fairness

## 1. Why Can IP-Based Limiting Be Unfair?

In the **NETWORK_PROXY_NGINX** module, Nginx is practiced as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, TLS/HTTPS, caching, WebSockets, gRPC, access control, rate limiting, logging, and pre-backend diagnostics. A common way to limit requests is using the IP address as the key for the `limit_req` module:

~~~nginx
http {
    limit_req_zone $binary_remote_addr zone=per_ip:20m rate=10r/s;
}
~~~

This is easy to deploy and useful for curbing a single source sending too many requests. However, **one IP address does not equal one user**.

Many people can share a single public IP through NAT, CGNAT, corporate proxies, campus networks, VPNs, or CDNs. In those cases, every request sharing the source address seen by Nginx can share a single counter. One user sending many requests can slow down others or trigger 429 responses for them.

Conversely, one user can change IPs, switch networks, or use multiple VPN exit points. If quotas are tied solely to IP, that user gets multiple distinct buckets and exceeds the intended allowance.

Therefore, IP-based limiting is a network-layer protection signal, not a fair measure per user identity. Good designs understand the request path, know which address Nginx sees, and combine IP with authenticated identities where appropriate.

### Learning Objectives

After this lesson, you can:

1. Explain why multiple users can share one public IP address.
2. Distinguish NAT, CGNAT, proxies, VPNs, and CDNs from a rate-limiting perspective.
3. Predict the impact of shared IPs on quotas, bursts, and HTTP 429s.
4. Identify cases where Nginx is limiting by CDN IP instead of visitor IP.
5. Configure the Real IP module with an accurate trusted proxy list.
6. Distinguish `X-Forwarded-For`, `CF-Connecting-IP`, and PROXY protocol.
7. Design rate limits by IP, user, API key, or tenant aligned with goals.
8. Pair coarse IP limits with identity quotas to reduce false positives.
9. Understand the effects of IPv6 privacy addresses and prefix grouping.
10. Recognize counter-synchronization limits across multiple Nginx instances.
11. Use dry run, logs, and test matrices to evaluate fairness before enforcing.
12. Handle 429 complaints from NAT, CDN, or shared networks.

## 2. Who Is Nginx Limiting?

Nginx HTTP rate limiting uses the **ngx_http_limit_req_module** module. This module applies the leaky bucket algorithm to a key defined in `limit_req_zone`.

Example:

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=per_ip:20m
        rate=10r/s;

    server {
        location /api/ {
            limit_req zone=per_ip burst=20;
            limit_req_status 429;
            proxy_pass http://application;
        }
    }
}
~~~

With this configuration:

- The key is the value of `$binary_remote_addr`.
- Each key has its own rate-limit state in the shared memory zone.
- Average rate is 10 requests/second per key.
- Burst permits a number of requests above the average rate within configured bounds.
- When processing capacity is exceeded, requests are rejected with status 429.

The question to establish is: **which address does `$binary_remote_addr` represent when Nginx processes the request?**

If a client connects directly to Nginx, it is usually the source address of the client connection.

If requests pass through a reverse proxy or CDN, the TCP source address Nginx receives is usually that proxy's address. Without restoring client IP from a trustworthy source, many visitors collapse into a single key.

After the Real IP module replaces the client address based on a header from a trusted proxy, `$remote_addr` and `$binary_remote_addr` reflect the restored client address. `$realip_remote_addr` preserves the original peer address—meaning the proxy that connected to Nginx.

## 3. NAT: Multiple Devices Share One Public IP

NAT (Network Address Translation) lets multiple devices inside a private network share one or more public IP addresses when accessing the Internet.

Example:

~~~text
Laptop A: 192.168.1.10 \
Phone B:  192.168.1.11  \
Laptop C: 192.168.1.12   +--> NAT Router
Tablet D: 192.168.1.13  /        |
                                 | Public IP: 203.0.113.25
                                 v
                             Internet
                                 |
                                 v
                               Nginx
~~~

Nginx sees requests arriving from the same public IP `203.0.113.25` when those devices exit to the Internet through that router.

### 3.1. Impact on Quotas

Suppose the rate limit is 10 requests/second per IP:

- User A sends 7 requests/second.
- User B sends 5 requests/second.
- User C sends 4 requests/second.

Total traffic from the public IP is 16 requests/second. The IP-based counter sees only one key running at 16 requests/second. Over-threshold requests can be delayed or rejected even though no individual user sent too much.

Illustrative table:

| Device/User | Requests per Second | IP Key Seen at Nginx |
| --- | ---: | --- |
| A | 7 | 203.0.113.25 |
| B | 5 | 203.0.113.25 |
| C | 4 | 203.0.113.25 |
| Total | 16 | One shared bucket |

A policy that seems fair when each IP gets 10 requests/second becomes unfair when one IP represents hundreds of people.

### 3.2. CGNAT Widens the Sharing Scope

Carrier-Grade NAT (CGNAT) is used by ISPs so many subscribers share a single public IPv4 address. This conserves IPv4 addresses across large-scale access networks.

~~~text
Subscriber A device \
Subscriber B device  \
Subscriber C device   +--> ISP / CGNAT Network
Subscriber D device  /          |
                           Public egress IP
                                |
                                v
                              Nginx
~~~

One public address can represent many unrelated households or subscribers. Thus, low IP-based limits can impact unrelated legitimate users together.

### 3.3. Networks Commonly Using Shared IPs

Common scenarios:

- Office networks traversing a NAT gateway.
- Campus, dormitory, or library networks.
- Public Wi-Fi networks.
- Mobile networks using CGNAT.
- Multiple servers behind one NAT gateway.
- Corporate VPNs with a few egress IPs.
- Organizational forward proxies or secure web gateways.

When designing quotas, view an IP as a connection group that may contain many independent users.

## 4. CDNs: The Origin May See Edge IPs

CDNs typically act as reverse proxies. Clients connect to CDN edge nodes; the edge opens separate connections to the origin.

~~~text
Client A ----\
Client B -----+--> CDN edge POP 1 ----\
Client C ----/                         \
                                        +--> Nginx origin
Client D ----\                         /
Client E -----+--> CDN edge POP 2 ----/
~~~

If the Nginx origin uses the TCP peer address as the rate-limit key without restoring client IP, it limits by CDN edge address.

This has two consequences:

1. Many clients served by the same edge IP share one bucket.
2. A single client routed across different edge IPs gets inconsistent edge-IP quotas that do not stably represent client identity.

CDNs can supply a header carrying the original client address, yet the origin must trust that header only when the connection genuinely comes from a verified CDN/proxy.

### 4.1. Example with Cloudflare

Cloudflare provides the **CF-Connecting-IP** header to pass the client address to the origin on traffic from Cloudflare edge.

Illustrative configuration:

~~~nginx
http {
    # Illustrative example. Replace with the complete current CIDRs
    # published by the CDN provider in use.
    set_real_ip_from 192.0.2.0/24;

    real_ip_header CF-Connecting-IP;
    real_ip_recursive off;

    limit_req_zone $binary_remote_addr
        zone=per_client:20m
        rate=10r/s;
}
~~~

`192.0.2.0/24` is a documentation-only range, not Cloudflare's IP list. In production, fetch the complete current CIDR list from your CDN provider and keep it updated when the provider updates ranges.

When the Real IP module processes a request from a peer inside the trusted range, Nginx replaces `$remote_addr` with the address in `CF-Connecting-IP`. The `per_client` counter then uses the client address rather than the CDN edge address.

### 4.2. Trust Headers Only from Verified Proxies

Never configure:

~~~nginx
real_ip_header CF-Connecting-IP;
~~~

while omitting the trusted proxy list. IP headers can be supplied by clients themselves if the origin accepts direct connections.

You must combine:

- `set_real_ip_from` covering only trusted proxy addresses/CIDRs.
- Firewalls/security groups restricting the origin to receive traffic only from the CDN or load balancers per architecture.
- Connection-source authentication at the origin if the provider supports it, such as authenticated origin connections or tunnels.
- Tracking provider CIDR updates and applying config changes carefully.
- Testing direct-to-origin paths as well, not just public hostnames through the CDN.

If the origin is directly reachable from the Internet, clients can bypass the CDN rate-limit layer. The Real IP module will ignore headers on connections not coming from trusted proxies, yet direct access paths still need firewalling and appropriate policies.

If the architecture uses CDN Workers, edge functions, or stacked CDNs, check the provider's specific client-IP header rules for subrequests. Certain subrequest types can let intermediate components alter header values; in that case authenticate the origin using provider mechanisms like authenticated origin connections or tunnels rather than relying solely on header names.

### 4.3. Headers Differ Across CDNs

Each CDN uses different headers and distinct rules for proxy chaining, workers, or subrequests. Never copy one provider's header name blindly to another CDN.

Cloudflare recommends `CF-Connecting-IP` or `True-Client-IP` where applicable; `X-Forwarded-For` can carry multiple proxy addresses in a chain. When using workers/subrequests or stacked CDNs, read provider documentation carefully and verify header origin.

## 5. X-Forwarded-For and Proxy Chains

`X-Forwarded-For` (XFF) typically holds a list of IP addresses appended across proxies.

Example:

~~~http
X-Forwarded-For: 198.51.100.24, 10.20.0.10, 10.20.0.11
~~~

A request may traverse:

1. Client at IP `198.51.100.24`.
2. Proxy A at IP `10.20.0.10`.
3. Proxy B at IP `10.20.0.11`.
4. Nginx origin.

Proxies can append peer addresses to XFF. However, a client can also send a forged `X-Forwarded-For` header before entering the proxy chain. Therefore, never naively pick the first element of XFF.

### 5.1. Configuring Real IP with Trusted Proxies

Example where Nginx accepts connections only from two internal load balancers:

~~~nginx
http {
    set_real_ip_from 10.20.0.10;
    set_real_ip_from 10.20.0.11;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    limit_req_zone $binary_remote_addr
        zone=client_rate:20m
        rate=10r/s;
}
~~~

The Real IP module is not built by default in every Nginx binary. Check **nginx -V** output and look for **--with-http_realip_module** before deploying this configuration.

With `real_ip_recursive on`, Nginx walks the address chain in the header and chooses the last untrusted address behind declared trusted proxies. Interpretation depends on the exact order proxies appended to the header.

Declare only proxies you truly control and whose XFF writing behavior you know. Never trust an overly broad range merely because it is a private address space.

### 5.2. Why Not Use $http_x_forwarded_for Directly as a Key?

Do not write:

~~~nginx
limit_req_zone $http_x_forwarded_for
    zone=bad_key:20m
    rate=10r/s;
~~~

Reasons:

- Clients can supply arbitrary XFF values.
- The header can contain multiple addresses and vary with hop count.
- A client can alter the header string to generate new keys.
- Requests from the same client might not share keys if proxy chains shift.
- Keys can grow very long or have high cardinality, pressuring shared memory.

Restore the client address via the Real IP module from trusted peers, then use `$binary_remote_addr` as key.

### 5.3. Keeping the Peer Address for Investigation

After the Real IP module updates the client address:

- **$remote_addr** is the restored client address.
- **$binary_remote_addr** is the binary client address, suited for rate-limit keys.
- **$realip_remote_addr** retains the original peer address that connected to Nginx, usually the load balancer/CDN.

Logging both client and peer addresses separates end visitors from intermediate proxies.

## 6. PROXY Protocol in Load Balancers

Some load balancers pass client addresses via PROXY protocol instead of HTTP headers. This metadata is sent ahead of subsequent protocol data.

Example:

~~~nginx
server {
    listen 443 ssl proxy_protocol;

    set_real_ip_from 10.20.0.10;
    real_ip_header proxy_protocol;
}
~~~

The load balancer must actually send PROXY protocol to this listener. Otherwise, Nginx may fail to parse connections as expected.

Enable `proxy_protocol` only on listeners intended for trusted peers. Never expose a PROXY-protocol listener openly to the Internet, because clients can craft fake address metadata if connections are accepted.

If using HTTP headers on another listener, do not mix both mechanisms. Verify load balancer and Nginx configurations together.

## 7. How NAT Affects limit_req and limit_conn

The two modules serve different goals:

- **limit_req** caps request processing rate per key.
- **limit_conn** caps concurrently counted requests/connections per key.

If using the same IP key, NAT affects both as well.

Example:

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=per_ip_rate:20m
        rate=10r/s;

    limit_conn_zone $binary_remote_addr
        zone=per_ip_conn:20m;

    server {
        location /api/ {
            limit_req zone=per_ip_rate burst=20;
            limit_conn per_ip_conn 30;

            proxy_pass http://application;
        }
    }
}
~~~

Multiple users behind NAT share:

- One request rate bucket.
- One concurrency counter.

One user downloading many files or firing many parallel requests can cause other users sharing the same public IP to be rejected.

With HTTP/2 and HTTP/3, `limit_conn` counts concurrent requests per module rules rather than simply counting physical TCP sockets. Test against your system's actual protocols.

## 8. Per-IP Fairness Differs from Per-User Fairness

Rate limiting must answer: who or what behavior are we protecting resources from?

| Limit Key | Limited Unit | Advantages | Risks |
| --- | --- | --- | --- |
| IP | One source address | Simple, useful for anonymous traffic | NAT/CDN/VPN forces sharing quotas; IP rotation bypasses quotas |
| User ID | One authenticated identity | Closer to per-user quotas | Requires auth before trusted identity exists; users may have multiple accounts |
| API key | One credential/service client | Fits API integrations | Keys shared or rotated; secrets should not be logged |
| Tenant ID | One organization/customer | Controls consumption per contract | One tenant holds many users and varied workloads |
| Route + identity | One identity on an endpoint group | Quotas reflect per-API cost | Requires more zones and complex monitoring |
| IP + identity | Two guardrail layers | Curbs single-IP abuse alongside per-user quotas | Overly tight IP guard still affects NAT groups |

No single key fits every endpoint. Pick keys based on the protected resource and quota recipient.

### 8.1. Use IP as a Guardrail, Identity as Primary Quota

A sound strategy often involves:

- Broad IP limits to curb abnormal traffic from a single source.
- User/API-client limits sized for usage quotas.
- Tenant or service-wide limits to protect aggregate capacity.
- Dedicated quotas for expensive endpoints like export, search, or login.

For example, an office of hundreds of employees may be allowed high aggregate requests from the same IP, while each user keeps an individual quota. If one device in the office sends abusive traffic, the IP guardrail still mitigates risk.

### 8.2. Per-User Quotas Must Use Authenticated Identities

Nginx cannot know a user ID from an arbitrary HTTP request alone. An API gateway or authentication service may need to verify users first and supply a trusted internal identifier to the rate-limiting layer.

If a trusted gateway authenticates and overwrites an identity header, Nginx behind it can use that header as key. Do this only when:

- Nginx accepts traffic exclusively from trusted gateways.
- The gateway strips matching client-supplied headers and writes fresh values.
- The header carries a stable subject ID, not a password or bearer token.
- Nginx can clearly identify unauthenticated requests.
- Logs omit raw credentials or unnecessary sensitive identifiers.

Never use a client-modifiable header as user identity or quota key in production.

### 8.3. Never Use Raw API Keys or Session Cookies Arbitrarily

API keys and session cookies are authentication secrets. Using them directly as keys puts secrets into shared memory, increases exposure risk in dumps/debugging, and makes state cardinality hard to control.

Prefer a stable, opaque subject identifier supplied by an authentication gateway. If the application requires per-API-key quotas, map the key to an internal ID and enforce quotas at the API gateway or application layer.

## 9. Combining Per-IP Guardrails and Per-User Limits in Nginx

The example below assumes a trusted API gateway in front of Nginx sending `X-Verified-Subject` post-authentication. The gateway must strip client-supplied headers and reset the verified value. The Nginx origin must accept traffic only from the gateway.

~~~nginx
http {
    # If the gateway sends no subject, fall back to IP as key.
    map $http_x_verified_subject $requester_key {
        ""      "ip:$binary_remote_addr";
        default "subject:$http_x_verified_subject";
    }

    # Broad guardrail by client address.
    limit_req_zone $binary_remote_addr
        zone=per_ip_guard:20m
        rate=100r/s;

    # Quota by gateway-verified subject;
    # anonymous requests fall back to IP in requester_key.
    limit_req_zone $requester_key
        zone=per_requester:20m
        rate=5r/s;

    upstream application {
        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
    }

    server {
        listen 8080;
        server_name api.internal.example;

        location /api/ {
            limit_req zone=per_ip_guard burst=200 nodelay;
            limit_req zone=per_requester burst=10;
            limit_req_status 429;

            proxy_pass http://application;
        }
    }
}
~~~

Explanation:

- **per_ip_guard** protects Nginx/backends against a single IP source sending at excessive rates.
- **per_requester** limits each verified subject; subjectless requests fall back to IP.
- Each request must satisfy both limits.
- If the IP guard is too low, NAT groups can still be affected. IP thresholds must be wide enough and validated against real traffic.
- Subject headers are safe only when the gateway overwrites client headers and connections to Nginx are restricted.

This configuration does not authenticate `X-Verified-Subject` itself. It simply uses the header value as a key. Authentication and authorization must still be enforced at the gateway or application.

### 9.1. When Tenant Quotas Are Needed

If the gateway supplies a stable, trustworthy tenant ID, create a dedicated zone:

~~~nginx
limit_req_zone $http_x_verified_tenant
    zone=per_tenant:20m
    rate=100r/s;
~~~

Then apply alongside per-user or per-IP zones:

~~~nginx
location /api/ {
    limit_req zone=per_ip_guard burst=200 nodelay;
    limit_req zone=per_requester burst=10;
    limit_req zone=per_tenant burst=200;
    limit_req_status 429;

    proxy_pass http://application;
}
~~~

Never use this header if clients can send or alter tenant IDs themselves. Without an identity gateway, handle per-tenant quotas inside the application after authenticating and resolving tenants.

### 9.2. A Single Request Can Hit Multiple limit_req Directives

Nginx permits multiple `limit_req` directives in the same context. Every zone is checked; requests can be delayed or rejected if any limit requires it.

This enables combining:

- Per-IP guards.
- Per-user quotas.
- Per-tenant quotas.
- Per-server or global guards.

However, stacking many zones makes policies harder to reason about. Document which resource each zone protects and monitor per-zone status if needed.

## 10. CDN Edge Limits and Origin Limits Are Two Different Layers

An architecture with a CDN and an Nginx origin can place limits at both layers.

~~~text
Client
  |
  v
CDN / Edge
  |-- per-client IP rate limit
  |-- bot detection / challenge
  |-- network DDoS mitigation
  |
  v
Nginx origin
  |-- restored client IP
  |-- per-IP safety limit
  |-- trusted identity limit
  |-- upstream connection protection
  |
  v
Application
  |-- per-user / per-tenant quota
  |-- business limits
  |-- concurrency and job queue
  |
  v
Database
~~~

Each layer has a different perspective:

- The CDN sees client IP at the edge.
- The Nginx origin sees the CDN peer and can restore client IP from trusted headers.
- The application knows users, tenants, roles, and business costs.
- The database knows actual transaction/query workloads.

Avoid setting identical numbers at every layer without accounting for multiple counting. For instance, the CDN caps at 100 requests/second per client; Nginx uses a different threshold to protect origin capacity, while the application enforces per-user quotas.

### 10.1. CDNs Can Alter Addresses and Headers

When routing traffic through a CDN, the peer address seen at the origin changes. If the application previously relied directly on source IP for auth or rate limiting, update the design before turning on proxying.

Never deploy a CDN first only to discover afterward that all users collapsed into a handful of edge IPs. Verify Real IP in staging and compare unique client IP counts with CDN metrics.

### 10.2. Origins Must Not Have Unintended CDN Bypass Paths

If the CDN performs bot management and DDoS filtering, block clients from hitting the origin directly to bypass edge policies. Restrict firewalls to CDN IP ranges, use authenticated origin connections, or use tunnels matching your architecture.

This is a network and trust-boundary requirement, not merely a rate-limit directive.

## 11. IPv6 and Ephemeral Addresses

IPv6 has a vast address space. A single device can use temporary privacy addresses and rotate source addresses over time.

If using full IPv6 addresses as rate-limit keys:

- One device changing addresses creates new keys.
- Multiple devices in the same network hold distinct addresses.
- A prefix assigned to a household or organization can contain many devices/users.

### 11.1. Should IPv6 Be Grouped by /64?

Grouping by prefix—such as `/64`—curbs one device's ability to evade limits by rotating addresses within the same prefix. Yet it also forces multiple devices on the same network to share a quota.

Never blindly collapse all IPv6 into `/64` without measuring impact:

- A household subscriber may run many devices.
- An organization may use multiple subnets.
- ISPs may assign larger prefixes or change delegations.
- A public network may contain huge numbers of users.

Nginx does not automatically truncate `$binary_remote_addr` to IPv6 `/64` in `limit_req_zone`. If prefix grouping is needed, use tested IP normalization at the edge/gateway or a suitable module. Do not write naive string regexes to chop IPv6 addresses, as IPv6 supports multiple compressed notations.

### 11.2. Identity Quotas Are More Durable than IP Addresses

For logged-in users, verified user IDs or tenant IDs are typically far more stable than IPs. IPs remain useful as secondary abuse signals, yet should not serve as the sole identifier for business quotas.

## 12. Shared Networks and Exception Policies

Some systems want higher thresholds for internal networks. You can design multiple rate zones or use `map` to classify sources. Still, allowlists should not mean removing all limits.

Example:

- Corporate office networks receive a higher threshold for internal APIs.
- Partner networks receive quotas by API key.
- Public networks use a broad IP guard plus per-account quotas.
- Login endpoints may apply IP limits alongside per-account/email limits at the application layer.

Never remove rate limiting completely for internal IPs if a compromised host could emit massive traffic. Use tiered thresholds instead of unconditional exemptions.

### 12.1. Never Let One NAT Gateway Decide Permissions for an Entire Organization

If an IP allowlist grants access privileges, every device behind that gateway can be treated as the same trusted source. That may be inappropriate for personal devices or guest Wi-Fi.

Combine VPN identity, mTLS, SSO, or application-level authentication whenever users inside the same network must be distinguished.

## 13. Shared Memory Zones and Multi-Instance Nginx Limits

`limit_req_zone` stores state in a shared memory zone so workers of the same Nginx instance share counters.

Example:

~~~nginx
limit_req_zone $binary_remote_addr
    zone=per_client:20m
    rate=10r/s;
~~~

Workers within the same instance share the zone. Yet if the system runs multiple independent Nginx hosts with separate caches/zones, counters are not automatically shared across all machines.

Example:

~~~text
Client
  |
  v
Load balancer
  |------------------|
  v                  v
Nginx A              Nginx B
zone A               zone B
counter A            counter B
~~~

A client whose traffic splits across two nodes can obtain a larger total quota than the single-node configured limit, because each node maintains its own state.

### 13.1. Handling Multi-Node Clusters

Options:

- Centralize limiting at a CDN or load balancer with shared state.
- Enforce per-user/per-tenant quotas inside the application or an API gateway with shared storage.
- Use NGINX commercial zone synchronization if your version/subscription and architecture support it.
- Use an external distributed rate-limiting service outside Nginx.
- Accept per-node approximation if the goal is merely local node protection and variance is acceptable.

Nginx documentation describes the `sync` parameter and zone synchronization for syncing excessive HTTP request data as a commercial subscription feature. Never assume open source shared memory zones auto-sync across hosts.

### 13.2. Exact Distributed Quotas Are Not Always Needed

If the goal is preventing any individual origin node from overloading, per-node limits can work well. If the goal is granting exactly 1,000 requests/minute per user system-wide, per-node counters may lack sufficient accuracy.

Clarify requirements:

- **Safety limit:** keep every node within safe capacity.
- **Fair-use quota:** share quotas fairly per user/tenant system-wide.
- **Billing quota:** measure usage accurately for billing or contractual enforcement.

These three goals have different state and precision requirements.

## 14. Shared Memory, Key Count, and Key Cardinality

Each key value can require a state entry in the shared memory zone. Using keys with excessive cardinality can fill up the zone.

Better examples:

- `$binary_remote_addr`.
- A verified subject ID.
- A tenant ID with bounded count.
- A composite key built from normalized variables.

Risky examples:

- A new request ID per request.
- Arbitrary client-controlled headers.
- Full query strings carrying random values.
- Raw cookies or bearer tokens that rotate continuously.
- Unbounded long strings.

When a zone fills, Nginx can evict least recently used states to make room. If a new state still cannot be allocated, requests can terminate with errors. Hence uncontrolled keys cause memory pressure and break rate-limiting behavior.

### 14.1. Empty Keys Are Not Counted

`limit_req_zone` documentation specifies that requests with empty keys are not counted in the zone.

This can be used intentionally when `map` emits an empty key for a group exempted from a specific limit. However, verify that skipping the limit is the intended policy and cannot be spoofed by clients.

Never allow keys to become empty due to map bugs or missing headers, letting all traffic accidentally bypass rate limits.

## 15. Dry Run and Evaluating Fairness Before Enforcement

When adjusting rate limits for networks with NAT/CDNs, do not deploy strict thresholds right away. Use **limit_req_dry_run** to observe over-threshold requests before actually rejecting them.

Example:

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=per_client:20m
        rate=10r/s;

    limit_req_dry_run on;

    server {
        location /api/ {
            limit_req zone=per_client burst=20;
            limit_req_status 429;
            proxy_pass http://application;
        }
    }
}
~~~

In dry run, Nginx records over-threshold request states in the zone without actually limiting requests.

### 15.1. Observing the limit_req_status Variable

Nginx provides:

- **PASSED**: request fell within limits.
- **DELAYED**: request was delayed.
- **REJECTED**: request was rejected.
- **DELAYED_DRY_RUN**: in dry run, request would have been delayed.
- **REJECTED_DRY_RUN**: in dry run, request would have been rejected.

Log example:

~~~nginx
log_format rate_limit
    'time=$time_iso8601 '
    'client=$remote_addr '
    'peer=$realip_remote_addr '
    'method=$request_method '
    'uri=$uri '
    'status=$status '
    'limit=$limit_req_status';

access_log /var/log/nginx/rate-limit.log rate_limit;
~~~

Never log raw API keys, cookies, or `Authorization` headers to debug rate limiting. If per-user analysis is needed, use controlled internal identifiers or aggregated metrics.

### 15.2. Measuring False Positives

Track:

- 429 ratio per endpoint.
- Number of IPs seeing frequent 429s.
- Share of users hitting 429 inside the same NAT cohort.
- Request rates at CDN vs. Nginx origin.
- Backend utilization before/after rollout.
- Volume of user complaint tickets.
- Differences between peak and normal hours.

If an IP holds many legitimate users and shows a high 429 rate, that signals the per-IP quota is too tight. Never automatically allowlist that IP without knowing who shares the address.

## 16. Sample Config: CDN + Nginx + Multi-Tier Rate Limiting

The example below illustrates an Nginx origin receiving CDN traffic, restoring client IP, and enforcing two limit layers. IP ranges in the config are documentation placeholders; replace them with the official current list for your CDN.

~~~nginx
http {
    # 1. Trust verified CDN edge CIDRs.
    # Replace example range with the complete current provider list.
    set_real_ip_from 192.0.2.0/24;

    # Cloudflare example. Other CDNs use headers per provider docs.
    real_ip_header CF-Connecting-IP;
    real_ip_recursive off;

    # 2. Key by subject provided by a trusted identity gateway.
    # Do not accept client-set headers: gateway must strip and overwrite.
    map $http_x_verified_subject $requester_key {
        ""      "ip:$binary_remote_addr";
        default "subject:$http_x_verified_subject";
    }

    # 3. Broad IP guard to protect origin.
    limit_req_zone $binary_remote_addr
        zone=per_ip_guard:20m
        rate=100r/s;

    # 4. Per-subject quota; anonymous fallback uses IP.
    limit_req_zone $requester_key
        zone=per_requester:20m
        rate=5r/s;

    upstream application {
        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
    }

    log_format rate_limit
        'time=$time_iso8601 '
        'client=$remote_addr '
        'peer=$realip_remote_addr '
        'method=$request_method '
        'uri=$uri '
        'status=$status '
        'limit=$limit_req_status';

    server {
        listen 443 ssl;
        server_name api.example.com;

        access_log /var/log/nginx/rate-limit.log rate_limit;

        location /api/ {
            limit_req zone=per_ip_guard burst=200 nodelay;
            limit_req zone=per_requester burst=10;
            limit_req_status 429;

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            # Forward client address verified by Real IP module.
            # Keep multi-hop XFF chain only if the app truly needs it
            # and the entire proxy chain is normalized and trusted.
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_pass http://application;
        }
    }
}
~~~

Deployment prerequisites:

- The Real IP module must be present in the Nginx binary.
- Origin firewalls must permit only valid CDN sources if the CDN is the trust boundary.
- CIDR lists must stay updated whenever the provider changes them.
- `X-Verified-Subject` must come only from a gateway that authenticated and overwrote client headers.
- Without an identity gateway, drop the subject-based `per_requester` section and enforce quotas in the application.
- `100r/s` and `5r/s` are illustrative values only; tune using real traffic.
- Run dry run, test multiple users behind NAT, and verify 429s before enforcing.

## 17. Troubleshooting: Everyone Behind NAT Receives 429 Together

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Many office users hit 429 together | They share one public NAT IP and one bucket | Compare `$remote_addr`, egress IP, and affected user count |
| Mobile users frequently throttled | ISP uses CGNAT for many subscribers | Check egress IPs and 429 ratio by carrier/network |
| Nginx sees only a few CDN IPs | Real IP unconfigured or headers not trusted properly | Check `$remote_addr`, `$realip_remote_addr`, and CDN headers |
| All clients via CDN share a quota | Rate key is still the edge IP | Configure Real IP from trusted CDN ranges and test multiple clients |
| Client sends fake XFF and shifts quota | Nginx uses `$http_x_forwarded_for` directly or trusts overly broad proxies | Use Real IP module and narrow `set_real_ip_from` |
| Requests via CDN work while direct origin is blocked | Firewall permits only CDN | May be intended policy; verify health checks and admin paths |
| One user changes IP and gets fresh quota | Rate limit uses IP only | Add quotas by authenticated user/API client |
| Many users share one API key | Per-key quota groups many people | Clarify whether key represents a service or user; pick suitable quotas |
| One tenant exhausts another tenant's quota | Shared key or tenant ID resolved inaccurately | Check identity gateway and key construction |
| Zone full or states evicted constantly | Key cardinality too high or zone too small | Check keys, zone size, and unique identity/IP count |
| Some requests go uncounted | Key map returns empty string | Inspect map, identity headers, and logs |
| One node blocks while another passes | Nginx instances keep independent zone state | Check traffic distribution and zone sync/centralized quota options |
| HTTP/2 user gets 429 despite few TCP sockets | Many multiplexed requests share one client key | Inspect request rate and `limit_conn` semantics |
| Peer IP disappears from logs after enabling Real IP | Only logging `$remote_addr` | Add `$realip_remote_addr` to retain original proxy peer |
| CDN rate limits yet origin stays overloaded | Origin has direct path or unsuitable origin thresholds | Check firewalls, CDN bypass, and backend capacity |

### Diagnostic Procedure

1. Identify whether Nginx receives requests directly, via NAT, load balancer, or CDN.
2. Record `$remote_addr` and `$realip_remote_addr`.
3. Determine which key `limit_req_zone` uses.
4. Confirm whether the Real IP module is built and configured.
5. Check whether the peer falls inside `set_real_ip_from`.
6. Inspect the client IP header sent by proxies and proxy-chain ordering.
7. Compare requests from multiple clients behind the same NAT or CDN edge.
8. Inspect `$limit_req_status` and 429 ratios per route.
9. Check key cardinality and shared memory zone health.
10. With multiple Nginx nodes, establish whether counters are shared or independent.
11. Assess whether quotas per user, API client, or tenant are needed.
12. Never loosen rate limits system-wide based on one complaint; measure false positives and tune the right cohort.

## 18. Lab A: Observing NAT Sharing One Bucket

The goal is proving IP-based rate limiting groups requests from multiple devices behind the same NAT.

### 18.1. Diagram

~~~text
Client A ----\
Client B -----+--> NAT gateway --> Nginx :8080 --> Test backend
Client C ----/
~~~

Prerequisites:

- One lab Nginx with the `limit_req` module.
- One test backend.
- Two or more clients traversing the same public egress IP.
- Perform only in an authorized lab network.

### 18.2. Configuration

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=nat_lab:10m
        rate=2r/s;

    log_format nat_lab
        'client=$remote_addr '
        'status=$status '
        'limit=$limit_req_status '
        'uri=$uri';

    server {
        listen 8080;
        server_name localhost;

        access_log /var/log/nginx/nat-lab.log nat_lab;

        location /test/ {
            limit_req zone=nat_lab burst=2 nodelay;
            limit_req_status 429;

            proxy_pass http://127.0.0.1:9000;
        }
    }
}
~~~

### 18.3. Check Syntax

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

### 18.4. Send Requests from Client A

~~~bash
curl -i http://nginx-lab.example.test:8080/test/ping
~~~

Send a small burst of requests from Client A; observe status codes and logs.

### 18.5. Send Requests from Client B Behind the Same NAT

While the bucket still retains state from Client A, send requests from Client B. If both clients exit through the same public egress IP, Nginx uses the same key and bucket state.

As a result, Client B may be delayed or receive 429 even though Client B itself has not sent many requests.

### 18.6. Compare Across Two Distinct Egress IPs

Repeat the test from a client exiting via a different public egress IP. Nginx creates a separate key and separate bucket.

Record:

- Which clients shared an IP.
- The `$remote_addr` value.
- Request count sent over the interval.
- `PASSED`/`DELAYED`/`REJECTED` statuses.
- Ratio of legitimate requests rejected.

## 19. Lab B: Simulating a CDN and Restoring Client IP

This lab tests the scenario where the origin sees only the proxy address before Real IP is configured.

### 19.1. Model

~~~text
Client A ----\
              +--> Reverse proxy lab --> Nginx origin
Client B ----/       proxy IP: 10.20.0.10
~~~

The lab reverse proxy must overwrite or set the client IP header per a controlled rule. Never treat headers sent directly by clients as trustworthy test data.

### 19.2. Origin Config Before Enabling Real IP

~~~nginx
limit_req_zone $binary_remote_addr
    zone=origin_ip:10m
    rate=2r/s;

server {
    listen 8080;

    location / {
        limit_req zone=origin_ip burst=2 nodelay;
        limit_req_status 429;
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

Send requests from multiple clients through the same proxy. Without Real IP, the origin sees the proxy peer and clients share one bucket.

### 19.3. Configuring Real IP

~~~nginx
http {
    set_real_ip_from 10.20.0.10;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    limit_req_zone $binary_remote_addr
        zone=origin_client:10m
        rate=2r/s;
}
~~~

The lab proxy must fall inside the trusted range and construct XFF properly. Resend requests from two clients with two distinct client addresses. Nginx will use restored addresses to create separate keys.

### 19.4. Testing Spoofing from Untrusted Sources

Send a request directly to the origin from a source outside trusted proxies while setting `X-Forwarded-For` yourself:

~~~bash
curl -i -H 'X-Forwarded-For: 198.51.100.77' \
  http://origin-lab.example.test:8080/
~~~

If the peer is not inside `set_real_ip_from`, the header is not used to alter client address. Inspect `$remote_addr` in logs.

## 20. Lab C: Combining an IP Guard with an Identity Key

This lab simulates a trusted gateway that already authenticated users and passes an internal subject ID to Nginx. Never accept identity headers directly from Internet clients in production.

### 20.1. Lab Nginx Configuration

~~~nginx
http {
    map $http_x_verified_subject $requester_key {
        ""      "ip:$binary_remote_addr";
        default "subject:$http_x_verified_subject";
    }

    limit_req_zone $binary_remote_addr
        zone=ip_guard:10m
        rate=20r/s;

    limit_req_zone $requester_key
        zone=per_subject:10m
        rate=2r/s;

    server {
        listen 127.0.0.1:8081;
        server_name localhost;

        location /api/ {
            limit_req zone=ip_guard burst=20 nodelay;
            limit_req zone=per_subject burst=2;
            limit_req_status 429;

            proxy_pass http://127.0.0.1:9000;
        }
    }
}
~~~

Prepare a test backend on **127.0.0.1:9000** before running the lab. Use `proxy_pass` so requests pass through `access`/`preaccess` phases and the rate limiter is genuinely exercised; do not replace with `return` inside the location because `return` can terminate the request in the `rewrite` phase before `limit_req` runs.

In the loopback lab environment, you can send headers to observe keys:

~~~bash
curl -i -H 'X-Verified-Subject: user-a' \
  http://127.0.0.1:8081/api/test
~~~

Send multiple requests with `user-a`, then test `user-b`. Each subject gets separate quota state. Requests without a subject use the IP fallback.

Note: a `return` directive in examples only emits a lab response to inspect phases; in production, identity headers must be verified by a trusted gateway and Nginx inbound access must be restricted.

### 20.2. Observing Both Layers

Send multiple requests carrying the same subject yet originating from two distinct client addresses:

- The per-subject zone still groups by subject.
- The per-IP guard separates by client address.
- If multiple distinct users traverse the same NAT, the per-IP guard remains a shared ceiling.

Choose an IP threshold wide enough that the guardrail does not become a frequent source of false positives.

## 21. Fair Rate Limit Design Checklist

### Identifying Targets

- Determine whether quotas target IPs, users, API clients, tenants, or the entire service.
- Never equate one IP with one user.
- Map NAT, CGNAT, VPNs, proxies, and CDNs along the path.
- Classify endpoints by cost and sensitivity.

### Determining Client IP

- Inspect the peer address Nginx receives.
- Use the Real IP module when trusted proxies exist.
- Declare CIDRs only for genuinely trusted proxies.
- Use client IP headers per provider documentation.
- Never use `X-Forwarded-For` directly as a rate-limit key.
- Keep `$realip_remote_addr` logged to investigate proxy peers.
- Restrict direct access to origins when a CDN is the trust boundary.

### Designing Quotas

- Use a broad IP guardrail for anonymous/abusive traffic.
- Use identity quotas once identity is verified.
- Use tenant quotas for resources shared per organization.
- Tune rates and bursts per endpoint.
- Check NAT fairness before choosing tight thresholds.
- Never let arbitrary client-sent headers spawn unbounded state.
- Monitor shared memory zones and key counts.

### Deployment and Operations

- Enable dry run to measure traffic before enforcing.
- Log `$limit_req_status` and appropriate client/peer addresses.
- Track 429s by route, NAT group, and user.
- Verify whether multiple Nginx nodes share state.
- Ensure CDN edge limits and origin limits target distinct goals.
- Maintain procedures for tuning thresholds and handling complaints.
- Never write raw tokens, API keys, or cookies into logs.

## 22. Exercises and Self-Check Questions

### Exercise 1. NAT and Fairness

An office of 300 employees shares one public IP. An API is limited to 10 requests/second/IP. Explain why one group of users can cause others to receive 429. Propose a policy combining an IP guard and per-user quotas.

### Exercise 2. CGNAT

A mobile app receives many 429 reports from subscribers of the same carrier. Identify how CGNAT could be the cause and propose what data to collect before raising thresholds.

### Exercise 3. CDN and Real IP

An Nginx origin sits behind a CDN yet logs record only a few edge IPs. Write a Real IP configuration for a CDN-provided header and explain the role of `set_real_ip_from`.

### Exercise 4. X-Forwarded-For Spoofing

A configuration uses `$http_x_forwarded_for` directly as a limit key. State at least three ways this key can be altered or unstable. Write an alternative approach.

### Exercise 5. Proxy Chains

Requests pass through client, proxy A, proxy B, and Nginx. Explain how `real_ip_recursive on` operates when only A and B are declared trusted. Why must you know the order proxies append XFF?

### Exercise 6. Cloudflare Header

Cloudflare sends `CF-Connecting-IP` to the origin. Explain why declaring `real_ip_header` alone is insufficient and why the origin should restrict traffic to Cloudflare IP ranges or use origin authentication mechanisms.

### Exercise 7. API Keys and User Quotas

A service has an API key shared by multiple processes. You want quotas per customer account rather than per secret key. Propose how a gateway maps API keys to subject IDs and passes verified metadata to Nginx/application.

### Exercise 8. IPv6 Privacy Addresses

A client can rotate IPv6 privacy addresses. Compare `/128` limit keys vs. `/64` prefix grouping. State the false-positive risk when multiple devices share one prefix.

### Exercise 9. Multiple Nginx Instances

A user's traffic splits across three Nginx nodes, each with its own zone set to `10r/s`. Why can total quota exceed `10r/s`? List synchronization or centralized quota options.

### Exercise 10. Dry Run and Complaints

A rate-limit rollout generates many 429s on a university campus network. Propose a workflow using dry run, client/peer logging, measuring users sharing an IP, and tuning thresholds while keeping an anti-abuse guardrail.

### Self-Check Questions

1. Why does one public IP not equal one user?
2. How does NAT group requests into buckets?
3. How does CGNAT differ from home NAT in sharing scope?
4. Why are campus or corporate networks prone to false positives?
5. Which address does a CDN cause the origin to see?
6. What is the role of `CF-Connecting-IP`?
7. Why must `set_real_ip_from` be configured?
8. What does `real_ip_header` specify?
9. Which address does `real_ip_recursive on` select in a trusted proxy chain?
10. How does `$remote_addr` differ from `$realip_remote_addr` after IP restoration?
11. Why should `$http_x_forwarded_for` never be used directly as a key?
12. What information does PROXY protocol transmit?
13. How is `limit_conn` also affected by NAT?
14. How do per-IP quotas differ from per-user quotas?
15. When should per-tenant quotas be used?
16. Why is a raw API key not a good subject ID?
17. What must a gateway do with client-sent identity headers?
18. Why should per-IP guards be wider than per-user quotas in shared networks?
19. How do IPv6 privacy addresses affect `/128` rate keys?
20. What false positive can `/64` grouping cause?
21. Which processes share a shared memory zone?
22. Does Nginx open source auto-sync limit state across hosts?
23. What role does commercial zone synchronization play?
24. How does high key cardinality affect shared memory?
25. Why are empty keys not counted?
26. How does `limit_req_dry_run` help evaluate policies?
27. What values can `$limit_req_status` hold?
28. Why can CDN limits and origin limits use different thresholds?
29. When should quotas move to the application layer?
30. What should be logged to investigate 429s without exposing credentials?

## 23. Key Takeaways

- One public IP can represent many users due to NAT, CGNAT, proxies, VPNs, or CDNs.
- Rate limiting by `$binary_remote_addr` limits by the address Nginx identifies, not by per-user quota.
- NAT makes multiple clients share one bucket; overly low quotas can cause legitimate users to receive 429s together.
- When behind a CDN, origins typically see edge IPs. Restore client IP from CDN-supplied headers and trust connections only from trusted proxies.
- The Real IP module uses `set_real_ip_from` to define trusted peers, `real_ip_header` to pick the header, and `real_ip_recursive` to traverse proxy chains.
- Never use `$http_x_forwarded_for` directly as a rate-limit key; restore IP first, then use `$binary_remote_addr`.
- Post-Real-IP `$remote_addr` reflects the restored client; `$realip_remote_addr` retains the original proxy peer.
- `limit_conn` can also collapse multiple users behind NAT into one concurrency counter.
- Per-IP guardrails help curb abusive traffic; quotas by user/API client/tenant better fit fairness and usage policies.
- Identity headers are trustworthy only when a gateway authenticates, strips client headers, and overwrites them with an internal subject ID.
- IPv6 privacy addresses can rotate; prefix grouping curbs quota evasion yet raises the risk of merging multiple devices.
- Shared memory zones share state across workers of the same Nginx instance; multiple independent nodes need synchronization or centralized quotas if strict cluster-wide limits are required.
- Excessively high key cardinality pressures shared memory; avoid keys built from arbitrary headers, tokens, or request IDs.
- Use dry run, `$limit_req_status`, client/peer logs, and 429 metrics to measure false positives before enforcing.
- CDNs, Nginx, and applications have different perspectives; place rate limits at the right layer and for the right objective.

### Official References for Cross-Checking

- Nginx — HTTP request rate limiting module: https://nginx.org/en/docs/http/ngx_http_limit_req_module.html
- Nginx — HTTP Real IP module: https://nginx.org/en/docs/http/ngx_http_realip_module.html
- Nginx — HTTP connection limiting module: https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html
- Nginx — Stream zone synchronization module: https://nginx.org/en/docs/stream/ngx_stream_zone_sync_module.html
- Cloudflare — HTTP headers, CF-Connecting-IP and X-Forwarded-For: https://developers.cloudflare.com/fundamentals/reference/http-headers/
- Cloudflare — Restoring original visitor IPs: https://developers.cloudflare.com/support/troubleshooting/restoring-visitor-ips/restoring-original-visitor-ips/

All IPs, CIDRs, rates, bursts, hostnames, and subject IDs in examples are illustrative only. Before production, verify proxy chains and current trusted CIDR lists, verify origins cannot be accessed bypassing CDNs unintentionally, measure 429 rates on shared networks, and test policies in dry run before enforcing.
