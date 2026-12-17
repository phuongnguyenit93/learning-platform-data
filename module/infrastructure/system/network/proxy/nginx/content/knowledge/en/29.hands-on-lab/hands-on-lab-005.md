# Setting Up a Trusted Proxy Chain and Testing X-Forwarded-For Spoofing

## 1. Lab Objectives

In the **NETWORK_PROXY_NGINX** module, Nginx is practiced as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; content extends to caching, WebSockets, gRPC, access control, rate limiting, logging, and pre-backend troubleshooting. When Nginx sits behind one or more reverse proxies, the peer address seen by Nginx is typically the address of the nearest proxy, not the original client address.

The X-Forwarded-For (XFF) header is commonly used to pass a list of IP addresses through HTTP proxies. However, clients can send this header themselves. If a system trusts all XFF values without defining which proxies are allowed to create or append to the header, clients can spoof IP addresses to bypass allowlists, corrupt logs, evade rate limits, or cause confusion during incident investigations.

This lab builds a three-tier chain:

- **Edge proxy:** receives connections from the client, strips client-sent XFF, and creates a new XFF from the actual peer address.
- **Internal proxy:** receives requests from the edge and appends the proxy address from which it directly received the connection.
- **Origin Nginx:** trusts only designated proxies, parses the XFF chain, and selects the client address that is not in the trusted proxy list.

You will send spoofed XFF through the edge, access origin directly inside the lab environment, test misconfigurations, and observe the difference between the effective client address and the original peer address.

### Expected Outcomes

After this lesson, you will be able to:

1. Explain how XFF is appended across multiple proxies.
2. Distinguish the TCP peer address from the client address restored from headers.
3. Configure set_real_ip_from, real_ip_header, and real_ip_recursive.
4. Choose the right proxy addresses to trust in a multi-hop chain.
5. Explain why the first edge proxy must overwrite client-sent XFF.
6. Test behavior when a client sends one or multiple spoofed addresses.
7. Prove origin does not trust XFF from untrusted direct connections.
8. Recognize discrepancies when real_ip_recursive is turned off.
9. Log both the effective client address and the original peer address.
10. Design firewall/network policies so clients cannot bypass trusted proxies.

## 2. What Is XFF and Why Can It Be Spoofed?

X-Forwarded-For is an HTTP request header typically containing a comma-separated list of IP addresses. Each proxy can append the peer address from which it received the connection to the end of the list.

Example of a request traversing two proxies:

~~~text
Client 198.51.100.40
    |
    v
Edge proxy 10.10.0.10
    |
    v
Internal proxy 10.20.0.20
    |
    v
Origin Nginx 10.30.0.30
~~~

If edge overwrites XFF with the client address and the internal proxy appends its peer address, origin receives:

~~~text
X-Forwarded-For: 198.51.100.40, 10.10.0.10
~~~

The direct TCP connection to origin comes from internal proxy 10.20.0.20. Thus:

- The TCP peer seen by origin is 10.20.0.20.
- The last address in XFF is 10.10.0.10, the edge proxy.
- The original client address is 198.51.100.40.

If a client sends:

~~~http
X-Forwarded-For: 203.0.113.99
~~~

and the edge preserves that header, the internal proxy may append its peer address, yet the spoofed value remains at the front of the list. An origin configured to trust the proxy chain may mistakenly choose the client-controlled address.

**Principle:** only read XFF when the current TCP connection comes from a trusted proxy; the proxy at the Internet boundary must normalize the header using the peer address it actually observes.

XFF is not proof of identity authentication. It is metadata passed by proxies over HTTP and is only meaningful when trust boundaries are designed properly.

## 3. Understanding Address Order in a Proxy Chain

In this lab, the topology and IPs are fixed as follows:

~~~text
Front network: 172.30.0.0/24

Client         172.30.0.100
Edge proxy     172.30.0.2
Internal proxy 172.30.0.3

Back network: 172.30.1.0/24

Client         172.30.1.100  (only to test direct origin access)
Internal proxy 172.30.1.12
Origin Nginx   172.30.1.13
~~~

Valid path:

1. Client 172.30.0.100 connects to edge 172.30.0.2.
2. Edge overwrites XFF to 172.30.0.100.
3. Internal proxy 172.30.0.3 receives the connection from edge 172.30.0.2.
4. Internal proxy appends peer 172.30.0.2 to the end of XFF.
5. Origin receives the TCP connection from internal proxy 172.30.1.12.

Origin receives header:

~~~text
X-Forwarded-For: 172.30.0.100, 172.30.0.2
~~~

Address 172.30.0.2 is the trusted edge proxy. Address 172.30.0.100 is the client, not a proxy.

### 3.1. How Does real_ip_recursive Work?

The Nginx Real IP module provides three key directives:

- set_real_ip_from: specifies addresses or CIDRs of proxies allowed to supply replacement addresses.
- real_ip_header: selects the header containing the client address, which is X-Forwarded-For in this lab.
- real_ip_recursive: controls how an address is selected when the header contains multiple addresses and the connection comes from a trusted proxy.

With real_ip_recursive off (default), Nginx uses the last address in the XFF header. In the lab chain, the result would be edge proxy address 172.30.0.2.

With real_ip_recursive on, Nginx walks right-to-left, skipping addresses belonging to the trusted proxy list and picking the last untrusted address. With XFF 172.30.0.100, 172.30.0.2, Nginx skips edge 172.30.0.2 and picks client 172.30.0.100.

The Real IP module replaces the address only when the current connection's peer address falls within set_real_ip_from. If a client connects directly to origin from an untrusted address, client-sent XFF headers are not used to replace the remote address.

### 3.2. Two Variables to Distinguish

| Nginx Variable | Meaning After Real IP Module Processing |
| --- | --- |
| $remote_addr | Effective client address after Nginx restores it from a trusted header. |
| $realip_remote_addr | Original peer address of the connection before the address was replaced. |
| $http_x_forwarded_for | XFF value received in the HTTP request; used to inspect the header chain. |
| $remote_port | Effective client port after Real IP processing, if the module replaces the port. |
| $realip_remote_port | Original peer port before replacement, if applicable. |

In the lab, origin returns these values in response headers and records them in the access log for observation.

## 4. Preparing the Docker Compose Lab

The lab uses four containers:

- client: curl tool to send test requests and XFF headers.
- edge: proxy at the client boundary, responsible for overwriting XFF.
- proxy_b: internal proxy, appending the edge's peer address.
- origin: Nginx with Real IP module enabled, logging the effective address.

The client is attached to both networks so it can attempt direct origin access. This is intentional for the lab exercise; in production, clients must not reside on origin's backend network.

### 4.1. Directory Structure

Create a dedicated lab directory; do not place these configuration files in production configuration folders:

~~~text
xff-lab/
├── compose.yaml
├── edge/
│   └── nginx.conf
├── proxy-b/
│   └── nginx.conf
└── origin/
    └── nginx.conf
~~~

### 4.2. Check Subnets Before Running

Subnets used in the example:

- Front: 172.30.0.0/24
- Back: 172.30.1.0/24

Confirm these two ranges do not overlap with existing LANs, VPNs, Docker networks, or routes on your machine. If there is a conflict, change the subnets and consistently update all IPs in Compose, set_real_ip_from, and expected outputs.

### 4.3. File compose.yaml

~~~yaml
services:
  client:
    image: curlimages/curl:8.12.1
    entrypoint: ["/bin/sh", "-c"]
    command: ["sleep infinity"]
    networks:
      front:
        ipv4_address: 172.30.0.100
      back:
        ipv4_address: 172.30.1.100

  edge:
    image: nginx:stable-alpine
    ports:
      - "8080:8080"
    volumes:
      - ./edge/nginx.conf:/etc/nginx/nginx.conf:ro
    depends_on:
      - proxy_b
    networks:
      front:
        ipv4_address: 172.30.0.2

  proxy_b:
    image: nginx:stable-alpine
    volumes:
      - ./proxy-b/nginx.conf:/etc/nginx/nginx.conf:ro
    depends_on:
      - origin
    networks:
      front:
        ipv4_address: 172.30.0.3
      back:
        ipv4_address: 172.30.1.12

  origin:
    image: nginx:stable-alpine
    volumes:
      - ./origin/nginx.conf:/etc/nginx/nginx.conf:ro
    networks:
      back:
        ipv4_address: 172.30.1.13

networks:
  front:
    ipam:
      config:
        - subnet: 172.30.0.0/24
  back:
    ipam:
      config:
        - subnet: 172.30.1.0/24
~~~

Only edge publishes port 8080 to the host. The internal proxy and origin do not publish ports. Client has two network attachments solely for the lab's bypass test.

Image tags in the example keep the lab easy to run. When used in CI or environments requiring reproducibility, pin specific versions or image digests.

## 5. Configuring the Edge Proxy: Overwriting Client-Sent XFF

Create edge/nginx.conf:

~~~nginx
events {
    worker_connections 1024;
}

http {
    upstream internal_proxy {
        server proxy_b:8080;
    }

    server {
        listen 8080;
        server_name _;

        location / {
            proxy_pass http://internal_proxy;

            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
    }
}
~~~

Key directive:

~~~nginx
proxy_set_header X-Forwarded-For $remote_addr;
~~~

Edge does not append client-supplied values. It replaces the entire incoming XFF with the actual peer address received by edge.

In the lab, the client address is 172.30.0.100, so edge produces:

~~~text
X-Forwarded-For: 172.30.0.100
~~~

If a client sends one or more spoofed XFF addresses, they are overwritten at the first trust boundary.

### 5.1. If Edge Sits Behind Another Load Balancer

If edge does not receive connections directly from clients, but instead from a load balancer verified as a trusted proxy, edge must:

1. Identify the exact IP/CIDR of the load balancer.
2. Configure the Real IP module on edge with set_real_ip_from.
3. Choose the exact header normalized by the load balancer.
4. Only after restoring a trustworthy client address, overwrite XFF sent into the next proxy chain.

Do not accept XFF from arbitrary peers. Without a clear trust boundary, use the direct peer address observed by edge.

## 6. Configuring the Internal Proxy: Appending the Previous Hop Peer

Create proxy-b/nginx.conf:

~~~nginx
events {
    worker_connections 1024;
}

http {
    upstream origin_backend {
        server origin:8080;
    }

    server {
        listen 8080;
        server_name _;

        location / {
            proxy_pass http://origin_backend;

            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
        }
    }
}
~~~

On the internal proxy:

~~~nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
~~~

The `$proxy_add_x_forwarded_for` variable takes the current XFF and appends `$remote_addr` of the incoming connection. In the lab topology, the internal proxy receives connections from edge 172.30.0.2, so the header forwarded to origin is:

~~~text
X-Forwarded-For: 172.30.0.100, 172.30.0.2
~~~

Do not confuse `$remote_addr` on the internal proxy with the end client address. On this proxy, `$remote_addr` is edge 172.30.0.2 because the Real IP module is not configured here.

### 6.1. Why Doesn't the Internal Proxy Overwrite XFF Itself?

The internal proxy sits within a chain already normalized by the edge. It is responsible for appending the peer it directly observes so origin can identify each hop.

If the internal proxy overwrites XFF with `$remote_addr`, origin sees only the edge and loses the client address confirmed by the edge. If the internal proxy forwards the header untouched without adding the peer, origin can still find the client but loses part of the proxy chain record.

Only perform this appending when the preceding upstream belongs to the trust chain and has normalized the header.

## 7. Configuring Origin: Trusting Only the Right Proxies

Create origin/nginx.conf:

~~~nginx
events {
    worker_connections 1024;
}

http {
    set_real_ip_from 172.30.0.2;
    set_real_ip_from 172.30.1.12;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    log_format trust_chain
        '$time_iso8601 '
        'client=$remote_addr '
        'peer=$realip_remote_addr '
        'xff="$http_x_forwarded_for" '
        'status=$status';

    access_log /dev/stdout trust_chain;
    error_log /dev/stderr warn;

    server {
        listen 8080;
        server_name _;

        location / {
            default_type text/plain;

            add_header X-Effective-Client $remote_addr always;
            add_header X-Original-Peer $realip_remote_addr always;
            add_header X-Received-XFF $http_x_forwarded_for always;

            return 200 "origin reached";
        }
    }
}
~~~

Two addresses are trusted:

- 172.30.1.12: origin's direct TCP peer, i.e., the internal proxy.
- 172.30.0.2: the edge proxy appearing in the XFF chain, which must be skipped when searching for the end client.

Do not add client address 172.30.0.100 to set_real_ip_from. Clients are not proxies and must not be allowed to declare their own IP identity via headers.

### 7.1. Role of real_ip_recursive on

Origin receives:

~~~text
X-Forwarded-For: 172.30.0.100, 172.30.0.2
TCP peer: 172.30.1.12
~~~

Nginx processes this as follows:

1. TCP peer 172.30.1.12 is in set_real_ip_from, so using the XFF header is permitted.
2. real_ip_recursive on scans the list from right to left.
3. 172.30.0.2 is a trusted edge proxy, so it is skipped.
4. 172.30.0.100 is not in the trusted proxy list, so it is chosen as the effective client address.
5. `$realip_remote_addr` still retains the original peer address, 172.30.1.12.

Expected results:

~~~text
$remote_addr = 172.30.0.100
$realip_remote_addr = 172.30.1.12
$http_x_forwarded_for = 172.30.0.100, 172.30.0.2
~~~

## 8. Starting Up and Verifying Configuration

From the xff-lab directory:

~~~bash
docker compose config
docker compose up -d
docker compose ps
~~~

Validate the Nginx configuration inside each container:

~~~bash
docker compose exec edge nginx -t
docker compose exec proxy_b nginx -t
docker compose exec origin nginx -t
~~~

Verify the Real IP module is compiled into origin:

~~~bash
docker compose exec origin nginx -V
~~~

Look for the `--with-http_realip_module` build option. If the module is absent, Nginx may report unknown directive for set_real_ip_from, real_ip_header, or real_ip_recursive. Use an image/package with the appropriate module and re-run the lab.

View logs:

~~~bash
docker compose logs --tail=50 edge proxy_b origin
~~~

If Nginx reports failing to resolve upstream hostnames on startup, check service DNS and container states; once all services are ready, restart the affected proxy and run nginx -t again.

## 9. Test 1: Normal Request Through the Entire Proxy Chain

Send a request from the client through edge:

~~~bash
docker compose exec client curl -i http://edge:8080/
~~~

Expected response headers:

~~~text
HTTP/1.1 200 OK
X-Effective-Client: 172.30.0.100
X-Original-Peer: 172.30.1.12
X-Received-XFF: 172.30.0.100, 172.30.0.2
~~~

Header order may vary; verify the values.

Interpretation:

- X-Effective-Client is the client address restored by origin.
- X-Original-Peer is the internal proxy connected directly to origin.
- X-Received-XFF is the header chain received by origin after proxy processing.

Read origin's access log:

~~~bash
docker compose logs --tail=20 origin
~~~

Log lines should show client as 172.30.0.100 and peer as 172.30.1.12.

## 10. Test 2: Client Sends Spoofed XFF Through Edge

The client attempts to declare a different address:

~~~bash
docker compose exec client curl -i \
  -H 'X-Forwarded-For: 203.0.113.99' \
  http://edge:8080/
~~~

Expected output:

~~~text
X-Effective-Client: 172.30.0.100
X-Original-Peer: 172.30.1.12
X-Received-XFF: 172.30.0.100, 172.30.0.2
~~~

The value 203.0.113.99 does not appear in XFF at origin. Edge overwrote the spoofed header with the client's actual peer address.

Try sending multiple addresses:

~~~bash
docker compose exec client curl -i \
  -H 'X-Forwarded-For: 203.0.113.99, 198.51.100.77' \
  http://edge:8080/
~~~

The result must still be 172.30.0.100. This proves edge does not preserve client-declared lists.

## 11. Test 3: Direct Origin Access from an Untrusted Client

In the lab, the client is attached to the back network to attempt bypassing edge and the internal proxy. Send directly to origin:

~~~bash
docker compose exec client curl -i \
  -H 'X-Forwarded-For: 203.0.113.99' \
  http://origin:8080/
~~~

Expected output:

~~~text
X-Effective-Client: 172.30.1.100
X-Original-Peer: 172.30.1.100
X-Received-XFF: 203.0.113.99
~~~

Origin sees TCP peer 172.30.1.100. This address is not in set_real_ip_from, so Nginx does not use XFF to replace the remote address. The spoofed value is still visible in the raw header variable, but it does not become the effective client address.

This is a critical test: a client can send arbitrary XFF values, but unless it connects from a trusted proxy, the header is not used to change `$remote_addr`.

In production, block this direct access path using firewalls, security groups, Kubernetes NetworkPolicies, or private networks. Origin should only accept connections from designated proxies.

## 12. Test 4: Simulating a Misconfigured Edge Proxy

Now introduce an intentional bug at edge. In edge/nginx.conf, replace:

~~~nginx
proxy_set_header X-Forwarded-For $remote_addr;
~~~

with:

~~~nginx
proxy_set_header X-Forwarded-For $http_x_forwarded_for;
~~~

This misconfiguration preserves client-sent XFF. The internal proxy still appends the edge's peer address.

Reload edge:

~~~bash
docker compose exec edge nginx -t
docker compose exec edge nginx -s reload
~~~

Send a spoofed request:

~~~bash
docker compose exec client curl -i \
  -H 'X-Forwarded-For: 203.0.113.99' \
  http://edge:8080/
~~~

Dangerous result observable at origin:

~~~text
X-Effective-Client: 203.0.113.99
X-Original-Peer: 172.30.1.12
X-Received-XFF: 203.0.113.99, 172.30.0.2
~~~

Origin trusts the internal proxy and edge per config. Walking right-to-left, it skips edge 172.30.0.2 and picks 203.0.113.99 as the first address outside the trusted proxy list. Yet this value was client-supplied and edge failed to normalize it.

Conclusion: even an accurate `set_real_ip_from` config on origin is insufficient if the proxy at the client boundary retains spoofed headers.

Restore edge/nginx.conf:

~~~nginx
proxy_set_header X-Forwarded-For $remote_addr;
~~~

Then validate and reload:

~~~bash
docker compose exec edge nginx -t
docker compose exec edge nginx -s reload
~~~

Re-run Test 2 to confirm client spoofing no longer has any effect.

## 13. Test 5: Disabling real_ip_recursive in a Multi-Proxy Chain

In origin/nginx.conf, change:

~~~nginx
real_ip_recursive on;
~~~

to:

~~~nginx
real_ip_recursive off;
~~~

Validate and reload origin:

~~~bash
docker compose exec origin nginx -t
docker compose exec origin nginx -s reload
~~~

Send a normal request through edge. Origin receives:

~~~text
X-Forwarded-For: 172.30.0.100, 172.30.0.2
~~~

With real_ip_recursive off, Nginx uses the last address in XFF, which is 172.30.0.2. That is the edge proxy, not the client.

Expected output:

~~~text
X-Effective-Client: 172.30.0.2
X-Original-Peer: 172.30.1.12
~~~

Restore:

~~~nginx
real_ip_recursive on;
~~~

Reload and confirm X-Effective-Client returns to 172.30.0.100.

Lesson: with a single trusted proxy overwriting XFF to the client address, recursive off can suffice. With a multi-proxy chain appending addresses, you must understand the ordering and enable recursive accordingly.

## 14. Test 6: Why You Must Never Trust the Entire Network

A dangerous configuration is:

~~~nginx
set_real_ip_from 0.0.0.0/0;
real_ip_header X-Forwarded-For;
real_ip_recursive on;
~~~

This configuration declares every IPv4 peer authorized to supply a replacement address. A directly connected client can send a fake XFF and be trusted by Nginx.

Never use this configuration in production. Likewise, avoid placing entire subnets shared with clients, untrusted workloads, or the Internet into set_real_ip_from just to make things "work easily".

Declare only:

- IPs or CIDRs of proxies authorized to write/normalize XFF.
- Peer addresses of proxies actually connecting to Nginx.
- Preceding proxy addresses appearing in XFF that must be skipped when real_ip_recursive is on.

Never add end-client IPs to the trusted proxy list.

## 15. Test 7: Forwarding the Verified Client Address to the Backend

If origin continues proxying to an application, forward the client address restored by the Real IP module. Do not blindly pass through raw client-sent XFF.

Example:

~~~nginx
location /app/ {
    proxy_pass http://application;

    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;
}
~~~

On origin after Real IP module processing:

- `$remote_addr` is the effective client address.
- `$realip_remote_addr` is the proxy peer connected to origin.
- X-Forwarded-For sent to the backend is the address verified along the trust chain.

Do not mechanically use `$proxy_add_x_forwarded_for` on origin after `$remote_addr` has already been replaced. This variable appends `$remote_addr` to the existing XFF; it can create duplicate entries or retain old values. If the backend only needs the verified client address, overwrite it with `$remote_addr` as shown.

If the backend requires the entire proxy chain for auditing, construct a dedicated audit field from normalized proxies with clearly defined trust sources. Do not use a raw client-controlled header chain as a basis for authorization.

## 16. Handling a Load Balancer in Front of Edge

A real-world deployment may include an upstream load balancer:

~~~text
Client
  |
  v
Cloud Load Balancer
  |
  v
Edge Nginx
  |
  v
Internal proxy
  |
  v
Origin Nginx
~~~

If edge receives TCP connections from a cloud load balancer, `$remote_addr` at edge defaults to the load balancer's IP. To restore the client IP, you must know exactly which header the load balancer sends and whether it normalizes that header.

Illustrative example when the load balancer is configured to write a trusted XFF header:

~~~nginx
http {
    set_real_ip_from 198.51.100.10;
    set_real_ip_from 198.51.100.11;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    server {
        listen 8080;

        location / {
            proxy_pass http://internal_proxy;
            proxy_set_header X-Forwarded-For $remote_addr;
        }
    }
}
~~~

Addresses 198.51.100.10 and 198.51.100.11 are illustrative examples for two load balancers. Replace them with official provider addresses/CIDRs or managed network ranges.

If the provider uses another header, such as a dedicated client IP header, check documentation and ensure only the load balancer is permitted to send that header. Do not configure trusting XFF from all peers.

If the load balancer does not guarantee normalization of incoming headers, configure it to strip client-sent headers and regenerate from the true source address. Edge cannot safely deduce the client IP from a list supplied by an untrusted peer.

## 17. Inspecting Logs and Correlating Across Hops

### 17.1. Logs at Origin

The lab configured:

~~~nginx
log_format trust_chain
    '$time_iso8601 '
    'client=$remote_addr '
    'peer=$realip_remote_addr '
    'xff="$http_x_forwarded_for" '
    'status=$status';
~~~

Meaning of the fields:

| Field | Purpose |
| --- | --- |
| client | Effective client address after the Real IP module. |
| peer | Direct TCP connection address before replacement. |
| xff | Actual XFF header received by origin. |
| status | Final HTTP outcome. |
| time | Timestamp used to correlate logs across hops. |

### 17.2. Correlating Logs

~~~bash
docker compose logs --tail=100 edge
docker compose logs --tail=100 proxy_b
docker compose logs --tail=100 origin
~~~

Match the same request by timestamp and URI. In production, add a request ID generated at the edge or a trusted gateway and propagate it across hops. Do not accept a request ID as a security identity if clients can pick or spoof it.

### 17.3. Do Not Arbitrarily Log Sensitive Headers

XFF is typically network metadata, yet it can disclose topology and internal addresses. Restrict log read permissions and retention. Never log all request headers, Authorization, Cookies, or tokens just to debug XFF.

## 18. Using the Restored Address for Access Control and Rate Limiting

Once the Real IP module is configured properly, Nginx can use `$remote_addr` or `$binary_remote_addr` for mechanisms relying on client IP.

Example rate limiting by client address:

~~~nginx
http {
    limit_req_zone $binary_remote_addr zone=per_client:10m rate=5r/s;

    server {
        listen 8080;

        location /api/ {
            limit_req zone=per_client burst=10 nodelay;
            proxy_pass http://application;
        }
    }
}
~~~

Example allowlist:

~~~nginx
location /internal/ {
    allow 192.0.2.0/24;
    deny all;

    proxy_pass http://internal_application;
}
~~~

These examples are safe only when:

- Requests traverse trusted proxies.
- The Real IP module trusts only the exact proxies.
- The edge proxy normalizes XFF.
- Clients cannot connect directly to origin to bypass edge.
- Allowlisted subnets are genuinely authorized subnets.

If the trust chain is wrong, rate limiting can be bypassed by changing XFF; allow/deny can permit the wrong client; logs can record false sources.

## 19. Common Configuration Mistakes

| Mistake | Consequence | How to Fix |
| --- | --- | --- |
| Not configuring set_real_ip_from | Nginx does not trust peers providing XFF | Declare exact proxy IPs/CIDRs. |
| Trusting 0.0.0.0/0 | Any client can spoof IP via header | Narrow trust list to managed proxies. |
| Edge preserves client-sent XFF | Spoofed values enter the trust chain | Overwrite XFF with `$remote_addr` at the trust boundary. |
| Internal proxy appends from untrusted peer | Chain may contain unnormalized data | Append only after an authenticated/normalized hop. |
| real_ip_recursive off in multi-proxy chain | Nginx may choose nearest proxy IP instead of client | Enable on when multiple trusted proxies must be skipped. |
| Missing a proxy IP in trust list | Nginx stops at that proxy and treats it as client | Add the exact proxy address appearing in XFF. |
| Trusting overly broad subnets | Untrusted workloads in subnet can spoof headers | Use /32 or smallest suitable CIDR. |
| Origin public/directly reachable | Clients bypass edge and upstream policies | Firewall/NetworkPolicy allowing only proxy connections. |
| Using `$proxy_add_x_forwarded_for` after Real IP changed `$remote_addr` | May append restored client to old XFF, creating duplicates | Overwrite XFF with `$remote_addr` if backend needs canonical client. |
| Using raw XFF for authorization | Clients can control trusted values | Use `$remote_addr` after trust chain or identity from auth service. |
| Not checking module presence | Nginx reports unknown directive | Check nginx -V and suitable package/module. |
| Not logging original peer | Hard to identify direct proxy and debug misconfig | Log both `$remote_addr` and `$realip_remote_addr`. |
| Trusting edge IP without restricting origin connections | Other peers may attempt direct access; headers still rejected but attack surface grows | Combine strict set_real_ip_from with network ACLs. |

## 20. Production Deployment Checklist

### Trust Boundary

- [ ] Identify every proxy actually on the request path.
- [ ] Know which proxy overwrites XFF and which proxies append.
- [ ] First edge strips untrusted client-sent XFF.
- [ ] Origin trusts only designated proxy IPs/CIDRs.
- [ ] Never trust the whole Internet or subnets containing untrusted clients.
- [ ] Origin accepts no direct connections from Internet clients.

### Nginx Real IP

- [ ] Confirm ngx_http_realip_module is present in the build/package.
- [ ] Configure set_real_ip_from accurately.
- [ ] Select the right real_ip_header.
- [ ] Enable/disable real_ip_recursive according to hop count and header order.
- [ ] Verify `$remote_addr` and `$realip_remote_addr`.
- [ ] Test both single-proxy and multi-proxy paths if architecture has both.

### Spoofing Tests

- [ ] Client sends one spoofed XFF through edge.
- [ ] Client sends multiple spoofed addresses through edge.
- [ ] Client accesses origin directly in lab with spoofed XFF.
- [ ] Test edge preserving header to observe failure.
- [ ] Test real_ip_recursive off to observe multi-hop discrepancy.
- [ ] Restore safe config and re-run tests successfully.

### Logging and Policy

- [ ] Log effective client address and original peer.
- [ ] Include request ID to correlate across hops.
- [ ] Rate limits and allow/deny use the restored address.
- [ ] Backends receive canonical headers validated by proxies.
- [ ] Never use raw XFF as authorization evidence.
- [ ] Logs are protected and contain no tokens/credentials.

## 21. Extension Exercises

### Exercise 1. Four-Proxy Chain

Extend the topology to client → edge → WAF → internal proxy → origin. Document XFF after each hop, the peer address at origin, and the required set_real_ip_from list.

### Exercise 2. Missing a Proxy in the Trust List

Remove the edge address from set_real_ip_from while keeping the internal proxy. Predict `$remote_addr` with real_ip_recursive on and explain why Nginx selects that address.

### Exercise 3. Recursive Off

Keep XFF containing client and edge, and set real_ip_recursive off. Send a request and explain how the result differs from recursive on.

### Exercise 4. Non-Normalizing Edge

Have edge pass client-sent XFF unchanged while the internal proxy still uses `$proxy_add_x_forwarded_for`. Observe the effective address at origin and explain how the client controls the outcome.

### Exercise 5. Direct-Origin Access

Attempt to connect to origin from a client outside the trust list. Then describe the firewall rules needed so only the internal proxy can connect to origin.

### Exercise 6. Rate Limit

Configure limit_req by `$binary_remote_addr`. Send multiple requests from the same client through edge and verify throttled requests. Then misconfigure the trust chain and analyze spoofing risk.

### Exercise 7. IPv6

Extend the lab so the client uses IPv6. Determine how to declare trusted IPv6 addresses/CIDRs and how to check whether XFF contains IPv4-mapped IPv6 addresses.

### Exercise 8. Multiple Clients Behind the Same NAT

Two clients egress through the same public NAT IP. Explain why origin sees only one network address and why XFF cannot replace user authentication mechanisms.

### Exercise 9. The Forwarded Header

Compare X-Forwarded-For with the RFC 7239 standardized Forwarded header. Explain why you must verify how providers generate headers and never assume Nginx automatically validates all forwarded headers.

Hands-on note: RFC 7239 Forwarded uses parameterized syntax such as `for=192.0.2.43;proto=https`, not a plain address list like XFF. The `real_ip_header` directive does not automatically convert Forwarded syntax into XFF; if information from this header is needed, normalize it at a trusted proxy or process it with a component that properly parses RFC 7239 syntax.

### Exercise 10. Audit and Traceability

Design a log format containing canonical client, original peer, request ID, hostname, and upstream. Point out which fields are security-relevant data and which serve only for investigation.

## 22. Self-Check Questions

1. What information is X-Forwarded-For used to pass?
2. Why can a client send a spoofed XFF itself?
3. What address is `$remote_addr` by default?
4. What does set_real_ip_from specify?
5. Which header does real_ip_header select?
6. Which address in XFF does real_ip_recursive off pick?
7. In which direction does real_ip_recursive on traverse the list?
8. Why must proxies appearing in the XFF chain also be trusted?
9. How does `$realip_remote_addr` differ from `$remote_addr`?
10. Should an edge proxy overwrite or append to client-sent XFF?
11. Under what conditions does an internal proxy use `$proxy_add_x_forwarded_for`?
12. Why is `set_real_ip_from 0.0.0.0/0` dangerous?
13. Why must origin block direct access from clients?
14. If edge is missing from the trust list, which address might Nginx select?
15. When is recursive off still appropriate?
16. Why is XFF not proof of identity authentication?
17. After the Real IP module, what does rate limiting by `$binary_remote_addr` mean?
18. Why should backends receive canonical XFF from origin?
19. When can `$proxy_add_x_forwarded_for` create duplicate addresses after Real IP replaces `$remote_addr`?
20. What should you check if Nginx reports unknown directive set_real_ip_from?

## 23. Deliverables After the Lab

Record:

- Proxy chain diagram and address of each hop.
- Compose file and the three Nginx configuration files.
- XFF table before/after each proxy.
- Normal request test results.
- Results when client sends single-address and multi-address spoofed XFF.
- Results when client accesses origin directly.
- Results when edge improperly preserves XFF.
- Results when real_ip_recursive is off.
- Logs proving `$remote_addr` and `$realip_remote_addr`.
- List of origin protection measures for production.

A lab passes when clients cannot alter the effective client address via self-sent XFF through edge; origin trusts only declared proxies; logs show both the canonical client and original peer; and direct origin access is blocked at the network layer in production architecture.

## 24. Key Takeaways

- XFF is proxy-transmitted metadata header; clients can send or modify it themselves.
- Do not treat XFF as a trusted client address without confirming the connecting peer is a trusted proxy.
- The first edge must normalize XFF from the actual peer address; do not preserve client-sent lists.
- Internal proxies append their peers only when the preceding upstream belongs to the trust chain.
- set_real_ip_from lists proxies permitted to supply replacement addresses; use the smallest appropriate IPs/CIDRs.
- real_ip_header selects XFF; real_ip_recursive on skips trusted proxies right-to-left to find the last untrusted address.
- real_ip_recursive off typically picks the last address in XFF; in a multi-proxy chain this can pick a proxy instead of the client.
- `$remote_addr` is the effective client address after Real IP; `$realip_remote_addr` keeps the original TCP peer.
- Origin must be protected so clients cannot bypass edge and upstream policies.
- Never trust 0.0.0.0/0 or subnets containing untrusted workloads/clients.
- After Real IP processing, use `$remote_addr` or `$binary_remote_addr` for access control/rate limiting; backends should receive canonical values.
- Do not use raw XFF for authorization or as proof of identity; combine with application authentication/authorization.
- Test normal requests, spoofed headers, direct-origin access, and misconfigurations to prove the trust boundary.

### Official References for Cross-Checking

- Nginx — Real IP module: https://nginx.org/en/docs/http/ngx_http_realip_module.html
- Nginx — Proxy module (`$proxy_add_x_forwarded_for`, proxy_set_header): https://nginx.org/en/docs/http/ngx_http_proxy_module.html
- Nginx — Limit Req module: https://nginx.org/en/docs/http/ngx_http_limit_req_module.html
- MDN — X-Forwarded-For: https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Forwarded-For
- RFC 7239 — Forwarded HTTP Extension: https://www.rfc-editor.org/rfc/rfc7239
- Docker Compose — Networking: https://docs.docker.com/compose/how-tos/networking/

IP addresses, subnets, image tags, and hostnames in the lab are illustrative only. Before production, verify platform-provided proxy IP ranges, normalize headers at the first trust boundary, restrict network paths to origin, and re-run spoofing tests after every load balancer or ingress change.
