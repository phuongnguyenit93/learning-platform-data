# Creating Multiple Virtual Hosts and Verifying the Default Server

## 1. Lab Objectives

In the **Hands-on Lab** chapter of the **NETWORK_PROXY_NGINX** module, learners practice configuring Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS. The module scope also extends to caching, WebSockets, gRPC, access control, rate limiting, logging, and pre-backend troubleshooting.

A single Nginx instance can serve multiple websites or APIs on the same IP address and port. Each website is configured in a `server` block. Nginx selects the appropriate block based on the listener receiving the connection and the request's host name.

This lab creates three virtual hosts:

- `alpha.lab.test`: first static website.
- `beta.lab.test`: second static website.
- Default virtual host: catches requests whose Host does not match any declared names.

You will test valid Hosts, unknown Hosts, requests accessing by IP address, and requests without a Host. The lab runs on loopback and uses `curl --resolve` to simulate DNS without modifying system DNS or the machine's hosts file.

After this lesson, you will be able to:

1. Explain how Nginx selects a virtual server by address, port, and Host.
2. Create multiple `server` blocks sharing one listener.
3. Declare multiple domain names in `server_name`.
4. Designate a default server using the `default_server` parameter on `listen`.
5. Distinguish `default_server` from the dummy name `_`.
6. Verify exact, wildcard, and regex precedence order in `server_name`.
7. Use `curl --resolve` and Host headers to verify routing.
8. Read access logs to identify which virtual host served a request.
9. Distinguish HTTP Host from SNI in TLS.
10. Design a safe default vhost to handle unrecognized Hosts.

## 2. How Do Virtual Hosts Work?

### 2.1. Multiple Domains Can Share One IP and Port

DNS can map multiple hostnames to the same IP address:

```text
alpha.lab.test  ----+
                    |
beta.lab.test   ----+----> 192.0.2.50:80 (Nginx)
                    |
api.lab.test    ----+
```

The initial TCP connection provides the destination address and port. With HTTP/1.1, the `Host` header tells Nginx which website the client wants to access. With HTTP/2, the authority information is passed via the `:authority` pseudo-header.

Two requests can arrive at the same IP and port yet be routed to two different server blocks:

```http
GET / HTTP/1.1
Host: alpha.lab.test
```

```http
GET / HTTP/1.1
Host: beta.lab.test
```

Nginx can serve both requests from two different root directories despite sharing the same IP and port.

### 2.2. server Block and Listen Socket

Each virtual host is declared with a `server` block inside the `http` context:

```nginx
http {
    server {
        listen 80;
        server_name alpha.lab.test;
        root /var/www/alpha;
    }

    server {
        listen 80;
        server_name beta.lab.test;
        root /var/www/beta;
    }
}
```

Both servers listen on port 80. Nginx distinguishes them by the request's host name.

`listen` specifies the address and port the server block participates on. Server blocks with the same address and port typically share a listener; Nginx selects the virtual server within that group.

### 2.3. Virtual Server Selection Sequence

The process can be understood in the following steps:

1. The client connects to Nginx's IP address and port.
2. Nginx identifies the group of server blocks attached to the corresponding listener.
3. If using TLS, Nginx can use SNI in the TLS ClientHello to select TLS settings and a certificate before an HTTP request arrives.
4. When reading the HTTP request, Nginx matches Host or authority against the names in `server_name`.
5. If a name matches, Nginx processes the request using the corresponding server block.
6. If no name matches, Nginx uses the default server for that listener.

The default server is a listener's fallback option. It is not a website chosen by matching a special hostname.

### 2.4. default_server Is an Attribute of listen

Example:

```nginx
server {
    listen 80 default_server;
    server_name _;
    return 404;
}

server {
    listen 80;
    server_name alpha.lab.test;
    root /var/www/alpha;
}
```

The `default_server` parameter marks the default server block for that address and port. Requests with an unmatched Host enter this server.

If `default_server` is not declared, the first server block read by Nginx for that listener becomes the default. Relying on include file order to determine the default can cause bugs as configurations grow; declare it explicitly.

The default server is determined per address and port. An IPv4 port 80 listener and an IPv6 port 80 listener may each need a corresponding default server:

```nginx
listen 80 default_server;
listen [::]:80 default_server;
```

If IPv4 and IPv6 are configured in different server blocks, verify the default for each listener. The lab in this lesson uses only IPv4 loopback for easy reproducibility.

### 2.5. server_name _ Is Not a Wildcard

The name `_` is commonly used as an easily recognizable dummy name in a default server:

```nginx
server {
    listen 80 default_server;
    server_name _;
}
```

`_` does not mean "match every hostname". Becoming the default server block comes from `default_server` on `listen`. You can put a different name in the default block and it remains the default server.

Do not use `server_name *;` to create a catch-all. To handle unmatched hostnames, configure a default server for the listener.

## 3. server_name Matching Rules

When a listener has multiple server blocks, Nginx searches for the host name in order of priority. These rules are useful when a domain has multiple subdomains.

### 3.1. Exact Name

Exact names have the highest priority:

```nginx
server {
    listen 80;
    server_name app.example.test;
}
```

Requests with Host `app.example.test` match this name. Multiple names can be declared in a single server:

```nginx
server {
    listen 80;
    server_name example.test www.example.test shop.example.test;
}
```

Names are separated by spaces.

### 3.2. Leading Wildcard

Wildcards of the form `*.example.test` match corresponding subdomains:

```nginx
server {
    listen 80;
    server_name *.example.test;
}
```

The longest wildcard takes precedence within the group of wildcards starting with `*.`. Exact names still take precedence over wildcards. For example, if both `api.example.test` and `*.example.test` exist, a request to `api.example.test` selects the server with the exact name.

### 3.3. Trailing Wildcard

Nginx also supports trailing wildcards, for example:

```nginx
server {
    listen 80;
    server_name mail.*;
}
```

Within the group of wildcards ending in `.*`, the name with the longest fixed part takes precedence.

### 3.4. Regular Expressions

Server names can use regular expressions, prefixed by `~`:

```nginx
server {
    listen 80;
    server_name ~^user[0-9]+\.lab\.test$;
}
```

You can use `~*` for case-insensitive matching. Nginx evaluates regexes in the order they appear in the configuration and uses the first regex that matches. Regexes can carry evaluation overhead and make configurations harder to read; prefer exact or wildcard names if they meet your needs.

### 3.5. General Priority Order

| Priority | Name Type | Example |
| --- | --- | --- |
| 1 | Exact name | `api.example.test` |
| 2 | Longest wildcard starting with `*.` | `*.service.example.test` |
| 3 | Longest wildcard ending with `.*` | `mail.*` |
| 4 | First matching regex | `~^user[0-9]+\.lab\.test$` |
| Last | Listener's default server | No name matched |

Simply declaring a hostname in `server_name` does not mean Nginx will choose that server ahead of all others. Check the pattern type and priority order.

## 4. Preparing the Website Structure

The lab uses a dedicated directory in `/tmp` to avoid affecting any running websites:

```bash
mkdir -p /tmp/nginx-vhost-lab/site-alpha
mkdir -p /tmp/nginx-vhost-lab/site-beta
mkdir -p /tmp/nginx-vhost-lab/site-default
mkdir -p /tmp/nginx-vhost-lab/logs
```

Create distinct content to identify which server block was selected:

```bash
printf '%s\n' 'SITE ALPHA - alpha.lab.test' \
  > /tmp/nginx-vhost-lab/site-alpha/index.html

printf '%s\n' 'SITE BETA - beta.lab.test' \
  > /tmp/nginx-vhost-lab/site-beta/index.html

printf '%s\n' 'DEFAULT VHOST - unmatched host' \
  > /tmp/nginx-vhost-lab/site-default/index.html
```

Verify the files:

```bash
find /tmp/nginx-vhost-lab -maxdepth 2 -type f -print
```

The output should list three `index.html` files across the three site directories.

## 5. Configuring Three Virtual Hosts

### 5.1. Create the Lab Configuration File

Create `/tmp/nginx-vhost-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-vhost-lab/nginx.pid;
error_log /tmp/nginx-vhost-lab/logs/error.log info;

events {
    worker_connections 128;
}

http {
    default_type  text/html;

    log_format vhost_lab escape=json
        '{"time":"$time_iso8601",'
        '"client":"$remote_addr",'
        '"http_host":"$http_host",'
        '"host":"$host",'
        '"selected_server":"$server_name",'
        '"server_addr":"$server_addr",'
        '"server_port":"$server_port",'
        '"status":$status,'
        '"uri":"$uri"}';

    access_log /tmp/nginx-vhost-lab/logs/access.json vhost_lab;

    # Default virtual host for listener 127.0.0.1:18080.
    server {
        listen 127.0.0.1:18080 default_server;
        server_name _;

        root /tmp/nginx-vhost-lab/site-default;
        index index.html;

        location / {
            try_files $uri $uri/ =404;
        }
    }

    # First website.
    server {
        listen 127.0.0.1:18080;
        server_name alpha.lab.test www.alpha.lab.test;

        root /tmp/nginx-vhost-lab/site-alpha;
        index index.html;

        location / {
            try_files $uri $uri/ =404;
        }
    }

    # Second website.
    server {
        listen 127.0.0.1:18080;
        server_name beta.lab.test www.beta.lab.test;

        root /tmp/nginx-vhost-lab/site-beta;
        index index.html;

        location / {
            try_files $uri $uri/ =404;
        }
    }
}
```

Since the lab only serves HTML files, `default_type text/html` is set so it does not depend on the package's `mime.types` file location. When extending the lab to serve CSS, JavaScript, or images, add a MIME map using a valid system include path.

### 5.2. Why Is the Default Server Placed First?

In the lab, the default server is placed first for readability. However, Nginx selects it because of `default_server` in the `listen` directive, not just because it appears first in the file.

You can move the default block to the end of the file and preserve the same behavior as long as the `default_server` parameter remains unchanged. Placing the default block at the top often helps operators locate the fallback policy faster.

### 5.3. Validate Configuration

Run:

```bash
nginx -t -c /tmp/nginx-vhost-lab/nginx.conf
```

If successful, Nginx will confirm the syntax and configuration check succeeded.

If errors occur:

- Check trailing semicolons on directives.
- Check root and log file paths.
- Check if another process is using listener port 18080.
- If a MIME map was added, check the `mime.types` include path.
- Check whether Nginx has permission to read site directories and write logs.

Inspect the configuration after includes:

```bash
nginx -T -c /tmp/nginx-vhost-lab/nginx.conf
```

This command may display internal paths and configuration details. Share output only after reviewing for sensitive data.

### 5.4. Start the Lab Nginx Instance

```bash
nginx -c /tmp/nginx-vhost-lab/nginx.conf
```

Verify the listener:

```bash
ss -ltnp | grep 18080
```

If there is no listener, inspect the error log:

```bash
tail -n 50 /tmp/nginx-vhost-lab/logs/error.log
```

The lab uses a dedicated PID file, so signal commands must reference the same lab configuration file.

## 6. Verifying Virtual Hosts with curl

### 6.1. Access alpha.lab.test

`curl --resolve` maps the hostname to an IP only for that curl invocation, without modifying system DNS:

```bash
curl -i --resolve alpha.lab.test:18080:127.0.0.1 \
  http://alpha.lab.test:18080/
```

Expected output:

```text
HTTP/1.1 200 OK

SITE ALPHA - alpha.lab.test
```

Nginx selects the server with `server_name alpha.lab.test` and serves the file from `site-alpha`.

### 6.2. Access beta.lab.test

```bash
curl -i --resolve beta.lab.test:18080:127.0.0.1 \
  http://beta.lab.test:18080/
```

Expected output:

```text
HTTP/1.1 200 OK

SITE BETA - beta.lab.test
```

Nginx selects the second server and serves the file from `site-beta`.

### 6.3. Access by IP Address

```bash
curl -i http://127.0.0.1:18080/
```

The Host generated by curl is the IP address 127.0.0.1. Because this name matches neither alpha nor beta, Nginx uses the default server.

Expected output:

```text
HTTP/1.1 200 OK

DEFAULT VHOST - unmatched host
```

### 6.4. Send an Undeclared Hostname

```bash
curl -i -H 'Host: unknown.lab.test' \
  http://127.0.0.1:18080/
```

The response must still come from the default server:

```text
HTTP/1.1 200 OK

DEFAULT VHOST - unmatched host
```

This is a key test to verify fallback behavior. Requests with undeclared hostnames must not automatically land on the alpha or beta websites.

### 6.5. Access a Secondary Hostname

```bash
curl -i --resolve www.alpha.lab.test:18080:127.0.0.1 \
  http://www.alpha.lab.test:18080/
```

Nginx must select site alpha because both hostnames are declared in the same `server_name`.

### 6.6. Test a Request Without a Host

HTTP/1.0 does not require a Host header. You can send a raw request using `nc`:

```bash
printf 'GET / HTTP/1.0\r\n\r\n' | nc -v 127.0.0.1 18080
```

Nginx uses the listener's default server when no matching hostname exists. If your environment lacks `nc`, use another HTTP tool that allows sending HTTP/1.0 requests without a Host.

### 6.7. Try a Port Without a Listener

```bash
curl -i --max-time 2 http://127.0.0.1:18081/
```

This request cannot be handled by port 18080's default server because it connects to a different port. Typically, the client receives a connection refused or timeout error.

Distinguish the two cases:

- Unknown Host on a port with a listener: Nginx selects the default server.
- Port without a listener: the TCP connection never reaches any Nginx server block.

## 7. Reading Access Logs to See Which Server Handled a Request

The lab logs the following fields:

| Variable | Meaning |
| --- | --- |
| `$http_host` | Host value sent by the client, usually retaining the port if present |
| `$host` | Normalized host used by Nginx, with fallbacks from request/server |
| `$server_name` | Configured server name of the block handling the request |
| `$server_addr` | Local address receiving the request |
| `$server_port` | Local port receiving the request |
| `$status` | Final HTTP status |
| `$uri` | Current URI, excluding the query string |

View the log:

```bash
tail -n 30 /tmp/nginx-vhost-lab/logs/access.json
```

When sending requests to alpha, `selected_server` reflects the alpha server block. For an unknown Host, this field must reflect the default server.

When multiple hostnames reside in one server block, `$server_name` may show the server's configured primary name rather than the exact Host string sent by the client. Use `$host` and `$http_host` to see the requested hostname, and use `$server_name` to identify the selected configuration.

Do not log full request URIs with query strings if queries could contain tokens or sensitive data. The lab uses `$uri` to avoid logging query strings.

## 8. Testing server_name Priority Order

You can extend the lab with a wildcard server:

```nginx
server {
    listen 127.0.0.1:18080;
    server_name *.lab.test;

    root /tmp/nginx-vhost-lab/site-wildcard;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Create an index file for the wildcard site, then test hostname `gamma.lab.test`. Requests to gamma will match the wildcard, while alpha and beta continue matching their exact names.

If you add an exact server for `gamma.lab.test`, the exact name wins over the wildcard. When using regexes, place more specific regexes before more general ones because Nginx uses the first matching regex. Avoid multiple overlapping regexes if exact or wildcard names suffice.

## 9. Default Virtual Host in Production

### 9.1. Avoid Serving the Wrong Website on an Unknown Host

A default vhost can simply return 404:

```nginx
server {
    listen 80 default_server;
    listen [::]:80 default_server;

    server_name _;
    return 404;
}
```

Or close the connection immediately using Nginx's proprietary code:

```nginx
server {
    listen 80 default_server;
    listen [::]:80 default_server;

    server_name _;
    return 444;
}
```

`444` is not a standard HTTP status; Nginx closes the connection without sending a normal HTTP response. Clients may display a connection error instead of a 444 page.

Use 404 if you want clients to receive an explicit HTTP response. Use 444 if policy requires dropping invalid Host requests and you have accounted for monitoring/client impact.

### 9.2. Do Not Point the Default Vhost at Sensitive Content

Never use a directory containing source code, backup files, configuration files, or internal data as the default vhost root. If the default server's only job is to reject unknown hostnames, do not declare a website root at all.

Do not let the default vhost accidentally point to the first production site. When adding new domains, re-check the default server so an incorrect Host does not expose unintended content.

### 9.3. Check Both IPv4 and IPv6

If Nginx listens on both IPv4 and IPv6, verify the default for both listeners:

```nginx
server {
    listen 80 default_server;
    listen [::]:80 default_server;
    server_name _;
    return 404;
}
```

If other server blocks bind to specific addresses/ports instead of wildcards, check each actual listener. The default server is not a global setting applying to every address and port.

### 9.4. TLS, SNI, and HTTP Host

With HTTPS, configuration selection occurs at two points:

- SNI in the TLS ClientHello tells Nginx the server name before sending the certificate.
- HTTP Host or HTTP/2 `:authority` is read after the TLS handshake completes and selects the virtual server handling the request.

If a client sends SNI for alpha but Host for beta, the certificate was already selected during the TLS handshake based on SNI before Nginx read Host. The HTTP request may then be routed according to Host. Therefore, DNS, SNI, certificates, and Host configurations must be consistent.

Starting with Nginx 1.19.4, a default TLS server can reject handshakes lacking a matching server name:

```nginx
server {
    listen 443 ssl default_server;
    listen [::]:443 ssl default_server;

    server_name _;
    ssl_reject_handshake on;
}
```

This directive rejects the TLS handshake right at the default server. On older Nginx versions, configure a valid default certificate and decide the post-handshake response, such as 404 or 444.

### 9.5. Do Not Use Arbitrary Host Values for Redirects or Backend URLs

Host is request input. Do not reflect an unvalidated Host into redirects, absolute URLs, or headers sent to backends if the application expects a fixed hostname.

You can use a statically defined server name when the backend expects an internal host:

```nginx
location / {
    proxy_pass http://app_backend;
    proxy_set_header Host app.internal;
}
```

If the backend needs the public hostname, accept only names on an allowlist and design clear rules for each virtual host.

## 10. Common Errors When Creating Multiple Virtual Hosts

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Every domain displays the same site | Host mismatch or misconfigured server_name | Check request Host and nginx -T |
| Unknown Host reaches website alpha | Alpha is the default server or no explicit default is declared | Check listen default_server |
| server_name _ fails to catch unknown Hosts | Assuming _ is a wildcard | Put default_server on listen |
| Nginx reports duplicate default server | More than one default_server for the same listener | Keep only one default per address:port |
| Domain works over IPv4 but fails over IPv6 | IPv6 default/listen not configured accordingly | Check listen [::]:port |
| Browser reports wrong certificate | SNI mismatches certificate or default TLS server selected | Check DNS, SNI, and certificate |
| Requests hit the wrong server after adding wildcard | Unexpected server_name priority order | Check exact, wildcard, and regex |
| Unknown Host returns connection refused | Client called wrong port or listener not running | Check ss -ltnp |
| nginx -t succeeds but site returns 404 | Wrong root or index file, try_files not finding file | Check root, file permissions, and logs |
| File edits take no effect | Editing an un-included file or forgot to reload | Check nginx -T and reload |
| Access log makes identifying vhost hard | Logging only status/URI without Host/server_name | Add host, selected_server, and server_port to log |
| Host with port causes mismatch | Confusing server_name with raw Host header | Use hostname without port in server_name |

## 11. Testing Workflow When Adding a New Domain

1. Identify the domain, IP, and port clients will connect to.
2. Confirm DNS A/AAAA records point to the correct Nginx address.
3. Create the root directory and read permissions for workers.
4. Create the server block with exact server_name.
5. Confirm the server block uses the right listen address/port.
6. Verify the default server for that listener.
7. Check whether wildcard/regex names might conflict.
8. For HTTPS, verify SNI, certificate, and Host.
9. Run nginx -t.
10. Read nginx -T to confirm the file is included.
11. Reload Nginx per operational procedures.
12. Test valid hostnames with curl --resolve.
13. Test unknown Hosts and IP-address Hosts.
14. Test both IPv4 and IPv6 if both are enabled.
15. Inspect access logs to confirm the selected server.
16. Verify the default vhost does not serve unintended content.

## 12. Extension Lab: Default Server Rejecting Unrecognized Hosts

After finishing the basic lab, replace the default block content:

```nginx
server {
    listen 127.0.0.1:18080 default_server;
    server_name _;

    access_log /tmp/nginx-vhost-lab/logs/default-reject.json vhost_lab;

    return 404;
}
```

Validate and reload:

```bash
nginx -t -c /tmp/nginx-vhost-lab/nginx.conf
nginx -c /tmp/nginx-vhost-lab/nginx.conf -s reload
```

Send a valid request:

```bash
curl -i --resolve alpha.lab.test:18080:127.0.0.1 \
  http://alpha.lab.test:18080/
```

The request must continue receiving site alpha. Send an unknown Host:

```bash
curl -i -H 'Host: attacker.invalid' \
  http://127.0.0.1:18080/
```

The request must receive 404 from the default server. Inspect the logs to verify the unknown Host went to the default vhost.

If you want to use 444, replace `return 404;` with `return 444;` and observe how the client reports the closed connection. Do not expect curl to print an HTTP response with status 444.

## 13. Stopping and Cleaning Up the Lab

Stop Nginx with a graceful quit:

```bash
nginx -c /tmp/nginx-vhost-lab/nginx.conf -s quit
```

Verify the PID file was removed and listener 18080 is gone:

```bash
test ! -f /tmp/nginx-vhost-lab/nginx.pid
ss -ltnp | grep 18080
```

If lab processes remain, check the PID and error log before stopping manually. Delete the lab directory only after confirming no processes are using it:

```bash
rm -rf /tmp/nginx-vhost-lab
```

This delete command targets only the temporary directory created for this lab. Verify the path before running.

## 14. Self-Assessment Exercises

### Exercise A — Two Domains on the Same IP

Two domains alpha and beta point to the same IP on port 80. Nginx has two server blocks with different server_names. Why can Nginx select the right website?

**Answer:** After identifying the listener, Nginx matches the request's Host against server_name to pick the corresponding virtual server.

### Exercise B — Unmatched Host

A request to port 80 has Host unknown.example.test, matching no server_name. Which server does Nginx select?

**Answer:** The default server declared for that listener address:port. If default_server is not explicitly declared, the first server block for that listener is typically the default.

### Exercise C — Is server_name _ a Catch-All?

A configuration has server_name _; without default_server. The operator thinks all unknown Hosts will enter that block.

**Answer:** _ is just an ordinary dummy name. default_server must be declared on listen for the block to become the listener's default.

### Exercise D — Exact vs. Wildcard

Servers exist for api.example.test and *.example.test. Which server does a request to api.example.test select?

**Answer:** Exact names take precedence over wildcards.

### Exercise E — Nginx Serves Wrong Site After Adding IPv6

A domain works over IPv4, but hits the default site over IPv6.

**Answer:** Check the IPv6 listener, whether the server block has the appropriate listen [::]:80, and the default server for the IPv6 socket.

### Exercise F — Certificate Mismatch

A client connects over HTTPS with SNI alpha.example.test but sends HTTP Host beta.example.test.

**Answer:** The certificate was selected by SNI during the TLS handshake before the HTTP Host was read. Host can subsequently select the server handling the request; ensure SNI and Host stay consistent.

### Exercise G — No Listener

A client calls port 18081 while Nginx only listens on port 18080. Can port 18080's default server handle the request?

**Answer:** No. The default server only applies within the listener address:port on which Nginx is accepting connections.

## 15. Lab Completion Checklist

- [ ] Created two websites with distinct content.
- [ ] Created a dedicated default website or default response.
- [ ] Three server blocks share the lab listener.
- [ ] Each website has an exact server_name.
- [ ] Default block has default_server on listen.
- [ ] Understood that server_name _ is not a wildcard.
- [ ] Tested exact, wildcard, and regex precedence.
- [ ] nginx -t completed successfully.
- [ ] Verified included config with nginx -T.
- [ ] Host alpha returns alpha content.
- [ ] Host beta returns beta content.
- [ ] Secondary host www.alpha.lab.test returns site alpha.
- [ ] Unknown Host is handled by the default server.
- [ ] Request by IP is handled by the default server.
- [ ] Tested HTTP/1.0 request without Host if tool available.
- [ ] Distinguished unmatched Host from port without a listener.
- [ ] Access log records Host, server_name, server_addr, and status.
- [ ] Understood default server is determined per address:port.
- [ ] Reviewed IPv4 and IPv6 listeners.
- [ ] For HTTPS, distinguished SNI and HTTP Host.
- [ ] Production default vhost does not serve sensitive content.
- [ ] Stopped lab Nginx and checked listener after completion.

## 16. References

- [NGINX: How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html) — listener selection, server name, and default server sequence.
- [NGINX: Server names](https://nginx.org/en/docs/http/server_names.html) — exact, wildcard, regex, and name priority order.
- [NGINX: ngx_http_core_module — listen](https://nginx.org/en/docs/http/ngx_http_core_module.html#listen) — address, port, and default_server parameter.
- [NGINX: ngx_http_core_module — server_name](https://nginx.org/en/docs/http/ngx_http_core_module.html#server_name) — virtual server hostname configuration.
- [NGINX: ngx_http_ssl_module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html) — SNI, certificates, and ssl_reject_handshake.
- [curl: --resolve](https://curl.se/docs/manpage.html#--resolve) — mapping a hostname to an IP for a single curl call without editing DNS.

---

### Key Takeaway

Multiple virtual hosts can share a single IP and port. Nginx selects a server block by listener and then matches Host against server_name; if none match, it uses the default server for that exact listener.

default_server is a parameter of listen. server_name _ is merely a dummy name and does not automatically make a server block a catch-all. With HTTPS, SNI selects TLS/certificate configuration before HTTP Host is read. Always test valid hostnames, unknown Hosts, IP access, IPv4/IPv6, and default vhost logs before promoting a new domain to production.
