# Cannot Connect: URL, Port, TLS, Proxy, and Service Status

> **Chapter:** Troubleshooting  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Diagnosing connection errors from applications, Telegraf, CLI, dashboards, or reverse proxies to InfluxDB. This guide proceeds layer by layer: URL and DNS, bind address and port, Docker/Kubernetes/network, HTTP API path, TLS/certificate, proxy, and process status. Examples distinguish between InfluxDB 1.x, 2.x, 3 Core, and 3 Enterprise.

## 1. Classify the Error Before Changing Configuration

A “cannot connect” message is not enough to conclude that InfluxDB has stopped. A request must pass through multiple layers:

~~~text
Client / Telegraf / CLI
        |
        v
URL + DNS + proxy environment
        |
        v
Network route + firewall + security group
        |
        v
Host port / Docker publish / Kubernetes Service
        |
        v
InfluxDB bind address + HTTP listener
        |
        v
TLS handshake + certificate validation
        |
        v
HTTP route + API version + authentication
        |
        v
InfluxDB process health + storage dependencies
~~~

Identify which layer the request fails at before changing ports, disabling TLS, or restarting the server. A DNS error, port mapping error, certificate error, API path error, and token error all manifest as “cannot connect” on the application side, yet their fixes are completely different.

Distinguish three situations:

- **Cannot open a TCP connection:** usually a wrong host/port, no listener, binding to the wrong interface, a firewall, or the service not running.
- **TCP opens but HTTP/TLS fails:** usually a wrong scheme, TLS handshake failure, certificate issue, proxy issue, or HTTP route mismatch.
- **HTTP returns a response but the application still reports an error:** usually an API path/method error, authentication/authorization failure, invalid request parameters, or health state.

Do not treat every non-200 HTTP status code as a lost connection. For example, `204 No Content` is a common success response for ping and write endpoints; `401` proves the request reached the HTTP server but authentication failed.

## 2. Identify the Product and Version Before Checking the URL

InfluxDB spans multiple generations with different ports, API routes, authentication methods, and health endpoints. Do not copy a URL from an application running a different version.

| Product | Default HTTP port | Quick check endpoints | Common authentication |
| --- | ---: | --- | --- |
| InfluxDB OSS 1.x | 8086 | `GET /ping`, `GET /health` (if supported by version) | Disabled by default; if enabled, username/password |
| InfluxDB OSS 2.x | 8086 | `GET /ping`, `GET /health`, `GET /ready` | `Authorization: Token ...` |
| InfluxDB 3 Core | 8181 | `GET /ping`, `GET /health`, `GET /api/v1/health` | `Authorization: Bearer ...` for protected endpoints |
| InfluxDB 3 Enterprise | 8181 | `GET /ping`, `GET /health`, `GET /api/v1/health` | Bearer token; health requires appropriate system permission or admin |

For InfluxDB 1.x/2.x, the default port is 8086. InfluxDB 3 Core and Enterprise bind the HTTP API on `0.0.0.0:8181` by default. The actual port may differ if configuration overrides it.

### 2.1. Identify the Version Using GET /ping

On the host running the server:

~~~bash
# InfluxDB 1.x or 2.x
curl -i --connect-timeout 3 http://127.0.0.1:8086/ping

# InfluxDB 3 Core or Enterprise
curl -i --connect-timeout 3 http://127.0.0.1:8181/ping
~~~

Read the response headers:

- `X-Influxdb-Version: 1.x...` with `X-Influxdb-Build: OSS`: InfluxDB OSS 1.x.
- `X-Influxdb-Version: 2.x...` with `X-Influxdb-Build: OSS`: InfluxDB OSS 2.x.
- `X-Influxdb-Version: 3.x...` and `X-Influxdb-Build: Core`: InfluxDB 3 Core.
- `X-Influxdb-Version: 3.x...` and `X-Influxdb-Build: Enterprise`: InfluxDB 3 Enterprise.

InfluxDB 1.x and 2.x typically return `204 No Content` from ping. InfluxDB 3 returns version information in headers and a JSON body. With InfluxDB 3, use **GET**, do not use `curl -I`/HEAD: HEAD `/ping` returns `404 Not Found`.

`/ping` is a quick identification method, not proof that all API routes, tokens, or storage are working. Once you know the version, check health and test the exact API path for your workload.

### 2.2. A URL Must Have the Correct Scheme, Host, and Port

Examples:

~~~text
http://localhost:8086
https://influx.example.internal:8086
http://influxdb3:8181
https://metrics.example.com
~~~

Verify each component:

- The `http://` or `https://` scheme must match the actual listener.
- The host must resolve to the right server, service, or load balancer.
- The port must be the port visible to the client, not necessarily the container port.
- The API path must match the generation and must not be rewritten by a proxy.
- Do not append arbitrary trailing `/` or base paths if the client/plugin already appends the endpoint.

In Telegraf configurations, client libraries, or applications, the URL field is usually a base URL; the plugin appends `/write`, `/api/v2/write`, or the corresponding route automatically. If you pre-fill the full endpoint into a field that only expects a base URL, the application can construct a URL with duplicated paths.

## 3. Check the API Path by InfluxDB Generation

A successful TCP connection still produces errors if the wrong API path is called. The table below lists common HTTP API routes; not all compatibility routes offer the same features across every release.

| Use case | InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3 Core/Enterprise |
| --- | --- | --- | --- |
| Ping/version | `/ping` | `/ping` | `/ping` |
| Health | `/health` on supported versions | `/health`, `/ready` | `/health`, `/api/v1/health` |
| Write line protocol | `POST /write?db=...` | `POST /api/v2/write?org=...&bucket=...` | `POST /api/v3/write_lp?db=...`; `/write` and `/api/v2/write` compatibility routes exist |
| Query | `GET/POST /query` (InfluxQL) | `POST /api/v2/query` (Flux); `/query` for v1-compatible InfluxQL | `GET/POST /api/v3/query_sql`, `/api/v3/query_influxql`; v1-compatible `/query` exists |
| UI | UI depending on installation | UI at server root | API at root; built-in Explorer depends on edition/version/mode |

### 3.1. Examples of Identifying API Path Errors

If a 2.x server receives a request to `/api/v3/write_lp`, the route may not exist. If a 3.x server receives a request to `/api/v2/write`, the compatibility route may work, but the request must still use the proper query parameters and auth scheme. HTTP `404` can mean a wrong path or a route that does not exist in that edition/version; do not try to solve it by changing firewall rules.

InfluxDB 3 Core/Enterprise uses `/api/v3/write_lp` for new workloads; `/write` and `/api/v2/write` are for v1/v2 compatibility workloads. Choose the endpoint based on the client/plugin rather than relying solely on whether the server accepts legacy routes.

### 3.2. Non-Destructive Smoke Tests

Test ping first:

~~~bash
curl -i --connect-timeout 3 --max-time 10 \
  http://127.0.0.1:8181/ping
~~~

Then test health with an appropriate token:

~~~bash
curl -i --connect-timeout 3 --max-time 10 \
  http://127.0.0.1:8181/health \
  --header "Authorization: Bearer $INFLUX_TOKEN"
~~~

Do not use the write endpoint to test connectivity if you have not yet verified the database/bucket, token, and test data. Ping does not mutate data.

## 4. Diagnose DNS and Network Routing

### 4.1. Check DNS

On Linux:

~~~bash
getent hosts influx.example.internal
nslookup influx.example.internal
dig +short influx.example.internal
~~~

On Windows PowerShell:

~~~powershell
Resolve-DnsName influx.example.internal
~~~

If DNS returns the wrong IP, check DNS records, search domains, split-horizon DNS, VPN, and resolver caches. If an internal hostname only resolves while connected to a VPN, a client running outside the VPN cannot reach it even if InfluxDB is healthy.

### 4.2. Check TCP Port

On Linux:

~~~bash
nc -vz influx.example.internal 8086
nc -vz influx3.example.internal 8181
~~~

On Windows:

~~~powershell
Test-NetConnection influx.example.internal -Port 8086
Test-NetConnection influx3.example.internal -Port 8181
~~~

`TcpTestSucceeded: True` or a `succeeded` result only proves the TCP handshake reached an endpoint. It does not confirm that TLS, HTTP routes, tokens, or databases are ready.

### 4.3. Check Routes and Firewalls

If localhost connects but a client from another machine times out, check:

1. Host firewall on the server.
2. Cloud security groups / network ACLs.
3. VPN routes and subnet routes.
4. Kubernetes NetworkPolicy.
5. Firewalls between the proxy/load balancer and InfluxDB.
6. Docker port publishing or Kubernetes Service port mapping.

Do not expose InfluxDB ports to the Internet just to test. Use an administrative network or loopback port-forward; only open access to required source CIDRs after confirming TLS and authentication.

## 5. Check Listeners and Bind Addresses

### 5.1. Listeners on Linux

~~~bash
sudo ss -lntp | grep -E ':(8086|8181)\b'
sudo lsof -nP -iTCP:8086 -sTCP:LISTEN
sudo lsof -nP -iTCP:8181 -sTCP:LISTEN
~~~

Interpretation:

- `127.0.0.1:8086` only accepts loopback connections. Clients on another host or another container cannot connect directly to that listener.
- `0.0.0.0:8086` listens on all IPv4 interfaces; firewalls may still block traffic.
- `:::8086` is typically an IPv6 wildcard; whether it accepts IPv4 depends on OS/socket settings.
- No listener: the service is not running, failed to start, the HTTP endpoint is disabled, or a different port is configured.

### 5.2. InfluxDB 1.x

The HTTP bind address is in the `[http]` section under key `bind-address`; the default is `:8086`. The corresponding environment variable is `INFLUXDB_HTTP_BIND_ADDRESS`.

~~~toml
[http]
  bind-address = ":8086"
  enabled = true
~~~

If bound to `127.0.0.1:8086`, only clients on the same host can connect. If clients from another network need to connect, bind to the appropriate interface or wildcard, then restrict sources via firewall.

### 5.3. InfluxDB 2.x

The default `http-bind-address` is `:8086`. It can be overridden via CLI:

~~~bash
influxd --http-bind-address=:8086
~~~

The environment variable is `INFLUXD_HTTP_BIND_ADDRESS`. If you change the port, also update client URLs, container mappings, Services, probes, and proxy upstreams.

### 5.4. InfluxDB 3 Core and Enterprise

The default `--http-bind` is `0.0.0.0:8181`; the environment variable is `INFLUXDB3_HTTP_BIND_ADDR`. Example binding loopback on the host:

~~~bash
influxdb3 serve \
  --node-id=node0 \
  --http-bind=127.0.0.1:8181
~~~

With Docker, the server usually needs to bind `0.0.0.0:8181` inside the container; restrict host exposure via port publishing:

~~~bash
docker run -d \
  --name influxdb3 \
  --publish 127.0.0.1:8181:8181 \
  influxdb:3.12.3-core
~~~

In this example, `127.0.0.1:8181` is the host port accessible only from the host; the trailing `8181` is the container port. Docker images declare ports, but do not automatically publish them to the host. If clients on other hosts need access, intentionally configure publishing/firewall/proxy after creating an admin token.

## 6. Docker and Kubernetes: Container Port Differs from External Port

### 6.1. Docker Port Mapping

Check:

~~~bash
docker ps --format "table {{.Names}}\t{{.Ports}}"
docker port influxdb3
docker inspect influxdb3 --format '{{json .NetworkSettings.Ports}}'
docker logs --tail 100 influxdb3
~~~

Common cases:

| Configuration | Behavior |
| --- | --- |
| No `-p`/`--publish` | Host has no port mapping; other containers on the same Docker network can still reach the container port |
| `127.0.0.1:8181:8181` | Accessible only from host loopback |
| `8181:8181` | Host port 8181 published on interfaces per Docker configuration |
| `8282:8181` | Clients on the host use port 8282; inside the container it remains 8181 |

Do not change `--http-bind` inside the container just to change the host port. Usually you only need to change the left-hand port of the mapping and update the client URL.

If the client is also on the Docker network, use the container's DNS/service name and the **container port**, for example `http://influxdb3:8181`; do not use host `localhost`, because localhost inside a container refers to the client container itself.

### 6.2. Kubernetes Service and EndpointSlice

Inspect the pod, service, and endpoints:

~~~bash
kubectl get pods -o wide
kubectl get svc
kubectl get endpoints
kubectl get endpointslices
kubectl describe svc influxdb
kubectl describe pod influxdb-0
~~~

Cross-check the three ports:

- `containerPort`: the port the process listens on inside the container; declaring this alone does not open a port.
- `Service.port`: the port clients call via the Service.
- `Service.targetPort`: the port the Service forwards to on the container.

Example Service for InfluxDB 3:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: influxdb3
spec:
  selector:
    app: influxdb3
  ports:
    - name: http
      port: 8181
      targetPort: 8181
      protocol: TCP
~~~

If the Service lacks a matching EndpointSlice/endpoint, check selector labels, pod readiness, and port names/numbers. If endpoints exist but connections time out, check NetworkPolicy, CNI, node firewalls, and routes.

Test directly via port-forward to isolate Service/Ingress errors from process errors:

~~~bash
kubectl port-forward svc/influxdb3 18181:8181
~~~

In another terminal:

~~~bash
curl -i http://127.0.0.1:18181/ping
~~~

If port-forward works but the Ingress URL does not, investigate the ingress controller, TLS termination, host rules, and path rewrites.

## 7. TLS: Distinguish Wrong Scheme, Handshake, and Certificate

### 7.1. HTTP/HTTPS Mismatch

If the server requires HTTPS but the client calls `http://`, the server may close the connection or return a protocol error. If the server only serves HTTP while the client calls `https://`, the TLS handshake fails before any HTTP response.

Test each scheme according to the known configuration:

~~~bash
curl -v --connect-timeout 3 http://influx.example.internal:8086/ping
curl -v --connect-timeout 3 https://influx.example.internal:8086/ping
~~~

Do not enable both protocols randomly. Confirm where the server configuration or proxy terminates TLS.

### 7.2. Verify Certificate, SNI, and Hostname

~~~bash
openssl s_client \
  -connect influx.example.internal:8181 \
  -servername influx.example.internal \
  -showcerts \
  -verify_return_error
~~~

Check:

- The certificate is not expired and has been renewed.
- The SAN includes the hostname used by the client; do not rely solely on legacy Common Name.
- The certificate chain includes all intermediate CAs.
- The client trust store contains the signing CA.
- SNI matches the hostname; connecting by IP can cause a proxy/server to return a different certificate.
- The certificate and private key match, and the process has read permissions.
- Client/server clocks do not have significant skew causing validity period errors.

If using an internal CA:

~~~bash
curl --cacert /etc/ssl/certs/internal-ca.pem \
  -i https://influx.example.internal:8181/ping
~~~

Only use `curl -k`/`--insecure` in an isolated test to separate trust-chain errors from routing errors. Do not leave this option in Telegraf, SDKs, production jobs, or standard operating procedures; it disables server identity verification.

### 7.3. TLS Configuration by Generation

| Version | Common server configuration |
| --- | --- |
| InfluxDB 1.x | `[http] https-enabled = true`, `https-certificate`, `https-private-key` |
| InfluxDB 2.x | `--tls-cert` and `--tls-key`; environment variables `INFLUXD_TLS_CERT`, `INFLUXD_TLS_KEY` |
| InfluxDB 3 Core/Enterprise | `--tls-cert` and `--tls-key`; environment variables `INFLUXDB3_TLS_CERT`, `INFLUXDB3_TLS_KEY` |

InfluxDB 1.x example:

~~~toml
[http]
  https-enabled = true
  https-certificate = "/etc/ssl/influxdb.crt"
  https-private-key = "/etc/ssl/influxdb.key"
~~~

InfluxDB 2.x or 3.x example:

~~~bash
# InfluxDB 2.x
influxd \
  --tls-cert=/etc/ssl/influxdb.crt \
  --tls-key=/etc/ssl/influxdb.key

# InfluxDB 3 Core/Enterprise
influxdb3 serve \
  --tls-cert=/etc/ssl/influxdb.crt \
  --tls-key=/etc/ssl/influxdb.key
~~~

After replacing cert/key files, restart the service according to your version's procedure and check the certificate loading logs. Do not confuse client-to-server TLS with inter-node TLS in Enterprise or TLS from InfluxDB to object storage; they are separate connections.

### 7.4. Common TLS Errors

| Message | Possible cause | Resolution |
| --- | --- | --- |
| `certificate signed by unknown authority` | Client does not trust the CA | Install the CA chain or specify `--cacert` |
| `certificate is valid for ..., not ...` | Hostname does not match SAN | Use the correct hostname or reissue the cert |
| `certificate has expired` | Cert expired or clock skew | Renew cert, check NTP |
| `wrong version number` | Calling HTTPS against an HTTP listener or proxy protocol mismatch | Verify scheme and upstream protocol |
| `remote error: tls: handshake failure` | Incompatible cipher/protocol/client cert/SNI | Check TLS version, SNI, mTLS, and server logs |
| `permission denied` when loading key | Process cannot read private key | Fix owner/mode/secret mount for the service user |

Never fix certificate errors by permanently disabling TLS verification.

## 8. Reverse Proxy, Ingress, and Environment Proxies

### 8.1. Determine Where TLS Terminates

A request can follow one of two models:

~~~text
Client --HTTPS--> Nginx/Ingress --HTTP--> InfluxDB

Client --HTTPS--> Nginx/Ingress --HTTPS--> InfluxDB
~~~

In the first model, the public certificate lives on the proxy; InfluxDB may listen only on HTTP inside a private network. In the second model, the proxy must also trust the upstream InfluxDB certificate and configure appropriate SNI/CA settings.

Avoid terminating TLS across multiple hops without clearly specifying each hop's scheme. If a proxy forwards HTTP while the upstream listens only on HTTPS, the proxy typically returns `502 Bad Gateway` and logs a protocol error.

### 8.2. Nginx Reverse Proxy Example

Example using a dedicated hostname and preserving API paths:

~~~nginx
upstream influxdb_backend {
    server 127.0.0.1:8181;
    keepalive 16;
}

server {
    listen 443 ssl;
    server_name influx.example.internal;

    ssl_certificate     /etc/nginx/tls/influx.crt;
    ssl_certificate_key /etc/nginx/tls/influx.key;

    client_max_body_size 10m;

    location / {
        proxy_pass http://influxdb_backend;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_connect_timeout 5s;
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
    }
}
~~~

This is an illustrative configuration for the InfluxDB 3 HTTP API listening on HTTP over loopback. Adjust upstream, TLS, request size, and timeouts for your server version, workload, and security policy. InfluxDB 3 has `--max-http-request-size` defaulting to 10mb in current configuration documentation; proxy limits should align with server limits and client batch sizes.

Items to verify:

- `proxy_pass` does not unintentionally add or strip a path prefix.
- Host header and scheme are forwarded properly.
- The proxy does not strip the `Authorization` header.
- Write bodies do not exceed `client_max_body_size` or InfluxDB's request-size limit.
- `proxy_read_timeout` is sufficient for long/streaming queries; a timeout that is too low can cut off the response while the server is still running.
- Proxy upstream points to the correct HTTP or HTTPS scheme and port.
- Access/error logs record client statuses and upstream connection errors.

Prefer a dedicated hostname with the API at the root path. If placing InfluxDB under a URL prefix such as `/influx/`, verify that all clients, UIs, and API paths support that prefix; misconfigured rewrites easily produce `404` even when the upstream is healthy.

### 8.3. Client-Side Proxy Variables

`HTTP_PROXY`, `HTTPS_PROXY`, and `NO_PROXY` variables can route requests through an unexpected proxy. Check:

~~~bash
env | grep -iE '^(http|https|no)_proxy='
~~~

When calling internal services, include appropriate hostnames/IPs/domain suffixes in `NO_PROXY` per runtime conventions. Example:

~~~bash
export NO_PROXY="localhost,127.0.0.1,.svc,.cluster.local,influxdb"
~~~

Variable names may be case-sensitive depending on the runtime. Do not embed tokens in proxy URLs or command lines that might be logged.

### 8.4. Distinguish Proxy Errors

| HTTP response | Common indicators |
| --- | --- |
| 301/302 | Scheme, hostname, or path redirect; check `Location` |
| 400 | Proxy/server rejected request syntax, headers, or body |
| 401/403 | Token missing, invalid, or stripped by proxy; could also be endpoint permissions |
| 404 | Incorrect path rewrite or upstream lacks the route |
| 413 | Request body exceeds proxy or server limit |
| 502 | Proxy cannot connect to upstream, upstream reset, or protocol mismatch |
| 503 | Upstream has no healthy endpoints or service is unavailable |
| 504 | Proxy timed out waiting for upstream |

Inspect both proxy access logs and error logs. If the proxy returns 502 and `curl` from the proxy host to the upstream also fails, resolve the upstream network/listener issue first.

## 9. Service and Process Status

### 9.1. systemd on Linux

~~~bash
sudo systemctl status influxdb
sudo journalctl -u influxdb -n 200 --no-pager
sudo systemctl status influxdb3-core
sudo journalctl -u influxdb3-core -n 200 --no-pager
~~~

Unit names depend on the package/edition. Only use the actual unit name on the host. Check:

- Is the process active/running?
- Is there a restart loop, exit code, or config parse error?
- Did the port bind succeed, or did it report address already in use?
- Are the certificate/key readable?
- Does the data directory, WAL, or object store have permission/network errors?
- Are tokens/configs loaded as expected?

Do not repeatedly restart before reading logs. Restart loops can erase initial error evidence or prolong recovery.

### 9.2. Docker

~~~bash
docker ps -a
docker inspect influxdb3 --format '{{.State.Status}} {{.State.ExitCode}} {{.State.Error}}'
docker logs --since 15m --tail 200 influxdb3
docker port influxdb3
~~~

`Exited` or `Restarting` indicates a process/container issue, not a DNS error. Inspect the exit code, startup logs, volume permissions, env vars, and port mapping before recreating.

### 9.3. Kubernetes

~~~bash
kubectl get pods -o wide
kubectl describe pod influxdb-0
kubectl logs influxdb-0 --all-containers --tail=200
kubectl logs influxdb-0 --previous --tail=200
kubectl get events --sort-by=.lastTimestamp
~~~

Check for `CrashLoopBackOff`, `ImagePullBackOff`, `Pending`, failed mounts, readiness/liveness probes, and OOMKilled. If a container restarts due to probe timeout, inspect probe path/port and startup time; do not blindly increase timeouts if the process is genuinely failing.

### 9.4. Readiness Differs from TCP Liveness

An open TCP port only proves the listener accepts connections. Readiness/health reflects whether the server is ready to process requests. Choose probes by version:

| Version | Liveness/version check | Health/readiness |
| --- | --- | --- |
| 1.x | `GET /ping` | `GET /health` if supported by version |
| 2.x | `GET /ping` | `GET /health`, `GET /ready` |
| 3 Core/Enterprise | `GET /ping` | `GET /health` or `/api/v1/health` |

With InfluxDB 3 Core/Enterprise, the health endpoint requires authentication under current default configurations. Enterprise health requires a token with `system:health:read` permission or admin; a token with only database read permissions may receive `403`. Do not treat `401`/`403` from health as a dead server.

Do not use HEAD `/ping` for InfluxDB 3; use GET. With InfluxDB 3 Cloud, `/health` is not supported; use `/ping` per Cloud documentation.

## 10. Interpreting HTTP Status Codes and Error Messages

| Result | Interpretation | Next action |
| --- | --- | --- |
| DNS lookup failed | Hostname resolution failed | Check DNS, VPN, resolver, and hostname |
| Connection refused | Host reachable, but no listener on that port or port rejected | Check process, bind address, port mapping |
| Connection timed out | No TCP response received | Check firewall, route, SG, NetworkPolicy, and endpoint |
| TLS handshake error | TCP may have opened, but TLS could not negotiate | Check scheme, cert/key, SNI, protocol, and proxy hops |
| HTTP 200 | Request processed; still inspect body for health/query | Confirm the correct endpoint and result |
| HTTP 204 | Success with no response body, common for ping/write | Do not expect a JSON body |
| HTTP 301/302 | Redirect | Check `Location`, HTTPS redirect, and proxy prefix |
| HTTP 400 | Invalid request syntax/parameters/body | Check endpoint, query params, content type, and payload |
| HTTP 401 | Missing or invalid credentials | Check auth scheme, token, Basic Auth, and header forwarding |
| HTTP 403 | Authenticated, but insufficient permissions or endpoint requires specific scope | Check permissions/token scope |
| HTTP 404 | Path, resource, or route does not exist | Check API version, method, database/bucket, and proxy rewrite |
| HTTP 405 | HTTP method not supported by route | Check GET/POST/HEAD per endpoint |
| HTTP 413 | Request body too large | Reduce batch size or increase proxy/server limits carefully |
| HTTP 429 | Rate/quota or admission limit | Check limits, retry/backoff, and load |
| HTTP 500/503 | Internal error or service not yet ready | Read server logs and dependency health |
| HTTP 502/504 | Proxy cannot connect or waited too long for upstream | Test upstream directly from proxy host |

### 10.1. Distinguish 401 and 403

- **401 Unauthorized:** token/password missing, invalid, expired, or wrong auth scheme.
- **403 Forbidden:** credentials were accepted, but lack permission to perform the action or read the health resource.

Do not immediately switch to an admin token upon encountering 403. Identify the endpoint, action, and minimum required permissions. InfluxDB 1.x can use Basic Auth when `auth-enabled = true`; v2 uses `Authorization: Token`; v3 uses `Authorization: Bearer`.

### 10.2. Avoid HEAD Instead of GET

Some load balancers, probes, and checking tools send HEAD by default. InfluxDB 3 `/ping` requires GET; HEAD returns 404. If logs show HEAD `/ping` failing while GET `/ping` succeeds, change the probe method instead of altering routes.

## 11. Outside-In Diagnostic Workflow

Follow this order to narrow down the scope:

1. **Record the actual URL:** scheme, hostname, port, path, query parameters, and where the URL is configured (Telegraf, SDK, dashboard, proxy).
2. **Identify product/version:** use `GET /ping` and headers; note the port/API/auth scheme.
3. **Test directly on the server:** `curl` to loopback and the exact port. If it fails, check service/logs/listener.
4. **Test TCP from the client:** DNS lookup and `nc`/`Test-NetConnection`. If localhost works but client does not, check route/firewall/bind.
5. **Test from client container or pod:** use service DNS and container/service port; do not use localhost across namespaces.
6. **Test via proxy:** compare direct upstream requests with requests through the public hostname. Check status, `Location`, access/error logs.
7. **Test TLS:** check certificate chain, SAN, expiry, SNI, and CA trust. Use `--cacert`; only use `-k` for temporary diagnostics.
8. **Test HTTP route:** call ping/health first, then the version's exact API path and method.
9. **Test auth:** check scheme and token permissions. Avoid logging tokens or placing them in URLs.
10. **Inspect process state:** systemd, Docker, or Kubernetes logs; check restart loops, OOM, config parsing, and storage dependencies.
11. **Fix one root cause at a time:** record the change and retest from client to endpoint.
12. **Verify recovery:** ping, health/readiness, read-authorized test query, and controlled test write if permitted.

## 12. End-to-End Verification Examples

### 12.1. InfluxDB 1.x OSS on Host

~~~bash
# Confirm listener and product
sudo ss -lntp | grep ':8086'
curl -i http://127.0.0.1:8086/ping

# Check health where supported
curl -i http://127.0.0.1:8086/health

# Check v1 query route (replace database name)
curl -G 'http://127.0.0.1:8086/query' \
  --data-urlencode 'db=telemetry' \
  --data-urlencode 'q=SHOW MEASUREMENTS'
~~~

If auth is enabled, provide credentials via the client's secure mechanism. Avoid passing passwords in query strings because URLs can appear in access logs, shell history, or telemetry.

### 12.2. InfluxDB 2.x OSS

~~~bash
curl -i http://127.0.0.1:8086/ping
curl -i http://127.0.0.1:8086/health
curl -i http://127.0.0.1:8086/ready
~~~

Test a write only after confirming the exact org, bucket, and token:

~~~bash
curl --request POST \
  "http://127.0.0.1:8086/api/v2/write?org=$INFLUX_ORG&bucket=$INFLUX_BUCKET&precision=s" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'connectivity_probe,source=runbook value=1'
~~~

Response `204 No Content` indicates a successful write. If you receive 401, check the token; if 404, check bucket/resource and route; if 400, read the error body and check line protocol/parameters.

### 12.3. InfluxDB 3 Core or Enterprise

~~~bash
# Version detection: use GET, not HEAD
curl -i http://127.0.0.1:8181/ping

# Health requires a token with the appropriate system permission
curl -i http://127.0.0.1:8181/health \
  --header "Authorization: Bearer $INFLUX_TOKEN"
~~~

Test the v3 write endpoint:

~~~bash
curl --request POST \
  "http://127.0.0.1:8181/api/v3/write_lp?db=telemetry&precision=auto" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'connectivity_probe,source=runbook value=1'
~~~

If legacy applications use the v1/v2 API, check the corresponding compatibility route and ensure requests still use the correct auth, database/bucket, and precision.

### 12.4. Verify TLS Endpoint

~~~bash
openssl s_client \
  -connect influx.example.internal:8181 \
  -servername influx.example.internal \
  -verify_return_error \
  -CAfile /etc/ssl/certs/internal-ca.pem

curl --cacert /etc/ssl/certs/internal-ca.pem \
  -i https://influx.example.internal:8181/ping
~~~

If openssl verification fails, resolve chain/SAN/expiry before checking tokens. If TLS succeeds but returns HTTP 401/403, move on to verifying authentication/authorization.

## 13. Mistakes That Prolong Incidents

- Changing the server port while forgetting to update Docker publish, Service targetPort, proxy upstream, and client URL.
- Using `localhost` from one container/pod to call a server in another container/pod.
- Assuming `EXPOSE` in a Docker image is equivalent to `--publish`.
- Using `http://` against a TLS listener or `https://` against an HTTP listener.
- Using `HEAD /ping` for InfluxDB 3.
- Calling InfluxDB 2 v2 APIs against InfluxDB 1.x without a compatibility layer, or calling the wrong v3 route.
- Using a v2 token with the `Bearer` scheme or a v3 token with the `Token` scheme.
- Dropping the `Authorization` header when configuring a proxy.
- Using a certificate with only a CN while the SAN lacks the hostname the client calls.
- Disabling certificate verification with `-k` in production.
- Rewriting path prefixes such that `/api/v2/write` or `/api/v3/write_lp` becomes a different route.
- Restarting the server before checking logs, port listeners, storage/object-store errors, and probes.
- Using an authenticated health endpoint without providing an appropriate token to the probe, then concluding the process is dead.
- Opening ports publicly before creating tokens/admin credentials for InfluxDB 3.

## 14. Lab: Isolating Connection Failures

The lab uses InfluxDB 3 Core in Docker on a test machine. Do not change production firewalls or disable TLS on live systems.

### Step 1 — Start the Server

Run InfluxDB 3 Core on HTTP port 8181, create an admin token, and keep the container port mapping on loopback.

### Step 2 — Confirm Version and Ping

~~~bash
curl -i http://127.0.0.1:8181/ping
~~~

Record the response code, `x-influxdb-version`, and `x-influxdb-build`.

### Step 3 — Simulate Wrong Port

Call `127.0.0.1:8086` and compare with `127.0.0.1:8181`. Record the difference between connection refused and an HTTP response.

### Step 4 — Simulate Unpublished Port

Create a lab container without `--publish`; test from the host and from a container on the same Docker network. Document why the service can work internally without a host port.

### Step 5 — Simulate Wrong API Method/Path

Call HEAD `/ping`, then GET `/ping`. Compare the responses and explain why probes must use GET for InfluxDB 3.

### Step 6 — Simulate Authentication

Call `/health` with no token, an invalid token, and a token with health permissions. Record response codes; do not store real tokens in the report.

### Step 7 — Verify TLS

In the lab environment, place a TLS-terminating reverse proxy with a test certificate. Test using openssl/curl with a CA file; test a mismatched hostname to observe the SAN error.

### Step 8 — Verify Proxy

Call upstream directly, then call via the proxy. Check Host, X-Forwarded-Proto, Authorization, status codes, and access/error logs.

### Step 9 — Verify Process Status

Stop the container and observe ping/TCP failure; start it again and inspect logs and ping. Do not use kill -9.

### Step 10 — Report

Create a table with symptom, failing layer, evidence, remediation, and post-fix result. Clearly distinguish DNS, TCP, TLS, HTTP route, auth, and process health errors.

## 15. Production Troubleshooting Checklist

- [ ] Recorded the full URL and where the URL is configured.
- [ ] Accurately identified the InfluxDB product/version via GET `/ping`.
- [ ] Used the correct default/custom port: 8086 for v1/v2, 8181 for v3 if not overridden.
- [ ] Checked DNS, routes, VPN, firewall, security groups, and NetworkPolicy.
- [ ] Confirmed the listener binds to the right interface and port.
- [ ] Confirmed Docker port publishing or Kubernetes Service/EndpointSlice/targetPort.
- [ ] Used the correct API path, HTTP method, and auth scheme for the version.
- [ ] Checked TLS scheme, SAN, CA chain, expiry, SNI, and certificate/key permissions.
- [ ] Identified where TLS terminates and the protocol between proxy and upstream.
- [ ] Checked proxy path rewrites, Host, X-Forwarded-Proto, Authorization, and body/timeouts.
- [ ] Checked client `HTTP_PROXY`/`HTTPS_PROXY`/`NO_PROXY`.
- [ ] Read systemd/Docker/Kubernetes logs and process status.
- [ ] Distinguished liveness, readiness, and authenticated health endpoints.
- [ ] Did not use HEAD `/ping` for InfluxDB 3.
- [ ] Did not leave `curl -k`, `without-auth`, or credentials in URLs as production configuration.
- [ ] After fixing, verified ping, health, query, and test write per granted permissions.

## 16. Official Documentation for Verification

1. [Identify your InfluxDB version](https://docs.influxdata.com/platform/identify-version/): default ports and identification via GET /ping response headers.
2. [InfluxDB 1 OSS — HTTP API](https://docs.influxdata.com/influxdb/v1/api/): query/write routes, authentication, and system information.
3. [InfluxDB 1 OSS — Configure InfluxDB](https://docs.influxdata.com/influxdb/v1/administration/config/): HTTP bind address and HTTPS settings.
4. [InfluxDB 1 OSS — Enable HTTPS](https://docs.influxdata.com/influxdb/v1/administration/https_setup/): certificates, private keys, and HTTPS verification.
5. [InfluxDB 2 OSS — Install](https://docs.influxdata.com/influxdb/v2/install/): default HTTP bind address :8086.
6. [InfluxDB 2 OSS — System information endpoints](https://docs.influxdata.com/influxdb/v2/api/system-information-endpoints/): ping, health, and ready.
7. [InfluxDB 2 OSS — Enable TLS](https://docs.influxdata.com/influxdb/v2/admin/security/enable-tls/): TLS certificate/key and handshake verification.
8. [InfluxDB 2 OSS — Quick start API](https://docs.influxdata.com/influxdb/v2/api/quick-start/): health, v2 write, and Flux query endpoints.
9. [InfluxDB 3 Core — Set up InfluxDB](https://docs.influxdata.com/influxdb3/core/get-started/setup/): HTTP bind 0.0.0.0:8181 and Docker port publishing.
10. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/): http-bind, tls-cert, tls-key, and request size.
11. [InfluxDB 3 Core — Server information](https://docs.influxdata.com/influxdb3/core/api/server-information/): health, ping, authentication, and response status.
12. [InfluxDB 3 Core — Write data](https://docs.influxdata.com/influxdb3/core/api/write-data/): v1/v2/v3 write endpoint compatibility.
13. [InfluxDB 3 Enterprise — Server information](https://docs.influxdata.com/influxdb3/enterprise/api/server-information/): health permissions and ping.
14. [InfluxDB 3 Enterprise — Configuration options](https://docs.influxdata.com/influxdb3/enterprise/reference/config-options/): HTTP bind and TLS options.

**Key takeaway:** Work from the outside in: URL/DNS, TCP/port, bind and mapping, TLS, proxy, HTTP route/auth, and then process health. Identify the version with GET /ping, use the right port and API path, verify certificates with CA/SAN/SNI, and compare direct access against proxied access. An HTTP 401/403/404 is still proof that you reached an HTTP server; interpret the response accurately rather than restarting InfluxDB by default.
