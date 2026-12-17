# Workflow from Symptom to Logs, Effective Configuration, and Real Connections

## 1. Nginx Troubleshooting Mindset

In the **NETWORK_PROXY_NGINX** module, Nginx operates as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS. The system can also use caching, WebSocket, gRPC, access control, rate limiting, logging, and error diagnostics in front of backends. When an incident occurs, you need to trace the request from the client through each layer, determine which configuration Nginx selected, where it opened connections to, and what responses it received.

An error displayed to the client does not necessarily originate from Nginx. HTTP 502 can occur because Nginx cannot connect to the backend, the backend closes the socket prematurely, DNS returns the wrong address, or a downstream proxy returns an error. HTTP 504 can occur because the upstream fails to send data within the timeout, while the deeper root cause may be a slow database or exhausted backend workers.

The investigation workflow should follow a chain of evidence:

1. Identify the symptom, scope of impact, and start time.
2. Capture a specific sample request, preserving the request ID and timestamp.
3. Read the access log and error log on the right Nginx instance.
4. Check the binary, service process, and effective configuration.
5. Identify the selected virtual host, location, and upstream.
6. Check DNS, listeners, routes, TLS, and real connections.
7. Cross-reference backend logs/metrics and per-hop timings.
8. Formulate a testable hypothesis.
9. Make the smallest change within a controlled scope.
10. Test, monitor the results, and document the evidence.

```text
Client symptom
      |
      v
Scope + time + sample request
      |
      v
Access log + error log
      |
      v
Effective NGINX config
      |
      v
Server block + location + upstream
      |
      v
DNS + listener + network + TLS
      |
      v
Backend logs and health
      |
      v
Test one hypothesis
      |
      v
Verify / rollback / document
```

Do not start by restarting or increasing timeouts based on guesswork. Those actions can destroy running state, erase traces, or mask symptoms without finding the root cause.

After this lesson, learners will be able to:

1. Classify incidents by symptom, status code, and scope of impact.
2. Collect the request ID, timestamp, access log, and error log from the right instance.
3. Read request/upstream variables to distinguish client, Nginx, and backend errors.
4. Verify the binary and service process actually running.
5. Use `nginx -T` and `nginx -t` to find the effective configuration and validate changes.
6. Trace `server_name`, location matching, `rewrite`, `try_files`, and `proxy_pass`.
7. Inspect DNS, socket listeners, routes, firewalls, and upstream connections.
8. Distinguish client-to-Nginx TLS errors from Nginx-to-upstream TLS errors.
9. Investigate 400, 401, 403, 404, 408, 413, 429, 499, 500, 502, 503, and 504.
10. Evaluate cache, rate limit, auth, WAF, buffering, and timeouts when identifying root causes.
11. Use metrics/logs/traces to pinpoint the hop causing latency or errors.
12. Complete a lab with a healthy backend, a slow backend, and an unavailable backend.
13. Change configuration safely, verify before reloading, and roll back if results fail to meet expectations.

## 2. Starting from Symptoms and Scope of Impact

### 2.1. Recording What Users Actually See

Before opening configuration files, record the URL/hostname, HTTP method/status, timestamp and timezone, request ID/trace ID if available, verified client network or source IP, one failing request and one successful request for comparison, and whether the error happens continuously or intermittently. Identify whether the client receives the response from Nginx, a load balancer, a CDN, or the application.

Do not ask users to send passwords, bearer tokens, cookies, or sensitive request bodies. You can use the request ID and a URL stripped of query secrets for investigation.

### 2.2. Determining the Scope of Impact

| Scope | Guiding Question |
| --- | --- |
| Single client | Does the client have a broken DNS, proxy, certificate store, or private network? |
| Group of clients | Is there a difference by ISP, region, IP range, or auth policy? |
| Single route | Are the location, rewrite, upstream, or policy for that route different? |
| Single virtual host | Is there an error in `server_name`, certificate, default server, or config include? |
| Single Nginx node | Does the node have config drift, full disk, process issues, or isolated network issues? |
| All Nginx nodes | Is there a shared change in DNS, backend, secrets, WAF, or load balancer? |
| Single upstream server | Is that backend down, slow, or returning abnormal responses? |
| System-wide | Is there a shared dependency, traffic spike, or deployment change? |

If only one node is failing, compare that node against a healthy node using the same request at the same time.

### 2.3. Building a Timeline and Checking Changes

Record when the system last operated normally, when alerts started, the most recent Nginx/config/module deployment, DNS/certificate/firewall/upstream changes, when the backend started failing, and any reloads/restarts/scaling events. Correlation with a deployment is a clue, not yet causal proof.

Changes that commonly cause failures include `nginx.conf` or includes, package/image/version updates, dynamic modules/WAF rulesets, certificates/CAs, DNS/upstream membership, firewall/security groups, backend API contracts, cache/auth/rate-limit/timeout settings, and container mounts/permissions/resource limits.

### 2.4. Preserving Evidence Before Making Fixes

Save in a controlled manner the request ID/timestamp, relevant access/error logs, Nginx version/process state, redacted `nginx -T` output, DNS lookups, socket tests, upstream status/latency, metrics/traces, and config revisions. Do not delete logs, temp files, or restart processes before collecting evidence unless necessary to restore service. During severe incidents, prioritize the recovery runbook while recording actions and timestamps.

## 3. Reading Status Codes to Choose an Investigation Path

### 3.1. Request/Client Error Group

| Status | Common Meaning | First Investigation Direction |
| --- | --- | --- |
| 400 | Invalid request | Request line/headers/body, parser, and header limits |
| 401 | Unauthenticated | Auth service, credentials, and `auth_request` |
| 403 | Forbidden | Access rules, `allow`/`deny`, WAF, or authorization |
| 404 | Resource not found | `server`/`location`, `root`/`alias`, `rewrite`, and backend route |
| 408 | Client sent request too slowly | `client_header_timeout`/`client_body_timeout` |
| 413 | Request body exceeds limit | `client_max_body_size` at every proxy hop |
| 414 | URI too long | URI/query size and client behavior |
| 429 | Rate limit exceeded | `limit_req` or rate-limit service |

Statuses 401/403/404 can be generated by either Nginx or the upstream. Check `upstream_status` and the error log to determine which layer returned the response.

### 3.2. Connection/Upstream Error Group

| Status | Common Meaning | First Investigation Direction |
| --- | --- | --- |
| 499 | Client closed connection before Nginx finished | Client timeout/cancel, downstream latency |
| 500 | Internal Server Error | Nginx internal error or application 500 |
| 502 | Bad Gateway | Connect refused/reset, invalid upstream response |
| 503 | Service Unavailable | No available upstream, maintenance, or policy |
| 504 | Gateway Timeout | Upstream did not respond within timeout |

499 is an internal Nginx status commonly seen in access logs, not a standard status that the client necessarily receives. It indicates the client closed the connection before Nginx completed the response.

### 3.3. Final Status and Upstream Status

Example access log:

```text
status=200 upstream_status="502, 200"
upstream_addr="10.0.0.21:8080, 10.0.0.22:8080"
```

Nginx may have tried the first backend, received a 502 error, retried the second backend, and finally returned 200 to the client. If you only check the final status, you might miss a failing backend.

Conversely, a 502 status at the edge does not necessarily have an `upstream_status` from the application. The edge might fail to connect to the gateway; in that case, the gateway never received the request.

### 3.4. Status Is a Starting Point, Not a Conclusion

502 can be caused by TCP refused/reset, wrong DNS, upstream closing before response headers, invalid response protocol, TLS handshake failure, or a downstream proxy returning 502. 504 can be caused by a slow backend, packet loss, a `proxy_read_timeout` that is too short, or a hung dependency inside the backend. Combine status, error logs, upstream timings, and backend evidence.

## 4. Collecting Access Logs and Error Logs

### 4.1. Identifying the Right Log Files

Do not assume every system uses `/var/log/nginx/access.log`. Paths can be set in `http`/`server`/`location`; containers may write to stdout/stderr. Use the effective configuration to locate `access_log`, `error_log`, `log_format`, syslog targets, log rotation, and retention.

On systemd:

```bash
sudo systemctl status nginx
sudo journalctl -u nginx --since "15 minutes ago"
```

On containers:

```bash
docker ps
docker logs --since 15m <container-name>
```

In Kubernetes:

```bash
kubectl get pods -l app=nginx
kubectl logs <pod-name> --since=15m
kubectl describe pod <pod-name>
```

Substitute the service/container/pod name for your environment. Do not put tokens, cookies, or personal data into public tickets.

### 4.2. Access Logs Show How a Request Ended

A useful log format:

```nginx
http {
    log_format troubleshooting
        '$time_iso8601 '
        'request_id=$request_id '
        'remote=$remote_addr '
        'host=$host '
        'method=$request_method '
        'uri=$uri '
        'status=$status '
        'request_time=$request_time '
        'upstream_addr=$upstream_addr '
        'upstream_status=$upstream_status '
        'upstream_connect_time=$upstream_connect_time '
        'upstream_header_time=$upstream_header_time '
        'upstream_response_time=$upstream_response_time';

    access_log /var/log/nginx/troubleshooting.log troubleshooting;
}
```

Key fields:

- `$request_id`: request identifier generated by Nginx.
- `$remote_addr`: client address recognized by Nginx after real IP processing if configured.
- `$host`: host determined from the request.
- `$uri`: current normalized URI, excluding the query string.
- `$status`: final status returned by Nginx.
- `$request_time`: elapsed time from reading the first byte of the request to finishing sending the response and writing the access log.
- `$upstream_addr`: upstream servers attempted.
- `$upstream_status`: status received from upstream for each attempt.
- `$upstream_connect_time`: time spent establishing an upstream connection.
- `$upstream_header_time`: time to receive the response header.
- `$upstream_response_time`: time to receive the response from upstream.

Upstream variables can contain multiple values if Nginx retries or the request passes through multiple upstream groups. Commas and colons separate attempts/groups; do not take only the last value during an investigation.

### 4.3. Error Logs Show Technical Events

| Error Log Message | Possible Meaning |
| --- | --- |
| `connect() failed (111: Connection refused)` | No listener or connection was rejected |
| `connect() failed (113: No route to host)` | Route/firewall/network path issue |
| `upstream timed out while connecting` | Failed to complete connection within timeout |
| `upstream timed out while reading response header` | Upstream did not send headers in time |
| `upstream prematurely closed connection` | Upstream closed before completing the response |
| `no live upstreams` | No available servers left in the upstream group |
| `host not found in upstream` | Failed to resolve hostname as configured |
| `SSL_do_handshake() failed` | TLS handshake to upstream failed |
| `client prematurely closed connection` | Client closed connection before completion |

Exact messages depend on the OS, module, and failure stage. Read the entire error log line, including the upstream address, client, and connection serial.

### 4.4. Correlating Access Logs with Error Logs

The default error log does not have a custom `log_format` like the access log. You can correlate entries using timestamp/timezone, Nginx node, client address, upstream address, the connection serial in the error log, and the `$connection` variable recorded in the access log. Request ID is helpful if the error message or module logs it.

For example, the access log has `connection=123` and the error log has `*123 upstream timed out`. This is how you correlate within the same Nginx instance; the connection serial is not an ID across multiple proxies.

### 4.5. Request ID Across Multiple Proxies

At the edge, generate an ID and overwrite the client header:

```nginx
proxy_set_header X-Request-ID $request_id;
add_header X-Request-ID $request_id always;
```

At a trusted gateway, preserve the received ID:

```nginx
proxy_set_header X-Request-ID $http_x_request_id;
```

Do not trust `X-Request-ID` from the internet if the edge has not overwritten it. Each hop should log the same ID and add node/instance identity.

### 4.6. Protecting Log Data

Avoid logging `Authorization`, cookies/session tokens, passwords/reset tokens, raw API keys, query strings containing secrets, and sensitive request bodies. `$uri` is usually safer than `$request_uri` when query parameters are not needed. JSON escaping is not redaction. Restrict log read permissions, retention, and external sharing.

## 5. Verifying the Binary, Service Process, and Effective Configuration

### 5.1. Checking Which Binary Is Being Invoked

```bash
command -v nginx
nginx -v
nginx -V 2>&1
```

Record the version, configure arguments, module path, compiler, and OpenSSL details. If multiple Nginx builds exist, the binary on `PATH` may differ from the binary in systemd `ExecStart` or the container image.

### 5.2. Checking the Process Actually Running

On Linux:

```bash
ps -eo pid,ppid,user,args | grep '[n]ginx'
sudo systemctl status nginx
sudo systemctl cat nginx
```

Identify master/worker PIDs, user/group, executable path, service unit/command line, PID file, prefix/config path, and restart/reload policy.

A package upgrade can replace the binary on the filesystem while the old process keeps running. `nginx -v` only reports the executable invoked from the shell; it does not prove that the running process uses the new binary.

### 5.3. Checking Configuration Syntax

```bash
sudo nginx -t
```

If the service uses a custom config file or prefix, run with the same `-c` and `-p` flags as the service:

```bash
sudo nginx -t -c /etc/nginx/nginx.conf -p /etc/nginx
```

`nginx -t` validates syntax and checks whether referenced files can be opened. It does not verify every route, upstream, certificate chain, or runtime behavior.

### 5.4. Printing the Effective Configuration

```bash
sudo nginx -T
```

`nginx -T` prints the main configuration along with all loaded include files. Use it to inspect actual includes, server blocks, locations, inherited/overridden directives, upstream groups, log paths, `load_module`, real IP, TLS, cache, and rate limits.

`nginx -T` can print internal details or secrets embedded in the configuration. Store the output in a secure location and redact it before sharing.

### 5.5. Do Not Inspect the Wrong Configuration

If the service runs with a custom config path via `-c` while the investigator runs default `nginx -T`, the output may not be the configuration serving traffic.

Cross-check the executable path, `-c` flag, `-p` prefix, working directory, container mounts, environment variables if an entrypoint renders configs, the service unit, or the container command.

In containers, run commands inside the exact container/network namespace. Configuration on the host is not necessarily what the container uses.

### 5.6. Verifying Dynamic Modules

```bash
nginx -V 2>&1
find /usr/lib/nginx/modules -maxdepth 1 -type f
file /usr/lib/nginx/modules/ngx_http_example_module.so
ldd /usr/lib/nginx/modules/ngx_http_example_module.so
```

Module paths are examples and vary by distribution. Errors like `module is not binary compatible` or `undefined symbol` usually indicate a mismatch between the module and the Nginx binary/dependencies. Do not delete or replace production modules before identifying which modules are in use.

## 6. Tracing Virtual Hosts and Locations

### 6.1. Identifying the Listener and Server Block

A request selects a server block based on the listener address/port and hostname. Inspect listen addresses/ports, `default_server`, `server_name`, TLS SNI, the `Host` header after proxies/load balancers, and overlapping server blocks on the same listener.

```nginx
server {
    listen 80 default_server;
    server_name _;
    return 444;
}

server {
    listen 80;
    server_name api.example.test;

    location / {
        proxy_pass http://api_backend;
    }
}
```

A request with a `Host` that does not match any `server_name` can fall into the listener's default server. A wrong or rewritten `Host` from an upstream/fronting proxy can route requests to the wrong virtual host.

### 6.2. Testing with curl Using the Correct Host

```bash
curl -i -H 'Host: api.example.test' http://127.0.0.1/
```

For HTTPS, also verify SNI; use `--resolve`:

```bash
curl -v --resolve 'api.example.test:443:127.0.0.1' \
  https://api.example.test/health
```

The URL hostname in curl sends the right SNI, while `--resolve` maps the hostname to the test IP.

### 6.3. Location Matching Order

Nginx selects a location using these rules:

1. Exact match `location = /path` takes immediate precedence.
2. Nginx finds the longest prefix match.
3. If the longest prefix has `^~`, skip regex searching.
4. Otherwise, regex locations are checked in order of declaration; the first matching regex is selected.
5. If no regex matches, use the longest prefix match.

```nginx
location = /health {
    return 200 "ok\n";
}

location ^~ /assets/ {
    root /srv/www;
}

location ~* \.(php|cgi)$ {
    proxy_pass http://dynamic_backend;
}

location / {
    proxy_pass http://app_backend;
}
```

A request to `/assets/app.js` enters prefix `^~ /assets/`, so subsequent regexes are not evaluated. A broad regex placed before a more specific regex can capture requests unexpectedly.

### 6.4. Checking root, alias, and try_files

```nginx
location /static/ {
    root /srv/www;
}
```

With `root`, Nginx appends the URI to the root path. `/static/app.js` maps to `/srv/www/static/app.js`.

```nginx
location /static/ {
    alias /srv/assets/;
}
```

With `alias`, the part of the URI matching the location is replaced by the alias path. `/static/app.js` maps to `/srv/assets/app.js`.

```nginx
location / {
    try_files $uri $uri/ /index.html;
}
```

Check the filesystem path, permissions on every parent directory, symlink policy, and the actual file. `nginx -t` does not verify that requested files exist.

### 6.5. Checking Rewrites and Internal Redirects

`rewrite`, `error_page`, `try_files`, and `index` can change the URI or transfer the request to another location. When logs only record `$uri`, its value may differ from the original URI. For investigation, selectively log `$request_uri`, `$uri`, `$request_method`, and `$request_id`; avoid logging sensitive queries if unnecessary.

### 6.6. Checking the Trailing Slash in proxy_pass

```nginx
location /api/ {
    proxy_pass http://app_backend;
}
```

```nginx
location /api/ {
    proxy_pass http://app_backend/;
}
```

In a standard prefix location, when `proxy_pass` includes the URI `/`, the portion of the URI matching the location is replaced by the URI in `proxy_pass`. When `proxy_pass` has no URI, the request URI is forwarded according to proxy module rules. With rewrites/internal redirects and regex/named locations, semantics have additional conditions; consult the `proxy_pass` documentation for your version and test actual URLs.

An extra or missing slash can cause the backend to receive `/api/users` instead of `/users`, resulting in 404 or misrouting.

## 7. Checking DNS, Listeners, and Real Connections

### 7.1. Verifying DNS from the Right Environment

```bash
getent hosts app.internal
nslookup app.internal
dig app.internal
```

Not all machines have all three commands installed. Run them in the same host/container/network namespace as Nginx. DNS on an admin laptop can differ from DNS inside a container or Kubernetes Pod.

Check A/AAAA records, search domains, TTL/cache, Nginx's `resolver`, container/Pod DNS policy, whether the hostname has multiple IPs, and whether the backend IP changes after deployment.

If Nginx uses hostnames in `upstream`, determine whether the hostname is resolved at config load time or via a runtime resolver according to the configuration. For `proxy_pass` using variables containing hostnames, Nginx requires a suitable `resolver`.

### 7.2. Checking Nginx Listeners

```bash
sudo ss -lntp
sudo ss -lnup
```

Check IP, port, TCP/UDP, IPv4/IPv6, the process owning the socket, and whether another process occupies the listener. If Nginx is not listening on the address called by the load balancer, inspect `listen`, container port mappings, host firewalls, and network namespaces.

### 7.3. Checking Upstream Listeners

```bash
sudo ss -lntp | grep ':8080'
nc -vz 10.0.0.21 8080
curl -v --connect-timeout 3 http://10.0.0.21:8080/health
```

Use the actual IP/port. `nc -vz` tests TCP connect, while `curl` checks the HTTP response. A successful TCP connection does not prove the application returns the right route or status.

### 7.4. Checking Routes and Firewalls

```bash
ip route
ip route get 10.0.0.21
sudo nft list ruleset
sudo iptables -S
```

Firewall commands depend on the system and administrative privileges. Do not modify rules before identifying the policy/network owner. Inspect host firewalls, cloud security groups, Kubernetes NetworkPolicies, and inter-subnet firewalls.

### 7.5. Testing from the Right Network Namespace

A request succeeding from the host to the backend while failing from the Nginx container can be caused by container DNS, network namespaces, routes/bridges, egress policies, sidecars/service meshes, or NetworkPolicies. Run `curl`/`nc`/`getent` inside the Nginx container or Pod.

### 7.6. Checking TCP Connections and Packets

```bash
ss -tanp
ss -tan state established
ss -s
```

Observe `ESTABLISHED`, `SYN-SENT`, `TIME-WAIT`, and listening sockets. Many `SYN-SENT` states can suggest connectivity/routing issues; many `ESTABLISHED` connections to an upstream can indicate high concurrency or keepalive.

When needed, capture traffic:

```bash
sudo tcpdump -ni any host 10.0.0.21 and port 8080
```

Packet capture helps identify SYN, SYN-ACK, resets, or retransmissions. TLS payloads are encrypted; packet capture does not automatically decrypt HTTPS. Capture files can contain sensitive metadata and must be protected.

## 8. Investigating Upstream 502, 503, and 504

### 8.1. HTTP 502 Bad Gateway

Common causes: backend not listening/wrong port, connection refused/reset, backend closing before response headers, invalid response headers/protocol, upstream TLS handshake failure, wrong DNS, Nginx connecting to the wrong upstream, or a downstream proxy returning 502.

Workflow:

1. Extract the request ID and `upstream_addr` from the access log.
2. Read the error log at the exact timestamp.
3. Check the backend listener with `ss`.
4. Test connectivity from Nginx's network namespace.
5. Call the backend route directly with `curl`.
6. Check backend logs and process health.
7. Check TLS/SNI if the upstream uses HTTPS.
8. Compare a healthy Nginx node against a failing node.

### 8.2. HTTP 503 Service Unavailable

503 can occur because the upstream group has no available servers left, backend maintenance/overload, the application explicitly returning 503, rate limits/gateway policies, health checks removing backends from the pool, or a fronting proxy generating 503.

Read `upstream_status` to determine whether the status came from the upstream or was generated by Nginx. Check `no live upstreams`, server states, health checks, and capacity. Do not increase retries if all backends are overloaded.

### 8.3. HTTP 504 Gateway Timeout

504 typically appears when Nginx does not receive data from the upstream within the corresponding timeout:

- `proxy_connect_timeout`: time to establish a connection.
- `proxy_send_timeout`: interval between successive writes of the request to upstream.
- `proxy_read_timeout`: interval between successive reads of the response from upstream.

`proxy_read_timeout` is not a total response deadline. A backend that sends data steadily can run longer than this value; a backend that stays silent too long between two transmissions can time out.

Look for phrases in the error log: `while connecting to upstream`, `while sending request to upstream`, `while reading response header from upstream`, and `while reading upstream`. The failure stage guides where to measure next.

### 8.4. Reading Upstream Timings

| Indicator | Investigation Direction |
| --- | --- |
| High `connect_time` | Network, DNS, TCP/TLS handshake, or backend accept backlog |
| Low `connect_time`, high `header_time` | Backend processing before response headers or slow dependency |
| Low `header_time`, high `response_time` | Large response body/slow streaming or slow backend transmission |
| Multiple upstream attempts | Retries, backend errors, or timeouts before selecting another server |
| No `upstream_addr` | Request may have been handled at Nginx, cache HIT, or blocked before proxy |
| One upstream IP fails more often | Issue with that backend instance or route to that IP |

Cross-reference timings with application traces. Do not subtract `$upstream_response_time` from `$request_time` to get exact single-layer duration because upload, download, buffering, and retries all affect total duration.

### 8.5. Checking Upstream Groups and Retries

```nginx
upstream app_backend {
    server 10.0.0.21:8080 max_fails=2 fail_timeout=10s;
    server 10.0.0.22:8080 max_fails=2 fail_timeout=10s;
}

location / {
    proxy_connect_timeout 3s;
    proxy_send_timeout 30s;
    proxy_read_timeout 30s;
    proxy_next_upstream error timeout http_502 http_503;
    proxy_next_upstream_tries 2;
    proxy_pass http://app_backend;
}
```

Values are examples only. In Nginx Open Source, passive failure handling has specific semantics and limits; do not treat `max_fails` as a comprehensive active health check. NGINX Plus provides advanced health checks depending on edition/version.

Retrying non-idempotent requests can cause duplicate processing if the backend already executed the operation but the response was lost. Check method semantics, idempotency keys, and `proxy_next_upstream` before changing retries.

## 9. Investigating DNS and Dynamic Upstreams

### 9.1. Hostname Does Not Resolve

If the error log reports `host not found` or `resolver timeout`:

1. Check the hostname and DNS records.
2. Resolve from the Nginx host/container.
3. Check `/etc/resolv.conf` or Pod DNS config.
4. Check firewall rules to the DNS resolver.
5. Check TTL/cache.
6. Confirm whether the upstream changed IP after deployment.

DNS may resolve on the host while failing inside the container due to different resolver configurations.

### 9.2. The resolver Directive

```nginx
resolver 10.0.0.53 valid=30s;
resolver_timeout 5s;
```

The address is a placeholder. Use the actual DNS resolver of the Nginx network. The `resolver` directive does not automatically apply to all upstream hostname styles; review `proxy_pass` and `upstream` module semantics for your version.

### 9.3. Upstream Changes IP After Deployment

If a backend service has dynamic IPs, static Nginx configurations may continue using old addresses depending on how resolution is configured. Check service discovery, DNS TTL, runtime resolver, reload policy, upstream membership, and connection reuse/keepalive to old addresses.

Do not reload the entire cluster just because a single lookup failed; determine the scope and discovery mechanism first.

## 10. Investigating TLS/HTTPS Hop by Hop

### 10.1. Distinguishing Two TLS Connections

```text
Client -- HTTPS --> NGINX -- HTTP --> Backend
                    |
                    +-- or HTTPS --> Backend
```

Client-to-Nginx TLS protects the user's connection to the proxy. Nginx-to-upstream TLS protects the proxy's connection to the backend. Success on the first leg does not prove the second leg works.

### 10.2. Checking the Client-Facing Certificate

```bash
openssl s_client -connect api.example.test:443 \
  -servername api.example.test \
  -showcerts
```

Verify that the certificate is valid (not expired), its SAN contains the requested hostname, the chain is complete, the client trusts the CA, SNI selects the right virtual host/certificate, and protocols/ciphers match policy.

### 10.3. Checking Upstream TLS

```nginx
proxy_ssl_server_name on;
proxy_ssl_name app.internal;
proxy_ssl_verify on;
proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
```

Values are illustrative. `proxy_ssl_verify` must be enabled per policy and the CA bundle must be correct. If verification is disabled, Nginx may accept unverified certificates; do not use that as a default workaround.

### 10.4. Checking Protocol Negotiation

```bash
openssl s_client -connect api.example.test:443 \
  -servername api.example.test \
  -alpn h2,http/1.1
```

```bash
curl -v --http2 https://api.example.test/health
```

Inspect ALPN and the actual negotiated protocol. A 200 response does not prove HTTP/2 was negotiated; the client may have fallen back to HTTP/1.1.

### 10.5. Clock Skew and Certificate Chains

Incorrect system clocks can cause certificates to appear not yet valid or expired. Check system time/NTP on both Nginx and the backend. If the certificate chain changes, check the CA bundle, intermediate certificates, and SNI.

## 11. Investigating Slow Uploads, Downloads, and Slow Clients

### 11.1. Upload 413 Errors

Check `client_max_body_size` at all proxy hops. Nginx may reject the request before sending the body to the upstream. Compare the actual request size, `Content-Length`, and gateway/application policies.

### 11.2. Slow Uploads or Backends Holding Connections

Check `proxy_request_buffering`, `client_body_buffer_size`, `client_body_temp_path`, `client_body_timeout`, disk capacity/inodes, backend first-byte receive time, and upstream active connections.

`buffering on` usually shields the backend from holding connections at the client's upload speed, but it can use temporary storage. `buffering off` streams the body and can keep upstream connections open longer.

### 11.3. Slow Downloads

Check `proxy_buffering`, `proxy_buffers`/`proxy_buffer_size`, `proxy_temp_path`, `proxy_max_temp_file_size`, `send_timeout`, client bandwidth/socket send queues, and backend response time.

With `buffering off`, slow clients can create backpressure toward the backend. With `buffering on`, Nginx may write overflow responses to temp files; monitor disk usage.

### 11.4. Client Aborts and 499

499 usually means the client closed the connection before Nginx finished sending. Check client timeouts/cancellations, browser navigation, downstream network, download duration, load balancer/CDN timeouts, and whether the backend continues processing after the client disconnects.

If a POST operation already reached the backend, client retries can duplicate the action. Application-level idempotency is required.

## 12. Investigating Cache, Auth, Rate Limiting, and WAF

### 12.1. Cache

If the response does not match the backend or application logs lack the request, check `$upstream_cache_status`, `HIT`/`MISS`/`BYPASS`/`EXPIRED`/`STALE`, cache keys, `proxy_cache_bypass`, `proxy_no_cache`, validity, and stale policies.

A cache HIT can be normal behavior and the application does not receive the request. Do not purge production caches to investigate before understanding the impact.

### 12.2. Authentication and Authorization

If status is 401/403, determine whether the response was generated by Nginx, an auth service, or the application. Check `auth_request` subrequests, auth upstream status/latency, identity headers from trusted proxies, token expiry/clock skew, `allow`/`deny`, WAF rules, and application responses.

Do not log tokens for diagnostics. Use request IDs and safe auth decision codes.

### 12.3. Rate Limiting

If 429 spikes, check `limit_req_zone`/`limit_req`, actual keys, NAT/trusted real IP, `rate`/`burst`/`delay`/`nodelay`, `$limit_req_status` if supported by the version, whether the zone scope is local or cluster-wide quota, and any external rate-limit service.

Do not immediately increase the rate upon seeing 429. Determine whether it is legitimate traffic, bots, a misconfigured key, or an intentionally working policy.

### 12.4. WAF

If legitimate requests are blocked, inspect the WAF audit log/rule ID, detection-only vs. blocking mode, redacted sample requests, ruleset updates, and narrow route/parameter exclusions if approved. Run regression tests before applying.

Do not disable the entire WAF just to make one request succeed. Document the rule, scope, and justification for adjustments.

## 13. Investigating Performance and Resource Exhaustion

### 13.1. CPU and Workers

```bash
top
ps -o pid,ppid,%cpu,%mem,nlwp,args -C nginx
free -h
vmstat 1
```

High CPU can come from TLS handshakes, compression, regexes, WAF, logging, traffic spikes, or request processing. Compare worker CPU, request rate, and route mix.

### 13.2. Connections and File Descriptors

```bash
ss -s
ss -tanp
ulimit -n
cat /proc/<nginx-worker-pid>/limits
```

Nginx requires file descriptors for client sockets, upstream sockets, log files, and cache/temp files. `worker_connections` is not the only limit; process/OS limits and memory also constrain capacity.

### 13.3. Disk and Temporary Files

```bash
df -h
df -i
du -sh /var/cache/nginx
iostat -xz 1
```

When handling large uploads/downloads, inspect client body temp and proxy temp paths. Full disks or high I/O latency can slow requests and cause temp file write errors.

### 13.4. Memory and Buffers

Many concurrent requests can hold buffers simultaneously. Check worker RSS, `proxy_buffers`/`client_body_buffer_size`, active requests, request/response buffering, temporary file activity, container memory limits, and OOM events.

Do not increase buffers across the board before estimating concurrency multiplied by memory per request.

### 13.5. Backend Capacity

A healthy Nginx node can still overload a backend if concurrency or retries are too high. Monitor upstream active connections, application worker/thread pools, queue lengths, database pools, backend CPU/memory, response latency, 5xx/timeouts, and retry counts.

Reducing retries or limiting concurrency can protect the backend during overload; changes must align with semantics and availability objectives.

## 14. Using Metrics, Logs, and Traces Together

### 14.1. From Alert to Request

1. Metrics detect an increase in 5xx or p99 latency.
2. Select the service, route, node, and time window.
3. Locate the request ID/trace ID in the access log.
4. Read the error log for that exact Nginx node.
5. Open the trace to identify the slow span.
6. Compare upstream timings with application/dependency spans.
7. Check DNS/network/TLS if the failure occurs before the application.

```text
Metric alert
    |
    v
Select service + route + time window
    |
    v
Find slow/error trace
    |
    v
Identify slow span / failing hop
    |
    v
Search logs by trace_id / request_id
    |
    v
Compare upstream and host metrics
    |
    v
Root cause hypothesis + evidence
```

### 14.2. Which Metrics Should You Watch?

Requests/s and connection rate, 4xx/5xx/429 by route, p50/p95/p99 latency, upstream connect/header/response time, active connections/worker load, cache hit ratio, rate-limit rejects, TLS handshake failures, disk free/inode/temp usage, CPU/memory/file descriptors, and backend queue/DB pool/error rate.

### 14.3. Traces Show Which Hop Is Slow

A trace might show an Edge Nginx span of 40 ms, Gateway Nginx span of 35 ms, Application span of 1.8 s, and Database span of 1.6 s. This directs investigation toward the dependency/database. If there is no application span, verify whether the request reached the application and whether the app is instrumented.

### 14.4. Limits of Correlation

Request IDs link logs by convention; trace IDs link spans. Do not use trace IDs as metric labels due to high cardinality. Synchronize clocks across nodes so timelines remain readable, but prioritize IDs for request correlation.

## 15. Making Safe Configuration Changes During Incidents

### 15.1. One Hypothesis, One Change

Example: the error log shows Nginx cannot write to the proxy temp path. The hypothesis is that permissions or a read-only mount caused the error. Verify ownership, mounts, and security policies before changing anything; do not simultaneously increase buffers, change timeouts, and restart.

### 15.2. Validating Before Reloading

```bash
sudo nginx -t
sudo nginx -T
sudo systemctl reload nginx
sudo systemctl status nginx
```

Run `nginx -T` with the exact binary/config path before reloading. Confirm the service uses the right file and prefix. Reload only after tests pass.

### 15.3. Reload vs. Restart

Reload signals the master process to read the new configuration and spawn new workers; old workers finish in-flight requests via graceful shutdown. Restart stops and starts the service via the service manager and can cause disruption depending on the unit/topology.

If the binary was just upgraded on the filesystem, reloading the configuration does not necessarily activate the new executable in the running process. Follow a restart or binary upgrade procedure consistent with the runbook.

### 15.4. Monitoring Immediately After Changes

After reloading, check `systemctl status`/error logs, send a smoke request by hostname/route, verify status/`upstream_addr`, compare latency/error rates, confirm new workers are active, and monitor long enough to catch load-dependent failures.

### 15.5. Rollback

If a change increases errors:

1. Halt the rollout or stop applying to subsequent nodes.
2. Restore the previous config revision.
3. Run `nginx -t`.
4. Reload/restart depending on the change type.
5. Re-test the sample request.
6. Monitor metrics/logs.
7. Document the cause and evidence.

Keep the diff and logs from the faulty configuration for post-incident investigation once service stabilizes.

## 16. Lab: Investigating Successful Requests, Slow Backends, and Unavailable Backends

The lab uses one Nginx instance and a Node.js backend on loopback. The goal is to reproduce three different symptoms and trace them through access logs, error logs, configuration, and connections.

### 16.1. Diagram and Ports

```text
curl
 |
 v
NGINX 127.0.0.1:18093
 | access log + error log
 |
 v
Node.js 127.0.0.1:3210
   /ok       -> 200
   /missing  -> 404
   /slow     -> delay 5 seconds
   /fail     -> 500
```

| Component | Address/File |
| --- | --- |
| Nginx | `127.0.0.1:18093` |
| Node.js backend | `127.0.0.1:3210` |
| Nginx config | `/tmp/nginx-troubleshoot/nginx.conf` |
| Access log | `/tmp/nginx-troubleshoot/access.log` |
| Error log | `/tmp/nginx-troubleshoot/error.log` |
| Backend log | Terminal running Node.js |

### 16.2. Creating the Directory

```bash
mkdir -p /tmp/nginx-troubleshoot
```

Use a dedicated directory to keep lab PIDs and logs isolated. Do not modify production Nginx configs or logs.

### 16.3. Creating the Node.js Backend

Create `/tmp/nginx-troubleshoot/app.js`:

```javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  const requestId = req.headers["x-request-id"] || "-";
  const url = new URL(req.url, "http://127.0.0.1");

  res.on("error", (error) => {
    console.log(JSON.stringify({
      time: new Date().toISOString(),
      requestId,
      event: "response-error",
      message: error.message
    }));
  });

  const finish = () => {
    const status =
      url.pathname === "/fail" ? 500 :
      url.pathname === "/missing" ? 404 : 200;

    const record = {
      time: new Date().toISOString(),
      requestId,
      method: req.method,
      path: url.pathname,
      status
    };

    console.log(JSON.stringify(record));
    if (res.destroyed) {
      console.log(JSON.stringify({
        time: new Date().toISOString(),
        requestId,
        event: "response-connection-closed"
      }));
      return;
    }
    res.writeHead(status, {
      "Content-Type": "application/json",
      "Cache-Control": "no-store",
      "X-Request-ID": requestId
    });
    res.end(JSON.stringify(record) + "\n");
  };

  if (url.pathname === "/slow") {
    setTimeout(finish, 5000);
  } else {
    finish();
  }
});

server.listen(3210, "127.0.0.1", () => {
  console.log("troubleshooting lab backend listening on 127.0.0.1:3210");
});
```

The backend returns 200 for `/ok`, 404 for `/missing`, 500 for `/fail`, and delays 5 seconds before responding to `/slow`.

Run the backend:

```bash
node /tmp/nginx-troubleshoot/app.js
```

### 16.4. Creating the Nginx Config

Create `/tmp/nginx-troubleshoot/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-troubleshoot/nginx.pid;
error_log /tmp/nginx-troubleshoot/error.log info;

events {
    worker_connections 256;
}

http {
    log_format troubleshoot
        '$time_iso8601 '
        'request_id=$request_id '
        'connection=$connection '
        'remote=$remote_addr '
        'host=$host '
        'method=$request_method '
        'uri=$uri '
        'status=$status '
        'request_time=$request_time '
        'upstream_addr=$upstream_addr '
        'upstream_status=$upstream_status '
        'upstream_connect_time=$upstream_connect_time '
        'upstream_header_time=$upstream_header_time '
        'upstream_response_time=$upstream_response_time';

    access_log /tmp/nginx-troubleshoot/access.log troubleshoot;

    upstream lab_backend {
        server 127.0.0.1:3210;
    }

    server {
        listen 127.0.0.1:18093;
        server_name troubleshoot.lab.test;

        location / {
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_connect_timeout 2s;
            proxy_send_timeout 5s;
            proxy_read_timeout 2s;
            proxy_pass http://lab_backend;
        }
    }
}
```

Nginx `proxy_read_timeout` is set to 2 seconds while the backend `/slow` waits 5 seconds, allowing 504 to be observed. These timeouts are for the lab only.

### 16.5. Validating and Starting

```bash
nginx -t -c /tmp/nginx-troubleshoot/nginx.conf
nginx -c /tmp/nginx-troubleshoot/nginx.conf
ss -lntp | grep -E '18093|3210'
```

If a separate prefix is needed, use the `-p` flag pointing to the lab directory. Confirm Nginx and the backend bind only to loopback.

### 16.6. Successful Request

```bash
curl --noproxy '*' -i \
  --resolve 'troubleshoot.lab.test:18093:127.0.0.1' \
  http://troubleshoot.lab.test:18093/ok
```

Expect 200. Record `X-Request-ID` from the response and locate the same ID in the access log and backend log. Confirm `upstream_addr` is `127.0.0.1:3210`.

### 16.7. Backend Returning 404 and 500

```bash
curl --noproxy '*' -i http://127.0.0.1:18093/missing
curl --noproxy '*' -i http://127.0.0.1:18093/fail
```

Expect `/missing` to forward status 404 and `/fail` to forward status 500 from the backend. Inspect `upstream_status` in the access log. The backend log confirms the requests reached the application.

### 16.8. Slow Backend Producing 504

```bash
curl --noproxy '*' -i http://127.0.0.1:18093/slow
```

Nginx waits for response headers up to 2 seconds per `proxy_read_timeout`, while the backend waits 5 seconds. Expect Nginx to return 504 and the error log to contain `upstream timed out while reading response header`.

The backend may still run its callback after Nginx closes the connection; a proxy timeout does not necessarily cancel business logic executing inside the application.

### 16.9. Unavailable Backend Producing 502

Stop the Node.js backend with Ctrl+C in the backend terminal. Send again:

```bash
curl --noproxy '*' -i http://127.0.0.1:18093/ok
```

Expect Nginx to return 502 due to connection refused. The access log has the corresponding `upstream_addr`/status; the error log shows `connect() failed`.

Restart the backend:

```bash
node /tmp/nginx-troubleshoot/app.js
```

Send `/ok` again to verify recovery.

### 16.10. Reading Logs and Correlating Request IDs

```bash
tail -n 100 /tmp/nginx-troubleshoot/access.log
tail -n 100 /tmp/nginx-troubleshoot/error.log
```

Cross-reference `request_id`, `status`, `request_time`, `upstream_addr`, `upstream_status`, and upstream timings. The `/slow` request may lack a successful upstream header time because Nginx timed out before receiving response headers. The `/ok` request has upstream status 200.

### 16.11. Testing Direct Connectivity to the Backend

While the backend is running:

```bash
nc -vz 127.0.0.1 3210
curl -v --connect-timeout 2 http://127.0.0.1:3210/ok
```

When the backend is stopped, repeat to see the difference between TCP connection refused and an HTTP response. This distinguishes a listener error from a route/application error.

### 16.12. Changing the Timeout and Verifying the Hypothesis

In the lab, change `proxy_read_timeout` from `2s` to `6s`:

```nginx
proxy_read_timeout 6s;
```

Validate then reload:

```bash
nginx -t -c /tmp/nginx-troubleshoot/nginx.conf
nginx -s reload -c /tmp/nginx-troubleshoot/nginx.conf
```

Call `/slow` again. Nginx can wait the full 5 seconds and return 200. This only proves that the timeout was the immediate condition causing 504 in the lab; it does not mean increasing timeouts is always the right fix in production. You must evaluate backend latency and capacity.

### 16.13. Cleaning Up the Lab

```bash
nginx -s quit -c /tmp/nginx-troubleshoot/nginx.conf
```

Stop Node.js with Ctrl+C. Remove `/tmp/nginx-troubleshoot` only once logs are no longer needed for analysis. Do not run system-wide cleanup commands on shared machines.

## 17. Symptom and Investigation Matrix

| Symptom | First Evidence | Next Check |
| --- | --- | --- |
| 404 on a route | Access log, server/location | `root`/`alias`, `try_files`, `rewrite`, backend route |
| Unexpected 403 | Access/error log, WAF audit | `allow`/`deny`, auth, WAF rules |
| Upload 413 | Request size, effective config | `client_max_body_size` at each hop |
| 429 spike | Limit status and key | `rate`/`burst`, real IP, quota scope |
| 499 spike | `request_time`, client logs | Client timeout, slow download, downstream network |
| 502 | Error log and `upstream_addr` | Listener, connect, reset, upstream TLS |
| 503 | `upstream_status`/`no live upstreams` | Health, maintenance, backend capacity |
| 504 | Upstream timings and error log | Connect/read timeout, application/dependency |
| TLS alert | Handshake log and `openssl s_client` | SNI, SAN, chain, protocol, CA |
| Single node failing | Node identity and config diff | Process, DNS, network, disk, modules |
| Latency spike | p95/p99, upstream timings | Backend traces, CPU, queue, disk, network |
| Slow upload | `request_time` and body temp | Buffering, client rate, disk I/O |
| Slow download | Response time and proxy temp | Buffering, `send_timeout`, client bandwidth |
| Stale cache response | Cache status and key | Validity, bypass, stale, purge policy |
| Missing request logs | `access_log` path and log pipeline | Incomplete request, buffering, shipper lag |

## 18. Pre-Closure Incident Checklist

### Request Evidence

- [ ] Timestamp and timezone captured.
- [ ] Request ID/trace ID captured if configured.
- [ ] Hostname, method, route, and status captured.
- [ ] Scope determined across client/node/route/upstream.
- [ ] Failing request compared with a successful request.

### Logs and Config

- [ ] Read access log from the right instance.
- [ ] Read error log at the same timestamp.
- [ ] Cross-referenced upstream address/status/timings.
- [ ] Confirmed the right binary and process.
- [ ] Ran `nginx -t` with the exact config path/prefix.
- [ ] Read `nginx -T` and effective includes.
- [ ] Identified the exact server block and location.

### Connectivity and Backend

- [ ] DNS resolves from the right network namespace.
- [ ] Nginx listener is on the right IP/port.
- [ ] Upstream listener is active.
- [ ] Routes/firewalls/security groups are appropriate.
- [ ] TLS/SNI/CA checked independently for each hop.
- [ ] Backend logs and health cross-referenced.

### Changes and Verification

- [ ] Hypothesis backed by evidence.
- [ ] Only one small group changed at a time.
- [ ] Config diff and rollback ready.
- [ ] `nginx -t` passes before reload.
- [ ] Smoke tests by hostname/route pass.
- [ ] Metrics/logs monitored after change.
- [ ] Root cause, actions, and results documented.

## 19. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| Every 502 comes from the application | Nginx may fail to connect or receive an invalid response |
| Every 504 is fixed by increasing timeouts | Need to identify the slow upstream/dependency and exceeded I/O interval |
| `nginx -t` passing proves the system is healthy | It only validates config/file loading, not routes/network/backend |
| Default `nginx -T` is always the running config | Must use the service's exact binary, prefix, and config path |
| `nginx -v` shows the running process version | It reports the binary invoked from the shell; an older process may still run |
| Successful TCP connect means the API is healthy | Must verify HTTP route, status, and payload |
| Correct `Host` header is enough for HTTPS | Also requires SNI and certificate validation |
| Client-to-Nginx TLS working means upstream TLS is fine | The two TLS legs are independent |
| Empty `upstream_addr` means the backend is down | Request may be served by cache, auth, rate limit, or local `return` |
| Final status 200 means all backends are healthy | Retries can mask a failed upstream attempt |
| 499 is an error response Nginx sends to the client | It is an internal log status for client-closed connections |
| Increasing `worker_connections` always raises capacity | File descriptors, memory, CPU, and backend also constrain capacity |
| Reload and restart are the same | Reload swaps config; restart launches a new service process via the unit |
| Every 404 is due to a missing file | Can be due to virtual host, location, rewrite, or backend route |
| Clearing cache is always how to debug cache issues | Can cause backend surge and lose useful cached data |
| Disabling WAF/rate limits is how to handle 403/429 | Need to identify the rule/key and adjust with narrow scope |
| Error logs always contain the request ID | Correlate via timestamp, connection serial, and access log when needed |
| One `curl` from a laptop suffices to check upstream | Must test from Nginx's network namespace |
| Increasing timeouts fixes slow clients | Can hold connections and resources open longer |
| Restarting is the first step of troubleshooting | Gather evidence and determine scope before making changes |

## 20. Practice Exercises

### Exercise 1 — Status Classification

A route returns 403, 404, 502, and 504 at different times. For each status, state the first piece of evidence to check and two hypotheses to test.

### Exercise 2 — Finding the Effective Config

A service uses a custom config file via `-c`. Write the commands to identify the binary, process, and service unit, and run `nginx -t`/`nginx -T` against the right config.

### Exercise 3 — Wrong Location

A request `/api/users` is routed to the static root instead of the upstream. Use location matching order and `nginx -T` to find the cause.

### Exercise 4 — proxy_pass Slash

Given two `proxy_pass` configurations with and without a `/` URI, predict the URI the upstream receives and design a `curl` test to verify.

### Exercise 5 — 502 Connection Refused

The error log records `connect() failed (111: Connection refused) while connecting to upstream`. Establish the order of checks for DNS, listener, port, network namespace, and backend process.

### Exercise 6 — 504 Upstream Timeout

The access log shows `request_time` of 3 seconds and `upstream_response_time` of 2 seconds. The error log records `upstream timed out while reading response header`. Explain how to inspect the backend, dependencies, and timeouts.

### Exercise 7 — Two-Leg TLS

A client connects to Nginx over HTTPS successfully, but Nginx gets 502 when calling the HTTPS upstream. List the commands and directives to inspect for upstream TLS, SNI, and CA.

### Exercise 8 — 499 and Write Operations

A resource-creating POST records 499 at the edge, but backend logs show the transaction committed. Explain the retry risk and how the application protects idempotency.

### Exercise 9 — Rate Limiting and NAT

An office has many users sharing a public IP, and all receive 429. Explain IP-based keys, trusted real IP, and per-account quotas.

### Exercise 10 — Cache HIT with No App Log

The edge returns 200 and the access log shows cache HIT, but no request appears in the application. Explain why this can be valid behavior.

### Exercise 11 — Slow/Down Backend Lab

Execute the lab: `/ok` returns 200, `/slow` triggers 504, and stopping the backend triggers 502. For each case, record the request ID, access log, error log, and upstream timings.

### Exercise 12 — Writing an Incident Record

Create an incident record containing symptom, scope, timeline, evidence, hypotheses, tests, changes, results, rollback, and verified root cause.

### Acceptance Criteria

- Navigate from symptoms to a specific request and determine the scope of impact.
- Read access/error logs and upstream variables.
- Verify the exact binary, process, and effective configuration.
- Correctly explain `server_name`, location matching, `root`/`alias`, `rewrite`, and `proxy_pass` URI behavior.
- Check DNS, listeners, routes, firewalls, and connectivity from the right namespace.
- Distinguish client-to-Nginx TLS from Nginx-to-upstream TLS.
- Diagnose 4xx/5xx based on evidence rather than status alone.
- Use metrics/logs/traces to locate the failing/slow hop.
- Complete the 200/404/500/504/502 lab and explain the logs.
- Make controlled, verifiable, and rollback-ready changes.

## 21. Official References

- [NGINX Beginner's Guide](https://nginx.org/en/docs/beginners_guide.html): config structure, `server`, and `location`.
- [NGINX Command-line Parameters](https://nginx.org/en/docs/switches.html): `nginx -t`, `-T`, `-V`, `-c`, and `-p`.
- [NGINX Core Module](https://nginx.org/en/docs/ngx_core_module.html): processes, `error_log`, `load_module`, and core directives.
- [NGINX HTTP Core Module](https://nginx.org/en/docs/http/ngx_http_core_module.html): `server_name`, `location`, `root`, `alias`, `try_files`, and timeouts.
- [NGINX HTTP Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_pass`, headers, timeouts, buffering, retries, and upstream variables.
- [NGINX Upstream Module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): upstream groups and server behavior.
- [NGINX Real IP Module](https://nginx.org/en/docs/http/ngx_http_realip_module.html): trusted proxies and client addresses.
- [NGINX SSL Module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): TLS listeners and certificates.
- [NGINX Logging](https://nginx.org/en/docs/http/ngx_http_log_module.html): access logs and `log_format`.
- [curl Manual](https://curl.se/docs/manpage.html): verbose mode, timeouts, resolve, and HTTP testing.
- [OpenSSL s_client](https://docs.openssl.org/3.0/man1/openssl-s_client/): testing TLS handshakes, SNI, and ALPN.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP statuses and request/response semantics.
