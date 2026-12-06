# Auditing Permissions, Certificate Expiration, and Access Logs

A Java or Spring Boot application using RabbitMQ can run smoothly for months and then suddenly fail to connect when a **TLS certificate expires**, get rejected after a service account's permissions change, or leave teams unable to trace the origin of a flood of abnormal connections. None of these incidents are solved by adding more consumers, retrying endlessly, or setting `configure/write/read=.*` for every account.

To operate securely, audit **three areas simultaneously**: account permissions on the right **virtual host and resources**, validity of **X.509 certificates/CAs/truststores** at every TLS endpoint, and **authentication, access-denial, and connection logs** for investigation. These areas complement rather than replace one another: a successful TLS handshake does not mean an account may consume a queue; conversely, a user with `read` permission still cannot connect if the client does not trust the server certificate.

This lesson belongs to the **Security** chapter of the RabbitMQ module: exchanging asynchronous messages across exchanges, queues, bindings, and routing in Java or Spring AMQP, alongside publisher confirms, consumer acknowledgements, retries, DLQs, quorum queues, and cluster operations. Examples use RabbitMQ AMQP 0-9-1 with Spring Boot 3.5/Java 17+. Commands that mutate permissions, certificates, or configurations should run only in **isolated test environments**; production changes require review and rollback plans.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish authentication, vhost authorization, resource permissions, and Management tags; read `configure/write/read` permissions.
2. Identify root causes of `403 ACCESS_REFUSED` on `basic.publish`, `basic.consume`, `queue.declare`, and `queue.bind`; distinguish 403 from 404/406.
3. Inspect `notBefore/notAfter`, Subject Alternative Name (SAN), issuer, chain, CA, private keys, and client certificates.
4. Use `openssl x509`, `openssl s_client`, `rabbitmq-diagnostics certificates`, and `check_certificate_expiration`.
5. Set up certificate-expiration monitoring via CLI/HTTP health endpoints and plan multi-node certificate rotations.
6. Collect RabbitMQ logs from stdout, files, or SIEM to trace authn/authz/TLS failures.
7. Understand that **RabbitMQ does not log every publish, delivery, or consumer ACK by default**, and design business-level auditing separately.
8. Verify ALLOW/DENY cases, TLS renewals, and connection tracing using safe hands-on scenarios.

## 2. Three-Layer Model and Responsibility Boundaries

```mermaid
flowchart TD
    A["Java / Spring Boot"] --> T{"TLS: chain, expiry, SAN, trust"}
    T -->|"Fail"| TL["TLS alert / SSLHandshakeException"]
    T -->|"Pass"| I{"Authentication: user/token/certificate"}
    I -->|"Fail"| AL["Login refused log"]
    I -->|"Pass"| V{"Permitted on vhost?"}
    V -->|"Fail"| VL["Vhost access refused"]
    V -->|"Pass"| P{"configure/write/read match resource name?"}
    P -->|"Fail"| PL["403 ACCESS_REFUSED channel"]
    P -->|"Pass"| M["AMQP operation permitted"]
    M --> D["Publisher confirm / consumer ACK / business outcome"]
```

| Check | Question | Evidence | Limitation |
|---|---|---|---|
| TLS | Does the client truly trust the server, and does the server require client cert verification? | OpenSSL, diagnostics, TLS logs | Does not verify vhost permissions |
| Authentication | Who is the account and are credentials valid? | Auth logs, attempts metrics | Does not confirm every AMQP operation |
| Authorization | Which resources in the vhost may the user read/write/declare? | `list_permissions`, broker 403 logs | Does not prove messages actually routed |
| Messaging | Did the broker accept the publish, and did the consumer commit cleanly? | Confirms/returns, ACKs, queue metrics, app DB | Does not replace TLS and ACL audits |

**Never assume an open port 5671 or `RabbitTemplate.send()` not throwing means both security and delivery are healthy.** Verify each layer with its appropriate check.

## 3. Pre-Audit Inventory

Document the following items:

| Item | What to Record | Risk If Missed |
|---|---|---|
| Vhosts | `orders-prod`, `billing-prod` | Permissions apply strictly per vhost |
| Users | Publisher, consumer, provisioning, monitoring | Shared credentials obscure accountability |
| Nodes | `rabbit@mq-a`, `rabbit@mq-b`, `rabbit@mq-c` | One node holding an old cert causes intermittent failures |
| TLS endpoints | AMQPS, Management HTTPS, proxy/LB, inter-node, mTLS clients | Different certs expiring at different dates |
| PKI | Leaf, intermediate, root, truststore, SAN | Unexpired cert can still fail chain or DNS checks |
| Log sinks | Files, stdout, container logs, SIEM | Absence of logs does not mean zero errors |
| Owners | App, platform, PKI, security teams | Nobody owns rotation/revocation during an incident |

A load balancer may present its own certificate instead of the RabbitMQ node's certificate. To audit completely, connect to **the exact DNS/port used by applications** and inspect certificates on **every individual broker node**. Checking node A alone never speaks for the entire cluster.

## 4. Reading Permissions by User and Vhost

RabbitMQ evaluates **user + vhost** before evaluating individual operations. An account with a valid username/password is still rejected if it lacks a permission entry on the requested vhost.

Read-only inspection commands (non-mutating):

```bash
rabbitmqctl list_users
rabbitmqctl list_vhosts
rabbitmqctl list_permissions -p orders-prod
rabbitmqctl list_user_permissions orders-publisher
rabbitmqctl list_user_permissions orders-consumer
rabbitmqctl list_topic_permissions -p orders-prod
rabbitmqctl list_user_topic_permissions orders-publisher
```

`list_permissions` prints `user / configure / write / read`. These are three **regular expressions evaluated against exchange/queue names**, not body or routing-key filters. Example:

```text
user=orders-publisher   vhost=orders-prod
configure = ^$
write     = ^orders[.]events$
read      = ^$

user=orders-consumer    vhost=orders-prod
configure = ^$
write     = ^$
read      = ^orders[.]created[.]q$
```

`^$` matches no normal resource name (effectively no permission). `[.]` matches a literal dot; `.*` matches nearly every resource name. Avoid `^orders.*` when intending `orders.`, because an unescaped dot acts as a wildcard and can open unintended names.

### AMQP 0-9-1 Permission Reference

| Operation | Permission Checked | Resource |
|---|---|---|
| `basic.publish` | **write** | Target exchange |
| `basic.consume` / `basic.get` | **read** | Target queue |
| `queue.declare` / `queue.delete` | **configure** | Target queue |
| `exchange.declare` / `exchange.delete` | **configure** | Target exchange |
| `queue.bind` | **write + read** | Write destination queue, read source exchange |
| `exchange.bind` | **write + read** | Write destination exchange, read source exchange |
| `queue.purge` | **read** | Queue being purged |
| Declare queue with DLX | **configure + read + write** | Configure/read queue; write dead-letter exchange |

**Key rule to memorize:** `queue.bind("orders.created.q","orders.events","created")` requires **write on queue `orders.created.q`** and **read on exchange `orders.events`**; that is not the same permission set as a publisher.

**`read` is not harmless read-only.** Because `queue.purge` also checks queue `read`, a compromised consumer credential can wipe a backlog. Isolate credentials, lock down network access, and grant `read` only on exact queues.

### Default Exchange and Topic Permissions

`basic.publish("", "orders.created.q", ...)` targets the **default exchange**, whose ACL name checked by RabbitMQ is typically `amq.default`. Having `write` on `orders.events` does **not** grant permission to publish via the default exchange.

Resource ACLs match **exchange names**, not routing keys. On **topic exchanges**, add `set_topic_permissions` to constrain routing keys; never copy a topic binding pattern like `orders.#` into a resource ACL expecting the same semantics.

## 5. Investigating 403, 404, 406, and Login Failures

| Symptom / Log | Possible Cause | What to Inspect |
|---|---|---|
| `PLAIN login refused` | Wrong password or auth backend rejection | Credentials/secret rotation, backend |
| `access to vhost refused` | User lacks permission in vhost | `list_user_permissions`, vhost in URI |
| `403 ACCESS_REFUSED` on publish | Missing exchange write | Exchange name, default exchange, regex |
| `403` on consume | Missing queue read | Queue name and actual user |
| `403` on declare | Missing configure or DLX-dependent rights | `RabbitAdmin`, queue/exchange owner |
| `403` on bind | Missing destination queue write / source exchange read | Both independent permission checks |
| `404 NOT_FOUND` | Queue/exchange does not exist | Topology provisioning and right vhost |
| `406 PRECONDITION_FAILED` | Queue exists with inequivalent properties/x-args | Fix declaration contract/migration |
| `SSLHandshakeException` | Trust, chain, SAN, expiry, TLS version | Fix TLS before debugging ACLs |

Upon receiving 403 after opening a connection, the broker usually **closes the channel that issued the command**. Open a fresh channel for subsequent tests rather than reusing a closed channel and misattributing the failure to ACLs.

**Never "fix" 403 by granting `.* .* .*`.** Identify the exact operation, user, vhost, resource, and missing permission.

### Authorization Cache

RabbitMQ may cache permission checks per connection/channel or backend. `clear_permissions` does not guarantee immediate cutoff on already-open connections. When testing updated permissions, open a **fresh connection**. For urgent revocation after a secret leak, follow controlled user-revocation/connection-closing/secret-rotation procedures; deleting a user closes that user's active connections.

## 6. TLS X.509: Expiration Is Only One Condition

| Component | What to Verify |
|---|---|
| `notBefore` and `notAfter` | Is the cert active yet, and how long until expiration? |
| Subject and SAN | Does the SAN properly list the endpoint's DNS/IP? |
| Issuer and trust chain | Are intermediate/root CAs trusted? |
| EKU / Key Usage | Does the cert match its TLS server/client role? |
| Cert ↔ private key | Does the public key in the cert match the protected private key? |
| Clock | Are client/server clocks synced via UTC/NTP? |
| Certificate bundle | No expired CAs or missing intermediates left in bundles? |
| TLS termination | Is RabbitMQ, ingress/LB, or a reverse proxy presenting the cert? |

A certificate whose `notAfter` is next year yet omits `mq.example.internal` from its SAN **is still invalid for that endpoint**. An unexpired cert whose CA the client does not trust likewise fails. Never disable hostname/chain verification in production to hide broken certs.

### Every Certificate Needs Its Own Inventory

Track **server leaf certificates** on AMQPS listeners (typically 5671), **Management HTTPS**, **mTLS client certificates**, **inter-node TLS**, **Federation/Shovel**, **load-balancer TLS termination**, and **Java CA/truststores**. Quorum queues, classic queues, and streams all stall if clients fail TLS; queue type choices never fix PKI bugs.

## 7. Inspecting Certificates on Disk with OpenSSL

```bash
openssl x509 -in /etc/rabbitmq/certs/server.crt \
  -noout -subject -issuer -dates -serial -fingerprint -sha256

openssl x509 -in /etc/rabbitmq/certs/server.crt \
  -noout -ext subjectAltName

# Check whether cert remains valid for AT LEAST the next 30 days.
openssl x509 -in /etc/rabbitmq/certs/server.crt \
  -noout -checkend 2592000
```

`2592000` seconds equals 30 days. With `-checkend N`, exit code **0** means the cert will not expire within N seconds; non-zero means it is expiring soon, already expired, or unreadable. Never assume **every** non-zero exit means expiration without inspecting stderr.

For a CA or intermediate:

```bash
openssl x509 -in /etc/rabbitmq/certs/intermediate-ca.pem \
  -noout -subject -issuer -dates
```

If a file holds **multiple PEM certificates**, `openssl x509 -in bundle.pem` typically reads **only the first cert**; iterate through the entire bundle with proper PKI tooling. Never expose private keys or passwords in logs.

### Verifying Certificate / Private Key Pair Match

PKI/ops teams can compare public-key hashes extracted from cert and key **in a privileged environment**:

```bash
openssl x509 -in server.crt -pubkey -noout \
  | openssl pkey -pubin -outform DER \
  | openssl dgst -sha256

openssl pkey -in server.key -pubout -outform DER \
  | openssl dgst -sha256
```

Both hashes must match. The second command reads the **private key**, so run it only on authorized hosts without shell tracing or broadcasting output.

## 8. Inspecting the Certificate the Endpoint Actually Serves

A new certificate on disk **is not guaranteed to be active on the TLS listener**, and load-balanced endpoints may serve a different cert than the broker node.

```bash
openssl s_client \
  -connect mq.example.internal:5671 \
  -servername mq.example.internal \
  -verify_hostname mq.example.internal \
  -CAfile /etc/ssl/certs/rabbitmq-ca.pem \
  -verify_return_error \
  -showcerts </dev/null
```

Important flags:

- `-servername` sends **SNI**; `-verify_hostname` checks hostname against the cert.
- `-CAfile` sets the trusted CA without disabling peer verification.
- `-verify_return_error` surfaces chain verification failures cleanly.
- `-showcerts` prints the presented chain; verify against the exact cert and CA trusted by **production clients**.

Passing output includes `Verify return code: 0 (ok)` and matching SANs. Seeing only `CONNECTED` means TCP connected—it **does not prove TLS validation or AMQP authorization**.

```bash
# Inspect expiration of the leaf cert currently presented by the endpoint.
openssl s_client \
  -connect mq.example.internal:5671 \
  -servername mq.example.internal \
  -showcerts </dev/null 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates
```

This pipeline usually reads only the **first leaf cert**, not the entire chain; pair it with `-CAfile/-verify_hostname` checks and your broker certificate inventory. If TLS terminates at an ingress, this inspects the ingress cert.

| Error | Likely Cause | What Not to Do |
|---|---|---|
| `certificate has expired` | Expired leaf or chain cert | Disable certificate verification |
| `certificate is not yet valid` | `notBefore` in future or clock skew | Arbitrarily edit system time |
| `unable to get local issuer certificate` | Missing or wrong CA/intermediate | Trust all certificates |
| `hostname mismatch` | Target DNS/IP absent from SAN | Disable hostname verification |
| `unknown ca` | One side does not trust peer's CA | Copy unverified CAs blindly |
| `handshake_failure` | TLS version/cipher/cert/EKU mismatch | Blame wrong password |

## 9. RabbitMQ Diagnostics: Expiring Certificates

RabbitMQ provides commands inspecting node TLS listeners directly:

```bash
rabbitmq-diagnostics listeners
rabbitmq-diagnostics certificates

# Fail if any TLS listener certificate expires
# within the next 6 weeks per health check logic.
rabbitmq-diagnostics check_certificate_expiration \
  --unit weeks --within 6
```

Run against **each node** in the cluster:

```bash
rabbitmq-diagnostics -n rabbit@mq-a check_certificate_expiration \
  --unit days --within 30
rabbitmq-diagnostics -n rabbit@mq-b check_certificate_expiration \
  --unit days --within 30
rabbitmq-diagnostics -n rabbit@mq-c check_certificate_expiration \
  --unit days --within 30
```

Node names above are illustrative; pass `--longnames` if your cluster uses long Erlang node names. CLI commands require matching permissions/cookie. **Limitation:** diagnostics inspect only certificates known to the RabbitMQ node; they do not cover load-balancer, Java-client, or API-gateway certs, nor do they replace client-side SAN/chain checks.

## 10. HTTP Health Checks and Monitoring API Evidence

The RabbitMQ Management HTTP API provides:

```text
GET /api/health/checks/certificate-expiration/{within}/{unit}
GET /api/health/checks/port-listener/{port}
GET /api/health/checks/protocol-listener/{protocols}
```

Example monitoring a 30-day window:

```bash
# RMQ_MGMT_URL is the node's HTTPS URL, e.g.
# https://mq-a.example.internal:15671.
# curl prompts for password instead of putting literal secrets in the command.
curl --fail-with-body \
  --cacert /etc/ssl/certs/rabbitmq-management-ca.pem \
  --user "monitoring-user" \
  "${RMQ_MGMT_URL}/api/health/checks/certificate-expiration/30/days"
```

The certificate-expiration API checks **all certificates inside PEM bundles** for TLS-enabled listeners on that node, including leaf, intermediate, and CA certs. It normally returns **HTTP 200** when passing or **HTTP 503** on failure; valid units are `days`, `weeks`, `months`, and `years`. An old expired CA left inside a bundle can trip the check: inspect and clean up bundles rather than **ignoring alerts blindly**.

`port-listener/5671` or `protocol-listener/amqps` proves only that the listener exists—**not that certificates, hostnames, or auth are valid**. Passing health checks on one node **do not** prove every node and TLS terminator are healthy.

## 11. Alert Scheduling and Certificate Lifecycle Governance

Every certificate needs an inventory record: **issuer, serial, SAN, `notAfter`, endpoint, node, file/secret location, owner, renewal mechanism, and last verified time**. Never track only a single "RabbitMQ certificate expires on..." field, because mTLS clients, load balancers, and inter-node links may use distinct certificates.

Illustrative alerting policy:

| Window | Illustrative Alert Level | Action Needed |
|---|---|---|
| 45 days before expiry | Early warning | Open ticket for PKI/owner; verify CA/trust |
| 30 days before expiry | Warning | Issue new cert, test in staging, schedule rotation |
| 14 days before expiry | Critical if unrotated | Approve change and confirm rollback |
| 7 days before expiry | Escalation | Prioritize safe rollout; monitor per node |
| Expired / handshake fail | Incident | Isolate fault, restore service, reconcile messages |

This is an **illustrative operational policy**, not thresholds enforced by RabbitMQ. If certificates live only a few days, automated renewal must trigger at a **fraction of lifetime** rather than waiting for 30 days.

Alerts should distinguish:

- **Expiry check failed to execute** due to node/network/credential issues.
- **Expiry check ran and failed** because a certificate entered the warning window.
- **TLS handshake failures** from SAN/trust/EKU even while certs are unexpired.
- **Certificate on disk changed yet endpoint serves the old cert**.
- **Spike in authentication failures** after user secret or mTLS client cert rotation.

### Metrics and Labels

Track steadily by `cluster`, `node`, `endpoint`, and `certificate_role`. Record serials/issuers in tickets or inventory, avoiding putting unbounded changing certificate serials into high-cardinality metric labels.

## 12. Renewing Certificates: Replacing Files Does Not Guarantee Listeners Updated

RabbitMQ/Erlang TLS caches PEM certificates and private keys. Per RabbitMQ docs, replacing a server certificate requires:

1. Replace the **certificate**, **private key**, and relevant CA bundle at the configured paths.
2. **Clear the node's TLS PEM cache** or execute the supported reload mechanism.
3. Open a **fresh TLS connection** to verify the certificate actually served by the listener.

Clearing the cache (admins only, exact target node):

```bash
rabbitmqctl -n rabbit@mq-a eval 'ssl:clear_pem_cache().'
```

This command **does not issue certificates**, fix private keys, or **force existing AMQP connections to re-handshake**. On Kubernetes, reloads may be handled via operators or rolling restarts instead of manual shells; follow your platform's runbook.

```mermaid
flowchart TD
    A["Inventory node / LB / client certs"] --> B["Issue cert: valid SAN/EKU/chain"]
    B --> C["Staging test: OpenSSL + Java TLS"]
    C --> D["Update first node, verify file permissions"]
    D --> E["Clear PEM cache / appropriate reload"]
    E --> F{"Fresh handshake + diagnostics + canary app OK?"}
    F -->|No| R["Keep node out of LB, investigate/rollback"]
    F -->|Yes| G["Proceed node by node"]
    G --> H["Verify LB and all endpoints"]
    H --> I["Watch TLS/auth errors, queue lag, confirms"]
```

### Pre- and Post-Rotation Checklists

**Before rotation:** verify SAN, issuer, EKU, chain, `notBefore/notAfter`, matching private key, file permissions, and CAs trusted by Java clients; check for quorum-critical nodes or availability needs; keep a backup of the still-valid old bundle for rollback.

**During rotation:** rotate node by node, verify the served cert after clearing cache, and open real connections to the exact target host. Avoid updating all nodes simultaneously, which risks losing quorum queue/stream availability or causing reconnect storms.

**After rotation:** verify every node, LB/ingress, and mTLS clients; check cert serial/expiry, `SSLHandshakeException`, auth failures, publisher confirm latency, Ready/Unacked counts, and consumer recovery.

**CA changes require a transition phase.** First distribute the new CA to **client truststores**, then swap server certificates, and finally remove the old CA once no clients depend on it. Rotating the root CA before clients trust the new CA can break all new connections.

## 13. Spring Boot: Checking SSL on the Java Client Side

With Spring Boot 3.5 and `spring-boot-starter-amqp` (AMQP 0-9-1), server-authenticated TLS configuration:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:mq.example.internal}
    port: 5671
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:orders-prod}
    ssl:
      enabled: true
      trust-store: file:/run/secrets/rabbitmq-truststore.p12
      trust-store-type: PKCS12
      trust-store-password: ${RABBITMQ_TRUSTSTORE_PASSWORD}
      validate-server-certificate: true
      verify-hostname: true
    dynamic: false
```

Spring Boot 3.5 supports `spring.rabbitmq.ssl.validate-server-certificate` and `ssl.verify-hostname`. **Never flip them to `false` to work around certificate config errors.** On Spring Boot 4.x, starters/properties may differ; consult your exact major version.

### Create a Truststore from a Verified CA Certificate

```bash
# keytool prompts interactively for password; never hardcode secrets.
keytool -importcert \
  -alias rabbitmq-ca \
  -file rabbitmq-ca.crt \
  -keystore rabbitmq-truststore.p12 \
  -storetype PKCS12
```

A truststore holds trusted CAs, **distinct from** a keystore holding private keys/client certificates for mTLS. The truststore password is **distinct from** the RabbitMQ login password. Never commit real keystores/secrets into repositories.

If the broker requires mTLS, clients need keystore/truststore and the broker needs `ssl_options.verify=verify_peer`, `ssl_options.fail_if_no_peer_cert=true`, and a client-trusting CA. If using certificates as login identities, configure EXTERNAL auth and identity mapping properly; **successful mTLS does not grant vhost permissions**.

### Java Client: TLS Connection and Hostname Verification

```java
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

// JVM already configured with the right CA truststore,
// or the app supplies an SSLContext with a CA-verifying TrustManager.
ConnectionFactory factory = new ConnectionFactory();
factory.setHost("mq.example.internal");
factory.setPort(5671);
factory.setUsername(System.getenv("RABBITMQ_USERNAME"));
factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));
factory.setVirtualHost("orders-prod");
factory.useSslProtocol();
factory.enableHostnameVerification();

try (Connection connection = factory.newConnection("rabbitmq-security-check")) {
    System.out.println("TLS and AMQP connection established");
}
```

`useSslProtocol()` **does not automatically load** an arbitrary truststore file on disk; configure JVM trust anchors or supply a custom `SSLContext`. `newConnection()` succeeding verifies only TLS/authn/vhost—**not** write/read permissions on specific queues/exchanges.

### Separating Topology Accounts from Runtime

If a Spring app uses `RabbitAdmin` to auto-declare exchanges, queues, and bindings, running with a consumer-only account usually causes `403 ACCESS_REFUSED` at startup. `spring.rabbitmq.dynamic=false` suppresses Boot's default auto-created `AmqpAdmin`, yet does not disable a manually declared `RabbitAdmin`. Runtime consumers only read pre-provisioned queues and runtime publishers only write to assigned exchanges; provisioning uses its own account with scoped `configure` rights.

## 14. RabbitMQ Access Logs: What Is Logged and What Is Not?

RabbitMQ logs many connection and access-denial events:

| Event | Typical Log | Meaning |
|---|---|---|
| Incoming TCP connection | Accepting AMQP connection | Source IP/port and target node |
| Successful authentication | User authenticated, access to vhost granted | Identity and vhost opened cleanly |
| Wrong password | `PLAIN login refused` | Authn/backend failure |
| Missing vhost access | `access to vhost ... refused` | Connection-level authorization failure |
| Missing resource permission | `operation queue.declare ... access_refused` | Channel denied per regex |
| TLS handshake fail | TLS alert/handshake logs | Chain, SAN, CA, client cert, TLS version |
| Clean/abrupt connection close | Close logs | Distinguishes deploys from network drops |
| Channel error | 404/406/403 by resource | Missing topology, conflict, or missing rights |

**Important limitation:** RabbitMQ **does not by default log every** publish, route, delivery, consumer ACK, unroutable message, or consumer registration/cancellation because those events occur at very high rates. Most notable errors are logged, yet broker logs **are not a complete message-by-message audit ledger**. Use application logs, business DB/outbox records, and metrics when auditing individual events.

**Illustrative** example—not logs from a real environment:

```text
INFO accepting AMQP connection <conn> (192.0.2.30:52000 -> 192.0.2.10:5671)
INFO user 'orders-consumer' authenticated and granted access to vhost 'orders-prod'
ERROR operation queue.declare caused a channel exception access_refused:
      access to queue 'orders.created.q' in vhost 'orders-prod'
      refused for user 'orders-consumer'
INFO closing AMQP connection <conn>
```

When investigating, record **UTC timestamp, node, Erlang PID/connection name, source IP, user, vhost, operation, resource, and reply-code**. Wording and severity can vary across versions, so avoid relying solely on grepping one fixed string.

## 15. Where to Read Logs: Stdout, Files, and SIEM

RabbitMQ can log to files, stdout/stderr, and syslog. Identify your actual sink:

```bash
# Log file location (when node uses file logging).
rabbitmq-diagnostics -q log_location

# Read last 300 lines when using file logging.
rabbitmq-diagnostics log_tail -N 300

# Stream log file (Ctrl+C to stop).
rabbitmq-diagnostics log_tail_stream

# Container configured to output to stdout/stderr.
docker logs --since 10m rabbitmq-security-lab

# Linux systemd host, assuming unit rabbitmq-server.
journalctl -u rabbitmq-server --since "30 minutes ago"
```

**`log_tail`/`log_tail_stream` require file logging**; if only console logging is enabled, they can fail with `enoent`. On containers/Kubernetes, query your platform's stdout/stderr log collector instead of guessing a `/var/log/...` path.

Example `rabbitmq.conf` for JSON console logging:

```ini
log.console = true
log.console.level = info
log.console.formatter = json
log.file = false
```

If `RABBITMQ_LOGS=-` is set, that environment variable can **override** logging options in `rabbitmq.conf`. Always inspect effective runtime config, not just template files.

```bash
# Suggested filter on a test container; does not replace reading full context.
docker logs --since 30m rabbitmq-security-lab 2>&1 \
  | grep -Ei 'access_refused|login refused|authentication|vhost|TLS|handshake|certificate'

# Temporarily raise log level when needed (approved environments/investigations only).
rabbitmqctl set_log_level debug

# Restore normal level immediately after investigating.
rabbitmqctl set_log_level info
```

Never leave `debug` logging on indefinitely in production trying to "capture every message": it adds overhead, risks exposing metadata, and still is not a rigorous audit ledger.

## 16. Authentication Failures: Management API and Metrics

RabbitMQ tracks authentication attempt counts per node:

```text
GET /api/auth/attempts/{node}
GET /api/auth/attempts/{node}/source
```

The second endpoint breaks down by source address/username **when source tracking is enabled**. Be careful: tracking many IPs/users can cause **high cardinality** and memory overhead. Do not enable per-source tracking indefinitely in production clusters with unbounded users/IPs.

The Prometheus plugin exposes counters such as:

```text
rabbitmq_auth_attempts_total{protocol="amqp091"}
rabbitmq_auth_attempts_succeeded_total{protocol="amqp091"}
rabbitmq_auth_attempts_failed_total{protocol="amqp091"}
```

Exact metric names/exposure depend on RabbitMQ version and plugin settings. **Auth attempt metrics do not count every resource permission check.** To track `403` permission errors, collect broker logs and canary test signals alongside reconnect counts and queue lag to assess impact.

### Selecting Actionable Alerts

| Alert | Source | Remediation |
|---|---|---|
| Certificate expiring soon | `check_certificate_expiration`, HTTP health | Ticket PKI, rotate per runbook |
| Spike in TLS handshake errors | Broker/Java logs | Check cert serial, CA, SAN, mTLS |
| Spike in authentication failures | Per-node/protocol counters | Check secrets, auth backend, unexpected sources |
| Authorization denials | `access_refused` logs | Identify operation/user/vhost/resource, ACL drift |
| Widened permission regexes | IaC diff, `list_permissions` | Review/revoke to restore least privilege |
| Reconnect storm / backlog | App logs, queue metrics | Check broker/PKI and consumer recovery |

Base concrete thresholds on baselines and SLAs rather than one-size-fits-all numbers.

## 17. Auditable Audit Trails and Data Protection

**Broker logs ≠ business audit.** To prove exactly how an order was sent, received, and processed, build evidence in the application:

| Evidence | Stored In | Meaning |
|---|---|---|
| Connection/auth/403/TLS errors | Broker logs/SIEM | Traces identity and denied actions |
| `eventId`/`messageId`/trace ID | Publisher/app logs | Correlates steps for one message |
| Transactional outbox row | Publisher DB | Proves publish intent committed with business transaction |
| Publisher confirms/returns | Publisher telemetry/outbox status | Broker accepted publish; does not prove consumer processed |
| Consumer inbox/processed-event | Consumer DB | Prevents duplicate side effects on redelivery |
| Consumer ACK after commit | Consumer/broker state | Settles delivery; does not replace business transaction |
| Domain audit entry | Business DB/audit service | Business outcome, actor/job, and timestamp |

Retain audit logs with UTC timestamps, correlation IDs, integrity/retention policies, least-privilege read access, and change audits for ACL/cert/user edits. Never log passwords, tokens, private keys, full URIs with credentials, or entire bodies holding PII/payment data.

To stream logs to an external service, RabbitMQ can forward log events to system topic exchange `amq.rabbitmq.log` when `log.exchange=true`. That feature is **off by default** and requires queues/bindings and permissions; it emits **log entries**, not a per-publish/per-ACK event store.

## 18. Lab A: Checking Permissions and Tracing Denial Logs

Start a **dedicated** RabbitMQ instance to test ACLs. This container **does not enable TLS**, so certificate checks are practiced separately in Lab B. Bind Docker ports to loopback to prevent accidental network exposure:

```bash
docker run -d --name rabbitmq-security-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=lab_operator \
  -e RABBITMQ_DEFAULT_PASS=local_lab_password_only \
  rabbitmq:4-management

docker exec rabbitmq-security-lab rabbitmqctl add_vhost audit-lab

# Demo admin needs permissions on the newly created vhost.
docker exec rabbitmq-security-lab rabbitmqctl set_permissions \
  -p audit-lab lab_operator '.*' '.*' '.*'
```

`local_lab_password_only` is an illustrative weak password for a container **holding no real data**; never use it in production. For a narrower lab account, create it with an interactive password prompt:

```bash
docker exec -it rabbitmq-security-lab rabbitmqctl add_user audit_consumer

docker exec rabbitmq-security-lab rabbitmqctl set_permissions \
  -p audit-lab audit_consumer \
  '^$' '^$' '^audit[.]events[.]q$'

docker exec rabbitmq-security-lab rabbitmqctl list_permissions -p audit-lab
docker exec rabbitmq-security-lab \
  rabbitmqctl list_user_permissions audit_consumer
```

**Test topology:** `lab_operator` creates direct exchange `audit.events`, queue `audit.events.q`, and binding with routing key `audit.created`. Use the Management UI at `http://127.0.0.1:15672` or a provisioning script under the operator account.

### ALLOW/DENY Test Matrix

| Account | AMQP Operation | Expected | Explanation |
|---|---|---|---|
| `audit_consumer` | `basic.consume("audit.events.q")` | ALLOW | Holds queue read |
| `audit_consumer` | `basic.get("audit.events.q")` | ALLOW | Holds queue read |
| `audit_consumer` | Active `queue.declare("audit.events.q")` | **DENY 403** | Lacks queue configure |
| `audit_consumer` | `basic.publish("audit.events",...)` | **DENY 403** | Lacks exchange write |
| `audit_consumer` | `queue.bind(...)` | **DENY 403** | Lacks queue write and source exchange read |
| `lab_operator` | Provision exchanges, queue, binding | ALLOW | Holds full vhost rights |
| User lacking `audit-lab` permissions | Open connection to `audit-lab` | DENY | Vhost authorization |

**Use a separate channel for each negative case** because `403 ACCESS_REFUSED` closes the channel. Inspect nested exceptions and reply codes rather than treating every `IOException` as ACL proof.

### Java Probe: Intentionally Denied Operation

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.io.IOException;
import java.util.Map;

ConnectionFactory f = new ConnectionFactory();
f.setHost("localhost");
f.setPort(5672);
f.setVirtualHost("audit-lab");
f.setUsername("audit_consumer");
f.setPassword(System.getenv("AUDIT_CONSUMER_PASSWORD"));

try (Connection c = f.newConnection();
     Channel ch = c.createChannel()) {
    // READ-only user -> active declare needs CONFIGURE, so broker returns 403.
    ch.queueDeclare("audit.events.q", true, false, false, Map.of());
    throw new AssertionError("Unexpected permission for queue.declare");
} catch (IOException error) {
    // Real test: inspect ShutdownSignalException and reply-code 403
    // in the cause chain; do not blindly catch any IOException.
    System.out.println("Inspect broker reply code and logs: "
            + error.getClass().getSimpleName());
}
```

**Limitation:** this illustrates the error path, not a complete assertion. In integration tests, walk the cause chain to `ShutdownSignalException` and `AMQP.Channel.Close.getReplyCode()`, passing only when it equals **403 ACCESS_REFUSED** on the right resource.

After the test case, read the logs:

```bash
docker logs --since 5m rabbitmq-security-lab 2>&1 \
  | grep -Ei 'access_refused|channel error|audit.events.q|audit_consumer'
```

Record **timestamp, user, vhost, operation, queue/exchange, and reply code**. In production, filter/mask addresses/identities per data policy without stripping investigative evidence.

### Testing Authentication Failures

Try a **wrong** password once on the test broker with `audit_consumer`, then inspect authentication failure logs and attempt metrics. Never fire thousands of bad requests as an "attack simulation" against shared brokers, which floods logs and pressures auth backends.

## 19. Lab B: TLS Certificates and Renewal Testing

Lab A's container exposes only plaintext AMQP on `5672`; **never use it to draw conclusions about certificate expiration**. To practice TLS, run a separate test broker configured with listener `5671` and test-issued cert/key/CA files.

Example `rabbitmq.conf` for the TLS server (paths must match mounted/readable files):

```ini
listeners.tcp = none
listeners.ssl.default = 5671

ssl_options.cacertfile = /etc/rabbitmq/certs/ca.pem
ssl_options.certfile = /etc/rabbitmq/certs/server.crt
ssl_options.keyfile = /etc/rabbitmq/certs/server.key

ssl_options.verify = verify_peer
ssl_options.fail_if_no_peer_cert = false
```

With `fail_if_no_peer_cert=false`, clients are **not forced** to present client certificates; password-based authentication still runs over TLS. If **mTLS** is required, set `fail_if_no_peer_cert=true` and configure valid client certificates; if certificates serve as **login identities**, configure EXTERNAL authentication and identity mapping separately. Never assume mTLS is active merely because the broker enables TLS.

### Verifiable Scenario

1. Using test PKI, issue a certificate with SAN `mq-test.example.internal` and a soon-to-expire yet still valid `notAfter`.
2. Start the TLS broker and confirm `rabbitmq-diagnostics listeners` lists port 5671.
3. Run `openssl s_client -connect ... -verify_hostname ... -CAfile ... -verify_return_error`; confirm verify code 0.
4. Run `rabbitmq-diagnostics check_certificate_expiration --unit days --within 30`; observe it FAIL while the cert is inside the warning window.
5. Issue a fresh valid certificate, replace cert/key on disk, and clear the cache with `ssl:clear_pem_cache().`.
6. **Open a fresh TLS connection** and compare the presented cert's serial/`notAfter` rather than only reading files on disk.
7. Run Spring Boot/Java Client with hostname verification enabled; confirm the user can publish/consume authorized resources.
8. Inspect logs/metrics post-rotation to confirm no spike in handshake failures or unexpected reconnects.

**Experiments must stay isolated** from real payments/orders; never place expired certs, private keys, or production passwords in source repos, CI logs, or labs.

## 20. Combined Scenario: Valid TLS Yet Still Receiving 403

Suppose after renewal, the application logs:

```text
TLS handshake:
  OK: certificate unexpired, chain trusted, SAN matches
SASL authentication:
  OK: user orders-consumer
Vhost opening:
  OK: orders-prod
Spring RabbitAdmin:
  FAIL: queue.declare orders.created.q -> 403 ACCESS_REFUSED
```

**The root cause is not the certificate.** The runtime consumer holds queue `read`, whereas `RabbitAdmin` called active declare requiring `configure` (and for queues with a DLX, also queue `read` and DLX `write`). Fix this by provisioning topology with a dedicated account and disabling runtime auto-declaration when unneeded—**not** by giving publishers/consumers full ACLs.

Conversely, if `SSLHandshakeException` occurs **before** the broker logs authentication success, widening queue permissions will fix nothing. Verify the exact endpoint, SAN, chain, truststore, client cert, expiry, and TLS parameters.

## 21. Production Incident Runbook

| Symptom | Priority Check | Decisive Evidence | Action |
|---|---|---|---|
| Cannot connect AMQPS | `s_client` + app exception + logs | Expired cert / SAN / chain / CA | Rotate cert/CA/truststore, test fresh handshake |
| Only some connections fail intermittently | Per-node certs + LB backends | One node/ingress holds old serial | Finish missing rotation; drain traffic off broken node |
| Login refused after secret change | Auth logs + secret version | Credential/mapping mismatch | Sync/rotate secret, reconnect |
| Authn OK, vhost refused | `list_user_permissions` | Missing permission entry on vhost | Grant vhost access per least privilege |
| Consumer startup 403 | `RabbitAdmin`/queue declarations | Missing `configure`/other rights | Separate topology provisioner |
| Publisher 403 | Exchange name and write regex | Published to wrong exchange/`amq.default` | Fix exchange or narrow exact permission |
| Channel 404/406 | Topology state + x-args | Missing/inequivalent resource | Provision/migrate; never grant `.*` |
| New cert on disk, old cert served | `s_client` + diagnostics | PEM cache or LB terminator | Reload/clear cache; verify right endpoint |
| Queue backlog grows after TLS incident | Queue metrics + app reconnects | Producer/consumer failed to recover | Check outbox, unacked, redeliveries, and DLQs |
| Missing per-publish lines in broker logs | Logging semantics | RabbitMQ does not log every message | Use app audit, confirms/returns, metrics |

### Auditable Investigation Order

1. Record **UTC timestamp**, node, vhost, user, endpoint, app version, and correlation ID.
2. Read-only checks first: permission lists, certificate status, broker/app logs, auth attempt metrics.
3. Classify the failure into the exact layer: TLS → authentication → vhost → resource ACL → messaging/business.
4. Correlate with recent changes: PKI rotation, secrets, deployments, topology/policy/ACL edits.
5. Apply the minimal owner-approved fix; never disable TLS verification or open `.*`.
6. Verify using a **fresh connection**, right service account, and target resource.
7. Verify publisher confirms/returns, consumer ACKs, and business DB—not just listener health.
8. Save RCA/timeline/evidence and add monitors/runbooks to prevent recurrence.

## 22. Periodic Security Checklist

| Suggested Cadence | Activity | Saved Evidence |
|---|---|---|
| Every deploy | TLS canary, critical ACL ALLOW/DENY checks, broker errors | Test output, deployment ID |
| Daily | Auth failure rate, 403 logs, reconnect spikes, cert expiry alerts | Dashboard/alert history |
| Weekly | Diff users/vhosts/permissions; hunt overly broad `.*` | IaC change report |
| Weekly | Inspect CA/leaf/client certs across all nodes/LBs | Inventory with `notAfter` and owner |
| Pre-rotation | Chain/SAN/hostname, rollback, CA transition | PKI ticket/approval |
| Post-rotation | Live endpoint serial, fresh TLS handshake, queue recovery | Canary test, metrics |
| Post-incident | Security review, secret revocation, audit logs, business reconciliation | RCA and action items |

Use this schedule strictly as a baseline rather than replacing organizational security policies and audit mandates. For short-lived certificates, monitoring and rotation must be **automated** and far more frequent.

## 23. Anti-Patterns to Eliminate

| Anti-Pattern | Risk | Right Approach |
|---|---|---|
| Granting `.* .* .*` whenever seeing 403 | Over-privileging; hides topology mistakes | Fix regex strictly on required resource |
| Checking only `list_users` | User may still lack vhost permissions | Read permissions per user and vhost |
| Claiming TLS is fine because `notAfter` is valid | Chain/SAN/trust/EKU can still fail | Test live handshake with hostname verification |
| Checking only node A of a cluster | Nodes B/C or proxies may hold stale certs | Inspect every node and endpoint |
| Replacing cert file and calling rotation done | TLS PEM cache/terminator still serves old cert | Clear cache/reload and test fresh connection |
| Turning off SSL verification so apps run | Breaks peer authentication; MITM risk | Fix cert/CA/SAN |
| Leaving debug logging on permanently as message audit | Overhead and data-exposure risk | Build dedicated business auditing |
| Seeing no per-ACK logs → assuming "lost logs" | Broker intentionally skips per-delivery logs | Combine metrics + publisher/consumer logs |
| Assuming `read` only inspects a queue | `queue.purge` also needs `read` | Protect consumer credentials |
| Treating `clear_permissions` as instant revocation | Connections can cache authorization | Close connections / revoke user |
| Monitoring only authentication failures | Valid users can still trigger 403 ACL denials | Monitor authz logs + tests |
| Logging passwords/private keys/PII payloads | Security breach | Mask secrets and log minimal metadata |
| Treating publisher ACK as business ACK | Broker confirm does not prove consumer processed | Use outbox/inbox, consumer ACK, and DB state |

## 24. Self-Check Questions

1. Why does a successful TLS handshake not prove a publisher can publish?
2. Where does a user with a valid password but no permissions in `orders-prod` fail?
3. What permission does `basic.publish` require on an exchange? What does `basic.consume` require on a queue?
4. Which permissions does `queue.bind` need on the destination queue and source exchange?
5. Why does `queue.purge` make `read` permission sensitive?
6. Why is `^orders[.]events$` safer than `^orders.*` when targeting a single exchange?
7. After changing an ACL, why must you re-test on a fresh connection?
8. How do `403 ACCESS_REFUSED`, `404 NOT_FOUND`, and `406 PRECONDITION_FAILED` differ?
9. Is a cert with 90 days left yet wrong SAN valid to clients?
10. What does exit code 0 from `openssl x509 -checkend 2592000` mean?
11. Why is `openssl x509 -in bundle.pem` insufficient when a bundle holds multiple certs?
12. Why can `openssl s_client` against an LB and `rabbitmq-diagnostics certificates` on a node disagree?
13. Can an expired root/intermediate CA cause the certificate expiration API to fail?
14. Does `ssl:clear_pem_cache().` issue new certificates?
15. Why does CA rotation require clients trusting the new CA before the broker swaps certs?
16. Does RabbitMQ automatically log every publish/deliver/ACK?
17. To audit individual business transactions, what evidence is needed beyond broker logs?
18. Why can auth-attempt-by-source metrics create cardinality problems?
19. Does `spring.rabbitmq.dynamic=false` disable a custom `RabbitAdmin` bean?
20. If a consumer account is denied active declare while consuming works, is that a TLS error?

**Answer hints:** (1) TLS only secures/verifies peers while ACLs are separate; (2) opening vhost; (3) write exchange / read queue; (4) write destination queue / read source exchange; (5) purge deletes backlog; (6) regex restricts exact name; (7) authz caching; (8) missing rights / nonexistent / inequivalent declaration; (9) no; (10) does not expire within 30 days; (11) reads only one PEM cert; (12) endpoint terminator/cache differs; (13) yes; (14) no, only clears cache; (15) avoids breaking client trust; (16) no; (17) app audit, `eventId`, outbox/inbox, DB outcomes, confirms/ACKs; (18) source IPs/usernames can be unbounded; (19) no; (20) no, missing `configure`.

## 25. Key Takeaways

- RabbitMQ security requires auditing **TLS certificates/chains/hostnames**, **authentication**, **vhosts**, **resource permissions**, and **messaging/business outcomes** layer by layer.
- `ACCESS_REFUSED` is not always a wrong password: identify user, vhost, operation, resource, and reply code; never open `.*` to hide problems.
- **Unexpired certificates are not enough**: verify SAN, CA chain, truststore, EKU, client certificates, and the actual live endpoint.
- Run `openssl x509 -checkend`, `openssl s_client`, `rabbitmq-diagnostics check_certificate_expiration`, and HTTP health API checks **across every node and endpoint**.
- TLS renewal includes swapping cert/key/CA, handling the PEM cache, testing a **fresh connection**, monitoring post-rollout errors, and planning trust transitions/rollbacks.
- RabbitMQ logs connection/authn/authz errors yet **does not log individual publishes/ACKs by default**; business auditing comes from application logs, outbox/inbox, databases, and proper monitoring.
- Maintain **least privilege**, secure secrets, PII-free logs, expiration and auth-failure alerts, and runbooks with clear owners and change auditability.

## References

- [RabbitMQ — Authentication, Authorisation, Access Control](https://www.rabbitmq.com/docs/access-control): vhost permissions, `configure/write/read`, 403, revocation, and auth cache.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): TLS listeners, X.509 chains/SANs, Java Client, mTLS, and `ssl:clear_pem_cache().`.
- [RabbitMQ — Troubleshooting TLS-enabled Connections](https://www.rabbitmq.com/docs/troubleshooting-ssl): handshake failures, file/key formats, and PEM read permissions.
- [RabbitMQ — Logging](https://www.rabbitmq.com/docs/logging): logged vs. unlogged events, log outputs, file/console, `log_tail`, and debug.
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): certificate-expiration health endpoint, auth attempts, and listener checks.
- [RabbitMQ — rabbitmq-diagnostics Reference](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8): `certificates`, `check_certificate_expiration`, `listeners`, and `log_tail`.
- [RabbitMQ — Prometheus Monitoring](https://www.rabbitmq.com/docs/prometheus): auth attempts/connection metrics and cardinality cautions.
- [RabbitMQ — Authentication Failure Notifications](https://www.rabbitmq.com/docs/auth-notification): login failures and AMQP client notifications.
- [Spring Boot 3.5 — Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/): `spring.rabbitmq.ssl.*`, `dynamic`, listener config.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `RabbitAdmin`, exchange/queue/binding provisioning.
