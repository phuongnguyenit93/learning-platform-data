# Diagnosing "host not found", Resolver Errors, and Stale DNS Records

When Nginx operates as a reverse proxy, behind **proxy_pass** or an **upstream** there is usually a hostname instead of a fixed IP. Hostnames let you swap backend servers without changing public URLs, yet introduce an operational dependency: **Nginx must resolve the right name, at the right time, through the right DNS server, and update addresses when records change**.

Three issues frequently lumped together as "DNS is broken" are:

1. **host not found in upstream** when Nginx reads or loads configuration: the hostname fails to resolve at that stage, causing **nginx -t**, startup, or reload to fail.
2. **no resolver defined** or **could not be resolved** when the proxy processes requests: the config requires **runtime** name resolution, yet Nginx lacks a DNS resolver or DNS returns an error.
3. **DNS record changed, yet Nginx keeps calling the old IP**: the configuration resolved the name at startup/reload, the DNS cache has not expired, or upstream connections are still being reused.

This lesson belongs to the **Upstream DNS** chapter of the **NETWORK_PROXY_NGINX** module. Its goal is distinguishing those mechanisms and using logs and diagnostic commands to pinpoint root causes, configure upstream/DNS properly, and verify changes safely. This knowledge is essential when operating Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, and logging in front of backends.

## 1. At Which Step Does Nginx Need DNS?

Consider the flow:

~~~mermaid
flowchart LR
    C["Client<br/>https://api.example.test/v1/orders"] --> N["Nginx reverse proxy"]
    N --> R{"Need to resolve<br/>api.service.internal?"}
    R --> DNS["Internal DNS server<br/>A / AAAA / TTL"]
    DNS --> R
    R --> U["Upstream IP:port<br/>10.20.0.11:8080"]
    U --> B["Backend API"]
~~~

The client uses DNS to find the public IP of **api.example.test**, whereas Nginx may use a **different resolution system** to find the internal IP of **api.service.internal**. The two names, resolution timings, and sets of DNS servers do not have to be the same.

| Step | Component Querying DNS | Queried Name | Why? |
| --- | --- | --- | --- |
| Client accesses API | OS/browser/client | api.example.test | Find public/CDN/load balancer address |
| Nginx loads static-name upstream config | Resolution system of Nginx's environment | api.service.internal | Learn peer IP to connect to |
| Nginx uses runtime resolution | Configured/effective resolver in Nginx | api.service.internal | Obtain or refresh IP while handling requests |
| Backend calls dependency | Backend/SDK resolver | db.service.internal | Find downstream service; not directly controlled by Nginx |

**Client DNS and upstream DNS are two separate concerns.** A browser opening `https://api.example.test` does not prove Nginx can look up `api.service.internal`. Conversely, `dig api.service.internal` succeeding on an admin workstation does not prove an Nginx process inside a container/pod uses the same DNS.

### 1.1. DNS Does Not Check Backend Health

A successful DNS answer only tells you a name maps to one or more addresses; it does not guarantee:

- A process is listening on the right port at that IP.
- Firewalls/security groups permit Nginx to connect.
- The backend serves the right HTTP route, has available workers, or reaches its database.
- The backend is ready to receive requests after DNS changes.
- The upstream TLS certificate is valid for the hostname Nginx verifies.

Therefore, separate **DNS resolution**, **TCP/TLS connectivity**, and **HTTP outcomes** during troubleshooting.

## 2. Two Hostname Resolution Mechanisms Easily Confused

In Nginx HTTP proxying, how you declare the destination governs **when the hostname is resolved**.

### 2.1. Static Name in `proxy_pass` or `upstream server`

Simple example:

~~~nginx
server {
    listen 80;
    server_name edge.example.test;

    location /api/ {
        proxy_pass http://api.service.internal:8080;
    }
}
~~~

Or using an upstream group:

~~~nginx
upstream api_pool {
    server api.service.internal:8080;
}

server {
    listen 80;
    server_name edge.example.test;

    location /api/ {
        proxy_pass http://api_pool;
    }
}
~~~

In **static hostname** configurations like these, Nginx typically resolves names when reading/loading config (through the running environment's system mechanism). Resulting addresses are baked into the active upstream config. **Do not assume Nginx automatically re-queries DNS whenever TTL expires** merely because a hostname appears in the upstream.

If `api.service.internal`'s IP changes from **10.20.0.11** to **10.20.0.22**, a static-name config can keep using the IP resolved at startup/reload until an appropriate update happens, such as a successful configuration reload.

**Important:** adding a **resolver** line inside `http` **does not automatically** turn static server hostnames into auto-updating DNS entries. Runtime resolution requires an explicitly supported mechanism, such as **variable `proxy_pass`** or **server ... resolve** on supported Nginx builds.

### 2.2. Name Passed via Variable in `proxy_pass`

Example:

~~~nginx
# Place directives in the right http/server/location context.
resolver 10.0.0.53 valid=30s ipv6=off;
resolver_timeout 3s;

server {
    listen 80;
    server_name edge.example.test;

    location /api/ {
        set $backend_host api.service.internal;
        proxy_pass http://$backend_host:8080$request_uri;
        proxy_set_header Host api.service.internal;
    }
}
~~~

Here **$backend_host** is a variable. When Nginx needs an IP for that name at runtime, it uses the specified **resolver** rather than relying solely on static resolution from config load. **10.0.0.53** is just an illustrative internal DNS IP; replace it with a real DNS server reachable from Nginx's environment.

**$request_uri** preserves the client-supplied URI including its query string. Variables in `proxy_pass` change URI handling relative to static `proxy_pass` with/without trailing slashes; therefore this example forwards the original URI explicitly. If Nginx rewrites the URI upstream and you want the **rewritten** URI sent instead of the original, build the URI appropriately rather than blindly copying this pattern.

Without a valid runtime resolver, requests fail with **no resolver defined to resolve**. With a resolver present yet failing to return an address, errors belong to a different class, such as **could not be resolved** or DNS timeouts.

### 2.3. Dynamic DNS Inside an `upstream` Group

Some Nginx versions/distributions support the **resolve** parameter on upstream servers, combined with a **shared memory zone** and **resolver** to watch DNS address changes:

~~~nginx
# Use only if your Nginx version/build supports server ... resolve.
# Place in the http context.
resolver 10.0.0.53 valid=15s ipv6=off;
resolver_timeout 3s;

upstream api_dynamic {
    zone api_dynamic 64k;
    server api.service.internal:8080 resolve;
}

server {
    listen 80;
    server_name edge.example.test;

    location /api/ {
        proxy_pass http://api_dynamic;
    }
}
~~~

**Verify version and edition before using.** Support for **server ... resolve** in upstreams historically varied by edition/version and evolved across releases. Never assume this config runs on an arbitrary Nginx build. If **nginx -t** reports **invalid parameter "resolve"**, **unknown directive**, or errors around **zone**, check what your installed binary supports and pick an alternative; never leave unsupported directives in place.

When supported, the benefit is maintaining a multi-peer upstream group while tracking DNS changes. Pay attention to version, resolver, shared zone, TTL, multi-IP handling, and active peer states.

## 3. Reading Error Messages: Which Stage, Which Error Class?

| Symptom | When Usually Seen | Initial Meaning | Next Check |
| --- | --- | --- | --- |
| **host not found in upstream** | **nginx -t**, startup/reload | Static name unresolvable when Nginx loads config | DNS of Nginx's environment, hostname, search domains |
| **no resolver defined to resolve ...** | While handling requests needing runtime lookup | Nginx needs runtime DNS yet lacks an appropriate resolver | Variables in `proxy_pass`, `resolver` directive |
| **... could not be resolved (3: Host not found)** | During runtime resolution | Resolver returned not found, e.g., NXDOMAIN | Name/FQDN, DNS zone, and records |
| **resolver timed out / could not be resolved ...** | When runtime DNS fails to reply | DNS did not respond in time or network path to DNS failed | DNS IP/port, routing, NetworkPolicy, `resolver_timeout` |
| **connect() failed ... while connecting to upstream** | After an IP was obtained | Failed to establish connection to backend at IP:port | Process, port, firewall, stale IP |
| **upstream timed out ...** | After picking upstream or during data transfer | Upstream connect/read/write did not complete in time | Timeouts, backend saturation, network, not just DNS |
| **no live upstreams** | Request needs a peer, none eligible | Upstream group has no currently usable servers | `max_fails`, `fail_timeout`, upstream membership, health |

These log excerpts are **illustrative patterns**, not guaranteed exact character-for-character output across every Nginx release. Always read the full **error log** line, including the phase **while connecting to upstream** and the mentioned IP/hostname.

### 3.1. "Host not found" Blocks Configuration Loading

Example:

~~~text
nginx: [emerg] host not found in upstream "api.service.internal:8080"
nginx: configuration file ... test failed
~~~

If the config declares a static-named server that fails to resolve, **nginx -t** or startup fails. When a reload fails, the already-running Nginx process **keeps serving with the old configuration**, which explains how "reload threw an error yet the site still works." That is not proof the new config was applied.

Common causes: typo in hostname, record does not exist yet, internal DNS is down, Nginx is in the wrong namespace/container, missing search suffix, or DNS temporarily returning SERVFAIL.

### 3.2. "No resolver defined" Is a Runtime Config Error, Not NXDOMAIN

Example:

~~~nginx
server {
    listen 80;
    server_name edge.example.test;

    location /api/ {
        set $target api.service.internal;
        proxy_pass http://$target:8080$request_uri;
    }
}
~~~

If Nginx needs to resolve a variable hostname at runtime without an appropriate DNS resolver, the error log reports:

~~~text
no resolver defined to resolve api.service.internal
~~~

**Primary fix:** add a **resolver** pointing to the environment's real DNS rather than waiting for DNS records to appear. Note that if the variable value matches a declared upstream group, lookup behavior differs; inspect the full config and exact execution path.

### 3.3. "Could not be resolved" Shows the Resolver Was Invoked

Example:

~~~text
api.service.internal could not be resolved (3: Host not found)
~~~

Unlike **no resolver defined**, here Nginx tried to query DNS yet received no valid address answer. Code **3** in Nginx logs typically corresponds to **Host not found** from the resolver. The name might not exist, the record wasn't created yet, or the DNS server sees a different zone than you assumed.

If DNS returns **SERVFAIL** or query packets fail/time out, troubleshoot DNS/networking rather than renaming the hostname. Never lump every **could not be resolved** together as NXDOMAIN.

## 4. Which DNS Records Determine Upstream IPs?

DNS provides several record types and metadata:

| Record / Attribute | Common Role | What to Keep in Mind with Nginx |
| --- | --- | --- |
| **A** | Hostname → IPv4 | IP can change when backends redeploy |
| **AAAA** | Hostname → IPv6 | Nginx may attempt IPv6 if DNS returns AAAA and networking supports it |
| **CNAME** | Alias to another name | Resolution follows the chain to an address record |
| **SRV** | Service discovery with target/port/priority/weight | Not automatically consumed by every `proxy_pass` or upstream declaration |
| **TTL** | Suggested valid cache duration | Actual caching depends on Nginx resolution mode and intermediate caches |
| **NXDOMAIN** | DNS says name does not exist | Distinct from a record having an IP whose backend is unhealthy |
| **SERVFAIL** | DNS server failed to process the query | Can indicate transient resolver/zone/network faults |
| **NODATA** | Name exists, yet lacks the queried record type | E.g., only A exists while client asks for AAAA |

Nginx normally uses **A/AAAA addresses** to open TCP connections to HTTP upstreams. If your service discovery uses SRV, verify version/config support for upstream SRV rather than assuming writing a hostname makes Nginx automatically parse SRV ports, priorities, and weights.

### 4.1. One Name with Multiple A/AAAA Records Does Not Mean One Peer

A DNS answer may contain:

~~~text
api.service.internal.  20  IN A  10.20.0.11
api.service.internal.  20  IN A  10.20.0.12
api.service.internal.  20  IN A  10.20.0.13
~~~

Nginx can use multiple resolved addresses for a single hostname, though peer creation, updates, and distribution depend on whether resolution is **static**, **runtime variable**, or **upstream resolve**, plus algorithm and version. Never assume three IPs always behave identically to three explicitly managed servers in an upstream group with health/failover settings.

A classic production fault occurs when just one IP in that set has expired or stopped listening, making requests **randomly succeed and return 502**. Check **all addresses** returned by DNS and compare against **$upstream_addr** in access logs.

## 5. Ordered Diagnostic Process: DNS → TCP → TLS → HTTP

Before swapping resolvers or mass-reloading, capture **one specific failing request** and work through these steps:

1. **Pinpoint the failure point:** Does Nginx fail to start/reload, or do running requests return 502/504?
2. **Find the exact upstream hostname:** from the `proxy_pass`/upstream matching the **server_name + location** that the request actually hit.
3. **Identify the resolution mechanism:** static name at load, variable name at runtime, or upstream `resolve`.
4. **Check inside Nginx's actual runtime environment:** host OS, container, or pod/namespace—never treat laptop results as proof.
5. **Verify the DNS server and answer:** distinguish A, AAAA, CNAME, NXDOMAIN, SERVFAIL, timeouts; verify which DNS was queried.
6. **Check the chosen IP:port:** network routes/firewalls, backend listener, readiness, TLS, and certificate hostname.
7. **Check caching and DNS change timing:** TTL, `valid`, last successful reload, keepalive, multiple Nginx instances.
8. **Apply the minimal fix and re-verify:** run `nginx -t` before reloading; compare logs, actual upstream IP, and HTTP status.

### 5.1. Ask "Where Did the Failure Occur?"

~~~mermaid
flowchart TD
    A["Nginx fails to proxy to backend"] --> B{"nginx -t / reload error?"}
    B -->|"Yes"| C["Check host not found at config load"]
    C --> D["Check DNS in Nginx's environment<br/>or static hostname usage"]
    B -->|"No"| E{"Error log says no resolver defined?"}
    E -->|"Yes"| F["Missing runtime resolver<br/>in the right context"]
    E -->|"No"| G{"could not be resolved<br/>or resolver timeout?"}
    G -->|"Yes"| H["Check DNS server, records,<br/>response, network, TTL"]
    G -->|"No"| I["Got upstream IP<br/>Check TCP/TLS/HTTP and peer health"]
~~~

Never disable TLS checks or open firewalls just because you see 502 before knowing whether the error lies in DNS or the connection stage.

## 6. Checking DNS in the Right Place, Against the Right Server

Suppose the hostname is **api.service.internal**, expected resolver is **10.0.0.53**, and backend port is **8080**. Substitute values matching your environment.

### 6.1. Checking the Operating System Resolver

On Linux:

~~~bash
# Lookup via NSS configuration of the current shell's environment.
getent ahosts api.service.internal

# If DNS tools are available:
dig api.service.internal A
dig api.service.internal AAAA
~~~

**getent** uses `/etc/hosts`, NSS, and other OS sources; **dig** queries DNS per DNS client config (bypassing NSS rules). Thus **getent succeeding while dig fails** is not a contradiction: the name might exist only in `/etc/hosts` or another NSS source.

Conversely, with **variable `proxy_pass` and Nginx's runtime resolver**, editing **/etc/hosts** **will not help**, because that resolver does not read `/etc/hosts`. Publish the record in the DNS server Nginx actually queries, or use an appropriate static target strategy.

### 6.2. Querying a Specific DNS Server Directly

~~~bash
# Query only; makes no changes to records.
dig @10.0.0.53 api.service.internal A
dig @10.0.0.53 api.service.internal AAAA
dig @10.0.0.53 api.service.internal CNAME

# Inspect response time, answer section, and TTL:
dig @10.0.0.53 api.service.internal A +noall +answer
~~~

When **dig @10.0.0.53** succeeds yet plain **dig** fails, the OS uses a different DNS server, or search paths/networking differ. When multiple IPs return, verify every single IP still serves the app on the right port.

The **TTL shown by `dig`** is the remaining TTL on the queried resolver, which counts down while cached. Never take a TTL number from `dig` and declare the running Nginx will switch IPs in that many seconds; identify Nginx's resolution mode first.

### 6.3. Checking Resolver Config Files and Nginx Version

~~~bash
# Inside Nginx's actual runtime environment.
cat /etc/resolv.conf

# Check version/modules and effective Nginx config.
nginx -V
sudo nginx -T
~~~

**nginx -T** prints configuration and may contain sensitive paths or secrets; run only with authorization and never post raw output publicly. Redact secrets when sharing real configs.

**/etc/resolv.conf** shows how the OS and ordinary tools resolve names; it **does not prove** Nginx's runtime resolver uses that DNS if Nginx specifies its own **resolver ...** directive.

### 6.4. Containers and Kubernetes

When Nginx runs in a container or pod, check **inside that environment**:

~~~bash
# Replace container / namespace / pod names with yours.
docker exec nginx-proxy cat /etc/resolv.conf
docker exec nginx-proxy getent ahosts api.service.internal

kubectl exec -n app-space nginx-pod -- cat /etc/resolv.conf
kubectl exec -n app-space nginx-pod -- getent ahosts api.service.internal
~~~

Not every image ships **getent**, **dig**, or a full shell; when absent, use an authorized debug pod/container instead of installing ad-hoc packages in production.

In Docker user-defined networks, **127.0.0.11** is Docker's embedded DNS **inside the container**, **not a valid default DNS for every host or Kubernetes pod**. In Kubernetes, cluster DNS comes from pod configuration—typically an internal DNS Service IP and search domains. Never paste a CoreDNS IP from unrelated docs into a real config.

An address like **127.0.0.53** may be a local stub resolver on the host; inside a container, **127.0.0.53** points to the **container's loopback**, not automatically to the host's DNS service. Verify real routing instead of guessing from `127.*` addresses.

## 7. "host not found" Errors When Loading Configuration

### 7.1. Scenario

Nginx has:

~~~nginx
upstream api_pool {
    server api.service.internal:8080;
}
~~~

Running **nginx -t** reports:

~~~text
host not found in upstream "api.service.internal:8080"
~~~

Because static hostnames resolve at load time, Nginx cannot prepare the upstream peer for the new config. Steps to take:

- Verify spelling and correct internal domain suffix.
- Ensure DNS is ready **before Nginx starts**.
- Run `getent`/`dig` **from Nginx's host/pod**, not just an admin workstation.
- If relying on search domains, test the **fully qualified domain name (FQDN)**.
- If backends change IPs without reloads, look into a runtime DNS pattern supported by your Nginx version.
- If this hostname only appears after another service boots, fix deployment ordering or service discovery rather than relying on endless master process restarts.

### 7.2. Why Doesn't Reload Apply the New Configuration?

Standard rollout sequence:

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

Reload only when validation passes. If Nginx cannot resolve a static hostname during validation/reload, the new config is rejected and **the running config stays on the old version**. Monitor the error log and reload exit status rather than assuming a listening process means new DNS was picked up.

If **Nginx fails its initial startup**, there is no prior config to keep serving—a much higher-impact outage than a failed reload on a live instance.

### 7.3. Do Not "Fix" It by Hardcoding an Arbitrary IP

Hardcoding a static IP into the upstream may get Nginx running temporarily, yet **sacrifices service discovery updates** and risks hitting the wrong backend on later deploys. Do so only with a stable IP contract, rollback plan, and network/TLS checks.

## 8. Resolver Errors During Request Processing

### 8.1. Missing Resolver

A `proxy_pass` with a variable hostname:

~~~nginx
server {
    listen 80;
    server_name edge.example.test;

    location /api/ {
        set $service_name api.service.internal;
        proxy_pass http://$service_name:8080$request_uri;
    }
}
~~~

Without an effective runtime resolver, Nginx returns **502 Bad Gateway** and logs **no resolver defined to resolve api.service.internal**.

Illustrative configuration fix:

~~~nginx
# Place in http (or server/location per version support).
resolver 10.0.0.53 valid=20s ipv6=off;
resolver_timeout 3s;

server {
    listen 80;
    server_name edge.example.test;

    location /api/ {
        set $service_name api.service.internal;
        proxy_pass http://$service_name:8080$request_uri;
        proxy_set_header Host api.service.internal;
    }
}
~~~

**resolver 10.0.0.53** only helps when that is a real, trusted DNS server reachable from **running Nginx**. Adding `resolver` will not fix misspelled hostnames or NXDOMAIN records.

### 8.2. DNS Returns No Record or SERVFAIL

When the resolver exists yet returns NXDOMAIN, NODATA, SERVFAIL, or times out, trace records and networking:

~~~text
Client calls /api/orders
   -> Nginx needs to resolve api.service.internal
   -> DNS returns error / no response
   -> Nginx has no valid IP to connect upstream
   -> Returns 502 and logs details to error log
~~~

Never raise **proxy_read_timeout** simply because Nginx returns 502 on hostname resolution: **proxy_read_timeout** governs reading responses from the upstream, not DNS query timeouts. For runtime DNS, **resolver_timeout** bounds DNS wait time, whereas missing records must be fixed in DNS.

### 8.3. Unintended IPv6 and AAAA Records

If DNS returns both A and AAAA while Nginx's environment lacks proper IPv6 routing, some connection attempts fail even though IPv4 is healthy. Example:

~~~nginx
resolver 10.0.0.53 valid=20s ipv6=off;
~~~

**ipv6=off** instructs Nginx's runtime resolver to skip AAAA lookups. This is an appropriate setting **when infrastructure is intentionally IPv4-only**, never a cover-up for broken IPv6 in a dual-stack system. For static names resolved via the OS, check actual loaded addresses and IPv6 reachability rather than assuming runtime resolver flags control every resolution path.

## 9. DNS Records Changed—Why Does Nginx Still Use the Old IP?

This is the single most important scenario with service discovery, containers, or autoscaling.

### 9.1. Stale IP Scenario

~~~text
10:00  DNS api.service.internal -> 10.20.0.11 (backend A)
10:05  Nginx loads static-name config, picks 10.20.0.11
10:15  Backend A replaced by B: 10.20.0.22
10:16  DNS api.service.internal -> 10.20.0.22
10:17  dig sees 10.20.0.22, yet Nginx keeps connecting to 10.20.0.11
~~~

In a static upstream config, this is **expected behavior**: Nginx keeps the peer resolved at the prior config load. **TTL=10s does not force static upstreams to re-query DNS after 10 seconds.**

~~~mermaid
sequenceDiagram
    participant DNS as Internal DNS
    participant N as Nginx static upstream
    participant A as Backend A (old IP)
    participant B as Backend B (new IP)
    N->>DNS: Lookup on config load
    DNS-->>N: A = 10.20.0.11
    Note over DNS,B: DNS changes: A = 10.20.0.22
    N->>A: Still tries old IP from running config
    Note over N: DNS TTL does not refresh static upstreams
    N->>DNS: Re-lookup on valid config reload
    DNS-->>N: A = 10.20.0.22
    N->>B: Connects to new IP after config applied
~~~

### 9.2. With Runtime DNS, TTL and `valid` Still Matter

With a runtime resolver, Nginx caches results per DNS validity lifetimes. The parameter:

~~~nginx
resolver 10.0.0.53 valid=15s;
~~~

**overrides cache validity** inside Nginx's resolver to the configured duration. It **does not** add auto-refreshing to static upstreams that do not use runtime resolution. Shorter TTL/`valid` switches IPs faster in runtime mode at the cost of higher DNS query load and stronger reliance on DNS uptime.

Never set **valid=1s** globally across an entire proxy just to patch one incident; weigh request rate, Nginx instance count, hostname count, DNS stability, and pod/server rollout durations.

### 9.3. DNS Caching Exists at Multiple Layers

An answer may sit in:

- The service's authoritative DNS/zone.
- Cache of the recursive DNS resolver Nginx queries.
- OS/NSS DNS cache on certain resolution paths.
- Nginx's own runtime resolver cache, if used.
- Upstream peer state loaded from static configuration.

Updating authoritative DNS **does not mean** every Nginx instance sees the new IP immediately. To locate the stale source, query the exact DNS server Nginx uses, compare lookup timestamps, and inspect **actual upstream IPs in logs**.

### 9.4. Keepalive and Already-Established Connections

With upstream keepalive enabled, Nginx reuses open connections to an old peer for a period. Even after the runtime resolver learns the new address, **an existing TCP connection cannot move mid-stream to a new IP**. DNS changes apply to **new connections**, while active requests and pooled connections wind down according to their lifecycles and timeouts.

In particular, WebSocket and gRPC streaming are long-lived sessions: DNS changes or reloads do not "migrate" an active session to another backend. Plan draining, reconnect/resume, or session recovery.

## 10. Reference Configurations by Service Characteristics

### 10.1. Case A: Upstream with Stable IPs

~~~nginx
upstream api_pool {
    server 10.20.0.11:8080 max_fails=2 fail_timeout=10s;
    server 10.20.0.12:8080 max_fails=2 fail_timeout=10s;
}

server {
    listen 80;
    server_name edge.example.test;

    location /api/ {
        proxy_pass http://api_pool;
        proxy_set_header Host $host;
        proxy_connect_timeout 3s;
        proxy_read_timeout 30s;
    }
}
~~~

Best when peer addresses are tightly controlled and stable, or deployments actively regenerate configs. No runtime DNS dependency, yet **requires a peer replacement workflow** when new backends roll out.

### 10.2. Case B: Runtime DNS via Fixed Hostname in a Variable

~~~nginx
# Example inside http { ... }.
resolver 10.0.0.53 valid=20s ipv6=off;
resolver_timeout 3s;

server {
    listen 80;
    server_name edge.example.test;

    location /api/ {
        set $fixed_backend api.service.internal;

        # Pass original client URI and query string intact.
        proxy_pass http://$fixed_backend:8080$request_uri;
        proxy_set_header Host api.service.internal;
        proxy_set_header X-Request-ID $request_id;
        proxy_connect_timeout 3s;
        proxy_read_timeout 30s;
    }
}
~~~

Suitable when the name changes IPs and the Nginx version cannot or does not use **server ... resolve** in `upstream`. Because variable `proxy_pass` has special URI rules, verify request paths and query strings. If stripping the **/api/** prefix before sending to the backend, construct the target URI explicitly rather than appending an arbitrary slash.

**Security:** **$fixed_backend** here is set by configuration, never taken from client queries or headers. Allowing users to choose target hostnames/IPs unchecked turns Nginx into an SSRF/open proxy into internal services.

### 10.3. Case C: Upstream Group Updating via DNS

~~~nginx
# Runs only on versions/editions supporting this syntax.
resolver 10.0.0.53 valid=20s;
resolver_timeout 3s;

upstream api_pool_dynamic {
    zone api_pool_dynamic 64k;
    server api.service.internal:8080 resolve;
}

server {
    listen 80;
    server_name edge.example.test;
    location /api/ {
        proxy_pass http://api_pool_dynamic;
    }
}
~~~

Benefits: routes through a real upstream group while refreshing DNS where supported. Before production rollout, verify module/version support, reachable resolver, A/AAAA handling, and draining peers; use **nginx -t** for syntax verification, then test an actual **live DNS change** in staging.

### 10.4. Case D: Kubernetes Service with ClusterIP

Suppose Nginx runs in Kubernetes and proxies to a Service:

~~~text
api-svc.app-space.svc.cluster.local -> stable ClusterIP
ClusterIP -> backend Pods whose IPs change during rollouts
~~~

If Nginx connects via a **stable ClusterIP**, Pod IP changes do not change the Service hostname's IP; Service/kube-proxy or the dataplane routes traffic to new Pods. Concerns about **stale Pod IPs** then focus on Service/endpoints rather than always blaming Nginx's DNS cache.

Conversely, with a **headless Service** or DNS returning Pod IPs directly, the A/AAAA set changes as Pods appear and disappear. If Nginx resolves statically at config load, stale Pod IPs pose a real risk; design runtime discovery or controlled config updates.

Do not hardcode one Cluster DNS IP into every manifest. Check the **pod's `/etc/resolv.conf`** and cluster DNS design, then configure Nginx's resolver accordingly.

## 11. Separating DNS Errors from 502, 504, 404, and HTTPS Errors

| Client Observes | Can It Be DNS-Related? | Additional Checks |
| --- | --- | --- |
| **502 Bad Gateway** | Yes: runtime DNS failed to find IP; also upstream TCP/protocol errors | Error log, resolver, `$upstream_addr`, backend connectivity |
| **504 Gateway Timeout** | Indirectly at service layer, usually upstream connect/read timeout | `proxy_connect_timeout`/`proxy_read_timeout`, network, DB |
| **404 Not Found** | Rarely directly a DNS error | Backend route, URI rewrite, location, vhost |
| **503 Service Unavailable** | Upstream has no live peers or backend itself returns 503 | Distinguish Nginx-generated vs. upstream status, readiness |
| **TLS certificate error** | DNS might point to wrong IP, or cert/SNI/CA is mismatched | TLS hostname, cert, `proxy_ssl_*`, and port |
| **Client timeout** | Many possible causes: network, LB, Nginx, backend, DNS | End-to-end trace, error log, deadlines |

If **`dig` returns the new IP** while **`$upstream_addr` stays on the old IP**, suspect Nginx's resolution/caching mechanism. If **`$upstream_addr` shows the new IP** while Nginx returns 502 with **connect() failed**, DNS already worked and the problem lies in the backend, port, or firewall.

### 11.1. Testing TCP and HTTP by IP Without Confusing Them with DNS

When verifying individual backend IPs in an authorized test environment:

~~~bash
# Strictly for test HTTP backends and addresses you manage.
curl -v --connect-timeout 3 http://10.20.0.11:8080/health

# Bypass DNS in curl when testing a specific hostname against a specific IP.
curl -v --resolve api.service.internal:8080:10.20.0.11 \
  http://api.service.internal:8080/health
~~~

**--resolve** overrides name/IP on the **curl client** while preserving the URL's `Host`; it **does not force a running Nginx to use that IP**. To see which IP Nginx really connects to, check Nginx's access/error logs or active sockets.

For HTTPS upstreams, preserve certificate and SNI checks; never treat **-k** as an operational fix. Valid DNS paired with an invalid backend cert remains an independent TLS error to resolve.

## 12. Logging and Observing Actual Upstream IPs

To prove Nginx is using an old IP, you need **evidence from Nginx itself**, not just a screenshot of `dig` output.

Example inside **http**:

~~~nginx
log_format upstream_dns_trace
    'rid="$request_id" '
    'host="$host" request="$request" status=$status '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time" '
    'upstream_response_time="$upstream_response_time" '
    'request_time=$request_time';

access_log /var/log/nginx/upstream-dns.log upstream_dns_trace;
error_log /var/log/nginx/upstream-dns-error.log warn;
~~~

Explanation:

- **$upstream_addr**: IP:port contacted by Nginx; on retries, can list **multiple values**.
- **$upstream_status**: response codes of those upstream attempts, when available.
- **$upstream_connect_time**: time to connect to the upstream; **not a measure of DNS lookup time**.
- **$upstream_response_time** and **$request_time**: separate slow backends from total Nginx duration.
- **error_log**: where **no resolver defined**, **could not be resolved**, **connect() failed**, and specific DNS messages appear.

**There is no universal standard Nginx HTTP variable named `$dns_lookup_time`.** Measuring DNS query latency closely requires DNS/observability tools, resolver query logs, or tracing. Never infer "fast/slow DNS" solely from `$upstream_connect_time`.

### 12.1. When Retries Happen

Example request:

~~~text
upstream_addr="10.20.0.11:8080, 10.20.0.22:8080"
upstream_status="502, 200"
status=200
~~~

This shows Nginx tried one failing IP and then succeeded on another peer. **A final 200 status does not prove both IPs are healthy**, and a failed attempt does not imply DNS failed. Inspect which peer was tried, which stage failed, request idempotency, and `proxy_next_upstream` settings.

### 12.2. Multiple Nginx Replicas Can See Different DNS State

Suppose three Nginx pods show:

~~~text
proxy-A -> upstream_addr=10.20.0.11:8080
proxy-B -> upstream_addr=10.20.0.22:8080
proxy-C -> upstream_addr=10.20.0.11:8080
~~~

A and C may still run older static configs, hold un-expired resolver caches, or point to different DNS servers. Check **each replica**, rollout times, config versions, resolver endpoints, and network namespaces. One `dig` run from `proxy-B` does not prove `proxy-A` has updated.

## 13. Lab: Verifying Three DNS Failure Layers in an Authorized Environment

This lab does not require touching production DNS. Use the illustrative hostname **api.lab.internal** on a test DNS managed by your team, or another test name fitting your lab network. Localhost ports are examples. To observe **stale DNS**, you need a **lab DNS whose A record you control**—never modify live user-facing DNS.

### 13.1. Prepare a Local Echo Backend

In a file included inside **http**, declare an echo backend:

~~~nginx
server {
    listen 127.0.0.1:19097;
    server_name _;
    default_type text/plain;

    location / {
        return 200 "backend=A; uri=$request_uri\n";
    }
}
~~~

If using another address for backend B, set up a similar second endpoint labeled **backend=B** on an IP in the same test network. Confirm TCP reachability before testing DNS changes.

### 13.2. Trigger the Missing Runtime Resolver Error

In a separate lab `server`:

~~~nginx
server {
    listen 127.0.0.1:18097;
    server_name _;

    location /api/ {
        set $lab_host api.lab.internal;
        proxy_pass http://$lab_host:19097$request_uri;
    }
}
~~~

**Only test `no resolver defined` when the lab's `http`/`server`/`location` scope lacks an inherited `resolver`**; if your main config defines a resolver at the `http` level, this location inherits it and won't reproduce the error.

~~~bash
sudo nginx -t
sudo nginx -s reload
curl -i http://127.0.0.1:18097/api/hello
~~~

When Nginx needs to resolve `api.lab.internal` via a variable with no resolver, the request returns 502 and the error log records **no resolver defined to resolve api.lab.internal**. This is a **missing runtime DNS config** error, regardless of whether a DNS record exists.

### 13.3. Add a Resolver and Observe NXDOMAIN or Success

Add inside **server** or **http**:

~~~nginx
# Replace with a real lab DNS reachable by Nginx.
resolver 10.0.0.53 valid=10s ipv6=off;
resolver_timeout 3s;
~~~

If `api.lab.internal` has no A record yet, requests return 502 and the error log shifts to **could not be resolved (3: Host not found)**. Once test DNS has an A record pointing to a reachable backend on the right port, requests return **backend=A**.

Whenever changing DNS in the lab, confirm with **dig @<DNS_LAB_IP> api.lab.internal A** or an equivalent tool and check the error log; never edit `/etc/hosts` trying to "fix" the runtime resolver.

### 13.4. Switch IPs and Compare Static vs. Runtime

To observe stale DNS:

1. Run two backends **A** and **B** on different IPs/ports with the same route and app-level service hostname.
2. Create DNS A record **api.lab.internal → IP_A** with a low TTL in lab DNS.
3. Run one test Nginx with a **static-name upstream** and another using a **runtime resolver/variable** on separate listener ports.
4. Confirm both initially hit backend A.
5. Change lab DNS to **IP_B** and verify the authoritative resolver returns `IP_B`.
6. Once runtime TTL/`valid` elapses, send requests again and check **$upstream_addr**. The runtime instance switches to `IP_B`, while the static instance keeps hitting `IP_A`.
7. Validate the static config with `nginx -t` and reload **only the lab instance**; confirm the new IP is used once the updated config takes effect.

When A and B run on separate addresses, keep both running in parallel during the test so hitting the old backend causes no downtime; afterward, restore lab DNS/config cleanly.

**Limitation:** exact timing still depends on recursive DNS caches, Nginx version, worker count, keepalive, and peer selection. TTL is a cache lifetime, not a promise that every open connection immediately jumps to the new backend.

## 14. Upstream DNS in Docker and Kubernetes: Operational Traps

### 14.1. Docker Embedded DNS

In properly configured Docker networks, containers resolve each other by service/container name using embedded DNS. Containers typically show in `/etc/resolv.conf`:

~~~text
nameserver 127.0.0.11
~~~

In that setting, a runtime Nginx config can use **127.0.0.11** if that DNS runs inside Nginx's network namespace. Never apply it verbatim on bare hosts or Kubernetes without checking.

When a backend container is recreated and gets a new IP:

- Static-name Nginx upstreams keep the old container IP until reloaded.
- Runtime resolvers discover the new IP once cached entries expire.
- To reduce risk, pair DNS/runtime discovery with controlled reloads/draining and backend readiness.

### 14.2. Kubernetes Service vs. Headless Service

A **ClusterIP Service** provides a stable address for a service, while pod IPs rotate across rollouts. Nginx connecting to a ClusterIP does not need individual pod IPs from DNS; routing to ready pods lives in Service/endpoints and the dataplane.

A **Headless Service** returns multiple pod IPs directly. Those IPs rotate rapidly, requiring an appropriate peer-refresh design in Nginx if used as upstreams.

Account for **readiness** and **termination/draining**: a pod whose DNS record still exists might not be ready yet, or a terminating pod might still carry active connections. Neither is purely a TTL problem.

### 14.3. Search Domains and Short Names

A short name like **api-svc** may resolve inside one namespace yet fail in another due to differing **search domains** and DNS policies. FQDNs like **api-svc.app-space.svc.cluster.local** make behavior explicit, though the exact domain suffix depends on your cluster.

Using an FQDN **does not remove the need to configure Nginx's `resolver`** with variable hostnames; it only clarifies which DNS name gets queried.

## 15. Security: The Resolver Is Also a Trust Boundary

DNS dictates where Nginx sends traffic, so misconfigurations create access risks:

1. **Never take arbitrary upstream hostnames/URLs from clients** and plug them into variable `proxy_pass`. That leads to SSRF or an open proxy to metadata services and private networks.
2. **Use only trusted DNS resolvers** over protected paths; internal DNS must be hardened against spoofing or unauthorized modifications.
3. **Restrict outbound networking** from Nginx: even if DNS returns an unexpected IP, firewalls/NetworkPolicies should block non-system destinations.
4. **Separate DNS name from TLS identity.** Over HTTPS between Nginx → backend, enforce certificate/hostname/SNI verification; DNS returning an IP does not authenticate the endpoint.
5. **Keep upstream allowlists tight** and protect DNS/config write access under least privilege.
6. **Never log tokens, cookies, or personal data** in access logs when diagnosing DNS. Stick to upstream IPs, statuses, request IDs, and timings.

### 15.1. Upstream TLS Must Be Verified Independently

Additional example for an organization-managed HTTPS backend:

~~~nginx
location /api/ {
    proxy_pass https://secure-api.service.internal:8443;
    proxy_ssl_server_name on;
    proxy_ssl_name secure-api.service.internal;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
}
~~~

This is an excerpt; it requires a valid CA, verification depth, and properly configured backend TLS. **proxy_ssl_verify** must be enabled deliberately wherever upstream TLS authentication is required; never disable verification to "fix" hostname errors. If DNS resolves to a wrong IP whose server holds a different certificate, TLS verification catches the mismatch.

## 16. Common Misconceptions

### 16.1. "With a 10-Second DNS TTL, Nginx Definitely Switches IPs After 10 Seconds"

**False for static-name upstreams without runtime re-resolution.** TTL never triggers re-lookups in that model. Even with a runtime resolver, `valid`, intermediate caches, and existing connections affect switch timing.

### 16.2. "Because `resolver` Is in `nginx.conf`, Every `proxy_pass` Updates DNS"

**False.** Check whether `proxy_pass` uses static names or variables, whether upstreams use `resolve`, and whether your Nginx version supports it.

### 16.3. "`getent` Succeeded, So Nginx's Runtime Resolver Will Succeed"

**Not guaranteed.** `getent` can consult `/etc/hosts`/NSS, whereas Nginx's runtime resolver queries the explicitly declared DNS server. Results match only when both follow the same source.

### 16.4. "502 Means a DNS Error"

**False.** 502 can also come from connection refused, invalid backend HTTP responses, or other upstream failures. Inspect the error log and `upstream_addr`.

### 16.5. "Raising `proxy_read_timeout` Fixes Resolver Timeouts"

**False.** Runtime DNS uses `resolver` and `resolver_timeout`. `proxy_read_timeout` governs reading data from the upstream.

### 16.6. "Changing DNS Automatically Moves Open WebSockets to the New Peer"

**False.** An open TCP/WebSocket/gRPC stream cannot change IP/peer mid-stream from DNS updates alone. Build reconnect/draining support.

### 16.7. "Disable TLS Verification or Loosen Firewalls So DNS Works"

**Unsafe.** DNS lookup, TCP connectivity, and TLS verification are three separate steps. Fix only the real root cause while preserving security boundaries.

### 16.8. "Setting `valid` Very Low Is Always Better"

**False.** Overly short TTL/`valid` increases DNS load and vulnerability to resolver hiccups. Choose a duration matching backend churn, DNS capacity, and rollout strategy.

## 17. Operational Checklist When Upstream DNS Breaks

1. Record **timestamp, hostname, URI, upstream, and config version** of affected instances.
2. Distinguish **Nginx failing to start/reload** from **running requests returning 502/504**.
3. Read the full **error log** line to classify **host not found**, **no resolver defined**, **could not be resolved**, **connect() failed**, or **timeout**.
4. Verify which **server_name/location/proxy_pass** requests actually match so you don't debug the wrong upstream.
5. Identify the resolution path: **static at load**, **runtime variable**, or **supported upstream `resolve`**.
6. Query A/AAAA through the **DNS Nginx actually uses**, from the exact container/pod/host.
7. Compare **getent** against **dig @DNS** to spot NSS, `/etc/hosts`, or DNS server differences.
8. If records return multiple IPs, test connectivity on **every IP and port**; check IPv6.
9. Inspect **TTL/`valid`, intermediate DNS caches, successful reloads, and upstream keepalive** if suspecting stale IPs.
10. In Kubernetes, check **Service/EndpointSlice, pod readiness, and headless vs. ClusterIP** per real topology.
11. Verify TCP, then TLS, then HTTP responses; never treat 502 as automatic proof of DNS failure.
12. Inspect **$upstream_addr**, **$upstream_status**, error logs, and request IDs to see which peer Nginx actually called.
13. When changing config, run **nginx -t** first and reload carefully; verify which instances applied it.
14. Test against simulated DNS/backends in staging before altering production records or resolvers.
15. Monitor after the fix: 502/504 rates, resolver errors, latency, peer distribution, rollouts, and long-lived connections.

**Do not mask symptoms by mass-reloading Nginx instances repeatedly** before confirming DNS is healthy: static configs can keep failing to load and destabilize runtime behavior unnecessarily.

## 18. Practice Exercises

### Scenario A — `host not found` During `nginx -t`

Nginx declares:

~~~nginx
upstream api_pool {
    server api.internal.example.test:8080;
}
~~~

`nginx -t` fails with **host not found in upstream**. Determine:

- Does this error occur at config load time or request processing time?
- Is merely adding `resolver` enough if the upstream remains a static name?
- In which environment must DNS be verified?
- When reload is rejected, does the running Nginx instance stop serving automatically?

### Scenario B — `no resolver defined` at Runtime

Inside a location, Nginx uses:

~~~nginx
set $backend api.internal.example.test;
proxy_pass http://$backend:8080$request_uri;
~~~

Requests return 502 and the error log says **no resolver defined**. Write a minimal `resolver` configuration using a provided test DNS server, and explain why adding a record to `/etc/hosts` does not fix runtime DNS.

### Scenario C — DNS Changed, Yet `upstream_addr` Is Still Old

At 10:00, the backend is at `IP_A`; at 10:05 DNS switches to `IP_B`, and an admin's `dig` sees `B`. Nginx still logs `upstream_addr=IP_A`.

**Requirement:** Compare the hypotheses of static upstream, resolver cache `valid`/TTL, multiple Nginx replicas, and keepalive connections; propose tests distinguishing each hypothesis.

### Scenario D — A Record Exists, Yet Still 502

DNS returns **10.20.0.11**, and Nginx logs **connect() failed (111: Connection refused)** to **10.20.0.11:8080**.

**Requirement:** Is DNS still the primary fault? In what order will you check backend listener, port, readiness, and firewall? Why won't changing `valid=1s` fix `connection refused`?

### Scenario E — Only One of Three IPs Is Broken

DNS returns three A records for the same hostname. One old backend shut down while its record wasn't removed yet. Clients report intermittent errors.

**Requirement:** Query all records, probe each IP with protocol-appropriate tools, inspect `$upstream_addr`, and propose a safe rollout/record-update procedure.

### Scenario F — Docker and Kubernetes

Nginx runs in a container. On the host, **getent** succeeds; inside the container, **dig** fails. An operator wants to copy **resolver 127.0.0.53** from the host into the container.

**Requirement:** Explain network namespace boundaries, inspect `/etc/resolv.conf` inside the container, and contrast Docker embedded DNS with Kubernetes cluster DNS.

### Scenario G — Client-Supplied Runtime Hostname

A team proposes:

~~~nginx
# UNSAFE: client can control proxy destination.
set $destination $arg_target;
proxy_pass http://$destination;
~~~

**Requirement:** Analyze SSRF, DNS rebinding/open proxy risks, and propose a `map`/allowlist of system-managed targets paired with egress network policies.

### Scenario H — DNS Changes During Long WebSocket Sessions

WebSocket backend A serves thousands of clients while DNS switches to backend B. Existing connections stay on A while new connections go to B.

**Requirement:** Is this necessarily a DNS cache bug? Explain why TCP connections do not automatically change peers and propose draining, reconnects, and session storage/offsets for safe cutover.

### Self-Check Questions

1. At which stage does **host not found in upstream** differ from **no resolver defined to resolve**?
2. Why do hostnames in static upstreams not update automatically on TTL expiration?
3. What runtime needs do **resolver** and **resolver_timeout** serve in Nginx?
4. Which resolution mechanisms are affected by **valid=20s**, and which are not?
5. When does **server ... resolve** require checking version/module support and shared zones?
6. What is the difference between **getent ahosts** and **dig @DNS**?
7. Why does DNS working on a laptop not prove DNS works inside a pod?
8. How do A, AAAA, CNAME, TTL, and SRV differ in purpose?
9. If DNS returns the new IP yet **$upstream_addr** remains the old IP, what hypotheses must be checked?
10. If **$upstream_addr** shows the new IP with **connect() failed**, what should you check next?
11. Why does **proxy_read_timeout** not fix a resolver timeout?
12. How does a ClusterIP Service differ from a headless Service regarding the risk of Nginx holding stale pod IPs?
13. Why is **$upstream_connect_time** not the DNS lookup duration?
14. Does an open WebSocket automatically switch IPs when a DNS record changes?
15. Why must clients never arbitrarily decide the hostname in `proxy_pass`?
16. Beyond resolving the right IP, what does Nginx need to verify an HTTPS upstream?
17. Why can 502 counts spike even when `dig` shows valid DNS?
18. What signs show an Nginx reload has not applied the new configuration?

**Conclusion:** diagnosing upstream DNS starts by asking **"Does Nginx resolve this name when loading config or when processing requests?"** From there, separate **host not found**, **no resolver defined**, **DNS error/timeout**, and **changed record with stale peer**. Check inside the exact namespace/container, query the right DNS server, compare logged upstream IPs with live records, isolate DNS from TCP/TLS/HTTP errors, and use the dynamic DNS mechanism supported by your Nginx version. The goal is not increasing reloads or blindly shrinking TTLs, but maintaining accurate routing and high availability as backends change.
