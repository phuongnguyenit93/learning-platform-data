# Connection Opening, Authentication, and TLS Setup Overhead

A query might take only a few milliseconds to execute, yet the application still responds slowly if every request must create a new connection to the database. Before sending SQL, a client typically has to resolve the hostname, establish TCP, negotiate TLS, exchange protocol information, authenticate its identity, and initialize a session. Each step can incur network round trips (RTT), CPU work, cryptographic operations, or waits on authentication services. When requests are short and high-frequency, connection setup overhead can exceed query execution time.

This lesson belongs to the **Connectivity and Network** chapter of the **DATABASE_PERFORMANCE** module. The **DATABASE_PERFORMANCE** module trains database performance optimization methods based on load measurement, execution plans, statistics, and data access mechanisms; its content covers index design, SQL improvement, transaction contention identification, I/O bottlenecks, memory, and verifying results after tuning. Understanding connection opening, authentication, and TLS overhead helps distinguish setup latency from query latency, design an appropriate connection pool, and keep transport security intact while verifying performance with metrics.

## 1. What steps must a database connection perform?

When an application creates a new physical connection, the general path typically consists of the following steps:

1. Resolve the hostname to an IP address, if the client uses a hostname.
2. Open a socket and establish a TCP connection to the database or proxy endpoint.
3. Negotiate TLS if the connection is protected by TLS.
4. Exchange database protocol startup messages and client/server capabilities.
5. Authenticate the client, which may include certificate verification, password, challenge-response, or token validation.
6. Create a session and apply initial attributes such as database, schema, role, timezone, encoding, isolation, or session options.
7. Only then can the client send SQL statements within the ready session.

Not every driver or DBMS executes these steps in the exact order above. Some protocols send a startup message before initiating TLS; some use a proxy or service mesh; DNS may already be cached; TLS may be resumed; authentication may rely on certificates or integrated mechanisms. The following diagram shows common components, not a mandatory standard:

```text
Application / driver
       |
       v
DNS / endpoint discovery
       |
       v
TCP connect
       |
       v
TLS negotiation (if enabled)
       |
       v
Database protocol startup
       |
       v
Authentication / authorization
       |
       v
Session initialization
       |
       v
Connection ready to receive SQL
```

A connection pool holds physical connections that have completed these steps so many requests can borrow and return them. Therefore, requests using an existing connection typically avoid most setup overhead, although they may still have to wait to acquire a connection from the pool or wait for the DB to process work.

## 2. Cost of each phase

### 2.1. DNS and endpoint discovery

If the connection string uses a hostname, the client or network library needs to resolve the name to an IP. Resolution time depends on the DNS resolver, cache, search domains, number of records, DNS failover, and the network environment. A lookup can be very fast when the cache is valid, but can be slow on a cache miss or when the resolver has issues.

In cloud environments, endpoint discovery can also involve service discovery, load balancers, DNS-based failover, or fetching addresses from dynamic configuration. If the application opens new connections continuously, lookup and discovery can become a recurring cost.

You should not work around this by hard-coding IPs if endpoints can change during failover or scaling. Measure DNS lookup time, determine the TTL and cache behavior of the runtime, driver, and resolver, and check whether the application is re-resolving the hostname too frequently.

### 2.2. TCP handshake

TCP typically requires a three-way handshake to establish connection state between client and server:

```text
Client                         Server
  | -------- SYN -------------> |
  | <----- SYN + ACK ----------- |
  | -------- ACK -------------> |
  |                              |
  |       TCP established        |
```

Under simple conditions, this process requires roughly one RTT between both ends, excluding processing time, retransmission, congestion, routing, or proxies. One RTT is the round-trip time of a packet between the client and the endpoint, not SQL execution time.

When the client is far from the database, RTT can be significantly larger. For example, if RTT is 35 ms, the TCP handshake alone can consume roughly one network round trip. If TLS and the database protocol subsequently require multiple exchanges, new connection setup time can reach tens or hundreds of milliseconds before the first SQL statement.

The TCP handshake can also be affected by SYN retransmissions, packet loss, firewall inspection, load balancers, and connection tracking. If socket opening time has high p95/p99 tails, inspect network telemetry and the server accept queue rather than looking only at query time.

### 2.3. TLS handshake

TLS protects confidentiality, integrity, and endpoint authentication on the wire. During the handshake, client and server negotiate the protocol version/cipher suite, exchange keys, verify the server certificate, and derive session keys. With mutual TLS (mTLS), the server also requests a client certificate to authenticate the client at the TLS layer.

The TLS handshake can incur one or more additional RTTs depending on the TLS version, handshake mode, resumption, client authentication, and how the database protocol initiates TLS. TLS 1.3 generally shortens the full handshake compared to TLS 1.2; session resumption can reduce the cost further. You should not assume a fixed RTT count for all connections because protocols, networks, ciphers, certificate chains, and resumption mechanisms differ.

TLS also consumes CPU for cryptographic operations, especially when creating very many new connections. For long-lived connections with high throughput, data encryption/decryption cost must also be accounted for, even though modern hardware can accelerate it via CPU instructions or offload.

### 2.4. Database protocol startup and authentication

Once the transport is ready, client and server exchange database protocol messages. These messages may include database name, user, application name, encoding, capability flags, startup parameters, authentication challenge, and authentication result.

Authentication can be based on:

- Username/password or challenge-response.
- SCRAM or similar mechanisms, avoiding sending plaintext passwords over the protocol.
- Client certificates or mTLS.
- Kerberos, GSSAPI, LDAP, or centralized identity services.
- Short-lived tokens/IAM authentication in some cloud services.
- Socket peer credentials or local authentication mechanisms depending on the OS.

Some mechanisms require additional round trips to exchange challenge/response messages or contact an identity provider. Certificate checks, token signing/validation, DNS for the identity service, and network latency to the identity provider can all affect connection creation time.

Successful authentication does not mean the client is permitted to access every object. Authorization, role mapping, default schema, and session setup can also incur work before the first query or on first access.

### 2.5. Session initialization

After authentication, the driver or pool may set session attributes such as:

- Default database/catalog and schema.
- Role or search path.
- Timezone, date format, locale, and encoding.
- Isolation level or transaction defaults.
- Autocommit, statement timeout, and application name.
- Session variables, temporary objects, or optimizer options.

If the application sends multiple `SET` commands on every connection borrow, this time can become a recurring overhead. A pool can often retain an already configured session or run a reset procedure when returning a connection. However, session state must be strictly managed so state from a previous request does not leak into the next request.

## 3. Estimating the impact of RTT

Setup cost can be modeled as the sum of the durations of each phase:

```text
T_connect ≈ T_DNS
          + T_TCP
          + T_TLS
          + T_protocol
          + T_auth
          + T_session
```

This is an analytical model, not a strict independent additive formula. Some steps may overlap, be cached, or occur via a proxy; other phases may require multiple sequential RTTs.

Hypothetical example:

| Component | Illustrative duration |
|---|---:|
| DNS cache miss | 4 ms |
| TCP handshake | 25 ms |
| TLS handshake | 30 ms |
| Database startup and authentication | 20 ms |
| Session initialization | 6 ms |
| Approximate total | 85 ms |

If the subsequent query takes only 4 ms, total time for the first request can be dominated by connection setup. These figures are illustrative only; do not use them as benchmarks for real systems.

### 3.1. Sequential RTTs matter more than step count

A CPU processing step taking 2 ms can have less impact than a 40 ms network exchange. If the handshake requires multiple sequential RTTs, total time grows with network latency. Therefore, placing a database in a different region from the application can make connection setup much more expensive than a co-located network deployment.

### 3.2. Connection setup is not included in query execution time

Some tools only measure SQL time after the connection is ready. In that case, query latency might be 5 ms while request latency is 100 ms due to opening a new connection. Conversely, application-tier APM tools may record the entire time spent obtaining a connection, leading analysts to mistake pool wait or handshake overhead for query execution.

Identify the boundaries of each timer: DNS, TCP connect, TLS, authentication, pool acquisition, statement execution, and result transfer. Only by isolating these phases can you choose the right optimization.

## 4. How does connection pooling reduce setup overhead?

A connection pool maintains a set of physical connections to the DB or proxy. When a request needs the DB, the application borrows an established connection, executes its transaction, and returns it to the pool. The next request can reuse the same connection.

```text
Request A ---- borrow ----> Connection 1 ---- execute ---- return
Request B ---- borrow ----> Connection 1 ---- execute ---- return
Request C ---- borrow ----> Connection 2 ---- execute ---- return

Pool maintains physical connections with TCP/TLS/auth already completed.
```

Benefits:

- Avoids repeating TCP/TLS handshakes for every request.
- Reduces the frequency of authentication and session initialization.
- Reduces CPU usage for cryptography and database connection startup.
- Reduces connection churn and the number of socket opens/closes.
- Can limit DB session count and throttle concurrency.
- Reduces tail latency when requests are short and the DB is distant from the application.

A pool does not eliminate all connection overhead. The application can still wait for an available connection; the pool must validate failed connections, create replacements, reset sessions, and maintain connections over time. If the pool is too small, queue wait increases; if too large, the DB can face pressure from too many sessions and concurrent queries.

### 4.1. Connection lifecycle in a pool

A connection typically transitions through these states:

1. **Create:** open TCP, TLS, protocol startup, and authentication.
2. **Idle:** ready in the pool, waiting for a request to borrow it.
3. **Borrowed/in use:** actively used by a request or transaction.
4. **Return:** application completes work and returns the connection.
5. **Reset/validate:** pool checks state, rolls back any open transaction, resets session if needed, and verifies the connection is alive.
6. **Retire:** discards old, faulty, or expired connections; creates new connections as replacements.

If the application fails to return connections when finished, the pool can exhaust even while the DB is healthy. If resetting too much state requires multiple round trips, return/borrow overhead can become significant. Lifecycle settings must be configured according to the driver and framework.

### 4.2. Pool acquisition time differs from connection creation time

Two metrics must be separated:

- **Connection creation time:** time to create a new physical connection, including setup steps.
- **Pool acquisition time:** time a request waits to borrow a connection from the pool.

A fast pool hit can coexist with high creation time without affecting every request. When the pool runs out of connections, acquisition time can spike even if no new connection is created. If a dashboard only shows "time to get connection", you need to know whether it reflects new creation or pool waiting.

## 5. Choosing connection pool size

There is no single optimal pool size for every application. Size must balance useful concurrency against the database's processing capacity.

If the pool is too small:

- Requests wait for connections even when the DB still has capacity.
- Pool acquisition p95/p99 increases.
- Application throughput can be bottlenecked by available connection count.
- One long-running transaction can hold a connection and force short requests to wait.

If the pool is too large:

- The DB has more active or idle sessions than necessary.
- Each session can consume memory and metadata.
- Many concurrent queries can compete for CPU, I/O, locks, and memory grants.
- Context switching, queueing, and contention can increase.
- A connection storm during restart or failover can overload the DB.

### 5.1. Calculate total pool size across all instances

Suppose an application has 12 instances, each configured with a max pool of 30 connections. The theoretical total limit is:

```text
12 instances × 30 connections = 360 connections
```

If there are also workers, batch processes, migrations, monitoring, admin tools, and other services, total session count can be much higher. Pool size must be calculated system-wide, not by looking at a single instance.

### 5.2. Based on concurrency and connection hold time

Little's Law can be used to estimate the average number of busy connections:

```text
Busy connections ≈ completed transactions/sec
                    × average connection hold time (sec)
```

For example, 200 transactions/sec with each transaction holding a connection for an average of 0.05 seconds:

```text
200 × 0.05 = 10 average busy connections
```

This number does not mean the optimal pool size is 10. You must account for variance, p95/p99 hold time, bursts, batch jobs, headroom, long transactions, and DB concurrency limits. The formula only helps estimate average load.

### 5.3. Pool size is not the optimal number of DB workers

Connections can be idle, waiting on locks, or waiting on I/O. Increasing pool size increases the number of sessions capable of submitting work, but does not increase CPU cores, IOPS, or log flush capacity. If the DB saturates at 40 active transactions, increasing the pool from 80 to 300 may only create a deeper queue.

Observe active sessions, runnable workers, wait events, CPU, I/O, lock waits, and pool wait time to determine whether the pool is throttling properly or generating excessive concurrency.

## 6. Authentication: security and performance

Authentication is the step that verifies a client has a valid identity. Its cost and characteristics depend on the chosen mechanism.

### 6.1. Username/password

The client sends credentials over the database protocol. When TLS is used properly, credentials are protected in transit. The server verifies credentials against an internal mechanism or configured identity source.

Do not store plaintext passwords in source code, logs, or committed connection strings. Use a secret manager, controlled environment injection, or an appropriate credential mechanism. Password rotation can cause new connections to fail if secrets in the application and DB are not updated in sync.

### 6.2. Challenge-response and SCRAM

Some mechanisms do not send raw passwords and instead use challenge-response, nonces, and secret-based proofs. This may require additional round trips and cryptographic computations. For example, PostgreSQL supports SCRAM-SHA-256 in modern versions; client and server must be compatible.

Authentication cost is usually smaller than TCP/TLS setup over high-RTT networks, but when creating thousands of connections simultaneously, CPU and round-trip overhead can become significant.

### 6.3. Kerberos/GSSAPI or LDAP

Integrated authentication may depend on a KDC, directory service, or identity provider. The client may use an existing ticket or need to acquire/renew credentials. If the identity service is distant, DNS and network latency to it can increase connect time.

When diagnosing, separate DB authentication time from time spent contacting the identity provider. Do not downgrade authentication security just to benchmark faster if production requires that mechanism.

### 6.4. Certificate authentication and mTLS

In mTLS, both client and server authenticate using certificates during the TLS handshake. You must verify the certificate chain, hostname/SAN, validity period, trust store, key usage, and rotation. Certificate verification can consume CPU and may trigger revocation checks depending on configuration, while the benefit is binding client identity to cryptographic credentials.

Expired certificates or untrusted CA chains commonly cause connection failures before any SQL is sent. Monitor certificate expiration and test rotation in a staging environment.

### 6.5. Token/IAM authentication

Some cloud database services support short-lived tokens instead of static passwords. The client may need to fetch a token from an identity service or sign a token using credentials. If tokens are generated per connection, token acquisition time and identity provider rate limits can impact a connection storm.

Tokens can be cached until close to expiration per provider guidelines, while ensuring expired tokens are not used and credentials are not shared across the wrong security context. A connection pool holding connections longer than token lifetime does not necessarily have to re-authenticate for every statement; exact behavior depends on the service and session policy.

## 7. TLS: transport protection and handshake cost

TLS provides:

- **Confidentiality:** encrypts data so intermediaries cannot read its contents.
- **Integrity:** detects data tampering in transit.
- **Server authentication:** client verifies it is connecting to the right server via certificate and hostname.
- **Client authentication (optional):** mTLS also verifies the client.

TLS incurs cost in two phases:

1. **Handshake:** negotiation, key exchange, certificate verification, and session key generation.
2. **Record processing:** encryption/decryption and integrity checking for data transferred after the connection is established.

For long-lived connections, handshake cost is amortized across many requests. For short-lived connections, the handshake can account for a large share of total latency.

### 7.1. TLS 1.2 and TLS 1.3

TLS 1.3 is designed to reduce the number of full-handshake round trips compared to TLS 1.2 and removes outdated algorithms/configurations. However, actual time still depends on the cipher, certificate, CPU, RTT, proxy, and whether session resumption is used.

Do not change TLS versions solely for optimization without checking compatibility across driver, database server, proxy, load balancer, and security policies. Use vendor-supported TLS versions and secure cipher suites.

### 7.2. Certificate validation

The client needs to validate the server certificate against the trust chain and hostname. Enabling encryption alone while skipping hostname verification or trusting any certificate weakens protection against spoofed servers or man-in-the-middle attacks.

Common issues:

- Hostname in the connection string does not match the certificate's SAN/CN.
- Missing intermediate CA in the chain or incorrect trust store.
- Expired or not-yet-valid certificate according to system clock.
- Container/VM missing the required CA bundle.
- Out-of-sync certificate rotation between server, proxy, and client.

Fix the trust chain and hostname properly; do not disable certificate verification just to make the connection work.

### 7.3. Session resumption and TLS tickets

TLS session resumption allows client and server to reuse prior session information to reduce handshake work. TLS 1.2 has session IDs/session tickets; TLS 1.3 uses PSK/tickets through its own mechanism. Resumption can reduce RTT and CPU, though it still depends on server, proxy, ticket lifetime, key rotation, and client support.

Session resumption does not replace secure server authentication. Ensure ticket keys are managed and rotated per policy, especially when multiple servers/proxies must share resumption capability.

### 7.4. TLS 1.3 0-RTT and replay risk

TLS 1.3 includes a 0-RTT early data mechanism in certain resumption scenarios. It can send data earlier, but 0-RTT data can be replayed by an adversary under protocol conditions. Do not send side-effecting operations such as INSERT, UPDATE, DELETE, or financial transactions over early data unless the application and system design have appropriate anti-replay protections per standards and vendor guidance. For database connections, do not assume the driver or server supports 0-RTT safely; verify exact actual behavior.

## 8. TLS and database protocols: different negotiation orders

Some database protocols start with a special message asking whether the server supports TLS, and then switch to TLS. PostgreSQL is a classic example: the client can send `SSLRequest`, the server replies, and then the TLS handshake begins. Other protocols may initiate TLS immediately upon TCP establishment or use a proxy that terminates TLS.

Therefore, when counting RTTs, do not simply add fixed numbers for TCP plus TLS plus authentication. Use packet capture in permitted environments, driver telemetry, or server logs to determine the actual number of exchanges. Packet captures can contain sensitive metadata; restrict access and avoid logging secrets.

## 9. Connection poolers and proxies

In large architectures, a proxy/pooler may sit between the application and the database:

```text
Multiple applications / workers
          |
          v
   Client-side pools
          |
          v
   Proxy / connection pooler
          |
          v
    Database server
```

A proxy can maintain a stable set of backend connections to the DB while many client connections are multiplexed or scheduled onto those backends. This limits DB session count, reduces connection churn, and decouples client count from backend session count.

### 9.1. Session pooling

In session pooling, a client is bound to one backend connection for the entire lifetime of its session. This is more compatible with session state, temporary tables, prepared statements, or session variables, though the degree of multiplexing is lower.

### 9.2. Transaction pooling

In transaction pooling, a backend connection is assigned to a client only for the duration of a single transaction. After commit/rollback, the backend can be returned to the pool to serve another client. This increases multiplexing capability, but is incompatible with features that rely on session state.

Features that must be checked include:

- Temporary tables and session variables.
- Session-level advisory locks.
- Prepared statements retained across multiple transactions.
- `SET`/`RESET` and search path.
- Long-lived cursors or persistent transaction state.
- Driver features that rely on a fixed backend.

Do not enable transaction pooling solely to reduce connection count. Verify compatibility of the application and pooler for your exact version and configuration. If session state is assumed while the backend changes between transactions, bugs can be hard to reproduce.

### 9.3. Proxies can introduce a new latency layer

A proxy adds a network hop, queue, TLS termination, or authentication layer. It can reduce overall cost through multiplexing, but can also become a bottleneck if CPU, connection limits, or queues are insufficient. Measure latency from application to proxy, proxy to DB, backend pool wait, and DB execution separately.

## 10. Connection storms on startup or failover

A connection storm occurs when many clients create new connections simultaneously—for example after a deployment, restart, database failover, or pool reset. Each new connection may require TCP, TLS, authentication, and session setup; hundreds or thousands of simultaneous handshakes can consume CPU and inflate server accept/auth queues.

Symptoms:

- Sudden spike in connection creation count.
- Increased TLS/authentication CPU.
- Increased connection timeouts or handshake failures.
- DB hits connection/session limits.
- Increased request queues and pool acquisition time.
- Increased load on the identity provider or DNS.

Mitigations:

- Ramp up connections in batches rather than having every instance open its maximum pool at once.
- Add jitter to reconnects/retries to avoid synchronized timing.
- Cap reconnect attempts and use exponential backoff.
- Keep initial pool size small and scale up with actual demand.
- Keep connections alive long enough if security and operational policies allow.
- Use an appropriate proxy/pooler to protect the DB from excessive backend sessions.
- Set timeouts and circuit breakers so failures do not cascade into a retry storm.
- Test capacity of the DB, proxy, DNS, and identity provider under failover scenarios.

Do not retry failed connections immediately in a tight loop. An overloaded system can be pushed further down by clients aggressively attempting to reconnect.

## 11. Timeouts and keepalives

Different timeouts need to be distinguished:

- **DNS timeout:** time spent waiting on name resolution.
- **Connect timeout:** maximum time to establish TCP/reach the endpoint.
- **TLS handshake timeout:** maximum time to complete TLS if the driver supports separate configuration.
- **Authentication/startup timeout:** time to complete protocol startup and authentication.
- **Pool acquisition timeout:** time spent waiting to obtain a connection from the pool.
- **Socket/read timeout:** time waiting for data on an established connection.
- **Statement/transaction timeout:** execution limit for a SQL statement or transaction.

Drivers may bundle multiple steps into a single overall connect timeout. Read driver documentation to see which phases the timeout covers. If the timeout is too short, valid connections in high-RTT environments may fail; if too long, failing requests tie up workers and resources for too long.

TCP keepalive helps detect dead connections after an idle period, but does not replace database-layer health checks or pool validation. A live TCP connection does not guarantee the DB session is still usable; the server may have restarted, failed over, or closed the session.

## 12. Session reset and risk of state leakage

A connection pool reuses the same session across multiple requests. If an earlier request modifies session state and the pool does not reset it, a subsequent request may inherit unintended state.

Examples of state to watch out for:

- Uncommitted/unrolled-back transactions.
- Changed role or search path.
- Non-default timezone, isolation level, or statement timeout.
- Lingering temporary tables, session variables, or advisory locks.
- Session context used for row-level security.
- Open prepared statements or cursors.

The pool should have a reset mechanism or clear conventions around session state. Overly broad resets can cost extra round trips; overly light resets can cause correctness or security bugs. Choose a policy based on the DBMS/driver, measure its cost, and verify with tests that reuse connections between requests with different contexts.

## 13. Measuring connection time and identifying bottlenecks

A system should separate metrics across client, pool, proxy, and DB.

| Component | Metrics to collect | Signs to investigate |
|---|---|---|
| DNS | Lookup duration, cache hit, resolver error | Slow DNS or repeated lookups |
| TCP | Connect duration, retransmission, timeout | High RTT, packet loss, accept queue |
| TLS | Handshake duration, version, resumption rate, failure | Too frequent full handshakes, certificate issues, crypto CPU |
| Authentication | Auth duration, method, failure, identity provider latency | Challenge round trips or slow external identity |
| Session startup | Startup duration, init commands, reset duration | Many repeated setup commands |
| Pool | Active/idle, pending borrowers, acquisition p95/p99, create/destroy rate | Pool too small, connection churn, or leaks |
| Proxy | Client/backend count, queue, backend wait, multiplexing ratio | Proxy becoming a bottleneck |
| Database | Active sessions, login rate, CPU, memory, wait events | DB overwhelmed by sessions or login storm |
| Application | End-to-end latency, request rate, timeout, retry | Slow total request despite short SQL execution |

### 13.1. Separating pool wait from query time

Example request timeline:

```text
Pool acquisition:     45 ms
SQL execution:         6 ms
Result transfer:       3 ms
Application overhead:  4 ms
--------------------------------
Request DB segment:    58 ms
```

In this case, tuning an index to cut SQL from 6 ms to 3 ms only trims a small portion of total time. You need to investigate pool wait: pool size, connection hold time, long transactions, connection leaks, or DB concurrency.

### 13.2. Comparing cold connects and pooled requests

Benchmarks should measure separately:

- Time to create a new physical connection.
- Time to borrow an existing connection from the pool.
- Time to reset and return a connection.
- SQL time on an already ready connection.
- First-request time after failover/restart.

Measure multiple times and report p50/p95/p99, not just averages. New connections are affected by DNS/TCP/TLS/auth; pooled requests are affected by pool queues and session state.

## 14. Measurement example with a PostgreSQL client

With PostgreSQL, you can use `psql` to test a TLS connection and inspect session status. For example:

```bash
psql "host=db.example.internal port=5432 dbname=app user=app_user sslmode=verify-full connect_timeout=5"
```

`sslmode=verify-full` enforces TLS and verifies the certificate/hostname against the client's trust configuration. Do not switch to `disable` or a mode that skips certificate checks in production just to reduce connection time.

Once connected, you can inspect the session's TLS state via a system view:

```sql
SELECT ssl, version, cipher, bits
FROM pg_stat_ssl
WHERE pid = pg_backend_pid();
```

Views and columns may vary by version and privileges. This query confirms the TLS state of the backend session; it does not directly measure handshake duration. To measure connect time, use driver telemetry, APM, or client-side measurement with a monotonic clock.

To compare new connections against a pool, create two separate tests: one opening/closing a connection per run in a test environment, and the other borrowing an already initialized connection from a pool. Keep endpoint, TLS, authentication, query, and data identical; record per-phase durations if the driver exposes them.

## 15. Practical example: API with short queries but slow responses

Suppose an API runs a SELECT query taking only 5 ms according to database statement metrics. APM records p95 for the DB access segment at 95 ms. Investigation shows the application creates a new connection per request; RTT to the DB is 28 ms.

A hypothetical breakdown:

| Phase | Illustrative p95 |
|---|---:|
| DNS and TCP | 30 ms |
| TLS | 24 ms |
| Authentication/startup | 25 ms |
| SQL execution | 5 ms |
| Result transfer and overhead | 6 ms |
| Total | 90 ms |

These values only illustrate how to break down the time. The team can test a connection pool with a bounded connection count while keeping TLS verification and authentication unchanged. After the change, pooled requests may no longer pay TCP/TLS/auth overhead on every request, though pool acquisition time and connection hold time must still be measured.

If p95 drops to 12 ms while pool acquisition p99 climbs to 200 ms at peak load, the pool may be too small or transactions may hold connections too long. If increasing the pool raises DB CPU and lock waits, concurrency may exceed processing capacity. Choose pool size based on SLO, workload, and DB capacity rather than maximizing connection count.

## 16. Verifiable optimization workflow

1. **Ask the question:** are requests slow due to creating new connections, waiting on the pool, authentication, TLS, or SQL?
2. **Measure baseline:** capture p50/p95/p99 for connection creation, pool acquisition, TLS/auth if available, SQL execution, and end-to-end latency.
3. **Inspect topology:** client-DB distance, DNS, proxy, load balancer, service mesh, and identity provider.
4. **Inspect connection churn:** connection create/destroy rates, connection lifetime, logins/sec, and reconnect rate.
5. **Inspect the pool:** active/idle counts, pending borrowers, acquisition timeouts, leaks, and connection hold times.
6. **Inspect security:** TLS version, certificate validation, auth method, token/cert rotation, and policies.
7. **Form a hypothesis:** e.g., every request opens a new connection, the pool is too small, or identity lookup is slow.
8. **Change one factor at a time:** enable pooling, tune lifecycle, remove unnecessary round trips, or introduce an appropriate proxy; keep TLS/auth protection intact.
9. **Re-measure on the same workload:** same request rate, concurrency, region, query mix, and duration.
10. **Check side effects:** DB sessions, CPU, memory, lock waits, proxy queue, stale session state, reconnect storms, and security errors.

An optimization is acceptable only when end-to-end latency and throughput improve while correctness, availability, and security requirements remain preserved.

## 17. Common mistakes

- **Measuring query time and concluding requests are fast:** ignores DNS, TCP, TLS, authentication, and pool wait.
- **Opening a new connection for every short request:** repeats multiple setup steps more expensive than the query itself.
- **Increasing pool size without limit:** can overload the DB with sessions and excessive concurrency.
- **Confusing pool acquisition with connection creation:** the two phases have different root causes.
- **Disabling TLS or certificate verification to reduce latency:** weakens security and can mask certificate misconfiguration.
- **Using TLS session resumption as a substitute for pooling:** resumption trims the handshake, but still requires a new TCP connection and appropriate database startup/auth steps.
- **Assuming TLS 1.3 always has a fixed number of RTTs:** actual counts depend on full/resumed handshakes, mTLS, proxies, and the DB protocol.
- **Using transaction pooling without checking session state:** can break assumptions around temporary tables, session variables, or prepared statements.
- **Retrying connections immediately:** triggers a connection storm and further overloads the DB/identity provider.
- **Sizing the pool for only one instance:** ignores total connections across all replicas, workers, and operational tools.
- **Skipping session reset:** state from an earlier request can affect a subsequent request.
- **Not measuring cold connects separately:** makes it impossible to know how much time the pool is saving.

## 18. Self-check exercises

### Exercise 1: Latency breakdown

An API has a p95 of 120 ms. Database statement metrics show the SQL query takes only 8 ms. APM records pool acquisition at 70 ms.

**Question:** which portion of time should be investigated first?

**Suggested answer:** pool acquisition accounts for most of the measured time. Check active/idle connection counts, pending borrowers, connection hold time, long transactions, and leaks. Tuning the 8 ms SQL query may help, but will not solve 70 ms of pool waiting.

### Exercise 2: Impact of RTT

An application runs in a different region from the database with a 45 ms RTT. A new connection requires TCP, TLS, and authentication with multiple sequential exchanges.

**Question:** why can connection setup exceed SQL execution time? What reduces repeated overhead?

**Suggested answer:** each sequential exchange must wait for an RTT, so total setup can exceed a short query. Use a connection pool or pooler to reuse established connections; consider placing the application closer to the DB if architecture allows. Keep TLS and secure authentication intact.

### Exercise 3: Oversized pool

After raising the pool from 50 to 400 connections per instance, pool wait dropped, yet DB CPU, lock waits, and p99 increased. The system has 8 instances.

**Question:** what is the theoretical total limit, and what should be investigated?

**Suggested answer:** 8 × 400 = 3,200 connections, excluding workers and other tools. The DB may be overloaded by too many sessions/concurrency. Inspect active transactions, CPU, I/O, lock waits, memory, and throughput; test a smaller pool or appropriate multiplexing proxy.

### Exercise 4: TLS certificate error

After rotating the server certificate, some clients report a hostname mismatch and fail to connect.

**Question:** should hostname verification be disabled to restore service?

**Suggested answer:** no. Inspect SAN/hostname, trust chain, CA bundle, certificate validity dates, and endpoint configuration. Update the certificate or trust store properly and test before rolling out.

### Exercise 5: Transaction pooling

The application stores `SET search_path` and temporary tables in the session, while the pooler is switched to transaction pooling.

**Question:** why can hard-to-reproduce bugs arise?

**Suggested answer:** the backend connection can change between transactions. Session state and temporary tables do not necessarily exist on the next backend. Verify compatibility, move state into transactions, or use session pooling when application requirements demand a pinned session.

### Checklist for designing and measuring connection setup

- [ ] Separated DNS, TCP, TLS, protocol startup, authentication, and session initialization.
- [ ] Distinguished connection creation time from pool acquisition time.
- [ ] Measured p50/p95/p99 and error rates for each phase.
- [ ] Recorded RTT, packet loss, retransmission, and client/database placement.
- [ ] Identified TLS version, certificate validation, and session resumption.
- [ ] Preserved proper hostname verification and trust chain.
- [ ] Identified auth method and identity provider latency if applicable.
- [ ] Calculated total pool size across all application instances and workers.
- [ ] Monitored active/idle/pending connections and connection hold time.
- [ ] Checked session reset and transaction cleanup upon connection return.
- [ ] Verified compatibility before enabling transaction pooling.
- [ ] Implemented backoff/jitter and reconnect limits to prevent connection storms.
- [ ] Compared cold connects against pooled requests under identical conditions.
- [ ] Checked DB capacity, proxy queue, CPU, memory, locks, and I/O after changes.
- [ ] Confirmed latency/throughput improved without reducing security or correctness.

Connection opening, authentication, and TLS setup overhead are part of application latency, yet they typically fall outside SQL execution time. TCP/TLS handshakes, database startup, authentication, and session initialization can generate multiple network round trips and consume CPU; connection pools enable connection reuse, but total concurrency must be bounded, session state must be managed, and reconnects must be handled with backoff. Measure each phase separately, distinguish pool wait from query time, preserve TLS/authentication requirements, and validate changes using a representative workload alongside p95/p99 latency, throughput, error rates, and DB resource metrics.
