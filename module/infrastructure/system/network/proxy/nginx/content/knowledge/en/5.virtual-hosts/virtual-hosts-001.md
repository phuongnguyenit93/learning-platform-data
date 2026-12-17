# Configuring `listen` by IP Address, Port, IPv4, and IPv6

In the **Virtual host** chapter of the **NETWORK_PROXY_NGINX** module, the `listen` directive specifies **the network address and port on which Nginx accepts connections** for an HTTP virtual host. This is the first step in the path from the client to Nginx, before a request is routed to a `server`, a `location` is selected, and it is potentially forwarded to an `upstream`.

The skill of configuring `listen` directly impacts deploying Nginx as a web server, reverse proxy, and load balancer; enabling TLS/HTTPS; serving WebSocket and gRPC; restricting access; logging; and isolating connection errors to backends.

After this lesson, you will be able to:

- Write `listen` for a port, an IPv4 address, an IPv6 address, or wildcard addresses.
- Distinguish between a **listening socket**, **destination address**, **port**, **Host header**, and **`server_name`**.
- Configure a virtual host to accept both IPv4 and IPv6, while selecting the right `default_server` per address/port group.
- Explain `ipv6only`, the meaning of `0.0.0.0` and `[::]`, as well as cases where access is restricted to the local machine only.
- Test configuration with `nginx -t`, inspect sockets with `ss`, and test IPv4/IPv6 traffic with `curl`.
- Identify whether an error lies in binding, DNS, firewall, TLS, virtual host, or backend.

## 1. What does `listen` do in a virtual host?

An HTTP `server` typically has three distinct components:

```nginx
http {
    server {
        listen 8080;
        server_name app.example.test;

        location / {
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

| Component | Responsibility | Question answered |
|---|---|---|
| `listen 8080;` | Selects the address/port accepting HTTP connections | Over which socket can clients connect to Nginx? |
| `server_name app.example.test;` | Specifies the virtual host name to select the matching `server` within the listening group | Which hostname does the request carry? |
| `location / { ... }` | Selects how URIs are handled inside the selected `server` | Which URI is forwarded? |
| `proxy_pass http://127.0.0.1:9000;` | Specifies where to send requests to the backend | Which service does Nginx forward the request to? |

**`listen` does not contain domain names:** a single `listen 8080;` can be used by multiple `server` blocks with different `server_name` values. Conversely, a `server` can have **multiple `listen` lines** to serve IPv4, IPv6, or multiple ports.

For Nginx to select an HTTP virtual host, there are two main tiers:

1. The **destination address and port** of the incoming connection determine the group of `server` blocks that can handle that connection.
2. Within this group, Nginx examines the host name of the request (typically the HTTP `Host` header or corresponding authority) to select `server_name`; if there is no match, the `default_server` of that address/port group is applied.

Server selection on a TLS connection includes an additional **SNI during the TLS handshake** phase before Nginx reads the HTTP request. Therefore, the TLS certificate can be selected before the `Host` header is available.

```mermaid
flowchart TD
    C["Client: initiates connection to IP:port"] --> S["Nginx accepts socket at address:port"]
    S --> P["Determine HTTP server group for listener"]
    P --> T{"TLS/HTTPS?"}
    T -->|Yes| SNI["TLS handshake: select config by SNI when available"]
    T -->|No| H["Read HTTP request and Host name"]
    SNI --> H
    H --> M{"Host matches server_name?"}
    M -->|Yes| V["Corresponding HTTP virtual host"]
    M -->|No| D["default_server of address:port"]
    V --> L["Select location and process request"]
    D --> L
```

**Note:** the diagram only summarizes key stages. Nginx can determine the server name from the request line, SNI, and the `Host` header at different stages. It should not be assumed that an arbitrary `Host` can alter every parameter applied earlier during the TLS handshake.

## 2. Basic syntax of `listen`

The `listen` directive of the HTTP core module is placed inside **HTTP `server { ... }`**:

```nginx
http {
    server {
        listen 8080;
        server_name app.example.test;
    }
}
```

Common patterns:

```nginx
listen 8080;                # All IPv4 addresses, port 8080
listen 0.0.0.0:8080;        # Explicitly all IPv4 addresses
listen 127.0.0.1:8080;      # IPv4 loopback, local only
listen 192.0.2.10:8080;     # A specific IPv4 address (documentation example)
listen [::]:8080;           # IPv6 wildcard, port 8080
listen [::1]:8080;          # IPv6 loopback
listen [2001:db8::10]:8080; # A specific IPv6 address (documentation example)
```

The address **192.0.2.10** belongs to the documentation IPv4 range and **2001:db8::10** belongs to the documentation IPv6 range. To run in production, they must be replaced with addresses **actually assigned to the machine's network interface** or corresponding network configuration.

### 2.1. Syntax components

Common general forms:

```text
listen [address][:port] [parameters...];
listen port [parameters...];
```

Nginx also accepts several other forms, including hostnames or Unix sockets, though this lesson focuses on IP and port. Parameters after the port can include `default_server`, `ssl`, `ipv6only=on|off`, `reuseport`, `bind`, `backlog=...`, `proxy_protocol`, and other options depending on version/platform.

**Note on `listen 8080;`:** in an HTTP context, specifying only a port usually corresponds to the IPv4 wildcard (`*:8080`). Do not assume it also opens IPv6; if you want explicit dual-stack, declare IPv6 separately.

### 2.2. Square brackets for IPv6 are mandatory when specified with a port

Colons `:` appear inside IPv6 addresses. Therefore, Nginx requires enclosing IPv6 addresses in square brackets to distinguish the address from the port:

```nginx
# Valid:
listen [::]:8080;
listen [::1]:8080;
listen [2001:db8::10]:8443 ssl;

# Invalid syntax / not a valid IPv6:port representation:
# listen ::1:8080;
# listen 2001:db8::10:8443;
```

Writing only `[::1]` without a port causes Nginx to default to port 80; in practice, writing the port explicitly avoids misunderstandings.

### 2.3. Table of listener meanings

| Directive | Port / destination address scope | Use case |
|---|---|---|
| `listen 8080;` | IPv4 wildcard: port 8080 | Demo HTTP application |
| `listen *:8080;` | IPv4 wildcard: port 8080 | Explicitly written wildcard |
| `listen 0.0.0.0:8080;` | All IPv4 on the machine: port 8080 | Multi-interface web server |
| `listen 127.0.0.1:8080;` | IPv4 loopback only | Local admin tools, testing |
| `listen 192.0.2.10:8080;` | Specific IPv4 | Multiple IPs serving multiple sites |
| `listen [::]:8080;` | IPv6 wildcard: port 8080 | Accept IPv6 connections |
| `listen [::1]:8080;` | IPv6 loopback only | Local IPv6 testing |
| `listen [2001:db8::10]:8080;` | Specific IPv6 | Virtual host bound to an IPv6 address |
| `listen 8443 ssl;` | HTTP over TLS on IPv4 port 8443 | Experimental HTTPS |

This table describes the meaning when the address/platform is supported and the socket opens successfully. **Wildcards do not bypass firewalls, NAT, routing, or cloud policies.**

## 3. Listening on a single address vs. all addresses

### 3.1. `0.0.0.0`: all local IPv4 addresses of the machine

```nginx
server {
    listen 0.0.0.0:8080;
    server_name app.example.test;
    return 200 "IPv4 wildcard\n";
}
```

`0.0.0.0` here is a **wildcard bind address**, not an IP that clients should type to access the site. If the machine has IPv4 addresses `10.0.0.5` and `192.168.1.20`, Nginx can accept connections to both IPs on port 8080 when the network permits.

Do not put `http://0.0.0.0:8080/` in client instructions as if it were the address of an actual server. Clients must use a routable IP or a DNS name pointing to the appropriate IP.

### 3.2. `127.0.0.1`: IPv4 loopback only

```nginx
server {
    listen 127.0.0.1:8081;
    server_name internal.example.test;
    return 200 "local only\n";
}
```

Clients **on the same host/network namespace** can connect via `127.0.0.1:8081`; clients from other machines cannot directly reach this loopback socket. This is a useful choice for internal services or lab exercises.

However, inside a **container**, `127.0.0.1` is the loopback of **that container**. Another container or the host cannot reach it by `127.0.0.1` by default. When port publishing, intermediate proxies, or network namespaces are involved, the actual path must be verified.

### 3.3. Specific IP: accept connections only to the selected address

For example, a machine has two real IPv4 addresses, one for public web and one for an internal application:

```nginx
http {
    server {
        listen 192.0.2.10:8080;
        server_name site.example.test;
        return 200 "public-address listener\n";
    }

    server {
        listen 192.0.2.20:8080;
        server_name admin.example.test;
        return 200 "admin-address listener\n";
    }
}
```

The addresses above are **example addresses**; the configuration only runs when they are replaced with IPs assigned to the machine and ports in use. Choosing separate IPs helps isolate listener endpoints, but **does not automatically provide authentication or guarantee security**: firewalls, network segmentation, TLS, and appropriate access control are still required.

### 3.4. `[::]` and `[::1]` in IPv6

- `[::]` is the IPv6 wildcard, serving a similar wildcard role to `0.0.0.0` in IPv4.
- `[::1]` is the IPv6 loopback, functionally equivalent to `127.0.0.1`.
- `[2001:db8::10]` in this lesson is only an illustrative IPv6 address.

For IPv6 to actually work, the machine and network environment must support IPv6, have the necessary addresses/routes, and have appropriate firewall rules. A hostname having an AAAA record does not mean Nginx has opened an IPv6 socket.

## 4. Configuring dual-stack IPv4 and IPv6

**Dual-stack** in this lesson means an HTTP service can be reached over both IPv4 and IPv6.

A clear and easy-to-test configuration:

```nginx
http {
    server {
        listen 8080;
        listen [::]:8080;

        server_name app.example.test;

        location / {
            return 200 "Hello IPv4/IPv6\n";
        }
    }
}
```

- `listen 8080;` accepts IPv4 connections on port 8080.
- `listen [::]:8080;` accepts IPv6 connections on port 8080.
- `server_name` allows using the same host name across both address families.
- If Nginx and the OS support it, Nginx can accept connections from IPv4-only or IPv6-only clients.

Dual-stack configuration at the listener level **does not automatically provision a public IPv6 IP, add a DNS AAAA record, or open ports on the firewall**. Each layer must be verified separately.

### 4.1. `ipv6only` and the risk of misunderstanding dual-stack

On modern Nginx versions, the `ipv6only` parameter of a wildcard IPv6 socket defaults to **`on`**:

```nginx
listen [::]:8080 ipv6only=on;
```

This indicates that the IPv6 socket accepts **IPv6**, not IPv4-mapped connections through that same IPv6 socket. Therefore, if you want to support IPv4 **and** IPv6 explicitly, use **two `listen` lines** as in the dual-stack example above.

Another option is:

```nginx
listen [::]:8080 ipv6only=off;
```

If supported by the operating system, this setting allows the wildcard IPv6 socket to also accept IPv4 connections via IPv4-mapped addresses. However, behavior depends on the platform; combining it with an IPv4 socket on the same port can cause bind conflicts. This is not the configuration to prioritize in an introductory lesson.

**Important:** `ipv6only` is a wildcard IPv6 listening socket option and can only be set within socket lifecycle limits when Nginx starts. Do not place conflicting configurations on the same listener, or assume this change will always apply cleanly via reload. Prefer the explicit two-`listen` design.

### 4.2. How do DNS A and AAAA records relate?

A dual-stack domain can have two records:

```text
app.example.test.    A      192.0.2.10
app.example.test.    AAAA   2001:db8::10
```

The IPs are examples only. DNS returns addresses so the client decides where to connect; **Nginx does not rely on A/AAAA records to automatically choose listening ports**. Listeners must match actual IP addresses on the machine or the front-end network device.

If a hostname has AAAA but Nginx/firewall does not support IPv6, some clients may encounter errors or latency when trying IPv6 before IPv4, depending on fallback mechanisms.

### 4.3. Testing IPv4 and IPv6 on loopback

You can use an easily verifiable configuration on a machine with IPv6 enabled:

```nginx
http {
    server {
        listen 127.0.0.1:8080;
        listen [::1]:8080;
        server_name app.example.test;
        return 200 "dual-loopback OK\n";
    }
}
```

After testing and loading the configuration into Nginx in the test environment:

```bash
curl -4 -H 'Host: app.example.test' http://127.0.0.1:8080/
curl -6 -g -H 'Host: app.example.test' 'http://[::1]:8080/'
```

`curl -4` and `curl -6` test the path per IP family. `-g` disables URL globbing and makes using square brackets for literal IPv6 addresses straightforward.

If the machine does not have IPv6 loopback enabled, the second test may fail even though the HTTP logic configuration is right. Check the specific error message and listener state before concluding the cause.

## 5. Multiple virtual hosts sharing the same IP and port

Multiple websites can accept connections on port 8080 of one IP address. Website selection is performed by host name.

```nginx
http {
    server {
        listen 8080;
        server_name shop.example.test;
        return 200 "SHOP\n";
    }

    server {
        listen 8080;
        server_name api.example.test;
        return 200 "API\n";
    }
}
```

Both `server` blocks listen on port 8080. When a request arrives, Nginx examines the host name to select a matching block. An unmatched name is handled by the corresponding **default server**.

Within the same address/port group, the basic server name priority order can include: exact name, most specific matching wildcard, and then regular expressions according to Nginx rules. The key point of this lesson is: **both servers must belong to the matching `listen` group before names are evaluated**.

### 5.1. `default_server` is the default for an address/port

`default_server` is declared on `listen`:

```nginx
http {
    server {
        listen 8080 default_server;
        server_name _;
        return 404 "Unknown virtual host\n";
    }

    server {
        listen 8080;
        server_name api.example.test;
        return 200 "API\n";
    }
}
```

If a client sends a request to port 8080 whose host name does not match `api.example.test`, Nginx routes the request to the server marked `default_server`.

**`server_name _;` has no special "catch all domain names" meaning.** The underscore is commonly used as an unrealistic name in fallback configs, while the default role comes from **`listen ... default_server`**.

If no `default_server` is declared for an address/port group, the first server in that group is typically used as default. Explicitly specifying `default_server` reduces dependency on `include` file ordering.

### 5.2. Default per address/port, not across all of Nginx

A machine can have different default servers:

```nginx
http {
    server {
        listen 8080 default_server;
        server_name _;
        return 404 "Unknown HTTP host\n";
    }

    server {
        listen 8443 ssl default_server;
        server_name _;
        ssl_certificate /etc/nginx/tls/default.crt;
        ssl_certificate_key /etc/nginx/tls/default.key;
        return 404 "Unknown HTTPS host\n";
    }
}
```

The configuration above only illustrates context; real certificates/keys and the TLS module are needed to run. HTTP port 8080 and HTTPS port 8443 have **separate defaults**. Separate defaults can also be set for IPv4 and IPv6 on the same port.

You cannot declare **two `default_server` directives for the same address/port group**; Nginx will report a duplicate default server configuration error.

### 5.3. Testing host selection without modifying DNS

Use `curl` with the `Host` header:

```bash
curl -v -H 'Host: shop.example.test' http://127.0.0.1:8080/
curl -v -H 'Host: api.example.test' http://127.0.0.1:8080/
curl -v -H 'Host: unknown.example.test' http://127.0.0.1:8080/
```

This checks HTTP Host routing to **IP 127.0.0.1**; it does not check whether real DNS has records yet.

A more readable option when you want the URL to contain the actual hostname is `--resolve`:

```bash
curl --resolve app.example.test:8080:127.0.0.1 \
  http://app.example.test:8080/
```

`--resolve` only maps hostname:port to an IP for this test request; it does not modify system DNS. For HTTPS, this is also useful because the hostname in the URL is used for certificate/SNI verification by default.

## 6. IP-based virtual hosts: separating listener endpoints

When there are multiple IPs on the same server, separate listeners can be placed per address:

```nginx
http {
    server {
        listen 192.0.2.10:8080 default_server;
        server_name web.example.test;
        return 200 "WEB ADDRESS\n";
    }

    server {
        listen 192.0.2.20:8080 default_server;
        server_name admin.example.test;
        return 200 "ADMIN ADDRESS\n";
    }
}
```

In principle, a request arriving at **IP 192.0.2.10:8080** belongs to the listener group for that address; it will not automatically switch to a server declared to listen only on **192.0.2.20:8080** simply because the `Host` header says `admin.example.test`.

Table illustrating server selection logic with two genuinely assigned IPs:

| Destination IP:port | HTTP Host | Expected Server |
|---|---|---|
| `192.0.2.10:8080` | `web.example.test` | `WEB ADDRESS` |
| `192.0.2.10:8080` | `admin.example.test` | Default of `192.0.2.10:8080` |
| `192.0.2.20:8080` | `admin.example.test` | `ADMIN ADDRESS` |
| `192.0.2.20:8080` | `web.example.test` | Default of `192.0.2.20:8080` |

In this table, each IP has its own server and that server is also the default for its address/port. Multiple virtual host names can be declared listening on a single IP.

**Point to check:** listening on a specific IP requires the IP to be available in the environment at bind time, except where OS mechanisms specially configured allow binding unassigned addresses. In normal practice, verify the IP is assigned before starting.

### When both wildcard and specific IP share the same port

Nginx optimizes how listening sockets are created. When both `*:8080` and `192.0.2.10:8080` are configured, Nginx may create only the wildcard socket for that port and distinguish the connection's destination address using kernel-provided information.

The `bind` option can force creating a separate bound socket for an address/port:

```nginx
listen 192.0.2.10:8080 bind;
```

However, do not add `bind` mechanically: opening separate sockets on the same port can be affected by platform, wildcard, and socket parameters. Read the `listen` documentation and inspect actual sockets if used.

## 7. Combining `listen` with HTTPS/TLS

HTTP usually uses port 80 and HTTPS usually uses port 443, but these are **conventions**, not syntax limits. You can test HTTPS on port 8443:

```nginx
http {
    server {
        listen 8443 ssl;
        listen [::]:8443 ssl;

        server_name app.example.test;

        ssl_certificate     /etc/nginx/tls/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/private.key;

        location / {
            proxy_set_header Host $host;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

Requirements to run:

- Nginx must be built/loaded with the corresponding HTTP SSL capability.
- Certificate/private key files must exist, be valid, and have appropriate permissions.
- The firewall and network must allow port 8443.
- If clients use a real domain name, the certificate must be valid for that name.
- If the backend is not running at `127.0.0.1:9000`, proxied requests may receive 502/504 even while TLS and the listener are working.

Do not enable `ssl` on the same port if clients are expected to send **plain HTTP** there. When using `listen 8443 ssl;`, clients must connect via `https://...:8443/`.

### 7.1. One HTTPS IP/port serving multiple domains

There can be multiple blocks sharing `listen 443 ssl;` with different `server_name` and certificates. TLS clients typically send **SNI** so Nginx selects the appropriate configuration/certificate during the handshake. Nginx then processes the HTTP request and host name.

If a client does not send SNI, sends a non-matching name, or uses the IP directly, the default server for that address/port determines much of the handshake process. Therefore, the certificate on the default HTTPS server must be designed carefully; do not rely on the `Host` header to fix the certificate already sent.

### 7.2. Do not attach `http2`/`quic` arbitrarily on `listen`

In newer versions, the `http2` parameter in `listen` is recommended to be replaced by the `http2 on;` directive in contexts supported by that version. `quic` ties to HTTP/3 over UDP and requires compatible build support, TLS, port, and configuration.

This lesson on `listen` focuses on IP, port, and traffic type. Do not copy parameters from an HTTP/3 or PROXY protocol example onto an HTTP/1.1 listener without understanding the client-side protocol.

## 8. Three practical configs from simple to realistic

### Example A. Local-only testing, not exposed to LAN

Create an **independent** config file for the lab environment, using port 8080 to avoid needing privileged low-port binding permissions:

```nginx
worker_processes 1;

events {
    worker_connections 1024;
}

http {
    server {
        listen 127.0.0.1:8080 default_server;
        listen [::1]:8080 default_server;

        server_name localhost;
        default_type text/plain;

        return 200 "Local listener OK\n";
    }
}
```

Requirement: Nginx supports IPv6 loopback; if the environment lacks IPv6, temporarily remove `listen [::1]:8080 default_server;` to test IPv4 first.

Verification:

```bash
nginx -t -c /full-path-to/nginx-lab.conf
curl -4 http://127.0.0.1:8080/
curl -6 -g 'http://[::1]:8080/'
```

**Note:** `nginx -t` only validates, **it does not start or reload** Nginx. The two `curl` commands only succeed after this configuration is actually loaded by a running Nginx instance, such as starting a separate test session or reloading the appropriate service.

Do not run another separate Nginx instance using the same port 8080 as an Nginx already serving on that port; use a different port or stop the old test session to avoid conflicts.

### Example B. Dual-stack and two virtual host names

```nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    # Fallback when hostname does not match.
    server {
        listen 8080 default_server;
        listen [::]:8080 default_server;

        server_name _;
        default_type text/plain;
        return 404 "No matching virtual host\n";
    }

    # Static website.
    server {
        listen 8080;
        listen [::]:8080;

        server_name www.example.test;
        root /srv/www;
        index index.html;
    }

    # Reverse proxy to internal API.
    upstream api_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        listen [::]:8080;

        server_name api.example.test;

        location / {
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_pass http://api_backend;
        }
    }
}
```

Actual runtime requirements: `/srv/www` must exist with appropriate content/permissions; the API backend must run on `127.0.0.1:9000`. Notice that all HTTP `server` blocks declare **both IPv4 and IPv6**; the fallback also has `default_server` for each family.

If only one virtual host has `listen [::]:8080;`, IPv6 requests may be routed differently than IPv4 requests despite identical hostnames. Check `listen` lines consistently when you want each domain to work over both IP families.

### Example C. Public site and admin endpoint on loopback only

```nginx
http {
    server {
        listen 8080;
        listen [::]:8080;
        server_name public.example.test;

        location / {
            proxy_pass http://127.0.0.1:9000;
        }
    }

    server {
        listen 127.0.0.1:8081;
        listen [::1]:8081;
        server_name admin.example.test;

        location /health {
            return 200 "healthy\n";
        }
    }
}
```

The `/health` path on port 8081 only accepts direct connections from the corresponding loopback. If there are firewalls, sidecars, port-forwarding, or other proxies, they can create an indirect access path; use proper authentication mechanisms for real administrative functions.

**Distinction:** `listen` determines the network endpoint accepting connections; `allow`/`deny`, authentication, and other policies determine which access is accepted at the application layer. They serve complementary goals.

## 9. Procedure to verify config and listening status

### 9.1. Identify the binary and config file

```bash
command -v nginx
nginx -v 2>&1
nginx -V 2>&1
nginx -t
```

`nginx -V` shows build info and the default `--conf-path`; a service may use a different path via `-c`. When unsure which file Nginx is reading, cross-check the startup command or inspect `nginx -T` (note this may print sensitive config).

### 9.2. Validate and load config

```bash
nginx -t
nginx -s reload
```

Only reload if `nginx -t` succeeds and you are operating on the exact Nginx instance that needs updating. Syntax or bind errors can occur at different stages: `-t` checks configuration and some resources, whereas opening listening sockets must be observed when Nginx starts applying it.

If two servers use duplicate `default_server` on the same address/port, config validation may report an error like `duplicate default server`. If the IP does not exist or the port is occupied, binding errors may say `Cannot assign requested address` or `Address already in use`.

### 9.3. View open sockets on Linux

```bash
ss -lntp
ss -lntp '( sport = :8080 )'
```

Meaning of fields you may see:

- `127.0.0.1:8080`: IPv4 loopback.
- `0.0.0.0:8080`: IPv4 wildcard.
- `[::1]:8080`: IPv6 loopback (display format depends on tool).
- `[::]:8080`: IPv6 wildcard.

A `[::]:8080` line in socket output **is not enough to confirm it also accepts IPv4**; check `ipv6only` and test both IP families.

Use `ss` to verify the port has a listener, then combine with `curl` to verify the actual path. Appropriate privileges may be needed to view PID/process information.

### 9.4. Test address and Host independently

With a config listening on port 8080 and `server_name api.example.test`:

```bash
# Connect via IPv4 loopback; set Host explicitly.
curl -4 -v -H 'Host: api.example.test' http://127.0.0.1:8080/

# Connect via IPv6 loopback; keep Host.
curl -6 -g -v -H 'Host: api.example.test' 'http://[::1]:8080/'

# Force hostname in URL to point to test IPv4, without needing DNS.
curl -v --resolve api.example.test:8080:127.0.0.1 \
    http://api.example.test:8080/
```

If testing from another machine, replace loopback with the **reachable IP of the server**, and confirm firewall/routing for port 8080.

With HTTPS, SNI and the certificate must also be tested. Use the real hostname in the URL or `curl --resolve` to keep the right hostname during the TLS handshake. Do not treat `curl -k` as proof of a valid certificate: that flag skips certificate verification.

## 10. Classifying errors by network and configuration layer

| Symptom | What may be happening | First check |
|---|---|---|
| `nginx -t` reports `invalid parameter` at `listen` | Wrong syntax or unsupported parameter | Read exact `listen` line and version/build |
| `nginx -t` reports `duplicate default server` | Two blocks marked default for same IP:port group | Find all `listen ... default_server` in config |
| Nginx reports `Address already in use` | Port/socket held by another process or config | `ss -lntp`, cross-check IP:port and process |
| Nginx reports `Cannot assign requested address` | Bound IP does not exist in environment | Check interface address list, container configuration |
| IPv4 works, IPv6 fails | Missing IPv6 listener, IPv6 disabled, missing routing/firewall | `ss -lntp`, `curl -6`, IPv6 addresses and routes |
| IPv6 works, IPv4 fails | Only `[::]` with `ipv6only=on`, missing IPv4 listener | Check both `listen 8080;` and `listen [::]:8080;` |
| Right port listens, but requests hit wrong site | Host mismatch or request belongs to another default server | Send exact `Host` header, inspect `listen`/`server_name` |
| Works locally, times out externally | Firewall, security group, NAT, route, or different interface | Check network path and reachable IP |
| HTTPS reports certificate error | SNI/default HTTPS server/certificate mismatch | Test URL by hostname and check TLS |
| Nginx receives request but returns 502 | Communication or response error from upstream | Check backend, `proxy_pass`, and error log |
| Nginx receives request but returns 504 | Timeout while working with upstream | Compare backend latency, timeouts, and network |
| HTTP to TLS port fails | Client protocol does not match `listen ... ssl` | Compare `http://` vs `https://` and port |

### 10.1. Do not confuse listener errors with backend errors

A `listen 8080;` configuration can be completely valid, yet requests to `/api/` still return `502 Bad Gateway` because the backend is down or `proxy_pass` has the wrong address. In that case, Nginx **has already accepted the connection**; the error lies in a later step.

Similarly, a request to an unmatched hostname may get `404` returned by the default server. This is **routing behavior**, not proof that the port or IPv6 is broken.

### 10.2. An open port does not equal Internet accessibility

`ss -lntp` proves the socket exists on the machine. External clients must pass through additional layers:

```text
Client → DNS (A/AAAA) → network/route/NAT → firewall/load balancer
       → address:port that Nginx listens on → HTTP Host/SNI
       → location → upstream/backend
```

Diagnosing along this exact chain avoids editing `server_name` when the real issue is an unrouted IPv6 address, or tweaking `listen` when the backend is timing out.

## 11. Extended `listen` parameters

Besides IP, port, and `default_server`, `listen` can also accept socket/protocol-related parameters:

| Parameter | Role | Considerations |
|---|---|---|
| `ssl` | Accepts HTTPS/TLS on HTTP listener | Requires SSL module and valid certificate |
| `default_server` | Selects default for address:port | Only one default per group |
| `ipv6only=on/off` | Controls whether wildcard IPv6 socket accepts IPv4-mapped | Usually defaults to `on`; platform-dependent |
| `reuseport` | Allows creating separate listening sockets per worker on supported platforms | Requires evaluating OS, security, and connection distribution behavior |
| `backlog=...` | Adjusts pending connection queue at socket level | Subject to kernel limits; not requests/second |
| `bind` | Forces separate bind for an address:port | Can affect combining wildcard and specific IPs |
| `proxy_protocol` | Requires receiving connection metadata from an upstream proxy | Client/upstream proxy must also send PROXY protocol |
| `quic` | Accepts QUIC for configs supporting HTTP/3 | Requires compatible version/build and proper UDP/TLS path |

Do not enable these parameters out of habit. For instance, if you add `proxy_protocol` but clients send normal direct HTTP, requests may fail because Nginx expects a PROXY protocol header instead of plain HTTP.

Some socket parameters are determined only once per address/port, and support varies by version/build/platform. When using uncommon features, read the official documentation for your deployed version and verify from the actual kernel.

## 12. Practice exercises and solutions

### Exercise 1. Identify the listener

Classify each line:

```nginx
listen 127.0.0.1:9000;
listen 9000;
listen [::1]:9000;
listen [::]:9000;
listen 192.0.2.10:9000;
```

**Answers:**

1. Accepts only IPv4 loopback connections on port 9000.
2. Accepts on IPv4 wildcard port 9000.
3. Accepts only IPv6 loopback connections on port 9000.
4. Accepts on IPv6 wildcard port 9000; with modern default `ipv6only=on`, do not treat this as an IPv4 socket.
5. Accepts only IPv4 connections to address 192.0.2.10 port 9000, provided the IP is assigned/bindable in the environment.

### Exercise 2. Fix configuration to support both IPv4 and IPv6

Existing configuration:

```nginx
http {
    server {
        listen 8080;
        server_name service.example.test;
        return 200 "OK\n";
    }
}
```

**Requirement:** keep port 8080, add IPv6.

**Answer:**

```nginx
http {
    server {
        listen 8080;
        listen [::]:8080;
        server_name service.example.test;
        return 200 "OK\n";
    }
}
```

After loading the configuration, test `curl -4` and `curl -6`. If IPv6 is not present on the machine or network, adding the listener alone is not enough to allow connections from the Internet.

### Exercise 3. Selecting virtual host by Host

Given configuration:

```nginx
http {
    server {
        listen 8080 default_server;
        server_name _;
        return 404 "DEFAULT\n";
    }

    server {
        listen 8080;
        server_name shop.example.test;
        return 200 "SHOP\n";
    }

    server {
        listen 8080;
        server_name api.example.test;
        return 200 "API\n";
    }
}
```

Predict the results:

| HTTP Host | Expected response |
|---|---|
| `shop.example.test` | `200 SHOP` |
| `api.example.test` | `200 API` |
| `unknown.example.test` | `404 DEFAULT` |
| No matching Host | Default server: `404 DEFAULT` |

The answer comes from the three servers sharing **the same IPv4/port 8080 group** and only one server having `default_server`.

### Exercise 4. Fix dual-stack missing IPv6 default

Test configuration:

```nginx
http {
    server {
        listen 8080 default_server;
        server_name _;
        return 404;
    }

    server {
        listen 8080;
        listen [::]:8080;
        server_name app.example.test;
        return 200 "APP\n";
    }
}
```

**Question:** will an IPv6 request to `[::]:8080` with an unknown hostname definitely receive 404 from the fallback?

**Answer:** no. The fallback server only declares IPv4 port 8080; for IPv6 port 8080, the `app.example.test` server is the only server and will handle the request. If you want fallback for both IP families, add `listen [::]:8080 default_server;` to the fallback block.

### Exercise 5. Distinguish errors

**Scenario:** `curl -4` to the API returns 502, `curl -6` reports unable to connect. What should be checked?

**Suggested answer:** split into two branches. For IPv4, the request reached Nginx so check `proxy_pass`, logs, and backend status. For IPv6, check `listen [::]:port`, socket state, IPv6 on the host, routes, and firewall. The two symptoms do not necessarily share the same cause.

## 13. Pre-deployment checklist

When designing a virtual host, answer these questions in order:

1. **Which address does the connection arrive at?** A specific IP, loopback, or wildcard?
2. **Which port is serving?** HTTP/HTTPS port or a custom application port?
3. **Is IPv4, IPv6, or both needed?** Declare both listeners when explicit dual-stack is needed.
4. **Which domains belong to each IP:port?** Check `server_name` and `default_server` fallback.
5. **What is the protocol on the listener?** Plain HTTP, HTTPS/TLS, HTTP/2, or other protocols where supported?
6. **Does the network allow incoming connections?** DNS, routing, firewall, NAT, and container settings.
7. **Where does the request go next?** Selecting `location`, upstream, proxy, cache, or serving static files.

**Minimum practice:** verify with `nginx -t`, inspect listeners with `ss -lntp`, test `curl -4`/`curl -6`, and send the exact HTTP Host. Only after confirming clients reach the right virtual host should you continue investigating `proxy_pass`, load balancing, TLS/HTTPS, or backend performance.

## References

- [Nginx: Module ngx_http_core_module — `listen` directive](https://nginx.org/en/docs/http/ngx_http_core_module.html#listen)
- [Nginx: How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html)
- [Nginx: Server names](https://nginx.org/en/docs/http/server_names.html)
