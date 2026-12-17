# Trust Boundaries When Choosing a DNS Server for Nginx

When configuring Nginx to forward requests to `api.internal.example.test`, an easily overlooked question is: **who decides which IP address this hostname maps to?** The answer affects far more than DNS performance. If Nginx receives a wrong answer, requests can hit the wrong backend, leak data to unauthorized hosts, reach sensitive internal networks, or fail with 502 errors while the real service is still up.

In the **Upstream DNS** chapter of the **NETWORK_PROXY_NGINX** module, this lesson places name resolution in the context of Nginx acting as a web server/reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS. Similar trust boundaries also affect proxy caching, WebSocket, gRPC, logging, rate limiting, and incident troubleshooting.

**Learning objectives:**

- Trace the path from configured hostname to upstream IP, and distinguish **OS DNS** from Nginx's `resolver` directive.
- Explain why the DNS source acts as a **control-plane component governing connection destinations**, yet is not proof of backend authenticity.
- Select internal DNS, public DNS, or infrastructure-specific resolvers according to **network and administrative boundaries**.
- Recognize risks from DNS poisoning, DNS rebinding, split-horizon DNS, client-controlled hostnames, SSRF, and internal name leakage.
- Combine DNS with allowlists, egress policies, and upstream TLS certificate verification.
- Predict behavior when IPs change, TTLs expire, or DNS stops responding, and trace faults using logs and controlled tests.

## 1. Why Choosing a DNS Server Is a Security Decision

### 1.1. Nginx Trusts the Address a Domain Resolves To

Consider the flow:

~~~mermaid
flowchart LR
    C["Client"] --> N["Nginx reverse proxy"]
    N --> R["Selected DNS resolver"]
    R -->|"A/AAAA"| N
    N --> B["Backend IP from DNS"]
    B --> A["App/API"]
~~~

Clients connect to Nginx's virtual host. Nginx connects to the backend per `proxy_pass` or a matching upstream mechanism. When the target is a hostname, a DNS resolution component supplies the IP address Nginx connects to.

Suppose the legitimate backend is `10.30.0.25`:

~~~text
api.internal.example.test  ->  10.30.0.25  (expected)
api.internal.example.test  ->  10.30.0.99  (wrong answer)
~~~

If `10.30.0.99` is not an authorized backend yet Nginx connects anyway, access policies or request data can be compromised. Over unencrypted HTTP upstreams, the wrong host receives headers and bodies sent by Nginx. Over HTTPS upstreams with proper certificate verification, an endpoint lacking a valid cert cannot impersonate the backend successfully, though connections still fail and cause denial of service.

### 1.2. Distinguishing Three Layers of Trust

| Layer | Question | Primary Controls |
|---|---|---|
| **Trust the DNS resolver** | Which DNS server does Nginx query? Who operates it? | Organization-controlled resolver, protected query paths, network restrictions |
| **Trust DNS data** | Can returned records be altered or manipulated? | Zone/delegation controls, change auditing, hardened resolver and DNS infrastructure |
| **Trust the backend** | Is the receiving machine genuinely the expected service? | TLS/mTLS verification, certificate hostname checks, access/egress policies, service-to-service auth |

**A syntactically valid DNS answer does not prove the backend is trustworthy.** DNS can return a well-formed record pointing to a compromised IP, a different service, or a host in a disallowed zone.

Conversely, a valid TLS certificate does not prove DNS and networking are completely safe; it adds endpoint identity verification by name and trusted CA. You need coordinated layers of defense rather than relying on just one.

### 1.3. Threat Models Vary

Practical risks include:

1. **Manipulated DNS answers** from a compromised resolver or network component.
2. **Misconfigured internal zones**: records pointing to staging, stale IPs, or another tenant's IP.
3. **Client-controlled hostnames**: proxying to hostnames taken unverified from headers/queries, causing SSRF.
4. **DNS rebinding**: an allowed hostname initially resolves to a public IP, then resolves to an internal IP later.
5. **DNS outages or overloaded resolvers**: hostnames fail to resolve while backends remain healthy.
6. **Split-horizon DNS**: identical names resolve differently depending on resolver, network, or cluster.
7. **Unsynchronized DNS caches and keepalive**: records changed while Nginx keeps connecting to prior IPs.

All of these belong to reverse proxy architecture, not merely "querying the wrong DNS."

## 2. Two Resolution Paths Administrators Often Confuse

Nginx does not use a single DNS mechanism across all configurations. Distinguish **resolution at config load** from **dynamic runtime resolution**.

### 2.1. Fixed Backend Names Can Resolve at Config Load

Example:

~~~nginx
upstream app_backend {
    server app.service.example.test:8080;
}

server {
    listen 8080;
    server_name public.example.test;

    location /api/ {
        proxy_pass http://app_backend;
    }
}
~~~

In standard layouts, the hostname in `server app.service.example.test:8080` is resolved when Nginx loads configuration via the appropriate OS/environment resolver. Results remain in use for subsequent connections **without automatically refreshing whenever DNS TTL changes** if no dynamic mechanism is configured.

Key consequences:

- At config load, unresolvable hostnames make config checks/loading fail with messages like `host not found in upstream`.
- When DNS changes IPs, static-config backends **do not automatically refresh** simply because TTL expired.
- Reloading Nginx makes it re-resolve names during config load, though reloads are not continuous service discovery and fail if DNS is unreachable at reload time.

Never conclude every `proxy_pass` hostname is dynamically watched by `resolver 10.0.0.53;`. Behavior depends on **where the name sits**, **how it is declared**, and **Nginx version**.

### 2.2. Nginx's `resolver` Runs When Runtime Resolution Is Needed

Example of a hostname in a **variable set by internal config**:

~~~nginx
http {
    resolver 10.20.0.53 valid=30s ipv6=off;
    resolver_timeout 5s;

    server {
        listen 8080;
        server_name public.example.test;

        location /api/ {
            set $service_host api.service.example.test;
            proxy_set_header Host $service_host;
            proxy_pass http://$service_host:8080;
        }
    }
}
~~~

When `proxy_pass` uses a variable hostname needing DNS resolution, Nginx invokes the resolver configured via `resolver`. `valid=30s` sets how long Nginx treats the DNS result as valid in its resolver cache, overriding DNS response TTL where applicable; `resolver_timeout` caps resolution wait time.

**Constraints of this example:**

- `10.20.0.53` is merely an illustrative IP for an organization-managed internal DNS; replace with a genuinely trusted resolver.
- `ipv6=off` fits only when backends **definitely** do not use IPv6. Disabling AAAA blindly breaks IPv6-only or dual-stack apps.
- `resolver` must sit in a valid Nginx HTTP context such as `http`, `server`, or `location`.
- The variable here is set statically by Nginx. Never swap it with a client-supplied hostname without strict destination controls.

A common error is adding `resolver` and assuming every hostname inside `upstream { server hostname; }` instantly tracks DNS. Check upstream selection rules and dynamic resolution support in your **running version**.

### 2.3. Updating Upstreams via `resolve` Needs the Right Version and Context

Some Nginx builds support the `resolve` parameter on upstream servers to track IP changes via DNS alongside a shared memory zone and resolver. Example showing the form supported on compatible releases:

~~~nginx
upstream api_dynamic {
    zone api_dynamic 64k;
    resolver 10.20.0.53 valid=30s;

    server api.service.example.test:8080 resolve;
}

server {
    listen 8080;

    location /api/ {
        proxy_pass http://api_dynamic;
    }
}
~~~

**Check version before using.** Availability of `server ... resolve` in open-source Nginx evolved across releases; it arrived in modern open-source builds starting in the **1.27.3** branch (previously a commercial feature). Older builds or packaged variants may reject the syntax or require different placement. Verify with `nginx -V`, docs matching your exact version, and `nginx -t`.

With dynamic upstreams, a DNS outage can stall address updates or leave a hostname without usable targets depending on prior cache/state. **This is not an application health check**: DNS returning an IP does not prove the backend process accepts connections or returns 200.

### 2.4. Comparison Table

| Configuration Type | Primary Resolution Source | Behavior on IP Change | Notes |
|---|---|---|---|
| `server hostname:port` in static upstream | Resolved at config load via appropriate OS mechanism | Does not auto-update per TTL | Reload required in many configs |
| `proxy_pass` with variable hostname needing DNS | Nginx `resolver` at runtime | Can re-resolve per cache/`valid` | Never let variables accept arbitrary client hostnames |
| `upstream server ... resolve` on supported version | `resolver` for dynamic upstream | Can update addresses when DNS changes | Needs `zone`, compatible version/packaging |
| `proxy_pass http://10.30.0.25:8080;` | No DNS needed for IP literal | Unchanged by DNS | Clear destination, yet IP changes still need management |

Using IP literals removes a request-time DNS dependency, yet **is not inherently safer administratively**: IPs get reassigned, services move hosts, and ACLs grow stale. Internal DNS works cleanly when trust boundaries are designed right.

## 3. Deciding Which DNS Server to Trust in Each Environment

### 3.1. Classifying by Administrative Control

| DNS Source | Best Fit For | Boundaries to Verify |
|---|---|---|
| Organizational internal DNS | Internal zones for enterprise upstreams | Who edits records/zones? Who can query the resolver? Are prod/staging isolated? |
| Cluster/container platform DNS | Service discovery by service name | Full names, namespaces, Service/Endpoint/record edit rights, network policies |
| Cloud-provider DNS | Internal and public lookups inside VPC/VNet | Network/DNS policies, private zones, DNS forwarding, record permissions |
| Public recursive DNS | Public names needing public resolution | Can it see private zones? Do queries leak internal names? Network path and security |
| Host-local or sidecar resolver | Environment-specific forwarder/cache | Where does it forward, how does it log, and how is access restricted? |

**Never choose a DNS server solely because it replies quickly.** Public DNS lacks authority for internal names and leaks internal service queries outside your perimeter. Conversely, a misconfigured internal resolver can hand back addresses from the wrong environment.

### 3.2. Split-Horizon DNS: Same Hostname, Multiple Answers

Example:

~~~text
Internal resolver 10.20.0.53:
    api.service.example.test -> 10.30.0.25

External resolver:
    api.service.example.test -> NXDOMAIN or a public IP
~~~

If an Nginx container uses a different DNS than the host, `dig` on the host can succeed while Nginx fails. In Kubernetes or container platforms, search domains, namespaces, and pod/container DNS settings also differ.

Verify:

- **In which network environment does the Nginx process actually run?**
- **What is the backend's full FQDN?**
- **Which server does Nginx's resolver query in that exact resolution mode?**
- **Does networking from Nginx to the resolver permit required UDP/TCP port 53 traffic?**
- **Is the private DNS zone attached to the right network/cluster?**

Never cite "my admin workstation resolves it fine" as proof production Nginx resolves it fine.

### 3.3. Trust Is More Than the DNS Server's IP Address

Even when pointing to `10.20.0.53`, you must trust the path and operations:

1. The resolver accepts queries only from authorized sources and stays patched.
2. Firewall/routing policies prevent DNS packets from hitting spoofed services.
3. Zones and record-editing permissions are separated by environment.
4. DNS errors, latency, and unusual record changes are monitored.
5. The resolver forwards appropriately without leaking internal zones externally.
6. Failover plans exist when the resolver goes down, without falling back to untrusted DNS.

A `resolver` IP does not provide end-to-end encryption, authentication, or DNSSEC validation by itself. Where high assurance is needed, use managed resolvers/forwarders with proper authentication and infrastructure hardening rather than assuming the `resolver` directive suffices.

## 4. Defense in Depth So Bad DNS Cannot Leak Data

### 4.1. Separate Hostname Selection from Client Input

Conceptually dangerous configuration:

~~~nginx
# DO NOT USE as an open proxy:
location /fetch/ {
    resolver 10.20.0.53;
    proxy_pass http://$arg_target;
}
~~~

If `$arg_target` comes from the client, clients can instruct Nginx to connect to arbitrary hostnames/IPs, including internal hosts, loopback, or metadata services. That is **Server-Side Request Forgery (SSRF)**, not service discovery.

Controllable inputs include:

- `$host` and `$http_host` sent by clients.
- `$arg_target`/`$arg_url` in query strings.
- Arbitrary headers like `$http_x_backend`.
- Paths or regex captures interpolated into hostnames without an allowlist.

**Never use `proxy_pass http://$host;` to route upstreams from user `Host` headers** unless it is an explicitly architected multi-tenant system protected by multi-layer destination verification.

### 4.2. Use Configuration-Controlled Allowlists

If only two services are allowed, map routes to fixed hostnames in config:

~~~nginx
http {
    resolver 10.20.0.53 valid=30s;
    resolver_timeout 5s;

    # map operates on Nginx-processed URIs; OUTPUTS are strictly
    # two fixed hostnames supplied by the administrator.
    map $uri $selected_backend {
        default               api.service.example.test;
        ~^/api/search/         search.service.example.test;
    }

    server {
        listen 8080;
        server_name public.example.test;

        location ^~ /api/ {
            proxy_set_header Host $selected_backend;
            proxy_pass http://$selected_backend:8080;
        }
    }
}
~~~

Here clients pick a **route** via URI, yet cannot supply an arbitrary hostname. Still, **a hostname allowlist is not destination IP validation**: an allowed hostname's record could still be pointed to a disallowed address.

Strengthen defenses by combining:

- Restricted permissions to edit allowed hostname records.
- Egress rules permitting connections only to approved backend ranges.
- Blocks on loopback, link-local, and internal metadata ranges where unauthorized.
- TLS/mTLS and backend identity checks for sensitive requests.
- Auditing/alerting on CNAMEs and DNS record changes.

When users genuinely need to fetch arbitrary URLs, build a dedicated fetch service that **validates scheme, domain, resolved IP before connecting and after redirects, egress policies, and quotas**, rather than turning public Nginx into an open proxy with a variable line.

### 4.3. DNS Rebinding and A/AAAA Records

DNS rebinding occurs when a domain changes IP answers over time or per querier. A hostname might initially resolve to an external IP, then later resolve to `127.0.0.1`, an RFC1918 IP, or link-local.

~~~text
Query 1: allowed-name.example.test -> 203.0.113.20
Query 2: allowed-name.example.test -> 127.0.0.1
~~~

If an app checks the hostname once and trusts all subsequent connections, SSRF or cross-zone access can occur. `valid=30s` only controls Nginx's DNS cache lifetime; **it is not an anti-rebinding control**.

Beyond IPv4 A records, check IPv6 AAAA records too. A hostname "safe on IPv4" can still point to a sensitive network via AAAA. In dual-stack deployments, network policies must cover both address families.

### 4.4. Never Delegate to an Untrusted DNS Resolver for Convenience

Suppose internal backends belong to an organization's private resolver, yet someone points Nginx to an arbitrary external resolver to "stop DNS errors":

~~~nginx
# Inappropriate if upstreams live in a private zone:
resolver 8.8.8.8;
~~~

This does not mean public DNS services are inherently bad. The issue is **resolver authority over domains, query privacy, and environment security**. A public resolver can fit public resolution workloads, yet must never patch missing private zone configs or replace an internal HA DNS design.

## 5. TLS Authenticates Upstreams Even If DNS Is Compromised

### 5.1. HTTPS to Backends Needs Identity Verification

Nginx can terminate client HTTPS and talk plain HTTP to backends. That may be acceptable on well-segmented trusted networks, yet if DNS points to the wrong address or the network is breached, internal requests leak in plaintext.

When backends support HTTPS, a stronger configuration:

~~~nginx
server {
    listen 8443 ssl;
    server_name public.example.test;

    ssl_certificate     /etc/nginx/tls/public.crt;
    ssl_certificate_key /etc/nginx/tls/public.key;

    location /api/ {
        proxy_ssl_server_name on;
        proxy_ssl_name api.service.example.test;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/pki/internal-ca.pem;
        proxy_ssl_verify_depth 2;

        proxy_set_header Host api.service.example.test;
        proxy_pass https://api.service.example.test;
    }
}
~~~

**Assumptions:** the CA file trusts the right backend, the backend certificate has a SAN for `api.service.example.test`, Nginx can read the CA file, and the backend listens for HTTPS on port 443. If the upstream uses a different port, declare it explicitly. This is an illustrative `server` snippet to place inside `http`.

Meaning:

- `proxy_ssl_server_name on;` enables SNI when opening upstream TLS connections.
- `proxy_ssl_name` specifies the expected TLS hostname, preventing mismatches with group names.
- `proxy_ssl_verify on;` instructs Nginx to verify the upstream certificate.
- `proxy_ssl_trusted_certificate` provides the trusted CA used to authenticate the backend.
- `proxy_set_header Host ...` sets the **HTTP `Host`** sent to the backend; `Host` does not replace TLS verification.

**Caution:** upstream TLS certificate verification is not enabled by default in all Nginx configs. When relying on upstream HTTPS for identity verification, verify `proxy_ssl_verify` is `on` and the CA is accurate.

### 5.2. When DNS Points to the Wrong IP

Suppose DNS returns `10.30.0.99` instead of `10.30.0.25`:

- If the wrong IP runs no service: Nginx hits connection refused/timeout.
- If an untrusted HTTP service runs there and config uses `http://`: requests reach the wrong host.
- If an HTTPS service runs there **without a valid certificate for the verified name**: upstream TLS verification fails instead of leaking app payloads.
- If that destination presents a valid cert issued by a trusted CA for that exact name: TLS verification alone won't notice DNS picked "right hostname, wrong environment." You still need CA governance, mTLS/identity, egress policies, and service authorization.

Thus, **DNS trust + network policy + upstream TLS identity** form defense in depth, not interchangeable substitutes.

### 5.3. HTTP Request `Host` and TLS SNI Are Two Different Things

A reverse proxy can involve three distinct names:

1. Public `server_name` selecting the Nginx virtual host.
2. `Host` header sent upstream via `proxy_set_header Host ...`.
3. Upstream TLS/SNI verification name via `proxy_ssl_name`.

Never blindly reuse client `$host` for all three. In multi-tenant designs, tenant → backend mapping needs its own allowlist and verification rules. Clients must not pick arbitrary certificate hostnames or internal routes through the `Host` header.

## 6. DNS Cache, TTL, and Backend Address Changes

### 6.1. TTL Does Not Make Backends Switch Immediately to the New IP

Suppose service discovery updates:

~~~text
12:00:00  api.service.example.test -> 10.30.0.25  TTL 30s
12:00:15  Record changed to         -> 10.30.0.26
12:00:30  DNS cache may need refresh
~~~

This illustrates TTL concepts, **not a guarantee that traffic moves at exact 12:00:30**. Actual switchover lag depends on:

- Does Nginx use dynamic resolution or resolve only at start/reload?
- Which resolver returns data, and do forwarders/recursive resolvers cache it?
- Does `valid=...` override TTL inside Nginx?
- Are existing HTTP keepalive or TLS upstream connections being reused?
- Do A/AAAA records list multiple addresses or upstreams hold multiple members?
- Do retry and passive failure states keep traffic hitting the old IP?

Therefore, IP transitions need a parallel overlap window between old and new addresses, connection draining, error monitoring, and rollback readiness. Never delete the old backend immediately just because the DNS record changed.

### 6.2. Choosing a Reasonable `valid`

~~~nginx
resolver 10.20.0.53 valid=30s;
resolver_timeout 5s;
~~~

This balances repeated queries against update lag. No single `valid` fits every workload:

| Policy | Advantage | Risk |
|---|---|---|
| Short cache | Notices IP changes sooner | Higher DNS query rate, stronger resolver dependency |
| Long cache | Lower query frequency | Retains stale/failing addresses longer |
| Honor DNS TTL | Respects zone owner's setting | TTL may not match failover goals |
| Static name resolved at load | Simple, predictable | Does not update automatically when DNS changes |

Never shrink TTL to rock bottom trying to "compensate" for an untrusted upstream DNS: querying more often only lets bad answers take effect faster. Fix the trust boundary and DNS governance first, then tune TTL for operational requirements.

### 6.3. Service Unready Even When DNS Returns an IP

Successful name resolution proves only that the resolver returned an address. The backend may still:

- Have a closed port or refuse connections.
- Be deploying/restarting and returning 503.
- Accept TCP yet time out sending responses.
- Present a TLS certificate mismatching the hostname.
- Return 200 on `/health` while real API routes fail.

Pair DNS with connection metrics, HTTP/gRPC health checks, and app metrics. A "live" DNS server never guarantees a "healthy" upstream.

## 7. DNS Outages and Errors Visible to Clients

### 7.1. Situations to Distinguish

| Situation | Possible Symptoms | Investigation Path |
|---|---|---|
| Static hostname unresolvable at config load | `nginx -t` or reload fails, e.g. `host not found in upstream` | OS resolver, private DNS zone, name/namespace |
| Runtime hostname lacks resolver | `no resolver defined to resolve ...` during requests | Is `resolver` present in the right runtime scope? |
| Runtime resolver timeout | Waits on DNS, requests fail (often 502) | `resolver_timeout`, UDP/TCP 53 reachability, resolver logs |
| DNS returns NXDOMAIN | No address for hostname | Is the name right? Is the private zone attached here? |
| DNS returns stale address | Nginx connects where backend is gone | Cache/TTL, static vs. dynamic, keepalive, record updates |
| DNS returns disallowed IP | Egress policy blocks it or exposes data if unprotected | Record audit, firewall, TLS identity, SSRF threat model |
| DNS returns multiple A/AAAA | Nginx picks/tries different IPs per config | Track `$upstream_addr` and per-attempt statuses |
| Upstream HTTPS TLS handshake fails | Shows 502 and certificate verify errors | CA, SAN/SNI, `proxy_ssl_verify`, DNS target |

**Never treat HTTP 502 as automatic proof DNS failed.** Upstream connection refused, malformed response headers, or TLS failures also generate 502. Conversely, a compromised DNS resolver can point requests to a rogue server returning 200, making status-only monitoring miss the attack.

### 7.2. DNS Timeouts Are Not HTTP Upstream Timeouts

Two separate stages:

~~~text
Nginx
  → DNS resolver: find hostname IP
  → TCP/TLS connect to selected IP
  → Send HTTP request
  → Wait for response headers/body
~~~

`resolver_timeout` governs waiting for DNS resolution. `proxy_connect_timeout` governs establishing the upstream connection. `proxy_read_timeout` governs waiting between reads from the upstream.

Raising `proxy_read_timeout` does not fix DNS timeouts. Raising `resolver_timeout` when records already point to the wrong backend only makes users wait longer.

### 7.3. Do Not Create Ad-Hoc Public Fallbacks When Internal DNS Fails

A common operational mistake is routing queries to an arbitrary public resolver whenever internal DNS hiccups. That causes:

- NXDOMAIN for internal services.
- Leakage of private application names.
- Different A/AAAA answers than designed.
- Connections escaping to public addresses outside the trust zone.

Maintain **approved HA resolvers** or backup forwarders inside the same trust boundary. Nginx accepts multiple DNS resolvers in `resolver`, yet using them safely requires administrative consistency rather than assuming "any live DNS works."

Example with **two equivalent internal resolvers**:

~~~nginx
resolver 10.20.0.53 10.20.0.54 valid=30s;
resolver_timeout 5s;
~~~

Both must serve identical private zones and DNS policies. If one returns different IPs, adding a second resolver IP masks nothing—fix the inconsistency in the control plane.

## 8. Network Controls: DNS Does Not Replace Firewalls

Suppose Nginx should only call two backends `10.30.0.25:8080` and `10.30.0.26:8080`. If a bad record points to `169.254.169.254` or `127.0.0.1`, Nginx resolving it cleanly does not make **that connection permitted by security policy**.

Defenses:

- Permit Nginx egress strictly to approved backends or subnets/ports.
- Block access to metadata endpoints, link-local, loopback, or admin planes wherever user data influences proxying.
- Separate prod/staging networks and DNS record-editing accounts.
- For dynamic-IP backends, use service-identity network policies or managed CIDRs rather than opening all outbound traffic.
- Alert when `$upstream_addr` shows unexpected destination IPs.

Static IPs in allowlists also need lifecycle management since IPs get recycled. Never treat DNS or IP addresses as business authentication for credentialed requests.

## 9. Auditing How Upstream Names Are Constructed

### 9.1. Variable Sources Prone to SSRF

Config like:

~~~nginx
location /proxy/ {
    resolver 10.20.0.53;
    proxy_pass http://$http_x_backend;
}
~~~

hands backend selection to a client-supplied header. If Nginx has deep internal network reachability, Internet requests can pivot into unintended targets.

Likewise, `proxy_pass http://$arg_host;`, `proxy_pass http://$host;`, or building hostnames from arbitrary regex captures must all be treated as **untrusted entry points**.

For legitimate dynamic routing:

1. Constrain hostnames/services via static config or an authenticated service registry.
2. Govern DNS records and underlying CNAMEs for each hostname.
3. Restrict outbound IP/ports at the network layer.
4. Authenticate backend TLS/mTLS identities.
5. Log chosen routes and actual upstream IPs to catch anomalies.
6. Never forward credentials blindly to a new destination just because DNS returned an IP.

### 9.2. DNS Existence Does Not Equal Service Authorization

`api.service.example.test` and `db.service.example.test` might share the same internal resolver, yet **that does not mean public Nginx should ever call both**. DNS returning a record for an app is not an authorization grant.

Watch CNAMEs too:

~~~text
api.service.example.test  CNAME  backend-blue.service.example.test
backend-blue.service.example.test  A 10.30.0.25
~~~

If another team controls `backend-blue`, auditing only the initial CNAME record is insufficient. For sensitive services, know **who controls the entire resolution chain** and where the endpoint actually runs.

## 10. Logging and Measuring When DNS Misbehaves

### 10.1. Nginx Access Logs Focused on Connection Targets

A log format declared in `http`:

~~~nginx
log_format upstream_dns_audit
    'rid=$request_id host="$host" uri="$request_uri" '
    'status=$status upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'u_connect="$upstream_connect_time" '
    'u_header="$upstream_header_time" '
    'u_response="$upstream_response_time" '
    'request_time=$request_time';

server {
    listen 8080;
    server_name public.example.test;

    access_log /var/log/nginx/upstream-dns.log upstream_dns_audit;

    location /api/ {
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

Here the backend is an IP literal strictly to illustrate **the log format** without triggering DNS lookups. When switched to a hostname under appropriate config, `$upstream_addr` shows which IP:port Nginx attempted.

Key meanings:

| Variable | Question Answered |
|---|---|
| `$upstream_addr` | Which upstream address(es) did Nginx actually connect to or try? |
| `$upstream_status` | What status or failure did each attempt yield? |
| `$status` | What final status did the client receive? |
| `$upstream_connect_time` | How long did upstream connection setup take? |
| `$upstream_header_time` | How long did waiting for upstream response headers take? |
| `$request_time` | How long did Nginx process the entire request? |
| `$request_id` | Which backend logs correlate with this Nginx request? |

**No simple built-in access log variable prints full DNS query history and per-request TTLs.** For DNS-related faults, correlate Nginx error logs with resolver/service discovery logs. `$upstream_addr` proves the **connection target**, not why the resolver selected it.

### 10.2. Combining Error Logs and DNS Logs

When seeing `host not found`, `no resolver defined`, `could not be resolved`, or timeouts, verify:

- Is Nginx using static or dynamic resolution?
- Are the queried FQDN and namespace exact?
- Did the resolver receive queries from the right source, and what did it reply?
- What A/AAAA/CNAME records existed at that timestamp?
- Are firewalls dropping DNS, DNS servers overloaded, or negative caching active?
- After resolution, is connection failure or TLS verification the real root cause?

Avoid leaving global debug logging turned on for long periods in production due to sensitive data and performance overhead. Scope debugging tightly in time and place, checking resolver-side logs first when possible.

### 10.3. Distinguishing Two Critical Failure Paths

~~~text
A. Resolver failure:
   Nginx -> DNS fails to return a valid address
   Nginx -> never connects to backend under that name

B. Backend failure:
   Nginx -> DNS returns 10.30.0.25 successfully
   Nginx -> connection to 10.30.0.25:8080 refused/timed out
~~~

Both present a gateway error to clients, yet require completely different fixes. Pinpointing the source avoids raising `proxy_read_timeout` when the resolver failed, or swapping DNS servers when the backend process crashed.

## 11. Controlled Testing Workflow

### 11.1. Check Syntax and Version First

~~~bash
nginx -V
sudo nginx -t
sudo nginx -T
~~~

- `nginx -V` reports version/build flags, crucial if using `upstream server ... resolve`.
- `nginx -t` validates syntax and load checks; unresolvable static hostnames can fail right here.
- `nginx -T` prints merged configuration to verify `resolver` placement and hostnames in `proxy_pass`.

Sanitize sensitive data before sharing config dumps. On systemd hosts, reload validated changes via `sudo systemctl reload nginx`; use the appropriate command for containers or custom instances.

### 11.2. Query the Right Resolver, Not Just the Host Default DNS

Assuming Nginx uses `10.20.0.53`:

~~~bash
dig @10.20.0.53 api.service.example.test A +short
dig @10.20.0.53 api.service.example.test AAAA +short
dig @10.20.0.53 api.service.example.test CNAME +short
~~~

Ensure `dig` exists in the test environment. Compare against the host's configured lookup source:

~~~bash
getent ahosts api.service.example.test
~~~

`getent` uses OS NSS/resolver rules and **does not prove** Nginx's runtime `resolver` directive uses the same source. If Nginx runs in a container, test inside that exact network/container, because host and container DNS often differ.

Never use public DNS results from a laptop outside the cluster to declare an in-cluster private service properly configured.

### 11.3. Testing Connectivity, `Host`, and TLS Properly

For an HTTPS backend with a valid certificate:

~~~bash
curl -v --connect-timeout 3 \
  https://api.service.example.test/health
~~~

This still depends on the **curl machine's** DNS and CA. To pin a specific IP while verifying target hostname and SNI:

~~~bash
curl -v \
  --resolve api.service.example.test:443:10.30.0.25 \
  https://api.service.example.test/health
~~~

`--resolve` overrides DNS for **curl**, not the answer Nginx gets for `proxy_pass`. It helps verify TLS and the app on a specific IP, yet does not prove which resolver Nginx queried.

With an internal backend CA, pass `--cacert /path/to/internal-ca.pem` per policy. `-k` is strictly for temporary lab isolation; never normalize skipping certificate checks operationally.

### 11.4. Tracing DNS Changes and Runtime Resolution

In an isolated test environment:

1. Point the service name to `10.30.0.25` and confirm Nginx calls backend A.
2. Update the record cleanly to `10.30.0.26` while keeping both A and B healthy.
3. Compare **static config** behavior against **runtime resolver/`resolve`** behavior.
4. Watch `$upstream_addr` over time, cache TTLs, and lingering keepalive connections to A.
5. Stop A **only after** confirming traffic moved to B, logging any remaining errors.
6. Revert the record and verify recovery.

Never alter production DNS just to demonstrate behavior. If retries/failover run, logs show multiple upstream IPs—check which backend actually handled the request.

### 11.5. Security Testing Against Untrusted Hostname Inputs

In a lab, send test requests with inputs such as:

~~~http
GET /api/items?target=127.0.0.1 HTTP/1.1
Host: public.example.test
X-Backend: 169.254.169.254
~~~

Expected in a **secure configuration**: client-supplied fields never alter the upstream hostname/IP; Nginx proxies strictly to approved backends. Never actually probe live metadata endpoints or scan networks; inspect mappings and logs inside an isolated environment.

If an endpoint supports selecting backends from a valid list, test values outside the allowlist and confirm they are rejected **before resolution or connection**. Even for allowlisted hostnames, verify network policies block out-of-scope IPs if DNS records ever change.

## 12. Case Study: DNS in a Multi-Tier Architecture

### 12.1. Example Architecture

~~~mermaid
flowchart LR
    U["Internet User"] --> E["Edge Nginx: HTTPS"]
    E -->|"https://api.service.example.test"| A["Origin proxy"]
    A -->|"Private DNS query"| D["Internal resolver"]
    D -->|"A 10.30.0.25"| A
    A --> S["API backend 10.30.0.25"]
    S --> DB["Data service"]
~~~

Here a public Nginx receives clients; an origin proxy accepts requests from edge and resolves internal service names via a private resolver. Key trust boundaries:

- **Client → edge:** public `Host`/SNI must never become an arbitrary backend hostname.
- **Edge → origin:** verify upstream identity, not just the DNS address.
- **Origin → DNS:** only authorized internal resolvers may answer internal service names.
- **Origin → backend:** network egress and TLS/mTLS constrain targets and authenticate services.
- **Backend → DB:** least privilege; a compromised proxy must never call databases freely.

Even if Nginx software has zero security bugs, a misconfigured private DNS record can still redirect the origin to the wrong service. Thus **permission to edit DNS records approaches permission to alter application routing** in this model.

### 12.2. Scenario: Backend Changes IP After Deploy

A team rolls out `10.30.0.25` → `10.30.0.26`. If origin Nginx uses a static name resolved only at config load, updating the DNS record **is not enough**. With a dynamic resolver, factor in TTL/cache, keeping the old backend up during overlap, and watching keepalive. Updating the record before the new backend is ready causes 502/504 errors.

A reliable rollout uses a checklist rather than merely "waiting for TTL":

1. New backend passes health/readiness and serves the right certificate.
2. DNS/service registry updates the right environment.
3. Nginx uses an appropriate resolution mode.
4. Old address drains during the transition window.
5. Logs/metrics confirm the new IP receives traffic.
6. Rollback remains possible—never destroy the old service prematurely.

### 12.3. Scenario: Staging Pointing to Production

If `api.service.example.test` in staging resolves to a production IP, test requests can send test tokens or unwanted writes into live production. To prevent this:

- Use separate private zones and environment-specific service names.
- Isolate DNS editing permissions between staging and production.
- Restrict staging egress strictly to staging backends.
- Use separate TLS identities, certificates, and service accounts.
- Verify `$upstream_addr` and upstream hostnames in smoke tests.

Internal DNS **does not guarantee safety** if all environments share zone write access and flat unsegmented networks.

## 13. Common Misconceptions

| Common Misconception | Accurate Understanding |
|---|---|
| "Adding `resolver` makes every hostname auto-update from DNS" | Must distinguish load-time resolution, runtime variables, and version-supported upstream `resolve` |
| "If DNS returns the right IP, the backend is trustworthy" | DNS does not authenticate applications; use TLS/mTLS and network policies |
| "Public DNS can substitute when private DNS fails" | Private zones, split-horizon, and internal name leakage make this wrong |
| "`valid=1s` prevents DNS rebinding" | TTL/cache does not stop a hostname from returning out-of-scope IPs |
| "`proxy_pass http://$host;` is harmless flexible routing" | Client-influenced `Host` creates open proxy/SSRF risks |
| "Client HTTPS authentication secures Nginx → backend" | Client-side TLS and upstream TLS are **two separate connections** |
| "Backends are always healthy if DNS returns an A record" | DNS only gives addresses; application health is a separate check |
| "502 definitely means DNS failed" | Can be connect failures, TLS errors, invalid headers, or backend faults |
| "Once DNS IP changes, Nginx uses the new IP instantly" | Depends on static vs. dynamic resolution, TTL, cache, keepalive, and rollout mechanics |
| "Restricting hostnames in `map` suffices against SSRF" | Hostname records can change; pair with egress policies, backend auth, and redirect controls |
| "Two DNS servers always increase reliability" | True only when both share identical authority, zones, and policies |
| "`getent` on the host reflects Nginx's runtime DNS" | Can differ due to OS resolver vs. Nginx resolver and container networking |

## 14. Deployment Checklist

Before shipping hostname-based Nginx upstream proxying to production, verify:

1. **Which hostnames are permitted?** Can clients manipulate hostname or port?
2. **Which resolution mode is active?** Static at start/reload, runtime resolver, or upstream `resolve`?
3. **Does your Nginx version support the syntax?** Checked with `nginx -V` and `nginx -t`?
4. **Which DNS server is authoritative?** Does it align with your private zone trust boundary?
5. **Who can modify DNS/CNAME records and resolver config?** Are changes audited?
6. **Is the network path to DNS secure?** Is the resolver reachable, managed, and trusted?
7. **Have both A and AAAA records been checked?** Are IPv4/IPv6, ports, and private/public IPs right?
8. **Are out-of-scope target IPs blocked?** Egress policies or network segmentation?
9. **Are backends authenticated via TLS/mTLS?** `proxy_ssl_verify on`, CA, and SNI right?
10. **Are TTL/`valid`/keepalive tuned properly?** Is there an IP cutover and drain plan?
11. **Is HA resolver setup consistent?** Do backup resolvers enforce identical private zone policies?
12. **Do logs distinguish DNS failures from connect/TLS/backend failures?** Correlated `$upstream_addr` and error logs?
13. **Have DNS rebinding or unexpected record changes been tested in the lab?**
14. **Are arbitrary hostnames from client `Host`/queries/headers blocked?**
15. **Have DNS outages, backend downtime, and certificate mismatches been tested separately?**

## 15. Practical Exercises and Self-Check

1. An upstream `server api.service.example.test:8080;` uses static Nginx config. If the A record changes after deploy, why can Nginx keep connecting to the old IP? How do you verify and fix it?
2. Distinguish the roles of the OS DNS resolver and Nginx's `resolver` directive for variable-hostname `proxy_pass`.
3. Nginx uses `resolver 10.20.0.53 valid=30s;`. Does that authenticate DNS records or backends automatically? List additional protective layers.
4. When a private resolver returns `10.30.0.25` while public DNS returns NXDOMAIN for the same hostname, is DNS necessarily broken? Explain split-horizon DNS.
5. A proxy uses `proxy_pass http://$http_x_backend;`. Identify the untrusted input and which IPs/network ranges could be accessed without egress controls.
6. In `map`, only `api.service.example.test` is allowed; if that hostname's record changes to loopback, is the hostname allowlist still enough? Propose additional controls.
7. For HTTPS upstreams, distinguish `proxy_ssl_server_name`, `proxy_ssl_name`, `proxy_ssl_verify`, and `proxy_ssl_trusted_certificate`. Why doesn't HTTP `Host` replace TLS verification?
8. When backend TLS returns a certificate mismatching the verified hostname, should Nginx continue proxying or abort? What error might clients see?
9. With resolver timeouts while the backend is healthy, why won't raising `proxy_read_timeout` fix the root cause?
10. Compare long vs. short DNS caches regarding IP updates, resolver load, sensitivity to DNS outages, and bad records.
11. Write `dig` commands querying A and AAAA directly against resolver `10.20.0.53`, and explain why `getent` on the host can return something else.
12. Does `curl --resolve` change which resolver Nginx uses for upstreams? Which part of the path is it useful for testing?
13. With old and new backend IPs, plan a rolling deploy without dropping traffic even before DNS TTL expires.
14. An upstream log shows `$status=502` while `$upstream_addr` already contains a concrete IP. List **non-DNS** causes of that 502.
15. Diagram the trust boundaries: client → edge Nginx → internal origin → private DNS → backend. Note the security policy on each hop.
16. An internal DNS server is compromised, yet backends require valid hostname TLS certs and mTLS. Which risks are mitigated, and which remain?
17. When a hostname has a CNAME into a zone managed by another team, why is auditing only the initial record insufficient?
18. List metrics and logs that detect when a system still returns 200 while requests connect to an unexpected backend IP.
19. Design a test for a runtime-resolver hostname: first pointing to backend A, then backend B; record timestamps, `$upstream_addr`, TTL/`valid`, and lingering old connections.
20. For a proxy fetching user-supplied URLs, explain why **Nginx `resolver` alone** is insufficient for SSRF protection, and list controls required in a dedicated fetch service.

**Conclusion:** choosing a DNS server for Nginx means choosing **a data source capable of steering where your reverse proxy sends requests**. DNS must sit inside the right administrative boundary, yet its answers still need to be constrained by approved service lists, network policies, and backend authentication. A strong configuration does more than resolve names cleanly—it **prevents external inputs from turning Nginx into an arbitrary proxy**, plans for DNS changes and outages, and logs enough detail to spot anomalous upstream destinations.
