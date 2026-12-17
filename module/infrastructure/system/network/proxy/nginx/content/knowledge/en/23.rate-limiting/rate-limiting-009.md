# Exempting Essential Flows Without Creating Rate-Limit Bypasses

## 1. Why Are Exceptions Needed in Rate Limiting?

Nginx rate limiting protects backends from traffic spikes, aggressive bots, or clients consuming APIs beyond expectations. However, certain operational flows must be processed reliably even while per-client limits are active:

- Health checks from load balancers or monitoring systems need to check service status on short intervals.
- Internal probes need to call readiness/liveness endpoints to decide whether to add instances to or remove them from the pool.
- Certain internal callbacks or webhooks have known cadences and require a separate quota.
- Admin/diagnostic endpoints restricted to operational networks may need different policies than public APIs.

If exemptions are too broad, the exception itself becomes a rate-limit bypass: Internet clients can spoof headers, mimic a health checker's `User-Agent`, hit a public path, or abuse an intermediate proxy to dodge rate limits. Without exemptions, health checks can receive 429/503 under traffic surges, causing load balancers to mark healthy backends down and evict active nodes.

This lesson focuses on conditional, verifiable exemptions. The principle is to identify exact flows needing exemption, authenticate the sender via a trust boundary, restrict URI/method scope, and continue applying other quotas if the system still needs overall protection.

```mermaid
flowchart TD
    R["Request arrives at Nginx"]
    I["Determine client IP and request path/method"]
    E{"Matches verified\nexemption condition?"}
    K["Use normal rate-limit key"]
    X["Empty key for exempted zone"]
    L["Evaluate limit_req zones"]
    A{"Exceeds remaining\napplicable quotas?"}
    P["Allow request through"]
    D["Reject per limit_req_status"]
    R --> I --> E
    E -->|No| K --> L
    E -->|Yes| X --> L
    L --> A
    A -->|No| P
    A -->|Yes| D
```

This lesson belongs to the **Rate Limiting** chapter of the **NETWORK_PROXY_NGINX** module. The module practices Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; extending to caching, WebSockets, gRPC, access control, rate limiting, logging, and pre-backend diagnostics.

**Learning Objectives:**

- Explain how Nginx uses the leaky bucket algorithm to limit request rate.
- Distinguish exempting one rate-limit zone from disabling all protection mechanisms.
- Use conditional empty keys to exclude requests from a zone.
- Combine method, URI, and trusted source IP to constrain exceptions.
- Understand `limit_req` inheritance and how other zones can still apply.
- Test exempted requests, near-miss unexempted requests, and quota-exceeding requests.

## 2. Rate Limiting Mechanism in Nginx

The `ngx_http_limit_req_module` module implements the leaky bucket algorithm. The `limit_req_zone` directive declares a shared memory zone and allowed rate; `limit_req` applies the zone to requests in the appropriate context.

Basic example:

```nginx
http {
    limit_req_zone $binary_remote_addr zone=per_ip:10m rate=10r/s;

    server {
        location /api/ {
            limit_req zone=per_ip burst=20 nodelay;
            proxy_pass http://api_backend;
        }
    }
}
```

- `$binary_remote_addr` is the binary client IP key, more compact than text.
- `zone=per_ip:10m` sets the zone name and shared memory size.
- `rate=10r/s` sets an average pace of 10 requests per second per key.
- `burst=20` permits a number of requests exceeding instantaneous pace to enter burst.
- `nodelay` lets requests inside burst be forwarded immediately rather than delayed to the bucket leak pace.

`burst` is not an exemption. Once allowed burst is exhausted, subsequent requests are still rejected. `nodelay` likewise does not disable rate limiting; it only changes how requests within burst are handled. Never grow burst indefinitely to accommodate health checks or background traffic.

By default, over-limit requests return status 503. You can set another status, commonly 429 Too Many Requests for APIs:

```nginx
limit_req_status 429;
```

Status codes must align with clients, gateways, and observability systems. Some health checkers treat any non-2xx status as unhealthy; therefore, health check endpoints need dedicated appropriate policies rather than merely changing status codes to hide rate-limit errors.

## 3. Crucial Rule: Empty Keys Are Not Counted in the Zone

A useful feature of `limit_req_zone` is that requests with an empty key value are not accounted for in that zone. You can use `map` to construct keys:

- Normal requests receive `$binary_remote_addr` as key and undergo rate limiting.
- Requests identified as exempted flows receive an empty key.
- Nginx neither creates nor updates rate-limit state for empty keys in that zone.

Example exempting only the exact health check URI:

```nginx
http {
    map $uri $limit_req_key {
        default   $binary_remote_addr;
        /healthz  "";
    }

    limit_req_zone $limit_req_key zone=api_per_ip:10m rate=10r/s;

    server {
        location / {
            limit_req zone=api_per_ip burst=20 nodelay;
            proxy_pass http://api_backend;
        }
    }
}
```

In this example, `/healthz` is not counted in `api_per_ip`; other URIs remain counted by client IP.

### Exemption Scope Must Be Exact

`$uri` is the normalized URI without query string. Thus `/healthz?probe=1` still has `$uri` equal to `/healthz` and is exempted in the example. To exempt only a specific method, include method in the `map` condition. A similar path such as `/healthz/details` does not match exact key `/healthz` and remains limited.

Avoid broad regexes like `~*health` or exempting all of `/internal/` if those paths also contain business APIs. Exempt only minimal probe endpoints that return terse status, run no heavy queries, and expose no internal details.

### An Empty Key Exempts Only One Zone

If a request is simultaneously governed by multiple zones, an empty key in one zone excludes the request only from that zone. Other zones continue enforcing if their keys are non-empty. This preserves overall quotas while keeping health checks from draining per-client quotas.

## 4. Exempting Health Checks Only from Trusted Probe IPs

Exempting all requests to `/healthz` may make sense if the endpoint is truly meant to be public, yet health checks usually should be exempted only for verified probe sources. Combine source IP, HTTP method, and URI to tighten the condition.

```nginx
http {
    geo $remote_addr $is_trusted_probe {
        default 0;
        10.20.30.0/24       1;
        2001:db8:1200::/48  1;
    }

    map "$request_method:$is_trusted_probe:$uri" $limit_req_key {
        default $binary_remote_addr;
        "~^(GET|HEAD):1:/healthz$" "";
    }

    limit_req_zone $limit_req_key zone=api_per_ip:10m rate=10r/s;

    server {
        listen 8080;

        location / {
            limit_req zone=api_per_ip burst=20 nodelay;
            proxy_pass http://api_backend;
        }
    }
}
```

Result:

- `GET` or `HEAD` to exact `/healthz` from probe CIDRs is exempted from `api_per_ip`.
- `POST` to `/healthz` still counts toward quota.
- `GET` to `/healthz/details` still counts toward quota.
- Requests from IPs outside probe CIDRs still count toward quota even with the exact URI and method.
- All remaining requests use `$binary_remote_addr` as key.

The CIDRs in the example are documentation ranges; replace them with verified probe source addresses. If only a single monitoring host exists, prefer `/32` or `/128` over a broad subnet. Maintain this list as controlled infrastructure config rather than accepting exemption addresses from client-sent headers.

`geo` and `map` reside in the `http` context. `limit_req_zone` also resides in `http`; `limit_req` resides in `http`, `server`, or `location`.

## 5. Never Use Client-Chosen Headers or User-Agent as Trust Proof

A common mistake is exempting rate limits based on a custom header:

```nginx
# Unsafe if this header can be sent by Internet clients.
map $http_x_health_check $limit_req_key {
    default "";
}
```

Clients can attach that header themselves using `curl` or scripts. If Nginx treats the header as sufficient proof for exemption, anyone can open a bypass path.

`User-Agent` is not an authentication mechanism either. Strings like `kube-probe/1.28`, `ELB-HealthChecker/2.0`, or monitoring agent names are trivially spoofed. Use `User-Agent` only as a secondary signal in logs/diagnostics, never as the sole trust condition.

If relying on a header sent by a load balancer is unavoidable, ensure:

- The header-receiving listener is reachable only from trusted load balancers via firewall/security groups.
- The load balancer strips matching client-sent headers and writes its own value.
- Nginx accepts traffic solely from verified peers.
- Tests prove Internet clients cannot send that header directly to Nginx.

Source IP/CIDR on a controlled connection path is usually easier to verify. If Nginx sits behind proxies, understand exactly which address Nginx uses before creating allowlists.

## 6. Nginx Behind a Load Balancer: Identifying the True Source Address

When clients connect via a load balancer, the TCP peer Nginx sees may be the load balancer's IP. Using `$remote_addr` directly can lump many distinct clients into one key. Exempting the load balancer's IP risks exempting every request passing through it.

Use the Real IP module to extract the client address from a trusted proxy:

```nginx
http {
    set_real_ip_from 10.0.0.10;
    set_real_ip_from 10.0.0.11;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    geo $remote_addr $is_trusted_probe {
        default 0;
        10.20.30.15/32 1;
        2001:db8:1200::15/128 1;
    }

    map "$request_method:$is_trusted_probe:$uri" $limit_req_key {
        default $binary_remote_addr;
        "~^(GET|HEAD):1:/healthz$" "";
    }

    limit_req_zone $limit_req_key zone=api_per_ip:10m rate=10r/s;
}
```

Declare only proxy addresses actually under your control. Never use `set_real_ip_from 0.0.0.0/0;` or trust arbitrary Internet sources. Edge proxies must overwrite/sanitize client-supplied `X-Forwarded-For` so address chains cannot be spoofed.

After Real IP processing, `$remote_addr` is the effective client address; `$realip_remote_addr` retains the original peer address prior to modification. If policy needs to exempt a health checker running directly on the load balancer, confirm which variable holds its address in the real architecture. Never assume the header address is always the probe address.

The Real IP module is not included in every build; check `nginx -V` and packages before use. With PROXY protocol, listener and proxy must be configured in sync; never open a PROXY-protocol listener directly to the Internet.

## 7. Keeping an Aggregate Quota While Exempting Per-Client Quotas

A system may need two limiting layers:

- Per-client-IP quota so one client cannot consume all API resources.
- Aggregate quota per virtual host or service group so the backend stays protected under many concurrent clients.

For example, health checks are exempted from the per-IP quota yet still counted in the server's aggregate quota:

```nginx
http {
    geo $remote_addr $is_trusted_probe {
        default 0;
        10.20.30.15/32 1;
    }

    map "$request_method:$is_trusted_probe:$uri" $per_ip_key {
        default $binary_remote_addr;
        "~^(GET|HEAD):1:/healthz$" "";
    }

    limit_req_zone $per_ip_key zone=per_ip:10m rate=10r/s;
    limit_req_zone $server_name zone=per_server:10m rate=1000r/s;

    server {
        server_name api.example.test;

        location / {
            limit_req zone=per_ip burst=20 nodelay;
            limit_req zone=per_server burst=200;
            proxy_pass http://api_backend;
        }
    }
}
```

In this example, probe requests do not consume `per_ip` zone state due to the empty key, yet still use key `$server_name` in `per_server`. Thus a probe stream cannot generate unbounded load without any aggregate cap.

If operations require probes to be exempted from the aggregate quota as well, design a separate zone for total traffic excluding probes or isolate probe traffic onto a dedicated firewall-restricted virtual host/listener. Never erase all limits by exempting a shared key for every request.

Multiple `limit_req` directives in the same context can enforce multiple zones concurrently. Check logs and `$limit_req_status` to see which zone delayed/rejected a request.

## 8. limit_req Inheritance and Location-Based Exceptions

`limit_req` is inherited from the parent context if and only if the current context declares no `limit_req` directives. This creates a common pitfall:

```nginx
server {
    limit_req zone=per_ip burst=20;

    location / {
        proxy_pass http://api_backend;
    }

    location /healthz {
        # Omitting limit_req here does NOT mean exempted.
        proxy_pass http://health_backend;
    }
}
```

Location `/healthz` still inherits the rate limit from `server`. Omitting `limit_req` from a child location does not disable parent-declared limits.

If a child location declares another `limit_req` directive, parent-level directives are no longer inherited in that location. This can accidentally drop other critical quotas. Example:

```nginx
server {
    limit_req zone=per_ip burst=20;
    limit_req zone=per_server burst=200;

    location /healthz {
        limit_req zone=health_zone burst=5;
    }
}
```

This location uses only the `limit_req` declared inside itself; the two `server`-level zones are not automatically merged in. This is not a safe exemption method unless `health_zone` is tightly configured.

For complex policies, it is usually easier to keep applicable zones in a shared context and use conditional empty keys for the exact zone needing exemption. If using a separate location, rewrite all quotas that must remain and test URI traversal after rewrites/internal redirects.

## 9. How Path-Based Exemptions Can Create Vulnerabilities

A rule such as:

```nginx
map $uri $limit_req_key {
    default   $binary_remote_addr;
    /api/health "";
}
```

exempts every client calling that exact URI. If the endpoint runs heavy queries, returns detailed data, or is reachable from the Internet, attackers can concentrate traffic on the exempted path.

Assess:

- Is the endpoint genuinely lightweight and returning minimal status only?
- Is it exposed publicly via a CDN, ingress, or another virtual host?
- Should only `GET`/`HEAD` be exempted instead of all methods?
- Should exemption be restricted by trusted probe IP?
- Is a separate aggregate quota needed to protect the backend?
- Can the backend be accessed directly bypassing Nginx?

If only the load balancer needs to check the backend, a private health endpoint exposed only on a private network is usually safer than exempting a public health check path. Separating listeners/virtual hosts for probes allows dedicated firewalls and quotas, provided actual network paths and routing stay locked down.

## 10. Dry Run, Logging, and Observing Rate Limit Status

Before rolling out exemption policies, you can run rate limiting in dry run mode to observe which requests would be delayed/rejected without blocking them:

```nginx
limit_req_dry_run on;
limit_req_log_level notice;
limit_req_status 429;
```

`limit_req_dry_run on` lets Nginx log over-limit states without rejecting requests. Use it only during measurement/evaluation; once the policy is verified, turn dry run off so limits take effect.

`limit_req_dry_run` was added in Nginx 1.17.1. The `$limit_req_status` variable was added in Nginx 1.17.6; on older releases, omit it from log formats or upgrade Nginx first.

You can log status via `$limit_req_status` (in Nginx versions supporting this variable):

```nginx
log_format rate_audit
    '$remote_addr "$request" status=$status '
    'limit_req=$limit_req_status';

access_log /var/log/nginx/rate-audit.log rate_audit;
```

Common values of `$limit_req_status`:

| Value | Meaning |
| --- | --- |
| `PASSED` | Request processed without exceeding limit state |
| `DELAYED` | Request exceeded pace but was delayed per config |
| `REJECTED` | Request rejected for exceeding limit |
| `DELAYED_DRY_RUN` | Would be delayed, yet dry run did not actually delay |
| `REJECTED_DRY_RUN` | Would be rejected, yet dry run only logged it |

Not all older Nginx versions have this variable; check version/modules before putting it in log formats. Logs should distinguish health check URIs, probe sources, statuses, and per-zone outcomes if investigation is needed. Avoid logging credentials, `Authorization` headers, or tokens.

## 11. Lab: Exempting Internal Health Checks While Still Limiting APIs

This lab simulates an API backend and a health probe. Only `GET`/`HEAD` to exact `/healthz` from a trusted probe IP is exempted from the per-client zone. All other requests remain subject to the per-IP quota; all requests remain subject to the virtual host's aggregate quota.

### Step 1 — Prepare Test Backend

You can use an existing backend or a test HTTP server listening on `127.0.0.1:9200`. The backend should provide:
- `GET /healthz` returning `200 OK` with short body `ok`.
- `GET /api/items` returning dummy data and recording request counts.
- Other methods/paths returning simple responses for observation.

Do not expose lab endpoints publicly and do not use real data.

### Step 2 — Configure Nginx

Place `map`, `geo`, and `limit_req_zone` in the `http` context. Add the test server:

```nginx
http {
    geo $remote_addr $is_trusted_probe {
        default 0;
        127.0.0.1/32 1;
        ::1/128 1;
    }

    map "$request_method:$is_trusted_probe:$uri" $per_ip_key {
        default $binary_remote_addr;
        "~^(GET|HEAD):1:/healthz$" "";
    }

    limit_req_zone $per_ip_key zone=api_per_ip:10m rate=2r/s;
    limit_req_zone $server_name zone=api_per_server:10m rate=20r/s;

    server {
        listen 127.0.0.1:8089;
        listen [::1]:8089;
        server_name rate-limit-lab;

        limit_req_status 429;
        limit_req zone=api_per_ip burst=3 nodelay;
        limit_req zone=api_per_server burst=10 nodelay;

        location / {
            proxy_pass http://127.0.0.1:9200;
        }
    }
}
```

If the main config file already has `http {}`, add directives inside that existing context; do not create a second `http` block. With localhost listeners, probe tests from the same host will have source `127.0.0.1` or `::1`; if testing from another container, substitute the probe's actual source IP. Do not add broad ranges just to make the lab pass easily.

### Step 3 — Validate and Reload

```bash
sudo nginx -t
sudo nginx -T
sudo systemctl reload nginx
```

Ensure the backend is listening on port `9200` and Nginx can connect to it. If not using systemd, use the reload mechanism suited to your environment.

### Step 4 — Verify Health Checks Are Exempted from Per-IP Quota

Send multiple health check requests:

```bash
for i in 1 2 3 4 5 6; do
    curl -i http://127.0.0.1:8089/healthz
done
curl -i 'http://[::1]:8089/healthz'
```

These requests do not consume `api_per_ip` because the key is empty. They still pass through `api_per_server`, since the aggregate zone uses `$server_name`. If the aggregate quota is exceeded, requests can still receive 429.

### Step 5 — Verify APIs Remain Limited

Send a burst to the API:

```bash
for i in 1 2 3 4 5 6 7 8; do
    curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8089/api/items
done
```

With rate `2r/s` and burst `3 nodelay`, the first few requests may be accepted; requests beyond burst will receive 429. Exact counts depend on send timing, zone state, and other requests in the same zone.

### Step 6 — Verify Near-Match Methods/Paths Are Not Exempted

Test `POST` to the health endpoint and `GET` to a subpath:

```bash
curl -i -X POST http://127.0.0.1:8089/healthz
curl -i http://127.0.0.1:8089/healthz/details
```

These two requests do not match the exemption condition (method is not `GET`/`HEAD` or URI is not exact), so they still count toward `api_per_ip`.

### Step 7 — Verify Untrusted Sources Are Not Exempted

In the localhost lab, both `127.0.0.1` and `::1` are treated as trusted probes for test convenience. To prove the source condition, run Nginx in staging with at least one source address outside the probe CIDRs, or temporarily remove loopback addresses from `geo` and send requests from another host. Never simulate IPs by adding `X-Forwarded-For` unless Real IP and trusted proxies are properly configured.

### Step 8 — Revert and Confirm

- Switch `limit_req_dry_run` to `off` if enabled during observation.
- Remove test servers/listeners if no longer needed.
- Remove dummy backends and lab caches/logs if created.
- Run `nginx -t` before reloading the reverted configuration.
- Confirm production health checks and API quotas operate per policy.

## 12. Diagnosing Rate-Limit Exemption Errors

| Symptom | Possible Cause | How to Check and Fix |
| --- | --- | --- |
| Health checks still receive 429 | Map key non-empty, method/path mismatch, or aggregate quota still applies | Log `$limit_req_status`, inspect each zone and map value |
| All requests are exempted | Map returns empty string for `default` or overly broad regex | Set `default` to `$binary_remote_addr`; use exact URI/method/IP |
| Clients spoof headers to get exempted | Client-sent header used as trust signal | Remove header from condition; verify peer or trust only header-sanitizing proxies |
| All clients behind LB are exempted | Nginx sees LB IP and map exempts that IP | Configure Real IP with proper trust boundary or split out a separate health listener |
| Health checks exempted per-IP yet still get 429 | Another zone (e.g., aggregate quota) still counts requests | Check all active `limit_req`s; decide explicitly which zone to exempt |
| Location `/healthz` still hits server rate limit | `limit_req` on `server` is inherited | Use conditional empty key or declare complete policy in child context |
| Adding `limit_req` in location drops other quotas | Location with its own directive stops inheriting parent `limit_req`s | Redeclare all zones to enforce in the location |
| `POST /healthz` unexpectedly exempted | Map checks URI only without method | Combine `$request_method` with URI in `map` |
| `/healthz/details` also exempted | Regex/prefix match too broad | Use exact map key or regex anchored with `^` and `$` |
| Rate limits not shared across workers | Requests hit different zones or zone config is split | Verify zone names, shared memory, and loaded config |
| Dry run still lets requests pass | Expected behavior when dry run is on | Switch `limit_req_dry_run off` after measuring and validating |
| `$limit_req_status` missing | Nginx version lacks variable or `log_format` omits it | Check version and `log_format` declaration in `http` |
| Probes consume aggregate quota | Aggregate zone still counts `$server_name` key | Confirm whether intended; if not, create separate aggregate policy for probes |
| `nginx -t` reports unknown directive | `limit_req` module not built or directive in wrong context | Check `nginx -V`, module package, and config placement |

### Isolation Sequence

1. Identify all zones and `limit_req` directives applying to the request.
2. Record method, normalized URI, `$remote_addr`, and original peer if Real IP is active.
3. Inspect `map`/`geo` for that exact request; confirm default key is non-empty.
4. Check which zones receive an empty key and which still count the request.
5. Check `limit_req` inheritance across `http`/`server`/`location`.
6. Use dry run and `$limit_req_status` to observe before enabling blocking.
7. Run `nginx -t`, reload, and retest both legitimate and spoofed requests.

## 13. Self-Check Exercises and Suggested Answers

**Exercise 1.** How is a request with an empty key in `limit_req_zone` handled?

*Hint:* The request is not counted toward that zone's state; it may still be subject to other zones or protection mechanisms.

**Exercise 2.** Why should client-sent `X-Health-Check: true` not be used as an exemption condition?

*Hint:* Any client can add the header, so it does not prove the sender is a trusted probe.

**Exercise 3.** Is `burst=20 nodelay` a rate-limit exemption?

*Hint:* No. Burst only allows a bounded instantaneous excess; exceeding burst still results in rejection.

**Exercise 4.** Why is exempting exact `/healthz` safer than exempting all of `/health` with a broad regex?

*Hint:* Exact URI narrows scope and avoids accidentally exempting child endpoints with business logic.

**Exercise 5.** If `GET /healthz` is exempted, is `POST /healthz` counted toward quota?

*Hint:* Yes, if `map` combines method and marks only `GET`/`HEAD` with an empty key.

**Exercise 6.** A trusted probe IP traverses a load balancer, yet `$remote_addr` is a client IP. What should be checked?

*Hint:* Check the Real IP module, trusted proxies, sanitized headers, and the effective address `geo`/`map` actually evaluates.

**Exercise 7.** Why keep an aggregate quota when exempting per-IP quotas?

*Hint:* One probe or multiple probes should not generate unbounded load on the backend; an aggregate quota still protects shared capacity.

**Exercise 8.** If a child location declares no `limit_req`, does it inherit the `server`-level rate limit?

*Hint:* Yes. Directives are inherited when the child context declares no `limit_req` directives at all.

**Exercise 9.** If a child location declares its own `limit_req`, are `server`-level zones automatically retained?

*Hint:* No. When a location declares its own directive, it replaces the inherited set; you must redeclare any zones to keep.

**Exercise 10.** Does `limit_req_dry_run on` return 429 for over-quota requests?

*Hint:* It does not actually reject; it logs the simulated status to observe policies before enabling enforcement.

**Exercise 11.** Why is `User-Agent` not trustworthy proof of a health checker?

*Hint:* Any client can set a `User-Agent` matching a probe.

**Exercise 12.** Probes are exempted from the per-IP zone yet still receive 429. What cause should be checked first?

*Hint:* A `per-server` zone or another zone may still apply; inspect all directives and `$limit_req_status`.

## 14. Deployment Checklist and Conclusion

- [ ] Clearly list flows needing exemption: which probes, which endpoints, which methods, and why.
- [ ] Use conditional empty keys to exclude requests from only the specific `limit_req_zone` to exempt.
- [ ] Keep default key as `$binary_remote_addr` or intended quota key for all other requests.
- [ ] Prefer exact URIs and `GET`/`HEAD`; avoid broad paths or ambiguous regexes.
- [ ] Trust probe sources only within verified CIDRs; if behind proxies, configure Real IP with proper trust boundaries.
- [ ] Never use client-chosen headers or `User-Agent` as sole proof of exemption.
- [ ] Check other zones; an empty key in one zone does not exempt remaining zones.
- [ ] Keep an aggregate quota if needed to protect backend capacity.
- [ ] Understand `limit_req` inheritance; child locations without directives still inherit parent configs.
- [ ] If a location declares its own `limit_req`, redeclare every zone to maintain.
- [ ] Use dry run and `$limit_req_status` to measure before enabling enforcement.
- [ ] Test exempted requests, wrong methods, near-match paths, untrusted sources, and over-quota bursts.
- [ ] Run `nginx -t`, reload, and monitor logs post-deployment.

**Conclusion:** Safe rate-limit exemptions must be scoped by multiple verifiable conditions: trusted probe source, appropriate method, and exact URI. In Nginx, `map` can return an empty key so a request is not counted in one `limit_req_zone`; other zones continue protecting the system. Never use client-chosen headers or `User-Agent` as trust proof, never confuse `burst`/`nodelay` with exemptions, and remember `limit_req` in locations follows strict inheritance rules. Observe with dry run and status logs, test near-match unexempted requests, and only then enable enforcement.

### Official References

- [NGINX — ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html): `limit_req_zone`, empty keys, `limit_req`, burst, dry run, and status.
- [NGINX — ngx_http_map_module](https://nginx.org/en/docs/http/ngx_http_map_module.html): creating conditional variables with `map`.
- [NGINX — ngx_http_geo_module](https://nginx.org/en/docs/http/ngx_http_geo_module.html): classifying IPv4/IPv6 addresses.
- [NGINX — ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html): determining client IP behind trusted proxies.
- [NGINX — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): `log_format`, `access_log`, and observability variables.
