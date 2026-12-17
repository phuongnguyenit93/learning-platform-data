# Container Internal DNS, Service Names, and Changing Addresses on Deployment

## 1. The Problem: Service Name Unchanged, Yet Container Has a New IP

An Nginx reverse proxy is deployed alongside an API application in a container environment. Initially:

~~~text
Client -> Nginx -> api (172.20.0.5:8080)
~~~

After deploying a new API version, the old container is replaced. The service name `api` still exists in the orchestrator, yet the new container has address `172.20.0.9`:

~~~text
Before deploy: api -> 172.20.0.5
After deploy:  api -> 172.20.0.9
~~~

The new app may be completely healthy, yet Nginx returns `502 Bad Gateway` as it keeps opening connections to the old address. Seeing `proxy_pass http://api:8080;`, the operator wonders: **Nginx uses the name `api`, so why doesn't it automatically find the new IP?**

To answer, distinguish three mechanisms:

1. **Service discovery:** the container platform publishes the service name and the addresses currently backing that name.
2. **DNS resolution:** Nginx or the OS looks up the name to obtain an IP address.
3. **Address lifecycle inside Nginx:** when Nginx resolves the name, how long it keeps the result, and what updates the address when DNS changes.

In the **NETWORK_PROXY_NGINX** module, understanding this lets you run reverse proxies in front of backends that frequently restart, scale, and roll out, while configuring `upstream`, load balancing, TLS/HTTPS, WebSocket, gRPC, caching, logging, and troubleshooting accurately.

**Learning objective:** after this lesson, learners can explain container internal DNS, distinguish service names from container IPs, configure Nginx appropriately for dynamic DNS environments, know when `resolver`, `resolve`, or reload is required, and diagnose DNS/upstream failures without mistaking them for app bugs.

## 2. Easily Confused Concepts

| Concept | Role | Stable Across Deployments? |
| --- | --- | --- |
| Service name, e.g., `api` | Logical identifier within a network/namespace scope | Usually stable while the service exists |
| Container ID | Identifier of a specific container instance | Usually changes when a new container is created |
| Container/pod IP | Network address bound to an instance | Can change on restart, replace, or reschedule |
| DNS A/AAAA record | Maps name to IPv4/IPv6 addresses | Can change per service state and networking |
| DNS TTL | Duration results may be cached per policy | Can be short or long depending on DNS and resolver |
| Nginx `upstream` | Backend pool used to select connections | Group name can stay stable; peer list must be managed |
| Nginx `resolver` | DNS resolver used by supported runtime resolution mechanisms | Does not automatically refresh all statically declared names |
| Standard Kubernetes `Service` | DNS name and virtual IP (ClusterIP) routing to pod endpoints | Virtual IP usually stays stable over Service life; pod IPs change |
| Kubernetes headless Service | DNS name returning endpoint/pod IPs instead of a virtual IP | IP list can change as pods are replaced |

**A logical name differs from a physical IP.** That is why container IPs should not be hardcoded in production configs when containers can be recreated.

### Seen from Nginx's Perspective

~~~mermaid
flowchart LR
    C["Client"] --> N["Nginx reverse proxy"]
    N -->|"Queries DNS when mechanism allows"| D["Internal DNS"]
    D -->|"api -> current IP"| N
    N -->|"HTTP to selected IP"| A["API Container"]
    A -->|"Can be replaced"| B["New API Container, new IP"]
~~~

Nginx does not query DNS on **every request** merely because a domain name appears in the config. Lookup and update behavior depend on the `proxy_pass` form, `upstream` settings, Nginx version, and relevant DNS caches.

## 3. Docker Internal DNS: How Do Service Names Work?

### 3.1. DNS Exists Within Network Scope

In Docker using a **user-defined network** (including networks created by Docker Compose), containers can resolve container names or matching network aliases within the shared network scope. Docker typically provides internal DNS at **`127.0.0.11` inside containers** attached to such networks.

This leads to key rules:

- If Nginx and the API share a user-defined Docker network, Nginx can normally reach the API by its service name or alias.
- If the two containers sit on isolated networks with no shared network, the name fails to resolve and no network path exists.
- `127.0.0.11` is a resolver address contextualized **inside Docker containers**, not a universal DNS server for every OS, Kubernetes, or host machine.
- `127.0.0.1` inside the Nginx container is the loopback of **the Nginx container itself**, not the API container or the host.

For example, `proxy_pass http://127.0.0.1:8080;` only makes sense if the backend listens in the **same network namespace** or a special shared-net setup. With two standard separate containers, use the service name or an address Nginx can actually reach.

### 3.2. Docker Compose: Use Service Names, Not Bound to IPs

Illustrative `compose.yaml`:

~~~yaml
services:
  gateway:
    image: nginx:stable
    ports:
      - "8088:8088"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
    depends_on:
      - api
    networks:
      - appnet

  api:
    image: example/demo-api:1.0
    expose:
      - "8080"
    networks:
      - appnet

networks:
  appnet: {}
~~~

**This is an architectural example, not a ready-to-run project:** `example/demo-api:1.0` is just a placeholder image; `nginx.conf` must be written by the learner in the proper context, and the app must listen on port 8080. Both services share `appnet`, so inside `gateway`, `api` resolves via the network's internal DNS.

`8088` is the HTTP port Nginx listens on. `expose` documents the internal application port rather than being a strict prerequisite for containers on the same network to talk: what matters is that the backend actually listens on the appropriate address/interface.

A basic Nginx config placed inside the `http` context:

~~~nginx
server {
    listen 8088;
    server_name app.example.test;

    location /api/ {
        proxy_set_header Host $host;
        proxy_pass http://api:8080;
    }
}
~~~

**What is right:** the name `api` avoids hardcoding an IP.

**What is incomplete:** a direct `proxy_pass http://api:8080;` like this is normally resolved statically by Nginx when reading/loading configuration. If `api`'s IP changes later, Nginx will not necessarily update the loaded address on its own.

### 3.3. Does `depends_on` Solve DNS Errors and Readiness?

`depends_on` in Compose helps control creation/startup ordering or configured dependencies; it **does not guarantee by default that the API is ready to serve HTTP requests**. The API may still be booting, haven't bound its port yet, or still be connecting to its database.

Even if Compose waits on a declared health condition for `api`, that does not replace **Nginx's mechanism for refreshing DNS later** when `api` is replaced again.

Three things must be verified independently:

1. Does DNS for the service name return the right IP?
2. Does Nginx update its cached result when DNS changes?
3. Is the backend at the new IP ready to accept requests?

## 4. Why Do Container IPs Change After Deployment?

Containers are replaceable instances:

~~~mermaid
sequenceDiagram
    participant O as Orchestrator/Compose
    participant D as Internal DNS
    participant N as Nginx
    participant A as Old API
    participant B as New API
    Note over D,A: Before deploy: api -> 172.20.0.5
    N->>A: Request to 172.20.0.5
    O->>B: Create new container
    O->>A: Stop/remove old container
    O->>D: Update record api -> 172.20.0.9
    Note over N: If IP cached statically, Nginx may keep using .5
    N->>A: Connect to old IP
    Note over N,A: Connection fails: likely 502
    N->>D: Re-resolve if dynamic DNS is configured
    D-->>N: 172.20.0.9
    N->>B: New request to new IP
~~~

The diagram simplifies rollout and DNS sequencing; in reality steps can overlap. Not every restart changes an IP, yet **there is no basis to treat a container IP as a permanent identifier**.

When scaling multiple replicas under one service name, DNS can return multiple addresses depending on the platform. Nginx receiving multiple A records does not ensure every replica shares identical state, runs the same version, or passes health checks; those remain backend architectural concerns.

## 5. The Core Question in Nginx: Config-Load Resolution or Runtime Resolution?

### 5.1. Statically Declared Upstream Names

~~~nginx
upstream api_pool {
    server api:8080;
}

server {
    listen 8088;
    server_name app.example.test;

    location /api/ {
        proxy_pass http://api_pool;
    }
}
~~~

The two names here have distinct roles:

- `api_pool` is an **Nginx-defined logical upstream name**.
- `api` in `server api:8080;` is the **backend name to resolve to a network address**.

Using `server api:8080;` without dynamic re-resolution normally looks up DNS when Nginx loads configuration. When the API container changes IP, Nginx can keep using the old address until configuration reloads or a dynamic update mechanism is configured.

**Important:** merely adding `resolver 127.0.0.11;` inside `http` while leaving upstream servers static does not make Nginx refresh DNS for those names automatically.

### 5.2. Direct Hostname in `proxy_pass`

~~~nginx
location /api/ {
    proxy_pass http://api:8080;
}
~~~

This is easy to read, yet with a **fixed** hostname in `proxy_pass`, Nginx typically determines the address when reading configuration. Do not assume each request issues a new DNS query.

If the backend name cannot resolve when config loads, Nginx can fail with `host not found in upstream` and refuse to start or reload. That is a **name resolution** failure, distinct from `connection refused` when an IP exists yet the app is not listening.

### 5.3. Three Strategies for Handling Dynamic IPs

| Strategy | Mechanism | Best Fit When | Caveats |
| --- | --- | --- | --- |
| Static name + Nginx reload | Config reloads and re-resolves hostname | Deploys have safe reload orchestration | Must proactively trigger reload after DNS/membership changes |
| Variable `proxy_pass` + `resolver` | Runtime resolver looks up hostname via variables | Want to avoid stale IPs in static config | Check URI and TLS rules for variables; never take targets from clients |
| `upstream server ... resolve` + `zone` + `resolver` | Nginx monitors DNS address changes for upstream members | Want upstream groups updated via DNS | Version/build dependent; verify support |

None of these strategies **guarantee zero downtime** if the new upstream is unready, the resolver cannot reach DNS, or every endpoint fails.

## 6. Approach 1: Static Name and Controlled Reload in the Deployment Workflow

A straightforward approach keeps the service name while ensuring the deploy controller or operational script performs a **controlled Nginx reload** whenever DNS/backends change:

~~~nginx
upstream api_pool {
    server api:8080;
}

server {
    listen 8088;
    server_name app.example.test;

    location /api/ {
        proxy_pass http://api_pool;
    }
}
~~~

Workflow:

1. Start the new backend and ensure service DNS resolves accurately inside **Nginx's network**.
2. Verify the new app is ready, not just that the container state is running.
3. Validate `nginx -t` with the right binary/prefix/config.
4. Reload Nginx cleanly so new workers start with refreshed configuration and addresses.
5. Monitor old connections, 5xx statuses, upstream timings, and application logs.

On systemd Linux hosts, use `systemctl reload nginx` for the right service. Inside containers, how you signal reload to the Nginx master depends on entrypoint and orchestrator; take care not to reload the wrong Nginx instance.

**Pros:** minimal directives, simple to understand, works on older Nginx images/versions.

**Cons:** requires timely automation; if backends swap between reloads, Nginx holds stale IPs. Reloads also do not fix broken DNS or an unready app.

## 7. Approach 2: Runtime Resolver with Variable `proxy_pass`

Example configuration for Nginx **inside a container on a Docker user-defined network**:

~~~nginx
server {
    listen 8088;
    server_name app.example.test;

    # Docker internal DNS; suitable only inside a container
    # that actually has resolver 127.0.0.11.
    resolver 127.0.0.11 valid=10s ipv6=off;
    resolver_timeout 3s;

    location /api/ {
        # Target set explicitly, never taken from client queries/headers.
        set $api_backend "api:8080";

        proxy_set_header Host $host;
        proxy_pass http://$api_backend;
    }
}
~~~

Here, variable `proxy_pass` causes Nginx to resolve the hostname at runtime when the target does not match a named upstream group. `resolver` provides the DNS server; Nginx caches the result and refreshes according to the configured lifetime.

**Key details:**

- `127.0.0.11` is valid **inside a Docker container on a network with embedded DNS**, never verbatim on a host or Kubernetes pod.
- `valid=10s` specifies how long Nginx treats DNS results as valid for this resolver, overriding the default TTL cache duration. It **does not guarantee** all requests switch to the new backend after 10 seconds.
- `resolver_timeout 3s` bounds DNS lookup wait time under this mechanism; it is not the TCP connect timeout to the backend.
- `ipv6=off` should only be used when the lab network is IPv4-only without IPv6 support; dual-stack networks need separate evaluation.
- `proxy_pass http://$api_backend;` **specifies no replacement URI**. When using variables and needing prefix stripping/addition or URI rewrites, check `proxy_pass` semantics and the URI the backend actually receives.

If an upstream group shares the variable's value, Nginx prioritizes the declared upstream group; hence this example uses the service hostname `api` directly and **avoids declaring an upstream group with the same name**. That ensures you actually test runtime DNS behavior.

### URI Choices Must Be Decided Explicitly

When a client calls `GET /api/users?page=2`, the backend may expect either:

- `/api/users?page=2`: keeping the `/api/` prefix.
- `/users?page=2`: stripping the public `/api/` prefix.

With a standard static prefix location, `proxy_pass http://api:8080;` and `proxy_pass http://api:8080/;` follow different rules. Once **variables** enter `proxy_pass`, Nginx applies special URI rules; avoid appending a trailing `/` by intuition.

If a specific URI is needed with variables, construct it per a tested contract while checking URI normalization, query strings, and URL encoding. Never use `$request_uri` or client-supplied URIs as the **network hostname/destination**.

### Performance and Correctness

`resolver` does not mean every request sends a DNS query: Nginx caches results per TTL/`valid`. Setting `valid` too low increases DNS lookup rate, DNS load, and exposure to resolver hiccups; setting it too high retains stale IPs longer. Choose based on deployment lifecycle, TTL, DNS capacity, and acceptable convergence lag.

Even once the IP updates, established connections to the old backend do not automatically turn into connections to the new backend. Keepalive connections and streaming responses follow their own connection lifecycles.

## 8. Approach 3: `upstream` Members with `resolve`

On Nginx versions supporting this mechanism, you can declare backends **by name** while letting the peer address list update as DNS changes:

~~~nginx
# Place inside http.
upstream api_pool {
    zone api_pool 64k;

    resolver 127.0.0.11 valid=10s ipv6=off;
    resolver_timeout 3s;
    server api:8080 resolve;
}

server {
    listen 8088;
    server_name app.example.test;

    location /api/ {
        proxy_set_header Host $host;
        proxy_pass http://api_pool;
    }
}
~~~

Explanation:

1. `upstream api_pool` defines a logical group referenced by `proxy_pass`.
2. `zone api_pool 64k;` creates shared memory for group state; this is required when backend address lists update dynamically in this pattern.
3. `server api:8080 resolve;` requests tracking address changes for that backend name.
4. `resolver` identifies the DNS reachable from Nginx's exact environment.
5. HTTP requests to `/api/` go to the group's current member addresses.

**Crucial version requirement:** `resolve` on HTTP upstream members was historically a commercial feature and gained support in Nginx Open Source starting in **1.27.3**. Availability can also vary across distributions, builds, or packages. Before relying on the example, inspect your actual Nginx via `nginx -V`, `nginx -t`, and version-specific docs. Older releases will reject `resolve` or disallow `resolver` inside `upstream`.

Do not assume every image tagged `nginx:stable` has the features you expect: image tags move, environments ship custom packages, and you must check the running binary.

### When Do Dynamic Upstream Groups Help?

Compared to variable hostnames in `proxy_pass`, `upstream ... resolve` preserves group structure, enabling load balancing, peer metadata, and failure policies where supported. It shines when multiple locations share one backend pool whose DNS-backed membership changes.

However:

- DNS does not prove a peer is logically **healthy**.
- Nginx needs time to notice and apply new records; TTL/resolver governs part of that window.
- A DNS A record returning multiple addresses does not ensure all replicas expose matching APIs or consistent data.
- Never treat dynamic DNS support as a substitute for readiness checks, retries, and proper backend rollout policies.

## 9. Kubernetes: Service DNS Differs from Pod Addresses

### 9.1. Standard Services (ClusterIP)

In Kubernetes, a Service normally has a DNS name and a virtual ClusterIP address. Example:

~~~text
api.backend.svc.cluster.local -> 10.96.32.17  (example ClusterIP)

Pod A -> 10.244.1.12
Pod B -> 10.244.3.20
~~~

These IPs are illustrative, not universal Kubernetes defaults. Nginx inside the cluster connects to the Service's **ClusterIP**; the Kubernetes dataplane forwards traffic to pod endpoints via cluster networking.

When Pod A is replaced by Pod C with a new IP, the **Service's ClusterIP stays unchanged**. In that case, Nginx does not need to re-resolve service DNS solely because pod IPs changed; endpoint updates are handled by Kubernetes network orchestration.

Diagram:

~~~mermaid
flowchart LR
    N["Nginx pod"] -->|"api.backend.svc.cluster.local"| S["Service ClusterIP"]
    S --> E1["API Pod A"]
    S --> E2["API Pod B"]
    E2 -.-> E3["Pod B replaced by Pod C"]
    S -.->|"Endpoint list updates"| E3
~~~

Thus, saying "when Kubernetes pods change IPs, Nginx must enable `resolve`" is **overly broad**. When Nginx calls a standard Service ClusterIP, pod churn is shielded behind the Service and dataplane.

### 9.2. Headless Services

With a **headless Service** (`clusterIP: None`), DNS normally returns the addresses of eligible endpoints/pods instead of a shared ClusterIP:

~~~text
api-headless.backend.svc.cluster.local
    -> 10.244.1.12
    -> 10.244.3.20
~~~

When pods change, the IP set published by DNS changes. If Nginx targets a headless Service and caches DNS statically too long, it risks hitting dead pods; an appropriate re-resolution strategy is needed.

**Readiness note:** Kubernetes manages endpoints based on pod and Service state; do not assume every published DNS record guarantees request success. Options like `publishNotReadyAddresses` and Service configs alter which addresses appear.

### 9.3. Same-Namespace vs. Cross-Namespace Names

Suppose Nginx runs in namespace `frontend` and the API runs in namespace `backend`:

~~~text
api.backend.svc.cluster.local
~~~

The short name `api` relies on pod search domains within the same namespace; Nginx in a different namespace must not assume `api` finds the target service. Using an appropriate FQDN avoids hard-to-trace search-path dependencies.

The `.cluster.local` suffix is common yet **not guaranteed on every cluster**: cluster domains can be customized. Verify actual cluster DNS details before copying FQDNs.

### 9.4. Choosing the DNS Resolver Address in Kubernetes

Inside a Kubernetes pod, the DNS resolver is typically configured via `/etc/resolv.conf`, pointing to the cluster DNS service IP (or an appropriate node-local DNS mechanism).

Illustrative example—**never paste the IP without checking your environment**:

~~~nginx
# Example only: 10.96.0.10 must be your cluster's actual DNS IP.
resolver 10.96.0.10 valid=10s ipv6=off;
resolver_timeout 3s;
~~~

Do not default to Docker's `127.0.0.11` embedded DNS inside a Kubernetes pod. With NodeLocal DNSCache, custom DNS, or distinct network policies, the appropriate resolver IP can also differ.

## 10. Comparing Docker Compose, Kubernetes ClusterIP, and Headless Services

| Environment | Example Backend Name | What DNS Usually Returns | When Backend Instances Change |
| --- | --- | --- | --- |
| Docker Compose user-defined network | `api` | Container/replica IPs on that network | IPs can change; Nginx must handle stale DNS results |
| Standard Kubernetes Service | `api.backend.svc.cluster.local` | Virtual ClusterIP of the Service | Pod IPs change while ClusterIP stays fixed; dataplane routes endpoints |
| Kubernetes headless Service | `api-headless.backend.svc.cluster.local` | Endpoint/pod IPs | DNS answers rotate with pod list; Nginx may need to refresh |
| Hardcoded backend IP | `10.20.1.10` | No DNS lookup | When IP changes, config must be edited/redeployed |

**No single rule saying "always use `resolver 127.0.0.11`" fits all three environments.** First identify where Nginx runs, which DNS manages the backend name, and whether that name represents ephemeral container IPs or a stable service IP.

## 11. DNS TTL, `valid`, and Disruption Windows

DNS resolvers cache answers according to the TTL advertised by the DNS server. With `resolver`, Nginx honors DNS lifetimes or uses `valid` to override cache retention:

~~~nginx
resolver 127.0.0.11 valid=5s ipv6=off;
resolver_timeout 2s;
~~~

If a deploy creates a new container at second 0 while Nginx still holds the old DNS entry in cache, requests can keep targeting the old IP briefly. Once cache expires, Nginx queries the configured resolver; if DNS returns the new IP and the backend is ready, new requests hit the right destination.

**Simplified model:**

~~~text
T0: DNS api -> IP-A; Nginx caches IP-A
T1: Deploy replaces API; DNS api -> IP-B
T2: Nginx still uses IP-A for some requests
T3: DNS entry expires, Nginx re-queries
T4: Nginx gets IP-B and opens new connections
~~~

This is strictly a conceptual timeline. Actual timings depend on resolver refresh intervals, multi-tier DNS caches, worker counts, open connections, error types, and rollout patterns.

### Choosing `valid` Based on Trade-offs

| Option | Benefit | Risk / Cost |
| --- | --- | --- |
| Short cache window | Picks up new IPs sooner after deploy | Higher DNS query rate, greater sensitivity to DNS outages |
| Long cache window | Fewer DNS queries | Can stick to old IPs longer after changes |
| Rely on DNS-provided TTL | Respects platform discovery policy | TTL does not always match specific failover targets |

`valid=5s` is not a 5-second failover SLA; **DNS only maps name → address**, whereas backend readiness and connect timeouts govern whether requests actually succeed.

## 12. Stable Service Names Do Not Solve Health Checks and Load Balancing

### 12.1. DNS Answers Can Include Unready Backends

Where DNS updates independently of readiness or experiences state propagation lag, DNS can return an address whose app is not listening yet. Nginx then hits connection errors or timeouts despite resolving the new name cleanly.

Conversely, Nginx might hold an open keepalive connection to the old backend during a deploy. When the old backend closes connections or terminates, that request may need to retry another peer per configuration.

A troubleshooting checklist should separate:

1. **Does the name resolve?**
2. **Is that IP reachable?**
3. **Is the application ready to handle the route?**
4. **Does the response honor the application contract?**

### 12.2. One DNS Name Returning Multiple Addresses

If a service name returns multiple A records, some Nginx configs turn them into multiple candidate backend addresses. Still, a DNS address list is neither a health-check engine nor CPU-aware load balancing.

Never assume DNS returning three IPs splits traffic strictly 1/3 to each; Nginx's algorithm, keepalive, caches, passive failure tracking, and DNS ordering all influence actual distribution.

### 12.3. Data and Session Dependencies

Even if Nginx switches cleanly from IP-A to IP-B, users can still get logged out if sessions live only in IP-A's RAM. DNS mechanics do not migrate sessions, database transactions, or WebSocket state to another backend.

Applications need a shared session store or stateless tokens, proper storage/transaction handling, and retry/idempotency rules for side-effecting calls.

## 13. HTTPS to Dynamic Upstreams: DNS Name vs. Certificate Name

An easy-to-miss bug: Nginx reaches the new backend IP cleanly, yet upstream HTTPS fails because the **name used for certificate verification** does not match.

Example proxying HTTPS to `api.internal.example`:

~~~nginx
# Example inside a location in an http server. Backend must serve real TLS.
location /api/ {
    proxy_ssl_server_name on;
    proxy_ssl_name api.internal.example;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/backend-ca.pem;

    proxy_pass https://api.internal.example:8443;
}
~~~

Key points:

- DNS gives an IP to **connect**; the certificate name **verifies identity** and cannot be inferred from the new IP.
- `proxy_ssl_server_name on` enables sending SNI on upstream HTTPS connections where supported.
- `proxy_ssl_name` sets the expected name for verification/SNI, which must match the real certificate.
- `proxy_ssl_verify on` works properly only with a trusted CA file and a valid backend certificate chain.
- Static hostnames in `proxy_pass` still require a DNS refresh strategy if IPs can change.

**Never disable certificate checks to "fix" DNS errors.** If a certificate mismatches the hostname, fix the naming model or reissue the right certificate. If the backend only speaks HTTP, changing `http://` to `https://` will not work without configuring TLS on the backend.

When `proxy_pass` uses variables, double-check `proxy_ssl_name`, the `Host` header, and URI selection. A mistake in any of these causes 502 even when DNS succeeded.

## 14. Security: Do Not Turn Runtime DNS into an Open Proxy

Variables in `proxy_pass` are convenient, yet risky if hostnames or schemes come directly from clients:

~~~nginx
# DO NOT USE as a production configuration:
location /fetch/ {
    proxy_pass http://$arg_target;
}
~~~

This bad example lets clients supply a query parameter controlling the proxy's network target. It creates **Server-Side Request Forgery (SSRF)** risks, exposing internal networks or metadata services if left unprotected.

When using dynamic DNS:

- Use **statically configured** backend hostnames, never unconstrained client `Host`, query strings, or headers.
- Point `resolver` to a trusted DNS matching your network namespace and policies.
- Restrict egress strictly to services Nginx actually needs to reach.
- Verify upstream TLS when using HTTPS.
- Treat `X-Forwarded-For` and `X-Forwarded-Proto` as trust-boundary data, never self-proving authentication.
- Avoid exposing full `nginx -T` dumps, internal addresses, tokens, or cookies in external logs.

Internal DNS usually has limited reachability, yet **a name resolving successfully does not mean that backend is trustworthy or authorized to receive sensitive data**.

## 15. Layered Troubleshooting: DNS, TCP, HTTP, or Application?

### 15.1. Symptoms and First Actions

| Symptom | Likely Cause | First Check |
| --- | --- | --- |
| `host not found in upstream` at `nginx -t`/startup | Backend name unresolvable during static config load | DNS and network scope in Nginx's environment |
| `no resolver defined to resolve` | Runtime config needs a resolver not yet declared | `resolver` in the right context and target type |
| `could not be resolved` / DNS timeout | Resolver unresponsive, wrong name, or missing record | DNS IP, search domains, DNS policy, and UDP/TCP DNS reachability |
| DNS returns old IP after deploy | Cache TTL, un-updated DNS record, or static Nginx config | TTL/`valid`, `proxy_pass` style, `resolve`, reload |
| DNS returns new IP, yet `connection refused` | App not listening on the right port/interface | Backend readiness, port, and bind address |
| DNS right, yet `upstream timed out` | Slow/unresponsive backend, firewall, or blocked network | `proxy_connect_timeout`, `proxy_read_timeout`, backend logs |
| Nginx returns 502 right after rolling deploy | Old IP, stale socket, unready backend, or upstream TLS | Error log, upstream addr, and rollout logs |
| Nginx still returns 200 on `/edge-health` | Only Nginx liveness is healthy | API readiness and synthetic end-to-end checks |
| Only one route returns 404 | Wrong backend URI or missing route | `proxy_pass` trailing `/`, app router |
| DNS returns multiple IPs, one replica fails | One replica unready or mismatched version | Individual endpoints, logs, and upstream membership |
| Upstream HTTPS fails despite TCP connect | Wrong SNI/CA/cert name | `proxy_ssl_server_name`, `proxy_ssl_name`, trust store |

**Classify the fault before editing config:** `NXDOMAIN`/name failure differs from `connection refused`/TCP, which differs from TLS handshakes, which differs from HTTP 500s. Each has a different fix.

### 15.2. Checking DNS from the Right Namespace

When Nginx runs in Docker Compose, query **from the Nginx container**, not just the host:

~~~bash
# Commands run on a Docker Compose host for a lab environment:
docker compose exec gateway getent hosts api

# If the container has nslookup:
docker compose exec gateway nslookup api

# Check container resolver config if permitted:
docker compose exec gateway cat /etc/resolv.conf
~~~

`getent` and `nslookup` might be absent from minimal Nginx images; use an authorized debug container on the **same network** or available tooling. Missing `nslookup` does not mean Docker DNS is broken.

Kubernetes example:

~~~bash
# Requires kubeconfig and read permissions:
kubectl get svc -n backend api -o wide
kubectl get endpointslices -n backend \
  -l kubernetes.io/service-name=api

# If image includes getent:
kubectl exec -n frontend deploy/nginx -- \
  getent hosts api.backend.svc.cluster.local
~~~

Namespace, deployment, and service names are illustrative. Kubernetes service DNS operates **inside cluster networking and DNS**, so testing from the Nginx pod is far more meaningful than testing from an outside laptop.

### 15.3. Checking Which Config Nginx Actually Uses

~~~bash
nginx -V 2>&1
sudo nginx -t
sudo nginx -T
~~~

If Nginx runs inside a container with custom prefix/config paths, run checks **inside that container** or pass exact `-p`/`-c` flags. Never check the host's binary and assume the production container supports `resolve`.

When reading `nginx -T`, focus on:

1. Does Nginx use static-hostname `proxy_pass`, variables, or an upstream group?
2. Do upstream members have `resolve` and `zone`, and does the version support them?
3. Does `resolver` point to the right environment's DNS?
4. Do backend addresses and ports match the deployed service?
5. Do URI rewrites, HTTP/TLS settings, timeouts, or retry policies break requests after resolution?

`nginx -T` can contain internal addresses and sensitive info; sanitize before sharing.

### 15.4. Logging the Upstream Address Actually Used

In the `http` context:

~~~nginx
log_format dns_trace
    'rid=$request_id "$request" status=$status '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'connect="$upstream_connect_time" '
    'response="$upstream_response_time" '
    'request_time=$request_time';
~~~

In `server`:

~~~nginx
access_log /var/log/nginx/dns-trace.log dns_trace;
error_log /var/log/nginx/dns-error.log warn;
~~~

`$upstream_addr` reveals which IP:port Nginx contacted; multiple values appear if retries hit multiple backends. `$upstream_status` and upstream timings separate retries, timeouts, and app responses.

If DNS returns IP-B while `$upstream_addr` still shows IP-A after deploy, investigate **Nginx's caching/name resolution mechanism**, rather than repeating `nslookup`.

Conversely, if logs show IP-B while Nginx returns 502, check connection errors, TLS, backend ports, or readiness—the issue **may no longer be DNS**.

## 16. Preventing Errors During Rolling Deploys and Scaling

A sound operational workflow:

1. **Stabilize names:** use service names rather than container/pod IPs. Know which network/namespace publishes each service DNS.
2. **Ensure the new backend is ready:** the app must bind its port, load config, connect dependencies, and pass readiness probes.
3. **Keep old backends alive for in-flight requests:** use drain windows and graceful shutdown to avoid resetting open connections.
4. **Sync discovery updates:** DNS/Service endpoints advertise new targets, aligned with DNS caching and Nginx's lifecycle.
5. **Bound retries:** never replay side-effecting POSTs indiscriminately; enforce idempotency and business-state checks.
6. **Observe during deploy:** track 502/504s, connections to old IPs, DNS errors, p95 latency, and retry rates.
7. **Keep rollback ready:** if the new release fails at the app level, roll back images/config and verify discovery points back to healthy backends.

For WebSockets, SSE, and gRPC streaming, existing connections to old containers **do not migrate automatically** to new containers when DNS changes. Applications must handle reconnects, session/offset recovery, or replay.

### Do Not Confuse "Working DNS" with "Zero-Downtime Deployment"

Even when Nginx always resolves the right IP, rollouts can still cause brief disruptions if:

- Too few standby replicas exist.
- Unready new backends receive traffic prematurely.
- Old pods are killed while serving long-lived connections.
- Database schemas between old and new versions are incompatible.
- Sessions reside solely in the old container's memory.
- The DNS resolver or kube-proxy/network dataplane glitches.

Dynamic DNS is **one building block** of high availability, not a complete HA solution.

## 17. Prediction and Design Exercises

### Exercise 1 — Why Didn't the Service Name Save Nginx?

Docker Compose runs `gateway` and `api` on the same network. Nginx uses:

~~~nginx
location /api/ {
    proxy_pass http://api:8080;
}
~~~

After replacing the API container, DNS from `gateway` returns the new IP, yet Nginx's access log still records the old IP.

**Question:** Is DNS broken? Which fixes are appropriate?

**Suggested answer:** DNS itself is working; the issue is that Nginx resolved the hostname statically and holds the pre-deploy address. Perform a controlled Nginx reload, switch to a runtime resolver with variables, or use upstream `resolve` if supported by your Nginx build. Ensure the new backend is ready and verify `$upstream_addr` afterward.

### Exercise 2 — Finding the Loopback Mistake

Nginx and API run in two separate containers on the same Docker network; API listens on port 8080. Nginx declares:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:8080;
}
~~~

**Answer:** `127.0.0.1` here points to the **Nginx container**, not the API container. Use the shared network's service name/alias (e.g., `api:8080`), then pick an appropriate re-resolution mechanism.

### Exercise 3 — ClusterIP vs. Pod IP

In Kubernetes:

~~~text
api.backend.svc.cluster.local -> ClusterIP 10.96.32.17
Pod API-A: 10.244.1.12 -> replaced
Pod API-C: 10.244.5.24 -> new
~~~

Nginx keeps sending requests to `10.96.32.17`.

**Question:** Must DNS change or Nginx reload when a pod rotates?

**Answer:** Not necessarily. With a standard Kubernetes Service, the ClusterIP remains unchanged across the Service's lifetime while orchestration updates endpoints to eligible pods. Check readiness and actual dataplane forwarding rather than assuming pod churn implies an Nginx DNS fault.

### Exercise 4 — Headless Service Rotating Endpoints

A headless Service returns DNS with two pod IPs. During a rollout, both IPs change while Nginx keeps calling old addresses.

**Answer:** When DNS returns endpoint/pod IPs directly, Nginx needs an address refresh mechanism or controlled reloads. On supported Nginx builds, use `upstream` with `zone`, `resolver`, `resolve`; or use runtime `resolver` with variable `proxy_pass`. Pair with endpoint readiness and bounded retries.

### Exercise 5 — Choosing the Right DNS Server

A Docker Compose Nginx config contains:

~~~nginx
resolver 127.0.0.11 valid=10s;
~~~

Nginx is later migrated to a Kubernetes pod where cluster DNS uses another IP, yet the operator keeps that line unchanged.

**Answer:** That is an environment-assumption bug. `127.0.0.11` is specific to Docker's embedded DNS under matching conditions, not a generic Kubernetes DNS. Identify the DNS resolver configured for the pod, update `resolver`, and verify query reachability.

### Exercise 6 — Did the Fault Happen at DNS or at the Backend?

Read three scenarios:

| Symptom | Initial Assessment |
| --- | --- |
| `no resolver defined to resolve api` | Missing `resolver` for the active runtime resolution mechanism |
| `connect() failed (Connection refused)` to new API IP | DNS already resolved; backend or port is not listening |
| `upstream timed out` reading response header | Upstream connection existed, yet app/network failed to reply within timeout |

**Question:** Why shouldn't you fix all three by setting `valid=1s`?

**Answer:** Only DNS/caching issues relate directly to name freshness. A missing resolver is not fixed by tuning TTL; closed ports and slow apps are not cured by querying DNS more often.

### Exercise 7 — Safe Upstream Name Design

A gateway accepts `?backend=host:port` and a developer wants to write `proxy_pass http://$arg_backend;` for convenient backend testing.

**Answer:** Do not expose this to clients because of SSRF risks to disallowed internal destinations. Target names should come from trusted config lists or managed backend pools. Dynamic DNS does not authorize turning `proxy_pass` into an open proxy.

### Exercise 8 — Separating DNS from Business Readiness

After deployment, DNS returns the new container IP, TCP connect succeeds, `/health` returns 200, yet `POST /orders` frequently returns 500.

**Answer:** Name resolution and connectivity are working. Inspect application logs, databases, migrations, permissions, and `/orders` dependencies. Tuning DNS TTL or swapping resolvers will not fix business logic errors.

## 18. Deployment Checklist and Summary

Before deploying an Nginx reverse proxy in front of backends with changing IPs, verify step by step:

1. **DNS scope:** do the Nginx container/pod and service share a valid network, namespace, or DNS path?
2. **Actual address type:** does DNS return container IPs, pod IPs, or a stable service ClusterIP?
3. **Nginx config style:** are hostnames resolved at load time or runtime? Does `resolver` actually apply to that mechanism?
4. **Version compatibility:** are `upstream ... resolve` and `resolver` supported in the chosen context?
5. **TTL and caching:** how long until Nginx sees address updates, and how are existing keepalive connections handled?
6. **Readiness:** can the new backend handle every route cleanly, and is the old backend drained safely?
7. **Security:** are proxy targets statically constrained, DNS trusted, backend TLS verified by name, and internal networks protected?
8. **Observability:** are `$upstream_addr`, DNS/TCP/TLS errors, response statuses, and rollout states correlated via request IDs?

**Most important takeaway:** stable service names free applications from hardcoding container IPs, yet **Nginx keeps up with new addresses only when DNS resolution and backend lifecycles are designed properly**. With Docker Compose, replica IPs change on deploys; with standard Kubernetes Services, ClusterIPs hide pod churn; with headless Services, DNS directly returns frequently changing IPs. Understand the underlying network model first, pick reloads or re-resolution compatible with your Nginx binary, and verify through logs from the exact container/pod.
