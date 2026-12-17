# Stale DNS After Replacing Containers or Deploying Upstreams

## 1. Identifying Stale DNS Issues

After deploying a new application version, replacing containers, or scaling backends, Nginx may keep routing requests to old IPs even though new containers are already running. Another symptom is intermittent success and failure: one proxy node reaches the new backend while another still uses the old address. These scenarios usually stem from DNS caching, hostname resolution timing, or persistent upstream connections.

Containers can receive new IPs upon recreation. Service names stay constant, yet resolved DNS addresses change. If Nginx resolves hostnames only at config load time, workers may continue using old IPs until an appropriate reload. Even with dynamic resolution, using the wrong resolver, overly long TTLs, or stale upstream DNS servers keeps the issue alive.

Distinguish four scenarios:

1. **DNS records changed yet caches are stale:** intermediate resolvers, OS, runtime, or Nginx still hold old answers.
2. **Nginx does not re-resolve hostnames:** hostnames inside static upstream blocks are normally resolved at config load time; DNS changes do not automatically update loaded addresses.
3. **DNS is updated yet old connections persist:** upstream keepalives or long-lived connections remain bound to the old backend until closed.
4. **Wrong service name or DNS zone:** containers are on different networks, wrong namespace/FQDN, split-horizon DNS, or the resolver queries the wrong zone.

Do not blindly assume flushing all caches solves the issue. First identify which layer holds the stale address, compare DNS answers across layers, and confirm which IP Nginx actually connects to.

```mermaid
flowchart TD
    A["Backend recreated / rolled out"]
    B["IP or endpoint changes"]
    C["DNS / service discovery updates"]
    D{"Is resolver cache stale?"}
    E{"Is Nginx keeping IP from config load?"}
    F{"Are old upstream connections still open?"}
    G["Inspect DNS, config, sockets, and logs"]
    H["Update resolver or upstream"]
    I["Controlled drain / reload"]
    J["Verify requests hit new backend"]
    A --> B --> C --> D
    D -->|Yes| G
    D -->|No| E
    E -->|Yes| G
    E -->|No| F
    F -->|Yes| G
    F -->|No| J
    G --> H --> I --> J
```

This lesson belongs to the **Troubleshooting** chapter of the **NETWORK_PROXY_NGINX** module. The module practices Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; extending to caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnostics in front of backends.

**Learning Objectives:**

- Explain why container/backend IPs change while Nginx keeps connecting to old addresses.
- Distinguish authoritative DNS, recursive resolvers, OS caches, container DNS, and Nginx resolvers.
- Understand TTLs, negative caching, search domains, and split-horizon DNS.
- Distinguish static upstream hostnames from Nginx dynamic resolution mechanisms.
- Configure resolvers and dynamic upstreams matching your Nginx version.
- Choose DNS service discovery suited to Docker Compose and Kubernetes.
- Distinguish DNS caching from upstream keepalives and long-lived connections.
- Roll out DNS/upstream changes with verification and rollback.

## 2. DNS and Caching Layers

When Nginx calls a backend by hostname, answers can pass through several layers. A DNS record's TTL is only one piece of overall behavior; each resolver and application can apply its own caching or policies.

### Query Path

```text
Nginx / application
       |
       v
Local resolver / container DNS
       |
       v
Recursive DNS resolver
       |
       v
Authoritative DNS server
       |
       v
A / AAAA / CNAME response
```

In container environments, the path depends on runtime and network mode. Docker on user-defined bridges provides embedded DNS for containers; Kubernetes Pods use cluster DNS services; VMs may use `systemd-resolved` or organizational recursive resolvers.

### What Is TTL?

TTL (Time To Live) indicates how long a DNS response can be cached before a resolver must re-query. A record with a 30-second TTL allows resolvers to serve that cached response while valid. Lower TTLs make address changes visible sooner, at the cost of higher DNS query volume.

TTL does not guarantee every client switches IPs in exactly that many seconds because:
- Resolvers may enforce minimum/maximum TTL clamping.
- Applications may cache hostnames longer than TTL.
- Nginx has distinct resolution behavior depending on how upstreams are declared.
- Connection pools can retain sockets opened to old IPs.
- Clients may cache addresses or hold persistent HTTP connections.
- Negative DNS responses can also be cached.

Do not lower TTL right before an IP cutover and expect resolvers holding old records to forget immediately. New TTLs apply only to answers cached after resolvers fetch the new record; older cached entries expire according to the old TTL received earlier.

### Positive Cache and Negative Cache

- **Positive cache:** resolvers store returned addresses such as A/AAAA records.
- **Negative cache:** resolvers store non-existence results like `NXDOMAIN` or `NODATA` for a duration governed by DNS negative caching policies.

If you just created a new hostname yet resolvers keep returning `NXDOMAIN`, a resolver may have cached a prior negative answer. Inspect the SOA record and negative TTL at the DNS provider/resolver instead of checking only the authoritative DNS UI.

### CNAMEs and Multi-Tier Resolvers

A hostname may chain through one or more `CNAME` records before reaching `A`/`AAAA`. Every record in the chain carries its own TTL. A resolver may refresh a `CNAME` while still caching the final target address, or vice versa. Inspect the entire chain and record types rather than looking solely at the final IP.

### Split-Horizon DNS

A hostname can return different addresses depending on resolver/network:
- Internal resolvers return private IPs.
- Public resolvers return public load balancer IPs.
- Kubernetes resolvers return ClusterIPs or Pod IPs.
- Laptops on VPNs see different DNS views than Nginx hosts.

Therefore, querying DNS from your laptop does not prove an Nginx container sees the same result. Query from the exact network namespace/container and resolver used by the Nginx process.

## 3. When Does Nginx Resolve Upstream Hostnames?

Distinguish static upstream hostnames from dynamically resolved upstreams. This is a critical factor when backend containers are recreated and Nginx keeps using stale IPs.

### Static Upstream Hostnames

Example:

```nginx
http {
    upstream app_backend {
        server app:8080;
    }

    server {
        listen 8080;
        location / {
            proxy_pass http://app_backend;
        }
    }
}
```

For ordinary hostnames inside `upstream`, Nginx resolves the hostname when loading configuration. If DNS returns a container IP at load time, that address can keep being used even after the container is replaced with a new IP. DNS changes do not automatically update already-loaded upstream definitions.

Recovery options:
- Reload Nginx once DNS returns the new IP.
- Use dynamic upstream resolution supported by your Nginx version.
- Place a stable intermediary address such as a Docker service VIP, Kubernetes ClusterIP, or load balancer.
- Design deployments so old backends keep serving during the transition window.

Do not reflexively restart Nginx. First confirm service discovery updated and reloading will pick up the right address.

### proxy_pass with Literal Hostnames

Example:

```nginx
location / {
    proxy_pass http://app:8080;
}
```

When the host in `proxy_pass` is literal without variables, Nginx resolves it during config loading much like static upstreams. Adding a `resolver` directive does not automatically make literal hostnames re-resolve continuously.

### proxy_pass Using Variables and resolver

When the host in `proxy_pass` is supplied via a variable, Nginx requires `resolver` to resolve hostnames at request time:

```nginx
http {
    resolver 127.0.0.11 valid=10s ipv6=off;
    resolver_timeout 2s;

    server {
        listen 8080;

        location / {
            set $backend app:8080;
            proxy_pass http://$backend;
        }
    }
}
```

In this Docker example, `127.0.0.11` is the embedded DNS typically used on user-defined networks. Use this address only in matching Docker environments running that resolver. In Kubernetes or VMs, substitute your actual DNS resolver.

Meaning:
- `resolver` specifies which DNS server Nginx queries.
- `valid=10s` overrides DNS TTL to cache answers inside Nginx for 10 seconds.
- `resolver_timeout 2s` bounds how long Nginx waits on the resolver.
- `ipv6=off` suppresses AAAA queries when only IPv4 is needed; omit this if backends use IPv6.

Using variables affects how `proxy_pass` processes URIs. With variable-based `proxy_pass`, URI forwarding follows different rules than literal `proxy_pass`. Test concrete paths and queries in a lab, especially when replacing `/api/` with backend variables.

### Dynamic Upstream Resolution

On Nginx versions supporting the `resolve` parameter on upstream `server` directives, you can declare:

```nginx
http {
    resolver 10.0.0.53 valid=10s ipv6=off;
    resolver_timeout 2s;

    upstream app_backend {
        zone app_backend 64k;
        server app.internal.example:8080 resolve;
    }

    server {
        listen 8080;
        location / {
            proxy_pass http://app_backend;
        }
    }
}
```

This configuration requires:
- A resolver reachable from Nginx.
- A shared memory `zone` for the upstream.
- An Nginx version supporting `resolve` on upstream servers.
- DNS records returning multiple addresses if Nginx should update a peer pool.

The `resolve` parameter on upstream servers existed in NGINX Plus earlier; since **NGINX Open Source 1.27.3**, it is also supported in the open-source edition. On older OSS builds, do not assume the syntax works; use variable-based `proxy_pass` with `resolver`, upgrade versions, or route through a stable endpoint.

### Which Approach to Choose?

| Configuration Style | Resolution Timing | When DNS Changes |
| --- | --- | --- |
| `server app:8080` in static upstream | At config load | Typically requires reload or switching to dynamic resolution |
| Literal `proxy_pass http://app:8080` | At config load | Does not continuously refresh |
| `proxy_pass http://$backend` with `resolver` | Per request, cached per resolver config | Re-resolves after cache expiration |
| `server app.internal:8080 resolve` in upstream | Periodically via resolver per TTL/`valid` | Updates peers dynamically |
| Stable Service VIP / LB IP | DNS resolves to fixed address | Backend endpoints rotate behind the VIP |

## 4. Checking DNS from the Exact Environment

To isolate where stale answers live, query from where Nginx runs. Querying from a laptop or host is insufficient when containers use isolated resolvers.

### On a Linux Host

```bash
cat /etc/resolv.conf
getent ahosts app.internal.example
dig app.internal.example A
dig app.internal.example AAAA
dig +noall +answer app.internal.example A
```

- `getent` uses the OS name service switch, honoring `/etc/hosts`, NSS, and resolver configs.
- `dig` queries DNS directly via configured resolvers without reflecting every application-level cache.
- Comparing `getent` and `dig` exposes discrepancies between NSS/`hosts` and DNS responses.

### Inspecting systemd-resolved

On hosts running `systemd-resolved`:

```bash
resolvectl status
resolvectl query app.internal.example
resolvectl statistics
```

You can flush local caches once you confirm the local resolver holds stale entries:

```bash
sudo resolvectl flush-caches
```

This flushes only `systemd-resolved` caches on the local host. It does not clear recursive DNS servers, Docker embedded DNS, Nginx's internal cache, or application caches. If `/etc/resolv.conf` does not point to `systemd-resolved`, this command may not affect service resolution paths.

### Inside Docker Containers

Inspect:

```bash
docker exec nginx-container cat /etc/resolv.conf
docker exec nginx-container getent hosts app
docker exec nginx-container nslookup app 127.0.0.11
```

On user-defined bridge networks, Docker provides embedded DNS at `127.0.0.11` to resolve service/container names on the network. Read `/etc/resolv.conf` inside the container instead of hardcoding resolver IPs when network modes differ.

Verify both containers share a network:

```bash
docker inspect nginx-container
docker inspect app-container
docker network inspect app-network
```

Service names resolve only within shared networks. If the Nginx container is not on the same network as `app`, DNS returns `NXDOMAIN` or fails to resolve the name.

### Inside Kubernetes Pods

Inspect from the Pod running Nginx:

```bash
kubectl exec -n app-space deploy/nginx -- cat /etc/resolv.conf
kubectl exec -n app-space deploy/nginx -- getent hosts app-service
kubectl exec -n app-space deploy/nginx -- nslookup app-service.app-space.svc.cluster.local
```

Full Service names typically follow:

```text
<service>.<namespace>.svc.<cluster-domain>
```

The default cluster domain is usually `cluster.local`, though customizable. Use FQDNs when Nginx sits in another namespace to avoid search-domain resolution mistakes.

Check Service and `EndpointSlice`:

```bash
kubectl get svc app-service -n app-space -o wide
kubectl get endpointslice -n app-space -l kubernetes.io/service-name=app-service
kubectl get pods -n app-space -o wide
```

For normal Services, DNS returns a stable ClusterIP while `EndpointSlice` tracks Pod replacements. When Nginx targets ClusterIP, kube-proxy or equivalent dataplanes forward traffic to current endpoints. For headless Services (`clusterIP: None`), DNS returns Pod IPs directly; Nginx needs dynamic resolution or peer updates matching TTLs.

## 5. Docker Compose and DNS After Container Recreation

Docker Compose registers service names in network DNS. Service names stay stable across recreations while container IPs can change.

Example:

```yaml
services:
  nginx:
    image: nginx:stable
    ports:
      - "8080:80"
    networks:
      - app-net

  app:
    image: example/app:1.0
    expose:
      - "8080"
    networks:
      - app-net

networks:
  app-net:
```

Nginx can reach `app:8080` when both services share `app-net`. Recreating `app` updates Docker's DNS mapping to the new container IP. However, static Nginx upstream definitions may retain the IP resolved at config load time.

### Post-Recreation Workflow for app

1. Confirm the new `app` container is healthy and attached to the right network.
2. Query `app` from inside the Nginx container.
3. Confirm the new IP differs from the old IP if reassigned.
4. Check whether Nginx uses static upstreams or a dynamic resolver.
5. If static, reload Nginx once DNS returns the new IP or switch to dynamic resolution.
6. Send requests and inspect `$upstream_addr` in access logs.
7. Watch for connection errors to the old IP and drain old connections if needed.

Never hardcode container IPs in Compose configs. Service names provide cleaner discovery as long as Nginx refreshes resolutions appropriately.

## 6. Kubernetes Service, EndpointSlice, and Headless Services

Kubernetes presents two primary DNS patterns for Nginx proxying.

### ClusterIP Service

Standard Services expose a stable ClusterIP throughout the Service's lifetime. Backend Pods rotate and `EndpointSlice` updates endpoints; Nginx continues sending to the ClusterIP while the Kubernetes dataplane selects live Pod endpoints.

```text
Nginx Pod
   |
   v
app-service.app-space.svc.cluster.local
   |
   v
Stable ClusterIP
   |
   v
Service dataplane
   |--------|--------|
   v        v        v
 Pod A    Pod B    Pod C
```

This is usually the simplest choice when Nginx only needs a stable endpoint rather than managing individual Pod IPs.

If a Service is deleted and recreated, its ClusterIP can change. Verify the Service object and DNS responses afterward. Do not confuse Deployment rollouts (Pods change, Service stays intact) with Service recreation.

### Headless Service

A headless Service sets `clusterIP: None`; DNS returns Pod endpoint IPs instead of a single ClusterIP. This supports direct service discovery, requiring Nginx to track IP changes and handle departing peers.

Minimal manifest example:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: app-headless
  namespace: app-space
spec:
  clusterIP: None
  selector:
    app: app
  ports:
    - name: http
      port: 8080
      targetPort: 8080
```

Query:

```bash
kubectl exec -n app-space deploy/nginx -- nslookup app-headless.app-space.svc.cluster.local
```

When Pods rotate, headless DNS answers change. Nginx needs dynamic resolution or matching upstream updates; loading one IP statically risks continuing to hit stale Pods.

### Search Domains and Namespaces

Inside Pods, `/etc/resolv.conf` normally defines search suffixes and `ndots` options. Short names like `app-service` iterate through search suffixes as configured. Short names can accidentally resolve to a same-named service in another namespace or generate extra queries.

For clarity, use FQDNs:

```text
app-service.app-space.svc.cluster.local
```

Replace `cluster.local` with your actual cluster domain. When the Service lives in `app-space` and Nginx sits elsewhere, never rely solely on short names.

## 7. TTL, Negative Caching, and Deployment Timing

A DNS change does not mean every client switches to the new IP instantaneously.

### Planning TTL Before Backend Migration

Suppose you plan to switch an endpoint from an old IP to a new IP:

1. Ahead of the change window, reduce the record's TTL in authoritative DNS if possible.
2. Wait at least the previous TTL duration so stale resolver caches expire.
3. Prepare and health-check the new backend before shifting traffic.
4. Update DNS or service discovery.
5. Verify answers across multiple resolvers and from Nginx's network.
6. Keep the old backend serving during a transition window exceeding expected cache/connection lifetimes.
7. Decommission the old backend only after metrics show zero valid requests/connections reaching it.

If the old record carried a 3600-second TTL, lowering TTL today will not expire resolvers that already cached the 3600-second answer 30 seconds later. They can retain that answer for the remaining original TTL.

### NXDOMAIN After Creating a New Service

Before a new name existed, recursive resolvers may have cached `NXDOMAIN` per negative caching TTL. If you just created a Service/container name yet Nginx still fails to resolve it:
- Confirm the record/service exists in the right zone/namespace.
- Verify which resolver Nginx queries.
- Check negative TTL/SOA and wait for cache expiration.
- Avoid repeatedly restarting the entire proxy fleet while upstream resolver caches still serve `NXDOMAIN`.

Some service discovery systems publish only `Ready` endpoints. Check backend readiness, `EndpointSlice`, and DNS policies rather than checking only that Pods are `Running`.

### Overlap Between Old and New Backends

To avoid outages, bring up the new backend first, wait for health checks to pass, then switch endpoints. Keep the old backend running while:
- Old DNS TTLs/caches may still be valid.
- Nginx resolver caches may still hold old addresses.
- Keepalive connections or in-flight requests are draining.
- Clients may briefly retry old endpoints.

This is the overlap/drain principle. Deleting old containers the instant new containers start causes proxies holding old IPs to emit 502/504 errors.

## 8. Upstream Keepalive and Existing Sockets Are Not DNS Cache

A frequently misdiagnosed case is DNS already updated while Nginx still routes requests to the old backend. The culprit may be sockets opened before the DNS change.

### DNS Cache and Open Sockets Are Distinct States

- DNS cache decides which address is used when opening a *new* connection.
- Established TCP connections continue using the old IP/port until closed or broken.
- Upstream keepalives retain idle connections for reuse.
- WebSockets, gRPC streams, and long-lived connections can outlive DNS TTLs.

DNS TTL expiration never forcibly closes open TCP sockets. Likewise, reloading a DNS resolver does not guarantee active sockets vanish immediately.

### Inspecting Connections to Backends

On the Nginx host/container:

```bash
ss -tnp
ss -tnp dst 10.0.2.15
```

Replace the example IP with the old backend IP. If tools are missing inside the container, inspect from the host/network namespace with socket visibility.

Cross-reference access logs with `upstream_addr`, `upstream_status`, `upstream_connect_time`, and `upstream_response_time`:

```nginx
log_format upstream_debug
    '$remote_addr $host "$request" $status '
    'upstream=$upstream_addr '
    'upstream_status=$upstream_status '
    'connect=$upstream_connect_time '
    'response=$upstream_response_time';

access_log /var/log/nginx/upstream-debug.log upstream_debug;
```

These variables reveal which peer received the request and how long it took. Ensure log formats leak no sensitive data; enable debug logging only for bounded diagnostic windows.

### Draining Connections Before Removing a Backend

During deployments:
- Mark the old backend to stop receiving new connections if supported by the LB/discovery layer.
- Wait for active requests and long-lived streams to finish within a drain timeout.
- Watch active connections and upstream addresses in logs.
- After the grace window, terminate/remove the old backend per policy.
- WebSocket/gRPC clients should implement reconnect/retry logic when connections close.

Never shrink `keepalive_timeout` globally or arbitrarily restart Nginx to fix one stale endpoint; choose draining strategies tailored to the workload.

## 9. Safe Dynamic DNS Configuration in Nginx

There are two common patterns. Pick based on version, topology, and peer management needs.

### Pattern A: proxy_pass Using Variables

```nginx
http {
    resolver 10.96.0.10 valid=15s ipv6=off;
    resolver_timeout 2s;

    server {
        listen 8080;
        server_name proxy.internal;

        location /api/ {
            set $backend app-service.app-space.svc.cluster.local:8080;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_pass http://$backend;
        }
    }
}
```

Replace `10.96.0.10` with the cluster's real DNS resolver. This assumes the Nginx Pod can query that resolver. In Docker, `127.0.0.11` may be needed if embedded DNS is active.

Note on URIs: when `proxy_pass` contains variables, Nginx forwards URIs according to `proxy_pass` variable semantics. If preserving the `/api/...` path is required, test concrete request URIs via access/backend logs and adjust accordingly. Never deploy this pattern without verifying path/query handling.

### Pattern B: upstream server resolve

Available in NGINX Open Source 1.27.3+ or supported NGINX Plus releases:

```nginx
http {
    resolver 10.96.0.10 valid=15s ipv6=off;
    resolver_timeout 2s;

    upstream app_pool {
        zone app_pool 64k;
        server app-service.app-space.svc.cluster.local:8080 resolve;
        keepalive 32;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_pass http://app_pool;
        }
    }
}
```

`zone` shares upstream state across workers and is mandatory for dynamic resolution. `keepalive` caches idle connections per worker; it does not cap total upstream connections. When DNS changes, already-open connections retain their own lifecycle.

If an older binary lacks `resolve` support in upstream servers, `nginx -t` will reject the parameter as invalid. Verify `nginx -v` and version documentation before deploying.

### Choosing TTL and resolver_timeout

- Short TTLs update endpoints faster yet increase DNS query load.
- Overly long TTLs prolong stale address usage.
- Extremely short TTLs under unstable DNS strain resolvers and trigger lookup errors under load.
- `resolver_timeout` must accommodate network latency without stalling requests on DNS indefinitely.
- Configure only trusted, reachable resolvers with infrastructure redundancy.
- Do not disable AAAA queries with `ipv6=off` if IPv6 is required.

Never use public resolvers for internal service names whose zones are not published externally. Use resolvers inside the network/cluster authorized to resolve private zones.

## 10. Diagnosing with Logs and DNS Tools

Solid diagnostics compare three facts: DNS answers, the actual upstream address Nginx used, and backend health.

### Querying Multiple Resolvers

```bash
dig @10.0.0.53 app.internal.example A
dig @10.0.0.54 app.internal.example A
dig @10.0.0.53 app.internal.example AAAA
```

Substitute your real DNS server addresses. If two resolvers disagree, inspect caching, forwarding/replication, DNS views, and zone update timestamps.

Query the authoritative server:

```bash
dig app.internal.example NS
dig @ns1.example.net app.internal.example A
```

Identify the real authoritative nameservers. Compare authoritative answers against recursive answers to see whether the record changed at the origin or only an intermediate cache is stale.

### Checking from Nginx Runtime

In containers:

```bash
docker exec nginx-container getent hosts app
docker exec nginx-container cat /etc/resolv.conf
```

When Nginx uses its own internal resolver, `getent` does not necessarily mirror Nginx's internal cache. Combine with logged `$upstream_addr` and Nginx config checks.

In Kubernetes:

```bash
kubectl exec -n app-space deploy/nginx -- nslookup app-service.app-space.svc.cluster.local
kubectl get endpointslice -n app-space -l kubernetes.io/service-name=app-service -o wide
kubectl get pods -n app-space -o wide
```

If DNS returns the right ClusterIP yet `EndpointSlice` is empty, inspect Service selectors/labels/readiness. If `EndpointSlice` is accurate yet Nginx connects to an old IP, check whether Nginx targets ClusterIP or Pod IPs directly.

### Verifying the Actual Upstream Used

Temporarily add a log format recording `$upstream_addr` and `$upstream_status`. Send a request with a request ID and locate that ID across:
- Nginx access/error logs.
- Backend access/application logs.
- Load balancer/service mesh logs if present.

If `$upstream_addr` still shows the old IP while container DNS returns the new IP, suspect static upstreams or Nginx resolver caching. If `$upstream_addr` shows the new IP yet requests still fail, inspect routes, firewalls, ports, readiness, or backend processes.

### Common Error Messages

| Symptom | Investigation Direction |
| --- | --- |
| `host not found in upstream` at `nginx -t`/start | DNS failed to resolve at load time, typo, or resolver not ready yet |
| `no resolver defined to resolve` | `proxy_pass` uses a variable hostname without a `resolver` directive |
| `could not be resolved` | Resolver timeout, `NXDOMAIN`, network, or DNS zone issue |
| `connect() failed (111: Connection refused)` | IP/port may be right yet backend is not listening or endpoint unready |
| `connect() failed (113: No route to host)` | Network route/firewall issue or unreachable endpoint |
| `upstream timed out` | Slow backend, packet drops, stale endpoint, or mismatched timeouts |
| Requests hit old IP | Static upstream, resolver cache, or stale keepalive sockets |
| Intermittent success/failure | Differing resolvers/peers, unhealthy endpoints, or multi-IP DNS |
| `NXDOMAIN` after creating service | Wrong namespace/zone, negative caching, or unpublished service |
| DNS is right yet 502 persists | Check `$upstream_addr`, connection reuse, readiness, and logs |

## 11. Lab: Replacing a Backend Container and Observing DNS

This lab uses Docker Compose. Run in local/staging environments; never use example settings directly in production.

### Step 1 — Create Two Services on the Same Network

Create a Compose file with Nginx and a simple HTTP backend. The backend image here is illustrative; use an image available and permitted in your lab.

```yaml
services:
  nginx:
    image: nginx:1.27
    ports:
      - "8080:80"
    volumes:
      - ./nginx.conf:/etc/nginx/conf.d/default.conf:ro
    networks: [app-net]

  app:
    image: hashicorp/http-echo:1.0.0
    command: ["-listen=:8080", "-text=backend-v1"]
    networks: [app-net]

networks:
  app-net:
```

Nginx must proxy to `app:8080`. Ensure both services share the network; minimal Nginx images may lack `getent` or `nslookup`, in which case use a debug container on the same network.

Create `nginx.conf` alongside the Compose file starting with a static upstream hostname:

```nginx
server {
    listen 80;

    location / {
        proxy_pass http://app:8080;
    }
}
```

### Step 2 — Verify Initial DNS and IP

```bash
docker compose up -d
docker compose ps
docker compose exec nginx cat /etc/resolv.conf
docker compose exec nginx getent hosts app
```

Record the IP resolved for service name `app`. Send a request through Nginx and confirm the response comes from `backend-v1`.

### Step 3 — Observe IP After Recreation

```bash
docker compose up -d --force-recreate app
docker compose ps
docker compose exec nginx getent hosts app
```

If the IP changed, service DNS now points to the new container. If the same IP happened to be reassigned, verify container IDs and backend responses rather than assuming DNS failed to update based solely on IP.

### Step 4 — Compare Nginx Upstream Behavior

Test the static upstream config and inspect `$upstream_addr`. If Nginx keeps using the old IP, reload after verifying new DNS or switch to a dynamic resolver. Compare responses after reloading.

Do not run `docker compose restart nginx` as the default move; restarting masks the cause and causes disruption. The goal is proving which resolution behavior Nginx uses.

### Step 5 — Test a Dynamic Resolver

In a separate lab edit, replace `nginx.conf` with a dynamic resolver configuration:

```nginx
resolver 127.0.0.11 valid=5s ipv6=off;
resolver_timeout 2s;

server {
    listen 80;

    location / {
        set $backend app:8080;
        proxy_pass http://$backend;
    }
}
```

Validate configuration inside the container then reload Nginx to load the new config:

```bash
docker compose exec nginx nginx -t
docker compose exec nginx nginx -s reload
```

Send requests before and after recreating `app`. Watch `$upstream_addr` to confirm Nginx picks up the new address after the resolver cache expires.

### Step 6 — Clean Up Lab

```bash
docker compose down
```

Run only inside the lab Compose directory. On shared environments, verify project names so you do not tear down another application's containers/networks.

## 12. Remediation and Recovery Table

| Cause | Remediation | Post-Fix Verification |
| --- | --- | --- |
| Resolver cache holds stale IP | Wait out TTL or flush the exact cache layer once new record confirmed | Query again from the right resolver and network |
| Static Nginx upstream hostname | Reload after DNS updates or switch to dynamic resolution | `$upstream_addr` points to new IP |
| Missing `resolver` with variable `proxy_pass` | Declare reachable `resolver` and `resolver_timeout` | `nginx -t`, live request, and error logs |
| Nginx version lacks upstream `resolve` | Upgrade appropriately or use variable `proxy_pass` pattern | Check `nginx -v` and `nginx -t` |
| Docker containers on different networks | Attach services to shared user-defined network or fix discovery | `getent hosts` inside Nginx container |
| Kubernetes wrong namespace/FQDN | Use Service FQDN with right namespace and cluster domain | `nslookup` from Pod |
| Headless Service returns new Pod IPs | Enable dynamic resolution or use ClusterIP Service if appropriate | Compare DNS answer, `EndpointSlice`, and `$upstream_addr` |
| Cached `NXDOMAIN` | Confirm service/record exists, wait out negative TTL, or clear exact resolver cache | Query authoritative and recursive servers |
| New backend not `Ready` | Fix readiness/selector/health and keep old backend during transition | `EndpointSlice`/health checks show healthy endpoints |
| Keepalive connections still reach old IP | Drain connections and wait for in-flight requests/sessions to end | Sockets and logs show no traffic to old backend |
| Split-horizon DNS | Query resolver matching the right network and DNS view | Compare responses from Pod/host/recursive resolvers |
| DNS returns both A/AAAA yet one family fails | Check IPv4/IPv6 routes/firewalls/listeners or adjust query policy | Test IPv4 and IPv6 separately |

### Quick Isolation Sequence

1. Record hostname, port, old backend IP, and deployment timestamp.
2. Query A/AAAA from authoritative DNS and recursive resolvers.
3. Re-query from inside the exact Nginx container/Pod.
4. Check `/etc/resolv.conf`, search domains, networks, and namespaces.
5. Determine whether the upstream uses static hostnames, literal `proxy_pass`, or dynamic resolution.
6. Verify Nginx version and configured `resolver`/`valid`/`resolve`.
7. Check `$upstream_addr` and sockets to separate DNS cache from persistent connections.
8. Check Service/`EndpointSlice`/readiness or Docker networks.
9. Update resolver/upstream and reload/drain cleanly.
10. Confirm new requests reach the new backend, error rates drop, and the old backend receives zero traffic.

## 13. Self-Check Exercises and Suggested Answers

**Exercise 1.** Why can Nginx keep connecting to an old IP after a backend container gets a new IP?

*Hint:* Nginx may have resolved the hostname when loading a static upstream and kept that address; changing DNS records does not alter already-loaded addresses.

**Exercise 2.** Does a 30-second TTL guarantee every client switches IPs in 30 seconds?

*Hint:* No. Resolvers have min/max TTLs, applications cache separately, Nginx caches per config, and open connections live on their own schedules.

**Exercise 3.** Why can `getent hosts` and `dig` return different answers?

*Hint:* `getent` goes through NSS and may read `/etc/hosts`; `dig` queries DNS resolvers directly, observing different resolution paths.

**Exercise 4.** When is Nginx's `resolver` used for hostnames in `proxy_pass`?

*Hint:* When the hostname is resolved dynamically, such as `proxy_pass` using variables; literal hostnames do not refresh continuously merely because `resolver` is present.

**Exercise 5.** What does `valid=10s` inside `resolver` do?

*Hint:* Overrides DNS response cache duration inside Nginx to 10 seconds.

**Exercise 6.** How does `server app:8080` differ from `server app:8080 resolve`?

*Hint:* The first resolves at config load time; the second performs dynamic resolution when supported by the version, requiring `resolver` and a shared-memory zone.

**Exercise 7.** Since which version does NGINX Open Source support `resolve` on upstream servers?

*Hint:* Since 1.27.3; previously this feature was limited to NGINX Plus.

**Exercise 8.** Does a Docker Compose service name stay stable when recreating a container?

*Hint:* The service name stays constant on the network while container IPs can change. Nginx still needs a mechanism to refresh DNS/upstream state.

**Exercise 9.** How does a Kubernetes ClusterIP Service differ from a headless Service?

*Hint:* Standard Services return a stable ClusterIP and the dataplane selects Pod endpoints; headless Services return endpoint Pod IPs directly via DNS.

**Exercise 10.** Why can requests still hit an old IP even after DNS returns the new IP?

*Hint:* Nginx may be reusing TCP keepalive or long-lived connections already opened to the old backend.

**Exercise 11.** What failure can negative caching cause right after creating a new service?

*Hint:* Resolvers may still cache `NXDOMAIN` from before the service existed, blocking resolution of the new name temporarily.

**Exercise 12.** Should old containers be deleted immediately when new containers turn healthy?

*Hint:* Not if proxies still cache old IPs or hold active connections/requests. Maintain overlap, drain cleanly, and remove only after valid traffic drops to zero.

**Exercise 13.** Why is querying DNS from a laptop insufficient to verify how an Nginx Pod resolves names?

*Hint:* The Pod has different resolvers, namespaces, search domains, and DNS views than your laptop.

**Exercise 14.** Which log variable reveals which backend IP Nginx actually connected to?

*Hint:* `$upstream_addr`, paired with `$upstream_status` and connect/response timings.

## 14. Deployment Checklist and Conclusion

- [ ] Recorded hostname, record type, old/new IPs, TTL, and deployment time.
- [ ] Checked authoritative and recursive DNS responses.
- [ ] Verified DNS from the exact host/container/Pod running Nginx.
- [ ] Checked `/etc/resolv.conf`, NSS, search domains, and split-horizon views.
- [ ] Identified static upstream hostnames vs. dynamic resolution.
- [ ] Verified Nginx version before using upstream `resolve`.
- [ ] Configured reachable, trusted resolvers with sensible TTLs.
- [ ] Checked Docker networks/service names or Kubernetes Services/`EndpointSlice`s.
- [ ] Distinguished ClusterIP Services from headless Services returning Pod IPs.
- [ ] Checked `$upstream_addr` to confirm actual IPs used by Nginx.
- [ ] Checked keepalives and long-lived connections before blaming stale DNS cache.
- [ ] Kept old backends alive during overlap; drained before removing.
- [ ] Reloaded/reconfigured Nginx appropriately after validating config.
- [ ] Confirmed new requests hit the new backend, health/error rates, and logs.
- [ ] Prepared DNS/upstream rollback plan and closed transition only once old backend traffic reached zero.

**Conclusion:** Stale DNS after replacing containers or deploying upstreams arises across multiple state layers: resolver caches, how Nginx loads hostnames, service discovery, and open upstream sockets. Query from the exact runtime environment, verify whether Nginx uses static upstreams or dynamic resolution, inspect actual IPs via `$upstream_addr`, and separate DNS caching from keepalive sockets. Deploy new backends first, keep old endpoints alive through an overlap window, drain cleanly, and remove old backends only after confirming traffic shifted completely.

### Official References

- [NGINX — ngx_http_core_module: resolver](https://nginx.org/en/docs/http/ngx_http_core_module.html#resolver): DNS `resolver`, `valid`, and `resolver_timeout`.
- [NGINX — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): upstream servers, dynamic `resolve`, `zone`, and `keepalive`.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_pass` and URI/variable handling.
- [Docker — Networking overview](https://docs.docker.com/engine/network/): user-defined networks and service/container name resolution.
- [Docker Compose — Networking](https://docs.docker.com/compose/how-tos/networking/): service discovery and IP changes on container recreation.
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/): Service DNS, Pod DNS, and headless Services.
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/): Service endpoint lists.
- [RFC 2308 — Negative Caching of DNS Queries](https://www.rfc-editor.org/rfc/rfc2308): negative caching for `NXDOMAIN`/`NODATA`.
