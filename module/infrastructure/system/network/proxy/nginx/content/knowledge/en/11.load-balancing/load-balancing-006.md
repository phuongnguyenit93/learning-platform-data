# Impact of NAT, Upstream Proxies, and Client IP on `ip_hash`

An Nginx reverse proxy sits in front of two application backends using `ip_hash` to try to steer requests coming from the same client address to the same backend. In a lab environment, this looks steady. Yet when deployed behind a CDN, load balancer, or ISP NAT, thousands of users can pile onto one node; a single user can also get bounced to another node when switching from Wi-Fi to 4G. Why?

The reason is that **`ip_hash` has no concept of “user” or “login session”; it selects a backend solely from the IP address Nginx treats as the client IP**. That address might be the front proxy's IP, a public IP shared via NAT, or an IP swapped in by the realip module from a forwarding header. For IPv4, `ip_hash` by default uses the **first three octets** of the address, so two distinct addresses in the same `/24` block can also map to the same backend.

This lesson belongs to the **Load Balancing** chapter of the `NETWORK_PROXY_NGINX` module. The module covers configuring Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS, alongside caching, WebSockets, gRPC, access control, rate limiting, logging, and backend troubleshooting. Here, the focus is how **NAT, upstream proxies, client IP restoration, and trust boundaries** affect `ip_hash` request distribution.

After this lesson, you will be able to:

- Explain which IP `ip_hash` uses and why it is not account-based sticky sessions.
- Analyze the effects of home NAT, corporate NAT, CGNAT, shared IPv4 `/24` ranges, IPv6, and changing addresses.
- Predict abnormal distribution when Nginx sees a CDN or load balancer IP instead of the client IP.
- Configure `ngx_http_realip_module` to restore IPs from **trusted proxies** without letting forged headers dictate load balancing.
- Compare `ip_hash` against round robin, `least_conn`, and `hash ... consistent` based on operational needs.
- Inspect `$remote_addr`, `$realip_remote_addr`, `$http_x_forwarded_for`, and `$upstream_addr` to separate “wrong backend selection” from “wrong client IP.”
- Reproduce how two IPv4 addresses sharing the first three octets map to the same node in a verifiable Nginx lab.

## 1. What does ip_hash solve?

Nginx declares a backend group with `upstream`:

```nginx
http {
    upstream app_pool {
        ip_hash;

        server 10.0.1.11:9000;
        server 10.0.1.12:9000;
    }

    server {
        listen 8080;
        server_name app.example.test;

        location / {
            proxy_pass http://app_pool;
            proxy_set_header Host $host;
        }
    }
}
```

`ip_hash` is a **method for picking a backend in an upstream** based on the effective client address. While the backend set stays unchanged and operational conditions are normal, requests sharing the same hash input usually land on the same backend. It provides **approximate network-address affinity**, often used to limit spreading requests from the same source across nodes.

```mermaid
flowchart LR
    C1["Client A<br/>Source IP A"] --> N["Nginx upstream<br/>ip_hash"]
    C2["Client B<br/>Source IP B"] --> N
    N --> B1["Backend 1"]
    N --> B2["Backend 2"]
    N -. "Same IP key usually<br/>selects same node" .-> B1
```

Things `ip_hash` **does not** do:

- It does not verify user identity, session cookies, or tokens.
- It does not guarantee **one user always stays on one node** if their IP changes.
- It does not guarantee **two different users land on two different nodes**.
- It does not provide failover preserving session state if the chosen node fails.
- It does not replicate sessions, local caches, WebSocket state, or disk data across backends.
- It does not automatically extract the original IP from `X-Forwarded-For` unless realip is configured along a trusted proxy chain.

Keep these goals separate: **load balancing** chooses a request destination, while **application session persistence** ensures required state is available wherever the request lands.

## 2. How does ip_hash view IPv4 and IPv6?

Per Nginx HTTP upstream `ip_hash` mechanics:

- For **IPv4**, the hash value uses the **first three octets** of the client address.
- For **IPv6**, the algorithm hashes the **entire address**.
- A given address/key tends to stay mapped to the same server while the upstream list and peer states remain unchanged.

### 2.1. IPv4: distinct addresses in the same /24 share the same prefix

Example:

| Client IPv4 used by Nginx | First three octets | Address key for ip_hash | Consequence |
| --- | --- | --- | --- |
| `198.51.100.10` | `198.51.100` | Same group A | Selects the same backend as other rows in group A under equivalent conditions |
| `198.51.100.240` | `198.51.100` | Same group A | Despite different host bits, the algorithm sees the same IPv4 prefix |
| `198.51.101.10` | `198.51.101` | Group B | May select a different backend, though **not guaranteed** |
| `203.0.113.42` | `203.0.113` | Group C | Can collide with A or B because backend count is finite |
| `203.0.113.99` | `203.0.113` | Same group C | Shares key with `203.0.113.42` |

Ranges `198.51.100.0/24` and `203.0.113.0/24` are **illustrative**, not real production servers.

Key point: **identical first three octets → identical IP-based hash input**, yet **different first three octets do not guarantee a different server**. Two distinct keys can easily map to the same node when only a few backends exist.

Do not confuse this rule with a network interface's configured subnet mask: Nginx is not querying whether the client network actually uses a `/24` netmask. That is simply how `ip_hash` processes IPv4 addresses.

### 2.2. IPv6: the entire address participates

For IPv6, Nginx does not apply a “first three octets” rule like IPv4. This means:

- Two IPv6 addresses from the same network prefix can yield different hash keys.
- A device using IPv6 privacy addresses or changing addresses over time can switch backends.
- IPv6 does not guarantee “one user per IP”; proxies, gateways, and network layouts can still alter the IP Nginx observes.
- If a user switches between IPv4 and IPv6, the hash input differs and stickiness is not preserved.

**Do not build application session correctness on the assumption that IPv4/IPv6 addresses are immutable user identifiers.**

### 2.3. ip_hash does not mean even balancing

With four equal-capacity backends, `ip_hash` **does not promise** each backend gets 25% of requests. Traffic skews sharply when:

- Most requests come from a few IPs or a handful of IPv4 `/24` ranges.
- A NAT concentrates thousands of clients behind one public IP.
- A front reverse proxy masks all original client IPs.
- A small subset of users generates far more requests than everyone else.
- Backends differ in weights, error states, or capacity.

Load-aware or turn-based methods like round robin or `least_conn` behave differently; they do not solve sticky-session requirements on their own. Algorithm selection must consider **real traffic distribution**, not just backend count.

## 3. How do home NAT, corporate NAT, and CGNAT affect ip_hash?

**NAT (Network Address Translation)** lets multiple private-IP devices share one public IP address. Example:

```text
Laptop A 192.168.1.10 ─┐
Phone B .11           ─┼─> NAT Router ──> 203.0.113.9 ──> Nginx
PC C .12              ─┘
```

Internet-facing Nginx sees connections from `203.0.113.9` (assuming no proxy sits in front), not the home network's private `192.168.1.x` addresses. Consequently, all those devices share the same hash key despite being **different users**.

```mermaid
flowchart LR
    A["Client A<br/>192.168.1.10"] --> G["NAT Router<br/>203.0.113.9"]
    B["Client B<br/>192.168.1.11"] --> G
    C["Client C<br/>192.168.1.12"] --> G
    G -->|"Same public IP"| N["Nginx ip_hash"]
    N --> S1["Assigned backend"]
    N -. "Can cause load skew" .-> S2["Other backend"]
```

### 3.1. A large NAT can funnel load onto one backend

Suppose a company has 2,000 employees accessing an app behind a single public NAT IP. If backends are chosen via `ip_hash`, **most of their requests can concentrate onto one node**. Adding four more backends will not split those users evenly.

This creates a **hotspot**: the chosen node has higher CPU, memory, connections, and sessions than the rest while other nodes remain largely idle.

Do not misdiagnose this as “Nginx round robin is broken.” `ip_hash` is faithfully following the key it was given, but **IP keys poorly reflect user count or workload**.

### 3.2. CGNAT: many subscribers share an IPv4 address

Under **Carrier-Grade NAT (CGNAT)**, ISPs place many mobile or broadband subscribers behind one or a small pool of public IPv4 addresses. Nginx generally cannot separate individual users from source IPv4 alone. Subscribers across access networks may share identical public IPs or fall inside the same three-octet IPv4 prefixes.

Consequences:

- Unrelated users are pinned to the same backend.
- Per-node request graphs can skew by time of day and mobile network patterns.
- ISP NAT gateway changes can abruptly switch a user's hash key.
- RAM-only backend sessions break when a user shifts egress paths.
- IPs are not reliable enough for user identification, anti-fraud, or authorization; those are separate concerns from load balancing.

### 3.3. Two devices on distinct public IPv4 addresses can still collide

Because `ip_hash` hashes the first three IPv4 octets, `198.51.100.7` and `198.51.100.210` yield the same hash input **even without sharing NAT**.

Similarly, an organization assigned consecutive public IPv4 addresses inside one `/24` may have many distinct clients that still funnel onto one node. What drives key diversity is the number of **distinct three-octet IPv4 prefixes**, not full source IP count.

### 3.4. Switching networks breaks stickiness

A user starts on Wi-Fi with public IP `198.51.100.7`, then switches to 4G with IP `203.0.113.42`. If these keys map to different backends, the next request lands on the new backend.

If the application stores login sessions **only in the old backend's RAM**, the user gets logged out. The durable fix is externalizing session state or using proper session-based stickiness, **not trying to treat IP addresses as permanent identities**.

## 4. Upstream proxies: Nginx may see only the CDN/LB IP

Even more common than NAT is Nginx receiving TCP connections from an **upstream proxy** rather than directly from clients:

```mermaid
flowchart LR
    C1["Client A"] --> E["CDN / Edge LB<br/>10.0.0.10"]
    C2["Client B"] --> E
    C3["Client C"] --> E
    E -->|"TCP peer = 10.0.0.10"| N["Origin Nginx<br/>ip_hash"]
    N --> B1["App node 1"]
    N --> B2["App node 2"]
```

Without realip or an equivalent trusted address-forwarding mechanism, `$remote_addr` at origin Nginx is simply the **edge IP**, e.g. `10.0.0.10`.

That means:

- A, B, and C share the **exact same IP key** at the origin.
- All traffic from a single edge IP funnels onto one backend.
- Adding clients or workers **does not diversify the key**.
- If a CDN uses several egress IPs, origin sees a handful of CDN IPs instead of millions of user IPs.
- When the CDN/LB rotates egress IPs, backend mappings shift even though users never changed networks.

This is a classic troubleshooting trap: “we enabled `ip_hash`, yet all requests hit node 2.” Before changing algorithms, ask **which address Nginx is actually hashing**.

### 4.1. Host, SNI, and client address are three different concepts

An HTTPS request can carry:

- TLS SNI: `app.example.test`.
- HTTP `Host` or `:authority`: `app.example.test`.
- Origin TCP peer: `10.0.0.10` (the edge).
- `X-Forwarded-For`: the address the edge claims is the client.

**`ip_hash` does not hash `Host` or SNI.** It hashes the request's effective client IP. Never confuse virtual host routing with `upstream` node selection.

### 4.2. Even when the edge sends XFF, ip_hash does not automatically use it

An upstream proxy might send:

```http
X-Forwarded-For: 203.0.113.24
X-Real-IP: 203.0.113.24
X-Forwarded-Proto: https
```

Origin Nginx does not automatically swap the effective client IP from those headers. Without realip configured properly, `ip_hash` continues hashing the edge peer IP `10.0.0.10`.

**Seeing a header in logs does not prove it influenced the upstream algorithm.** Compare `$remote_addr` after realip with which backend actually handled the request.

## 5. X-Forwarded-For is easily spoofed: never fix it by trusting all IPs

A client can send:

```http
GET /api/orders HTTP/1.1
Host: app.example.test
X-Forwarded-For: 192.0.2.77
```

If the edge uses:

```nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
```

the edge typically **preserves the client-supplied prefix** in XFF and appends the peer IP it observed:

```http
X-Forwarded-For: 192.0.2.77, 203.0.113.24
```

In this example:

| Value | Source | Directly trustworthy? |
| --- | --- | --- |
| `192.0.2.77` | Self-reported by client | No |
| `203.0.113.24` | Edge accepted client TCP connection and appended peer IP | Trustworthy per edge policy, if edge is a protected ingress |
| `10.0.0.10` | Edge peer IP observed by origin | Connection metadata, not user IP |

If a backend or Nginx blindly trusts the **first element** of XFF without checking the trust chain, senders can manipulate backend pinning, rate limits, or ACLs.

**Never** configure:

```nginx
# Do not use on public listeners:
# set_real_ip_from 0.0.0.0/0;
# real_ip_header X-Forwarded-For;
```

Trusting every source as a proxy lets clients forge XFF to alter Nginx's effective client IP. Then `ip_hash` becomes **client-controlled via spoofed headers**, and every policy using `$remote_addr` is compromised.

## 6. Restoring original IP with ngx_http_realip_module

Nginx provides **`ngx_http_realip_module`** to replace the effective client address using metadata forwarded by **trusted proxies**.

Assume this topology:

```text
Client 203.0.113.24
       |
       v
Edge Nginx: 10.0.0.10
       |  TCP to origin from 10.0.0.10
       |  X-Forwarded-For: 203.0.113.24
       v
Origin Nginx: 10.0.0.20:8080
       |
       v
Upstream: app1 / app2
```

On **origin**, restricting access to only edge `10.0.0.10`:

```nginx
# Place in origin http {} or appropriate context.
set_real_ip_from 10.0.0.10/32;
real_ip_header X-Forwarded-For;
real_ip_recursive on;

upstream app_pool {
    ip_hash;
    server 10.0.1.11:9000;
    server 10.0.1.12:9000;
}

server {
    listen 8080;
    server_name app.example.test;

    location / {
        proxy_pass http://app_pool;

        proxy_set_header Host app.example.test;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
```

When a request arrives from a trusted proxy peer with a valid XFF, realip can update `$remote_addr` to `203.0.113.24`. Then `ip_hash` hashes **this effective address** to choose a node rather than the edge IP.

### 6.1. Role of each directive

| Directive / variable | Role | Consequence of misconfiguration |
| --- | --- | --- |
| `set_real_ip_from 10.0.0.10/32;` | Trust IP forwarding headers only from peer `10.0.0.10` | Too broad allows other sources to spoof XFF; too narrow fails to restore client IP |
| `real_ip_header X-Forwarded-For;` | Specifies which header holds the proxy chain | Wrong header breaks effective client IP |
| `real_ip_recursive on;` | Walks backward from the right past trusted proxies to pick the rightmost untrusted address | With multiple hops, toggling it wrong can select a proxy IP instead |
| `$remote_addr` | Effective client address; updated by realip when matched | Used by `ip_hash` and IP-based policies |
| `$realip_remote_addr` | Original TCP peer address prior to realip replacement, when available | Helps confirm requests truly arrived from the edge |
| `$http_x_forwarded_for` | Raw XFF header received by Nginx | May contain self-declared client data; not inherently trusted |

**Mandatory requirement:** origin Nginx must restrict network connectivity strictly to trusted proxies (via network policies, firewalls, private listeners, or equivalent controls). `set_real_ip_from` scopes realip peer trust; it **does not replace** edge-bypass prevention, application auth, or network security.

### 6.2. Why use real_ip_recursive on?

Suppose origin receives:

```text
TCP peer: 10.0.0.10 (edge)
X-Forwarded-For: 192.0.2.77, 203.0.113.24
```

Suppose:

- `192.0.2.77` was self-supplied by the client.
- `203.0.113.24` is the real peer IP the edge observed.
- Origin trusts only `10.0.0.10`.

With `real_ip_recursive on`, Nginx picks the **rightmost untrusted address** in the chain, selecting `203.0.113.24` rather than blindly grabbing the leftmost spoofed `192.0.2.77`.

If a CDN sits in front of the edge, include every trusted hop **with its exact IP/CIDR and role**. There is no universal rule like “always take the second XFF IP.” Recursive parsing works only when every proxy in the chain **genuinely appends or normalizes the peer IP it observed**.

### 6.3. Simpler pattern at the first edge: overwrite XFF with the observed IP

If edge Nginx is the first HTTP ingress directly facing clients with no CDN ahead of it:

```nginx
# Inside the proxy location of the FIRST edge.
proxy_set_header Host app.example.test;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $remote_addr;
proxy_set_header X-Forwarded-Proto https;
```

Here, the edge **discards any client-supplied XFF**. Origin receives XFF from a connection-verified source. If the edge itself sits behind a CDN, `$remote_addr` is the CDN IP, so handle the CDN trust chain **at the edge** before setting XFF like this.

### 6.4. Common trust mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Trusting `0.0.0.0/0` | Direct clients can spoof IPs, affecting `ip_hash`, ACLs, and logs | Trust only specific CIDRs of direct proxies |
| Trusting all of `10.0.0.0/8` in shared clusters | Other pods/services can send forged XFF | Narrow trusted peers and enforce network isolation |
| Edge uses `$proxy_add_x_forwarded_for`, app reads first element | Preserves client-forged IP prefix | Normalize at ingress; apps must inspect trust chain properly |
| Origin listens publicly, allowing edge bypass | Clients bypass WAF, auth, and header normalization | Lock down network paths to origin |
| Reading raw `$http_x_forwarded_for` for sharding | Uses untrusted header for load balancing | Use realip-validated `$remote_addr` or an authenticated session key |
| Realip enabled yet logs record only `$remote_addr` | Hard to tell edge peer from restored IP | Log `$realip_remote_addr` and raw XFF in diagnostics |

## 7. NAT and realip are two separate problems

An important question: **does enabling realip solve NAT?**

**No.** Realip recovers the **address observed by the front proxy**, not private device IPs behind a NAT router.

Example:

```text
Device A 192.168.1.10 ─┐
Device B 192.168.1.11 ─┼─> Public NAT 203.0.113.9
Device C 192.168.1.12 ─┘                  |
                                          v
                                     Edge / CDN
                                          |
                             XFF: 203.0.113.9
                                          |
                                          v
                                   Origin ip_hash
```

Even with flawless realip, origin restores `203.0.113.9`—the exact same public IP for A, B, and C. All three users still share the same `ip_hash` key.

Comparison table:

| Scenario | IP origin Nginx sees before realip | IP recoverable after proper realip | Remaining limitation |
| --- | --- | --- | --- |
| Direct client, no NAT, no proxy | Client public IP | No change needed | Same IPv4 `/24` still shares key |
| Home NAT, no proxy | NAT router public IP | No per-device private IP | Multiple users share one key |
| Client → edge → origin | Edge IP | Client IP observed by edge | Behind NAT, that is still the NAT IP |
| Client → CDN → edge → origin | Edge IP | Client IP restored via trust chain | Must authenticate CDN and block bypass |
| IPv6 privacy address | Effective client/proxy IPv6 | Current IPv6 address | Address rotation over time breaks affinity |

**Accurate IP restoration** is necessary for `ip_hash` to work on the intended source, yet **it cannot turn an IP address into an ideal session key across all networks**.

## 8. When backends change: ip_hash does not guarantee absolute stickiness

Even when the client IP is accurate and stable, backend selection can change in several situations:

- **Backends added/removed:** mappings between hash keys and the node list can shift.
- **Node marked down or unavailable:** Nginx must move requests to another node to serve them, subject to retry/failover settings.
- **Node weights changed:** distribution shifts per config.
- **Upstream connection error:** requests may be retried on another server per `proxy_next_upstream` and eligibility rules; not every request is safe to replay.
- **Client source IP changes:** hash key changes even with static backend topology.
- **Proxy egress changes or inconsistent realip configs across instances:** requests through different instances see different effective IPs.

### 8.1. Preserving node slot with down during temporary maintenance

Following Nginx guidance for `ip_hash`, when temporarily taking a server out of service, use `down` to preserve its slot in the backend array:

```nginx
upstream app_pool {
    ip_hash;

    server 10.0.1.11:9000;
    server 10.0.1.12:9000 down; # Temporarily remove node while keeping its config slot.
    server 10.0.1.13:9000;
}
```

This avoids unnecessary remapping across unrelated keys caused by **deleting the server line**. However, requests originally mapped to the down node must still go to remaining active nodes. **You cannot** keep RAM sessions alive on a stopped node by marking it `down`.

### 8.2. ip_hash and failover do not equal session HA

Suppose user A holds a session on node 1. Node 1 crashes; Nginx fails over to node 2. Without the session on node 2, the app returns 401 even though the proxy layer succeeded.

A more resilient architecture:

```mermaid
flowchart LR
    C["Client"] --> N["Nginx LB"]
    N --> A["App A"]
    N --> B["App B"]
    A --> S[("Shared session / data store")]
    B --> S
```

When sessions live in a shared store or are independently verifiable by every node, switching backends does not wipe out login state. Design consistency, session lifetimes, and store availability accordingly.

**Stickiness is a routing behavior optimization, not a substitute for failover-capable application architecture.**

## 9. Alternative algorithms and when to consider them

Nginx HTTP upstreams support these strategies:

| Method | Selection key/rule | Strengths | Limitations |
| --- | --- | --- | --- |
| Default (weighted round robin) | Cycles requests by round and weight | Simple, usually distributes evenly for uniform requests | Does not stick by client/session |
| `least_conn;` | Prefers server with fewer active connections, factoring weight | Helps when request durations vary widely | Not sticky; connection count ≠ CPU/load |
| `ip_hash;` | Effective IP; first 3 IPv4 octets, full IPv6 | Simple network-source affinity | NAT/CGNAT/CDN concentration; IP changes break affinity |
| `hash $some_key consistent;` | Hashes a chosen value using consistent hashing | Routes by stable app key and limits remapping on topology changes | Key quality matters; does not provide auth, uniform load, or session HA |
| Supported cookie/session stickiness | Controlled routing cookie or token | Closer to session identity than IP | Requires supported sticky mechanism, cookie protection, failover handling |

Example switching to another stable key where architecture allows:

```nginx
# Concept illustration; DO NOT treat an untrusted cookie
# as proof of authorization.
upstream app_pool_by_route {
    hash $cookie_route_key consistent;
    server 10.0.1.11:9000;
    server 10.0.1.12:9000;
    server 10.0.1.13:9000;
}
```

Ensure proper issuance and validation of `route_key`; empty or client-modified values can skew load or force arbitrary mappings. **Hashing on an unvalidated cookie is not secure session management**. Dedicated sticky-session features depend on your Nginx version or edition; verify support before relying on directives absent from your build.

### 9.1. If using stickiness to keep state in RAM, what problem are you solving?

Ask:

1. Must sessions really live on one node, or can they move to a shared store?
2. If a node dies, can users continue without losing data?
3. What happens when a user switches networks or rotates IPv6 addresses?
4. Do many users behind NAT need even load spreading?
5. How do long-lived WebSockets/connections behave differently from short HTTP requests?
6. Can your skew metrics distinguish a hot user from a hot IP?

For most stateless APIs, IP affinity is unnecessary; request-level balancing plus shared data is simpler and more resilient. For legacy stateful apps, stickiness can serve as a transitional step alongside a failover plan.

## 10. Nginx demo: same peer IP, varying XFF, yet unchanged ip_hash

The lab below runs on **one test Nginx instance** using four loopback listeners:

- `127.0.0.1:9001` and `127.0.0.1:9002` are two simulated backends, each echoing its node name.
- `127.0.0.1:8081` is a reverse proxy **without realip**.
- `127.0.0.1:8082` is a reverse proxy **with realip trusting only loopback** to simulate a trusted edge hop in the lab.

**Safety warning:** the `8082` test intentionally lets **a local loopback client impersonate a trusted proxy** sending arbitrary XFF headers. This is strictly a simulation tool—**never expose that port to the Internet**, never change `set_real_ip_from 127.0.0.1/32` to `0.0.0.0/0`, and never copy lab header-trust settings into production.

### 10.1. Lab configuration

Place inside the **`http` context** of a lab instance with free ports:

```nginx
upstream demo_nodes {
    ip_hash;
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
}

# Backend A
server {
    listen 127.0.0.1:9001;
    server_name demo-backend-a;

    location / {
        default_type text/plain;
        return 200 "node=A\nobserved_ip=$http_x_observed_ip\nxff=$http_x_forwarded_for\n";
    }
}

# Backend B
server {
    listen 127.0.0.1:9002;
    server_name demo-backend-b;

    location / {
        default_type text/plain;
        return 200 "node=B\nobserved_ip=$http_x_observed_ip\nxff=$http_x_forwarded_for\n";
    }
}

# No realip: ip_hash uses loopback peer.
server {
    listen 127.0.0.1:8081;
    server_name direct-lab;

    location / {
        proxy_pass http://demo_nodes;
        proxy_set_header Host demo-backend;
        proxy_set_header X-Observed-IP $remote_addr;
        proxy_set_header X-Forwarded-For $http_x_forwarded_for;
    }
}

# Simulates origin trusting ONE proxy peer: 127.0.0.1.
server {
    listen 127.0.0.1:8082;
    server_name trusted-lab;

    set_real_ip_from 127.0.0.1/32;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    location / {
        proxy_pass http://demo_nodes;
        proxy_set_header Host demo-backend;
        proxy_set_header X-Observed-IP $remote_addr;
        proxy_set_header X-Forwarded-For $http_x_forwarded_for;
    }
}
```

In both simulated backends, `$http_x_observed_ip` is a header set by the proxy ahead of them. It is a **lab inspection marker**, not an app IP-validation mechanism. Because real backends should never trust arbitrary headers from untrusted callers, both backend listeners bind to **loopback**.

### 10.2. Step 1: same peer and varying XFF without realip

Ensure Nginx has loaded the lab config:

```bash
sudo nginx -t
sudo nginx -s reload
```

Then test port 8081:

```bash
curl -sS -H 'X-Forwarded-For: 198.51.100.7' \
  http://127.0.0.1:8081/

curl -sS -H 'X-Forwarded-For: 203.0.113.42' \
  http://127.0.0.1:8081/
```

**Do not predict specifically node A or B.** Observe instead:

- Both requests reach listener 8081 from loopback peer `127.0.0.1`.
- The `xff` header in the response body changes per request.
- `observed_ip` stays `127.0.0.1` without realip.
- With a steady upstream group and healthy nodes, both requests share the same `ip_hash` key and consistently pick **the same node**.

This proves that changing **raw XFF headers** alone does not change Nginx's `ip_hash` input without configuring effective client IP restoration.

### 10.3. Step 2: simulating a trusted edge in the lab

Test port 8082, where the listener intentionally trusts loopback peer and uses XFF to set the effective IP:

```bash
# Same /24, different last octet
curl -sS -H 'X-Forwarded-For: 198.51.100.7' \
  http://127.0.0.1:8082/

curl -sS -H 'X-Forwarded-For: 198.51.100.210' \
  http://127.0.0.1:8082/

# Different /24
curl -sS -H 'X-Forwarded-For: 198.51.101.7' \
  http://127.0.0.1:8082/

curl -sS -H 'X-Forwarded-For: 203.0.113.42' \
  http://127.0.0.1:8082/
```

Expected checks:

| Lab-supplied IP | Expected `observed_ip` | IPv4 ip_hash prefix | Selection comparison |
| --- | --- | --- | --- |
| `198.51.100.7` | `198.51.100.7` | `198.51.100` | Group X |
| `198.51.100.210` | `198.51.100.210` | `198.51.100` | **Same node** as row above while upstream is stable |
| `198.51.101.7` | `198.51.101.7` | `198.51.101` | May differ from or match group X |
| `203.0.113.42` | `203.0.113.42` | `203.0.113` | May differ from or match other groups |

With only two backends, different keys are **not required** to land on different nodes. If all test cases land on A, that does not mean `ip_hash` failed; verify `observed_ip`, realip settings, try more keys, and check backend health.

**Key takeaway of the lab:** when realip is allowed for a trusted peer, the `ip_hash` input changes to the effective IP. This simulation **does not** mean Internet clients should ever be allowed to self-declare their IP.

### 10.4. Step 3: testing trust boundaries by checking the peer

In a single-host lab, `127.0.0.1` plays the edge, so trusting XFF from a local process is **deliberate**. Production typically cannot make the same assumption if unrelated services/pods on the host can call origin loopback.

In real deployments, test from an **untrusted entry path** to prove forged headers cannot alter effective `$remote_addr`. Never expose a listener that accepts XFF from arbitrary clients, not even temporarily during testing.

## 11. Logging to verify which IP Nginx is hashing

Guessing from backend bodies is insufficient when nodes share identical hostnames. Log at **origin Nginx** before blaming the algorithm.

Example in `http`:

```nginx
log_format iphash_trace
    'request="$request" '
    'effective_ip="$remote_addr" original_peer="$realip_remote_addr" '
    'xff="$http_x_forwarded_for" '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'status=$status request_time=$request_time';

access_log /var/log/nginx/iphash-trace.log iphash_trace;
```

| Field | Question to ask |
| --- | --- |
| `effective_ip=$remote_addr` | What does Nginx currently treat as the client IP — edge IP, NAT IP, or realip-restored IP? |
| `original_peer=$realip_remote_addr` | Who was the real TCP peer before realip replaced it? Populated when realip acts |
| `xff=$http_x_forwarded_for` | What is in the raw header? Could any prefix be client-forged? |
| `upstream=$upstream_addr` | Which node(s) did Nginx contact? Were multiple nodes tried? |
| `upstream_status=$upstream_status` | How did each upstream attempt respond? |
| `status=$status` | What final status went to the client? Do not use it as a proxy for upstream choice |
| `request_time` | Did the request slow down on a hot node? |

**Illustrative** log sample, not captured output:

```text
effective_ip="10.0.0.10" original_peer="-" xff="203.0.113.24" upstream="10.0.1.11:9000" upstream_status="200" status=200
effective_ip="10.0.0.10" original_peer="-" xff="198.51.100.7" upstream="10.0.1.11:9000" upstream_status="200" status=200
```

In both lines, `$remote_addr` remains the edge IP despite differing XFF values—indicating origin has not restored the intended effective IP.

With valid realip configured, logs look like:

```text
effective_ip="203.0.113.24" original_peer="10.0.0.10" xff="203.0.113.24" upstream="10.0.1.11:9000" upstream_status="200" status=200
effective_ip="198.51.100.7" original_peer="10.0.0.10" xff="198.51.100.7" upstream="10.0.1.12:9000" upstream_status="200" status=200
```

Upstream addresses in these two lines merely **illustrate** possible outcomes; there is no guarantee those two keys always pick distinct nodes.

### 11.1. Distinguishing wrong proxy IP from skewed algorithm inputs

If `$remote_addr` equals `10.0.0.10` for all requests, the issue is **effective IP restoration**. If `$remote_addr` is properly diverse yet traffic remains skewed, inspect **NAT/CGNAT**, IPv4 three-octet grouping, per-user request volume, weights, and failing nodes.

If `$upstream_addr` lists multiple addresses or `$upstream_status` shows multiple codes, the request went through retry/failover. Do not attribute the entire outcome to a single initial hash result.

## 12. Relationship with rate limiting, ACLs, and security

Realip is commonly paired with `ip_hash`, yet it impacts several other controls too.

```nginx
http {
    limit_req_zone $binary_remote_addr zone=per_client:10m rate=5r/s;

    server {
        listen 8080;

        location /api/ {
            limit_req zone=per_client burst=10 nodelay;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

When realip is configured accurately, `$binary_remote_addr` reflects the effective client IP and supports per-source rate limiting. When realip is wrong:

- **All clients share edge IP:** everyone gets rate-limited inside the same bucket.
- **Forged XFF trusted:** attackers rotate spoofed IPs to evade rate limiters.
- **NAT/CGNAT:** many real users still share one bucket even when realip works properly.
- **`allow`/`deny` ACLs:** misconfigured effective IPs can cause external requests to look like internal/allowed IPs.

Never treat realip as just a tweak to “make `ip_hash` fairer.” It is a **trust-boundary decision** affecting routing, security, and auditing.

### 12.1. Never use X-Forwarded-For to authenticate users

A client can manually send `X-Forwarded-For: 127.0.0.1` or an “allowlisted” IP. If a backend grants `/admin` access based on an unverified XFF header, attackers can bypass IP checks.

Identity and authorization must be verified by the application or a trusted auth layer—never use `ip_hash` or IP headers as **proof of login**. For authenticated APIs, validate sessions/cookies/tokens and authorization policies independently of whichever backend handled the request.

### 12.2. proxy_set_header inheritance can break IP forwarding

Example:

```nginx
http {
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header Host app.example.test;

    server {
        listen 8080;
        server_name app.example.test;

        location /api/ {
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

Because `location /api/` defines its own `proxy_set_header`, the `proxy_set_header` directives at `http` level **are not inherited individually**. Adding just a request ID drops the Host and XFF overrides you thought were inherited.

To reliably forward trusted IPs after realip, declare or `include` the **complete set of required headers inside the location actually calling proxy_pass**, and verify what the backend receives. Avoid passing client-forged XFF headers straight through without understanding the topology.

## 13. IP hash and WebSockets / long-lived connections

An upgraded WebSocket stays pinned to **one backend for the lifetime of that tunnel**. That does not mean reconnects always hit the same backend: if the client changes IP, the backend fails, or the upstream changes, a new connection can land on a different node.

For SSE (Server-Sent Events), each long-lived SSE connection selects its backend when the HTTP request starts. When the client reconnects, `ip_hash` re-evaluates the effective IP of the new request.

For gRPC streaming, the proxy mechanism (`grpc_pass` and related upstream settings) has its own connection/stream handling; do not blindly apply HTTP `proxy_set_header` or HTTP `proxy_pass` rules to gRPC. Verify the proper module and protocol-specific routing strategy.

**Design recommendation:** if the application needs WebSocket/SSE reconnection, use session identifiers, resume tokens, replay/cursors, or a shared state store where needed; `ip_hash` alone does not prevent stream data loss.

## 14. Operational scenarios and troubleshooting

| Symptom | Possible cause | Check / remediation |
| --- | --- | --- |
| All requests hit one backend despite multiple nodes | Origin sees only one edge IP; huge NAT; other upstreams down | Log `$remote_addr`, `$realip_remote_addr`, `$upstream_addr` |
| Scaling backends still leaves skewed distribution | Few effective IP keys, hot NAT/CGNAT, uneven traffic | Group traffic by IPv4 first three octets and volume |
| Clients with same public IP hit the same node | NAT shares IP; `ip_hash` works as keyed | Consider off-node sessions or another algorithm |
| Two different IPv4s hit the same backend | Same first three octets, or collision across finite nodes | Inspect IPv4 `/24` groups; do not assume a bug |
| Switching Wi-Fi to 4G loses login | New IP hashes to another node; RAM sessions | Use shared session store / stateless auth |
| Diverse IPs in XFF yet traffic hits one node | Realip not enabled; Nginx still hashes edge peer | Check `$remote_addr` after realip, not raw XFF |
| Rate limits misbehave after enabling realip | Misconfigured trusted proxy, shared NAT, or spoofed IP | Inspect trust chain, limiter key, test traffic |
| Clients pick nodes via forged XFF | `set_real_ip_from` too broad or origin bypasses edge | Narrow trusted CIDRs; block direct origin access |
| Stickiness breaks after adding/removing backends | Hash mapping changed | Assess topology change; use `down` for maintenance |
| Sessions lost when backend crashes | No shared session store or state failover | Externalize/abstract sessions, design reconnect |
| One IPv6 client switches nodes after a while | IPv6 privacy address rotated | Never treat IPv6 as an immutable session ID |
| CDN adds new egress IPs and mapping shifts | Origin sees CDN IP or trust list is stale | Check CDN CIDRs, update safely, verify peers |
| WebSocket reconnects hit another node | IP/backend state or mapping changed | Design resume and shared state, test reconnects |
| Logs show real IPs yet upstream load stays uneven | Hot clients, NAT, IPv4 `/24`, weights, failing nodes | Measure requests/node by key, not unique IP count |
| Nginx picks the right node yet API returns 502/504 | Backend/network/timeout issue, not `ip_hash` | Read error log, health checks, upstream status |

## 15. Step-by-step rollout and verification workflow

Execute changes involving `ip_hash`/realip in this order:

1. **Diagram the topology:** client → NAT/CGNAT → CDN/edge → origin Nginx → app. Mark where TLS terminates, where XFF is set, and the direct peer at each hop.
2. **Identify current effective IP:** log `$remote_addr`, `$realip_remote_addr`, `$http_x_forwarded_for`, `$upstream_addr`; separate edge IP, NAT IP, and observed client IP.
3. **Verify the trust chain:** apply `set_real_ip_from` only to proxies permitted to connect; verify firewall/bypass rules and ingress XFF overwriting.
4. **Inspect IPv4 /24 grouping:** group addresses by first three octets to estimate traffic sharing `ip_hash` keys.
5. **Test IPv6 and IP changes:** test requests while switching networks or IPv4↔IPv6; do not expect account-level stickiness.
6. **Test node failures and topology changes:** test backend `down`, errors/retries, and node count changes in staging; observe session impact.
7. **Review app policies:** session storage, auth, cookies, WebSocket/SSE reconnects, node-local data.
8. **Build an expected-results table:** per IP/key, selected node, volume, HTTP status, and response time; measure distribution **by request**, not just client count.
9. **Validate config:** run `nginx -t` before reloading, `nginx -T` to check context and directive order, targeting the right Nginx instance.
10. **Monitor after rollout:** upstream logs, error rates, hot nodes, latency, rate limits, auth regressions, and CPU/RAM/connection usage.

Common Nginx commands:

```bash
nginx -v
nginx -V
sudo nginx -t
sudo nginx -T

# Reload the right instance only after nginx -t succeeds:
sudo nginx -s reload
```

A `curl` check only proves which node handled that lab request at that moment. **Never extrapolate from a few requests that the algorithm will balance the whole Internet evenly.** To evaluate balance, use traffic samples reflecting real IP/NAT distributions and measure requests per node over sufficient time.

## 16. Self-check questions and answers

**Question 1.** Does Nginx `ip_hash` distinguish between IPv4 `198.51.100.7` and `198.51.100.210`?

**Answer:** Not in its IPv4 address key: both share the first three octets `198.51.100`, giving identical hash input under corresponding conditions.

**Question 2.** Are two IPv4 addresses in different `/24` blocks guaranteed to map to different backends?

**Answer:** No. They produce different keys yet can still map to the same backend, especially when the group has few nodes.

**Question 3.** Will ten thousand users behind one CGNAT IP necessarily split evenly across four `ip_hash` backends?

**Answer:** No. Because their connections share one public IP, `ip_hash` tends to funnel all their requests onto one node rather than splitting by account.

**Question 4.** Origin sits behind an edge Nginx. Logs show diverse `X-Forwarded-For` client IPs, while `$remote_addr` is always the edge IP. Does `ip_hash` automatically use XFF?

**Answer:** No. Proper realip/trusted proxy configuration is needed so the **effective** client address reflects the verified source; raw XFF alone is not enough.

**Question 5.** Is enabling `set_real_ip_from 0.0.0.0/0;` a safe “quick fix” when Nginx logs only the edge IP?

**Answer:** No. It lets untrusted clients spoof IPs via headers, compromising `ip_hash`, ACLs, rate limiters, and logs.

**Question 6.** After configuring realip properly, can multiple users sharing a NAT router still share the same `ip_hash` key?

**Answer:** Yes, because realip restores the public IP seen by the edge, not private device IPs behind NAT.

**Question 7.** Why might a user switching from Wi-Fi to cellular have to log in again even though both backends are healthy?

**Answer:** Changing IP/hash key sends requests to a different backend; if the session lived only on the old node, state is missing on the new node. Use a shared session store or appropriate session architecture.

**Question 8.** When a backend undergoes temporary maintenance, why use `down` instead of deleting the `server` line from upstream?

**Answer:** Preserves its slot in the hash array per Nginx guidance, limiting unnecessary remapping. Requests for the down node still move to another node; RAM sessions on the down node do not follow.

**Question 9.** Two requests carry different `X-Forwarded-For` values from the same loopback TCP source without realip enabled. Must they hit different backends?

**Answer:** No. Nginx's effective IP remains loopback, so `ip_hash` consistently picks the same node while the upstream is stable.

**Question 10.** Is `ip_hash` a security mechanism confirming a user is logged in?

**Answer:** No. IPs can be shared, change, and carry no identity. Perform authentication and authorization independently in the application.

**Question 11.** IPv6 uses the entire address in `ip_hash`. Does IPv6 guarantee stickiness to one device?

**Answer:** No. Privacy addresses, network roaming, egress shifts, and proxies can alter the effective IP over time.

**Question 12.** If a system switches to `hash $cookie_route_key consistent;`, has it completely solved session loss when a node crashes?

**Answer:** Not yet. The cookie key needs proper management and validation, and a crashing node still loses RAM-only state on that node. A shared session store or failover strategy is still required.

## 17. Key points when choosing a load-balancing strategy

When `ip_hash` distribution looks skewed, **do not start by adding more backends**. Confirm:

- Which **effective client address** is Nginx hashing?
- Is a **CDN/LB** in front masking client IPs as proxy IPs?
- Is **NAT/CGNAT** causing many users to share IPs?
- For IPv4, how much traffic shares the same **first three octets**?
- Are trusted proxies narrowly and accurately defined; can XFF be spoofed?
- If traffic shifts to another node, can the app still handle sessions and data?

**Conclusion:** `ip_hash` is a **network-address affinity** method. NAT makes many users share one IP; IPv4's first three octets group distinct addresses under one key; front proxies mask client IPs; and realip helps only when paired with a truly secure trust boundary. For balanced, resilient systems, measure traffic by real IP keys, inspect topology, and prefer session/failover designs independent of mutable network addresses.

## References

- [Nginx — ngx_http_upstream_module: ip_hash](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#ip_hash)
- [Nginx — ngx_http_upstream_module: hash](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#hash)
- [Nginx — ngx_http_upstream_module: least_conn](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#least_conn)
- [Nginx — ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html)
- [Nginx — ngx_http_proxy_module: proxy_set_header](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_set_header)
- [Nginx — HTTP load balancing](https://nginx.org/en/docs/http/load_balancing.html)
- [RFC 6598 — Shared Address Space (CGNAT)](https://www.rfc-editor.org/rfc/rfc6598)
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239)
