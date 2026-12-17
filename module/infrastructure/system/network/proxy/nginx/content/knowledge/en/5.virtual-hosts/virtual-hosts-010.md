# Testing Virtual Hosts with curl, Host, and --resolve

## 1. Goal and real-world scenario

In the **Virtual host** chapter of the **NETWORK_PROXY_NGINX** module, Nginx can serve multiple domain names on the same IP and port. Selecting the right `server` block decides whether a request is served as a static page or goes to a backend via reverse proxy; thus it is a prerequisite before configuring `location`, `upstream`, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, and logging.

This lesson answers a common operational question: **How do you verify Nginx selects the right virtual host before DNS is updated or when testing a new server without changing public DNS?**

After this lesson, learners will be able to:

1. Create two virtual hosts on the same address/port and identify the default server.
2. Call an IP directly with `curl`, then explicitly set the `Host` header with `-H`.
3. Use `--resolve` to connect to a test IP while the URL still holds the desired hostname.
4. Explain why `-H 'Host: ...'` and `--resolve` differ when testing HTTPS/TLS.
5. Read connection, request, status, and response details with `curl -v` / `curl -i`; diagnose wrong port, DNS, SNI, certificate, and default server issues.

Exercises use `alpha.lab.test` and `beta.lab.test`. The `.test` suffix is reserved for testing environments and requires no public domain.

## 2. Understanding connection IP, Host, and SNI accurately

An HTTP request carries several different addressing pieces serving distinct connection stages.

| Component | Function | Impact during testing |
| --- | --- | --- |
| **IP + port** | Actual TCP destination | Request must reach the right Nginx host and `listen` socket |
| **URL hostname** | Name in the URL, e.g., `alpha.lab.test` | Curl uses it for DNS resolution and building the request |
| **HTTP Host** | Host name client sends in HTTP/1.1 | Nginx uses it to pick the matching virtual host on the socket |
| **HTTP/2 :authority** | Pseudo-header describing HTTP/2 request authority | Plays an equivalent role to Host when selecting HTTP target |
| **TLS SNI** | Hostname sent in TLS ClientHello | Nginx can choose certificate/TLS config before reading HTTP |
| **Name on certificate** | SAN hostname/IP for which certificate was issued | Client verifies certificate matches URL hostname |

Path of an HTTPS request:

```text
curl https://alpha.lab.test/
  |
  +-- Determine target IP via DNS or --resolve
  +-- Open TCP to IP:443
  +-- TLS ClientHello (SNI: alpha.lab.test)
  +-- Verify certificate matches alpha.lab.test and trusted CA
  +-- Send HTTP Host: alpha.lab.test (HTTP/1.1)
  |      or :authority = alpha.lab.test (HTTP/2)
  v
Nginx
  +-- Server group sharing listening address/port
  +-- TLS: can select server by SNI during handshake
  +-- HTTP: inspects Host / :authority to select server
  +-- Select location and serve content or proxy_pass
```

`server_name` only helps Nginx choose configuration for a request already arriving at the machine. It **does not create DNS records**. `listen` determines the address/port accepting connections; `server_name` determines hostnames handled within that socket group.

## 3. Lab config: two hostnames sharing one socket

### 3.1. Preparation

You need a Linux machine with Nginx, `curl`, and configuration management privileges. Choose `127.0.0.1:8080` for local testing to avoid affecting ports 80/443 serving live traffic.

Check:

```bash
nginx -v
curl --version
sudo nginx -T
```

On many installations, `/etc/nginx/conf.d/*.conf` files are included inside `http { ... }`. Confirm actual structure with `nginx -T` before placing configs; **do not wrap another `http` block** if the file is already included in `http` context.

### 3.2. Three server blocks

Assuming `/etc/nginx/conf.d/virtual-host-lab.conf` is included from `http`, add:

```nginx
# Default server for socket 127.0.0.1:8080.
server {
    listen 127.0.0.1:8080 default_server;
    server_name _;
    default_type text/plain;
    add_header X-Lab-VHost default always;

    location / {
        return 200 "DEFAULT\n";
    }
}

server {
    listen 127.0.0.1:8080;
    server_name alpha.lab.test;
    default_type text/plain;
    add_header X-Lab-VHost alpha always;

    location / {
        return 200 "ALPHA\n";
    }
}

server {
    listen 127.0.0.1:8080;
    server_name beta.lab.test;
    default_type text/plain;
    add_header X-Lab-VHost beta always;

    location / {
        return 200 "BETA\n";
    }
}
```

Notes:

- All three blocks share `listen 127.0.0.1:8080`. There are multiple `server_name`s yet only one listening socket.
- `default_server` on `listen` defines the server handling unmatched hostnames. `server_name _;` does **not** mean `_` is a wildcard.
- The `X-Lab-VHost` header and `DEFAULT`, `ALPHA`, `BETA` bodies distinguish each server without needing a backend.
- The lab port binds only to loopback, so curl commands must run on the same host or in an environment able to reach that loopback.

Validate and apply:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

If Nginx does not run under systemd, use `sudo nginx -s reload` when the instance is running. If `nginx -t` reports duplicate `default_server` or `bind() failed`, inspect existing `listen` directives on that IP/port, then pick another lab port. Never reload invalid configs.

## 4. First step: sending a request by IP

```bash
curl --noproxy '*' -i http://127.0.0.1:8080/
```

Typical result (auxiliary headers may vary):

```http
HTTP/1.1 200 OK
Server: nginx
Content-Type: text/plain
X-Lab-VHost: default

DEFAULT
```

Curl builds the Host header from the URL. Since the URL is `http://127.0.0.1:8080/`, the HTTP/1.1 Host is `127.0.0.1:8080`, matching neither declared hostname. The request enters the default server.

Inspect the actual request:

```bash
curl --noproxy '*' --http1.1 -v http://127.0.0.1:8080/
```

Look for lines similar to:

```text
*   Trying 127.0.0.1:8080...
> GET / HTTP/1.1
> Host: 127.0.0.1:8080
< X-Lab-VHost: default
```

Do not conclude the right virtual host was picked merely from a `200` status code. Multiple different servers can return `200`. Use a distinctive header or response body to confirm.

## 5. Method 1: forcing HTTP Host with `-H`

Keep the connection IP fixed while changing HTTP Host:

```bash
curl --noproxy '*' -i \
  -H 'Host: alpha.lab.test' \
  http://127.0.0.1:8080/
```

Expected indicators:

```text
HTTP/1.1 200 OK
X-Lab-VHost: alpha

ALPHA
```

Test the second name:

```bash
curl --noproxy '*' -i \
  -H 'Host: beta.lab.test' \
  http://127.0.0.1:8080/
```

This time you should receive `X-Lab-VHost: beta` and `BETA`.

In both commands, the client still opens TCP to `127.0.0.1:8080`; the only server-selection difference is the Host header. Thus, the test isolates `server_name` routing behavior in HTTP.

### 5.1. Testing a nonexistent hostname

```bash
curl --noproxy '*' -i \
  -H 'Host: unknown.lab.test' \
  http://127.0.0.1:8080/
```

Expect `DEFAULT` and `X-Lab-VHost: default` since no `server_name` matches.

On production systems, the default server may intentionally return 404, 421, or close the connection instead of serving a page. What matters is verifying **the defined behavior**, not assuming every unknown hostname returns 200.

### 5.2. Host with port

```bash
curl --noproxy '*' -i \
  -H 'Host: alpha.lab.test:8080' \
  http://127.0.0.1:8080/
```

Valid HTTP/1.1 Hosts can include a port. When matching `server_name`, Nginx strips/handles the hostname portion properly; `alpha.lab.test:8080` still routes to the alpha server.

### 5.3. Important limitation

`-H 'Host: alpha.lab.test'` sets only an HTTP header. It does not make DNS resolve alpha to a new IP and **does not alter TLS SNI**. For HTTPS, changing Host alone is usually insufficient to test certificates and server selection during the TLS handshake.

## 6. Method 2: forcing resolution with `--resolve`

### 6.1. Syntax and effect

```text
curl --resolve 'HOST:PORT:ADDRESS' 'SCHEME://HOST:PORT/PATH'
```

`--resolve` overrides hostname/port resolution to the specified IP **within the current curl invocation**. It does not edit `/etc/hosts`, change public DNS, or affect other applications.

Run for alpha:

```bash
curl --noproxy '*' -i \
  --resolve 'alpha.lab.test:8080:127.0.0.1' \
  http://alpha.lab.test:8080/
```

It still connects to `127.0.0.1:8080`, yet the URL hostname is `alpha.lab.test`, so curl sends the matching Host automatically. Expected output is `ALPHA`.

Test beta:

```bash
curl --noproxy '*' -i \
  --resolve 'beta.lab.test:8080:127.0.0.1' \
  http://beta.lab.test:8080/
```

Expected output is `BETA`.

### 6.2. Verifying the actual IP with verbose mode

```bash
curl --noproxy '*' --http1.1 -v \
  --resolve 'alpha.lab.test:8080:127.0.0.1' \
  http://alpha.lab.test:8080/
```

In the output, cross-check three items: which IP the connection tried, which Host was sent, and which server replied.

```text
* Added alpha.lab.test:8080:127.0.0.1 to DNS cache
*   Trying 127.0.0.1:8080...
> GET / HTTP/1.1
> Host: alpha.lab.test:8080
< X-Lab-VHost: alpha

ALPHA
```

Exact log lines and order vary by curl version. If logs show requests going through an external proxy, pass `--noproxy '*'` as shown to connect directly.

### 6.3. Exact hostname and port match

`--resolve 'alpha.lab.test:8080:127.0.0.1'` applies only to connections to **alpha.lab.test:8080**. It does not apply to `beta.lab.test:8080` or `alpha.lab.test:443`.

An example testing a staging Nginx at IP `203.0.113.10` and default HTTPS port 443:

```bash
curl --noproxy '*' -i \
  --resolve 'alpha.lab.test:443:203.0.113.10' \
  https://alpha.lab.test/
```

`203.0.113.10` is an illustrative documentation address, not an active server. In real use, replace with the test IP and ensure a valid certificate.

### 6.4. Quick comparison

| Case | TCP IP | HTTP Host | HTTPS SNI |
| --- | --- | --- | --- |
| IP-based URL | IP in URL | IP (and port if non-default) | Not hostname alpha |
| IP URL + `-H 'Host: alpha.lab.test'` | IP in URL | Forced alpha | Still follows IP URL |
| Alpha URL + `--resolve alpha:port:IP` | Specified IP | Follows URL hostname alpha | Alpha, when using HTTPS |

**Takeaway from tests:** `-H` is handy for isolating HTTP Host routing; `--resolve` keeps the URL and hostname fields consistent, especially useful when testing HTTPS before updating DNS.

## 7. HTTPS: why do Host and SNI differ?

### 7.1. TLS handshake occurs before HTTP

Consider the command:

```bash
curl --noproxy '*' -H 'Host: alpha.lab.test' \
  https://127.0.0.1:8443/
```

The URL still uses an IP. Before sending the Host header, curl must complete the TLS handshake and validate the certificate against the address in the URL. A certificate containing only hostname `alpha.lab.test` usually fails validation for an IP URL; `-H` does not add alpha as SNI.

A better testing approach:

```bash
curl --noproxy '*' \
  --resolve 'alpha.lab.test:8443:127.0.0.1' \
  https://alpha.lab.test:8443/
```

Here the target IP is pinned to loopback, yet HTTP Host, TLS SNI, and the name checked on the certificate all use `alpha.lab.test`.

### 7.2. TLS lab with a self-signed certificate (optional)

To run a demo independent of public CAs, generate a short-lived self-signed cert with SANs for both lab names. The command uses OpenSSL with `-addext` support:

```bash
sudo install -d -m 0755 /etc/nginx/lab-certs
sudo openssl req -x509 -nodes -newkey rsa:2048 \
  -sha256 -days 7 \
  -keyout /etc/nginx/lab-certs/lab.key \
  -out /etc/nginx/lab-certs/lab.crt \
  -subj '/CN=alpha.lab.test' \
  -addext 'subjectAltName=DNS:alpha.lab.test,DNS:beta.lab.test'
sudo chmod 600 /etc/nginx/lab-certs/lab.key
```

The private key is for lab use only and must be protected. Never commit `lab.key` into source repositories or share it with clients.

Add the HTTPS servers below to the `http` context alongside the three port-8080 servers:

```nginx
server {
    listen 127.0.0.1:8443 ssl default_server;
    server_name _;
    ssl_certificate     /etc/nginx/lab-certs/lab.crt;
    ssl_certificate_key /etc/nginx/lab-certs/lab.key;
    default_type text/plain;
    add_header X-Lab-VHost tls-default always;
    return 421 "TLS_DEFAULT\n";
}

server {
    listen 127.0.0.1:8443 ssl;
    server_name alpha.lab.test;
    ssl_certificate     /etc/nginx/lab-certs/lab.crt;
    ssl_certificate_key /etc/nginx/lab-certs/lab.key;
    default_type text/plain;
    add_header X-Lab-VHost alpha-https always;
    return 200 "ALPHA HTTPS\n";
}

server {
    listen 127.0.0.1:8443 ssl;
    server_name beta.lab.test;
    ssl_certificate     /etc/nginx/lab-certs/lab.crt;
    ssl_certificate_key /etc/nginx/lab-certs/lab.key;
    default_type text/plain;
    add_header X-Lab-VHost beta-https always;
    return 200 "BETA HTTPS\n";
}
```

Validate then reload Nginx:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

Test connecting while **still verifying the certificate**, by trusting only the lab's self-signed cert for that request:

```bash
curl --noproxy '*' -i \
  --resolve 'alpha.lab.test:8443:127.0.0.1' \
  --cacert /etc/nginx/lab-certs/lab.crt \
  https://alpha.lab.test:8443/
```

Expect `X-Lab-VHost: alpha-https` and `ALPHA HTTPS`. Test beta similarly:

```bash
curl --noproxy '*' -i \
  --resolve 'beta.lab.test:8443:127.0.0.1' \
  --cacert /etc/nginx/lab-certs/lab.crt \
  https://beta.lab.test:8443/
```

Expect `X-Lab-VHost: beta-https` and `BETA HTTPS`. The public certificate file must be present on the machine running curl, without copying the private key to clients.

`--resolve` picks the IP; `--cacert` sets the certificate trust anchor for the request. These are two distinct functions. `-k` / `--insecure` can assist temporary diagnostics, yet **skips certificate verification** and must not be treated as proof HTTPS is configured properly.

### 7.3. When SNI and Host are inconsistent

You can intentionally connect via `https://alpha.lab.test:8443/`, using `--resolve` to loopback, while passing `-H 'Host: beta.lab.test'`. Here SNI follows the URL hostname (alpha), while Host/authority states beta.

Exact behavior depends on Nginx version, SSL config, and HTTP server selection: it may hit another server or be rejected (e.g., status 421). **Do not deduce general rules solely from mismatched SNI/Host tests.** For normal functional testing, keep URL hostname, SNI, and Host consistent.

### 7.4. HTTP/2 and `:authority`

With HTTP/2, the destination name is usually represented via the `:authority` pseudo-header. If you need a trace with easily readable HTTP/1.1 headers, use:

```bash
curl --http1.1 --noproxy '*' -v \
  --resolve 'alpha.lab.test:8443:127.0.0.1' \
  --cacert /etc/nginx/lab-certs/lab.crt \
  https://alpha.lab.test:8443/
```

The lab TLS config above does not force HTTP/2 enabled; `--http1.1` simply keeps illustrative output consistent.

## 8. Handling redirects, proxies, or IPv6

### 8.1. Redirecting across ports

Suppose an HTTP server returns:

```http
HTTP/1.1 301 Moved Permanently
Location: https://alpha.lab.test/
```

If using `curl -L` to follow the redirect to HTTPS, you must provide a mapping for **port 443**. A port 80 mapping does not automatically apply to port 443:

```bash
curl --noproxy '*' -L -i \
  --resolve 'alpha.lab.test:80:203.0.113.10' \
  --resolve 'alpha.lab.test:443:203.0.113.10' \
  http://alpha.lab.test/
```

The IP here is only an example. Replace with the real IP and use a valid HTTPS certificate. When testing labs on ports 8080/8443, configure the matching redirect and map port 8443 accurately.

### 8.2. Environment proxies

A machine may have `HTTP_PROXY`, `HTTPS_PROXY`, or `ALL_PROXY` set. When curl uses a proxy, DNS/connections can happen on the proxy rather than the test host. Use `--noproxy '*'` to force direct connections in labs and inspect `curl -v` to confirm the final IP.

### 8.3. IPv6

If Nginx has `listen [::1]:8080`, curl can force the hostname to IPv6 loopback:

```bash
curl --noproxy '*' -i \
  --resolve 'alpha.lab.test:8080:[::1]' \
  http://alpha.lab.test:8080/
```

This command works only when Nginx actually listens on IPv6 loopback at that port. Do not pass an IPv6 mapping expecting it to hit `listen 127.0.0.1:8080`, since that is a separate IPv4 socket.

## 9. Systematically diagnosing wrong virtual hosts

| Symptom | Common cause | Check |
| --- | --- | --- |
| HTTP 200 yet returns `DEFAULT` | Unmatched Host; request enters default server | Check Host in `curl -v`, cross-check `server_name` and `listen` |
| `Could not resolve host` | URL hostname lacks DNS; `--resolve` syntax wrong hostname/port | Check `HOST:PORT:IP` syntax and URL |
| `Connection refused` | No process listening on IP:port | `sudo ss -lntp`, `systemctl status nginx` |
| Timeout | Unroutable, firewall blocks, or service unresponsive | Check `Trying IP:port`, test from same host, check network |
| HTTPS hostname mismatch error | SAN mismatches URL hostname | Check URL, SNI, cert SAN; use proper `--cacert` |
| `-H Host` yet HTTPS returns different cert | Host does not change TLS hostname | Use hostname URL + `--resolve` |
| Running `-L` switches to another IP | Redirect changed host/port; mapping no longer matches | Inspect `Location` header; add `--resolve` for new host/port |
| `403` / `404` on right server | `location` config, file permissions, or backend | Confirm vhost marker first, then check URI and error log |
| Duplicate server or default server | Two servers declare duplicate IP/port, name, or `default_server` | `nginx -t` and `nginx -T` |
| Unexpected result with HTTP/2 | Host representation changes to `:authority` | Use `--http1.1 -v` to isolate HTTP/1.1 |

### 9.1. Inspecting logs to identify the selected server

Define a format in `http` context:

```nginx
log_format vhost_lab
    '$remote_addr host=$host http_host="$http_host" '
    'server="$server_name" request="$request" status=$status';
```

Then apply in one or more `server` blocks:

```nginx
access_log /var/log/nginx/vhost-lab-access.log vhost_lab;
```

Variables to distinguish:

- `$http_host`: Host header value received if sent by client.
- `$host`: host name determined by Nginx from request line, Host, or fallback server name.
- `$server_name`: server name handling the request.

Values need not be identical, especially for IP requests, Hosts with ports, or requests omitting Host. Behind a proxy/CDN, `$remote_addr` can be the proxy's IP; do not use it to infer hostnames.

Diagnostic commands on the server:

```bash
sudo nginx -t
sudo nginx -T
sudo ss -lntp
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/access.log
```

Log paths depend on packaging. `nginx -T` output may contain sensitive config data, so review before sharing.

**Isolation order:** connection IP → port → TLS/SNI (if applicable) → HTTP Host/authority → `server_name` → `location` → backend. Following this order separates virtual host issues from downstream app bugs.

## 10. Test matrix and practice exercise

After applying the Section 3 HTTP config, run the test table:

| ID | Request | Expected vhost |
| --- | --- | --- |
| T1 | `curl -i http://127.0.0.1:8080/` | default |
| T2 | `curl -i -H 'Host: alpha.lab.test' http://127.0.0.1:8080/` | alpha |
| T3 | `curl -i -H 'Host: beta.lab.test' http://127.0.0.1:8080/` | beta |
| T4 | `curl -i -H 'Host: unknown.lab.test' http://127.0.0.1:8080/` | default |
| T5 | `curl -i --resolve 'alpha.lab.test:8080:127.0.0.1' http://alpha.lab.test:8080/` | alpha |
| T6 | `curl -i --resolve 'beta.lab.test:8080:127.0.0.1' http://beta.lab.test:8080/` | beta |

`--noproxy '*'` is omitted from the table for brevity; add it when proxies are present in the environment.

Command to collect connection metadata:

```bash
curl --noproxy '*' -sS -o /dev/null \
  -w 'status=%{http_code} ip=%{remote_ip} url=%{url_effective}\n' \
  --resolve 'alpha.lab.test:8080:127.0.0.1' \
  http://alpha.lab.test:8080/
```

Inspect the `X-Lab-VHost` header or body as well to confirm the exact server.

Try four more scenarios:

1. **Wrong hostname:** use `-H Host` with an undeclared name and explain the fallback path to the default server.
2. **Wrong port:** set `--resolve` for port 8081 while keeping URL at 8080; explain why the mapping does not apply, then fix it to 8080.
3. **HTTPS:** if you built the TLS lab, verify alpha and beta using `--resolve` + `--cacert`. Compare against IP URL + `-H Host` and explain the difference at the TLS step.
4. **Diagnosis:** intentionally declare a `server_name` different from the tested hostname, run `nginx -t`, send a request, and inspect the result. Restore the right config afterward.

**Completion criteria:** valid configuration file; actual request outputs for all T1–T6; explanation of why two hostnames sharing an IP enter two servers; proof of exact TCP IP and Host; never using `-k` as proof of valid certificates; ability to outline verification steps when requests hit the wrong server.

## 11. References

- [curl manual – --resolve](https://curl.se/docs/manpage.html#--resolve): override DNS per hostname/port.
- [curl manual – --header](https://curl.se/docs/manpage.html#-H): set/replace HTTP headers.
- [NGINX – How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html): server selection order and host name handling.
- [NGINX – Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html): TLS, SNI, and certificates.
