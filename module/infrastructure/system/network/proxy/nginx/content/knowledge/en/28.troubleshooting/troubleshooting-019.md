# Using ss, dig, openssl, and tcpdump to Inspect Each Layer in Authorized Environments

## 1. Layer-by-Layer Diagnostics Instead of Guessing Errors

When a client cannot reach a website or API through Nginx, symptoms can look identical while root causes sit in entirely different layers: wrong DNS resolution, missing listening socket, failed TCP handshake, wrong TLS certificate selected, wrong HTTP virtual host matched, or Nginx unable to connect to the upstream. A single error page or timeout is never enough to pinpoint the failing layer.

Four tools—`ss`, `dig`, `openssl`, and `tcpdump`—supply evidence at different checkpoints:

- `dig` checks DNS answers from specific resolvers.
- `ss` shows listening sockets and TCP/UDP connection states on the local machine.
- `openssl s_client` checks TLS handshakes, SNI, certificates, and ALPN.
- `tcpdump` observes packets traversing an interface during the capture window.

Combining outputs by matching hostname, IP address, port, and timestamp isolates the fault before modifying configurations. This lesson uses network administration commands strictly inside environments you are authorized to inspect. Capture traffic only on systems you manage or have explicit owner authorization for; keep hosts, ports, durations, and capture storage tightly scoped.

This lesson belongs to the **Troubleshooting** chapter of the `NETWORK_PROXY_NGINX` module. The module practices Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; extending to caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnostics in front of backends.

### Learning Objectives

After this lesson, you will be able to:

1. Choose the right tool for DNS, socket, TCP, TLS, or packet layers.
2. Use `dig` to inspect A, AAAA, CNAME, TTL, and DNS response statuses.
3. Use `ss` to verify listeners, connection states, and socket queues.
4. Use `openssl s_client` to inspect SNI, certificates, hostname verification, and ALPN.
5. Use `tcpdump` with narrow filters to observe handshakes, resets, and retransmissions.
6. Distinguish client-to-Nginx connection errors from Nginx-to-upstream errors.
7. Diagnose inside the right network namespace/container.
8. Collect minimal evidence, protect sensitive data, and document reproducible results.

## 2. Layered Inspection Model

An HTTPS request through a reverse proxy typically follows this sequence:

```text
Client
  |
  | 1. DNS: hostname -> IP
  v
Resolver
  |
  | 2. TCP: client -> Nginx:443
  v
Nginx listener
  |
  | 3. TLS: SNI, certificate, ALPN
  v
HTTP virtual host / location
  |
  | 4. TCP or TLS to upstream
  v
Backend service
```

Each tool inspects one slice of the chain:

| Layer | Question | Primary Tools | Evidence |
|---|---|---|---|
| DNS | Which IP does hostname return? Which resolver was queried? | `dig`, `getent` | A/AAAA/CNAME, TTL, status |
| Socket | Is a process listening on the right address/port? | `ss` | `LISTEN`, process, port |
| TCP | Is the connection `SYN-SENT`, `ESTABLISHED`, or reset? | `ss`, `tcpdump` | Connection state, SYN/SYN-ACK/RST |
| TLS | Which certificate does SNI pick? Are chain/hostname valid? | `openssl s_client` | Certificate, verify result, ALPN |
| HTTP | Do Host/path/method hit the right route? | `curl`, access log | Status, headers, upstream fields |
| Upstream | Can Nginx connect to the backend? | `ss`, `tcpdump`, Nginx log | Peer sockets, packet flow, upstream status |

No single command replaces all layers. For example, `dig` returning the right IP does not prove port 443 is open; `ss` showing `LISTEN` does not prove firewalls permit remote clients; a clean TLS handshake does not prove HTTP routing is correct.

### 2.1. Preparing Data Before Running Commands

Record one specific failing request:

- Hostname accessed by the user.
- Expected IP of Nginx and upstream.
- Port and protocol: TCP/443, TCP/80, TCP/8080, or UDP.
- Scheme, path, method, and failure timestamp.
- Client IP or subnet authorized for testing.
- Which host, container, or pod runs Nginx.

In this lesson's examples:

| Component | Illustrative Value |
|---|---|
| Public hostname | `app.example.test` |
| Nginx IP | `10.20.0.10` |
| HTTPS listener | TCP/443 |
| Backend hostname | `api.internal.test` |
| Backend IP | `10.20.1.25` |
| Backend port | TCP/8080 |

Replace illustrative values with values from your authorized environment. Never assume `.test` hostnames or RFC 5737/RFC 1918 addresses represent real production hosts.

## 3. Checking DNS with dig

DNS resolves domain names to IP addresses or canonical names. When Nginx or a client connects to the wrong address, verify which resolver answered, which records returned, and how much TTL remains.

### 3.1. Checking A and AAAA

`A` records map hostnames to IPv4; `AAAA` records map to IPv6:

```bash
dig app.example.test A
dig app.example.test AAAA
```

Print only the answer section:

```bash
dig +noall +answer app.example.test A
dig +noall +answer app.example.test AAAA
```

An `A` answer looks like:

```text
app.example.test.  300  IN  A  10.20.0.10
```

`300` is the TTL in seconds in this example. Clients and resolvers can continue serving cached answers until TTL expires. Immediately after IP changes, different resolvers can briefly return mismatched answers.

Check both `A` and `AAAA`. A hostname can have a valid IPv4 address while IPv6 points to an old or unconfigured endpoint. IPv6-preferring clients fail while IPv4-only clients succeed.

### 3.2. Querying a Specific Resolver

By default `dig` uses the system's configured resolver. Query explicit resolvers to compare:

```bash
dig @10.20.0.53 app.example.test A
dig @10.20.0.53 app.example.test AAAA
dig @10.20.0.54 app.example.test A
```

Compare answers, TTLs, and statuses. If internal resolvers return private IPs while public resolvers return public IPs, that may be intentional split-horizon DNS. Never label either answer wrong without knowing which network and resolver the client/Nginx uses.

### 3.3. Checking CNAMEs and Resolution Chains

If the hostname is an alias:

```bash
dig +noall +answer app.example.test CNAME
dig +noall +answer edge.example.test A
```

Trace the entire CNAME chain and target records. Confirm the final hostname has valid `A`/`AAAA` records, TTLs align with cutover plans, and no alias loops exist.

### 3.4. Reading DNS Statuses

Print output including the status comment:

```bash
dig app.example.test A +noall +comments +answer
```

Common outcomes:

| Status | General Meaning | Investigation Direction |
|---|---|---|
| `NOERROR` | Query succeeded without DNS error; may or may not have answers | Inspect the answer section |
| `NXDOMAIN` | Queried name does not exist per answering DNS server | Check spelling, zone, and resolver |
| `SERVFAIL` | Resolver could not complete query | Check upstream DNS, DNSSEC, or zone |
| `Timeout` | No reply received within wait window | Check route/firewall to resolver, UDP/TCP 53 |

`NOERROR` with an empty answer section may be `NODATA`: the name exists yet lacks the requested record type. Distinguish this from `NXDOMAIN`.

### 3.5. Checking TCP DNS and the Application's Resolution Path

DNS usually uses UDP/53 yet can also use TCP/53. Test TCP when suspecting UDP drops or large responses:

```bash
dig +tcp @10.20.0.53 app.example.test A
```

`dig` queries DNS directly and skips `/etc/hosts`. To observe resolution via the application's OS resolver path, compare against:

```bash
getent ahosts app.example.test
```

Inside containers, run both commands inside the exact container/network namespace of the process under investigation. Host resolvers and container resolvers often differ.

`dig +trace` walks DNS delegation iteratively from root servers. Use it only when diagnosing delegation and authorized to query external/related DNS servers; it does not reflect caches or policies of the internal resolver your app actually queries.

## 4. Checking Sockets and Connection States with ss

`ss` displays current kernel sockets. It tells you whether Nginx opened its listener, what state upstream connections are in, and whether sockets are queuing.

### 4.1. Verifying TCP Listeners

List listening TCP sockets:

```bash
sudo ss -lntp
```

Options:

- `-l`: listening sockets only.
- `-n`: numeric addresses/ports without name resolution.
- `-t`: TCP.
- `-p`: show owning process if permissions allow.

Filter specifically for port 443:

```bash
sudo ss -lntp 'sport = :443'
```

Inspect both HTTP ports and backend ports:

```bash
sudo ss -lntp '( sport = :80 or sport = :443 or sport = :8080 )'
```

If no listener appears, check whether Nginx is running, whether `listen` binds the right address, whether reload succeeded, and whether another process holds the port. A listener bound to `127.0.0.1:443` accepts only loopback traffic; it is not equivalent to `0.0.0.0:443` or a specific interface IP.

For UDP listeners, such as DNS or a UDP service:

```bash
sudo ss -lunp
```

### 4.2. Reading Connection States

List TCP connections:

```bash
sudo ss -tan
sudo ss -tan state established
sudo ss -tan state syn-sent
sudo ss -tan state syn-recv
sudo ss -tan state time-wait
```

Common meanings:

- `LISTEN`: socket awaiting incoming connections.
- `SYN-SENT`: local host sent `SYN` and awaits a reply.
- `SYN-RECV`: local host received `SYN` and awaits handshake completion.
- `ESTAB`: established TCP connection.
- `TIME-WAIT`: kernel retaining post-close state per TCP rules.

Many `SYN-SENT` entries suggest outbound connections receive no reply. Persistent `SYN-RECV` entries can suggest clients failing to finish handshakes or asymmetric return paths. A high `TIME-WAIT` count alone does not prove an error; evaluate connection rates, workloads, and system limits.

### 4.3. Filtering Connections to Upstreams

Example locating TCP connections to backend `10.20.1.25:8080`:

```bash
sudo ss -tnp '( dst 10.20.1.25 and dport = :8080 )'
```

Find connections whose source or destination is port 8080:

```bash
sudo ss -tan '( sport = :8080 or dport = :8080 )'
```

If Nginx proxies upstream yet `ss` shows no matching sockets, check access/error logs and upstream config. Short-lived connections may open and close between `ss` snapshots; sample while reproducing requests or pair with packet captures.

### 4.4. Reading Recv-Q and Send-Q

`ss -lnt` prints `Recv-Q` and `Send-Q`. For listening sockets:

- `Recv-Q` is typically the number of completed-handshake connections waiting for the app to call `accept`.
- `Send-Q` indicates the configured listener backlog cap.

For established TCP sockets, `Recv-Q` shows received bytes unread by the application; `Send-Q` shows sent bytes unacknowledged by the remote peer. They are not HTTP request counts. Never use these two columns directly to conclude how many requests a backend is processing.

Inspect extended TCP info:

```bash
sudo ss -tin
```

Output can include RTT, retransmissions, congestion window, and other TCP metrics depending on kernel. Use them as supporting evidence for packet loss or network performance; never diagnose from a single field alone.

### 4.5. Limitations of ss

`ss` is a socket snapshot inside the current network namespace. It does not prove firewalls permit remote clients, verify TLS, or show HTTP routing. In containers, host sockets and container sockets inhabit separate namespaces. Run commands inside the right namespace or via platform tools for the matching pod/container.

## 5. Checking TLS with openssl s_client

Once TCP connects to a TLS port, the next step is verifying the TLS handshake. `openssl s_client` lets you specify target IP, SNI, ALPN, trusted CA, and hostname verification.

### 5.1. Checking SNI, Certificates, and Hostname Verification

Example checking an Nginx listener at `10.20.0.10:443`:

```bash
openssl s_client \
  -connect 10.20.0.10:443 \
  -servername app.example.test \
  -alpn h2,http/1.1 \
  -showcerts \
  -verify 5 \
  -verify_hostname app.example.test \
  -verify_return_error \
  -CAfile ci/certs/test-ca.crt \
  </dev/null
```

Key options:

- `-connect`: TCP IP/hostname and port to connect to.
- `-servername`: hostname sent in TLS SNI so the server picks the right config/certificate.
- `-alpn`: application protocols proposed by the client, e.g., `h2` and `http/1.1`.
- `-showcerts`: prints all certificates presented by the server in the handshake.
- `-verify_hostname`: verifies certificate identity matches the expected hostname.
- `-verify 5`: enables peer certificate verification with max chain depth 5 in this example.
- `-verify_return_error`: aborts with error if certificate verification fails.
- `-CAfile`: CA bundle used to verify the chain.

CA bundle paths vary by OS and image. Use your test CA in test environments; for public CAs, use standard OS trust stores or explicit CA paths. Never add insecure bypass options just to force tests to pass.

### 5.2. Reading Handshake Results

Check:

- Did the TLS handshake complete?
- Does the leaf certificate carry the right hostname/SAN?
- Is the certificate within its validity dates?
- Are the issuer and chain trusted by the client?
- Did ALPN negotiate `h2` or `http/1.1`?
- Do TLS version and cipher satisfy policy?

Common errors:

| Indicator | Possible Cause | Next Check |
|---|---|---|
| `Connection refused` | No listener or actively rejected | `ss` listener, firewall, bind address |
| Handshake failure / alert | Incompatible TLS version, cipher, client cert, or policy | TLS version, cipher, mTLS policy, error log |
| `Certificate verify failed` | Untrusted CA chain or missing intermediate | `showcerts`, CA bundle, chain |
| Hostname mismatch | SAN omits client's target hostname | `verify_hostname`, certificate |
| Certificate expired / not yet valid | Validity period or skewed system clock | `dates` and system clock |
| Wrong host certificate | Missing/wrong SNI or default TLS server selected | `server_name`, `-servername`, port 443 listener |
| ALPN does not select `h2` | Server/client lacks HTTP/2 support or advertisement | ALPN output, `curl` version, Nginx config |

A successful handshake does not prove HTTP virtual hosts or locations are right. `openssl s_client` checks the TLS layer; follow with `curl` using real hostnames, paths, and methods to verify HTTP.

### 5.3. Inspecting Certificate Files on the Nginx Host

If authorized to read configured certificate files:

```bash
openssl x509 \
  -in /etc/nginx/certs/app.example.test.crt \
  -noout -subject -issuer -dates -ext subjectAltName
```

Check expiration:

```bash
openssl x509 \
  -in /etc/nginx/certs/app.example.test.crt \
  -checkend 0 \
  -noout
```

`checkend` succeeds if the certificate stays valid longer than the specified seconds; `0` checks the current timestamp. Verify the private key is readable by Nginx and matches the certificate following organizational security procedures. Never print private keys to terminals, logs, or tickets.

To verify a chain against root and intermediate CAs:

```bash
openssl verify \
  -CAfile root-ca.pem \
  -untrusted intermediate-ca.pem \
  app.example.test.crt
```

Use the exact root and intermediates matching your system's PKI. A valid leaf certificate alone does not ensure the server sends the complete chain to clients.

### 5.4. Checking TLS to Upstreams

Nginx can accept HTTPS from clients and open HTTPS to backends. That creates two independent TLS sessions:

- Client → Nginx: Nginx's public certificate, public hostname SNI.
- Nginx → upstream: backend certificate, internal SNI/hostname, and internal CA.

Test the backend directly from Nginx's network namespace:

```bash
openssl s_client \
  -connect 10.20.1.25:8443 \
  -servername api.internal.test \
  -verify 5 \
  -verify_hostname api.internal.test \
  -verify_return_error \
  -CAfile /etc/nginx/ca/internal-root.pem \
  </dev/null
```

If Nginx uses HTTPS `proxy_pass`, inspect corresponding directives:

```nginx
upstream api_backend {
    server 10.20.1.25:8443;
}

location /api/ {
    proxy_pass https://api_backend;

    proxy_ssl_server_name on;
    proxy_ssl_name api.internal.test;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/internal-root.pem;
}
```

`proxy_ssl_server_name` enables sending SNI upstream; `proxy_ssl_name` sets the name used for SNI and certificate verification; `proxy_ssl_verify` enables peer certificate verification (defaults to `off`); `proxy_ssl_trusted_certificate` specifies trusted CAs. Check your Nginx version and actual TLS policies. Never leave certificate verification enabled with an empty CA bundle or disable verification permanently just to bypass errors.

### 5.5. SNI and HTTP Host Are Separate Checks

SNI travels during the TLS handshake before HTTP requests start. The HTTP `Host` header travels after the handshake. Therefore:

- `openssl s_client` with `-servername` tests SNI and certificate selection.
- `curl` with URL hostname and `--resolve` targets a specific IP while preserving the hostname for both SNI and `Host`.
- Adding a different `Host` header to `curl` reproduces SNI-vs-Host mismatch to verify virtual host routing policies.

Example:

```bash
curl -i \
  --resolve app.example.test:443:10.20.0.10 \
  --cacert ci/certs/test-ca.crt \
  -H 'Host: api.example.test' \
  https://app.example.test/healthz
```

Here SNI/certificate hostname is `app.example.test`, while HTTP `Host` is `api.example.test`. Define expected results according to your virtual host design rather than inferring from TLS handshakes alone.

## 6. Observing Packets with tcpdump

`tcpdump` captures packets crossing interfaces visible to the capture process. It reveals whether packets reach the host, whether TCP handshakes finish, whether `RST`/retransmissions occur, and whether return traffic comes back.

### 6.1. Selecting Interface and Capture Scope

List interfaces:

```bash
sudo tcpdump -D
```

On Linux, the `any` pseudo-interface observes across multiple interfaces:

```bash
sudo tcpdump -ni any -nn -c 100 'host 10.20.1.25 and tcp port 8080'
```

Options:

- `-i any`: listen across eligible Linux interfaces; on other OSes pick a specific interface.
- `-n` and `-nn`: disable hostname and service-name resolution; keep numeric IPs and ports.
- `-c 100`: stop after 100 packets.
- The filter restricts capture to traffic to/from the backend IP and TCP port 8080.

Narrower captures are easier to read. Avoid capturing all production interface traffic when inspecting a single upstream. Match the exact interface, host, port, and reproduction window.

### 6.2. Observing TCP Handshakes Only

Filter `SYN` packets:

```bash
sudo tcpdump -ni any -nn \
  'host 10.20.1.25 and tcp port 8080 and tcp[tcpflags] & (tcp-syn|tcp-ack) == tcp-syn'
```

Filter `RST` packets:

```bash
sudo tcpdump -ni any -nn \
  'host 10.20.1.25 and tcp port 8080 and tcp[tcpflags] & tcp-rst != 0'
```

You can also capture both client-facing listener and upstream traffic:

```bash
sudo tcpdump -ni any -nn \
  '(tcp port 443 or tcp port 8080) and host 10.20.1.25'
```

Adjust filters for actual client, Nginx, and backend addresses. With NAT, captures on opposite sides can display different source/destination IPs due to address translation.

### 6.3. Saving Captures to Files with Restricted Permissions

For offline analysis, create an admin-only directory:

```bash
sudo install -d -m 700 /var/tmp/nginx-debug
sudo tcpdump -ni any -nn -s 128 -c 200 \
  -w /var/tmp/nginx-debug/upstream.pcap \
  'host 10.20.1.25 and tcp port 8080'
```

`-s 128` caps saved bytes per packet—enough for many network/TCP header checks while truncating payloads or TLS handshake records. If full packets are required, `-s 0` captures full snapshot lengths; use only with explicit approval, clear purpose, and appropriate data protection controls.

Read the capture file:

```bash
sudo tcpdump -nn -r /var/tmp/nginx-debug/upstream.pcap
```

Bound packet counts and capture durations. Mode `700` blocks non-admin users from reading captures; delete or archive per approved retention policies once finished.

### 6.4. Interpreting Packet Trace Indicators

| Indicator | Possible Meaning | Next Step |
|---|---|---|
| Repeated `SYN` with no `SYN-ACK` | Dropped packets, bad route, firewall/ACL block, or unresponsive host | Capture at both ends, check routes and firewalls |
| `SYN` followed by `RST` from target | Port not listening or target actively rejecting | `ss` listener, service state, firewall reject rules |
| `SYN`, `SYN-ACK`, `ACK` complete | TCP established | Inspect TLS or application protocol |
| Client sends `ClientHello`, receives TLS alert | Incompatible TLS policy, SNI, cert/client-auth, or protocol | `openssl s_client` and Nginx error log |
| Retransmissions or delayed `ACK`s | Packet loss, congestion, path, or MTU issues | Compare dual-end captures, `ss -ti`, and network metrics |
| Nginx sends `SYN` upstream with no reply | Nginx sees no TCP reply from backend/path | Capture at backend, inspect routes, ACLs, listeners |
| Backend sends response yet client misses it | Return path, resets, timeouts, or proxy/client close | Compare two capture points and error/access logs |

A packet trace reflects only what that specific interface sees. Missing packets might mean wrong interface, wrong namespace, wrong filter, or traffic traversing another path. Never conclude "no packet existed" from a single capture point.

### 6.5. Limitations When Capturing HTTPS

`tcpdump` reveals addresses, ports, sizes, timestamps, and partial TLS handshake metadata. HTTPS application payloads are encrypted. In TLS 1.3, most handshake messages after `ServerHello`—including certificates—are also encrypted; you cannot read certificates in cleartext from ordinary packet traces.

Use `openssl s_client` to inspect certificates, verify results, and ALPN. Use Nginx error logs to inspect handshake failures. Avoid full-payload captures if you only need TCP handshake or retransmission verification.

### 6.6. UDP and DNS

To inspect DNS queries to a resolver:

```bash
sudo tcpdump -ni any -nn -c 50 \
  'host 10.20.0.53 and port 53'
```

DNS normally uses UDP yet can fall back or be configured for TCP. Verify outbound queries, returning responses, source/destination ports, and query-response latency. If queries leave the host with no reply, capture at the resolver or next network hop to pinpoint where packets drop.

### 6.7. Capturing at Both Ends to Locate Packet Drops

When Nginx cannot reach a backend, if authorized, capture simultaneously at:

1. Nginx's network namespace.
2. The backend's interface.
3. Intermediate firewall/load balancer checkpoints if network teams have visibility.

Compare timestamps, source/destination IPs, ports, TCP sequence/ack numbers, and retransmissions. If Nginx sends `SYN` yet the backend sees nothing, the fault lies along the path or capture filter. If the backend sees `SYN` and sends `SYN-ACK` yet Nginx sees nothing, inspect return routes, stateful firewalls, or NAT.

Do not compare raw timestamps across hosts unless clocks are synchronized; clock skew makes packet ordering look wrong. Use NTP/chrony or relative intra-trace offsets when needed.

## 7. Nginx Investigation Workflow from Client to Upstream

A solid workflow preserves the failing request and verifies each segment of the path. Changing multiple configs simultaneously destroys evidence and obscures which edit caused the result.

### Step 1: Record the Request and Timestamp

Record hostname, scheme, path, method, port, client IP, and timestamp. Keep any request ID to locate matching access/error log entries. Clarify whether you are testing client → Nginx or Nginx → upstream; both legs can have distinct DNS, ports, and TLS policies.

### Step 2: Check DNS in the Exact Environment

Use `dig` against the resolver actually used by the host/container; inspect both `A` and `AAAA`. Compare with `getent` to inspect system resolver outcomes. If Nginx uses an upstream hostname, query from Nginx's network namespace or matching resolver rather than an admin laptop.

If Nginx targets static upstream IPs, DNS is not on that backend leg; proceed directly to route/socket checks.

### Step 3: Verify Listeners and Connection States

On Nginx:

```bash
sudo ss -lntp '( sport = :80 or sport = :443 )'
sudo ss -tan state established
```

On the backend:

```bash
sudo ss -lntp 'sport = :8080'
```

Confirm owning process, bind address, and port. If the backend binds only `127.0.0.1:8080` while Nginx lives in another container, Nginx cannot connect over the container network address as intended. Check sockets at both ends.

### Step 4: Check TLS at Both Ends

For client → Nginx, connect to the Nginx IP sending the public hostname SNI. For Nginx → HTTPS upstream, connect to the backend IP/port sending the internal SNI. Inspect hostname, chain, validity dates, and ALPN. If TCP succeeds yet TLS fails, read Nginx error logs and `openssl` output before changing ciphers or certificates.

### Step 5: Capture Packets When Wire Evidence Is Needed

Only when authorized to capture, use narrow host and port filters. For Nginx → backend, capture inside Nginx's network namespace and compare against the backend. Confirm whether `SYN` reaches the backend, whether `SYN-ACK` returns, and whether `RST` or retransmissions occur.

### Step 6: Re-Send HTTP Requests and Correlate Logs

Use `curl` with exact hostname, SNI, path, and method. Example testing HTTPS to a specific Nginx IP:

```bash
curl -v \
  --resolve app.example.test:443:10.20.0.10 \
  --cacert ci/certs/test-ca.crt \
  https://app.example.test/api/health
```

Cross-reference status, response headers, and access logs. For reverse proxies, check:

- `$upstream_addr`: peer Nginx called.
- `$upstream_status`: status returned by backend.
- `$upstream_connect_time`: time to establish upstream connection.
- `$upstream_header_time`: time until upstream response headers arrive.
- `$upstream_response_time`: time to receive upstream response.

If `$upstream_addr` is empty or upstream status is missing, the request may not have reached the backend or was handled locally; combine error logs and config to confirm.

### Step 7: Change One Factor and Re-Test

Backed by evidence, fix the exact faulty layer. Wrong DNS record → fix DNS; wrong listener bind → fix `listen`; wrong certificate/SNI → fix TLS config; wrong upstream port → fix upstream. Run `nginx -t` before reloading and re-send the original request. Record before/after results and test adjacent routes to catch regressions.

## 8. Diagnosing Inside Containers and Network Namespaces

Network commands must execute from the right vantage point. Containers isolate network namespaces; `127.0.0.1` inside a container refers to that container's loopback, not the host or sibling containers.

### 8.1. Identifying Where Nginx Actually Runs

If Nginx runs in Docker, inspect processes and container network namespaces via container tooling. If the image has `ss`/`dig`/`openssl`/`tcpdump`, run them inside the container. Minimal images often omit these tools; never install extra packages into production containers unless approved.

With Linux admin privileges, use `nsenter` to run tools inside a process's network namespace:

```bash
sudo nsenter -t 12345 -n ss -lntp
sudo nsenter -t 12345 -n dig api.internal.test A
```

Replace `12345` with the target process/container PID. Host PIDs and in-container PIDs differ; verify PID and privileges before running.

Note: `-n` enters only the network namespace, not the mount namespace or the `/etc/resolv.conf` visible inside the container. Thus `dig` above mirrors container resolution only if host and container share DNS config. When DNS configs differ, run `dig` via `docker exec`/`kubectl exec` inside the container or enter the matching namespace/mount context per admin policy.

### 8.2. Privileges Required for tcpdump

`tcpdump` normally requires root or `CAP_NET_RAW`; interface operations may need additional system privileges. In Kubernetes/container platforms, granting capabilities or launching ephemeral debug containers must follow policy and admin approval.

Never enable `privileged` mode or grant all capabilities merely for convenient debugging. Request minimal privileges, scoped briefly to the exact pod/interface. Without capture privileges, rely on logs, `ss`, metrics, or ask network administrators to capture at authorized checkpoints.

### 8.3. Differences Between Loopback and Service Discovery

When Nginx runs in an edge container and the backend runs in another container:

- `127.0.0.1:8080` points to the edge container itself.
- Use the backend's service DNS name and exposed port on the shared network.
- Container DNS can differ from host DNS.
- Host port mappings are not necessarily addresses sibling containers should target.

When `dig hostname` succeeds on the host yet fails inside the Nginx container, inspect DNS search domains, resolvers, Docker/Kubernetes service discovery, and namespaces.

## 9. Symptom and Inspection Direction Table

| Symptom | Evidence to Look For | Layer to Inspect |
|---|---|---|
| Hostname fails to resolve | `NXDOMAIN`, `SERVFAIL`, timeout, or wrong A/AAAA | `dig`, resolver, zone, DNS route |
| Client gets `connection refused` | No `LISTEN` or `RST` sent | `ss`, bind address, service/firewall |
| Client times out pre-TLS | Repeated `SYN`, zero `SYN-ACK` | Dual-end `tcpdump`, routes, ACLs/firewalls |
| Nginx listens yet clients cannot reach | Listener bound to loopback/private IP or packets never reach host | `ss`, interfaces, routing, security groups |
| TLS returns wrong certificate | Wrong SNI or default TLS server selected | `openssl -servername`, `server_name` |
| TLS verify fails | SAN, expiry, CA chain, or system clock | `openssl s_client`/`x509`/`verify` |
| TLS succeeds yet HTTP returns 404 | Virtual host, location, URI, or backend route | `curl`, access log, upstream logs |
| Nginx reports `upstream timed out` | Slow TCP/TLS upstream or backend unresponsive | `ss`, `tcpdump`, error log, upstream timings |
| Nginx reports `connect() failed (111: Connection refused)` | Backend not listening on IP/port or rejecting | `ss` on backend, routes, firewalls |
| Nginx reports `no route to host` | Route or network policy blocks peer | `ip route`, `ss`, `tcpdump`, firewalls |
| Nginx reports `upstream SSL certificate verify error` | Invalid backend CA, hostname/SNI, or chain | `openssl` to backend, `proxy_ssl_*` |
| DNS is right yet Nginx uses old IP | Resolver cache/TTL or worker/runtime mismatch | `dig` per resolver, Nginx resolver config, reload/cache |
| Only some clients fail | IPv4/IPv6, differing DNS resolvers, routes, or source ACLs | `dig` A/AAAA, `ss`, dual-point `tcpdump` |

Error wording varies by OS and version. This table guides where to look; confirm with live command output and logs.

## 10. Lab: Tracing an HTTPS Request Through Nginx to an Upstream

This lab uses illustrative addresses. Run in staging/lab or an environment you are authorized to administer. Never run captures against third-party systems.

### 10.1. Checking DNS

From both the client host and Nginx's environment, query:

```bash
dig +noall +answer app.example.test A
dig +noall +answer app.example.test AAAA
dig +noall +answer api.internal.test A
```

Record IPs and TTLs. If backend hostnames resolve only internally, external client machines will not see those records.

### 10.2. Checking Nginx and Backend Listeners

On Nginx:

```bash
sudo ss -lntp 'sport = :443'
```

On the backend:

```bash
sudo ss -lntp 'sport = :8080'
```

Verify owning processes and bind addresses. If Nginx and backend inhabit separate namespaces, verify the service IP/port Nginx actually targets.

### 10.3. Checking Client-Facing TLS

From an authorized test machine:

```bash
openssl s_client \
  -connect 10.20.0.10:443 \
  -servername app.example.test \
  -alpn h2,http/1.1 \
  -verify_hostname app.example.test \
  -verify_return_error \
  -CAfile ci/certs/test-ca.crt \
  </dev/null
```

Record TLS version, verify result, certificate, and ALPN. On failure, inspect SNI, certificate chain, hostname, and TLS policy.

### 10.4. Briefly Capturing Upstream Connections

On Nginx, if authorized to capture:

```bash
sudo tcpdump -ni any -nn -c 100 \
  'host 10.20.1.25 and tcp port 8080'
```

In another terminal, send a request through Nginx to generate traffic. Observe `SYN`, `SYN-ACK`, `ACK`, and bidirectional data. Stop once sufficient evidence is collected; never leave captures running indefinitely.

If saving capture files for offline inspection, use a restricted-permission directory and an appropriate `snaplen` per policy. Delete capture files once finished unless retention policy requires keeping them.

### 10.5. Sending Requests and Correlating Nginx Logs

```bash
curl -v \
  --resolve app.example.test:443:10.20.0.10 \
  --cacert ci/certs/test-ca.crt \
  https://app.example.test/api/health
```

Correlate the request timestamp with access/error logs. If Nginx proxies to the backend, confirm upstream address, status, and timings. If client-facing TLS succeeds yet the upstream times out, focus on the Nginx → backend leg; stop altering public certificates unless client-facing TLS shows concrete errors.

### 10.6. Concluding the Lab

Stop `tcpdump`, delete temporary capture files per policy, shut down any test fixtures you started, and remove test configurations you own. If modifying Nginx, run `nginx -t` before reloading. Never stop services, delete files, or alter firewalls in shared environments.

## 11. Safety Principles and Evidence Quality

- Inspect only hosts, subnets, ports, and systems you are authorized to administer.
- Define target scope and time windows before running `tcpdump`.
- Use narrow filters and packet count limits; never run long-lived captures across all interfaces.
- Prefer header/metadata captures when only TCP inspection is needed.
- Full packet captures can contain cleartext HTTP payloads, cookies, tokens, or personal data. Protect files with strict permissions, encryption in transit/at rest, and retention limits.
- Never paste `.pcap` files, private keys, `Authorization` headers, or sensitive payloads into public tickets/logs.
- Never use `tcpdump` expecting to read HTTPS payloads; payloads are encrypted and captures do not replace `openssl` TLS checks.
- Record exact commands, interfaces, filters, timestamps, namespaces, and IPs/ports in reports so others can reproduce findings.
- If lacking capture privileges, never escalate privileges or enable privileged mode; ask network administrators to perform authorized captures.

## 12. Self-Check Exercises

1. **DNS:** `dig` returns `NXDOMAIN` for a hostname. What should you check first?  
   **Answer:** Spelling, zone, and queried resolver; compare internal vs. public resolvers if split-horizon DNS applies.

2. **A/AAAA:** The `A` record is right yet clients still time out. Why check `AAAA`?  
   **Answer:** Clients may prefer IPv6 and connect to a stale or unconfigured `AAAA` address.

3. **Listeners:** `ss` shows nothing in `LISTEN` on port 443. What should be verified?  
   **Answer:** Nginx process state, `listen` directives, bind addresses, reload status, and port conflicts.

4. **SYN-SENT:** Multiple upstream sockets stuck in `SYN-SENT` suggest what?  
   **Answer:** Host sent `SYN` without receiving replies; check routes, ACLs/firewalls, backend listeners, and dual-end packet captures.

5. **SNI:** Why does `openssl s_client` need `-servername`?  
   **Answer:** To transmit TLS SNI and verify which certificate/server config is chosen for that hostname.

6. **Hostname verification:** Does a successful TLS handshake prove the certificate is valid for the hostname?  
   **Answer:** No. Verify chain and hostname explicitly, e.g., `-verify_hostname` with trusted CA and `-verify_return_error`.

7. **ALPN:** Does ALPN selecting `h2` prove the API route works?  
   **Answer:** No. It only confirms application protocol negotiation; still send HTTP requests and verify status/routes.

8. **RST:** `tcpdump` sees `SYN` followed by `RST` from the destination IP. What should you check?  
   **Answer:** Listeners, ports, service state, and firewall rules rejecting connections.

9. **Missing packets:** `tcpdump` sees no `SYN`. Does that prove the client never sent `SYN`?  
   **Answer:** No. You may be capturing on the wrong interface, namespace, filter, or observation point.

10. **Capture scope:** Why must `tcpdump` scope and duration be tightly bounded?  
    **Answer:** Packet captures can expose sensitive payloads; capture only authorized traffic and store per policy.

## 13. Checklist and Official References

Before concluding an Nginx network incident, verify:

- [ ] Recorded hostname, IP, port, scheme, path, method, and timestamp.
- [ ] Queried both `A` and `AAAA` from the right resolver/environment.
- [ ] Distinguished `NXDOMAIN`, `NODATA`, `SERVFAIL`, and timeouts.
- [ ] Compared host vs. container DNS resolvers when applicable.
- [ ] Confirmed listeners via `ss` and checked bind addresses.
- [ ] Checked connection states and `Recv-Q`/`Send-Q` in context.
- [ ] Checked sockets on both Nginx and upstream.
- [ ] Verified TLS with accurate SNI, hostname, and CA.
- [ ] Checked certificate validity, SANs, chain, and ALPN.
- [ ] If upstream uses TLS, verified `proxy_ssl_server_name`/`name`/`verify`/`trusted_certificate`.
- [ ] `tcpdump` captured only required host/port/interface in an authorized environment.
- [ ] Distinguished unanswered `SYN`, `RST`, and completed TCP handshakes.
- [ ] Captured at both ends when isolating packet drops.
- [ ] Understood packet capture limits on HTTPS/TLS 1.3 payloads.
- [ ] Correlated packet traces with access/error logs and upstream timings.
- [ ] Protected capture files and deleted them per retention policy.
- [ ] Re-tested with the original request after fixing.

Official references:

- [iproute2 — ss manual](https://man7.org/linux/man-pages/man8/ss.8.html): sockets, states, and filters.
- [ISC BIND — dig manual](https://bind9.readthedocs.io/en/latest/manpages.html#dig-dns-lookup-utility): DNS lookups and `dig` flags.
- [OpenSSL — s_client](https://docs.openssl.org/3.0/man1/openssl-s_client/): TLS handshakes, SNI, ALPN, and certificate verification.
- [OpenSSL — x509](https://docs.openssl.org/3.0/man1/openssl-x509/): inspecting certificate attributes and expiration.
- [tcpdump manual](https://www.tcpdump.org/manpages/tcpdump.1.html): interfaces, packet filters, `snaplen`, and capture files.
- [Nginx — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): upstream proxying, TLS proxying, and related variables.
- [Nginx — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html): TLS listeners and certificates.

**Key takeaway:** Inspect in sequence: `DNS → socket/TCP → TLS → HTTP/upstream`. `dig` shows what resolvers return; `ss` shows sockets in the active namespace; `openssl` verifies handshakes, SNI, and certificates; `tcpdump` reveals how far packets travel and whether replies return. Gather evidence within authorized boundaries, correlate logs, and edit only the identified faulty layer.
