# Allowing or Blocking Addresses with allow and deny

## 1. IP-Based Access Control

A web server typically exposes content to everyone, yet certain paths are intended only for internal networks, administration teams, or monitoring systems. Nginx can restrict access sources at the HTTP layer using two directives from the `ngx_http_access_module` module:

- `allow` permits addresses or networks matching the rule.
- `deny` rejects addresses or networks matching the rule.

These two directives create an Access Control List (ACL) based on the peer address recognized by Nginx. They are commonly used to restrict admin pages, internal endpoints, operational dashboards, or VPN-only documentation areas.

`ngx_http_access_module` is built by default in standard Nginx unless the build explicitly disables it. If you encounter `unknown directive "allow"` or `"deny"`, check the binary/package and build parameters using `nginx -V`.

```mermaid
flowchart TD
    R["HTTP request arrives at Nginx"]
    A["Determine effective client address"]
    L["Evaluate allow / deny in order"]
    M{"First matching rule?"}
    G["allow: continue processing request"]
    D["deny: return HTTP 403"]
    F["No rule matches<br/>allowed by default"]
    R --> A --> L --> M
    M -->|allow| G
    M -->|deny| D
    M -->|no rule matched| F
```

This lesson belongs to the **Access Controls** chapter of the **NETWORK_PROXY_NGINX** module. The module practices Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; extending to caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of backends.

**Learning objectives:**

- Write ACLs with `allow` and `deny` for a single IP, IPv4 subnet, or IPv6 subnet.
- Explain evaluation order, first-match-wins behavior, and default behavior.
- Place ACLs in the right context and understand inheritance rules across `http`, `server`, and `location`.
- Apply ACLs to a virtual host, a path, or a group of HTTP methods.
- Configure accurate client addressing when Nginx sits behind a reverse proxy/load balancer.
- Test outcomes, inspect access/error logs, and recognize the limitations of IP-based access control.

## 2. Syntax of allow and deny

Both directives share the syntax:

```nginx
allow address | CIDR | all | unix:;
deny  address | CIDR | all | unix:;
```

One or multiple directives may be declared in the same context. Common address forms:

| Form | Example | Meaning |
| --- | --- | --- |
| Single IPv4 | `allow 192.0.2.10;` | Permits that exact IPv4 address |
| IPv4 CIDR | `allow 192.0.2.0/24;` | Permits the IPv4 network with `/24` prefix |
| Single IPv6 | `deny 2001:db8::10;` | Blocks that exact IPv6 address |
| IPv6 CIDR | `allow 2001:db8:1200::/40;` | Permits the IPv6 subnet |
| All addresses | `deny all;` | Matches every client address |
| Unix domain socket | `allow unix:;` | Matches connections over a Unix-domain socket |

`all` is a keyword, not an IP address. `unix:` is useful when Nginx receives requests over a Unix domain socket; do not confuse it with TCP loopback `127.0.0.1`.

### Internal Subnet Whitelist Example

```nginx
location /admin/ {
    allow 192.0.2.0/24;
    allow 2001:db8:1200::/40;
    deny all;
}
```

Only clients belonging to one of the two subnets are allowed. All remaining addresses match `deny all` and are rejected.

The addresses in the example use documentation ranges, not real network addresses. When deploying, replace them with verified VPN, management network, or subnet CIDRs.

## 3. Crucial Rule: Sequential Evaluation, First Match Decides

Nginx evaluates `allow`/`deny` rules in the order they appear in the configuration and stops at **the first rule matching the address**. If no rule matches, access is allowed.

Example:

```nginx
location /reports/ {
    deny 192.0.2.17;
    allow 192.0.2.0/24;
    deny all;
}
```

Result:

- `192.0.2.17` matches the first deny rule and is blocked.
- Remaining addresses in `192.0.2.0/24` match allow and are permitted.
- Addresses from other networks match neither of the first two rules, then match `deny all` and are blocked.

If the first two lines are swapped:

```nginx
location /reports/ {
    allow 192.0.2.0/24;
    deny 192.0.2.17;
    deny all;
}
```

`192.0.2.17` will be permitted by the subnet rule before Nginx reaches the specific deny line. A subsequent deny rule does not override an already matched allow rule.

### Safe Whitelist Pattern

When you only want specific networks to access a resource, use the pattern:

```nginx
allow <trusted-cidr>;
deny all;
```

Place specific deny exception rules **before** broader subnet allow rules. End with `deny all` so unlisted addresses are rejected.

### Why Can Unknown Networks Still Access Without deny all?

If the configuration only contains:

```nginx
location /internal/ {
    allow 192.0.2.0/24;
}
```

Nginx allows the specified subnet, yet other addresses match no rule and are therefore allowed by default. This is not a whitelist. To allow only the defined subnet, you must place `deny all` after the allow rules.

## 4. Scoping by Context: http, server, location, and limit_except

The `allow` and `deny` directives are supported in the following contexts:

- `http`: applies at the global HTTP scope.
- `server`: applies to a virtual host.
- `location`: applies to a specific URI/location.
- `limit_except`: applies to restricted HTTP methods inside a location.

Example restricting an entire administrative virtual host:

```nginx
server {
    listen 443 ssl;
    server_name admin.example.test;

    allow 192.0.2.0/24;
    deny all;

    location / {
        root /srv/www/admin;
    }
}
```

Every URI in this server block is governed by the ACL, unless a child context overrides the rule set via inheritance.

Example restricting only a path:

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    location / {
        proxy_pass http://app_backend;
    }

    location /admin/ {
        allow 192.0.2.0/24;
        deny all;

        proxy_pass http://admin_backend;
    }
}
```

Users can still access other public URIs, while `/admin/` permits only the declared subnet.

## 5. Inheritance Rules for allow and deny

`allow`/`deny` directives are inherited from the enclosing configuration level **only if the current level declares no allow or deny directives at all**. Once a location has at least one directive from this group, the parent ACL list is not merged automatically.

Example:

```nginx
server {
    allow 192.0.2.0/24;
    deny all;

    location / {
        # Declares no allow/deny, so it inherits the ACL from server.
        proxy_pass http://app_backend;
    }

    location /status/ {
        allow 198.51.100.10;
        # Declares allow here, so the server ACL list is NOT inherited.
        proxy_pass http://status_backend;
    }
}
```

Inside `/status/`, only the allow rule for `198.51.100.10` exists. Other addresses match no rule in this context and are allowed by default. This can create a vulnerability if the author assumed the server's `deny all` remained in effect.

If you want `/status/` to retain the same whitelist policy, redeclare the full list:

```nginx
location /status/ {
    allow 198.51.100.10;
    allow 192.0.2.0/24;
    deny all;

    proxy_pass http://status_backend;
}
```

### Guidelines When Splitting ACLs Across Multiple Locations

- If a location does not need its own policy, do not declare `allow`/`deny`; let it inherit.
- If a location needs an exception, rewrite the entire desired ACL in that location.
- Check regex, prefix, and `^~` locations to confirm which context a request actually enters.
- Use `nginx -T` to inspect included configurations and audit parent/child ACLs.

Do not assume a server-level ACL is automatically combined with a location-level ACL.

## 6. Combining IPv4 and IPv6 Addresses

If a website serves both IPv4 and IPv6, declare both network families used by the organization. Example:

```nginx
server {
    listen 443 ssl;
    listen [::]:443 ssl;
    server_name private.example.test;

    location / {
        allow 192.0.2.0/24;
        allow 2001:db8:1200::/40;
        deny all;

        proxy_pass http://private_backend;
    }
}
```

When a request arrives over IPv6, Nginx evaluates the peer's IPv6 address against IPv6 rules. Never assume IPv4 rules automatically cover IPv6.

A dual-stack host may be reached over IPv4 or IPv6 depending on DNS, client, and network. Allowing only IPv4 while forgetting IPv6 can cause inconsistent access control behavior between the two paths. Test both families separately if the listener serves both.

### CIDRs Must Be Accurate

A CIDR prefix defines the matched address range. For instance, `192.0.2.0/24` spans from `192.0.2.0` to `192.0.2.255`. Shorter prefixes cover broader networks.

Do not use overly broad subnets such as `0.0.0.0/0` or `::/0` in internal whitelists. Those two prefixes cover the entire IPv4 and IPv6 address spaces respectively, defeating source restriction.

## 7. Restricting by HTTP Method with limit_except

`limit_except` applies ACLs to HTTP methods not listed in the location's exception list. `allow` and `deny` directives can be placed inside this block.

Example allowing public GET/HEAD while restricting other methods to an internal subnet:

```nginx
location /documents/ {
    limit_except GET {
        allow 192.0.2.0/24;
        deny all;
    }

    root /srv/www/public;
}
```

With this configuration, methods other than GET (`HEAD` is implicitly handled alongside `GET` in this context) are restricted by the ACL. Clients in the internal subnet may use the remaining methods; other clients are denied.

An application may require POST for form submissions, PUT/PATCH for updates, and DELETE for removals. Do not apply the example above to production APIs without identifying valid methods and business workflows. IP ACLs also do not replace per-user/role permission checks in the application.

## 8. Combining allow/deny with Authentication via satisfy

IP ACLs are often combined with Basic Authentication or other authentication mechanisms. The `satisfy` directive determines how Nginx combines results from the access module with other access modules.

- `satisfy all` (default): all applicable checks must succeed.
- `satisfy any`: only one check needs to permit the request for it to proceed.

Example allowing either the internal network **or** users with valid Basic Authentication:

```nginx
location /ops/ {
    satisfy any;

    allow 192.0.2.0/24;
    deny all;

    auth_basic "Operations";
    auth_basic_user_file /etc/nginx/.htpasswd;

    proxy_pass http://ops_backend;
}
```

With `satisfy any`, requests from the allowed network pass the ACL without needing Basic Auth; requests from other networks can still be allowed if Basic Auth succeeds. With `satisfy all`, requests must satisfy both the IP ACL and authentication.

This is a critical security decision. If all users are required to log in, do not use `satisfy any` as in the example above. Use `satisfy all` or omit the directive to keep the default.

## 9. Nginx Behind a Reverse Proxy or Load Balancer

A common misconfiguration involves the source address Nginx sees. When clients connect through a load balancer, the TCP socket to Nginx usually has the load balancer's IP as its peer address. Consequently, `$remote_addr` may be the intermediate proxy's address rather than the end client's IP.

Example:

- Client has IP `198.51.100.25`.
- Load balancer has IP `10.0.0.10`.
- Nginx receives the TCP connection from `10.0.0.10`.
- Without the Real IP module configured, ACLs may see only `10.0.0.10`.

If you allow the load balancer's IP everywhere just to "let traffic through", every client behind that load balancer may be treated as having the same address. If Nginx trusts client-supplied headers, clients can spoof their source IP. You must configure the Real IP module to trust only proxies within the trust boundary.

### Example Using X-Forwarded-For from a Trusted Proxy

The `ngx_http_realip_module` module replaces the effective client address using a header sent by a trusted proxy:

```nginx
http {
    set_real_ip_from 10.0.0.10;
    set_real_ip_from 10.0.0.11;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    server {
        listen 8080;

        location /admin/ {
            allow 198.51.100.0/24;
            deny all;

            proxy_pass http://admin_backend;
        }
    }
}
```

- `set_real_ip_from` declares the addresses or CIDRs of proxies allowed to provide the client IP.
- `real_ip_header X-Forwarded-For` specifies the header carrying the client address.
- `real_ip_recursive on` instructs Nginx to locate the last untrusted address in the chain when the header spans multiple hops.

Add only IPs/CIDRs of proxies actually controlled by your organization. Never set `set_real_ip_from 0.0.0.0/0;` or trust arbitrary Internet sources. Edge proxies must overwrite or sanitize incoming `X-Forwarded-For` headers from clients so the chain cannot be spoofed.

`ngx_http_realip_module` is not built by default in every Nginx binary; check `nginx -V` and your package/modules before using it. Once the module has processed the address, the access module evaluates the effective client address. The `$realip_remote_addr` variable can help log the original peer address for comparison.

### Using PROXY Protocol

Some load balancers pass client addresses via PROXY protocol at the connection layer instead of `X-Forwarded-For`. In that case, the Nginx listener needs `proxy_protocol` enabled and the Real IP module configured to read that header:

```nginx
server {
    listen 10.0.0.20:8080 proxy_protocol;

    set_real_ip_from 10.0.0.10;
    real_ip_header proxy_protocol;

    location /admin/ {
        allow 198.51.100.0/24;
        deny all;

        proxy_pass http://admin_backend;
    }
}
```

A listener with `proxy_protocol` expects the upstream peer to send a PROXY header. Use it only when the load balancer is configured accordingly and the port is not open directly to regular TCP clients. Protect the listener with a firewall/security group restricting sources to trusted proxy addresses.

If Real IP configuration is missing or incorrect, do not rely on client-sent `X-Forwarded-For` headers as the basis for ACLs.

## 10. IP ACLs Do Not Replace Authentication and Authorization

`allow`/`deny` answers the question: "Is a connection from this address allowed to proceed to the resource?" They do not identify users, nor do they know whether a user holds an admin role or permission to view a specific record.

Limitations to remember:

- Multiple users may appear behind a single public IP due to NAT, VPN, or corporate proxies.
- Home/mobile IPs can change; whitelisting individual IPs can cause outages.
- Clients may connect over IPv4 or IPv6 depending on network paths.
- Behind an intermediate proxy, Nginx's peer IP may be the proxy rather than the client.
- ACLs do not protect endpoints if another access path bypasses Nginx.
- ACLs do not replace authentication, authorization, MFA, or firewalls.

A common pattern is defense in depth: firewalls/security groups restrict sources at the network edge; Nginx `allow`/`deny` narrows the access surface at the reverse proxy; the application authenticates users and checks permissions per action. All layers must share the same trust model without contradiction.

## 11. Verifying Configuration and Testing Results

### Checking Syntax and Effective Configuration

```bash
sudo nginx -t
sudo nginx -T
```

- `nginx -t` validates syntax and readability of required configuration files.
- `nginx -T` prints the loaded configuration including included files; locate all `allow`, `deny`, `satisfy`, and Real IP directives to review order and context.
- Reload only after testing succeeds.

```bash
sudo systemctl reload nginx
```

If running in a container or without systemd, use your environment's reload mechanism.

### Testing from Allowed and Blocked Sources

From a machine within an allowed subnet:

```bash
curl -i https://admin.example.test/admin/
```

From a machine outside the subnet:

```bash
curl -i https://admin.example.test/admin/
```

Expected results:

| Source | Result |
| --- | --- |
| IP matches an `allow` rule first | Request proceeds; status determined by upstream/application |
| IP matches a `deny` rule first | Nginx returns HTTP 403 |
| IP matches no rule, no `deny all` | Allowed by default |
| IP matches no `allow` and hits `deny all` | HTTP 403 |

You cannot test a whitelist from a single machine merely by adding `X-Forwarded-For` to curl unless Nginx has the Real IP module and trusted proxies configured. That header does not change the TCP peer address. Test `X-Forwarded-For` only through a configured trusted proxy, or test from hosts/interfaces with appropriate real source addresses.

### Observing Access Logs

You can log the effective client address, original peer, and status to aid investigations. Example:

```nginx
http {
    log_format access_audit
        '$remote_addr peer=$realip_remote_addr '
        '[$time_local] "$request" status=$status';

    server {
        access_log /var/log/nginx/access-audit.log access_audit;
    }
}
```

`$realip_remote_addr` is only available when the Real IP module is built/loaded; if unused, omit it from the log format. Restrict log read permissions because logs may contain URIs, query strings, or sensitive operational details.

Denied requests typically produce a 403 response and are recorded in the access log. The error log is helpful for catching configuration/module issues, though it does not necessarily log a separate line for every ACL denial at all log levels.

## 12. Troubleshooting allow/deny

| Symptom | Possible Cause | Verification and Resolution |
| --- | --- | --- |
| Addresses outside subnet still have access | Missing `deny all` or broad `allow` matched before specific `deny` | Check rule order; append `deny all` at end of whitelist |
| IP that should be blocked is allowed | Broader `allow` rule placed before specific `deny` | Move specific `deny` exception above subnet rule |
| All clients blocked after adding ACL | Nginx sees proxy/LB IP or wrong allow subnet | Check `$remote_addr`, TCP peer, and Real IP config |
| Server-level ACL not applied in a location | Location declares its own `allow`/`deny`, replacing inherited ACL | Redeclare full policy in location or remove child ACL to inherit |
| Only IPv4 blocked, IPv6 still allowed | Only one address family configured or IPv6 listener unchecked | Declare both IPv4 and IPv6 CIDRs; test both paths separately |
| `unknown directive "set_real_ip_from"` | Real IP module missing in binary/package | Check `nginx -V` and module packages |
| Client spoofs X-Forwarded-For to bypass ACL | Trusting headers from untrusted sources or overly broad proxy trust | Trust only specific proxies; sanitize headers at edge proxy |
| Listener errors when clients connect directly | Listener enables `proxy_protocol` but clients send no PROXY header | Use that listener only behind compatible LB; separate public listener if needed |
| IP allowed yet still gets 401 | ACL passes, but authentication in another module fails | Check `satisfy`, Basic Auth, `auth_request`, and app policy |
| IP outside whitelist accesses when `satisfy any` enabled | Another authentication mechanism allowed the request | If both IP and login are mandatory, use `satisfy all` |
| `nginx -t` reports duplicate or context error | Directive placed in wrong context or duplicate includes | Check `nginx -T`, directive placement, and server/location structure |

### Isolation Sequence

1. Identify which virtual host and location the request enters.
2. Check the actual peer address and effective client address after Real IP.
3. Walk `allow`/`deny` in order until the first matching rule.
4. Check `deny all` and location inheritance rules.
5. Check `satisfy` alongside Basic Auth or `auth_request` if present.
6. Use access logs, `nginx -T`, and response status to verify.
7. Run `nginx -t` before reloading and retest from appropriate IPv4/IPv6 sources.

## 13. Self-Check Exercises and Suggested Answers

**Exercise 1.** Does `allow 192.0.2.0/24;` automatically block all other IPs?

*Hint:* No. If no rule matches, access is allowed by default. Add `deny all;` after `allow` to create a whitelist.

**Exercise 2.** In `deny 192.0.2.17; allow 192.0.2.0/24; deny all;`, what result does IP `192.0.2.17` receive?

*Hint:* Blocked because the specific deny is the first matching rule.

**Exercise 3.** If the subnet allow is placed before the specific deny, what happens?

*Hint:* The IP in the subnet matches allow first and is permitted; the subsequent deny is not evaluated.

**Exercise 4.** What does `deny all;` mean in a whitelist?

*Hint:* Blocks every address that did not match preceding allow rules.

**Exercise 5.** A server has `allow`/`deny`, and a child location declares its own `allow`. Does that location preserve the server ACL?

*Hint:* No. When a child context has any `allow`/`deny`, the parent list is not inherited; the full desired policy must be rewritten.

**Exercise 6.** Why declare both IPv4 and IPv6 when a server listens on both address families?

*Hint:* Clients may connect over either path. IPv4 rules do not automatically cover IPv6 addresses.

**Exercise 7.** Nginx sits behind a load balancer and `$remote_addr` is the load balancer IP. What is needed for ACLs to evaluate the client IP?

*Hint:* Configure the Real IP module, trust only the real load balancer addresses, and select the header/protocol it sends.

**Exercise 8.** Is it safe to use `set_real_ip_from 0.0.0.0/0;`?

*Hint:* No. It lets any source supply spoofed addresses via headers/protocol; trust only proxies within the trust boundary.

**Exercise 9.** What does `satisfy any` mean when combining `allow`/`deny` and Basic Auth?

*Hint:* Only one mechanism needs to allow the request. Clients from non-whitelisted IPs can still pass if Basic Auth succeeds.

**Exercise 10.** What is `limit_except GET` used for?

*Hint:* Applies restrictions to methods other than GET inside a location; HEAD is handled alongside GET.

**Exercise 11.** Why does adding `X-Forwarded-For` in curl not automatically change the IP Nginx uses for ACL checks?

*Hint:* It is just an HTTP header. It does not alter the socket peer address; only the Real IP module behind a trusted proxy can use that header.

**Exercise 12.** When a request receives 403, can you conclude for certain that `allow`/`deny` is the sole cause?

*Hint:* No. 403 can also come from the application, filesystem permissions, or another access module. Check the location, logs, and authentication modules.

## 14. Deployment Checklist and Conclusion

- [ ] Clearly define permitted subnets/IPs and blocked sources; verify CIDRs before deploying.
- [ ] Use `allow` for trusted sources and `deny all` at the end when creating a whitelist.
- [ ] Place deny exceptions before broader subnet allow rules because Nginx stops at the first match.
- [ ] Choose the right context: `http`, `server`, `location`, or `limit_except`.
- [ ] Review inheritance rules: a location with its own `allow`/`deny` does not inherit the parent list.
- [ ] Declare both IPv4 and IPv6 if the server serves both address families.
- [ ] If behind a proxy/LB, identify peer addresses and configure Real IP only for trusted proxies.
- [ ] Do not trust `X-Forwarded-For` from clients or open trust CIDRs to the entire Internet.
- [ ] Verify `satisfy all/any` when combining IP ACLs with Basic Auth or `auth_request`.
- [ ] Never treat IP ACLs as a replacement for authentication, authorization, and firewalls.
- [ ] Verify with `nginx -T`, `nginx -t`, access logs, and requests from real sources.
- [ ] Reload after successful tests; test IPv4, IPv6, permitted sources, and blocked sources separately.

**Conclusion:** `allow` and `deny` build ACLs based on the address recognized by Nginx. Nginx evaluates rules sequentially and decides on the first match; if no rule matches, access is allowed by default. Therefore whitelists usually end with `deny all`, and deny exceptions must precede broader subnet allow rules. ACLs can be placed in `http`, `server`, `location`, or `limit_except`, yet a child context declaring `allow`/`deny` replaces the inherited parent list. When Nginx sits behind a load balancer, Real IP must be configured to trust only verified proxies within the trust boundary. IP ACLs narrow the access surface; application authentication and authorization still govern who may perform specific actions.

### Official References

- [NGINX — ngx_http_access_module](https://nginx.org/en/docs/http/ngx_http_access_module.html): syntax, context, `allow`/`deny` order, and `satisfy`.
- [NGINX — ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html): `set_real_ip_from`, `real_ip_header`, `real_ip_recursive`, and PROXY protocol.
- [NGINX — ngx_http_core_module: limit_except](https://nginx.org/en/docs/http/ngx_http_core_module.html#limit_except): restricting HTTP methods in a location.
- [NGINX — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): access log and log format configuration.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html): Forwarded header and proxy information in HTTP.
- [HAProxy — The PROXY protocol specification](https://www.haproxy.org/download/2.9/doc/proxy-protocol.txt): peer address metadata over PROXY protocol.
