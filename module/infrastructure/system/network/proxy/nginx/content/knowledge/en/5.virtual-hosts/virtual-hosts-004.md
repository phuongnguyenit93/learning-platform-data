# Selection Order of Virtual Hosts via listen, SNI, and Host

An Nginx server can simultaneously serve multiple websites and APIs, such as **shop.example.test**, **admin.example.test**, and **api.example.test**, even when all point to a single IP address. When a request arrives, Nginx must determine **which server block (virtual host) handles it**. This decision happens across multiple stages: first the **listening address/port (listen)**, next **SNI during the TLS handshake if HTTPS is used**, and then the **host name in the HTTP request (Host or :authority)**.

This order is especially important when configuring Nginx as a web server or reverse proxy: selecting the wrong virtual host can make Nginx send requests to another backend, serve the wrong page, return an inappropriate TLS certificate, or apply caching, rate-limiting, and access-control policies with the wrong scope. This lesson belongs to the **Virtual host** chapter of the **NETWORK_PROXY_NGINX** module; after studying, you will be able to deduce which virtual host is selected, distinguish certificate selection from HTTP server block selection, and verify configurations with repeatable tests.

## 1. Overview: three decision milestones in a connection

Consider two websites sharing one Nginx instance:

~~~mermaid
sequenceDiagram
    participant C as Browser
    participant N as Nginx
    participant V as Virtual host
    participant A as Application
    C->>N: TCP connect to IP:443
    Note over N: 1. Select listen group address:443 and default_server
    C->>N: TLS ClientHello, SNI=shop.example.test
    Note over N: 2. Use SNI to select matching TLS context/certificate
    N-->>C: TLS certificate and handshake
    C->>N: GET /api/orders, Host=shop.example.test
    Note over N: 3. Use HTTP name to select request-handling server block
    N->>V: Select location /api/
    V->>A: proxy_pass to backend
    A-->>V: HTTP response
    V-->>C: HTTP response over TLS
~~~

The three milestones have distinct roles:

| Milestone | Data Nginx sees | Decides | Does not decide |
| --- | --- | --- | --- |
| **listen** | IP address and port **at Nginx's receiving end** | The group of server blocks eligible to handle the connection and the default virtual host for that group | HTTP domain name or API route |
| **TLS SNI** | Domain name the client sends in TLS ClientHello, if present | Selects the corresponding TLS context/certificate within the listen group | Which data the HTTP request is authorized to access |
| **HTTP Host / :authority** | Server name in the request, after connection/handshake has occurred | Selects the virtual host to handle the HTTP request; then selects location | Cannot retroactively alter the certificate already presented in the handshake |

These are **sequential selection stages**, not three independent settings or three values scored to pick one. Before Host is known, Nginx already has to rely on a default server block. Before reading the HTTP request on an HTTPS connection, it already needs to complete the TLS handshake.

## 2. First stage: listen limits the candidate set of virtual hosts

The **listen** directive declares the address and port a server block binds to. Example:

~~~nginx
server {
    listen 80;
    server_name shop.example.test;
}

server {
    listen 443 ssl;
    server_name shop.example.test;
}

server {
    listen 8080;
    server_name shop.example.test;
}
~~~

The three blocks above share the same `server_name` but belong to **different listening ports**. A connection to port 80 does not automatically transition to the port 443 block just because the domain name matches. To redirect HTTP to HTTPS, you must configure a redirect or have another layer perform that task.

A key distinction:

- The **destination address of the connection** determines the address/port where Nginx receives data, such as `192.0.2.10:443` or `[::]:443`. That address may be the Nginx machine's IP behind a load balancer.
- The **domain name** typed by the user is resolved via DNS and typically appears again in TLS SNI and HTTP Host.
- **A domain name does not substitute for a port.** A request arriving on 443 will not match a server block that only declares `listen 8443`.

The configurations **listen 0.0.0.0:443**, **listen 192.0.2.10:443**, and **listen [::]:443** have different address scopes. When multiple listening addresses coexist, Nginx relies on **the actual local address and port the connection arrives on** to determine the applicable configuration group. IPv4 and IPv6 must be considered separately; do not assume an IPv4 declaration automatically covers IPv6.

### 2.1. default_server is the default of a listen, not a domain name

When multiple server blocks share an address/port, Nginx needs a default server block for moments before the domain name is known, or when no matching name is found.

~~~nginx
server {
    listen 80 default_server;
    server_name _;
    return 404;
}

server {
    listen 80;
    server_name shop.example.test;
    root /srv/shop-ui;
}
~~~

In the example, the first server block is the **default server for port 80**. If an HTTP request arrives for an undeclared Host on that port, Nginx can handle it in the default server. If **default_server** is omitted, the first server block appearing in the config for that address/port is usually the default.

Three things to remember:

1. **default_server belongs to the listen directive**, evaluated per address/port group; there is no single global `default_server` across all ports.
2. **server_name _** is merely a conventional name unlikely to appear in real requests, **not a special Nginx wildcard character**. The block above becomes default because of **default_server**.
3. A default server block on port 80 does not automatically become the default on port 443. To handle unknown Hosts safely on HTTPS, design a dedicated default server for the corresponding TLS listen group.

There can be one default server for a specific IPv4 address and a different default server for IPv6. Thus, the same domain arriving over IPv4 vs. IPv6 can hit two different default configurations if configs are inconsistent.

## 3. TLS stage: SNI is sent before HTTP Host

When a client connects via HTTPS directly to Nginx, the typical sequence is:

~~~text
1. Client opens TCP to IP:443
2. Client sends TLS ClientHello
       SNI = shop.example.test (if client supports and sends it)
3. Nginx selects TLS context, sends matching certificate
4. Client verifies certificate and completes TLS handshake
5. Client then sends HTTP request containing Host / :authority
~~~

**SNI** (*Server Name Indication*) is an extension in TLS ClientHello indicating the server name the client wants to access. It enables one HTTPS address/port to serve multiple domain names with **different certificates**.

Example:

~~~nginx
server {
    listen 443 ssl default_server;
    server_name _;
    ssl_certificate     /etc/nginx/certs/default-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/default.key;
    return 404;
}

server {
    listen 443 ssl;
    server_name shop.example.test;
    ssl_certificate     /etc/nginx/certs/shop-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/shop.key;
    root /srv/shop-ui;
}

server {
    listen 443 ssl;
    server_name admin.example.test;
    ssl_certificate     /etc/nginx/certs/admin-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/admin.key;

    location / {
        proxy_pass http://127.0.0.1:9001;
    }
}
~~~

In the example, **proxy_pass** is placed inside **location /** of the admin virtual host; it forwards HTTP requests to the admin backend on port 9001. Certificate paths are hypothetical and must be replaced for the actual environment.

With **SNI=shop.example.test**, Nginx normally uses the shop certificate. With **SNI=admin.example.test**, Nginx normally uses the admin certificate. If the client sends no SNI or an SNI matching no `server_name` in the listen group, Nginx normally starts with the **certificate/context of the default server**; a policy configuration may actively reject the handshake.

### 3.1. Why Host cannot fix a wrong certificate

The TLS certificate is chosen and sent **before** Nginx reads HTTP Host. If a client connects over HTTPS for **shop.example.test** but the server returns a certificate valid only for **admin.example.test**, the browser can abort the connection during TLS verification before sending any HTTP request.

Hence, changing **proxy_set_header Host** in a location or fixing an app route will not solve **the wrong certificate being picked during the TLS handshake**. You must inspect the listen group, SNI, default TLS server, and `ssl_certificate` configuration.

### 3.2. Some TLS options take effect before SNI selection

Not every TLS directive can be altered after SNI is read. For example, **ssl_protocols** may be handled by the TLS library before Nginx applies the SNI-matched server block; therefore, place an appropriate TLS version policy on the **default server of the TLS address/port**. Do not assume every SSL option of a virtual host can be changed independently at any moment.

SNI is TLS routing information declared by the client, **not proof of user authentication**. The browser validates the certificate against the domain it intends to visit; the application must still perform business authentication and authorization.

## 4. HTTP stage: Host or :authority selects where the request is processed

Once the HTTP/HTTPS connection is ready, Nginx has further information about the **server name in the request**.

HTTP/1.1 example:

~~~http
GET /api/orders/42 HTTP/1.1
Host: shop.example.test
Accept: application/json
~~~

In HTTP/2, the target name is usually represented via the **:authority** pseudo-header (alongside pseudo-headers like `:scheme`, `:path`). This is part of the HTTP request, distinct from **SNI** in the TLS handshake. Normally, browsers send a name consistent with the URL, so SNI and Host/`:authority` are both **shop.example.test**.

Nginx uses the HTTP server name to determine the request-handling server block in the matching listen group, and only then applies **location**, **proxy_pass**, **root**, **limit_req**, **access_log**, etc. The name might have been determined earlier if the request line carried an absolute URL; for common **GET /path HTTP/1.1** requests, Host is the primary source.

Example:

~~~nginx
server {
    listen 80;
    server_name shop.example.test;
    location /api/ {
        proxy_pass http://127.0.0.1:8081;
    }
}

server {
    listen 80;
    server_name admin.example.test;
    location / {
        proxy_pass http://127.0.0.1:9001;
    }
}
~~~

Both blocks accept connections on port 80. However:

- **Host: shop.example.test** sends the request to the shop server block; `location /api/` forwards the request to backend port 8081.
- **Host: admin.example.test** sends the request to the admin server block; `location /` forwards to backend port 9001.
- **Host: unknown.example.test** matches neither name and is handled by the default server of the listen group, if the request is valid.

If an HTTP/1.0 request lacks Host, Nginx may use an empty server name or the default server depending on config; HTTP/1.1 requires a valid Host, and a request missing Host may be rejected with 400 instead of going to default. Do not assume **missing Host** and **unmatched Host** always yield identical results.

### 4.1. Host is client-supplied data

A client can intentionally craft an HTTP request whose Host matches neither DNS nor SNI. This means:

- **Host is a signal to select a virtual host**, not proof the user owns the domain.
- Backends generating redirects, password-reset links, or absolute URLs from Host must validate allowed domains.
- The default virtual host should handle unknown Hosts explicitly, instead of accidentally forwarding unrecognized requests to an admin backend.
- Application authentication and authorization must never rely solely on a request having passed through a specific server block.

With HTTPS, **SNI and HTTP Host can differ**. In some cases Nginx may select the TLS context from SNI and then select the HTTP virtual host by Host; however, protocol constraints, security policies, or configs may reject the request, such as returning **421** in certain situations. **Do not infer that Host can change the TLS certificate already sent.**

## 5. Priority rules of server_name

Once Nginx has identified the listening address/port group and needs to match the server name against multiple server blocks, the standard priority order is:

1. **Exact name**, such as `shop.example.test`.
2. **Wildcard starting with an asterisk**, preferring the pattern with the longest fixed part, such as `*.example.test`.
3. **Wildcard ending with an asterisk**, preferring the longest fixed part, such as `mail.*`.
4. **Regular expression (regex)**, taking the **first match in declaration order** in the configuration.
5. If no name matches, use the **default server** of the listen group (except when invalid requests are rejected early).

Examples of name styles:

~~~nginx
# Config illustrating forms of server_name:
server_name shop.example.test;
server_name *.example.test;
server_name mail.*;
server_name ~^tenant[0-9]+\.example\.test$;
~~~

The `server_name` directives above merely illustrate syntax across **different server blocks**, not a suggestion to put all four lines side-by-side in one block.

| HTTP Host | Matches | Explanation |
| --- | --- | --- |
| `shop.example.test` | `shop.example.test` | Exact has highest priority |
| `docs.example.test` | `*.example.test` | Matches leading-asterisk wildcard |
| `mail.internal` | `mail.*` | Matches trailing-asterisk wildcard |
| `tenant42.example.test` | `*.example.test` if declared alongside | Wildcard takes priority over regex, even though tenant regex also matches |
| `unknown.invalid` | `default_server` | Matches no name |

Normal exact names and wildcards are case-insensitive. There is a special syntax **server_name .example.test** matching both **example.test** and its subdomains; it differs from **\*.example.test**, which does not cover the root name `example.test`. When using regex `server_name`, understand declaration order and regex writing, and avoid regex where exact/wildcard already suffices.

**Do not confuse:** **server_name** priority rules only help pick the server block. Only after entering that block does Nginx use **location** priority rules to handle paths like `/api/`, `/static/`, or `/`. The two steps are not interchangeable.

## 6. Practical HTTP example on port 8080

The following example can be used in an installed Nginx test environment, with server blocks placed inside the **http** context or a file included into that context. The goal is to **observe Host selecting the virtual host** without needing certificate configuration.

~~~nginx
# Inside http { ... }, using port 8080 for easy local testing.
server {
    listen 127.0.0.1:8080 default_server;
    server_name _;

    location = /whoami {
        default_type text/plain;
        return 200 "virtual-host=default\n";
    }
}

server {
    listen 127.0.0.1:8080;
    server_name shop.example.test;

    location = /whoami {
        default_type text/plain;
        return 200 "virtual-host=shop\n";
    }
}

server {
    listen 127.0.0.1:8080;
    server_name admin.example.test;

    location = /whoami {
        default_type text/plain;
        return 200 "virtual-host=admin\n";
    }
}
~~~

Save the config snippet into a lab file included by Nginx, then validate and reload using your environment's service manager:

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

Next, send requests to **the same IP:port** while changing the Host header:

~~~bash
curl -i -H 'Host: shop.example.test' http://127.0.0.1:8080/whoami
curl -i -H 'Host: admin.example.test' http://127.0.0.1:8080/whoami
curl -i -H 'Host: unknown.example.test' http://127.0.0.1:8080/whoami
~~~

Corresponding response bodies:

~~~text
Host: shop.example.test     -> virtual-host=shop
Host: admin.example.test    -> virtual-host=admin
Host: unknown.example.test  -> virtual-host=default
~~~

Changing only the Host header made Nginx select different server blocks **without changing the IP address or port at all**. This result demonstrates HTTP virtual host selection; it does not test SNI-based certificate selection because the connection uses plain HTTP.

To test case-insensitivity, also try:

~~~bash
curl -i -H 'Host: SHOP.EXAMPLE.TEST' http://127.0.0.1:8080/whoami
~~~

If you access port 8081 without a corresponding listen, Nginx will not automatically route to the 8080 config just because Host matches. The client may hit connection refused or reach another service on 8081 if another process uses that port.

## 7. HTTPS example: SNI selects certificate, Host selects HTTP site

Suppose Nginx has two HTTPS virtual hosts. The complete example below belongs in the **http** context and assumes real certificate, key, and backend paths exist. The **.example.test** domains, IP **127.0.0.1**, and paths are illustrative data.

~~~nginx
upstream shop_api {
    server 127.0.0.1:9000;
}

# Default HTTPS for unrecognized Host/SNI.
server {
    listen 443 ssl default_server;
    server_name _;
    ssl_certificate     /etc/nginx/certs/default-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/default.key;
    return 404;
}

# Storefront website.
server {
    listen 443 ssl;
    server_name shop.example.test;
    ssl_certificate     /etc/nginx/certs/shop-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/shop.key;

    root /srv/shop-ui;
    index index.html;

    location /assets/ {
        try_files $uri =404;
    }

    location /api/ {
        proxy_pass http://shop_api;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}

# Admin portal going to separate backend.
server {
    listen 443 ssl;
    server_name admin.example.test;
    ssl_certificate     /etc/nginx/certs/admin-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/admin.key;

    location / {
        proxy_pass http://127.0.0.1:9001;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
~~~

When a user opens **https://shop.example.test/api/products**, if the domain points to the Nginx machine's IP and the client uses SNI normally:

1. The connection to IP:443 enters the **listen 443 ssl** group.
2. ClientHello carries **SNI=shop.example.test**, so Nginx can send the shop certificate.
3. After the TLS handshake, the request has **Host=shop.example.test** and enters the shop server block.
4. Location **/api/** sends the request to **shop_api** on port 9000.
5. The backend generates a response; Nginx returns it to the client over the HTTPS connection.

For **https://admin.example.test/**, both SNI and Host point to admin, so the admin backend on port 9001 receives the request. However, protecting admin via `server_name` **is not an authentication or authorization mechanism**: the backend must still authenticate, manage sessions, authorize, and possibly combine IP restrictions, VPN, or other protective layers.

### 7.1. What an HTTPS configuration must guarantee

- Each domain must have a certificate trusted by clients and matching the SAN/accessed domain list.
- Certificates must be readable by Nginx at configured paths; private keys need appropriate protection permissions.
- With IPv6, IPv6 listens and IPv6 default servers must be explicitly defined.
- If there is an upstream proxy/CDN terminating TLS beforehand, Nginx may receive **internal HTTP** instead of direct TLS from the browser; adjust the diagram and forwarded headers to the real architecture.
- Nginx can forward to backends over separate HTTP or HTTPS. **Client → Nginx TLS does not automatically encrypt Nginx → backend.**

## 8. Commonly confused cases between SNI and Host

### 8.1. SNI and Host align

~~~text
Connection: 203.0.113.10:443
SNI:        shop.example.test
Host:       shop.example.test
TLS:        Shop certificate
HTTP:       Shop virtual host
~~~

This is the normal flow for a browser accessing **https://shop.example.test/** when Nginx terminates TLS directly.

### 8.2. Missing SNI but valid Host

~~~text
Connection: 203.0.113.10:443
SNI:        (not sent)
Host:       shop.example.test
TLS:        First uses default TLS server/certificate
HTTP:       If handshake succeeds, Host can select shop site
~~~

The client may receive the default certificate not matching **shop.example.test** and abort the connection **before sending Host**. Although HTTP routing could distinguish Host after the handshake, it cannot fix the certificate already chosen in the TLS stage.

### 8.3. SNI is shop while Host is admin

~~~text
Connection: 203.0.113.10:443
SNI:        shop.example.test
Host:       admin.example.test
TLS:        Handshake based on shop name
HTTP:       Request asks for admin name; result depends on checks
            and virtual host handling policy in Nginx
~~~

SNI may have picked the shop certificate while Host asks for HTTP handling in the admin virtual host. These are **two pieces of information at two protocol layers**. A deployment may process the requested HTTP name or reject it due to policy/constraints, such as returning **421 Misdirected Request** in relevant situations. Never treat sharing an IP as a reason to skip authorization checks on the admin backend.

### 8.4. Right Host but wrong listen address/port

~~~text
Nginx only declares shop on listen 443 ssl
Client sends HTTP Host: shop.example.test to port 8080
~~~

Host cannot pull a request from port 8080 over to port 443. If a default server on port 8080 accepts the request, it handles it as an unknown Host within the **8080 group**. If no listener exists, the client gets a connection error.

### 8.5. Inconsistent IPv4 and IPv6

DNS has A and AAAA records, yet Nginx only configures the virtual host on IPv4. Some clients connecting via IPv6 may fail to connect or land on a different config than IPv4. When seeing "same URL, one device hits the right site and another hits the wrong one," inspect the actual connection address, DNS records, and IPv4/IPv6 listen groups.

## 9. Testing each stage independently with CLI tools

### 9.1. Inspecting the Nginx config about to be loaded

~~~bash
sudo nginx -t

# Print configuration (including included files) to cross-check server blocks.
# Note output may contain sensitive configuration data.
sudo nginx -T
~~~

When changing configurations, run **nginx -t**, then **reload** using the appropriate manager, and test with new requests. **nginx -t** only validates what Nginx can check prior to running; it does not prove DNS, client-side certificates, backends, or business URLs all work properly.

### 9.2. Testing Host over HTTP

~~~bash
curl -i -H 'Host: shop.example.test' http://127.0.0.1:8080/whoami
curl -i -H 'Host: admin.example.test' http://127.0.0.1:8080/whoami
curl -i -H 'Host: unknown.example.test' http://127.0.0.1:8080/whoami
~~~

This is an **HTTP Host matching** test; it does not test certificates or SNI.

### 9.3. Testing TLS SNI independently of HTTP

If OpenSSL on the machine supports the corresponding options:

~~~bash
# View handshake/certificate when sending a specific SNI name.
openssl s_client -connect 127.0.0.1:443 -servername shop.example.test -showcerts

# Test sending no SNI; support depends on OpenSSL version.
openssl s_client -connect 127.0.0.1:443 -noservername -showcerts
~~~

Compare names/SANs, certificate chains, and handshake results. **s_client** helps observe TLS data, but does not replace browser certificate trust verification unless instructed to verify against the target domain and appropriate CA.

### 9.4. Testing HTTPS to a specific IP while keeping SNI and Host accurate

~~~bash
# Assume domain has a valid certificate and Nginx listens on 127.0.0.1:443.
curl -v --resolve shop.example.test:443:127.0.0.1 \
  https://shop.example.test/
~~~

The **--resolve** option tells curl to use the specified address to connect, **while preserving the hostname in the URL** to send matching Host/SNI and validate certificate names. This lets you test a specific Nginx instance before updating DNS. If the certificate is not yet trusted by the machine's CA or mismatches the name, curl reports a TLS error; configure proper trust rather than blaming virtual host selection just because a self-signed cert is untrusted.

To intentionally observe differing SNI and Host names in a lab environment, you can send:

~~~bash
curl -v --resolve shop.example.test:443:127.0.0.1 \
  -H 'Host: admin.example.test' \
  https://shop.example.test/
~~~

In this example, the URL hostname generally drives **SNI=shop.example.test**, while the header requests **Host=admin.example.test**. The result depends on config, either a response from the HTTP-handling server or a rejection status. Do not use this technique to test access permissions by bypassing auth mechanisms; it merely separates the two name-selection layers.

## 10. Using logs to trace names seen at each layer

When debugging virtual host selection issues, Nginx provides helpful variables:

| Variable | Data shown |
| --- | --- |
| **$server_addr** and **$server_port** | Local address/port of Nginx receiving the request |
| **$ssl_server_name** | Name client sent via TLS SNI, may be empty if SNI was not used |
| **$http_host** | Raw HTTP/1.x Host header value if present |
| **$host** | Normalized/selected host name from the request by Nginx, with fallback rules; not identical to `$http_host` |
| **$server_name** | Server name declared in the block currently handling the request |
| **$status** | Response code Nginx sends back to the client |
| **$upstream_addr** | Backend address attempted; empty if request does not go upstream |

Example log format placed inside **http**:

~~~nginx
log_format vhost_debug
    'addr=$server_addr:$server_port '
    'sni="$ssl_server_name" '
    'http_host="$http_host" host="$host" '
    'selected="$server_name" '
    'status=$status upstream="$upstream_addr" '
    'request="$request"';

access_log /var/log/nginx/vhosts-debug.log vhost_debug;
~~~

If the admin page's response appears when a client requests shop, use logs to compare:

1. Which **address/port** did the request reach?
2. What was the **SNI** name and did the presented certificate match?
3. Which name did **Host** or **:authority** show?
4. Which server block did **$server_name** indicate handled the request?
5. Was **$upstream_addr** the expected backend?

Do not indiscriminately log sensitive data like cookies, Authorization headers, or request bodies. Logs are purely observational; client-sent Host/SNI can be spoofed and should not be used alone as identity proof.

## 11. Common errors and root-cause analysis

| Symptom | Possibility | How to check |
| --- | --- | --- |
| Browser reports **certificate domain mismatch** | Missing/unmatched SNI; wrong default TLS server/cert; client connected to wrong IP | Use OpenSSL s_client, inspect listen 443 and `ssl_certificate` directives |
| Valid HTTPS but serves **default website** | Host does not match `server_name`; request hits different IP/port; unexpected `default_server` | Check Host, log `$server_name`, and block's listen |
| Works over HTTP, fails over HTTPS | Port 80 and 443 listen groups configured differently | Compare both virtual host configs and separate defaults |
| Only IPv6 devices hit wrong site | Missing `listen [::]:443` or different IPv6 default server | Check DNS AAAA, connection destination, and IPv6 listen |
| New domain gets **404** despite healthy backend | Host does not match virtual host, or `location` inside right block mismatches path | Check `$server_name` first, then `location`/`proxy_pass` and backend logs |
| Adding `server_name` triggers warning **conflicting server name ... ignored** | Duplicate name declared in same listen group | Read `nginx -t`/`nginx -T`, locate duplicate block and active config |
| Direct IP also reaches admin page | Admin is default server or fallback routing is too broad | Separate safe `default_server`, authenticate/restrict access across layers |
| 421 or rejection when SNI differs from Host | Policy or restriction on reusing TLS connection across different names | Compare SNI, Host, certificate, and logs |
| Right certificate but API returns 502 | TLS/vhost may be right; `proxy_pass` or backend failed | Check location, `upstream_addr`, error log, backend health |

**Useful diagnostic order:** confirm address/port first, inspect TLS SNI and certificate next, then check HTTP Host/`server_name`, and finally examine location, upstream, and backend. Starting by editing application code when the request hasn't even entered the right virtual host prolongs investigation without fixing the true cause.

## 12. Designing the default virtual host and trust boundaries

An edge Nginx can receive many domain names or spoofed Hosts, not just names used by the organization. Therefore:

- Explicitly declare **default_server** for controlled addresses/ports, especially HTTP 80 and HTTPS 443. For HTTPS, decide how to handle default certificates or handshake-rejection policy.
- Do not write **server_name _** and mistakenly think it means "catch all names": **default_server** is what controls unmatched cases.
- Avoid letting an admin backend become the default or accept arbitrary unknown Hosts.
- When redirecting HTTP → HTTPS, avoid blindly reflecting client-supplied Host into the redirect Location if the system lacks valid hostname rules. Redirect to a predefined canonical domain instead.
- Ensure backends verify identity/access rights; **virtual hosts are not an authentication mechanism**.
- If sitting behind a CDN/LB, determine the true TLS termination point and configure forwarding for Host, `X-Forwarded-Proto`, and trusted proxies. Do not assume Nginx can read the SNI the client sent to the CDN if TLS terminates at the CDN.

### Example HTTP redirect to canonical hostname

~~~nginx
server {
    listen 80 default_server;
    server_name _;
    return 404;
}

server {
    listen 80;
    server_name shop.example.test;
    return 301 https://shop.example.test$request_uri;
}
~~~

This config only redirects HTTP requests belonging to the shop virtual host to the canonical name. The default server handles other Hosts with 404 rather than building redirects from unchecked Host values. If the organization genuinely has multiple aliases needing redirects, declare and control those aliases as needed.

## 13. Applied exercises

### Scenario A — Same IP, different domain names

An Nginx has three **listen 443 ssl** server blocks: default, shop, and admin. A client connects to the right IP:443 with SNI=shop.example.test and Host=shop.example.test.

Describe Nginx's selection order from TCP through TLS, HTTP server block, and location. Explain why separate **server_name** and **ssl_certificate** directives are needed instead of just one location based on URI.

### Scenario B — HTTPS reports certificate mismatch

**shop.example.test** points to the right IP and Nginx has `server_name` shop, yet an old client sends no SNI. After the TLS handshake, the client reports a certificate name mismatch before seeing any HTML.

Explain why adding header `Host: shop.example.test` **cannot fix** the error. Identify components to inspect first: default TLS server/certificate, client SNI support, and serving multiple names on the same listen.

### Scenario C — Different ports

Nginx has a server block for **admin.example.test** on 443 and a default server on 8080. A client sends `Host: admin.example.test` to 8080.

Predict which block may handle the request and explain why Host does not cross listen address/port boundaries.

### Scenario D — SNI differs from Host

A client connects over HTTPS to Nginx's IP with **SNI=shop.example.test**, but after the handshake sends **Host=admin.example.test**. Distinguish the presented certificate from the name used for HTTP processing. Why cannot this case be treated as proof that the client is authorized to access admin?

### Scenario E — Exact name, wildcard, and regex

Within the same listen group, there are **shop.example.test**, **\*.example.test**, and regex **~^tenant[0-9]+\.example\.test$**.

Determine the priority selection for Hosts **shop.example.test**, **tenant42.example.test**, **other.example.test**, and **unknown.invalid**. If tenants need to go to a dedicated handler instead of the wildcard, explain why `server_name` priority order is a design factor to plan ahead.

### Self-check questions

1. When connecting to IP:443, does Nginx know **listen** first or **Host** first?
2. Does SNI belong to the TLS layer or the HTTP layer? At which stage is it sent?
3. Why can HTTP Host not be used to fix a TLS certificate that was already chosen?
4. Is **default_server** scoped to all of Nginx or only a single address/port group?
5. Does **server_name _** have a special wildcard effect?
6. With HTTP/2, which pseudo-header usually carries the request's authority name?
7. If both an exact Host and a wildcard match, which takes precedence?
8. Why can two DNS records A and AAAA lead to different virtual host results?
9. Which curl flag lets you connect to a specific IP while preserving the domain name for SNI and certificate checking?
10. When requests enter the wrong application, which log variables should be compared before investigating backend bugs?

The reasoning workflow for any request is: **listening address/port determines which server group can accept the connection; TLS SNI helps choose the TLS context and certificate before HTTP starts; HTTP Host/:authority determines which virtual host processes the request; finally, location and upstream decide how to serve or forward to the application**. Separating these layers helps configure Nginx accurately for multiple domains, TLS/HTTPS, reverse proxying, and systematic troubleshooting.
