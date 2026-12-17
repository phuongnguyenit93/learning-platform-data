# Domain Name Resolution Timing Across Different Upstream Declaration Patterns

## 1. The Core Question: When Does Nginx Query DNS?

In the **Upstream DNS** chapter of the **NETWORK_PROXY_NGINX** module, a reverse proxy can send HTTP requests to a backend using an IP address or a domain name. Configurations can look very similar yet **the exact moment Nginx resolves the domain name can be completely different**:

```nginx
# Example A: statically declared upstream address
upstream app_pool {
    server backend.lab.test:3101;
}

# Example B: fixed hostname in proxy_pass
location /static/ {
    proxy_pass http://backend.lab.test:3101;
}

# Example C: hostname stored in a variable
location /runtime/ {
    set $target_host backend.lab.test;
    proxy_pass http://$target_host:3101$request_uri;
}

# Example D: upstream monitoring DNS record changes
# (only when supported by your Nginx version)
upstream dynamic_pool {
    zone dynamic_pool 64k;
    resolver 127.0.0.11 valid=10s;
    server backend.lab.test:3101 resolve;
}
```

These four snippets illustrate **independent configuration approaches**. They should not be mixed into one file without considering the `http`, `server`, `location` context or version requirements. For instance, the name `backend.lab.test` is for lab use only: testing it requires an appropriate DNS or hosts setup.

What learners need to answer is not merely "does Nginx use DNS or not," but also:

- Is the domain name resolved **at startup/reload**, **at request processing time**, or **continuously monitored/updated automatically**?
- Which resolver is used: the system (OS) resolver or the DNS resolver configured in Nginx?
- Is the old IP retained when the DNS record changes? For how long?
- When DNS fails to respond, does the error happen during `nginx -t`/startup or when receiving a request?
- Is adding `resolver` enough to make a statically declared hostname update automatically?

Understanding these points keeps Nginx operating reliably as a web server and reverse proxy alongside virtual hosts, `location`, upstreams/load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting when backend IPs change in Docker, Kubernetes, or service meshes.

## 2. Distinguishing Four Sources of Upstream Addresses

First, classify the target of Nginx's connection:

| Declaration | Does Nginx Need DNS Resolution? | Key Point |
| --- | --- | --- |
| `proxy_pass http://127.0.0.1:3101;` | No | IP literal; connects to the exact declared IP |
| `proxy_pass http://unix:/run/app.sock:;` | No | Unix socket on the same machine, not DNS |
| `proxy_pass http://backend.lab.test:3101;` | Yes, statically | Literal name is typically resolved when loading configuration |
| `upstream pool { server backend.lab.test:3101; }` | Yes, statically if `resolve` is absent | IP is captured when the configuration is loaded |
| `proxy_pass http://$target_host:3101;` | May need runtime DNS | Hostname in a variable uses runtime resolver if it does not match an upstream group name |
| `server backend.lab.test:3101 resolve;` in upstream | Yes, with address change monitoring | Requires `zone` and DNS resolver; check version support |

A string that looks like a domain name may be treated by Nginx as an **upstream group name**, not necessarily a name requiring a DNS query. Always inspect the `upstream` configuration as well, not just `proxy_pass`.

Example:

```nginx
upstream backend_cluster {
    server 127.0.0.1:3101;
    server 127.0.0.1:3102;
}

server {
    listen 127.0.0.1:18080;

    location / {
        proxy_pass http://backend_cluster;
    }
}
```

Here `backend_cluster` is an **Nginx-defined upstream group name**, not a hostname Nginx must query DNS for. Both `server` entries inside the group are IP literals, so there is no DNS step.

## 3. Literal Names in `proxy_pass`: Usually Resolved at Config Load

Consider:

```nginx
server {
    listen 127.0.0.1:18091;
    server_name fixed.lab.test;

    location / {
        proxy_pass http://backend.lab.test:3101;
        proxy_set_header Host $host;
    }
}
```

If Nginx finds no matching upstream group for the name, the **literal** hostname `backend.lab.test` is typically resolved via the system's name lookup mechanism **when Nginx loads the configuration**, i.e., at startup or reload. In the common case, the DNS/hosts result determines the backend IP in the active upstream configuration.

Timeline:

```text
T0   System resolves backend.lab.test -> 10.10.0.11
     nginx -t / start / reload: loads config, obtains address

T1   Client sends GET /orders
     Nginx connects to 10.10.0.11

T2   DNS record is changed to 10.10.0.12
     Nginx continues using the address loaded at T0

T3   Nginx is successfully reloaded
     Reloads config and re-looks up the name via the system
     New requests can use 10.10.0.12
```

**Key takeaway:** Do not assume that simply having a short DNS TTL makes Nginx automatically update the IP on a `proxy_pass` with a literal hostname. DNS TTL and when Nginx reloads its configuration are two separate things.

### 3.1. What Happens If the Name Cannot Be Resolved?

A static configuration can cause `nginx -t` or configuration loading to report an error such as:

```text
host not found in upstream "backend.lab.test"
```

If this happens, check DNS/hosts in the **environment where Nginx runs** before attempting a reload. With an already running configuration, a failed reload does not mean the new configuration was applied.

Because the name resolution system used at this step differs from Nginx's runtime DNS resolver, adding:

```nginx
resolver 127.0.0.11 valid=10s;
```

to a `server` or `http` block **does not automatically turn** a literal hostname in `proxy_pass` into a dynamically updated IP configuration. Runtime DNS requires using an appropriate mechanism such as a variable host or `resolve` in a supported upstream.

### 3.2. Multiple A or AAAA Records at Load Time

If DNS returns multiple addresses for the same hostname, Nginx can populate multiple upstream addresses at the time the configuration is loaded. IP selection depends on the declaration style and upstream selection mechanism. However, that list of addresses can still **go stale** when A/AAAA records change.

Do not confuse "having multiple IPs rotated round-robin" with "having continuous DNS checking."

## 4. Hostnames in `upstream server`: Static Without `resolve`

A common pattern is explicitly defining a backend group:

```nginx
upstream api_pool {
    server api-a.service.test:8080 weight=2;
    server api-b.service.test:8080 weight=1;
}

server {
    listen 127.0.0.1:18092;
    server_name api.lab.test;

    location / {
        proxy_pass http://api_pool;
        proxy_set_header Host $host;
    }
}
```

There are **two layers of names**:

1. `api_pool` is the logical Nginx group name; DNS is not queried for this name.
2. `api-a.service.test` and `api-b.service.test` are hostnames in the `server` directives that must be resolved to IP addresses.

Without enabling DNS tracking via `resolve`, hostnames in `server` lines are typically resolved when Nginx loads the configuration and **do not change IPs automatically based on TTL while the master/workers continue running the old configuration**.

| Event | Static Upstream Group |
| --- | --- |
| Nginx starts and hostnames are valid | Fetches DNS addresses to build peers |
| DNS updates backend IP | Running peers may continue holding the old IP |
| Running `nginx -t` | Validates configuration in a test process; **does not reload** workers |
| Successful Nginx reload | New configuration is loaded, names are re-resolved |
| Container rollout changes IPs | Risk of connecting to old IP unless refreshed via a proper mechanism |

Nginx reloads gracefully: old workers may keep serving already-accepted connections/requests while new workers use the reloaded configuration. Therefore, the IP switchover cannot be expected to happen at a single instant across all existing connections.

### 4.1. Do Not Use Uncontrolled Continuous Reloads as a DNS Watcher

An operational system can trigger reloads intentionally when backends change, provided it is designed with event handling, `nginx -t` validation, protection against reload storms, error monitoring, and preservation of in-flight connections. A failed reload must not be treated as a successful update.

If backends change IPs frequently, consider runtime DNS or proper service discovery instead of relying purely on arbitrary reload loops.

## 5. Variables in `proxy_pass`: Runtime DNS with `resolver`

An important distinction:

```nginx
server {
    listen 127.0.0.1:18093;
    server_name runtime.lab.test;

    resolver 127.0.0.11 valid=10s ipv6=off;
    resolver_timeout 2s;

    location / {
        set $target_host backend.lab.test;

        proxy_pass http://$target_host:3101$request_uri;
        proxy_set_header Host $host;
    }
}
```

This example is **for Nginx running inside a Docker network with embedded DNS at `127.0.0.11`**, not a universal template for Nginx running directly on a host. Replace the resolver address with a DNS server actually reachable **from Nginx's own environment**.

When `proxy_pass` uses a variable as the hostname:

1. Nginx evaluates the variable while processing the request.
2. If the resulting hostname matches a defined upstream group, Nginx can use that group.
3. If it is not a group name, Nginx uses the configured DNS resolver to obtain the IP at runtime.
4. DNS results can be **cached per TTL/`valid`**, so **it does not mean a new DNS query on every single request**.
5. Once the record expires per the cache mechanism and needs re-resolution, subsequent requests can use the new IP.

### 5.1. What If No `resolver` Is Configured?

If a variable hostname needs resolution and Nginx has no runtime DNS server configured, requests typically fail and the error log may contain:

```text
no resolver defined to resolve backend.lab.test
```

This is a **request-processing error**, distinct from `host not found in upstream` when loading a literal hostname. It indicates you chose a variable-based approach without setting up an appropriate resolver.

If a resolver is configured but DNS returns NXDOMAIN, times out, or the DNS server is unreachable, the request may also receive **502 Bad Gateway** with name-resolution details in the error log. That is not necessarily an HTTP 502 emitted by the backend itself.

### 5.2. Role of `valid` and TTL

Example:

```nginx
resolver 127.0.0.11 valid=10s ipv6=off;
resolver_timeout 2s;
```

- `resolver 127.0.0.11`: the DNS server address that Nginx queries at runtime.
- `valid=10s`: specifies how long Nginx considers the DNS result valid, **overriding the returned TTL per resolver behavior**.
- `ipv6=off`: sends only IPv4 queries when the lab/backend does not support IPv6; not an option to enable indiscriminately in every environment.
- `resolver_timeout 2s`: wait timeout for the DNS resolution process.

If `valid` is omitted, caching duration normally relies on the DNS TTL. With `valid`, choose a duration balancing fast IP updates against DNS query load.

**Do not claim Nginx queries DNS strictly once every 10 seconds.** Re-query timing depends on cache expiration, actual requests needing resolution, and resolver mechanics. Nginx can also cache results for the valid period instead of querying DNS on every request.

### 5.3. Be Careful with URIs When `proxy_pass` Uses Variables

When variables appear in `proxy_pass`, URI passing follows distinct rules; do not blindly copy the prefix-replacement behavior of `proxy_pass http://host/;` to every case.

In the example:

```nginx
set $target_host backend.lab.test;
proxy_pass http://$target_host:3101$request_uri;
```

`$request_uri` represents the client's original URI including query string, e.g., `/orders?id=7`. It ensures the upstream request preserves the client's path/query as intended by the lab.

If the URI was rewritten internally beforehand, `$request_uri` might not reflect the rewritten URI. When the post-rewrite path is needed, use `$uri`, `$is_args`, and `$args` consistently. Avoid appending the query string twice.

### 5.4. Do Not Take Hostnames from the Client Without Control

**Dangerous** example:

```nginx
# DO NOT USE: the client chooses which server Nginx connects to.
set $target_host $arg_target;
proxy_pass http://$target_host:8080;
```

This can lead to **SSRF, internal IP access, and abusing Nginx as an open proxy**. When using variables, select hostnames only from a **trusted allowlist** or fixed operator-controlled mapping—never pass client-controlled `Host`, query params, or headers directly as network targets.

## 6. Tracking DNS Changes in `upstream` Using `resolve`

On Nginx versions supporting `resolve` on `upstream server` lines, you can instruct Nginx to **monitor hostname IP changes and update peers without reloading**.

Example:

```nginx
upstream dynamic_pool {
    zone dynamic_pool 64k;

    resolver 127.0.0.11 valid=10s ipv6=off;

    server backend.lab.test:3101 resolve;
}

server {
    listen 127.0.0.1:18094;
    server_name watched.lab.test;

    location / {
        proxy_pass http://dynamic_pool;
        proxy_set_header Host $host;
    }
}
```

**Prerequisites:**

1. The `upstream` group must reside in a **shared memory zone** via `zone` so state/addresses can be updated.
2. There must be a DNS resolver for the group, e.g., `resolver` declared in the `upstream` context on supported versions.
3. The `server` line must include the **`resolve`** parameter.
4. The hostname must receive valid DNS answers, the backend server must listen on the right port, and the network must permit Nginx to connect.
5. **Check version/edition**: the `resolve` parameter and `resolver` inside `upstream` are supported in **NGINX Open Source starting from 1.27.3**; older Open Source versions may lack them (previously tied to the commercial edition). Do not copy the config verbatim to an older machine without checking.

Check version:

```bash
nginx -v
nginx -V
sudo nginx -t
```

If the parser reports `invalid parameter "resolve"` or `"resolver" directive is not allowed here`, it may be a syntax support limitation of the installed build, **not a DNS TTL bug**. Do not try to "fix" it by removing `zone` while keeping `resolve`.

### 6.1. When Does Upstream `resolve` Query DNS?

At group initialization and during operation, the upstream resolver mechanism refreshes the peer list according to DNS results, TTL/`valid`, without requiring a reload. Key points to emphasize:

- It does not freeze the IP list from config load time like `server hostname` without `resolve`.
- DNS is used **to update the peer address set**, without needing a variable hostname in every `proxy_pass`.
- `proxy_pass http://dynamic_pool;` still references the **group name**, so IP updates happen inside the upstream group rather than resolving the group name via DNS.
- In-flight requests or already-established keepalive connections may continue using the old IP for some time. DNS updates do not automatically sever all live connections.

### 6.2. Choosing Between Variables and `resolve`

| Criterion | Variable `proxy_pass` | `upstream server ... resolve` |
| --- | --- | --- |
| Runtime DNS | When the variable hostname needs lookup and cache expires | Via peer tracking/updating inside the upstream |
| Requires `resolver` | Yes, when hostname is not an upstream group | Yes, inside `upstream` on supported versions |
| Requires `zone` | Not necessarily | Yes, for automatic peer updates |
| Upstream group features | Needs custom design for weights/`least_conn`/`backup` | Works directly inside the upstream group |
| URI in `proxy_pass` | Requires attention to variable-specific URI rules | Standard behavior like proxying to a group name |
| Version constraints | Runtime `resolver` has existed for a long time | Upstream `resolve` requires version/edition check |
| Use case | Selecting a host from a trusted set per request | Backend's IP list changes dynamically via DNS |

## 7. Resolution Timing Summary Table: One-Page Reference

| Nginx Configuration | When the Name Is Resolved | Auto-Updates IP on DNS Change? | Conditions |
| --- | --- | --- | --- |
| `server 10.0.0.11:8080;` | No DNS | Not applicable | IP literal |
| `proxy_pass http://10.0.0.11:8080;` | No DNS | Not applicable | IP literal |
| `proxy_pass http://api.example.test:8080;` | Config load (start/reload) | Usually **no** | Literal host, no variables |
| `upstream p { server api.example.test:8080; }` | Config load (start/reload) | **No**, without `resolve` | Static upstream group |
| `proxy_pass http://p;` with `upstream p {...}` | `p` is a group name, no DNS needed | Follows how peers in the group behave | Check each `server` line |
| `proxy_pass http://$host_var:8080;` | At runtime when hostname needed; cached | **Possible**, when DNS cache expires and Nginx re-queries | DNS resolver configured; host from trusted source |
| `upstream p { ... server api.example.test:8080 resolve; }` | Upstream resolver initializes/watches changes | **Yes**, per TTL/`valid` | `zone`, `resolver`, supported version |

Remember: **DNS TTL, keepalive connections, and Nginx reload are three different clocks.** An expired DNS response does not force an active TCP connection to close immediately; a reload also lets old workers finish accepted connections.

## 8. Hands-On Lab with Two Loopback Addresses

This lab is designed so learners can see a backend **change IP while keeping the same port**. There are two sets of steps: testing a static hostname via the OS, and testing runtime DNS via a resolver whose record can be switched. Do not run on production hosts.

### 8.1. Sample HTTP Backends on Two IPs

In a Linux VM, addresses in `127.0.0.0/8` are typically loopback. We use `127.0.0.2:3101` and `127.0.0.3:3101` to simulate two distinct IPs:

```text
Backend A: 127.0.0.2:3101
Backend B: 127.0.0.3:3101
Nginx:     127.0.0.1:18091, 18093, 18094
```

If your environment disallows binding those addresses, substitute two containers or configured loopback IPs, updating the examples consistently.

Create `backends.js` in your lab directory:

```javascript
const http = require("node:http");

for (const [ip, id] of [
  ["127.0.0.2", "A"],
  ["127.0.0.3", "B"]
]) {
  const server = http.createServer((req, res) => {
    res.writeHead(200, {
      "Content-Type": "text/plain; charset=utf-8",
      "X-Backend-ID": id
    });
    res.end("backend=" + id + " ip=" + ip +
            " method=" + req.method + " uri=" + req.url + "\n");
  });
  server.listen(3101, ip, () => {
    console.log(id + " at http://" + ip + ":3101");
  });
}
```

Run:

```bash
node backends.js
```

Test each backend directly:

```bash
curl --noproxy '*' -i http://127.0.0.2:3101/health
curl --noproxy '*' -i http://127.0.0.3:3101/health
```

Both return 200 but with distinct `X-Backend-ID: A` and `X-Backend-ID: B` headers. If direct requests fail, do not move on to DNS/Nginx testing yet.

### 8.2. Operating System DNS Check

For a static hostname, the system resolver can read the hosts file and DNS per host/container policy.

On an **isolated lab VM**, prepare a single managed mapping:

```text
127.0.0.2  backend.lab.test
```

If using `/etc/hosts`, edit it via appropriate admin tooling; do not append conflicting duplicate lines or modify system files on production hosts. Back up the original file before editing and restore it after the lab.

Verify with:

```bash
getent ahostsv4 backend.lab.test
```

Expected output contains `127.0.0.2`. **`getent` checks OS name resolution**, not Nginx's runtime DNS cache directly.

### 8.3. Nginx Server Using a Static Hostname

Assuming the lab file is included under `http`:

```nginx
upstream static_dns_pool {
    server backend.lab.test:3101;
}

server {
    listen 127.0.0.1:18091;
    server_name static.lab.test;

    location / {
        proxy_pass http://static_dns_pool;
        proxy_set_header Host $host;
    }
}
```

After `nginx -t` and reload, call:

```bash
curl --noproxy '*' -i \
  --resolve 'static.lab.test:18091:127.0.0.1' \
  http://static.lab.test:18091/health
```

Expected: the request reaches backend A. If you then change the **OS hosts/DNS** mapping so `backend.lab.test` points to `127.0.0.3` **without reloading Nginx**, the running Nginx can continue hitting A. Once reloaded successfully, Nginx re-resolves the name and new requests can hit B.

**Do not confuse this step with the runtime resolver:** even with an external DNS server, `/etc/hosts` is usually not queried by Nginx's runtime resolver. Testing dynamic DNS therefore requires an actual DNS server serving changing records.

## 9. Runtime DNS Lab Using a Resolver on a Dedicated Port

To test DNS without altering machine-wide DNS, you can run a tiny DNS server **strictly inside the lab VM**. The example below uses Node.js to serve an A record for `backend.lab.test` over UDP port **5353**. Port 5353 avoids needing privileges to bind port 53; bind it on `127.0.0.1`.

This is an **ultra-minimal DNS stub for learning**, not a full DNS server (no TCP fallback, full EDNS, abuse protection, or production security policies).

Create `dns-lab.js`:

```javascript
const dgram = require("node:dgram");
const server = dgram.createSocket("udp4");

let currentIp = "127.0.0.2";

server.on("message", (packet, remote) => {
  if (packet.length < 17) return;
  if (packet.readUInt16BE(4) !== 1) return; // 1 question

  // Read uncompressed DNS name in question.
  let pos = 12;
  const labels = [];
  while (pos < packet.length) {
    const len = packet[pos++];
    if (len === 0) break;
    if (len > 63 || pos + len > packet.length) return;
    labels.push(packet.toString("ascii", pos, pos + len));
    pos += len;
  }
  if (pos + 4 > packet.length) return;

  const qtype = packet.readUInt16BE(pos);
  const qclass = packet.readUInt16BE(pos + 2);
  const name = labels.join(".").toLowerCase();
  const ok = name === "backend.lab.test" && qtype === 1 && qclass === 1;

  const header = Buffer.alloc(12);
  packet.copy(header, 0, 0, 2);       // DNS transaction ID
  header.writeUInt16BE(ok ? 0x8180 : 0x8183, 2);
  header.writeUInt16BE(1, 4);        // QDCOUNT
  header.writeUInt16BE(ok ? 1 : 0, 6); // ANCOUNT

  const question = packet.subarray(12, pos + 4);
  const octets = currentIp.split(".").map(Number);

  // Return A record, 2-second TTL.
  const answer = ok ? Buffer.from([
    0xc0, 0x0c, 0x00, 0x01, 0x00, 0x01,
    0x00, 0x00, 0x00, 0x02, 0x00, 0x04,
    ...octets
  ]) : Buffer.alloc(0);

  const response = Buffer.concat([header, question, answer]);
  server.send(response, remote.port, remote.address);
});

server.bind(5353, "127.0.0.1", () => {
  console.log("DNS lab 127.0.0.1:5353, backend.lab.test -> " + currentIp);
  console.log("Type 2 or 3 then press Enter to switch the record IP.");
});

process.stdin.setEncoding("utf8");
process.stdin.on("data", (line) => {
  const digit = line.trim();
  if (digit !== "2" && digit !== "3") return;
  currentIp = "127.0.0." + digit;
  console.log("DNS backend.lab.test -> " + currentIp);
});
```

Run in a separate terminal:

```bash
node dns-lab.js
```

If `dig` is available, test the stub directly:

```bash
dig @127.0.0.1 -p 5353 backend.lab.test A +short
```

Initially expect `127.0.0.2`. Type `3` and press Enter in the DNS stub terminal; the next `dig` returns `127.0.0.3`. Type `2` to restore. This proves only that the lab DNS server changed the record; it does not yet prove Nginx is using the new IP.

**Limitation:** The DNS stub only handles direct A queries; therefore Nginx configurations using it should set `ipv6=off` to avoid AAAA queries, and only point to the defined hostname.

### 9.1. Nginx Configuration with Variables and Runtime `resolver`

In the Nginx config **on the same VM** as the DNS stub:

```nginx
server {
    listen 127.0.0.1:18093;
    server_name runtime.lab.test;

    resolver 127.0.0.1:5353 valid=2s ipv6=off;
    resolver_timeout 2s;

    location / {
        set $target_host backend.lab.test;
        proxy_pass http://$target_host:3101$request_uri;
        proxy_set_header Host $host;
    }
}
```

After `nginx -t` and reload:

```bash
curl --noproxy '*' -i \
  --resolve 'runtime.lab.test:18093:127.0.0.1' \
  http://runtime.lab.test:18093/check?id=1
```

Initially expect `X-Backend-ID: A`.

In the DNS stub terminal, type `3`. After the runtime DNS cache expires (for example, wait more than 2 seconds), call the same URL again. Expect backend B to return `X-Backend-ID: B` **without reloading Nginx**.

If the output has not changed, verify that `dig` returns the new IP, the `resolver` config points to the right port, the cache duration has elapsed, the request actually hits this location, and Nginx is not reusing an open upstream connection.

### 9.2. Upstream `resolve` Configuration with the DNS Stub

**Only run this on a version/edition that supports `server ... resolve`**, such as NGINX Open Source 1.27.3 or later:

```nginx
upstream watched_pool {
    zone watched_pool 64k;
    resolver 127.0.0.1:5353 valid=2s ipv6=off;

    server backend.lab.test:3101 resolve;
}

server {
    listen 127.0.0.1:18094;
    server_name watched.lab.test;

    location / {
        proxy_pass http://watched_pool;
        proxy_set_header Host $host;
    }
}
```

After `nginx -t`/reload, run:

```bash
curl --noproxy '*' -i \
  --resolve 'watched.lab.test:18094:127.0.0.1' \
  http://watched.lab.test:18094/check?id=1
```

Switch the DNS stub from `127.0.0.2` to `127.0.0.3`, wait for the old DNS entry to expire, and call again. When name tracking is working, the selected backend can switch from A to B without a reload.

**Testing note:** DNS refresh and peer updates are asynchronous; do not declare failure from a single request right at the 2-second boundary. Retry several times after the TTL and check the logs.

### 9.3. Comparing the Approaches with the Same Hostname

| Action | Static Upstream Without `resolve` | Runtime Variable `proxy_pass` | Upstream `server ... resolve` |
| --- | --- | --- | --- |
| DNS stub switches A from .2 to .3 | No effect if static holds IP from hosts/OS | Can use .3 once runtime cache expires | Can update peer to .3 |
| Without reloading Nginx | Usually keeps hitting loaded IP | Can update | Can update |
| Reload Nginx while OS hosts still says .2 | Keeps getting .2 from OS | Runtime still queries DNS stub | Upstream resolver still queries DNS stub |
| DNS server becomes unreachable | Old static address can still be used | New lookups may fail | Cannot refresh peers; existing peer behavior depends on state/cache |
| Requires Nginx `resolver` | No, when literal name was resolved by OS | Yes | Yes |
| Requires upstream `zone` | No for simple static config | Not necessarily | Yes |

The table clarifies an easily confused point: **OS hosts and the DNS stub on port 5353 are two different name sources**. If OS hosts still contains `127.0.0.2 backend.lab.test`, reloading a static upstream still picks up `.2` even when the DNS stub has already switched to `.3`. This test cleanly distinguishes resolution source from resolution timing.

## 10. DNS Cache, Keepalive, and the IP Transition Process

A domain name may already return a new IP while an old TCP connection remains open.

```text
DNS:   backend.lab.test -> 10.10.0.11  (initially)
       backend.lab.test -> 10.10.0.12  (after TTL)

Nginx: DNS cache expires / peer updated
TCP:   old keepalive connection to 10.10.0.11 may still exist
```

**Do not conflate**:

- **DNS TTL/`valid`:** how long Nginx considers resolution info valid.
- **Upstream keepalive:** how long and how many idle connections are kept for reuse.
- **Request duration:** how long an already-started request takes to receive its response.
- **Graceful reload:** old workers can keep finishing in-flight requests while new workers use the new configuration.

If you want to drain traffic off a backend whose IP is being retired, DNS updates are only part of the process. The orchestrator also has to manage readiness, connection draining, health, and keeping the old backend serving during the transition window.

### 10.1. DNS Round Robin Is Not a Health Check

A hostname can return multiple A/AAAA records. Nginx can use multiple addresses and distribute connections according to its policy, but **DNS returning an IP does not guarantee that IP is healthy**.

If an address is unreachable, policies like `proxy_next_upstream`, `max_fails`, and `fail_timeout` govern error handling and failover within their scope. Conversely, a backend can still return 500 even when DNS is completely normal.

### 10.2. Negative DNS Results and Transient Errors

- **NXDOMAIN:** DNS reports that the name does not exist.
- **SERVFAIL:** DNS could not complete resolution.
- **DNS timeout:** no response received in time.
- **No route to DNS:** Nginx cannot reach the resolver.
- **Name returns IPv6, but backend does not listen on IPv6:** DNS is valid, yet upstream connection fails.

Distinguish DNS errors from TCP errors and backend HTTP errors. DNS may also apply negative caching depending on the resolver; upon recovery, check remaining cache lifetimes and the actual lookup path.

## 11. Docker, Kubernetes, and Services with Changing Addresses

### 11.1. Docker

In appropriate Docker networks, internal DNS is commonly provided at `127.0.0.11` **inside the container**. A config like:

```nginx
resolver 127.0.0.11 valid=10s;
```

can be valid when Nginx **runs inside a container on that network** and Docker DNS is active. It is not automatically valid for Nginx running on a Linux host or in other containers/networks.

If a backend container is recreated and gets a different IP, a literal hostname resolved at Nginx startup can go stale. A runtime resolver or `server ... resolve` (if supported) can update peers without a reload.

### 11.2. Kubernetes

In Kubernetes, a standard Service DNS typically resolves to a **stable ClusterIP**; behind it, Kubernetes routes traffic to Pods. In that case, DNS does not necessarily change on every Pod rollout.

A **headless Service** can return the list of endpoint/Pod IPs, changing as Pods are added or removed. When you want Nginx to track those IPs, runtime DNS or dynamic upstreams can be suitable. However:

- Nginx must use a **DNS server reachable from inside the Pod/namespace**.
- Service names, search domains, and DNS behavior depend on cluster configuration.
- DNS record updates are not equivalent to perfect health/readiness tracking.
- Endpoint updates, keepalive, and connection draining still need to be accounted for.

Do not copy Docker's `127.0.0.11` into Kubernetes out of habit. Verify the real DNS server in the environment where Nginx runs.

### 11.3. Infrastructure with DNS Load Balancing

If a public domain returns multiple IPs with a short TTL, a literal Nginx proxy may still retain the IP set from config load time. If failover requires tracking continuously changing DNS, choose an appropriate dynamic mechanism and measure actual behavior. DNS alone does not guarantee session stickiness, health, retries, or data consistency across replicas.

## 12. DNS for HTTPS Upstreams and the SNI Question

In an HTTP proxy, DNS decides the connection IP. With **HTTPS upstreams**, beyond the IP you must also verify the backend's TLS identity.

Example when Nginx is permitted to reach a backend over HTTPS:

```nginx
server {
    listen 127.0.0.1:18095;
    server_name secure-gateway.lab.test;

    resolver 127.0.0.11 valid=10s;

    location / {
        set $backend_host api.service.test;

        proxy_pass https://$backend_host:443$request_uri;

        proxy_ssl_server_name on;
        proxy_ssl_name $backend_host;

        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /path/to/trusted-ca.pem;

        proxy_set_header Host $backend_host;
    }
}
```

This is an **explanatory pattern**, not a ready-to-run config: it requires real DNS, an HTTPS backend, and a trusted CA. Meaning:

- `proxy_pass https://...`: TLS connection to the upstream.
- `proxy_ssl_server_name on;`: enables sending SNI when connecting to the upstream.
- `proxy_ssl_name $backend_host;`: specifies the name used for SNI and certificate verification.
- `proxy_ssl_verify on;` with `proxy_ssl_trusted_certificate`: instructs Nginx to verify the backend certificate against a trusted CA.

DNS returning a new IP does not prove that IP has the right TLS identity. If the certificate does not match the hostname or the CA is untrusted, the HTTPS connection should be treated as invalid under verification policy. Never disable verification just to "fix DNS."

## 13. Troubleshooting by Stage

| Symptom | Stage Where It Occurs | How to Check |
| --- | --- | --- |
| `host not found in upstream` during `nginx -t` | Static hostname cannot be resolved at config load | OS DNS/hosts from Nginx's environment |
| `no resolver defined to resolve ...` on request | Variable host needs runtime DNS, but `resolver` is missing | Variable `proxy_pass` and effective `resolver` |
| 502 with `could not be resolved` | Runtime DNS fails to return a valid result | DNS server, hostname, TTL, NXDOMAIN, logs |
| Nginx still uses old IP after DNS change | Static declaration or valid TTL/keepalive cache | Declaration type, reload, `valid`, upstream log |
| `invalid parameter "resolve"` | Version/edition does not support the syntax | `nginx -v`, docs for the installed build |
| `"resolver" directive is not allowed here` | Invalid context or unsupported version | `nginx -T`, `resolver` context and version |
| DNS changed, yet requests hit old Pod | Keepalive, caching, Service abstraction, or in-flight request | DNS, TCP, upstream logs, readiness |
| 502 `connect() failed` | DNS may be right, but TCP connection fails | Actual IP/port, firewall, backend listener |
| 504 upstream timed out | Slow connection/response after upstream was selected | `proxy_connect_timeout`, `proxy_read_timeout`, and backend |
| HTTPS upstream certificate error | Invalid TLS identity | CA, SNI, `proxy_ssl_name`, cert SAN |
| Multiple addresses, intermittent backend errors | Some peers healthy, others unhealthy | DNS A/AAAA, active health, upstream logs |
| Nginx container cannot find host | Wrong DNS server/namespace or network | Resolver from inside container, hostname, Docker/K8s network |

### 13.1. Checking Information from the OS and DNS Server

```bash
nginx -v
sudo nginx -t
sudo nginx -T

# Look up using the OS resolver.
getent ahostsv4 backend.lab.test

# If dig and a custom resolver are available.
dig @127.0.0.1 -p 5353 backend.lab.test A +short
```

**Do not equate the outputs:** `getent` can read `/etc/hosts`, whereas `dig @server` queries the specified DNS server. Nginx's runtime resolver does not normally consult `/etc/hosts` like OS name lookup does.

### 13.2. Logging to See Which IP Nginx Actually Connects To

Define in the `http` context:

```nginx
log_format dns_lab
    'host=$host request="$request" '
    'status=$status upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_time="$upstream_response_time"';
```

Apply in the lab `server`:

```nginx
access_log /var/log/nginx/dns-lab-access.log dns_lab;
```

Variables:

- `$upstream_addr`: address(es) connected to or attempted.
- `$upstream_status`: response code(s) from the attempts, if any.
- `$upstream_response_time`: time taken to receive the upstream response.
- `$status`: final code received by the client.

Commands to read the logs:

```bash
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/dns-lab-access.log
```

When changing DNS, **recording the timestamp** and `$upstream_addr` before and after is far more convincing than looking at HTTP 200 alone. A backend may return 200 even while Nginx is still pointing at the old IP.

Log paths vary by package and container. `nginx -T` can print sensitive details and should be sanitized before sharing.

## 14. Security and Operations for Reverse Proxy DNS

Practical risks:

1. **Untrusted resolver:** using an inappropriate external DNS server can leak internal service names or return wrong IPs. Choose a managed, controlled DNS within your infrastructure.
2. **SSRF via variable hostnames:** never let users supply arbitrary hostnames for Nginx to proxy to localhost, metadata services, private networks, or internal hosts.
3. **Unexpected record changes:** track record sources, TTL, valid addresses, and consequences if the backend is not ready yet.
4. **No health check:** DNS only provides addresses; the system needs readiness/health/retry policies matching requirements.
5. **Inconsistent IPv6:** if the resolver returns AAAA while the app does not listen on IPv6, connections can fail; do not blindly disable IPv6 if the environment relies on dual-stack.
6. **Overly long DNS cache:** slows shifting traffic off a failing IP; overly short cache increases DNS load. Measure actual needs.
7. **Multiple Nginx replicas:** each instance has its own cache/resolver and refresh timing; do not assume cluster-wide simultaneous updates.
8. **Backend HTTPS certificates:** verify SNI, hostname, and CA—not just the IP from DNS.
9. **Uncontrolled reloads:** always run `nginx -t` before reloading, and monitor workers/in-flight connections and errors after changes.
10. **Misusing public DNS for internal names:** in Docker/Kubernetes, prefer the platform's service DNS according to network design.

When high reliability is required, document a runbook covering: who owns the domain, current TTL, Nginx's DNS source, peer update mechanism, how to observe connected IPs, and the rollback plan.

## 15. Practice Exercises

### Exercise 1 — Classify Resolution Timing

Given these configuration snippets:

```nginx
# A
proxy_pass http://10.0.0.11:8080;

# B
proxy_pass http://api.service.test:8080;

# C
set $backend api.service.test;
proxy_pass http://$backend:8080$request_uri;

# D (inside an upstream with zone and resolver)
server api.service.test:8080 resolve;
```

Determine for each snippet: whether DNS is used, at which stage DNS occurs, whether the IP updates automatically, support prerequisites, and how to verify.

### Exercise 2 — DNS Changed, Nginx Did Not

A static upstream configuration uses `backend.lab.test`. At startup the OS resolver returned `127.0.0.2`, which was later changed to `127.0.0.3`.

1. Before reloading, predict which IP Nginx still uses.
2. Run `getent` and compare it against `$upstream_addr`.
3. After `nginx -t` and a successful reload, predict the address for new requests.
4. Explain why in-flight connections may still follow the old configuration during a graceful reload.

### Exercise 3 — Runtime Resolver and TTL

Using the DNS stub and Nginx variable `proxy_pass` in the lab, change the A record from `.2` to `.3` and measure how many seconds it takes for new requests to switch backends. Explain why `valid=2s` does not mean every request triggers a DNS query.

### Exercise 4 — Upstream `resolve` by Version

On a supported Nginx machine, configure `zone`, `resolver`, and `server ... resolve`. Test IP switching with the DNS stub. If the installed build does not support it, record the version, the error from `nginx -t`, and propose a compatible alternative such as a runtime variable or managed reloads.

### Exercise 5 — Troubleshooting Errors by Timing

Suppose Nginx is running normally and DNS fails for 15 seconds.

- Why can an already-loaded static hostname config keep connecting to the old IP?
- Why might a request using a variable hostname return 502 once the DNS cache expires?
- What does `resolver_timeout` help with, and what does it not help with?
- Why does simply increasing `proxy_read_timeout` not directly fix DNS NXDOMAIN?

### Exercise 6 — Designing for Docker/Kubernetes

Compare Nginx in a Docker network using service-name DNS with Nginx in Kubernetes proxying to a ClusterIP Service or a headless Service. For each model, decide whether dynamic re-resolution is needed, where to get the resolver address, who handles health, and how to avoid connecting to retired IPs.

### Acceptance Criteria

- Distinguish literal hostnames, upstream group names, variable hostnames, and `server ... resolve`.
- Clearly explain how resolution at start/reload differs from runtime caching via DNS TTL/`valid`.
- Do not assume adding `resolver` automatically makes every literal `proxy_pass` update its IP.
- Know the `zone`, `resolver`, and version requirements for dynamic upstream `resolve`.
- Verify the real IP via `$upstream_addr` rather than relying solely on HTTP status.
- Understand the difference between OS hosts lookup and Nginx's DNS resolver.
- Explain the impact of keepalive, DNS TTL, readiness, and graceful reloads.
- Identify SSRF risks, trusted DNS, and TLS verification when backend IPs change.

## 16. References

- [NGINX HTTP Proxy Module — proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass): Upstream URLs, variables, and URI rules.
- [NGINX HTTP Upstream Module — server](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#server): Peer names and the `resolve` parameter.
- [NGINX HTTP Upstream Module — zone](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#zone): Shared memory for dynamic upstreams.
- [NGINX HTTP Upstream Module — resolver](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#resolver): DNS resolver in supported upstreams.
- [NGINX HTTP Core Module — resolver](https://nginx.org/en/docs/http/ngx_http_core_module.html#resolver): Runtime DNS in `http`, `server`, and `location` contexts.
- [NGINX HTTP Core Module — resolver_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#resolver_timeout): Wait timeout for DNS resolution.
- [NGINX HTTP Proxy Module — proxy_ssl_server_name](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_server_name): SNI for HTTPS upstreams.
- [NGINX HTTP Log Module](https://nginx.org/en/docs/http/ngx_http_log_module.html): Request and upstream logging to trace connected addresses.
- [curl manual](https://curl.se/docs/manpage.html): `--resolve`, `-i`, and `-v` for verifying connections.
