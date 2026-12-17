# Verifying Listening Ports and Sending Your First HTTP Request

## 1. Objectives and Context

After installing Nginx, the most meaningful verification step is identifying **which IP address and port Nginx is listening on**, and then **sending a real HTTP request** to that exact address and reading the response. These two actions answer two distinct questions:

- **Port check:** does the OS have a socket in the `LISTEN` state, owned by Nginx, on the expected address/port?
- **HTTP check:** can a client establish a connection and receive an HTTP response matching the expected virtual host, path, and configured behavior?

Simply seeing the `nginx` process running does not prove web configuration is right. Conversely, receiving an HTTP response does not automatically prove you hit **the right** Nginx or **the right** virtual host: another service might occupy the port, or Nginx might fall back to the default server.

This lesson belongs to the **Installation** chapter of the `NETWORK_PROXY_NGINX` module. The first test will serve a simple plain-text response. Once you master this workflow, you can use these exact steps to verify Nginx as a web server, reverse proxy, virtual host, `location`, `upstream`, load balancer, and TLS/HTTPS; topics like caching, WebSocket, gRPC, access control, rate limiting, and logging all rely on verifying the request path as well.

**After this lesson, you will be able to:**

1. Distinguish bind address, TCP port, URL, hostname, and HTTP `Host` header.
2. Check service status and configuration before attempting access.
3. Use `ss` to identify Nginx's exact `LISTEN` sockets on Linux.
4. Use `curl` to send `GET` requests and inspect status codes, headers, and bodies.
5. Create a `/healthz` test endpoint in Nginx and verify it with a first request.
6. Diagnose `Connection refused`, timeouts, `404`, `403`, `502`, and virtual host mismatches.

### Practice Assumptions

The primary examples use **Linux with Nginx installed** and `curl` available. Some commands require `sudo`. Service names, config locations, and process management tools may vary by distribution; `systemctl` applies when the machine uses `systemd`.

We will test the sample endpoint on **`127.0.0.1:8080`** first. This is the IPv4 loopback address, meaningful only on the machine/network namespace running Nginx. Choosing port 8080 avoids conflicting with websites already served on 80/443 and keeps experiments isolated. If using containers, the Docker section near the end explains why `localhost` can point elsewhere.

## 2. From `listen` Configuration to HTTP Request

Nginx accepts connections on one or more **listening sockets**. A TCP socket is identified by protocol plus the bound IP address and port. Examples:

| Config / Context | Meaning |
|---|---|
| `listen 80;` | Listens on port 80 across applicable IPv4 addresses in standard setups |
| `listen 127.0.0.1:8080;` | Listens only on IPv4 loopback port 8080 |
| `listen 192.0.2.10:8080;` | Listens on port 8080 on that IP **if that IP is assigned to the machine**; IP here is documentation-only |
| `listen [::]:80;` | Listens on IPv6 wildcard address; IPv4 acceptance also depends on `ipv6only` setting |
| `listen 443 ssl;` | Listens for HTTPS/TLS on port 443, requiring valid certificate and key config |

Addresses like `0.0.0.0:8080` and `127.0.0.1:8080` **are different**:

- `0.0.0.0` is the IPv4 wildcard address, meaning the service can accept connections on the machine's IPv4 interfaces; firewalls, routing, and other policies can still block remote traffic.
- `127.0.0.1` only accepts connections sent to loopback on the same OS/namespace; other machines cannot connect directly to that socket via the host's network IP.
- `[::]` is the IPv6 wildcard; do not infer from an IPv6 socket that IPv4 works too. Check each address family individually.

In HTTP, **listening port and virtual host selection are two separate steps**:

```text
curl http://127.0.0.1:8080/healthz
       │         │      │
       │         │      └── Request target /healthz
       │         └───────── TCP port 8080
       └─────────────────── IPv4 destination
                 │
           Nginx LISTEN
                 │
          Select server block
          via listen + Host
                 │
           Select location
                 │
             HTTP response
```

To select the right virtual host, Nginx also inspects the request hostname (`Host` in HTTP/1.1 or `:authority` in HTTP/2) and `server_name`. Therefore, **TCP connectivity** alone does not confirm **the request entered the intended `server` block**.

## 3. Checking Service and Config Before Sending Requests

### 3.1. View Service Status

On systems using `systemd`:

```bash
sudo systemctl status nginx --no-pager
```

If the service is running, you normally see `Active: active (running)`. If not, you can try starting it in your test environment:

```bash
sudo systemctl start nginx
sudo systemctl status nginx --no-pager
```

This applies to a service named `nginx`. In containers or when Nginx is started manually, **`systemd` may be absent**; in that case check processes with:

```bash
ps -ef | grep '[n]ginx'
```

A typical Nginx system has a master process and one or more worker processes. Process status only shows the service exists; it does not tell you whether ports are open or HTTP responds properly.

### 3.2. Validate Configuration Before Reloading

```bash
sudo nginx -t
```

When valid, Nginx normally reports syntax is OK and configuration test succeeded. If it fails, read the message showing the file and line number, fix it, and re-run; **never reload an invalid configuration**.

To view the configuration merged by Nginx from `include` files:

```bash
sudo nginx -T
```

`nginx -T` both validates and prints the configuration; output can be long and contain deployment details, so view it only in properly authorized environments. To find ports quickly without reading all output manually, you can inspect `listen` lines, remembering that **a line declared in a file** does not guarantee **the socket bound successfully**.

### 3.3. What Cannot Be Concluded from `nginx -t`

This command checks configuration, not live HTTP requests. It does not confirm backends are running or business endpoints respond. For example, `proxy_pass http://127.0.0.1:9000;` can be syntactically valid even with nothing listening on port 9000. Thus, after testing configuration, still inspect sockets and test with `curl`.

## 4. Checking `LISTEN` Sockets with `ss`

On most modern Linux distributions, `ss` belongs to `iproute2` and is the right tool for inspecting TCP sockets:

```bash
sudo ss -ltnp
```

Option explanations:

| Option | Effect |
|---|---|
| `-l` | Show only listening sockets |
| `-t` | Show only TCP sockets |
| `-n` | Display IPs and ports numerically, avoiding service/DNS name resolution |
| `-p` | Show associated processes when privileges allow |

An **illustrative** output:

```text
State  Recv-Q Send-Q Local Address:Port Peer Address:Port Process
LISTEN 0      511     127.0.0.1:8080    0.0.0.0:*   users:(("nginx",pid=1234,fd=8))
LISTEN 0      511     0.0.0.0:80        0.0.0.0:*   users:(("nginx",pid=1234,fd=9))
```

This is sample data, not actual output from your learning machine. Real PIDs, FDs, queues, and addresses will differ.

How to read it:

- `Local Address:Port` is the address/port the process is listening on.
- `127.0.0.1:8080` means only the IPv4 loopback endpoint on 8080.
- `0.0.0.0:80` means TCP/IPv4 is listening across the machine's IPv4 interfaces.
- `Process` confirms it is `nginx` rather than another service. Name/PID may be hidden without sufficient privileges.
- `Recv-Q` and `Send-Q` on a listening socket on Linux relate to accept/backlog queues; do not interpret them as completed HTTP requests.

To filter results by port:

```bash
sudo ss -ltnp | grep ':8080'
sudo ss -ltnp | grep ':80 '
```

If `ss` is unavailable, you can use `lsof` if installed:

```bash
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN
```

Checking `ss -ltnp` is **proof of a listening socket**. It does not verify HTTP routing, response bodies, or HTTPS certificates.

### Distinguishing `LISTEN` Sockets from Established Connections

Once clients connect, `ss -tn` can show sockets in the `ESTAB` state. The two are not the same:

- `LISTEN`: Nginx is ready to accept new TCP connections.
- `ESTAB`: a TCP connection is established between two endpoints.

Nginx can listen on the right port with zero clients connected. Conversely, a large count of `ESTAB` sockets does not indicate how many HTTP requests each connection is serving, because keepalive/HTTP/2 can reuse sockets.

## 5. Sending Your First HTTP Request with `curl`

If `ss` shows Nginx listening on `127.0.0.1:8080`, test first with:

```bash
curl -i http://127.0.0.1:8080/
```

`curl` defaults to sending a `GET` request for this HTTP URL. The `-i` flag prints **both response headers and response body**.

A response might look like:

```http
HTTP/1.1 200 OK
Server: nginx
Content-Type: text/html
Content-Length: 123

<!doctype html>
<html><body>Welcome to nginx!</body></html>
```

This is an illustrative response. Actual content, size, headers, and status depend on live configuration; a distribution's default page may also differ from this example.

Key parts to read:

1. Line `HTTP/1.1 200 OK`: server returned status **200**. With HTTP/2, `curl`'s status line display may look different.
2. `Content-Type`: media type declared by the server.
3. `Content-Length`: byte length of the body if present; HTTP does not require every response to include `Content-Length`.
4. Body: actual payload returned by Nginx.

`curl` succeeding proves an HTTP request received a response, yet **only by verifying against the expected endpoint** can you confirm the right virtual host or application handled it.

### `curl` Options to Remember

| Command | Purpose |
|---|---|
| `curl http://127.0.0.1:8080/` | Sends GET and prints body |
| `curl -i http://127.0.0.1:8080/` | Prints response headers and body |
| `curl -v http://127.0.0.1:8080/` | Shows connection details, sent request, and received response |
| `curl -I http://127.0.0.1:8080/` | Sends **HEAD**, requesting headers only; not fully equivalent to GET |
| `curl --connect-timeout 3 --max-time 10 -i http://127.0.0.1:8080/` | Limits connection time and total request duration |
| `curl -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8080/` | Prints only HTTP status code; handy for quick checks |

Use `-v` when you need to see which IP/port the client connected to and which `Host` header it sent. With HTTP/1.1, a typical request looks like:

```http
GET / HTTP/1.1
Host: 127.0.0.1:8080
User-Agent: curl/...
Accept: */*

```

After the blank line ending headers, the server processes the request and returns a response. `User-Agent`/version depends on your `curl` version; the snippet above illustrates structure only.

To distinguish "received an HTTP error response" from "failed to connect," remember: **`curl -i` can still complete HTTP transfer when receiving 404/502**. `curl` does not treat 4xx/5xx HTTP status codes as connection errors by default. In scripts, you can use `--fail-with-body` (if supported by your `curl` version) or inspect `%{http_code}`.

## 6. Creating a Dedicated Check Endpoint: `/healthz`

Default pages can be modified or absent. For repeatable testing, create an endpoint returning fixed text directly from Nginx. Below is a **`server` block** for a test environment:

```nginx
server {
    listen 127.0.0.1:8080;
    server_name hello.test;

    location = /healthz {
        default_type text/plain;
        return 200 "nginx ok\n";
    }

    location / {
        return 404;
    }
}
```

Component breakdown:

- `listen 127.0.0.1:8080;`: binds only IPv4 loopback port 8080; appropriate for local testing.
- `server_name hello.test;`: **simulated virtual host name for documentation/testing**, no need to expose to the Internet.
- `location = /healthz`: exact match on path `/healthz`.
- `default_type text/plain;`: sets content type for plain-text responses.
- `return 200 "nginx ok\n";`: immediately returns status 200 and body without calling a backend.
- `location / { return 404; }`: other paths return 404 in this server block.

**Where to place the configuration:** `server` must sit inside the `http` context. On many Linux installs, `/etc/nginx/conf.d/*.conf` files are included inside `http`; on some Debian/Ubuntu systems there are also `sites-available`/`sites-enabled`. Use `nginx -T` to inspect the existing layout and choose an appropriate spot. Do not nest a second `http` block inside a file already included within `http`, and do not overwrite production configurations.

After adding the configuration to a file loaded by Nginx, run:

```bash
sudo nginx -t
sudo nginx -s reload
```

The first command validates config; reload only if validation passes. When Nginx runs as a service, you can reload with `sudo systemctl reload nginx` if supported.

Verify the socket:

```bash
sudo ss -ltnp | grep ':8080'
```

Then send a request with **the right `Host`**:

```bash
curl -i -H 'Host: hello.test' http://127.0.0.1:8080/healthz
```

Expected response content:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 9

nginx ok
```

Depending on version/config, the response may include additional `Server`, `Date`, `Connection`, and other headers. `Content-Length: 9` in the example is the byte length of `nginx ok\n` in ASCII/UTF-8.

This is a **self-answered Nginx HTTP test**. It checks port binding, HTTP parsing, `server`/`location` routing, and response output; it does not prove backend apps work, as the config contains no `proxy_pass`.

### Avoiding Confusion Between Domain Name and Connection Address

You can also test with:

```bash
curl -i --resolve hello.test:8080:127.0.0.1 \
  http://hello.test:8080/healthz
```

`--resolve` tells `curl` to temporarily map `hello.test` to IP `127.0.0.1` **for port 8080 in this request**. The URL retains the hostname so the client sends the matching `Host` header. No edits to `/etc/hosts` or system DNS are required.

If the environment sets `HTTP_PROXY`/`http_proxy` forcing `curl` through an outbound proxy, use `--noproxy '*'` when testing localhost to ensure traffic goes directly to the local machine.

## 7. Verifying the Right Virtual Host and `location`

One Nginx instance can serve multiple websites on **the same port**:

```nginx
server {
    listen 127.0.0.1:8080;
    server_name app-one.test;

    location / {
        default_type text/plain;
        return 200 "app one\n";
    }
}

server {
    listen 127.0.0.1:8080;
    server_name app-two.test;

    location / {
        default_type text/plain;
        return 200 "app two\n";
    }
}
```

Once both blocks are loaded, compare:

```bash
curl -i -H 'Host: app-one.test' http://127.0.0.1:8080/
curl -i -H 'Host: app-two.test' http://127.0.0.1:8080/
```

Same `127.0.0.1:8080` address, yet different HTTP `Host` headers make Nginx select different server blocks. When no `server_name` matches, Nginx picks the **default server** for that `listen` address/port group, determined by `default_server` or configuration order in that group; it does not necessarily return 404.

Therefore, if `curl http://127.0.0.1:8080/` returns an unexpected page, before concluding Nginx is misinstalled, check:

1. Which `Host` header the client sent.
2. The `server_name` and `listen` directives in the configuration actually loaded by Nginx.
3. Whether multiple server blocks share the address/port, and which block is default.
4. Which `location` matches the path and whether `return`, `root`, `proxy_pass`, or rewrite rules apply.

A `200` response from **the wrong virtual host** is still a failure for your test objective.

## 8. Why Does Localhost Succeed While External Machines Fail?

This issue is common when moving from installation exercises to deploying Nginx in front of backends.

### 8.1. Socket Bound Only to Loopback

If configured as:

```nginx
listen 127.0.0.1:8080;
```

other machines cannot connect directly to `SERVER_IP:8080`. If external clients genuinely need access, bind to an appropriate interface address or IPv4 wildcard:

```nginx
listen 8080;
```

Then re-run `nginx -t`, reload, and `ss -ltnp`. Binding across interfaces must match intended service scope, firewall rules, and access policies. In public systems, Nginx typically sits on 80/443 with TLS and proper access controls.

### 8.2. Firewalls or Network Paths Blocking Traffic

Even when `ss` shows `0.0.0.0:8080`, external machines may still be blocked by:

- Linux host firewall.
- Cloud provider firewall or security group.
- NAT/port forwarding, container networking, or upstream infrastructure.
- Routing, DNS, or accessing the wrong IP address.

Test from **the Nginx host itself** first, then from another client on the same network, and finally from the target access point. Testing hop-by-hop prevents editing Nginx configuration needlessly when the fault lies in the network.

### 8.3. IPv4 and IPv6 Addresses Differ

`localhost` can resolve to both `127.0.0.1` and `::1`. If Nginx listens only on IPv4, commands using IPv6 loopback may fail:

```bash
curl -4 -i http://localhost:8080/healthz
curl -6 -i http://localhost:8080/healthz
```

Results depend on DNS/`hosts` config and actual IPv6 sockets. Check `ss -ltnp` to see which address families Nginx listens on. Do not assume IPv4 succeeding means IPv6 will succeed too.

## 9. When Nginx Acts as a Reverse Proxy: Two Tests Are Needed

A self-answered `/healthz` returning 200 verifies the front half. When using `proxy_pass`, however, a request crosses **two connection hops**:

```text
Client / curl
    │ HTTP to Nginx (e.g., :8080)
    ▼
Nginx reverse proxy
    │ HTTP to backend (e.g., :9000)
    ▼
Backend application
```

Example config requiring a **real backend** listening at `127.0.0.1:9000`:

```nginx
server {
    listen 127.0.0.1:8080;
    server_name api.test;

    location = /nginx-health {
        default_type text/plain;
        return 200 "nginx ok\n";
    }

    location /api/ {
        proxy_pass http://127.0.0.1:9000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

After validating and reloading, run two tests:

```bash
curl -i -H 'Host: api.test' \
  http://127.0.0.1:8080/nginx-health

curl -i -H 'Host: api.test' \
  http://127.0.0.1:8080/api/orders
```

If the first test returns `200 nginx ok` while the second returns `502 Bad Gateway`, this suggests **Nginx is receiving and processing HTTP normally**, yet encounters an error contacting or receiving a valid response from the backend. Verify the backend, internal networking, and upstream protocol instead of repeatedly checking port 8080.

With multiple backends in an `upstream`, the approach is similar, though you also need to know which backend handled a request. Logging can be configured with `$upstream_addr`, `$upstream_status`, and `$upstream_response_time` to distinguish per-backend errors. Deeper load/load-balancing tests are the next step.

## 10. Testing HTTPS/TLS: Adding the Handshake Layer Before HTTP

An HTTPS listener on `443` requires both TCP **and** TLS before HTTP processing. Example:

```nginx
server {
    listen 443 ssl;
    server_name secure.example.test;

    ssl_certificate /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/private.key;

    location = /healthz {
        default_type text/plain;
        return 200 "https ok\n";
    }
}
```

Certificate/key paths above are examples, valid only when those files exist and the certificate matches the hostname. When testing locally before DNS points to `127.0.0.1`, use:

```bash
curl -v --resolve secure.example.test:443:127.0.0.1 \
  https://secure.example.test/healthz
```

`--resolve` keeps the hostname for both HTTP `Host` and **TLS SNI**, while forcing the connection to `127.0.0.1`. `curl` still verifies the trust chain and certificate hostname by default. If the certificate is untrusted by the client, verification fails; that is a TLS issue, not proof Nginx isn't listening. In test environments, use a trusted CA/certificate or supply an appropriate test CA instead of disabling verification by default.

Distinguish clearly:

| Check | What It Confirms |
|---|---|
| `ss -ltnp` shows `:443` | A TCP socket is listening |
| `curl -v https://...` TLS handshake succeeds | TLS can be established with the server |
| `curl -i https://.../healthz` returns expected content | After TLS, HTTP routing/response works |
| `curl -i https://.../api/...` returns expected data | Additionally verifies reverse proxy path and backend |

Opening `http://IP:443` against a listener expecting only TLS is not a valid HTTP test; you may receive `400` or a closed connection depending on config.

## 11. Troubleshooting Common Errors

Start from the concrete error, then inspect the corresponding hop.

| Symptom | Common Meaning | First Check |
|---|---|---|
| `curl: (7) Failed to connect ... Connection refused` | No listener accepting at target, or device actively refused | `ss -ltnp`, IP, port, Nginx status, bind address |
| `curl: (28) Connection timed out` | Client received no connection/response in time | IP, route, firewall, security group, backend, and timeout |
| `curl: (6) Could not resolve host` | Hostname could not be resolved | DNS/`hosts`, or use `--resolve` for testing |
| HTTP `200` with unexpected body | Wrong virtual host, `location`, or default page | `Host`, `server_name`, `location`, loaded config |
| HTTP `301`/`302` | Server requests redirect | Read `Location` header; use `curl -i`, consider `-L` to follow redirects if needed |
| HTTP `403 Forbidden` | Access denied at HTTP layer | File permissions, `deny`/`allow`, authentication, policies |
| HTTP `404 Not Found` | URL does not match served content/route | `location`, `root`, `try_files`, backend URL |
| HTTP `502 Bad Gateway` | Nginx hit upstream communication error or invalid response | Backend running? IP/port/protocol right? What does `error.log` say? |
| HTTP `504 Gateway Timeout` | Nginx did not get an upstream response before timeout | Backend latency, upstream connectivity, timeouts, network |
| HTTPS reports certificate error | Client cannot verify certificate/TLS | Hostname, SNI, CA chain, certificate validity dates |
| `Address already in use` on start/reload | Port/address used by another process or conflicting `listen` | `ss -ltnp` to identify PID and occupied address/port |

`404`/`403` errors can originate from Nginx **or the backend**, depending on config; status code alone is rarely enough to pinpoint the source. Likewise, timeouts can happen at the TCP phase or while waiting for backend HTTP. `curl -v` and logs separate those stages.

### Four-Step Isolation Workflow

**Step 1 — Verify config and process.**

```bash
sudo nginx -t
sudo systemctl status nginx --no-pager
```

If not using `systemd`, substitute `ps` or your environment's process tool.

**Step 2 — Verify listening socket.**

```bash
sudo ss -ltnp
```

Confirm exact IP, port, and process.

**Step 3 — Test HTTP locally with the right `Host`.**

```bash
curl -v --connect-timeout 3 --max-time 10 \
  -H 'Host: hello.test' http://127.0.0.1:8080/healthz
```

Use `-v` to observe destination IP, request headers, status, and connection errors if any.

**Step 4 — Check logs and test backend if needed.**

```bash
sudo journalctl -u nginx -n 50 --no-pager
sudo tail -n 50 /var/log/nginx/error.log
```

Log paths depend on installation, and `journalctl` applies only on `systemd` hosts. If `/healthz` works yet `/api` fails, test connecting directly to the backend from the environment where Nginx runs and inspect `proxy_pass`.

## 12. Notes When Running Nginx in Docker/Containers

Inside a container, `127.0.0.1` inside Nginx is **the container's loopback**, not automatically the host's loopback. Nginx in a container usually needs to listen on an appropriate interface, e.g., `0.0.0.0:80`, to receive traffic forwarded via port publishing.

Example testing a standard Nginx image in an environment with Docker installed and able to pull images:

```bash
docker run --rm -d --name nginx-http-lab \
  -p 127.0.0.1:8080:80 nginx:stable
```

Meaning of `-p 127.0.0.1:8080:80`:

- Host opens port `127.0.0.1:8080`.
- Docker forwards published traffic to container port `80`.
- Nginx inside the container must actually listen on port 80 on an interface reachable by published traffic.

Check from host:

```bash
docker ps
docker port nginx-http-lab
curl -i http://127.0.0.1:8080/
```

Stop experiment:

```bash
docker stop nginx-http-lab
```

This is an optional example; **Docker is not required to complete this lesson**. If the host already has a service using port 8080, pick a different host port. Some environments use custom container network proxies, so cross-check `docker port`, container bind configs, and `curl` output rather than assuming host and container listeners are the same socket.

## 13. Guided Practice and Passing Criteria

### Practice A — First HTTP Response Served Directly by Nginx

**Requirement:** Nginx returns HTTP 200 with exact body `nginx ok\n` at `http://hello.test:8080/healthz`, while the socket opens only on `127.0.0.1:8080`.

Execute step-by-step:

1. Identify Nginx's configuration file layout, and add the `server` block from Section 6 into a location included by `http`.
2. Run `sudo nginx -t`; reload only if valid.
3. Use `ss -ltnp` to confirm socket `127.0.0.1:8080` and process `nginx`.
4. Run `curl -i -H 'Host: hello.test' http://127.0.0.1:8080/healthz`.
5. Record status, `Content-Type`, and body. Use `curl -v` if the output differs from expectations.
6. Try an undeclared path such as `/missing`; with the sample `server` block, you should receive `404`.

**Passing criteria:** config test succeeds; listening port is correct; `/healthz` returns HTTP 200 with expected body; `/missing` returns 404. If other virtual hosts share that port on the machine, verify `Host` and which block Nginx selects.

### Practice B — Distinguish TCP Errors from HTTP Errors

Compare:

```bash
# Non-existent path, yet TCP/HTTP still work.
curl -i -H 'Host: hello.test' http://127.0.0.1:8080/missing

# A hypothetical port with no service: likely refused.
curl -v --connect-timeout 2 http://127.0.0.1:18081/
```

If port 18081 happens to run another service, output may differ; check `ss` before interpreting. In the 404 case, an HTTP response occurred. With `Connection refused`, the request never reached Nginx's HTTP processing layer at the target.

### Practice C — Wrong Host on the Right IP

Keep `server_name hello.test`. Run:

```bash
curl -i -H 'Host: hello.test' http://127.0.0.1:8080/healthz
curl -i -H 'Host: another.test' http://127.0.0.1:8080/healthz
```

If this is **the only server block on that address/port**, both requests can still enter the same block because it is the default. From this experiment, conclude that **`server_name` does not automatically create a "reject wrong Host" rule**. To enforce strict virtual host matching, add an explicit default server with clear behavior and route only desired hosts; placement of server blocks must fit system access policies.

## 14. Self-Check Questions

**1. `systemctl status nginx` says `active (running)`. Is that enough to conclude the website works?**

Not yet. You must verify the actual `LISTEN` socket, send a request to the exact IP/port/Host, and check status/body. The website could still fail routing or backends even while the service is running.

**2. Why can `curl http://127.0.0.1:8080/` return a different page than `curl -H 'Host: hello.test' ...`?**

Because virtual host selection uses both listening address/port and HTTP hostname. A different `Host` can select another `server` block or the default server.

**3. Is `curl -I` a way to send GET while hiding the body?**

No. `-I` sends the HTTP `HEAD` method; to genuinely test GET, use `curl -i`, or discard the body with `-o /dev/null` when desired.

**4. `ss` shows `127.0.0.1:8080`, yet another machine cannot connect via the server's network IP. Why?**

Because the socket is bound only to loopback. Bind to an appropriate interface to accept connections from other networks and verify firewalls/routes permit it.

**5. Why is `curl` returning 404 still useful information when installing Nginx?**

It shows an HTTP response arrived from a serving component. Inspect the URL, `Host`, `server`/`location`, and distinguish Nginx 404 from upstream 404 to trace the application cause.

**6. Nginx's `/healthz` returns 200 while `/api/orders` returns 502. What does that suggest?**

TCP/HTTP handling and routing for the self-answered endpoint are working. Inspect `proxy_pass`, backend connectivity/status, and upstream logs.

**7. Can `curl --resolve` test a virtual host before public DNS is updated?**

Yes. It maps hostname and port to a test address solely for that `curl` call while preserving the hostname in the URL. Under HTTPS, the hostname is also used for SNI and certificate verification.

**8. Why does hearing "port 443 is open" not guarantee HTTPS works?**

Because TLS handshake, SNI, certificates, keys, and post-decryption HTTP routing can still fail. Test with a real HTTPS request and inspect TLS verification results.

### Remember

**Valid config → running process → right `LISTEN` socket → client connects → HTTP returns right response** is the minimum verification chain after installing Nginx. For a reverse proxy, add **Nginx connects to backend and backend returns expected content**. Mastering this first check lets you isolate faults rapidly as you continue practicing virtual hosts, `location`, `upstream`, TLS, caching, and advanced protocols.
