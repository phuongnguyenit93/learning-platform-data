# Using `resolve` in `upstream` and Checking Version, `zone`, and Support Conditions

## 1. The Problem: Backend Changes IP, Yet Nginx Keeps Calling the Old Address

In the **NETWORK_PROXY_NGINX** module, Nginx acts as a web server and reverse proxy combining virtual hosts, locations, upstreams, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and backend troubleshooting. When backends run in containers, VMs, or orchestrators, **the service name can stay fixed while its IP changes**. That is why understanding Nginx's exact DNS resolution mechanics is essential.

Suppose an HTTP API is published under an internal DNS name:

~~~text
api.internal.example:8080

Before rollout: A api.internal.example = 10.20.1.11
After rollout:  A api.internal.example = 10.20.1.27
~~~

Nginx connects to **10.20.1.11** at startup, then that backend is replaced during a rollout. If Nginx only resolved DNS at configuration load and has no update mechanism, new requests keep trying the old IP and trigger **502**, **504**, or timeouts.

A common configuration:

~~~nginx
http {
    upstream api_pool {
        server api.internal.example:8080;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_pass http://api_pool;
        }
    }
}
~~~

**A DNS name in an upstream server does not automatically make Nginx re-query DNS when records change.** Actively tracking address changes requires an appropriate combination of **resolve**, **resolver**, and **zone**, along with verifying that your Nginx build actually supports them.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **DNS resolution at config load** from **dynamic resolution while Nginx is running**.
2. Explain the distinct roles of **server ... resolve**, **resolver**, **zone**, **valid**, and **resolver_timeout**.
3. Verify Nginx version, build/edition, and support conditions using **nginx -V** and **nginx -t**.
4. Write an HTTP upstream that tracks changing **A/AAAA** records without reloading just to pick up new IPs.
5. Understand interactions with multiple DNS IPs, load balancing, upstream state, timeouts, and failover.
6. Test in a lab environment by switching DNS records and comparing **$upstream_addr**, logs, and DNS answers.
7. Recognize limitations around DNS TTL, update lag, DNS security, containers/Kubernetes, and upstream TLS.

## 2. DNS Name, Upstream Group, and Connection Address Are Three Different Things

Consider the request:

~~~http
GET /api/orders/42 HTTP/1.1
Host: shop.example.test
~~~

Configuration:

~~~nginx
upstream orders_pool {
    server api.internal.example:8080;
}

server {
    listen 8080;
    server_name shop.example.test;

    location /api/ {
        proxy_set_header Host $host;
        proxy_pass http://orders_pool;
    }
}
~~~

The names/addresses here serve distinct purposes:

| Component | Example | Meaning |
| --- | --- | --- |
| Host accessed by client | **shop.example.test** | Used by Nginx for virtual host matching, HTTP `Host`, and forwarded to the app if configured. |
| Upstream group name | **orders_pool** | Logical identifier inside Nginx's config file. |
| Backend DNS name | **api.internal.example** | Resolved into one or more IP addresses. |
| Final endpoint | **10.20.1.11:8080** | Address and port where Nginx opens a TCP connection. |

Nginx does not require the upstream name **orders_pool** to exist as a DNS record. That name exists in the configuration to be referenced by **proxy_pass http://orders_pool;**.

Changing **api.internal.example**'s IP does not necessarily change the client's HTTP `Host` or the URI the backend receives. These are independent decisions: **connection target**, **HTTP headers**, and **forwarded path**.

## 3. Two DNS Resolution Mechanisms to Distinguish

### 3.1. Static DNS Name in `upstream`

~~~nginx
upstream static_pool {
    server api.internal.example:8080;
}
~~~

In standard static upstream hostname configurations, Nginx resolves the name when loading configuration. If DNS returns multiple IPs, Nginx can use them as multiple backend addresses.

However, when DNS changes **after the configuration is loaded**, a **server** directive like this does not continuously update the address set. A successful reload can make Nginx re-resolve the name under the config-load mechanism.

### 3.2. Dynamic DNS Monitoring with `server ... resolve`

~~~nginx
http {
    resolver 10.20.0.53 valid=30s;

    upstream dynamic_pool {
        zone dynamic_pool 128k;
        server api.internal.example:8080 resolve;
    }
}
~~~

In a supported configuration:

- **resolve** tells Nginx to monitor IP address changes for the backend name.
- **resolver** specifies the DNS server Nginx uses for the required resolution operations.
- **zone** provides shared memory for the upstream group's config and runtime state, which is a mandatory prerequisite for **resolve**.
- When DNS results change, Nginx can update backend addresses in the group **without needing a restart or reload just to pick up the new IP**.

**10.20.0.53** is an illustrative DNS address. Learners must replace it with a resolver genuinely reachable from where Nginx runs; **internal.example** names are also fictional lab names.

### 3.3. Timeline of a Rollout

~~~mermaid
sequenceDiagram
    participant D as Internal DNS
    participant N as Nginx with resolve
    participant A as Backend 10.20.1.11
    participant B as Backend 10.20.1.27
    Note over D,N: Initially DNS A = 10.20.1.11
    N->>D: Resolve api.internal.example
    D-->>N: 10.20.1.11, TTL
    N->>A: HTTP request
    A-->>N: HTTP response
    Note over D: Rollout switches A = 10.20.1.27
    Note over N: Wait for cache/TTL and refresh cycle
    N->>D: Re-query when due
    D-->>N: 10.20.1.27, TTL
    N->>B: New HTTP request
    B-->>N: HTTP response
~~~

This is a conceptual diagram: **it does not mean Nginx queries DNS per request**, nor does every request right after the DNS record changes immediately route to the new IP. Switch timing depends on DNS cache validity, backend status, and runtime mechanics.

### 3.4. Comparison Table

| Question | Static Upstream Hostname | Hostname with **resolve** |
| --- | --- | --- |
| Uses DNS to find IPs? | Yes, when loading configuration | Yes, via runtime resolver |
| Tracks A/AAAA changes automatically at runtime? | No via dynamic resolve mechanism | Yes, when support conditions are met |
| Requires **zone**? | Not required solely for static upstream | **Required** |
| Requires **resolver** directive for this mechanism? | Not needed for load-time lookup | **Required** |
| Supported in every version? | Static hostname support has existed long-term | **No**; must check version/edition/build |
| Guarantees zero disruption on DNS change? | No | Also **no**; DNS updates do not equal health checks or live migration |
| Does Nginx know whether the backend response is logically valid? | No | No |

## 4. The Most Critical Prerequisite: Nginx Version and Edition

Do not copy **server ... resolve** into production configs before knowing **what your running binary supports**.

### 4.1. Key Version Milestones to Remember

According to official Nginx documentation and release notes:

- The **resolve** parameter on **server** in HTTP upstreams existed earlier, yet **prior to Nginx 1.27.3 was only available in commercial NGINX Plus**.
- Starting with **Nginx Open Source 1.27.3** (released **November 26, 2024**), **server ... resolve** is included in the open-source edition.
- Placing **resolver** and **resolver_timeout** **directly inside `upstream`** was also brought into the Nginx Open Source branch starting in **1.27.3**.
- The HTTP upstream **zone** directive was introduced in **1.9.0**, so having `zone` alone **does not mean** the binary supports `resolve`.

Thus, **Nginx OSS 1.26.x** supports **zone** yet **rejects the `resolve` parameter** in HTTP upstreams. An older NGINX Plus release may support `resolve` under commercial licensing rules.

**Do not treat Nginx Open Source, NGINX Plus, and custom-patched distro packages as identical.** The actual version, package, and binary running the service determine available features. Published release notes are only the first step; running **nginx -t** on your real config remains essential.

### 4.2. How to Check

~~~bash
# Print version info.
nginx -v

# Print version, config path, and build flags.
nginx -V

# Validate syntax, contexts, and full config validity.
sudo nginx -t

# Print merged config including includes when diagnosing.
sudo nginx -T
~~~

**nginx -V** writes to stderr; to capture both stdout and stderr in one stream while testing:

~~~bash
nginx -V 2>&1
~~~

In Docker/Kubernetes, run checks **inside the actual Nginx container/image**. Having Nginx 1.27.3 on an admin laptop does not prove production containers run the same binary.

If the service uses custom Nginx paths or multiple binaries coexist, verify **both your check command and the serving process point to the same binary**. Do not rely on command output from a different environment.

### 4.3. Signs of an Unsupported Version

On an Nginx OSS build that does not support **resolve** in upstreams, **nginx -t** typically fails with:

~~~text
nginx: [emerg] invalid parameter "resolve" in ...
nginx: configuration file ... test failed
~~~

Exact wording depends on version and config location. If you see **"resolver" directive is not allowed here**, check **version and context**: placing `resolver` inside `upstream` is a separate capability from `resolver` at the `http` level.

Never try to "fix" it by deleting **zone** while keeping **resolve**. Verify all three components, then pick an approach compatible with your running binary.

## 5. Three Mandatory Components for Dynamic DNS in `upstream`

### 5.1. `server <host>:<port> resolve`

~~~nginx
upstream app_pool {
    zone app_pool 128k;

    server api.internal.example:8080 resolve;
}
~~~

**resolve** is a parameter on **server** inside `upstream`, not a standalone directive in `location`. It only applies when the backend address is a **name needing DNS resolution**, not a fixed IP literal.

**Wrong intent:**

~~~nginx
upstream app_pool {
    # Monitoring DNS makes no sense for a fixed IP.
    server 10.20.1.11:8080;
}
~~~

Using IP literals makes sense when backends truly have static addresses. When the goal is tracking changes to a name, keep the hostname on `server` and add supported `resolve`.

### 5.2. `zone <name> <size>`

~~~nginx
upstream app_pool {
    zone app_pool 128k;
    server api.internal.example:8080 resolve;
}
~~~

**zone** allocates a shared memory region holding the upstream group's configuration and runtime state, shared among workers within **a single Nginx instance**. Updating the peer list when DNS changes requires mutable data structures shared across workers.

What `zone` **does not** do:

- Does not query DNS by itself.
- Does not create active HTTP health checks by itself.
- Does not replicate application session data across backends.
- Does not synchronize state across two separate Nginx containers, pods, or VMs.
- Does not "migrate" existing keepalive connections to a new IP.

**128k** is an illustrative size, not a rigid requirement. Peer count, returned records, and enabled features affect memory usage. If **nginx -t** or runtime logs complain about insufficient allocation, inspect the error and size accordingly.

### 5.3. `resolver <DNS-server>`

Declaration in **http**:

~~~nginx
http {
    resolver 10.20.0.53 valid=30s ipv6=off;

    upstream app_pool {
        zone app_pool 128k;
        server api.internal.example:8080 resolve;
    }
}
~~~

Declaration **directly inside `upstream`** on supported builds (Nginx Open Source **1.27.3+**):

~~~nginx
http {
    upstream app_pool {
        zone app_pool 128k;
        resolver 10.20.0.53 valid=30s ipv6=off;
        resolver_timeout 5s;

        server api.internal.example:8080 resolve;
    }
}
~~~

Key distinctions:

- **resolver** in **http** can serve multiple appropriately configured upstream groups.
- **resolver** inside **upstream** binds to that specific group; support here depends on version/edition.
- **resolver** in **server** or **location** applies per HTTP core context rules, such as variable `proxy_pass` cases. Do not assume a `resolver` declared inside an arbitrary `location` is used by a separate `upstream` group.
- **resolver_timeout** governs name-lookup timeout under the resolver mechanism, **distinct** from **proxy_connect_timeout** when opening a connection to a backend IP.

If your environment has multiple valid DNS servers, list them in `resolver`. They must be reachable from Nginx and protected per network policy.

### 5.4. Minimum Trio

~~~nginx
http {
    resolver 10.20.0.53 valid=30s;

    upstream app_pool {
        zone app_pool 128k;
        server api.internal.example:8080 resolve;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_pass http://app_pool;
        }
    }
}
~~~

**Only when version supports it + `zone` is present + `resolver` is present + DNS name resolves** does Nginx have everything needed to maintain upstream addresses via dynamic DNS. The backend must still listen on the right port with valid routing and protocol.

## 6. Practical Example: Reverse Proxy Supporting Changing DNS

This example uses an upstream combining a dynamic backend with a static-IP standby/peer.

~~~nginx
worker_processes auto;

events {
    worker_connections 2048;
}

http {
    # Replace with managed internal DNS resolver.
    resolver 10.20.0.53 valid=20s ipv6=off;
    resolver_timeout 5s;

    log_format dns_upstream
        'client=$remote_addr host=$host request="$request" '
        'status=$status upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'connect=$upstream_connect_time '
        'response=$upstream_response_time '
        'total=$request_time';

    upstream api_pool {
        zone api_pool 256k;
        least_conn;

        # Addresses updated from DNS on change.
        server api.internal.example:8080 resolve max_fails=2 fail_timeout=10s;

        # Static IP in lab example; not an automatic DNS fallback.
        server 10.20.1.99:8080 max_fails=2 fail_timeout=10s;
    }

    server {
        listen 8080;
        server_name gateway.example.test;

        access_log /var/log/nginx/dns-upstream.log dns_upstream;

        location = /health {
            default_type text/plain;
            return 200 "nginx-ok\n";
        }

        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 3s;
            proxy_read_timeout 30s;

            proxy_next_upstream error timeout http_502 http_503 http_504;
            proxy_next_upstream_tries 2;

            proxy_pass http://api_pool;
        }
    }
}
~~~

**Assumptions of this example:** Nginx supports **resolve**, DNS **10.20.0.53** serves **api.internal.example**, backends listen for HTTP on **:8080**, addresses are routable, and log paths are writable.

**Do not treat `server 10.20.1.99` as a backup server in the snippet above.** Both `server` lines are active peers sharing traffic under **least_conn**. If you want a standby server that receives requests only when primary peers are unavailable, investigate and verify the **backup** parameter and its compatibility with your algorithm/version.

### 6.1. When DNS Returns Multiple A Records

Suppose DNS returns:

~~~text
api.internal.example.  30 IN A  10.20.1.21
api.internal.example.  30 IN A  10.20.1.22
api.internal.example.  30 IN A  10.20.1.23
~~~

One hostname corresponding to multiple IP addresses can create **multiple peers** in the upstream. When DNS results change, Nginx updates the peer set managed by **resolve**.

This **does not prove all three IPs are healthy**. If one IP fails to connect, Nginx handles it according to failure conditions, retries, and peer state. DNS records also do not reflect actual CPU or connection load on each backend.

### 6.2. Algorithm Selection

Methods such as default round robin or **least_conn** still determine peer selection within the current address set. **resolve** updates the address set; it is **not a new load-balancing algorithm**.

If using **ip_hash** or **hash ... consistent**, changing the DNS-resolved address set can remap keys to different peers. "No reload needed" does not mean session affinity stays unchanged or open WebSockets automatically move to new IPs.

### 6.3. Open Connections

An established HTTP keepalive connection, WebSocket, or streaming response to an old IP is not guaranteed to **automatically switch to a new IP** when DNS changes. Dynamic DNS primarily governs routing of **subsequent connections or requests** per upstream module behavior.

If the old backend is terminated the moment DNS changes, active connections can drop. Rollouts require draining windows, readiness checks, graceful shutdown, and application-level reconnect support.

## 7. DNS TTL, `valid`, and `resolver_timeout`

Three concepts frequently confused:

| Concept | Example | Role |
| --- | --- | --- |
| **DNS record TTL** | 30 seconds | Provided by DNS response; valid cache duration per DNS protocol. |
| **resolver ... valid=20s** | 20 seconds | Lets Nginx override how long DNS answers stay valid in its resolver cache. |
| **resolver_timeout 5s** | 5 seconds | Bounds name-resolution wait time, **not** how long a backend IP is retained. |

By default, the Nginx resolver uses the **DNS answer's TTL** to determine cache lifetime. The **valid** parameter overrides that duration.

Example:

~~~nginx
resolver 10.20.0.53 valid=30s ipv6=off;
resolver_timeout 5s;
~~~

Never describe **valid=30s** as "Nginx queries DNS every 30 seconds per request." It is a **cache validity period**; fresh queries run when lookup/refresh is triggered by the resolver mechanism. Changes on the DNS server may not become visible to Nginx while the old result remains valid.

### 7.1. When `valid` Is Too Long

If backends rotate IPs rapidly while Nginx considers old answers valid for too long, new requests keep hitting stale IPs. A **valid** value longer than the real TTL keeps address data cached longer than discovery intended.

### 7.2. When `valid` Is Too Short

Short values help Nginx pick up changes sooner, at the cost of higher DNS query rates, greater resolver dependency, and operational pressure. If internal DNS gets overloaded or interrupted, a system constantly needing lookups can suffer connection/routing errors.

**There is no universal optimal TTL.** Choose based on rollout speed, system-provided TTLs, DNS SLA, backend draining capacity, and Nginx instance count.

### 7.3. A/AAAA and IPv6

The Nginx resolver can query both **A (IPv4)** and **AAAA (IPv6)**. When the environment lacks functional IPv6 paths:

~~~nginx
resolver 10.20.0.53 ipv6=off;
~~~

instructs Nginx's resolver to request only IPv4 addresses in applicable contexts. Do not disable IPv6 unconditionally: if backends rely on IPv6, this drops needed addresses. Similarly, **ipv4=off** targets IPv6-only environments on supported versions.

### 7.4. DNS Failures and Empty Results

DNS can return NXDOMAIN, empty A/AAAA answers, error responses, or timeouts. When no usable backend address is available, Nginx may be unable to pick a peer and return a gateway error; exact details depend on the DNS outcome, caching, configuration, and version.

**resolve is not an "indefinitely keep old IPs when DNS dies" feature.** DNS error handling must be tested under resolver loss, IP changes, and unhealthy backends. Monitor both DNS failures and upstream connection errors rather than merely counting HTTP 502s.

## 8. One DNS Name with Multiple IPs Is Not a "Perfect" DNS Load Balancer

Suppose service **catalog.internal.example** has two replicas:

~~~text
A catalog.internal.example = 10.20.2.21
A catalog.internal.example = 10.20.2.22
~~~

Resolving multiple addresses lets Nginx create corresponding peers. Yet stability still depends on:

- **Does DNS accurately reflect currently serving replicas?**
- What are the TTL and the lag until Nginx sees changes?
- Is a backend truly healthy and ready when its record appears?
- How does Nginx handle failed connections, timeouts, and retries?
- When a record is removed, are open connections drained?
- Do multiple Nginx instances consume DNS answers at staggered times?

With container orchestrator service discovery, distinguish **DNS returning a single Service VIP** from **DNS returning individual endpoint/pod IPs**. Only the second case exposes individual backend replicas to Nginx via multiple IPs. A VIP continues load balancing at the network layer behind it, while Nginx sees just one upstream address.

**Do not assume** using **resolve** automatically makes Nginx see every pod, exclude unready pods, and load-balance by CPU. Understand your specific platform's DNS semantics.

## 9. Docker, Kubernetes, and Deployment Environments

### 9.1. Docker: The DNS Resolver Must Be in the Right Network Namespace

When Nginx runs in a container on a Docker user-defined network, service/container names resolve via internal DNS. A common example is **127.0.0.11**, though that **is not a universal DNS address for every Nginx or network**.

~~~nginx
http {
    # Illustrative only when the container actually has this resolver.
    resolver 127.0.0.11 valid=10s ipv6=off;

    upstream api_pool {
        zone api_pool 128k;
        server api:3000 resolve;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_pass http://api_pool;
        }
    }
}
~~~

This config only makes sense if hostname **api** resolves and port **3000** serves the app on a network visible to Nginx. **127.0.0.1** inside the Nginx container is not the backend of another container.

With Docker Compose, a service name resolves via the environment's DNS; still check record types and behavior as replicas are created/destroyed. Never assume every Compose driver or deployment mode returns identical replica IPs for a service name.

### 9.2. Kubernetes: Service DNS vs. Headless Services Differ

In Kubernetes, a DNS name like:

~~~text
api.default.svc.cluster.local
~~~

usually refers to a Service. With a **ClusterIP Service**, DNS returns the Service's VIP and Kubernetes networking distributes traffic to pods behind it. **resolve** then tracks the VIP; if the VIP never changes, Nginx sees no per-pod updates from that record.

With a **Headless Service**, DNS can return the addresses of eligible endpoints/pods. As endpoints change, **resolve** can update multiple IPs, though you must understand readiness, TTL, DNS response size limits, and networking.

Never assume example names, namespaces, or VIPs exist in a real cluster. Configure the DNS server for Nginx inside a pod from actual cluster details, and ensure network policies permit both DNS queries and backend connections.

### 9.3. A VM or Bare Metal Host

On VMs/bare metal, you can use organizational internal DNS:

~~~nginx
resolver 10.20.0.53 valid=30s;
~~~

The DNS server must be able to answer from Nginx's network; **getent hosts** succeeding through the OS resolver does not guarantee a DNS server specified in **resolver** also works. Always cross-check **OS DNS** against **Nginx's runtime DNS**.

## 10. Distinguishing `resolve` in `upstream` from Variable `proxy_pass`

Two patterns are often conflated.

### 10.1. Using `resolve` with an Upstream Group

~~~nginx
http {
    resolver 10.20.0.53 valid=30s;

    upstream app_pool {
        zone app_pool 128k;
        server api.internal.example:8080 resolve;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_pass http://app_pool;
        }
    }
}
~~~

Conceptual advantages:

- Keeps backends inside an explicitly declared **upstream group**.
- Uses supported peer selection, weights, and upstream failure/state limits.
- Tracks hostname IP changes right inside the group when the version supports **resolve**.

### 10.2. Using a Variable in `proxy_pass`

Another pattern invoking the runtime resolver:

~~~nginx
http {
    resolver 10.20.0.53 valid=30s;

    server {
        listen 8080;

        location /api/ {
            set $target "api.internal.example:8080";

            proxy_set_header Host $host;
            proxy_pass http://$target;
        }
    }
}
~~~

When **proxy_pass** contains a variable, Nginx resolves the dynamically evaluated hostname via **resolver** if it does not match a declared upstream group. This pattern has distinct resolution rules and **special URI rules when `proxy_pass` combines paths with variables**.

**Do not treat the two approaches as fully equivalent.** Putting a variable in `proxy_pass` does not give you an upstream group with servers, weights, and shared peer health like the first config. When balancing across replicas and managing peer state, an upstream group with **zone + resolve** expresses intent far more clearly when supported by your version.

### 10.3. Be Careful with URIs

~~~nginx
location /api/ {
    proxy_pass http://app_pool;
}
~~~

Normally preserves the original URI when no replacement URI is given and no rewrite ran.

~~~nginx
location /api/ {
    proxy_pass http://app_pool/;
}
~~~

With prefix location **/api/** and replacement URI **/** in `proxy_pass`, the backend normally receives the path without the **/api/** prefix.

When **proxy_pass contains variables**, URI construction rules differ significantly: a URI specified in the directive can be forwarded **verbatim** instead of replacing the prefix as clients expect. Avoid blindly adding a trailing **/** or URI variables out of habit; inspect the actual request path arriving at the backend.

## 11. Load Balancing, Peer Health, and Error Handling Remain Separate Tasks

**resolve** answers **which IP addresses a target currently has in DNS**, not whether those addresses serve the application properly.

Example:

~~~nginx
http {
    resolver 10.20.0.53 valid=15s;

    upstream app_pool {
        zone app_pool 256k;

        server api.internal.example:8080 resolve
               max_fails=2 fail_timeout=10s;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_next_upstream error timeout http_502 http_503 http_504;
            proxy_next_upstream_tries 2;

            proxy_connect_timeout 3s;
            proxy_read_timeout 30s;

            proxy_pass http://app_pool;
        }
    }
}
~~~

Key limitations:

1. DNS can return a new IP before the backend is fully ready.
2. **max_fails/fail_timeout** are passive failure tracking triggered by unsuccessful attempts counted by Nginx, not active health checks.
3. With only one peer available, retries cannot conjure another backend; moreover, single-server groups follow special rules for marking failures.
4. Once a request body has streamed to a backend or response headers reached the client, Nginx may be unable to try another backend.
5. Side-effecting POST/PATCH calls need idempotency design; enabling retries on statuses carelessly can create duplicate transactions.

### 11.1. What About Keepalive and WebSocket?

Existing upstream connections have their own lifecycles. If DNS IPs change:

- New requests can select peers from the updated address set once Nginx refreshes.
- Old keepalive connections, active WebSockets, or gRPC streams will not survive if the old pod shuts down.
- There is no mechanism to seamlessly move an open WebSocket stream to a new backend while keeping session state intact.
- Coordinate rolling deployments, graceful draining, and client/app reconnect/resume logic.

For **grpc_pass**, consult the gRPC upstream module rules and HTTP/2 configuration; never blindly copy HTTP **proxy_pass** settings into a gRPC location assuming identical behavior.

## 12. Upstream TLS, SNI, and DNS: Avoid Confusing Three Names

When Nginx connects to an HTTPS backend by DNS name:

~~~nginx
http {
    resolver 10.20.0.53 valid=30s;

    upstream secure_api {
        zone secure_api 128k;
        server api.internal.example:8443 resolve;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_pass https://secure_api;

            # HTTP Host received by the backend.
            proxy_set_header Host api.internal.example;

            # TLS name used for SNI and certificate verification.
            proxy_ssl_server_name on;
            proxy_ssl_name api.internal.example;
            proxy_ssl_verify on;
            proxy_ssl_trusted_certificate /etc/nginx/trust/internal-ca.pem;
        }
    }
}
~~~

This example assumes the backend has a valid certificate for **api.internal.example**, signed by the CA in **internal-ca.pem**, and the Nginx process can read that file. With URL **https://secure_api**, the upstream group name **secure_api** is not necessarily the name in the backend's certificate. Therefore **proxy_ssl_name** is set explicitly to verify the real DNS name.

Distinction:

| Name / Data | Role |
| --- | --- |
| **api.internal.example** on upstream server | Name resolved by DNS into IP(s) to connect to. |
| **secure_api** | Internal Nginx upstream group name. |
| **Host: api.internal.example** | HTTP `Host` header sent to the backend app. |
| **proxy_ssl_name api.internal.example** | TLS name used for certificate validation/SNI when enabled. |
| **10.20.1.27** | Actual IP Nginx can connect to. |

**Updating IPs does not replace verifying server identity.** Internal DNS does not prove the backend is legitimate or holds a valid certificate. Never disable **proxy_ssl_verify** in production to mask certificate errors.

## 13. Security of the Resolver and Backend Names

Because Nginx uses DNS to choose connection targets, the resolver must be treated as part of your **trust boundary**.

### 13.1. Use a Trusted DNS Server

Nginx documentation recommends using a resolver on a protected internal network to reduce DNS spoofing risks. Control DNS servers, network ACLs, record modification permissions, and monitoring.

If an untrusted actor can change a backend's A/AAAA records to another IP, Nginx could transmit request payloads, `Authorization` headers, or sensitive content to an unintended destination. Upstream TLS with hostname verification helps mitigate service impersonation when properly deployed.

### 13.2. Avoid Arbitrary Client-Controlled Hostnames

Never take **Host**, query parameters, or arbitrary headers and plug them straight into `proxy_pass` to resolve IPs and connect to backends:

~~~nginx
# UNSAFE example if $http_x_target_host is client-controlled.
# proxy_pass http://$http_x_target_host;
~~~

This introduces **SSRF** risks or proxies requests to unintended internal addresses. Backend lists should be managed by configuration or trusted service discovery; if dynamic service selection is required, enforce an allowlist and destination/address validation policies.

### 13.3. DNS Pinning and Changed Addresses

A system that validates hostnames yet allows DNS to change to forbidden IPs remains vulnerable if you do not control **which network ranges backends are permitted to connect to**. **resolve** does not filter private/public IPs per application security policy on its own. Where needed, enforce egress controls at the network/container level alongside TLS verification.

## 14. Lab: Testing IP Updates Without Reloading Nginx

This lab demonstrates the difference between static upstreams and upstreams with **resolve**. Steps describe a **self-managed** environment and do not require altering production DNS records.

### 14.1. Prerequisites

- An **Nginx binary supporting `resolve` in HTTP upstreams**. For Open Source, verify at least **1.27.3** or newer compatible releases; for NGINX Plus, verify package capabilities.
- A lab DNS server reachable from Nginx, e.g., **10.20.0.53**.
- Hostname **api.lab.internal** with a modifiable **A** record.
- Two real or simulated HTTP backends listening on port **9000** at IPs **10.20.1.11** and **10.20.1.27**.
- Both backends return an easily identifiable string like **backend=old** and **backend=new** at **/whoami**.
- Working listeners, firewalls, log filesystem paths, and permissions.

Diagram:

~~~text
                         DNS: api.lab.internal
                           A = 10.20.1.11
                                  |
                                  v
curl --> Nginx :8080 --> 10.20.1.11:9000  (old)
                    \-> 10.20.1.27:9000  (new, after DNS change)
~~~

Addresses **10.20.0.53**, **10.20.1.11**, and **10.20.1.27** are internal examples. Use actual addresses assigned in your lab. If you lack control over DNS or backends, you can study the walkthrough without executing the DNS-change steps.

### 14.2. Lab Nginx Configuration

~~~nginx
worker_processes 2;

events {
    worker_connections 1024;
}

http {
    # Lab-managed DNS.
    resolver 10.20.0.53 valid=5s ipv6=off;
    resolver_timeout 2s;

    log_format dns_lab
        'request="$request" status=$status '
        'upstream="$upstream_addr" upstream_status="$upstream_status" '
        'connect="$upstream_connect_time" total=$request_time';

    upstream dynamic_nodes {
        zone dynamic_nodes 128k;
        server api.lab.internal:9000 resolve;
    }

    upstream static_nodes {
        server api.lab.internal:9000;
    }

    server {
        listen 8080;
        server_name dns.lab.test;

        access_log /var/log/nginx/dns-lab.log dns_lab;

        location = /health {
            default_type text/plain;
            return 200 "nginx-ok\n";
        }

        location /dynamic/ {
            proxy_set_header Host api.lab.internal;
            proxy_connect_timeout 2s;
            proxy_pass http://dynamic_nodes/;
        }

        location /static/ {
            proxy_set_header Host api.lab.internal;
            proxy_connect_timeout 2s;
            proxy_pass http://static_nodes/;
        }
    }
}
~~~

Both **/dynamic/whoami** and **/static/whoami** become path **/whoami** at the backend because **proxy_pass** includes the replacement URI **/** after the upstream name.

Lab constraints:

- Both groups share the DNS name, yet **only `dynamic_nodes` has `resolve`**.
- **valid=5s** shortens the lab observation window; it does not guarantee exact updates in 5 seconds.
- If DNS initially returns multiple IPs, backend selection will differ from a single-record test; control your DNS zone contents.
- Do not run **nginx -s reload** right after switching DNS if your goal is verifying **dynamic_nodes self-refreshes**. Reloading re-resolves the static group too and invalidates the comparison.
- This lesson does not ask you to alter production upstreams or intentionally disrupt live user backends.

### 14.3. Check Version and Configuration

~~~bash
nginx -V 2>&1
sudo nginx -t
sudo nginx -T
~~~

**nginx -t** must pass before reloading. **nginx -T** can display tokens, certificates, or sensitive values; review output before sharing. In containers, run commands inside Nginx's actual environment rather than on a separate admin host.

### 14.4. Check DNS from Nginx's Environment

If **dig** is installed:

~~~bash
# Query the DNS server Nginx is configured to use.
dig @10.20.0.53 api.lab.internal A +noall +answer

# Check AAAA if the environment uses IPv6.
dig @10.20.0.53 api.lab.internal AAAA +noall +answer
~~~

If `dig` is unavailable, use whatever DNS utility exists in your environment. Testing **getent hosts** via the OS resolver can be informative, though it is not equivalent to querying **10.20.0.53** directly as Nginx does.

### 14.5. Send Requests Before Changing DNS

~~~bash
curl -i -H 'Host: dns.lab.test' \
  http://127.0.0.1:8080/dynamic/whoami

curl -i -H 'Host: dns.lab.test' \
  http://127.0.0.1:8080/static/whoami

sudo tail -f /var/log/nginx/dns-lab.log
~~~

When DNS initially returns only **10.20.1.11**, both requests should return **backend=old**, logged as **upstream=10.20.1.11:9000**.

### 14.6. Switch the Record and Observe Without Reloading

On the **lab** DNS server, change:

~~~text
api.lab.internal.  IN A  10.20.1.11
~~~

to:

~~~text
api.lab.internal.  IN A  10.20.1.27
~~~

Keep the new backend **10.20.1.27:9000** ready. Do not restart or reload Nginx during observation. After DNS updates and the cache window passes, repeat:

~~~bash
dig @10.20.0.53 api.lab.internal A +noall +answer

curl -i -H 'Host: dns.lab.test' \
  http://127.0.0.1:8080/dynamic/whoami

curl -i -H 'Host: dns.lab.test' \
  http://127.0.0.1:8080/static/whoami

sudo tail -f /var/log/nginx/dns-lab.log
~~~

**Expected in a controlled lab:**

| Group | Before DNS Change | After DNS Change, Without Reload |
| --- | --- | --- |
| **dynamic_nodes** with zone/resolve | Connects to **10.20.1.11:9000** | Can switch new requests to **10.20.1.27:9000** once DNS refreshes. |
| **static_nodes** without resolve | Connects to **10.20.1.11:9000** | Typically keeps the address resolved at config load. |

The crucial proof is not only the response body, but **$upstream_addr** proving which IP Nginx actually connected to. If the DNS server already changed yet logs still show the old IP, check TTL/cache, resolver target, right config/instance, and connection timing.

### 14.7. Controlled Comparison Using Reload

After finishing dynamic observation, you can test reload in the lab and compare:

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

On reload, **static_nodes** can re-resolve to the new IP. That **does not mean `static_nodes` has runtime resolve**; it only proves reloading reloads configuration.

## 15. Observing DNS and Upstreams via Logs

A troubleshooting log format:

~~~nginx
http {
    log_format upstream_dns_trace
        'host=$host request="$request" '
        'status=$status '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect_time="$upstream_connect_time" '
        'upstream_response_time="$upstream_response_time" '
        'request_time=$request_time';

    access_log /var/log/nginx/upstream-dns-trace.log upstream_dns_trace;
}
~~~

Meaning:

| Variable | Usage |
| --- | --- |
| **$upstream_addr** | IP/port attempted or used by Nginx; can contain multiple addresses on retries. |
| **$upstream_status** | Upstream statuses corresponding to those attempts. |
| **$upstream_connect_time** | Time spent connecting to the backend. |
| **$upstream_response_time** | Time spent receiving the upstream response. |
| **$request_time** | Total request duration at Nginx. |
| **$status** | Final status Nginx returned to the client. |

**Access logs do not directly show every DNS query or full resolver cache state.** To confirm a DNS change, combine:

1. **dig** or DNS tool output against the exact resolver.
2. **$upstream_addr** across successive requests.
3. Error logs when name resolution or connections fail.
4. Backend health and rollout/service discovery records.
5. **nginx -T** configuration to verify hostnames, `zone`, `resolver`, and locations.

If a request retries across two IPs, **$upstream_addr** contains two addresses. Do not look only at the last address and overlook the earlier failed backend.

### 15.1. DNS Query Logs and Nginx Resolver Logs

When the DNS server provides query logs, correlate when Nginx queried the name and what answer was returned. This helps when Nginx fails to switch IPs as expected. Enable Nginx debug logs only when necessary, if supported by the binary, and with controls on log volume and sensitive data.

**Never log `Authorization`, `Cookie`, or unnecessary personal data** just to verify runtime DNS. IP addresses themselves can be personal data; control retention and access permissions.

## 16. Common Troubleshooting Table

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| **invalid parameter "resolve"** in **nginx -t** | Older Open Source build or unsupported binary/build | Run **nginx -V** in the right environment; check **1.27.3**/edition/package. |
| **"resolver" directive is not allowed here** | `resolver` inside `upstream` on an unsupported version, or wrong context | Check version; try `resolver` in **http** if appropriate. |
| **resolve** configured without `zone` | Missing shared memory for the upstream group | Add **zone** inside the upstream block and verify size. |
| **no resolver defined to resolve ...** | Missing resolver for dynamic names in the relevant scope | Configure `resolver` in **http** or supported **upstream**. |
| OS DNS returns right IP, Nginx doesn't update | Nginx's resolver uses a different server or cache hasn't expired | Query the exact resolver, check **valid**, TTL, active config. |
| DNS changed, yet **$upstream_addr** still shows old IP | Static upstream, refresh window not reached, or wrong Nginx instance | Verify **server ... resolve**, `zone`, `resolver`, logs, and DNS change time. |
| **502/504** after rollout | Old backend stopped before DNS updated; new backend unready or network error | Check readiness, DNS TTL, port, routing, connect/timeout errors. |
| DNS returns AAAA, yet backend is unreachable | IPv6 networking broken or wrong route/ACL | Check AAAA, IPv6 connectivity, consider **ipv6=off** if appropriate. |
| IP updated, yet sessions are lost | New backend lacks old session state | Shared session store, connection draining, and reconnect handling. |
| Open WebSockets drop when old pod disappears | Dynamic DNS does not live-migrate established connections | Graceful shutdown, reconnect/resume on client and backend. |
| Actual backend count differs from expected DNS A records | DNS returns a VIP instead of endpoints, caching, or different discovery | Distinguish ClusterIP vs. headless; check A/AAAA from resolver. |
| Increasing `zone` size did not fix DNS error | `zone` is not a resolver, or IP/port is wrong | Check resolver, DNS records, and network path. |
| HTTPS upstream fails certificate after IP change | SNI/verification name/cert or CA mismatch | Check **proxy_ssl_name**, **proxy_ssl_server_name**, **proxy_ssl_verify**. |
| Old config still runs after reload | Reload failed, wrong binary, or targeting wrong instance | Check **nginx -t**, error log, PID/service manager, container image. |
| Some requests hit old IP, others hit new IP | Staggered cache/refresh across instances or lingering old connections | Check logs per Nginx pod over time, TTL, and connection draining. |

### Ordered Diagnostic Procedure

1. **Which version is actually running?** Check **nginx -V** from the exact container/host.
2. **Is the syntax supported?** Run **nginx -t**; do not edit by guesswork if it reports errors.
3. **Do requests reach the right upstream?** Check `server_name`, `location`, and `proxy_pass`.
4. **Does the upstream have `zone` and `server ... resolve`?** Inspect effective config via **nginx -T**.
5. **Is `resolver` actually reachable?** Query the declared DNS server; check firewalls/networking.
6. **Have TTL/`valid` allowed the new result to appear?** Verify timestamps and A/AAAA records.
7. **Is the new backend ready on the right port and protocol?** Probe the real endpoint from Nginx's environment.
8. **Which IP appears in `$upstream_addr`?** Cross-reference **$upstream_status** and the error log.
9. **Are there multiple Nginx instances?** Each instance has its own cache and `zone`.
10. **Are sessions or streaming affected?** Evaluate connection draining, retries, and app-level handling.

## 17. Practical Exercises and Self-Check

### Exercise 1. Find the Missing Prerequisites

A learner writes:

~~~nginx
http {
    upstream api_pool {
        server api.internal.example:8080 resolve;
    }

    server {
        listen 8080;
        location /api/ {
            proxy_pass http://api_pool;
        }
    }
}
~~~

Identify all missing prerequisites before dynamic DNS can work: **version**, **zone**, **resolver**, working DNS name/port, and verification via **nginx -t**.

### Exercise 2. Choosing `resolver` Placement

On a supported Nginx Open Source **1.27.3+** build, write two functionally equivalent configurations:

1. Place **resolver** in **http**, with an upstream having **zone** and **server ... resolve**.
2. Place **resolver** directly inside **upstream**, with **zone** and **server ... resolve**.

Explain the benefit of per-group resolvers and why placing `resolver` in an arbitrary `location` cannot be assumed to apply to an upstream group.

### Exercise 3. Analyzing TTL

DNS initially returns **10.20.1.11** with a 60-second TTL. Nginx is configured with:

~~~nginx
resolver 10.20.0.53 valid=15s;
~~~

After 5 seconds, the DNS admin switches the record to **10.20.1.27**. Why can requests right after the change still hit the old IP? When is Nginx likely to see the new IP? Why can you not compute a single exact switchover instant solely from when the DNS update command ran?

### Exercise 4. Checking Release Support

You see:

~~~text
nginx version: nginx/1.26.2
~~~

on an older Nginx Open Source host with:

~~~nginx
upstream api_pool {
    zone api_pool 128k;
    server api.internal.example:8080 resolve;
}
~~~

Explain why **having `zone`** is still not enough and the sequence to diagnose **invalid parameter "resolve"**. Provide two viable alternatives: upgrading to a supported version, or choosing another resolution pattern after carefully evaluating its behavior.

### Exercise 5. Comparing Static and Dynamic

Set up a lab using the same DNS name **api.lab.internal** in two upstreams: one group with **resolve + zone**, one without `resolve`. Switch the A record from old IP to new IP **without reloading**. Specify what must be recorded:

- DNS responses from the designated resolver.
- Change timestamp and TTL/`valid`.
- **$upstream_addr** for requests hitting each group.
- Corresponding HTTP responses and error logs.
- Connection state on old/new backends.

Why does reloading immediately after editing the record invalidate the comparison?

### Exercise 6. Kubernetes Service and Availability

An Nginx pod targets **api.default.svc.cluster.local**. Distinguish the outcome when that is a **ClusterIP Service** versus a **Headless Service**. For each case, explain whether Nginx sees a VIP or endpoint IPs, and why Nginx does not learn individual pod CPU load merely by using `resolve`.

### Exercise 7. HTTPS Backend Changing IP

An HTTPS backend holds a certificate for **api.internal.example**, DNS points to the new backend IP, and Nginx uses upstream group name **secure_api** in `proxy_pass`. Write the necessary directives for **proxy_ssl_server_name**, **proxy_ssl_name**, **proxy_ssl_verify**, and CA trust, then explain why **proxy_set_header Host** alone does not verify TLS certificates.

### Self-Check Questions

1. How does **server ... resolve** differ from declaring a static hostname in `upstream`?
2. What distinct roles do **resolve**, **resolver**, and **zone** play?
3. Which Nginx Open Source version milestone opened support for **resolve** in HTTP upstreams?
4. Does the long-standing **zone** directive mean every Nginx OSS build supports **resolve**?
5. From which Open Source version is **resolver** permitted directly inside `upstream`?
6. Does **valid=30s** make Nginx send a DNS query on every request?
7. How does **resolver_timeout** differ from **proxy_connect_timeout**?
8. When DNS has multiple A records, why can a single hostname represent multiple peers?
9. When DNS changes, does an open WebSocket automatically move to the new IP?
10. When using a ClusterIP Service, why might Nginx only ever see one VIP?
11. Do two Nginx pods using the same `zone` name directly share DNS cache or state with each other?
12. Why are **nginx -V**, **nginx -t**, DNS outputs, and **$upstream_addr** all needed when troubleshooting?
13. Does **resolve** perform active HTTP health checks or guarantee the new backend is ready?
14. What can happen if the DNS resolver is spoofed or backend hostnames are arbitrarily controlled by clients?

## 18. Key Takeaways

- **Static upstream hostnames** are usually resolved when Nginx loads config; A/AAAA changes do not automatically move requests to new IPs.
- **server ... resolve** lets Nginx track DNS changes and update upstreams at runtime, but only with a **shared memory zone**, **resolver**, and a **supported version/edition**.
- **Nginx Open Source 1.27.3+** supports **resolve** and **resolver/resolver_timeout** inside HTTP upstreams; older OSS builds need alternatives or upgrades. Always verify with **nginx -V** and **nginx -t** on the actual binary.
- **resolver valid** governs DNS cache validity; **resolver_timeout** limits name resolution wait time. Do not confuse either with backend connection timeouts or fixed per-request polling.
- DNS can return **one IP, multiple A/AAAA records, or a VIP**, depending on the platform. **resolve is not an active health check, does not balance by CPU, and does not sync sessions**.
- **`zone` is shared among workers of a single Nginx instance**, not across separate pods/VMs. Dynamic DNS also does not live-migrate open WebSocket/gRPC connections or streaming responses.
- When testing, **change records in a lab without reloading**, compare static hostnames against groups with `resolve`, inspect **$upstream_addr**, and query the exact DNS resolver.
- Protect DNS and trusted backend lists; when proxying to HTTPS upstreams, verify CA, SNI, and certificate names against the service hostname.

### Official Documentation for Deployment Reference

- Nginx HTTP upstream module — directives **server resolve**, **zone**, **resolver**, **resolver_timeout**: https://nginx.org/en/docs/http/ngx_http_upstream_module.html
- Nginx HTTP core module — context and mechanics of **resolver**, **valid**: https://nginx.org/en/docs/http/ngx_http_core_module.html
- Release announcement for **nginx 1.27.3**, **November 26, 2024**: https://mailman.nginx.org/pipermail/nginx/2024-November/CNNV5ATLBFSCBAHGQGTLPPAKBQAQJ7K3.html

Feature documentation may continue evolving across future releases. In production, consult the documentation matching your **running binary and edition**, rather than treating a snippet found online as proof that every environment supports it.
