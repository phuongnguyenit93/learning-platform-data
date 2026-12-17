# IP-Based Distribution with `ip_hash` in Nginx

## 1. The problem: should the same client go to the same backend?

In the **NETWORK_PROXY_NGINX** module, Nginx can accept requests from many clients and distribute them across downstream backends via an **upstream** group. Beyond acting as a reverse proxy for HTTP/HTTPS, these architectures can serve WebSockets, gRPC, caching, rate limiting, access control, and logging for troubleshooting. A common requirement is: *multiple requests from the same client should preferably go to the same backend*.

Suppose there are three application instances:

~~~text
Nginx :443
  |
  +-- app-1 10.20.1.11:8080
  +-- app-2 10.20.1.12:8080
  +-- app-3 10.20.1.13:8080
~~~

With default round robin, subsequent requests can be distributed to different backends. If each backend temporarily stores session state in its own memory, users may experience disruptions: logging in on app-1, then having the next request hit app-2 where that state does not exist.

**ip_hash** is an Nginx load-balancing algorithm that helps requests sharing the same client IP key **usually get routed to the same upstream server**, as long as the server list and backend health remain relatively stable.

Minimal example:

~~~nginx
http {
    upstream app_pool {
        ip_hash;

        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
        server 10.20.1.13:8080;
    }

    server {
        listen 8080;
        server_name app.example.test;

        location / {
            proxy_set_header Host $host;
            proxy_pass http://app_pool;
        }
    }
}
~~~

The **ip_hash** directive is declared **inside the upstream block**. It changes how backends are selected for requests routed by a location to **app_pool**. It **does not create sessions**, does not store cookies, does not replicate application data, and does not turn a failing backend into a healthy one.

### Learning outcomes

After this lesson, you will be able to:

1. Explain how **ip_hash** maps a client IP to an upstream.
2. Understand differences across IPv4 addresses, IPv6 addresses, NAT, and IPs seen behind proxies/load balancers.
3. Configure an **upstream** using ip_hash together with **proxy_pass** and logging.
4. Handle **RealIP** with proper trust boundaries to avoid funneling all clients to one backend when Nginx only sees the front proxy's IP.
5. Analyze the impact of **down**, **max_fails**, **fail_timeout**, retries, and server list changes on affinity.
6. Compare ip_hash with round robin, **least_conn**, and **hash ... consistent**.
7. Test, observe distribution, and choose an appropriate session management approach for real systems.

## 2. What is ip_hash?

Nginx HTTP upstreams support the **ip_hash** method to pick a target server based on the client address. Requests with the same IP key are normally routed to the same backend given unchanged configuration and available backends.

~~~mermaid
flowchart LR
    C1["Client A<br/>IP 198.51.100.24"]
    C2["Client B<br/>IP 203.0.113.42"]
    C3["Client C<br/>IP 203.0.113.72"]
    N["Nginx<br/>upstream ip_hash"]
    U1["app-1"]
    U2["app-2"]
    U3["app-3"]
    C1 --> N
    C2 --> N
    C3 --> N
    N -. "Selected by IP key" .-> U1
    N -. "Selected by IP key" .-> U2
    N -. "Selected by IP key" .-> U3
~~~

The arrows from Nginx to backends show only **possible targets**, not a guarantee that three specific IPs will necessarily land on three separate servers. The outcome depends on the algorithm and the backend set.

### 2.1. How does ip_hash differ from round robin?

| Criterion | Round robin (default) | ip_hash |
| --- | --- | --- |
| Backend selection basis | Turn-based per distribution mechanics and weights | Hashes client IP key |
| Requests from the same IP | Can go to different backends | Normally kept on the same backend |
| Balance when many users share a NAT IP | Distributes per request | Can concentrate many users onto one backend |
| When a backend fails | Picks an available server per upstream rules | Can move users to another server, breaking initial stickiness |
| Balancing by live busyness | Does not directly measure real load | Does not directly measure real load |
| Best suited for | Stateless backends or shared state | IP-based affinity needs where shared-IP risks are understood |

**Affinity** is the preference to keep requests from the same source on the same backend. **Session persistence** is the goal of maintaining continuity of an application session. ip_hash can assist the second goal in some architectures, but the two concepts **are not synonymous**.

### 2.2. IPv4 and IPv6 rules

According to ip_hash behavior in Nginx HTTP upstream:

- For **IPv4**, the algorithm uses the **first three octets** of the IP address to construct the hash key.
- For **IPv6**, the algorithm uses the **entire IPv6 address**.

This produces a notable consequence:

~~~text
IPv4:
  198.51.100.24   -> octets used as key: 198.51.100
  198.51.100.200  -> octets used as key: 198.51.100
  => Same ip_hash key.

  198.51.101.24   -> octets used as key: 198.51.101
  => Different key; not guaranteed to pick a different backend.

IPv6:
  2001:db8::1
  2001:db8::2
  => Two distinct full addresses; may produce different selections.
~~~

That is why you should not describe ip_hash as hashing **every bit of an IPv4 address**. Two distinct IPv4 clients in the same /24 range can map together even when they do not share a NAT device.

**Note:** two different keys can still hash to the same backend. “Different IP” does not mean “must hit a different server.”

## 3. Placing ip_hash in the right configuration context

### 3.1. Upstream and proxy_pass

~~~nginx
http {
    upstream application_nodes {
        ip_hash;

        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
        server 10.20.1.13:8080;
    }

    server {
        listen 8080;
        server_name app.example.test;

        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_pass http://application_nodes;
        }
    }
}
~~~

Structure to remember:

- **upstream application_nodes** defines the group of target endpoints; the group name is an internal Nginx identifier.
- **ip_hash** sets the distribution method for this group instead of default round robin.
- Each **server** inside upstream is an application target; do not confuse it with the **server** block used for an HTTP virtual host.
- **proxy_pass http://application_nodes;** tells location **/api/** to send requests to the backend selected by the upstream algorithm.
- Headers such as **Host**, **X-Real-IP**, and **X-Forwarded-For** inform the backend of HTTP context, yet **do not alter the ip_hash key merely by being present on the outbound request**.

Avoid placing **ip_hash** inside **location**:

~~~nginx
server {
    location /api/ {
        # WRONG: ip_hash is not valid inside location.
        # ip_hash;
        proxy_pass http://application_nodes;
    }
}
~~~

If you want to distribute traffic to the same set of backends using different algorithms on different routes, you will need **separate upstream groups** with clear configurations and policies.

### 3.2. Why doesn't ip_hash take a $remote_addr variable?

The **ip_hash** directive takes no expression argument:

~~~nginx
upstream application_nodes {
    ip_hash;
    server 10.20.1.11:8080;
    server 10.20.1.12:8080;
}
~~~

It reads the client address tracked by Nginx's upstream machinery. This is NOT valid syntax:

~~~nginx
# WRONG: do not pass a variable to ip_hash.
# ip_hash $remote_addr;
~~~

If you want a custom hash key (for example, a trusted session cookie/ID), **hash $key consistent;** serves a different purpose and should be evaluated separately rather than treating ip_hash as a generic function taking arbitrary variables.

### 3.3. Preserving the path when proxying

~~~nginx
location /api/ {
    proxy_pass http://application_nodes;
}
~~~

This form of proxy_pass **has no replacement URI**, so normally the backend receives **/api/users?id=42** when a client calls that path.

By contrast:

~~~nginx
location /api/ {
    proxy_pass http://application_nodes/;
}
~~~

With a trailing **/** acting as a replacement URI, the backend path typically becomes **/users?id=42**. **ip_hash decides which backend; proxy_pass decides how requests and URIs are forwarded**—they are two independent concerns.

## 4. Which client address does ip_hash actually see?

Consider this architecture:

~~~text
Client: 198.51.100.24
   |
   v
Load balancer: 10.20.0.10
   |
   v
Nginx: 10.20.0.20
   |
   +-- app-1
   +-- app-2
~~~

If the load balancer opens normal TCP connections to Nginx, Nginx **directly sees peer 10.20.0.10**, not 198.51.100.24 at the connection layer.

Without proper RealIP handling, many clients traversing the same load balancer produce the **same ip_hash key**. Consequently, all or most requests pile onto a single backend even though the upstream lists multiple servers.

| Request source | TCP peer to Nginx | Address Nginx uses before RealIP | Risk |
| --- | --- | --- | --- |
| Direct client 198.51.100.24 | 198.51.100.24 | 198.51.100.24 | Can distribute by client IP. |
| Client A via LB 10.20.0.10 | 10.20.0.10 | 10.20.0.10 | Clients A and B get grouped together. |
| Client B via same LB 10.20.0.10 | 10.20.0.10 | 10.20.0.10 | Same ip_hash key if client IP is not restored. |
| Client via multi-PoP CDN | Varying CDN PoP IPs | Respective CDN IP | Affinity can depend on which CDN PoP the client hits. |

**The X-Forwarded-For header does not automatically alter the ip_hash key.** Even if an LB sends a header reporting the client IP, ip_hash still sees the connection peer unless Nginx applies an effective client-IP replacement mechanism.

### 4.1. RealIP can restore the original IP within a trust boundary

When a load balancer is under your organization's control, Nginx can use **ngx_http_realip_module**:

~~~nginx
http {
    # Trust only the IP of the load balancer you actually manage.
    set_real_ip_from 10.20.0.10;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    upstream application_nodes {
        ip_hash;
        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
    }

    server {
        listen 8080;
        server_name app.example.test;

        location / {
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_pass http://application_nodes;
        }
    }
}
~~~

In a controlled architecture, these directives mean:

- **set_real_ip_from 10.20.0.10**: accept client-IP replacement information only from the specified peer.
- **real_ip_header X-Forwarded-For**: choose the header carrying the address chain forwarded by upstream proxies.
- **real_ip_recursive on**: when multiple trusted hops exist, scan for the rightmost address not belonging to trusted proxies per RealIP rules.
- Once RealIP updates the effective client address, components relying on client IP such as **$remote_addr**, **$binary_remote_addr**, and **ip_hash** upstream selection can reflect the restored client IP.

**Important constraint:** list only proxies authorized to supply client IP information. If the LB fails to strip spoofed XFF headers from the Internet, or if Nginx permits direct connections to internal ports, forwarded address data can be spoofed.

### 4.2. Dangerous mistake: trusting all sources

~~~nginx
# DO NOT use this on Nginx reachable from untrusted paths:
# set_real_ip_from 0.0.0.0/0;
# real_ip_header X-Forwarded-For;
~~~

If any client can self-declare an IP via XFF, an attacker can manipulate the IP used for backend pinning, logging, access control, or rate limiting. The impact extends well beyond load balancing.

For LBs supporting **PROXY protocol**, Nginx can receive connection-layer address metadata via **listen ... proxy_protocol**, **real_ip_header proxy_protocol**, and an appropriate trusted peer list. That differs from XFF and requires both sides to be configured consistently; normal HTTP clients must not connect directly to a listener expecting PROXY protocol.

### 4.3. Distinguishing XFF from the ip_hash key

~~~nginx
location /api/ {
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_pass http://application_nodes;
}
~~~

The **proxy_set_header** line defines what the backend receives. It **does not** validate XFF or turn the first address in XFF into the ip_hash key.

Once RealIP updates **$remote_addr**, appending with **$proxy_add_x_forwarded_for** can append the **restored client address** rather than the original peer IP. Understand every header across the full proxy chain to avoid duplicate addresses or misinterpreting network hops.

## 5. Affinity is not durable session storage

**IP-based stickiness** is easily mistaken for “the same user always hits the same backend.” In reality, those conditions differ.

### 5.1. Many users sharing one IP

Common situations:

- Offices or campuses with hundreds of devices behind one NAT gateway.
- Mobile carriers using CGNAT where many subscribers share public IPs.
- Corporate proxies, CDNs, or gateway layers making Nginx see only a handful of IPs.
- Multiple IPv4 clients inside the same /24 subnet, since ip_hash uses the first three octets.

When a group shares the same key, requests tend to **pile onto the same backend**, even when other backends sit idle. Nginx has no idea whether that address represents one person or hundreds.

### 5.2. One user can change IP

A user can:

- Switch from Wi-Fi to cellular data.
- Toggle a VPN on or off.
- Traverse different proxy/CGNAT egress paths.
- Receive a rotated IPv6 privacy address or change networks.
- Route through a different edge PoP in a multi-tier setup.

When the effective client IP changes, the ip_hash key and selected backend can change too. There is no guarantee that sessions will stay pinned.

### 5.3. Losing a backend or changing topology

If the selected backend fails, enters maintenance, or the backend list changes, clients can be routed to a different server. If sessions live solely in the old backend's RAM, clients lose their login or shopping cart state.

**More resilient strategy:** design applications to be stateless where possible, or keep shared sessions/data in an appropriate store (database, distributed session store) with TTL and security policies. Treat ip_hash as a **secondary routing optimization**, never as the sole mechanism protecting user data correctness.

| Requirement | Does ip_hash fully solve it? |
| --- | --- |
| Prefer routing the same IP to the same node | Possible under stable conditions |
| Synchronize sessions across multiple nodes | **No** |
| Guarantee users keep the same IP | **No** |
| Recover in-memory RAM sessions when a node fails | **No** |
| Balance by CPU or in-flight request count | **No** |
| Accurately detect business errors inside the app | **No** |
| Log which node handled a request | Requires logging and/or backend ID config |

## 6. Backend failures, down, and effects on mapping

### 6.1. Marking a backend under maintenance with down

When removing a backend from receiving new requests while preserving the server list structure in config, use the **down** parameter:

~~~nginx
http {
    upstream application_nodes {
        ip_hash;

        server 10.20.1.11:8080;
        server 10.20.1.12:8080 down;
        server 10.20.1.13:8080;
    }
}
~~~

With ip_hash, **marking a server down rather than deleting the server line** is common practice to limit disruption to existing mappings, since the server's slot in the list is preserved. Requests originally mapped to the removed node still shift to another node; **not every client is guaranteed to stay on the same backend**.

When the backend returns, remove **down** after confirming the app is healthy, then validate and reload the config. Operational plans must account for whether old sessions remain valid.

### 6.2. max_fails and fail_timeout

~~~nginx
upstream application_nodes {
    ip_hash;

    server 10.20.1.11:8080 max_fails=2 fail_timeout=10s;
    server 10.20.1.12:8080 max_fails=2 fail_timeout=10s;
    server 10.20.1.13:8080 max_fails=2 fail_timeout=10s;
}
~~~

These parameters govern how Nginx tracks failed connection or communication attempts and temporarily treats a server as unavailable under errors Nginx counts as failures.

- **max_fails=2**: threshold of unsuccessful attempts counted within **fail_timeout**.
- **fail_timeout=10s**: both the failure counting window and the duration Nginx temporarily treats the node as unavailable.
- Whether specific HTTP errors count as unsuccessful attempts depends on **proxy_next_upstream** and module rules.

This is a **passive** failure tracking mechanism, not an active health check continuously polling **/health**. If a backend stays up yet returns 200 with invalid business data, ip_hash and these parameters will not detect it.

Do not assume a failing request will always be retried on another node. Retry eligibility depends on how much request/body/response data has been sent, HTTP method, and proxy_next_upstream directives. For POST/PATCH with side effects, retrying without idempotency can cause duplicate actions.

### 6.3. Changing the backend list can alter hash results

Initial example:

~~~nginx
upstream application_nodes {
    ip_hash;
    server 10.20.1.11:8080;
    server 10.20.1.12:8080;
}
~~~

If a new node is added:

~~~nginx
upstream application_nodes {
    ip_hash;
    server 10.20.1.11:8080;
    server 10.20.1.12:8080;
    server 10.20.1.13:8080;
}
~~~

Some IP keys previously mapped to app-1 or app-2 can be reassigned to app-3 or shifted among existing nodes. **ip_hash does not provide consistent hashing guarantees across membership changes**, so never assume you can scale the backend pool while keeping all sessions pinned to their existing nodes.

If minimizing key remapping when adding/removing nodes is important, evaluate **hash $key consistent** with a more suitable application key. Even that does not replace shared state or health handling.

## 7. ip_hash and server weights

An upstream with unequal backend hardware can use the **weight** parameter when supported by your Nginx version alongside ip_hash:

~~~nginx
upstream application_nodes {
    ip_hash;

    server 10.20.1.11:8080 weight=2;
    server 10.20.1.12:8080 weight=1;
}
~~~

This can shift the distribution proportion of **IP keys** across backends; it **does not guarantee an exact 2:1 request ratio**. If one NAT IP sends hundreds of requests per second while many other IPs send only a few, actual traffic can diverge widely from the weights.

**Changing weights can also remap** active IPs. Assess session impact beforehand and test changes through an appropriate rollout process.

Some upstream server options are incompatible with certain algorithms. For instance, do not blindly combine **backup** with ip_hash as in regular round robin; verify version documentation and **nginx -t** output before applying.

## 8. Comparing ip_hash, least_conn, and hash ... consistent

| Mechanism | Decision basis | Notable benefit | Trade-off |
| --- | --- | --- | --- |
| **round robin** | Distributes in turn by backend/weight | Simple, fits stateless backends | No IP affinity |
| **least_conn** | Prefers server with fewer active connections per weight rules | Useful when request or hold durations vary | Does not keep a session on one node |
| **ip_hash** | Hashes client IP (first 3 IPv4 octets, full IPv6) | Relatively simple affinity without cookies | NAT, changing IPs, remapping, skewed load |
| **hash $key** | Hashes a configured key | Lets you choose an application-meaningful key | Key quality and trustworthiness depend on design |
| **hash $key consistent** | Hashes key using consistent hashing | Can reduce remapped keys on membership changes | Does not eliminate remapping; does not guarantee session/data persistence |

Example of **least_conn**:

~~~nginx
upstream app_by_connections {
    least_conn;

    server 10.20.1.11:8080;
    server 10.20.1.12:8080;
}
~~~

Example of **consistent hashing on a system-controlled value**:

~~~nginx
http {
    upstream app_by_key {
        hash $request_uri consistent;

        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
    }
}
~~~

**Do not use this example for per-user session affinity**: **$request_uri** is the original URI plus query string, so many users hitting the same URI land together while one user calling different URIs hits different nodes. It only illustrates syntax and key semantics.

When picking a cookie or header as a hash key, analyze **whether clients can alter or forge its value**. A key taken directly from unvalidated client input can let users deliberately generate keys or concentrate traffic onto one node. For sessions, prefer shared state or verified tokens rather than placing correctness entirely on the load balancer.

## 9. ip_hash with WebSockets, HTTP keepalive, TLS, and gRPC

### 9.1. WebSocket

WebSockets usually begin with an HTTP Upgrade request and transition into a long-lived bidirectional connection. Nginx selects the upstream when establishing that connection. **ip_hash** can steer new WebSocket connections from the same IP toward the same node, yet **does not migrate already-open WebSocket connections** between nodes.

~~~nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ""      close;
    }

    upstream ws_pool {
        ip_hash;
        server 10.20.1.11:9000;
        server 10.20.1.12:9000;
    }

    server {
        listen 8080;

        location /ws/ {
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_set_header Host $host;
            proxy_read_timeout 3600s;

            proxy_pass http://ws_pool;
        }
    }
}
~~~

With long-lived connections, a large group behind the same NAT can open thousands of WebSockets on one node. The ip_hash algorithm **does not balance by active connection count**. If minimizing long-connection skew matters, measure actual load and consider another algorithm.

### 9.2. HTTP keepalive

A client can reuse an HTTP connection to Nginx, and Nginx can reuse upstream connections if configured to do so. **Keepalive** is a connection reuse mechanism; **ip_hash** is a peer selection algorithm. Do not assume an open keepalive socket guarantees session persistence when a client opens a new connection or a backend changes.

### 9.3. TLS/HTTPS

~~~text
Client -- HTTPS --> Nginx -- HTTP or HTTPS --> Backend
~~~

ip_hash does not encrypt data and does not decide whether HTTPS is used toward backends. If proxying to HTTPS upstreams, configure **proxy_pass https://...**, trusted CAs, certificate verification, and SNI as required. If backends have different hostnames/certificates, verify the name used for TLS verification. Browser TLS sessions or cookies do not create new ip_hash keys on their own.

### 9.4. gRPC

gRPC typically runs over HTTP/2. When using Nginx as a gRPC gateway, use the appropriate module and **grpc_pass** directive rather than assuming standard HTTP **proxy_pass** handles every gRPC call. Load-balancing/affinity planning must account for **long-lived HTTP/2 connections carrying many streams**, because connection count does not equal RPC count.

**ip_hash** can participate in choosing an upstream group, yet does not replace gRPC routing, timeouts, or balancing across actual RPC load.

## 10. Lab: simulating two backends and observing ip_hash in logs

A useful lab checks not only HTTP status codes, but **which backend actually handled each request**.

Assume two HTTP echo apps running at **127.0.0.1:3001** and **127.0.0.1:3002**, each returning a distinct identifier:

~~~text
GET /whoami on 127.0.0.1:3001 -> backend=app-1
GET /whoami on 127.0.0.1:3002 -> backend=app-2
~~~

This is a lab setup assumption, not a built-in Nginx feature if backends do not expose such an endpoint.

### 10.1. Nginx configuration

~~~nginx
events {
    worker_connections 1024;
}

http {
    log_format balance_trace
        'remote_addr=$remote_addr '
        'request="$request" '
        'status=$status '
        'backend="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_time="$upstream_response_time"';

    upstream demo_nodes {
        ip_hash;

        server 127.0.0.1:3001;
        server 127.0.0.1:3002;
    }

    server {
        listen 8080;
        server_name balance.lab.test;

        access_log /var/log/nginx/balance-trace.log balance_trace;

        location = /health {
            default_type text/plain;
            return 200 "nginx-ok";
        }

        location /whoami {
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_pass http://demo_nodes;
        }
    }
}
~~~

**Expectation:** when sending multiple requests from the same source address, logs normally show the same **backend** value as long as no node fails, the upstream stays unchanged, and no retries happen.

### 10.2. Validating the config and sending requests

~~~bash
# Validate before applying.
sudo nginx -t

# Inspect effective configuration assembled across includes.
sudo nginx -T

# Only reload in lab after validation succeeds.
sudo nginx -s reload

# Send 6 requests to observe the selected upstream.
for i in 1 2 3 4 5 6; do
    curl -sS -H 'Host: balance.lab.test' \
      'http://127.0.0.1:8080/whoami'
    echo
done

# Watch which upstream handled each request.
sudo tail -f /var/log/nginx/balance-trace.log
~~~

When curl runs on the Nginx host itself and connects via 127.0.0.1, all requests share the loopback source IP. Sticking to one node under steady conditions is expected and does not prove the algorithm distributes across diverse source addresses.

If Nginx runs inside a container, log paths or reload commands may differ. **nginx -T** can print sensitive settings; review before sharing output.

### 10.3. Testing same /24 vs. different /24 via RealIP in an isolated environment

To simulate client IPs without multiple physical hosts, you can configure **lab-only** on a loopback-bound listener:

~~~nginx
http {
    # LAB ONLY: trust 127.0.0.1 as a simulated proxy.
    set_real_ip_from 127.0.0.1;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    upstream demo_nodes {
        ip_hash;
        server 127.0.0.1:3001;
        server 127.0.0.1:3002;
    }

    server {
        listen 127.0.0.1:8080;
        server_name balance.lab.test;

        location = /whoami {
            proxy_pass http://demo_nodes;
        }
    }
}
~~~

After loading this lab config, test:

~~~bash
# Same first three IPv4 octets.
curl -i -H 'Host: balance.lab.test' \
  -H 'X-Forwarded-For: 198.51.100.24' \
  http://127.0.0.1:8080/whoami

curl -i -H 'Host: balance.lab.test' \
  -H 'X-Forwarded-For: 198.51.100.200' \
  http://127.0.0.1:8080/whoami

# Different first three octets.
curl -i -H 'Host: balance.lab.test' \
  -H 'X-Forwarded-For: 203.0.113.42' \
  http://127.0.0.1:8080/whoami
~~~

**198.51.100.24** and **198.51.100.200** produce the same ip_hash IPv4 key, so both are expected to hit the same backend while the cluster state stays unchanged. **203.0.113.42** has a different key yet **may still map to the same backend**; with only two backends, collisions are normal.

**Safety warning:** in this lab, curl-supplied XFF is accepted because the practitioner intentionally trusts loopback on a loopback-only listener. **Never deploy this config on a public listener** and never rely on self-set XFF to test production without a real trusted proxy. After the lab, restore RealIP to match your real topology.

### 10.4. Comparing with round robin

To observe the difference, in the **same lab environment**, replace the upstream block with:

~~~nginx
upstream demo_nodes {
    # Omit ip_hash: Nginx uses the default selection method.
    server 127.0.0.1:3001;
    server 127.0.0.1:3002;
}
~~~

After **nginx -t** and reloading, test repeatedly. When backends are healthy, requests spread across more nodes than with ip_hash for the same source IP. Actual results still reflect connections, weights, and backend failures, so rely on **$upstream_addr** rather than guessing from order.

## 11. Observing balance and detecting skewed distribution

With ip_hash, the key question is not only “does the same IP hit the same backend?” but also “**is load piling onto one backend?**”

### 11.1. Useful log variables

~~~nginx
http {
    log_format iphash_observe
        'client=$remote_addr '
        'original_peer=$realip_remote_addr '
        'request="$request" '
        'status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect="$upstream_connect_time" '
        'upstream_response="$upstream_response_time" '
        'request_time=$request_time';

    access_log /var/log/nginx/iphash-access.log iphash_observe;
}
~~~

Meanings:

| Variable | Usage |
| --- | --- |
| **$remote_addr** | Client IP Nginx uses after RealIP, if configured |
| **$realip_remote_addr** | Original peer before RealIP changed it, when RealIP takes effect |
| **$upstream_addr** | Backend tried/selected; may list multiple values on retries |
| **$upstream_status** | Status from upstream; not necessarily identical to the final client status |
| **$upstream_connect_time** | Time spent connecting upstream |
| **$upstream_response_time** | Time associated with upstream responses |
| **$request_time** | Overall Nginx request processing time |

Relying solely on **$upstream_addr** to claim “this request succeeded on backend X” can be inaccurate during retries. Cross-reference upstream addresses, upstream statuses, and application logs.

**Data notice:** IP addresses can constitute personal data. Restrict retention, limit access, and avoid logging unnecessary tokens/session cookies.

### 11.2. Metrics to monitor

- Request counts and error rates **per upstream node**.
- Active connections, CPU, RAM, and response times per backend.
- Actual distribution of IPv4 **/24** keys and IPv6 addresses across nodes.
- **502/503/504** rates, retries, timeouts, and temporarily disabled upstreams.
- Re-login rates or session failures during membership changes.
- Gap between busiest and idlest nodes, especially behind NAT/CGNAT.

Never conclude “ip_hash is working well” simply because 20 test requests from one client all hit the same server. One backend can still overload if one IP group generates heavy traffic.

## 12. Common errors and diagnostics

| Symptom | Possible cause | Check steps |
| --- | --- | --- |
| All requests go to one backend | Nginx only sees LB/CDN IP, all clients share one IP/NAT, or only one backend is healthy | Log **$remote_addr**, **$realip_remote_addr**, **$upstream_addr**; check real peers and backend health |
| Client with same IP occasionally switches nodes | Initial backend failed/down, server list/weight changed, Nginx ingress configs differ | Check logs, reload timestamps, topology, and upstream state |
| Many clients in the same /24 hit one node | ip_hash uses only the first three IPv4 octets | Inspect source addresses and network range distribution |
| Sessions lost after deploy | Affinity is not session replication; old/new nodes were cycled | Check session store, rolling deploys, and idempotency |
| Client switching Wi-Fi/mobile loses login | Effective source IP changed | Consider a shared session store instead of relying on ip_hash |
| XFF header shows real IP yet ip_hash pins one node | RealIP not configured or front proxy not properly trusted | Verify **set_real_ip_from**, **real_ip_header**, and XFF validity |
| Attackers can pick backends via XFF | Trusted proxies too broad or edge permits spoofing | Narrow trusted IP/CIDR, lock down internal listeners, normalize XFF |
| **"ip_hash" directive is not allowed here** | ip_hash placed outside upstream | Move the directive inside the upstream block |
| **nginx -t** fails on upstream parameter combination | Incompatible option for the algorithm/version | Read exact message, simplify config, and verify Nginx build support |
| 502/504 when a backend is removed | Connection/timeout error, no healthy node left, or non-retryable request | Check error log, upstream status/addr, test backend directly |
| Severe WebSocket load skew | One NAT holds many long-lived connections; ip_hash ignores connection count | Measure active connections per node; consider another algorithm |
| Weights enabled yet requests ignore ratios | ip_hash distributes keys, while requests per key vary | Measure traffic and real connections, not just IP counts |

### Recommended diagnostic sequence

1. **Did Nginx match the right request?** Check virtual host, listener, and location.
2. **Which IP is used?** Compare the network peer against the effective address after RealIP.
3. **Which upstream was chosen?** Check **$upstream_addr** logs and retry entries.
4. **Are all servers healthy?** Inspect connection/timeout/error logs for each node.
5. **Were there config changes?** Compare backend lists, weights, and **down** flags before/after reloads.
6. **Where do sessions live?** Verify whether session data is shared or recoverable when nodes change.
7. **Is skew caused by NAT or workload?** Count requests and connections per node rather than only unique clients.
8. **Is header spoofing possible?** Verify trusted sources for XFF/PROXY protocol and network paths into Nginx.

## 13. Pre-production design decisions

### 13.1. When can ip_hash be a reasonable choice?

- The system has a stable set of backends needing **lightweight IP-based affinity**.
- Traffic is not heavily skewed by NAT or a few giant clients.
- Backends still function properly if a client occasionally switches nodes.
- Failover and server replacement plans do not depend on immutable RAM-only sessions.
- Effective client IP is established through a **proxy chain with clear trust boundaries**.

### 13.2. When should you avoid relying on ip_hash?

- Many users sit behind one NAT, CDN, or shared /24 range.
- Users frequently switch networks/IPs.
- Backends autoscale or replace nodes frequently.
- The app breaks on node switches and lacks a shared session store.
- Long-lived WebSocket/gRPC connections cause heavy concentration by IP.
- You want balancing by actual resource usage or active connections rather than network address.

### 13.3. Availability and security

ip_hash does not provide **active health checks** or **authorization**. Safe operations require combining:

- Appropriate connection limits, timeouts, and retry policies per endpoint type.
- Backend health checks, alerting, and maintenance draining procedures.
- TLS/HTTPS on hops requiring encryption, with upstream certificate verification where applicable.
- Trust boundaries around XFF/RealIP, blocking direct access to internal proxies.
- Application-level session, upload, and business validation independent of affinity.
- Per-node request/connection monitoring and game-day drills when a backend goes offline.

## 14. Practice exercises

### Exercise 1. Predicting IPv4 stickiness

An upstream group of three healthy backends runs **ip_hash**. Clients have IPs:

~~~text
A: 198.51.100.24
B: 198.51.100.200
C: 198.51.101.15
D: 203.0.113.42
~~~

Questions:

1. Which pair definitely shares the **same IPv4 key** in ip_hash?
2. Which pair has **different keys** yet could still land on the same backend?
3. If A sends 1,000 requests/second while B sends 1 request/second, why doesn't the algorithm rebalance by load?
4. What can happen when the backend serving A is marked down?

### Exercise 2. Nginx behind a load balancer

Clients A and B have different IPs yet both connect through LB **10.20.0.10**. The LB sends XFF with client IPs.

1. With RealIP disabled on Nginx, which address is likely hashed?
2. Is adding **proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;** alone enough to fix traffic concentration?
3. Propose **set_real_ip_from** and **real_ip_header** for this controlled topology.
4. What is the risk of using **set_real_ip_from 0.0.0.0/0**?

### Exercise 3. Node maintenance and session loss

Initially you have **app-1**, **app-2**, and **app-3**. A user has a session in app-2's RAM.

1. Why doesn't marking **app-2 down** guarantee the user keeps their session?
2. Why can keeping the server line with **down** limit distribution disruption compared to deleting it?
3. If **app-4** is added, what can happen to existing IP mappings?
4. Propose a more resilient session architecture.

### Exercise 4. Analyzing logs under load

Sample observed data:

| Backend | Requests/minute | Active connections |
| --- | ---: | ---: |
| app-1 | 12,000 | 300 |
| app-2 | 2,000 | 45 |
| app-3 | 1,800 | 40 |

Assuming all three have identical resources, are healthy, and use ip_hash, propose hypotheses (NAT, many clients in the same /24, one heavy user, misconfigured RealIP, long-lived connections) and the order of metrics/logs to inspect. Do not conclude ip_hash is broken before verifying its inputs.

### Self-check questions

1. In which context must **ip_hash** be placed?
2. Is an IPv4 address hashed using all four octets or the first three?
3. Why can two different IPv4 addresses still land on the same server?
4. Why do many users behind one NAT tend to pile onto one backend?
5. Which address is used when Nginx sits behind an LB without RealIP configured?
6. Does **X-Forwarded-For** automatically alter the effective client address for ip_hash?
7. Which IPs should **set_real_ip_from** list?
8. How does **down** differ from removing a server from upstream?
9. Why is **ip_hash** not a session store?
10. Does ip_hash minimize remapped keys when adding backends the way **hash ... consistent** does?
11. With WebSockets, what causes load skew even when IP hashing is “stable”?
12. When seeing HTTP 502, why shouldn't you immediately assume the ip_hash algorithm is buggy?

## 15. Key takeaways

- **ip_hash** is a load-balancing algorithm declared inside **upstream** that tries to send requests with the same client IP key to the same backend while the server set is stable and available.
- **IPv4 uses the first three octets; IPv6 uses the entire address**. Multiple clients in one /24 or behind NAT can land on the same node, and load is not guaranteed to balance evenly.
- The IP Nginx uses depends on the **actual connection path**. Behind an LB/CDN, configure **RealIP** with trusted peers; forwarding XFF to backends does not fix the ip_hash key.
- **Affinity is not absolute session persistence.** IP changes, node failures, maintenance, weight changes, or adding/removing backends can alter server selection.
- **down** supports maintenance without removing a server's slot from config; retries/failover still depend on proxy conditions and business correctness.
- Evaluate ip_hash using logs and metrics: **$remote_addr, $upstream_addr, status, requests/connections per node**. Never rely on a few requests from one client.
- For critical sessions, prefer **shared state**, idempotency, and application resilience; treat ip_hash as a supplementary routing tool, not a data synchronization mechanism.
