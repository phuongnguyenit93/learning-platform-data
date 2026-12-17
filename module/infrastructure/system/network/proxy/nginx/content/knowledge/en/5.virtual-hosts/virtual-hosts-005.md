# Purpose of default_server and Handling Unexpected Domain Names

An Nginx instance can serve multiple domain names on the same IP and port. When a client sends a domain declared in `server_name`, Nginx chooses the matching virtual host. But if a user accesses directly by IP, sends an arbitrary `Host` header, uses an old domain, or opens an HTTPS connection without SNI, the crucial question is: **which virtual host will the request enter?**

That is the role of **`default_server`**. In the **NETWORK_PROXY_NGINX** module, understanding this mechanism helps deploy Nginx as a web server and reverse proxy intentionally: routing virtual hosts and `location` blocks accurately, avoiding accidentally forwarding unknown domains to a backend, and handling TLS/HTTPS properly before applying access control, caching, rate limiting, and logging.

This lesson focuses on how Nginx picks the default server, handles unexpected hostnames, and verifies actual configurations. Examples use ports `8080` and `8443` so you can practice without occupying ports 80/443.

After studying, you will be able to:

- Distinguish the **default server of an address/port** from a `server` block with a specific domain name.
- Explain the relationship among DNS, IP addresses, HTTP `Host`/`:authority`, TLS SNI, and `server_name`.
- Configure a fallback virtual host to reject unexpected requests rather than misrouting them to a website/backend.
- Intentionally choose among `return 444`, HTTP 4xx responses, and `ssl_reject_handshake`, while understanding each mechanism's limits.
- Verify with `nginx -t`, `nginx -T`, `curl --resolve`, and access/error logs without confusing TLS certificates with HTTP routing.

## 1. Virtual hosts and the question: what when no domain matches?

### 1.1. One socket can serve multiple servers

Example Nginx listening on port `8080`:

~~~nginx
http {
    server {
        listen 8080;
        server_name app.example.test;
        location / { return 200 "app\n"; }
    }

    server {
        listen 8080;
        server_name api.example.test;
        location / { return 200 "api\n"; }
    }
}
~~~

On the same address/port, a request with `Host: app.example.test` picks the app server; `Host: api.example.test` picks the API server. Yet a request with `Host: unknown.example.test` can still reach Nginx. If **no `default_server` is explicitly set**, Nginx uses **the first server declared for the address/port combination under consideration** as the default server.

In the example, a request to port 8080 that matches no domain will usually be handled by the app server. When that server has `proxy_pass` to a backend, Nginx may unintentionally forward requests carrying unexpected hostnames to the application.

Therefore, do not rely on "whichever server is written first" to decide the fate of unknown requests. Declare a default server with an explicit purpose.

### 1.2. `default_server` is a property of `listen`

Syntax:

~~~nginx
server {
    listen 8080 default_server;
    server_name _;
    return 444;
}
~~~

`default_server` is attached to **the listening address and port**, not a property of `server_name`. That leads to four consequences:

1. Each corresponding listen group has only **one default server**. If duplicate `default_server` directives are declared for the same address/port, `nginx -t` may report `a duplicate default server`.
2. Virtual hosts without `default_server` are still selected when the request's domain matches their `server_name`.
3. `default_server` is only picked as a fallback when server selection finds no matching name, or during stages **before the host name is known**.
4. A default config for port `8080` does not automatically become the default for port `8443`, for other IP addresses, or for a separate IPv6 listener.

A common point of confusion is `server_name _;`. The underscore `_` **is not Nginx catch-all syntax**; it is simply a name unlikely to be sent by clients. It is `listen ... default_server` that defines the fallback server role.

### 1.3. Why care about unexpected domain names?

Such requests can arrive from:

- Users opening `http://203.0.113.10:8080/` directly, with the browser sending the IP address as Host.
- Old domains whose DNS was moved, while clients still point to the current Nginx IP.
- Multiple DNS names pointing to one IP during infrastructure migration.
- Bots or scanners sending an arbitrary `Host` value to a public IP address.
- An upstream reverse proxy/load balancer sending the wrong `Host` or losing the original hostname.
- HTTP/1.0 clients sending requests without `Host`, or invalid HTTP/1.1 requests.
- TLS clients sending a non-matching SNI name, or sending no SNI.

**DNS is not a request filter at Nginx.** Merely creating a DNS record for `app.example.test` does not stop someone from sending `Host: anything.example.test` directly to the IP. Conversely, a matching hostname **does not prove the sender's identity**: clients control most HTTP headers themselves.

## 2. Which steps does Nginx follow to pick a server?

### 2.1. Address/port is evaluated before domain name

A conceptual model for typical HTTP:

~~~mermaid
flowchart TD
    A["Client connects to IP address and port"] --> B["Select matching listen group"]
    B --> C["Start with default server of listen group"]
    C --> D["Read request and determine host name"]
    D --> E{"Name matches server_name?"}
    E -->|"Yes"| F["Select matching virtual host"]
    E -->|"No"| G["Keep default server"]
    F --> H["Process location / rewrite / access / content"]
    G --> H
    H --> I["Return response and log"]
~~~

While accepting a request, configuration selection can happen at multiple moments: after obtaining the connection address/port, after TLS SNI (if any), after the host name in an absolute-form request line, and after the `Host` header. The model above helps understand normal outcomes; do not view server selection as happening in a single line of code.

Common HTTP/1.1 case using origin-form request line:

~~~http
GET /products HTTP/1.1
Host: app.example.test
~~~

Nginx routes the virtual host by matching the name in `Host` on that listener. With HTTP/2 and HTTP/3, the target name is usually expressed via the `:authority` pseudo-header, replacing HTTP/1.1's request-line/Host model.

### 2.2. `server_name` priority rules

When multiple servers serve a listen group and multiple names could match, Nginx prioritizes by category:

| Priority | Name type | Example |
|---|---|---|
| 1 | Exact name | `server_name api.example.test;` |
| 2 | Wildcard starting with `*`, choosing longest matching pattern | `server_name *.example.test;` |
| 3 | Wildcard ending with `*`, choosing longest matching pattern | `server_name mail.*;` |
| 4 | First matching regex in configuration order | `server_name ~^user[0-9]+\.example\.test$;` |
| 5 | Matches no name | Selects default server of the listener |

For example, if `api.example.test` matches both an exact name and `*.example.test`, the **exact name** wins. `server_name _;` is not a wildcard, so it does not "catch every name" in group 2 or 3.

Certain syntaxes like `server_name .example.test;` match both the root `example.test` and subdomains according to Nginx's special rule. Only use wildcards when you genuinely want to serve a group of names; do not use a broad wildcard to handle unknown requests if the goal is to **reject them**.

### 2.3. Missing or invalid `Host` differs from unmatched hostname

Three situations must be distinguished:

| Request | Meaning | Observed behavior |
|---|---|---|
| `Host: other.example.test` | Valid header but no matching `server_name` | Goes to default server of listener |
| HTTP/1.0 without `Host` | Some valid HTTP/1.0 requests carry no host | May use empty-name server if configured, otherwise usually relies on default server |
| HTTP/1.1 missing `Host` or malformed `Host` | Violates protocol requirement or deemed invalid by Nginx | May be rejected very early with **400 Bad Request** |

Do not expect every "missing host" request to reach `return 444` in the default server. Nginx can reject it during request parsing. `server_name "";` is used when wanting to handle empty server names specifically, but it does not replace default server policy and does not turn a malformed HTTP/1.1 request into a valid one.

## 3. Designing a default virtual host for HTTP

A common approach is to create a **reject-only fallback server** and named virtual hosts strictly for permitted content.

### 3.1. Standalone runnable lab configuration

This is a minimal `nginx.conf` example on port 8080. Adjust account names, log paths, and Nginx management tools for your actual environment; do not paste an entire `http { ... }` block into a file already included **inside** another `http` block.

~~~nginx
events {
    worker_connections 1024;
}

http {
    log_format host_route
        'remote=$remote_addr addr=$server_addr:$server_port '
        'request="$request" raw_host="$http_host" '
        'host="$host" server="$server_name" '
        'status=$status upstream="$upstream_addr"';

    # Port 8080: default server for unmatched names.
    server {
        listen 8080 default_server;
        listen [::]:8080 default_server;
        server_name _;

        access_log /var/log/nginx/unmatched-host.log host_route;
        return 444;
    }

    # Permitted virtual host: main website.
    server {
        listen 8080;
        listen [::]:8080;
        server_name app.example.test;

        access_log /var/log/nginx/app-access.log host_route;

        location = /health {
            default_type text/plain;
            return 200 "app ok\n";
        }

        location / {
            root /srv/www/app;
            index index.html;
            try_files $uri $uri/ =404;
        }
    }

    # Permitted virtual host: API reverse proxy.
    server {
        listen 8080;
        listen [::]:8080;
        server_name api.example.test;

        access_log /var/log/nginx/api-access.log host_route;

        location / {
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_pass http://127.0.0.1:9000;
        }
    }
}
~~~

This config assumes the system supports IPv6 listening and Nginx can create/write the corresponding log files. Requests to `app.example.test` access the web; only requests to `api.example.test` are forwarded to backend `127.0.0.1:9000`. Requests with unmatched names, once parsed as valid requests, enter the default block.

Adding `listen [::]:8080 default_server;` is intentional: IPv4 and IPv6 can have **separate listener groups**. If the machine lacks IPv6 or the service does not use IPv6, adjust those lines accordingly.

### 3.2. What does `return 444` mean?

`444` is an **Nginx-specific code** used to **close the connection without sending an HTTP response**. This is not a standard HTTP status code for clients to receive and parse like 404 or 403.

Therefore:

- `curl` may report `Empty reply from server` instead of printing an `HTTP/1.1 444` line.
- Browsers typically show a connection error or blank response.
- Nginx's access log can still record `status=444` if the request entered processing and logging is enabled.
- Monitoring tools expecting standard HTTP statuses may struggle to classify the outcome; when an explicit response is needed, consider `return 404;` or `return 421;` per policy.

`444` is useful for a listener that does not want to return any content for unknown Hosts. However, it cannot replace a firewall, rate limiting, WAF, or access control if the goal is preventing resource abuse.

### 3.3. Choosing 400, 403, 404, 421, or 444?

| Outcome | Meaning to client | Suitable scenarios |
|---|---|---|
| `400 Bad Request` | Invalid request | Usually auto-detected by Nginx for malformed request/Host; can choose if API wants explicit bad-request reporting |
| `403 Forbidden` | Server understood request but refuses | Active access policy; does not directly mean "domain does not exist" |
| `404 Not Found` | Resource not provided | Default site wanting a valid, easy-to-monitor HTTP response |
| `421 Misdirected Request` | Request arrived at a server unsuitable for that authority | Useful in some HTTP/2, TLS, or reused-connection mismatched-authority scenarios |
| `444` (Nginx-specific) | Closes connection without sending HTTP response | Catch-all wanting to return no content; clients may see a transport error |

There is no single right code for every system. For public APIs needing standard responses, `404` or `421` can be easier to operate than `444`. For a catch-all listener dropping routing-invalid Host requests, `444` is a popular choice.

**Note:** `421` is a valid HTTP code, but that does not mean Nginx will automatically check every SNI/Host conflict to return `421` merely because you created a default server. Enforcing such a policy requires appropriate detection and config; in Nginx, server selection, Host control, and connection session behavior must still be tested specifically.

## 4. Default server per IP address, port, and protocol

Because `default_server` belongs to **listen address/port**, the following setups are distinct:

~~~nginx
server {
    listen 8080 default_server;       # IPv4:8080 for this listen
    server_name _;
    return 444;
}

server {
    listen [::]:8080 default_server;  # IPv6:8080
    server_name _;
    return 444;
}
~~~

In real deployments, you can put both `listen` directives inside **the same `server` block** as in Section 3. Only declare one default server per matching address/port group.

Similarly, if a machine has dedicated IPs for websites, `listen 192.0.2.10:8080 default_server;` (using a documentation IP to illustrate) can differ from a wildcard address configuration. When using multiple specific IPs, verify which listener group Nginx picks; do not assume a default server on `0.0.0.0:8080` covers every `listen` arrangement on that port.

Checklist table:

| Client connects to | What must be verified |
|---|---|
| IPv4 port 80 | IPv4 port 80 listen blocks and their default |
| IPv4 port 443 | HTTPS port 443 listen blocks and TLS default |
| IPv6 port 80 | `listen [::]:80` blocks and system IPv4/IPv6 setup |
| IPv6 port 443 | `listen [::]:443 ssl` blocks and certificates/TLS |
| Another dedicated IP | Dedicated `listen IP:PORT` blocks for that IP |
| Admin port 8080/8443 | Dedicated default for admin port if public binding is required |

Creating only an HTTP default server on port 80 **does not protect** HTTPS 443. When both protocols exist, each listener must be designed according to its own mechanism.

## 5. HTTPS: SNI and HTTP Host are processed at two different times

### 5.1. TLS selects config before an HTTP request exists

For HTTPS over TCP, the client starts with TCP, then **TLS handshake**, and only then sends HTTP. The TLS **SNI (Server Name Indication)** extension can tell Nginx which domain the client wants to contact during the handshake. Nginx uses this to pick a matching certificate and part of the TLS configuration.

After the handshake, the HTTP request carries `Host` (HTTP/1.1) or `:authority` (HTTP/2/HTTP/3). The two values **can differ**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant A as Backend
    C->>N: TCP to IP:8443
    C->>N: TLS ClientHello, SNI=app.example.test
    N-->>C: Certificate selected by SNI
    C->>N: HTTP request, Host=app.example.test
    N->>N: Select HTTP virtual host and location
    N->>A: Only if location uses proxy_pass
    A-->>N: HTTP response
    N-->>C: HTTP response over TLS
~~~

The model above illustrates consistent names. If SNI is absent or matches no server, Nginx uses the TLS default server to perform the initial handshake. If an unexpected Host appears at the HTTP stage, HTTP routing/responses still need separate verification.

**The TLS certificate must match the name the client uses to verify.** A server returning the right status after the handshake does not resolve certificate errors, nor does a valid certificate prove Nginx selected the right HTTP virtual host.

### 5.2. Default TLS server rejecting unexpected handshakes

In Nginx versions supporting `ssl_reject_handshake` (introduced in Nginx 1.19.4), you can configure a default TLS server purely to reject handshakes not matching served names:

~~~nginx
# Example placed inside http { ... }.

server {
    listen 8443 ssl default_server;
    listen [::]:8443 ssl default_server;
    server_name _;

    ssl_reject_handshake on;
    return 444;
}

server {
    listen 8443 ssl;
    listen [::]:8443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/app.crt;
    ssl_certificate_key /etc/nginx/tls/app.key;

    location / {
        root /srv/www/app;
        index index.html;
    }
}
~~~

Meaning:

- Client with SNI `app.example.test`: Nginx can select the app virtual host's TLS context, return `app.crt`, and proceed to receive HTTP.
- Client without SNI, or sending SNI matching no virtual host: the default TLS server can **reject the handshake**, so HTTP never starts and `return 444` never gets a chance to generate a response.
- Client completes handshake with valid SNI but sends an unmatched HTTP Host: HTTP routing still applies. `return 444` on the default server may block the request if routed to the default server; `ssl_reject_handshake` alone must not be treated as a post-handshake Host allowlist policy.

Always check `nginx -v`/`nginx -V` and current configuration. On older Nginx without `ssl_reject_handshake`, a **fallback certificate** may be needed on the default TLS server, followed by rejection at the HTTP layer. In that case, clients may get a certificate error before seeing an HTTP response; this is normal TLS behavior.

When sharing an IP/port across multiple websites, the default TLS server also affects connections lacking SNI. Only enable rejection policies when sure all supported clients send proper SNI.

### 5.3. SNI differs from Host: why relying on one value is tricky

Suppose a request is constructed with:

- SNI: `app.example.test`
- HTTP Host: `other.example.test`

TLS can pick the `app.example.test` certificate during the handshake, yet HTTP Host asks for a different authority. In some setups, Nginx may route HTTP to another server or return an error due to host/protocol inconsistency. Some HTTP/2 clients can also **reuse a TLS connection** across multiple authorities when certificate and connection conditions permit; thus a rigid rule that "SNI must always equal Host for every request" may block valid traffic.

For an application requiring a fixed Host, use an exact virtual host, a default server rejecting unknown hostnames, and authority checks at the proxy/application layer when needed. Do not blindly compare SNI and Host with a rigid rule without accounting for HTTP/2/HTTP/3, upstream proxies, and client connection reuse.

## 6. Redirecting valid domains without opening the door to unknown Hosts

A common need is **redirecting HTTP to HTTPS**. If written in a default server:

~~~nginx
# Example to avoid if applied to all uncontrolled Hosts:
return 301 https://$host$request_uri;
~~~

`$host` is influenced by the client-supplied name (subject to Nginx's normalization/fallback rules). A client can send an unexpected Host; inserting that Host into `Location` can generate a redirect to an externally chosen domain, complicating domain control and application-generated links.

Instead, place redirects **only on servers with permitted names** and use a fixed destination domain:

~~~nginx
# HTTP: valid host is redirected to canonical URL.
server {
    listen 8080;
    server_name app.example.test www.app.example.test;

    return 308 https://app.example.test$request_uri;
}

# HTTP: undeclared host is rejected.
server {
    listen 8080 default_server;
    server_name _;

    return 444;
}
~~~

In production using 80/443, adjust ports and URLs appropriately. The example above assumes real standard HTTPS listens on default port 443; if practicing HTTPS on port `8443`, the redirect URL must specify `:8443`.

`301` and `308` are both permanent redirects; `308` preserves the method and body per HTTP semantics better for non-GET requests, though clients may cache redirects. Choose based on usage requirements and test with the methods your application serves.

Even when the default server blocks unknown Hosts, the backend should still construct absolute URLs, callbacks, and password-reset links from a **trusted domain** or allowlist config. Never treat `Host` and `X-Forwarded-Host` from arbitrary clients as a trusted source of identity.

## 7. Reverse proxy, upstream, and impact of wrong Host

### 7.1. Default virtual host can accidentally expose a backend app

Consider this configuration:

~~~nginx
server {
    listen 8080;
    server_name app.example.test;

    location / {
        proxy_set_header Host $host;
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

If this is the first and only server on port 8080, it also becomes the default server. The following request can reach the backend even though Host is **not** `app.example.test`:

~~~bash
curl -i -H 'Host: unintended.example.test' \
  http://127.0.0.1:8080/
~~~

When proxying, `proxy_set_header Host $host;` can forward the client-supplied Host name down to the application. If the app uses that Host to generate redirects, login links, account-confirmation URLs, or cache keys, a misconfiguration can become a security or correctness issue.

Adding a `server` with `listen 8080 default_server; return 444;` stops **requests with unmatched names** from entering this proxy. Even so, a client can still **send the allowed Host itself** even when connecting directly by IP; if caller verification is required, add authentication, access control, firewalls, or a private network.

### 7.2. Forwarded headers need a trust boundary

In a reverse-proxy location, common headers include:

~~~nginx
location / {
    proxy_set_header Host              $host;
    proxy_set_header X-Real-IP         $remote_addr;
    proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;

    proxy_pass http://127.0.0.1:9000;
}
~~~

`$host` is typically the hostname Nginx determines from the request; it is **not an authenticated value**. `$http_host` reflects the incoming Host header closer to the raw header, possibly including the port. If the application needs to use host to build URLs or validate callbacks, it must restrict it to a list of valid domains.

`$proxy_add_x_forwarded_for` appends the client address Nginx sees to an existing `X-Forwarded-For` chain. If there is a proxy in front of Nginx, configure trusted proxy sources and Real IP properly; otherwise, the backend should not trust every leftmost address in the chain as the real client.

Mechanisms such as `proxy_cache`, `limit_req`, or `auth_request` run in the selected request's location. A default server accidentally forwarding unknown Hosts into the app can push requests through cache, auth, or rate-limit policies not designed for unknown names. Blocking at the virtual host makes the path clearer, though each mechanism still needs independent testing.

### 7.3. WebSocket and gRPC do not bypass virtual host selection

WebSocket's initial path is still an HTTP request (typically HTTP/1.1 with an `Upgrade` request). gRPC typically uses HTTP/2 and requires a matching `grpc_pass` handler. Both still rely on the listener and name/authority to locate the `server` configuration.

Consequently, a default server must be designed even for public WebSocket or gRPC ports. Do not assume "no browser visits this" means hostnames need no control. If TLS/HTTP2 is shared across multiple services, account for SNI, `:authority`, certificates, and connection reuse possibilities.

## 8. Systematic testing with curl and logs

### 8.1. Validate config before sending requests

~~~bash
sudo nginx -t
sudo nginx -T
~~~

`nginx -t` validates syntax and certain configuration resources; `nginx -T` also prints the configuration loaded across multiple files. If the environment uses custom config paths, run commands with the right `-c`/prefix and permissions. `nginx -T` can print sensitive data stored inline in configs; do not share full output indiscriminately.

After editing configs, reload with the appropriate operational mechanism:

~~~bash
sudo systemctl reload nginx
~~~

The command above applies only to systemd-managed services configured for reload. If using containers or a standalone Nginx instance, use that instance's reload mechanism.

### 8.2. Testing HTTP cases on port 8080

With the Section 3 example, run:

~~~bash
# Valid domain, same IP:8080
curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/health

# Unexpected domain
curl -v -H 'Host: other.example.test' \
  http://127.0.0.1:8080/

# Direct IP access; clients usually send IP:port as Host
curl -v http://127.0.0.1:8080/

# Declared API domain (requires backend 9000 running)
curl -i -H 'Host: api.example.test' \
  http://127.0.0.1:8080/
~~~

Expected output:

| Case | Expected outcome |
|---|---|
| `app.example.test /health` | HTTP 200 with body `app ok` |
| `other.example.test` | Nginx closes connection per `444`; curl usually reports empty reply |
| `127.0.0.1:8080` | IP-form Host matches neither app nor api server, so falls into default |
| `api.example.test` | Request goes to backend 9000; if backend is down, may return 502 |
| HTTP/1.1 missing or malformed Host | May return 400 before running catch-all logic |

When a case fails, read **the access log of the exact virtual host** and the error log. With `return 444`, do not look for an HTTP status 444 line in the response because Nginx sends no response.

### 8.3. For HTTPS, changing Host header alone is not enough to test SNI

The command:

~~~bash
curl -k -H 'Host: app.example.test' https://127.0.0.1:8443/
~~~

is not a complete test for SNI `app.example.test`. The URL uses an IP address, so the client may not send the application domain's SNI. Adding `-k` skips certificate validation and can also mask TLS server selection bugs.

A better testing method keeps **the hostname in the URL**, while forcing the connection address with `--resolve`:

~~~bash
curl -v \
  --resolve app.example.test:8443:127.0.0.1 \
  https://app.example.test:8443/
~~~

This makes the client connect to IP `127.0.0.1` while still using `app.example.test` in the URL to set SNI and Host, and performs normal certificate verification. For the test to succeed, the certificate must be trusted and valid for that domain; in a lab using a self-created CA, pass `--cacert <path-to-CA.pem>` or temporarily use `-k` **only when wanting to skip cert verification to check the path**.

To test **valid SNI with a different HTTP Host**, you can run:

~~~bash
curl -vk \
  --resolve app.example.test:8443:127.0.0.1 \
  -H 'Host: other.example.test' \
  https://app.example.test:8443/
~~~

To test **undeclared SNI**:

~~~bash
curl -vk \
  --resolve unknown.example.test:8443:127.0.0.1 \
  https://unknown.example.test:8443/
~~~

With `ssl_reject_handshake on` on the default TLS server, the second case usually fails at the **TLS handshake** and has no HTTP status. The first case may complete the TLS handshake under the app SNI and then enter unmatched HTTP host handling. Exact outcomes should be cross-checked against logs and the running Nginx config.

One way to observe TLS SNI independently of HTTP is:

~~~bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername app.example.test
~~~

This command is useful for inspecting certificates, TLS status, and handshake errors. It does not prove which virtual host an HTTP request will select after the handshake.

### 8.4. Logging enough to distinguish the three names

A practical log format can contain:

~~~nginx
log_format vh_debug
    'remote=$remote_addr sni="$ssl_server_name" '
    'raw_host="$http_host" host="$host" '
    'server="$server_name" addr="$server_addr:$server_port" '
    'request="$request" status=$status';
~~~

| Variable | What does it show? |
|---|---|
| `$ssl_server_name` | SNI sent by client in TLS handshake; empty if absent/not applicable |
| `$http_host` | Incoming Host header value (if present), often including port |
| `$host` | Host determined by Nginx from the request, with normalization and fallback rules; not necessarily identical to `$http_host` |
| `$server_name` | Server name used in the request-handling config; not proof the caller owns the domain |
| `$server_addr`, `$server_port` | Local address and port where the request arrived |
| `$status` | HTTP processing status recorded by Nginx, can be 444 |
| `$upstream_addr` | Backend contacted if any, helping detect whether unknown Hosts were mistakenly proxied |

**Note on multi-layer reverse proxy environments:** a CDN or load balancer may sit in front of Nginx, so hostnames seen at Nginx reflect whether that proxy preserves/changes headers. If all requests drop into default, verify the Host header and listener from the upstream proxy before arbitrarily changing `server_name`.

## 9. Common mistakes and fixes

### 9.1. "I have `server_name _;`, so all unknown Hosts will go into this block"

False when the block is not set as the listener's default:

~~~nginx
server {
    listen 8080;
    server_name _;
    return 444;
}
~~~

If another server precedes it on the same listen group, that earlier server may be default. Fix by adding `listen 8080 default_server;` to the catch-all block and ensuring no duplicate defaults exist.

### 9.2. "I set a default on 80, so HTTPS access is also blocked"

False because 80 and 443 are two different listener groups. HTTPS also has **TLS handshake and SNI** before HTTP. Design a dedicated default TLS server; do not mechanically copy HTTP `444` handling expecting it to replace certificate selection.

### 9.3. "Just put the main site first"

Without an explicit default, order of appearance can determine the default server. When adding included files or rearranging configs, the default can shift unexpectedly. The solution is **setting an intentional default** for each listener. The rest of the HTTP config should declare explicit domain names.

### 9.4. "Requests hitting the right server mean DNS was verified"

Incorrect. DNS resolves IPs on the client side; Nginx chooses the server based on the listener and names sent over the protocol. A client can connect directly to the IP and send `Host: app.example.test`. If a backend needs internal protection or per-user access control, use authentication, private networking, mTLS, access policies, or appropriate safeguards.

### 9.5. "Returning a redirect to `https://$host` in default is safe"

Not by default. Host can be chosen by the client. If a catch-all reflects Host into `Location`, the system can generate redirects to unexpected domains. Only redirect declared names, using a **fixed canonical hostname** in the destination URL.

### 9.6. "A successful TLS handshake means Host is valid"

TLS proves the client shook hands with the selected server's certificate and TLS policy; HTTP Host arrives later and can differ from SNI. In systems supporting HTTP/2, a connection can also carry multiple valid authorities under reuse rules. Inspect TLS, HTTP routing, and application policies separately.

### 9.7. "404/444 proves Nginx never touched the backend"

To confirm, log `$upstream_addr`/`$upstream_status`. A `404` can come from either the backend or Nginx. With `444` returned by a default server before `proxy_pass`, requests normally do not reach the backend, but rely on logs/traces to confirm the specific path.

### 9.8. "Syntactically valid config means behaviorally correct config"

`nginx -t` validates syntax, contexts, and certain required resources; it does not simulate all possible Host/SNI requests and does not verify domain DNS, backends, or all app policies. Combine **nginx -T**, **curl with proper Host/SNI**, access logs, and error logs.

## 10. Applied scenarios

### Scenario A: app server becomes catch-all after adding a virtual host

You add `app.example.test` before `api.example.test`. Neither server declares `default_server`. After deploy, IP scanners see app content even when clients send `Host: scanner.example.test`. Fix: create a default server with `listen ... default_server` and explicit rejection behavior, then re-verify with `curl -H 'Host: scanner.example.test'`.

### Scenario B: HTTP is blocked but HTTPS still returns the app certificate

You configure a catch-all only on 80. Clients arriving on 443 without SNI still see the app certificate or complete handshakes with a wrong-host certificate. Fix: audit the 443 listener, default TLS server, and `ssl_reject_handshake`/fallback certificate policy. Test using hostname in URL with `curl --resolve` or `openssl s_client`.

### Scenario C: migrating from CDN to Nginx exposes a Host error

The CDN previously always forwarded the canonical hostname, whereas the new proxy sends `Host` as the backend IP or an internal name. Requests fall into default 444. Do not delete the default server to "rescue" requests; fix Host forwarding on the authenticated proxy layer, while verifying permitted domains and what header the backend expects.

### Scenario D: redirecting unknown domain to that unknown domain

A default virtual host uses `return 301 https://$host$request_uri;`. When a client sends `Host: random.example.test`, Nginx returns `Location: https://random.example.test/...`. To redirect valid names to the main site, place redirects on the matching `server_name` blocks using a fixed target name; for unknown names, reject with the default server.

### Scenario E: two IP addresses on the same port with wrong default

A machine has multiple IPs serving different tenants. One virtual host uses `listen <IP_A>:8080`, while others use `listen <IP_B>:8080`. A default config on one IP group does not govern requests arriving at the other. Read `nginx -T`, identify which address receives requests, and set defaults per listen group needing protection.

## 11. Self-check exercises

1. Two `server` blocks share `listen 8080`, neither declaring `default_server`. Which block handles `Host: other.example.test`? What could change when adding an included file?
2. Why is `server_name _;` not a wildcard? If you only add that line to the last server, is it guaranteed to block unknown Host requests?
3. A machine serves both IPv4 and IPv6 on 8080. Which listeners must you check to ensure unmatched requests are handled across both address families?
4. Distinguish client outcomes of `return 404;` vs. `return 444;`. Why might `curl` report "Empty reply from server" in the second case?
5. When a client sends SNI `app.example.test` and HTTP Host `other.example.test`, at which stage is the certificate usually decided? What steps decide the subsequent HTTP response?
6. Why is `curl -H 'Host: app.example.test' https://127.0.0.1:8443/` insufficient to test SNI? Write a command using `--resolve` to keep the hostname in the URL while connecting to `127.0.0.1`.
7. A public API is proxied by Nginx via `proxy_pass`. Without a separate default server, what bug can happen when a bot sends an undeclared Host? Which log variables prove whether the request reached the upstream?
8. A default server config returns `return 301 https://$host$request_uri;`. Analyze the risk and rewrite it to redirect only `app.example.test`/`www.app.example.test` to the canonical domain.
9. Nginx reports `a duplicate default server` when running `nginx -t`. Which part of the configuration will you read to find the conflict? Why does having different `server_name` values not resolve this error?
10. State why **a valid Host does not mean the client is authenticated**, and propose at least one suitable mechanism when the backend contains internal APIs.

In practice, cross-check every test case against four facts: **listener IP:port**, **SNI (if any)**, **HTTP Host/authority**, and **actual virtual host in logs**. That separation accurately explains both request routing and handling of unexpected domain names.
