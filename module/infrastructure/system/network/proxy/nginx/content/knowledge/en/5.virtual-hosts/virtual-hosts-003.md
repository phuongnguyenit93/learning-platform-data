# How server_name Matches Exact Names, Wildcards, and Regular Expressions

An Nginx machine can serve multiple websites and APIs on the same IP address and port. For example, `shop.example.test`, `api.example.test`, and `docs.example.test` may all point to port 443 of the same reverse proxy, yet each domain requires separate TLS rules, `location` blocks, static content, upstreams, and logs. Nginx handles **virtual host** selection using `server` blocks; the `server_name` directive specifies which **host names** that block accepts.

This lesson belongs to the **Virtual host** chapter of the `NETWORK_PROXY_NGINX` module, where you practice configuring Nginx as a web server and reverse proxy with `server`, `location`, `upstream`, load balancing, and TLS/HTTPS; this knowledge also supports deploying caching, WebSocket, gRPC, access control, rate limiting, logging, and error handling. The focus here is **server selection priority when domain names match exact names, wildcards, or regex**, along with testing methods to avoid sending requests to the wrong backend.

After studying, you will be able to:

- Explain why Nginx selects the **group of `server` blocks by listening IP address/port first**, and only then matches names.
- Predict the selected virtual host when multiple `server_name` entries could match the same hostname.
- Write exact names, leading/trailing wildcards, the `.example.test` form, and regex starting with `~` properly.
- Distinguish `server_name`, `default_server`, `Host`/`:authority`, TLS SNI, and `location`.
- Use `nginx -t`, `nginx -T`, `curl -H Host`, `curl --resolve`, and access logs to verify configurations.

## 1. Virtual host selection is a step before location selection

An `http` block can contain multiple `server` blocks:

```nginx
http {
    server {
        listen 80;
        server_name shop.example.test;
        # Serve the storefront website
    }

    server {
        listen 80;
        server_name api.example.test;
        # Forward requests to the API backend
    }
}
```

When a request arrives at Nginx, there are two distinct decisions:

1. **Select the virtual host:** Nginx checks the listening socket/address corresponding to the request, then picks the `server` block matching the hostname.
2. **Select how to handle the URI:** once the `server` context is determined, Nginx evaluates `location` blocks and related directives, then serves a file, responds directly, or uses `proxy_pass`/`grpc_pass` to forward to a backend.

```mermaid
flowchart TD
    A["Client sends request"] --> B["Select matching IP:port / listen"]
    B --> C{"Matching server_name?"}
    C -->|Yes| D["Select server by name priority order"]
    C -->|No| E["Use default server of that listen"]
    D --> F["Select location by URI"]
    E --> F
    F --> G{"Handling method"}
    G --> H["Serve static file"]
    G --> I["Reverse proxy to upstream"]
    G --> J["return / rewrite / block access"]
```

A request to `shop.example.test/api/orders` can be matched via `server_name shop.example.test;`, and only then matched against `location /api/`. Therefore, **`server_name` is not used to match URI paths**, and `location` does not decide which hostnames the server accepts.

### 1.1. Address and port are the first filter

The following two blocks have the same `server_name` but listen on different ports:

```nginx
server {
    listen 8080;
    server_name shop.example.test;
    return 200 "shop on port 8080\n";
}

server {
    listen 8081;
    server_name shop.example.test;
    return 200 "shop on port 8081\n";
}
```

A request arriving on port 8080 will not be served by the block listening **only** on port 8081, even though the hostname is identical.

If a configuration contains `listen 127.0.0.1:8080;`, `listen 192.0.2.10:8080;`, or IPv4/IPv6 sockets, Nginx must also evaluate the address receiving the connection. In the subsequent examples, to clearly demonstrate name matching order, all virtual hosts use the **same `listen 8080;`**, and we assume Nginx receives requests on that socket.

## 2. Official priority order of server_name

When multiple virtual hosts belong to the same listening address/port group and a hostname matches multiple patterns, Nginx prioritizes in this order:

1. **Exact name**: matches the full hostname.
2. **Wildcard starting with `*`**: selects the **longest** matching pattern, e.g., `*.example.test`.
3. **Wildcard ending with `*`**: selects the **longest** pattern, e.g., `api.*`.
4. **Regular expression (regex)**: uses the **first matching regex** in order of appearance in the relevant configuration.
5. **No match**: uses the **default server** for the corresponding address/port.

```mermaid
flowchart TD
    S["Hostname identified within listen group"] --> E{"Matches exact name?"}
    E -->|Yes| E1["Select exact server"]
    E -->|No| W1{"Matches wildcard starting with *?"}
    W1 -->|Yes| W1A["Select longest wildcard pattern"]
    W1 -->|No| W2{"Matches wildcard ending with *?"}
    W2 -->|Yes| W2A["Select longest wildcard pattern"]
    W2 -->|No| R{"Any regex matches?"}
    R -->|Yes| RA["Select first matching regex"]
    R -->|No| D["Select default server"]
```

**Important consequence:** there is no rule where regex is "more flexible" and thus takes precedence over wildcards. A regex may match very specifically character-by-character, yet if the hostname simultaneously matches a wildcard, **the wildcard still wins**.

Example table:

| Client requested Host | Potentially matching patterns | Winning server |
| --- | --- | --- |
| `shop.example.test` | `shop.example.test`, `*.example.test`, regex `~^shop\.example\.test$` | Exact `shop.example.test` |
| `news.example.test` | `*.example.test`, regex `~^news\.example\.test$` | Wildcard starting with `*` |
| `api.example.test` | `*.example.test`, `api.*`, other regex if any | `*.example.test` (leading wildcard precedes trailing wildcard) |
| `api.other.test` | `api.*` | Wildcard ending with `*` |
| `admin-27.lab.test` | Numeric regex and general regex for `admin-*` | **First** matching regex |
| `unknown.other.test` | No matching patterns | Default server of the listen |

One more detail: "longest" in the two wildcard groups means prioritizing **a more specific matching name pattern**, not picking by the order `server` blocks are written in the file. For regex, configuration order **is the deciding factor when multiple patterns match**.

## 3. Exact names: predictable and highest priority

Example:

```nginx
server {
    listen 8080;
    server_name api.example.test;
    return 200 "exact: api.example.test\n";
}
```

`api.example.test` is an exact name. It does not implicitly include:

- `www.api.example.test`;
- `staging.api.example.test`;
- `api.other.test`;
- `example.test`.

To have one virtual host handle multiple exact names, place them on the same directive or multiple `server_name` directives inside that block according to supported syntax:

```nginx
server {
    listen 8080;
    server_name example.test www.example.test shop.example.test;
    return 200 "shared site\n";
}
```

This is one `server` with three valid names, **not three independent virtual hosts**. Names not listed in `server_name` and not matching a wildcard/regex will be handled by another matching server or the default server.

Standard hostnames are matched case-insensitively. In practice, writing domains in lowercase makes management easier. For internationalized domain names (IDN), configs and tools may need the appropriate ASCII/Punycode form; check how clients actually send the name.

### 3.1. Exact beats wildcard even if the wildcard is declared first

```nginx
server {
    listen 8080;
    server_name *.example.test;
    return 200 "wildcard\n";
}

server {
    listen 8080;
    server_name api.example.test;
    return 200 "exact\n";
}
```

When sending `Host: api.example.test`, Nginx picks the **exact server**, even though it appears **after** the wildcard. Swapping the order of these two blocks does not change the result for exact vs. wildcard.

### 3.2. What to avoid: duplicate exact names on the same listen

If two `server` blocks attempt to declare `server_name api.example.test;` on the same address/port, Nginx may emit a warning like `conflicting server name ... ignored`. Do not rely on file ordering to try to "randomly split" requests between two blocks; load balancing must be configured at the `upstream` layer or via an appropriate mechanism.

When wanting multiple applications under the same domain, typically use **one virtual host** and different `location` blocks:

```nginx
server {
    listen 8080;
    server_name api.example.test;

    location /users/ {
        proxy_pass http://127.0.0.1:9001;
    }

    location /orders/ {
        proxy_pass http://127.0.0.1:9002;
    }
}
```

## 4. Wildcard starting with *: matching subdomains

Most common pattern:

```nginx
server {
    listen 8080;
    server_name *.example.test;
    return 200 "wildcard-subdomains\n";
}
```

This pattern can match:

- `www.example.test`;
- `api.example.test`;
- `blue.apps.example.test` (Nginx wildcards can match multiple labels on the left).

However, it **does not match `example.test`** when using the `*.example.test` form. To accept the root domain as well, add the exact name:

```nginx
server_name example.test *.example.test;
```

Or use the special syntax starting with a dot:

```nginx
server_name .example.test;
```

In `server_name`, `.example.test` is a special wildcard name form, equivalent to accepting **`example.test` and `*.example.test`**. It is not a hostname string starting with a dot that the client must send.

### 4.1. Wildcards with a longer fixed part take priority

```nginx
server {
    listen 8080;
    server_name *.example.test;
    return 200 "broad wildcard\n";
}

server {
    listen 8080;
    server_name *.svc.example.test;
    return 200 "svc-specific wildcard\n";
}
```

For `db.svc.example.test`, both wildcards match; Nginx chooses `*.svc.example.test` because the fixed part is longer. For `www.example.test`, only `*.example.test` matches.

### 4.2. Wildcards must be in valid positions and on label boundaries

Valid forms for wildcard `server_name`:

```nginx
server_name *.example.test;
server_name .example.test;
server_name api.*;
```

The following forms **are not valid wildcards under `server_name` rules**:

```nginx
# Examples NOT to use as real config:
# server_name www.*.example.test;
# server_name *example.test;
# server_name api*;
# server_name *;
```

Nginx requires the `*` of a wildcard server name to be at the start or end, on dot boundaries. If you need to match complex patterns like `api-<number>.example.test` or a middle segment, use **regex**. Do not use `*` as an arbitrary glob in any position.

## 5. Wildcard ending with *: matching different suffixes

Example:

```nginx
server {
    listen 8080;
    server_name api.*;
    return 200 "wildcard-suffix\n";
}
```

The pattern `api.*` can match `api.example.test`, `api.other.test`, and matching names starting with `api.`. It should not be interpreted as a validation formula for all legitimate domains; it is only a virtual host selection pattern. You still must manage DNS, certificates, access permissions, and application rules.

When you have both:

```nginx
server_name *.example.test;
```

and in another server:

```nginx
server_name api.*;
```

then `api.example.test` matches both. **The leading wildcard `*.example.test` takes precedence**, even though `api.*` may seem more focused on the `api` label. Conversely, `api.other.test` only matches `api.*` in this example.

Within the same trailing-`*` wildcard group, the longer pattern wins when both match:

```nginx
server_name mail.*;
# compared to another server:
server_name mail.internal.*;
```

For `mail.internal.test`, `mail.internal.*` is more specific and gets selected.

## 6. Regex: flexible, but lower priority than exact and wildcard

When you need domains with numbers, tenant groups, specific labels, or complex rules, `server_name` supports **regular expressions**. For Nginx to recognize a pattern as regex, it must start with the `~` character:

```nginx
server {
    listen 8080;
    server_name ~^admin-[0-9]+\.lab\.test$;
    return 200 "admin-numbered\n";
}
```

The pattern above accepts `admin-1.lab.test` and `admin-27.lab.test`; it does not accept `admin-dev.lab.test`.

Meaning of components:

| Component | Meaning |
| --- | --- |
| `~` | Tells `server_name` that what follows is a regex |
| `^` | Start of hostname string |
| `admin-` | Fixed prefix |
| `[0-9]+` | One or more digits |
| `\.` | A **literal** dot (an unescaped regex dot has a broader meaning) |
| `lab\.test` | Fixed domain portion |
| `$` | End of hostname string |

You should use `^` and `$` to force matching the entire intended name. An unanchored regex may unintentionally accept a longer hostname or one containing the substring in an unexpected place.

### 6.1. Regexes are evaluated in order; the first match wins

```nginx
# Server 1: narrow pattern
server {
    listen 8080;
    server_name ~^admin-[0-9]+\.lab\.test$;
    return 200 "regex: numeric-admin\n";
}

# Server 2: broad pattern
server {
    listen 8080;
    server_name ~^admin-.*\.lab\.test$;
    return 200 "regex: any-admin\n";
}
```

In this example, no exact/wildcard matches those `admin-*.lab.test` hostnames:

| Host | Server 1 regex? | Server 2 regex? | Result |
| --- | --- | --- | --- |
| `admin-27.lab.test` | Yes | Yes | Server 1, because its regex appears first |
| `admin-dev.lab.test` | No | Yes | Server 2 |
| `admin.lab.test` | No | No | Default server if no other pattern exists |

If Server 2 is moved before Server 1, `admin-27.lab.test` will go to **Server 2** because the broad regex matches first. This contrasts with exact/wildcard: file order only decides **among multiple matching regexes**, after higher-priority groups have all failed to match.

When virtual hosts are split across multiple `include` files, check **the actual configuration order Nginx loads**. Do not guess regex order merely from how files appear in a file manager; inspect `nginx -T` and manage the include structure consistently.

### 6.2. Wildcards can "shadow" regexes

Suppose the configuration is:

```nginx
server {
    listen 8080;
    server_name *.example.test;
    return 200 "wildcard\n";
}

server {
    listen 8080;
    server_name ~^admin-[0-9]+\.example\.test$;
    return 200 "regex\n";
}
```

A request for `admin-27.example.test` **is always caught by the wildcard `*.example.test` before the regex** in this listen group. Swapping the two blocks will not make the regex win.

If you need to reserve a specific hostname, declare an **exact name**. If you need to classify multiple dynamic hostnames with regex, design the wildcard scope so it does not cover them, or handle branching inside the same server with an appropriate mechanism instead of expecting regex to override wildcard priority.

### 6.3. Regex captures and practical usage

Regexes can use **named captures** to extract part of the hostname:

```nginx
server {
    listen 8080;
    server_name ~^(?<tenant>[a-z0-9-]+)\.apps\.lab\.test$;

    default_type text/plain;
    return 200 "tenant=$tenant\n";
}
```

For `blue.apps.lab.test`, the `$tenant` variable in the request has the value `blue`. This example explains the mechanism; it does not mean Nginx automatically authenticates tenants or routes to the authorized backend.

**Do not** use a client-supplied hostname directly to construct file paths containing private data or arbitrary upstream addresses without allowlists, authentication, and access control. If using named captures for multi-tenant routing, restrict character patterns, verify tenancy in the application, and define a trusted mapping.

Some regexes containing special characters like `{` and `}` may need to be placed in quotes so the config parser does not treat them as block syntax. Always run `nginx -t` after writing patterns.

## 7. Default server: where unmatched names are handled

`default_server` is a parameter of **`listen`**, not a name inside `server_name`:

```nginx
server {
    listen 8080 default_server;
    server_name _;
    return 404;
}
```

Key things to remember:

- The default server is determined **per listen address/port**. There can be separate defaults for IPv4/IPv6 or different destination addresses.
- If no block on an address/port specifies `default_server`, Nginx uses **the first server declared** for that address/port as default.
- `server_name _;` simply declares a literal name rarely valid as a hostname; the `_` character **is not a magic wildcard**. It is `listen ... default_server` that makes this block catch unmatched requests.
- Nginx does not allow two competing `default_server` settings on the same address/port; `nginx -t` will fail with an error.
- If a hostname does not match, Nginx does not "automatically fall back to the closest-looking server": the outcome depends on the selected default server.

### 7.1. Requests missing Host or with unexpected Host

In HTTP/1.1, `Host` is a required header per protocol; malformed requests may be rejected by Nginx with `400` before you see the default server's response. A **valid request with a non-matching hostname** is the easiest way to test the default server.

Nginx also supports an empty name `server_name "";` to handle missing server names in applicable situations (such as HTTP/1.0 clients sending no Host). This is a separate name-matching mechanism; do not rely on omitting Host in HTTP/1.1 curl to prove requests always hit default.

### 7.2. From catch-all virtual host to access control

A default server returning 404 avoids situations where an unmatched hostname still receives content from whichever site happens to appear first in the configuration. Depending on policy, the default server can return another status or use `return 444;` so Nginx closes the connection without sending an HTTP response (`444` is an Nginx-specific mechanism). When you want clients to see a clear HTTP status code in a lab, use `404` for easier inspection.

A default server **does not replace** authentication, ACLs, or application Host-header safety policies. Requests with a Host matching a virtual host must still pass through the corresponding access control layer.

## 8. Complete example: observing which server Nginx picks

Place the following blocks inside the `http` context, for example in a `conf.d/vhosts-lab.conf` file included by `nginx.conf` inside `http`. The entire example uses **HTTP port 8080**, requiring no TLS certificates in the lab.

```nginx
# 1. Default
server {
    listen 8080 default_server;
    server_name _;
    add_header X-Selected-VHost "default" always;
    return 200 "default\n";
}

# 2. Exact
server {
    listen 8080;
    server_name shop.example.test;
    add_header X-Selected-VHost "exact-shop" always;
    return 200 "exact-shop\n";
}

# 3. Wildcard starting with *
server {
    listen 8080;
    server_name *.example.test;
    add_header X-Selected-VHost "wildcard-prefix" always;
    return 200 "wildcard-prefix\n";
}

# 4. Wildcard ending with *
server {
    listen 8080;
    server_name api.*;
    add_header X-Selected-VHost "wildcard-suffix" always;
    return 200 "wildcard-suffix\n";
}

# 5. Narrow regex
server {
    listen 8080;
    server_name ~^admin-[0-9]+\.lab\.test$;
    add_header X-Selected-VHost "regex-numeric" always;
    return 200 "regex-numeric\n";
}

# 6. Broad regex
server {
    listen 8080;
    server_name ~^admin-.*\.lab\.test$;
    add_header X-Selected-VHost "regex-general" always;
    return 200 "regex-general\n";
}
```

In a real config file, do not place these lab blocks with colliding names and ports against existing virtual hosts without understanding the impact. This sample demonstrates **server selection** using the `X-Selected-VHost` header and static response bodies, so no backend needs to be running.

Expected results:

| Host sent to Nginx | `X-Selected-VHost` | Explanation |
| --- | --- | --- |
| `shop.example.test` | `exact-shop` | Exact beats `*.example.test` |
| `docs.example.test` | `wildcard-prefix` | Matches leading wildcard |
| `api.example.test` | `wildcard-prefix` | Matches both `*.example.test` and `api.*`; leading wildcard has higher priority |
| `api.other.test` | `wildcard-suffix` | Matches `api.*` |
| `admin-7.lab.test` | `regex-numeric` | Both regexes match; first regex wins |
| `admin-dev.lab.test` | `regex-general` | Only broad regex matches |
| `example.test` | `default` | `*.example.test` does not include the apex domain |
| `unknown.other.test` | `default` | No pattern matches |

If you try replacing `server_name *.example.test;` with `server_name .example.test;`, the hostname `example.test` will also be handled by that wildcard server (unless an exact or higher-priority configuration exists).

### 8.1. Using curl to test without real DNS

With the lab Nginx running on `127.0.0.1:8080`:

```bash
# Exact
curl -i -H 'Host: shop.example.test' http://127.0.0.1:8080/

# Leading wildcard
curl -i -H 'Host: docs.example.test' http://127.0.0.1:8080/

# Trailing wildcard
curl -i -H 'Host: api.other.test' http://127.0.0.1:8080/

# Regex
curl -i -H 'Host: admin-7.lab.test' http://127.0.0.1:8080/

# Default
curl -i -H 'Host: unknown.other.test' http://127.0.0.1:8080/
```

Observe the `X-Selected-VHost` response header and body. When encountering an unexpected result, verify the exact Nginx instance/port, check all other servers in the config, and read `nginx -T` to see the effective ordering.

### 8.2. Do not confuse DNS with server_name

DNS only helps the client **find an IP**. Nginx does not automatically use DNS records to decide which `server` block to pick; it parses host name information in the request and matches it against the configuration of the socket receiving the connection. Using `curl -H 'Host: ...'` via the loopback IP is a way to test HTTP `server_name` rules without creating DNS records.

If DNS points to the right IP but Nginx returns the wrong site, you still need to check `listen`, `server_name`, default server, and Host/`:authority`. Conversely, if server selection works with curl in the lab but an external browser cannot connect, check DNS, firewall, port mapping, and networking before concluding the server name config is wrong.

## 9. TLS/HTTPS: SNI happens before HTTP Host

On port 443, there are **two names** that can appear at different steps:

1. **TLS SNI (Server Name Indication)**: the client typically sends the target name when starting the TLS handshake so Nginx can pick the appropriate TLS context/certificate before reading the HTTP request.
2. **HTTP Host** (HTTP/1.1) or **`:authority`** (HTTP/2): the name information in the HTTP request, used to select the virtual host handling HTTP.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx :443
    Note over C,N: TCP connection established
    C->>N: TLS ClientHello, SNI = shop.example.test
    N-->>C: Certificate selected by TLS/SNI context
    Note over C,N: TLS handshake completes
    C->>N: HTTPS request: Host / :authority = shop.example.test
    N-->>C: Process request per HTTP server/location
```

**The certificate is sent during the TLS handshake before Nginx receives HTTP Host.** Therefore, changing `-H 'Host: ...'` in an HTTPS request **does not change the SNI the client uses** when initiating TLS; changing only Host may cause you to receive the wrong certificate or encounter discrepancies between the TLS server and HTTP virtual host.

Some setups also enforce consistency checks between SNI, authority/Host, and virtual host, potentially rejecting mismatched requests (such as `421 Misdirected Request` in relevant scenarios). Do not assume every request whose Host differs from SNI will still be served by Nginx.

### 9.1. Multi-name HTTPS pattern

```nginx
# Illustrating two HTTPS virtual hosts sharing a listen.
server {
    listen 443 ssl;
    server_name shop.example.test;

    ssl_certificate     /etc/nginx/certs/shop-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/shop-privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:8081;
        proxy_set_header Host $host;
    }
}

server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate     /etc/nginx/certs/api-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/api-privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:8082;
        proxy_set_header Host $host;
    }
}
```

Certificate paths are illustrative, not files present on every machine. In practice, the certificate must be valid for **the hostname the client accesses**. Wildcard certificates such as `*.example.test` follow TLS/X.509 name-matching rules: **do not assume it matches an arbitrary number of subdomain levels like Nginx's `server_name` wildcard**. For example, a `*.example.test` certificate normally covers `api.example.test`, but does not automatically cover `x.y.example.test` or the apex `example.test`.

### 9.2. Using curl --resolve to test SNI and HTTP host consistently

```bash
# Assume the Nginx HTTPS lab listens on 127.0.0.1:443
# The name in the URL determines SNI and HTTP name; --resolve specifies target IP.
curl -v \
  --resolve shop.example.test:443:127.0.0.1 \
  https://shop.example.test/

curl -v \
  --resolve api.example.test:443:127.0.0.1 \
  https://api.example.test/
```

For HTTPS, use a certificate trusted by the client or the `--cacert` option pointing to the lab CA. Only use `-k` to temporarily skip certificate checks in a lab when you clearly know why; skipping certificate verification does not reflect a secure production HTTPS state.

To inspect SNI/certificate directly, you can use:

```bash
openssl s_client \
  -connect 127.0.0.1:443 \
  -servername shop.example.test \
  -showcerts
```

Observe the returned certificate and compare it with the intended hostname. You still need to check the HTTP response separately with curl because `openssl s_client` at this step mainly verifies the TLS handshake.

## 10. Observing Host, selected server name, and TLS hostname

Nginx provides useful variables for logging:

| Variable | Main meaning | Reading notes |
| --- | --- | --- |
| `$http_host` | Value of the received HTTP `Host` header (if present) | May contain port; reflects client request data |
| `$host` | Host name determined by Nginx, prioritized from request line, then Host, finally matching server name | Not always byte-for-byte identical to `$http_host`; typically excludes port |
| `$server_name` | Name of the virtual server handling the request per config | Not synonymous with client-supplied Host; for multi-name servers it is only the representative config name |
| `$ssl_server_name` | TLS SNI name sent by the client, if present | May be empty on plain HTTP or TLS clients without SNI |
| `$server_port` | Port of the server receiving the request | Used to correlate `listen` group |
| `$upstream_addr` | Backend selected when request has an upstream | No upstream value for directly returned responses |

Log example placed inside `http`:

```nginx
log_format vhost_trace
    'remote=$remote_addr port=$server_port '
    'host="$http_host" effective_host="$host" '
    'selected="$server_name" sni="$ssl_server_name" '
    'status=$status uri="$request_uri" upstream="$upstream_addr"';

access_log /var/log/nginx/vhost-trace.log vhost_trace;
```

If using the config above, inspect differences between the `host` provided by the client and the `selected` server Nginx actually used. For regex servers, the value of `$server_name` may be the declared name/pattern; do not rely on it to replace full reasoning about matching groups, especially when multiple names are used in one server.

This is an illustrative log example, not standard output from any specific system:

```text
remote=127.0.0.1 port=8080 host="shop.example.test" effective_host="shop.example.test" selected="shop.example.test" sni="" status=200 uri="/" upstream="-"
remote=127.0.0.1 port=8080 host="unknown.other.test" effective_host="unknown.other.test" selected="_" sni="" status=200 uri="/" upstream="-"
```

On the second line, `selected="_"` **does not prove the underscore is a wildcard**; it simply shows the request was handled by the default server named `_` in the example configuration.

Note that logs can record client-supplied hostnames, which **are not a trusted source**. If using hostnames to build redirects, cache keys, or multi-tenant routing, restrict valid domains and design a clear trust boundary.

## 11. Reverse proxy example: server_name selects virtual host, upstream selects backend

The two destination-selection mechanisms are independent tasks:

- `server_name`: selects which **Nginx server block** accepts requests for which domain.
- `upstream` and `proxy_pass`: after the server/location is chosen, Nginx selects which **backend** processes the request.

```mermaid
flowchart LR
    C["Client"] -->|"Host: api.example.test"| N["Nginx listen :8080"]
    N -->|"exact server_name"| L["server api.example.test<br/>location /api/"]
    L -->|"proxy_pass"| U["upstream api_pool"]
    U --> B1["Backend :9001"]
    U --> B2["Backend :9002"]
```

Configuration example inside the `http` context:

```nginx
upstream api_pool {
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
    keepalive 16;
}

server {
    listen 8080;
    server_name api.example.test;

    access_log /var/log/nginx/api-access.log combined;

    location /api/ {
        proxy_pass http://api_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /health {
        default_type text/plain;
        return 200 "nginx-api-ok\n";
    }
}

server {
    listen 8080;
    server_name static.example.test;
    root /srv/nginx-lab/public;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

In this example:

- Request `Host: api.example.test`, `URI: /api/users` goes through `location /api/` of the API virtual host. Nginx picks a backend from `upstream api_pool`.
- Request `Host: static.example.test`, `URI: /index.html` is served from the static virtual host's document root.
- Request `Host: api.example.test`, `URI: /health` is returned directly by Nginx without opening an upstream connection for that request.
- Adding a backend to `api_pool` **does not alter the `server_name` matching algorithm**.

With WebSocket, gRPC, or caching, `location` configurations and corresponding directives may differ (`proxy_set_header Upgrade`, `grpc_pass`, `proxy_cache`); virtual host selection still follows the listen/server_name selection sequence. A shared wildcard server can route requests to multiple different backends, but domain and routing rules still must be clearly defined to avoid routing based on uncontrolled Host headers.

## 12. Common mistakes when using exact, wildcard, and regex

| Symptom | Possible cause | Verification and fix |
| --- | --- | --- |
| `example.test` falls into default server, while `www.example.test` works | Only `*.example.test` declared, missing apex | Add exact `example.test` or use `.example.test` per intent |
| Regex for `admin-27.example.test` is never selected | Wildcard `*.example.test` matched first | Check priority; use exact/narrow wildcard scope or unify logic |
| `api.example.test` hits wildcard instead of `api.*` | Leading `*` wildcard precedes trailing `*` wildcard | Inspect overlapping patterns; add exact if needed |
| Two regexes match, but request enters unintended server | Broad regex loaded before narrow regex | Inspect `nginx -T`; order regexes explicitly |
| Added `conf.d/z.conf` but requests still hit old site | File not included, not reloaded, or higher-priority exact/wildcard exists | `nginx -T`, `nginx -t`, check other `server_name` entries |
| Warning `conflicting server name ... ignored` | Duplicate name declared on the same listen | Remove duplicate, consolidate URIs into locations, or change domain |
| Wrong domain still returns main site content | No explicit `default_server`; first server becomes default | Declare explicit default with desired response |
| HTTP lab works but HTTPS returns wrong certificate | SNI, cert/key pair, or default TLS server mismatch | `curl --resolve`, `openssl s_client -servername`, check `listen 443 ssl` |
| Changing Host with `-H` on HTTPS behaves differently from HTTP | HTTP Host differs from SNI/TLS handshake | Test SNI separately, use `--resolve` with hostname in URL |
| `server_name api.example.test` does not accept requests on another port | `listen` does not include the receiving address/port | Check port/IP, IPv4/IPv6, socket/container mapping |
| Backend receives unexpected Host | `proxy_set_header Host`, upstream, or default proxy behavior | Check request headers at backend, distinguish `$host` and `$proxy_host` |
| Redirect points to wrong domain or is affected by unknown Host | Building redirect URL directly from client Host data | Use fixed canonical domain or valid domain allowlist |

## 13. Step-by-step deployment and verification workflow

Practical sequence for a new site:

1. **Inspect existing config:** identify the target instance and `listen` groups. Read active config via `nginx -T`, looking for exact/wildcard/regex entries that could match the new domain.
2. **Choose naming method:** prefer exact for known domains; wildcard for subdomain groups; regex only when a specific dynamic pattern is required.
3. **Define the default server:** have `default_server` for controlled addresses/ports; pay attention to IPv4 and IPv6.
4. **Set `server_name` first, `location` second:** verify selecting the right server block before attaching `proxy_pass`, caching, WebSocket/gRPC, and security.
5. **Verify TLS SNI separately:** if using HTTPS, ensure the certificate covers actual names, both apex and required subdomain levels.
6. **Inspect logs:** compare `$http_host`, `$host`, `$server_name`, and `$ssl_server_name`, alongside status codes and backends.
7. **Check syntax and apply:** run `nginx -t` first, then reload using the appropriate method for the instance; re-test representative hostnames and unmatched hostnames.

Common commands:

```bash
nginx -v
sudo nginx -t
sudo nginx -T

# Only when config is valid and targeting the right instance:
sudo nginx -s reload
```

On machines using systemd, the workflow can use `sudo systemctl reload nginx` instead of direct signal commands; containers require the appropriate reload mechanism inside the orchestration system. Do not treat reload as a substitute for syntax checking.

## 14. Self-practice questions and answers

**Question 1.** On the same `listen 8080`, there are `server_name api.example.test;` and `server_name *.example.test;`. When `Host: api.example.test`, which server is chosen?

**Answer:** Exact `api.example.test` always takes precedence over wildcard.

**Question 2.** Only `server_name *.example.test;` is configured. Does the root domain `example.test` match? What is a concise way to accept both apex and subdomains?

**Answer:** No. Use `server_name example.test *.example.test;` or the special syntax `server_name .example.test;` depending on how you organize configs.

**Question 3.** There are `server_name *.example.test;` and `server_name api.*;` in two different servers, sharing `listen 8080`. Where does `api.example.test` go?

**Answer:** Into the server with `*.example.test`, because a wildcard starting with `*` takes precedence over a wildcard ending with `*`.

**Question 4.** Two regexes `~^admin-.*\.lab\.test$` and `~^admin-[0-9]+\.lab\.test$` can both match `admin-10.lab.test`. If the broad regex is declared first, which server wins?

**Answer:** The broad regex is selected first. For regex, configuration order decides when multiple patterns match, provided no exact/wildcard matches.

**Question 5.** Why is `server_name _;` not enough to create a catch-all?

**Answer:** `_` is only a declared name; unmatched requests are still handled by the **listen's default server**. Use `listen ... default_server;` to explicitly designate the server catching remaining requests.

**Question 6.** You run `curl -H 'Host: api.example.test' https://127.0.0.1/` and get the wrong certificate. Can you conclude `server_name api.example.test` is broken?

**Answer:** Not yet. TLS SNI is sent during the handshake before HTTP Host is processed; an IP-based URL may not send the API name as SNI. Use `curl --resolve api.example.test:443:127.0.0.1 https://api.example.test/` to test URL name/SNI/Host consistently.

**Question 7.** Nginx returns 200 from `/health` on `api.example.test`, while `/api/users` returns 502. Is this definitely a `server_name` error?

**Answer:** No. If the same virtual host was already selected properly, `/health` can return directly while `/api/users` requires connecting to an upstream and may hit backend/network/timeout errors. Distinguish server selection from location handling and backend issues.

**Question 8.** There are two leading wildcards `*.example.test` and `*.svc.example.test`. Which one matches `db.svc.example.test`?

**Answer:** Both can match, but `*.svc.example.test` is longer so it takes precedence.

## 15. Operational takeaways

When analyzing why a hostname goes to the wrong virtual host, ask **which address/port Nginx receives the request on**, then check in order: **exact → longest leading wildcard → longest trailing wildcard → first regex → default server**. If the right server is selected but the response is wrong, move on to check `location`, `proxy_pass`, TLS, cache, file permissions, and the backend.

With HTTPS, also inspect **SNI and certificates** because those steps occur before HTTP. With multiple sites behind Nginx, use logs showing both the client-sent hostname and the actual handling server to detect overlapping name-matching configs. This approach keeps virtual host deployment stable, upstream management clear, and troubleshooting free from confusing `server_name` matching with URI routing or load balancing.

## References

- [Nginx — Server names](https://nginx.org/en/docs/http/server_names.html)
- [Nginx — How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html)
- [Nginx — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html)
- [Nginx — ngx_http_core_module: server_name](https://nginx.org/en/docs/http/ngx_http_core_module.html#server_name)
