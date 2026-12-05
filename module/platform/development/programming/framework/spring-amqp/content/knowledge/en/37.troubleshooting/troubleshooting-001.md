# Connection Failures Caused by Address, Virtual Host, TLS, or Access Permissions

A Spring Boot application using **Spring AMQP** may start normally on a developer machine, yet when deployed to Docker, Kubernetes, or staging it repeatedly reports `Connection refused`, `ACCESS_REFUSED`, `SSLHandshakeException`, or `Failed to declare queue`. Even though they appear alongside `RabbitTemplate` or `@RabbitListener`, these errors **do not share a single root cause**: some occur before the TCP handshake; some occur after TLS has been established; some occur during authentication or virtual host selection; and some only arise when the application declares exchanges, queues, bindings, or starts consuming.

Therefore, fixing a "cannot connect" error by increasing retries, disabling TLS, or granting `.*` permissions on all resources rarely resolves the root cause and introduces security risks. A more effective approach is to go through **the connection layers in order**, gather evidence on **both the client and RabbitMQ broker sides**, and then verify that the business flow has recovered.

This article belongs to the **Troubleshooting** chapter of the **SPRING_AMQP** module. It uses the context of `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, publisher confirms, consumer acknowledgements, retries, dead-lettering, and system observability to help distinguish **address errors**, **virtual host errors**, **TLS errors**, and **access permission errors**.

## 1. Identify Symptoms Before Changing Configuration

| Common symptom / indicator | Layer to check first | Avoid jumping to this conclusion |
| --- | --- | --- |
| `UnknownHostException` or `Name or service not known` | DNS/hostname | Wrong RabbitMQ password |
| `ConnectException: Connection refused` | TCP listener, host, port, service/endpoints | Broker intentionally rejected due to ACL |
| `ConnectTimeoutException` / `SocketTimeoutException` on initial connect | Network routing, firewall, load balancer, network policy | Queue does not exist |
| `No route to host` | Network routing, firewall/host network | RabbitMQ exchange not declared |
| `SSLHandshakeException`, `PKIX path building failed` | TLS trust/CA, chain, hostname, protocol | Account lacks consume permission |
| `certificate_unknown`, `bad_certificate`, `unknown_ca` | Server/client certificate or mTLS configuration | Simply need to increase timeout |
| `Login was refused`, `AuthenticationFailureException` | Username, password, auth mechanism, `guest` restriction | Need to recreate queue |
| `access to vhost ... refused` | Vhost existence, user permissions on vhost | TCP not connected |
| `ACCESS_REFUSED - access to ... refused` during declare/publish/consume | `configure/write/read` permissions on the resource | No login permission |
| `404 NOT_FOUND - no queue/exchange ...` | Resource in the right vhost or misspelled name | Missing TLS permission |
| `406 PRECONDITION_FAILED` during redeclare | Incompatible queue/exchange arguments | Cannot establish TCP connection |
| Listener connected but `consumers=0` | Subscription, listener startup, queue, `read` permission, recovery | Producer definitely did not send messages |
| Publisher receives confirm ACK but consumer does not receive | Binding/routing, returns, consumer, ACK/DB | Connection failed |

This is an **orientation table**, not a one-to-one mapping between exceptions and root causes. The Spring AMQP library may wrap network/protocol errors inside `AmqpIOException`, `AmqpAuthenticationException`, `AmqpConnectException`, or other `AmqpException` types; **read the deepest `Caused by` chain alongside timestamps in the broker log**, not just the "Failed to connect" line at the top of the stack trace.

### 1.1. One Very Important Rule

**Do not conflate three different questions into one:**

1. **Is the connection established?** DNS -> TCP -> TLS (if enabled) -> AMQP handshake -> login -> open vhost.
2. **Are broker operations permitted?** Do `exchange.declare`, `queue.declare`, `queue.bind`, `basic.publish`, and `basic.consume` have the corresponding permissions?
3. **Did the business operation complete?** Was the publish routed to the right queue, did the consumer receive it, did the DB commit, and are ACK and retry/DLQ accurate?

An **already open** connection can still be rejected when `RabbitAdmin` declares a queue; a producer that **can send** can still publish to an exchange with no matching binding; a listener that **is registered** can still fail processing. Diagnosing layer by layer prevents fixing the wrong thing.

## 2. Step-by-Step Elimination Process

```mermaid
flowchart TD
    A["Application cannot communicate with RabbitMQ"] --> B{"Does DNS resolve<br/>to the right target?"}
    B -->|"No"| B1["Fix hostname, Service DNS,<br/>namespace, config override"]
    B -->|"Yes"| C{"Can TCP open<br/>to host:port?"}
    C -->|"No"| C1["Check listener, Service/endpoint,<br/>firewall, NetworkPolicy, LB"]
    C -->|"Yes"| D{"Is TLS required and<br/>did handshake succeed?"}
    D -->|"No"| D1["Match TLS port, CA/chain,<br/>SAN, client cert, SNI"]
    D -->|"Yes / Not using TLS"| E{"Did Authentication + open vhost<br/>succeed?"}
    E -->|"No"| E1["User/password, guest loopback,<br/>vhost existence/permissions"]
    E -->|"Yes"| F{"Are declare, publish, consume<br/>permitted?"}
    F -->|"No"| F1["configure/write/read,<br/>topology ownership, 404/406"]
    F -->|"Yes"| G["Check bindings, confirms/returns,<br/>consumer ACK, and DB results"]
```

**Always run tests from the same network location as the failing application.** A successful check against `rabbitmq.prod.local:5671` from your local laptop does not prove that the `orders-worker` pod in the `apps` namespace can reach that address: the two locations have different DNS, routes, firewalls, proxies, CAs, and identities.

### 2.1. Collect a Minimal "Evidence Bundle"

Before changing anything, record:

- Service/instance/pod, environment, timestamp of the error, and the most recent deployment or secret rotation.
- Actual hostname/port/TLS transport used by the **Spring ConnectionFactory**; is there an `addresses` configuration overriding them?
- Vhost name, username **without password**, auth mechanism type, and which certificate/trust bundle version is active.
- Full exception chain **with secrets redacted** and RabbitMQ logs at the exact same timestamp.
- Test results for DNS, TCP, TLS, authentication, vhost access, and resource permissions.
- Downstream effects after the error: consumer count, queue backlog, pending outbox, publisher confirm/return, retry/DLQ.

Do not paste passwords, tokens, private keys, PKCS#12 files, or AMQP URIs containing passwords into tickets, chats, diagnostic logs, or dashboards.

## 3. Inspect Which Configuration Spring Boot Is Actually Using

For **Spring Boot + `spring-boot-starter-amqp` + AMQP 0-9-1** applications, standard properties live under `spring.rabbitmq.*`:

```yaml
# application.yml — contains only non-sensitive parameters and secret names.
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST}
    port: ${RABBITMQ_PORT:5671}
    virtual-host: ${RABBITMQ_VHOST}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    connection-timeout: 10s
    requested-heartbeat: 30s
    ssl:
      enabled: true
      verify-hostname: true
      validate-server-certificate: true
```

`${...}` placeholders are resolved by Spring at runtime. Never commit real passwords or private keys into Git files; secrets must come from authorized external sources.

### 3.1. `addresses` Can Override `host/port`

If you have a configuration like:

```yaml
spring:
  rabbitmq:
    host: rabbitmq-staging.internal
    port: 5671
    addresses: "amqp://rabbitmq-dev.internal:5672"
```

then in Spring Boot AMQP 0-9-1, **`addresses` is used instead of `host` and `port`**. Looking only at `host` can mislead you into diagnosing the wrong target. The name `addresses` (plural) applies to the 0-9-1 branch; **RabbitMQ-specific AMQP 1.0** uses a different property: `spring.amqp.rabbitmq.address` (singular).

If switching from host/port format to URI format, also verify **`amqp://` vs `amqps://`**, the vhost in the URI, and the credentials included. Never put URIs containing passwords directly in production configuration examples.

### 3.2. Choose the Right Protocol Branch

| Integration | Property prefix | Typical client/container | Notes |
| --- | --- | --- | --- |
| RabbitMQ AMQP **0-9-1** | `spring.rabbitmq.*` | `RabbitTemplate`, `CachingConnectionFactory`, classic `@RabbitListener` container | Primary scope of this article |
| Spring AMQP 4.x RabbitMQ AMQP **1.0** | `spring.amqp.rabbitmq.*` | `RabbitAmqpTemplate`, `RabbitAmqpListenerContainer` | Does not use the same ConnectionFactory bean as 0-9-1 |
| Generic AMQP **1.0** | `spring.amqp.*` | Generic `AmqpClient` and `@AmqpListener` | Uses different client/properties |
| Native RabbitMQ **Stream protocol** | `spring.rabbitmq.stream.*` depending on integration | `RabbitStreamTemplate`, `StreamListenerContainer` | Native stream protocol, typically port 5552 |

**Right host and port with the wrong protocol will still fail to handshake.** RabbitMQ can support AMQP 0-9-1 and AMQP 1.0 on regular AMQP listeners; the RabbitMQ native Stream protocol does **not** use port 5672 as its default stream port.

### 3.3. Why Is a Profile Being Ignored?

Check `spring.profiles.active`, `SPRING_RABBITMQ_*` environment variables, secret mounts, Config Server/Kubernetes, and startup arguments. A runtime override can revert the application back to `localhost` or vhost `/` even when `application-prod.yml` is written properly.

When checking effective configuration, log only **logical host, port, TLS enabled, vhost name, and approved username**; do not dump the entire `Environment` or property map as that may expose passwords. Distinguish between **the property source holding values** and **the actual ConnectionFactory** when the application defines custom beans that bypass auto-configuration.

## 4. Addressing: DNS, localhost, and Port Are Not the Same Failure

### 4.1. `localhost` Inside a Container Means That Container

This is a common mistake when moving an application from a developer machine to Docker/Kubernetes:

```text
Developer machine:
  app on host -> localhost:5672 -> RabbitMQ running on host

Docker Compose:
  app container -> localhost:5672 -> the app container itself, NOT the broker
  app container -> rabbitmq:5672 -> rabbitmq service on the Compose network

Kubernetes:
  app pod -> localhost:5672 -> the app's own pod/network namespace
  app pod -> rabbitmq.messaging.svc.cluster.local:5672
             -> RabbitMQ Service in the messaging namespace (if configured)
```

In Docker Compose, the **service name** is resolved via the Compose network's DNS; host-published ports are generally for connections from the host, whereas container-to-container traffic should use the **container/service port**. In Kubernetes, the Service, Endpoints/EndpointSlices, and NetworkPolicy must all allow traffic from the application pod to the broker. DNS names in the diagram are examples only; adjust them to match your actual namespace.

### 4.2. Common Ports and the Risk of Mixing Them Up

| Default port | Service | Used for |
| --- | --- | --- |
| `5672` | AMQP **without TLS** | `RabbitTemplate`/AMQP client if the broker exposes a plaintext listener |
| `5671` | AMQP **with TLS** | Spring AMQP with SSL/TLS properly enabled |
| `15672` | Management HTTP | Admin UI/API, **not** AMQP |
| `15671` | Management HTTPS | Admin UI/API over TLS, **not** AMQP |
| `5552` | Native RabbitMQ Stream protocol | Stream clients; not a regular AMQP 0-9-1 port |
| `25672` | Erlang distribution | Broker node/CLI clustering, not an app publishing port |

These ports are **defaults**, not immutable rules. RabbitMQ, reverse proxies, or load balancers may use different ports. Inspect the actual listeners on the broker before concluding.

### 4.3. Network Checks That Do Not Require Passwords

From the exact failing machine/container/pod:

```bash
# 1) DNS: which IP is returned? Commands depend on image and OS.
getent hosts rabbitmq.prod.internal
nslookup rabbitmq.prod.internal

# 2) TCP: only checks network reachability to the chosen port.
nc -vz -w 5 rabbitmq.prod.internal 5671

# 3) Broker-side (operator): which ports is the broker listening on?
rabbitmq-diagnostics listeners
```

If a minimal image lacks `getent`, `nslookup`, or `nc`, use an **authorized debug container** placed in the same namespace/network context and subject to the same network policy; do not install arbitrary tools into production images just to test. On Windows, you can use `Test-NetConnection rabbitmq.prod.internal -Port 5671`.

**Interpret results accurately:**

- DNS failure -> fix hostname, DNS search domain, namespace, resolver, or app config.
- DNS succeeds but TCP `refused` -> target may not be listening on that port, Service has no valid endpoints, a proxy sent RST, or traffic routed to the wrong host.
- TCP `timeout` -> suspect firewall, NetworkPolicy, routing, LB, or overloaded broker; distinguish from DNS timeout.
- TCP succeeds -> **only confirms the port is open**; does not prove TLS, credentials, vhost, or publish/consume permissions.

## 5. Kubernetes, Docker, and Load Balancers: Inspect the Real Path

A valid hostname may resolve to a Service **with no ready endpoints** or connect to a node not listening for AMQP. Check:

```bash
# Read-only illustrative example; replace namespace and Service name for your deployment.
kubectl get svc -n messaging rabbitmq -o wide
kubectl get endpointslice -n messaging \
  -l kubernetes.io/service-name=rabbitmq
kubectl get pods -n messaging -o wide
kubectl get networkpolicy -n messaging
```

These commands **do not confirm** that traffic from the `apps` namespace is allowed into `messaging`; inspect both ingress **and** egress policies, service mesh, mTLS/proxy sidecars, cloud firewalls, and workload-level DNS.

For AMQP load balancers:

- Use **TCP/TLS passthrough** or intentional TLS termination/re-encryption; do not route AMQP clients through an HTTP proxy that only supports request–response.
- Health checks must probe the **actual AMQP listener** or at least the designed TCP endpoint; do not confuse Management HTTP health with AMQP listener health.
- The TLS server certificate must match the **DNS name the client connects to**; if certificates live on the backend while clients talk via the LB DNS name, check SAN and SNI.
- Heartbeat/idle timeouts between a load balancer and long-lived AMQP connections can cause **periodic reconnects**, which differ from initial connection refusals.
- If a broker cluster has nodes rebooting, verify which `addresses` list/DNS/LB the client uses and whether recovery is properly configured.

Do not set connection retries to an infinite loop without backoff: when a broker is unhealthy, a reconnect storm can make it even harder for the cluster to recover.

## 6. Distinguish TCP Connect Failure from AMQP Login Rejection

`java.net.ConnectException: Connection refused` usually means TCP could not be established to the target, whereas RabbitMQ `ACCESS_REFUSED` can happen **after TCP/TLS is already working**.

```mermaid
sequenceDiagram
    participant A as Spring AMQP client
    participant N as Network/LB
    participant R as RabbitMQ
    A->>N: DNS + TCP SYN
    N->>R: TCP connect
    R-->>A: TCP established
    opt TLS enabled
      A->>R: TLS ClientHello / SNI
      R-->>A: TLS certificate + handshake
    end
    A->>R: AMQP protocol header, SASL login
    R-->>A: Authentication OK or refused
    A->>R: connection.open(vhost)
    R-->>A: Vhost access OK or refused
    A->>R: channel.open + declare / publish / consume
    R-->>A: Operation OK or channel exception
```

**Why you should not "fix" it with timeouts:**

- `UnknownHostException` cannot be cured by `connection-timeout=60s`.
- `Login was refused` cannot be cured by increasing heartbeat.
- Certificate/hostname errors cannot be cured by disabling verification.
- `ACCESS_REFUSED` during `basic.consume` cannot be cured by adding more consumer threads.

Only increase timeouts when there is **evidence of connecting to the right target with acceptable high network/handshake latency**, while also addressing the underlying cause (routing, broker resource pressure, DNS, or LB).

## 7. TLS: Right Port Is Not Enough, You Must Verify the Right Broker

When using TLS, both client and RabbitMQ must agree on transport and certificate trust. Common errors:

| Symptom | Common origin | Remediation |
| --- | --- | --- |
| TLS-enabled client connects to plaintext port `5672` | Transport mismatch | Use the actual TLS listener or fix client config |
| Plaintext client connects to TLS port `5671` | Broker expects TLS ClientHello, client sends AMQP header | Enable client SSL/TLS on the right port |
| `PKIX path building failed` | Missing CA/intermediate or wrong truststore | Provide valid CA/chain trust; do not use trust-all |
| `No subject alternative DNS name matching ...` | Connected host is not in SAN | Fix DNS/SAN or reissue certificate |
| `certificate expired` | Expired cert / large clock skew | Rotate cert, check system time |
| `unknown_ca` / `bad_certificate` | Broker does not trust client cert or client does not trust broker | Verify trust direction and mTLS configuration |
| `handshake_failure`, `protocol_version` | TLS version/cipher, proxy, certificate purpose | Inspect logs on both sides, verify TLS policy |
| Fails only through LB, direct broker succeeds | SNI, TLS termination, hostname mismatch, backend routing | Check LB policy and server certificate |

**Never replace certificate validation with `verify-hostname=false` or `validate-server-certificate=false` in production.** Doing so can allow the client to talk to an impersonated server undetected.

### 7.1. Spring Boot SSL Bundles for Trusting the Right CA

With Spring Boot supporting SSL bundles:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.prod.internal
    port: 5671
    virtual-host: orders-prod
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    ssl:
      enabled: true
      bundle: rabbitmq-trust
      verify-hostname: true

  ssl:
    bundle:
      pem:
        rabbitmq-trust:
          truststore:
            certificate: "file:/run/certs/rabbitmq/ca-chain.pem"
```

In this example, `ca-chain.pem` is the CA/intermediate trust material the application is permitted to use to verify the **broker**; a private key is not needed for server-authenticated TLS alone. Verify that `spring.rabbitmq.ssl.bundle` is supported in your **actual Spring Boot version**, and that the CA file is mounted with the right path and permissions.

If your organization uses PKCS#12/JKS truststores instead of PEM, use `spring.rabbitmq.ssl.trust-store`, `trust-store-type`, and `trust-store-password` according to Spring Boot. Do not configure multiple conflicting TLS sources at once and guess which one takes precedence.

### 7.2. Verify TLS with OpenSSL

```bash
# Tests TLS handshake/certificate only — not AMQP login.
openssl s_client \
  -connect rabbitmq.prod.internal:5671 \
  -servername rabbitmq.prod.internal \
  -verify_hostname rabbitmq.prod.internal \
  -CAfile /run/certs/rabbitmq/ca-chain.pem \
  -verify_return_error
```

This is a **read-only** connectivity/trust test and does not require a RabbitMQ password. Inspect `Verify return code`, the certificate chain, Subject Alternative Name, and error messages. `-servername` sends **SNI** when required; `-verify_hostname` actively validates the hostname. If the broker enforces mTLS, a test without a client certificate/key will fail as expected by policy.

After TLS succeeds, OpenSSL does not automatically send an AMQP protocol header; the broker may close the socket after a timeout. **This is not evidence of a TLS failure**, simply that `s_client` is not a full AMQP client.

## 8. mTLS: Distinguish Certificate Verification from AMQP Accounts

With **mutual TLS**, the client must present a certificate and private key; the broker must also trust the CA that signed the client certificate. However:

- **TLS client certificate verification** is a transport-channel authentication layer.
- **AMQP authentication** may still require username/password via SASL PLAIN.
- Only when RabbitMQ is configured for certificate authentication (for example, plugin `rabbitmq_auth_mechanism_ssl` and SASL `EXTERNAL`) and the client selects that mechanism can the certificate replace username/password for RabbitMQ login.
- **Vhost/resource permissions** remain the subsequent **authorization** step, even after certificate authentication succeeds.

Example PEM bundle configuration for mTLS, **still using AMQP username/password**:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.prod.internal
    port: 5671
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: orders-prod
    ssl:
      enabled: true
      bundle: rabbitmq-mtls
      verify-hostname: true

  ssl:
    bundle:
      pem:
        rabbitmq-mtls:
          truststore:
            certificate: "file:/run/certs/rabbitmq/server-ca.pem"
          keystore:
            certificate: "file:/run/secrets/rabbitmq/client.crt"
            private-key: "file:/run/secrets/rabbitmq/client.key"
```

The private key must be mounted securely under the workload's permissions. Replacing client key or CA files on the filesystem **does not automatically reload** an already-open TLS context/connection; a rolling restart or a tested framework-supported reload mechanism may be required.

### 8.1. Using OpenSSL to Test the mTLS Direction

```bash
# Run only in an environment authorized to access the client key.
# Avoid enabling verbose shell tracing that could expose sensitive info.
openssl s_client \
  -connect rabbitmq.staging.internal:5671 \
  -servername rabbitmq.staging.internal \
  -verify_hostname rabbitmq.staging.internal \
  -CAfile /run/certs/rabbitmq/server-ca.pem \
  -cert /run/secrets/rabbitmq/client.crt \
  -key /run/secrets/rabbitmq/client.key \
  -verify_return_error
```

This test validates many TLS/mTLS issues, **but does not verify that the AMQP connection has permission to access `orders-prod` or consume `orders.jobs`**. Do not copy private keys to a personal laptop just for convenient debugging; prefer running from an environment authorized to access the key.

## 9. Virtual Host Is Both a Namespace and a Permission Boundary

A RabbitMQ virtual host (*vhost*) isolates exchange names, queues, bindings, and permissions. Queue `orders.jobs` in vhost `orders-prod` is **different** from a queue with the same name in vhost `/`.

Common scenarios:

1. The application omits `spring.rabbitmq.virtual-host`, so it connects to the **default** vhost `/` instead of the intended environment vhost.
2. Vhost `orders-prod` **does not exist** on the target broker/cluster.
3. The user authenticated, but is **not authorized to access that vhost**.
4. The vhost was entered, but queues/exchanges in that namespace have not been provisioned yet.
5. The URI contains `/` characters in the vhost name that are not properly **percent-encoded**.

### 9.1. Configuring the Virtual Host Name in Spring Boot

**The clearest way** when using separate host/port properties:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.prod.internal
    port: 5671
    virtual-host: orders-prod
    ssl:
      enabled: true
```

If you want to use the **default vhost named `/`**, set:

```yaml
spring:
  rabbitmq:
    virtual-host: "/"
```

Do not confuse the vhost name `/` with a URL path. In an `amqp://` or `amqps://` URI, **the vhost must be a single segment**; slash characters inside the vhost name must be percent-encoded:

| Actual vhost | URI vhost component | Example URI without userinfo |
| --- | --- | --- |
| `/` | `%2F` | `amqps://broker.internal:5671/%2F` |
| `orders-prod` | `orders-prod` | `amqps://broker.internal:5671/orders-prod` |
| `/team/orders` | `%2Fteam%2Forders` | `amqps://broker.internal:5671/%2Fteam%2Forders` |

Specifically, `amqp://broker.internal:5672/` with a trailing slash and an **empty vhost** is not equivalent to `/%2F`, which is the default vhost `/`. When using the `addresses` property with URIs, verify the scheme, vhost path, username/password, and overrides.

### 9.2. Check Existing Vhosts and User Permissions

Only authorized operators should run the following commands:

```bash
# View existing vhosts; does not modify data.
rabbitmqctl list_vhosts

# View permissions on the target vhost.
rabbitmqctl list_permissions -p orders-prod

# View which vhosts a user has permissions on.
rabbitmqctl list_user_permissions orders-worker
```

RabbitMQ typically **does not automatically grant permissions** when creating a new vhost. Therefore, a user being able to log into vhost `/` while being denied on `orders-prod` is completely normal. **Creating vhosts** and **granting permissions** must follow ownership processes (IaC/operator); do not have runtime code auto-create vhosts on error.

### 9.3. Clues in Broker Logs

Distinguish between:

- `vhost 'orders-prod' not found` or similar message -> check vhost existence.
- `access to vhost 'orders-prod' refused for user 'orders-worker'` -> the user reached the vhost-open step but lacks vhost permissions according to the backend/policy.
- `user 'orders-worker' authenticated and granted access to vhost 'orders-prod'` -> authentication + vhost open succeeded; if errors persist, move on to **resource permissions** and topology.

Exact messages vary across RabbitMQ/client versions. Correlate using **timestamp, username, vhost, peer address, and connection identifier**, rather than searching for one fixed string.

## 10. Authentication: Wrong Password, Wrong Secret, or `guest` User?

After TCP (and TLS if enabled), the client authenticates with RabbitMQ. Wrong username/password or authentication mechanism can cause the connection to close **before a channel is created**.

| Cause | Safe verification method |
| --- | --- |
| Wrong username or deleted user | `rabbitmqctl list_users` or identity backend; compare **names**, do not print passwords |
| Stale password after rotation | Check secret **version**, pod revision, rollover timing, broker auth logs |
| App uses a different profile | Check effective `spring.rabbitmq.username` and config source without printing password values |
| Missing environment variable/secret mount | Verify key name, mount path, and read permissions; avoid falling back to `guest` |
| LDAP/OAuth/external auth backend error | Check broker plugin/backend logs and availability |
| SASL mechanism mismatch | Verify whether the client uses PLAIN or EXTERNAL as designed |
| Using `guest` from another machine | By default RabbitMQ only allows `guest` logins from loopback |

**Never use the `guest/guest` account for production applications.** Relaxing `loopback_users` to allow remote `guest` access is usually dangerous, especially with the default password. Create dedicated service accounts per environment/role with centrally managed secrets.

### 10.1. Why Does Rotation Cause Intermittent Errors?

An app with a long-lived connection authenticated with old credentials can **keep working** until it reconnects, whereas new pods using the rotated unmatched secret fail immediately (or vice versa). This creates the illusion of random failures across instances.

During rotation:

1. Identify **which secret version each pod is using** without reading/printing the values.
2. Use a rolling update plan or a tested connection refresh mechanism.
3. Verify new connections with the new identity before revoking the old identity.
4. When immediate revocation is needed, consider **closing live connections** for the old user following operator procedures.
5. Monitor unknown publisher confirms, consumer redeliveries, outbox, and business outcomes.

A rotated secret on a volume **does not guarantee** that `CachingConnectionFactory` updates its cached credentials and reconnects automatically; verify the specific application's bean/connection lifecycle.

## 11. Authorization: Successful Login Can Still Be Denied Operations

In RabbitMQ, resource permissions are typically **three regexes per vhost**:

- **`configure`:** declare/create/delete resources.
- **`write`:** write/publish to matching resources.
- **`read`:** receive/read from matching resources.

AMQP 0-9-1 operations can require combinations of permissions across **different resources**.

| Common operation | Key permissions to check | Resource |
| --- | --- | --- |
| `exchange.declare` | `configure` | Exchange being declared |
| `queue.declare` (active, not passive) | `configure` | Queue being declared |
| `basic.publish` to exchange | `write` | Target exchange |
| `basic.consume` | `read` | Queue being subscribed to |
| `basic.get` | `read` | Queue being read |
| `queue.bind` | `write` on queue and `read` on source exchange | Both resources |
| Declare queue with DLX | Additional DLX-related permission checks depending on broker | Queue and DLX exchange |
| `queue.purge` | `read` per the AMQP 0-9-1 permission model | Queue |

**Do not infer permissions solely from "producer" or "consumer" labels.** A consume-only application that uses `RabbitAdmin` to auto-declare queues/bindings at startup may need **`configure`** and bind-related permissions. If production topology is already provisioned via IaC, runtime apps may need only minimal `write`/`read`.

### 11.1. Role-Based Permission Example

Suppose exchange `orders.events` and queue `orders.jobs` were already created by the platform team in vhost `orders-prod`:

```bash
# REFERENCE EXAMPLE — commands below MODIFY PERMISSIONS.
# Only authorized operators should execute via IaC/change request.

# Runtime publisher: cannot declare/consume, only publish to the specific exchange.
rabbitmqctl set_permissions -p orders-prod orders-api \
  '^$' '^orders\.events$' '^$'

# Runtime listener: cannot declare/publish, only consume from the specific queue.
rabbitmqctl set_permissions -p orders-prod orders-worker \
  '^$' '^$' '^orders\.jobs$'
```

`^$` matches no resource names and is used to restrict that permission category. The commands above **do not grant topology declaration rights**. If the app's `RabbitAdmin` still tries to create queues/bindings, `ACCESS_REFUSED` may occur at startup; the proper fix is to **separate provisioning from runtime** or grant the exact minimal permissions matching defined responsibilities, **not** adding `.*` across the entire vhost just to silence the error.

**RabbitMQ version note:** **passive declare** permissions follow different rules from active declare and have changed across releases. When building health checks or calling `RabbitAdmin.getQueueProperties(...)`, verify the exact broker release running rather than assuming a "queue exists" check needs no permissions.

### 11.2. Do Not Confuse Channel Errors with Connection Errors

A producer may authenticate and open a vhost, then execute `basic.publish` to an unauthorized exchange -> the broker **closes the channel** with `ACCESS_REFUSED`. The connection may remain open. Spring's `CachingConnectionFactory` may open/borrow another channel, yet subsequent operations continue failing until **the permission or resource is fixed**.

Similarly, `@RabbitListener` can fail to register a consumer due to missing `read` permission on the queue. Observe **per-queue consumer count** and listener events; checking `connection isOpen` alone is insufficient.

## 12. Topology Errors Differ from Connection Errors

Once an application has connected and authenticated, the following errors can still block message flow:

| Error | Common cause | Remediation |
| --- | --- | --- |
| `404 NOT_FOUND - no queue 'orders.jobs'` | Queue does not exist in the **right vhost**, wrong name, or queue was deleted | Check topology owner, queue existence, lifecycle, and bindings |
| `404 NOT_FOUND - no exchange 'orders.events'` | Producer sends to an unprovisioned exchange or wrong vhost | Declare exchange per change plan; test routing |
| `406 PRECONDITION_FAILED - inequivalent arg ...` | `RabbitAdmin` redeclares an existing queue with different durable/type/arguments | Align definitions or migrate to a new queue |
| `ACCESS_REFUSED` during `queue.bind` | Missing binding resource permissions | Check `write` on queue and `read` on exchange |
| Publish succeeds but queue receives nothing | Routing key does not match binding, queue in different vhost, unexpected exchange type | Inspect bindings, `mandatory`/returns, alternate exchange |
| `@RabbitListener` does not start / stays in recovery | Missing queue, read permission, listener autoStartup, consumer/executor count | Spring container logs/events, queue existence, broker consumers |

**Never delete a queue containing messages just to fix `406 PRECONDITION_FAILED`.** Queue types (classic/quorum/stream) cannot be changed by redeclaring in place. Create a new queue/version, shift routing cleanly, drain, and reconcile the old backlog before deleting the resource.

### 12.1. Why Can `RabbitAdmin` Cause Apparent "Connection Errors"?

`RabbitAdmin` can automatically declare `Exchange`, `Queue`, and `Binding` beans when a connection is established. If the runtime principal only has consumer `read` permission yet is still asked to declare queues, RabbitMQ rejects the declaration. Operators see errors in app logs on startup/reconnect and mistake them for network errors.

Things to verify:

1. Who is the **topology owner**: the app service, platform operator, or IaC?
2. Do the queue/exchange/binding beans match the current broker definitions?
3. Is the service account expected to **declare** or only **publish/consume**?
4. If topology is managed by IaC, should runtime auto-declaration be disabled or scoped down?
5. Which permission was denied in the broker log; is it **connection open**, **channel operation**, or **listener consumer**?

Do not mistakenly "grant all users configure on the entire vhost." Keep control-plane and data-plane permissions clearly separated.

## 13. Spring AMQP: Test Each Level Without Dangerous Side Effects

Any "connectivity" test must clearly state what it proves.

### 13.1. Connection/Channel Smoke Test

When the application has auto-configured `RabbitTemplate`:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class RabbitConnectivityProbe {
    private final RabbitTemplate rabbitTemplate;

    public RabbitConnectivityProbe(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public boolean canOpenChannel() {
        // Forces Spring to acquire a connection and channel from ConnectionFactory.
        // Does not declare, publish, consume, or delete messages.
        Boolean opened = rabbitTemplate.execute(channel -> channel.isOpen());
        return Boolean.TRUE.equals(opened);
    }
}
```

This is an **intentional diagnostic technique**, not necessarily something to call on every HTTP request. Returning `true` shows the app could open/borrow an AMQP channel at that moment; **it does not prove** queue read permissions, exchange write permissions, or that downstream business processing succeeds.

Do not abuse this probe as a liveness check that triggers endless pod restarts when the broker is temporarily unavailable. Readiness or dependency metrics may be more appropriate; criteria also depend on producer/consumer roles and failover strategies.

### 13.2. Consumer Readiness

For `@RabbitListener`, verify:

- Is the container registered and `isRunning()`?
- Does the broker show an **actual consumer** on the right queue/vhost?
- Are there `ConsumeOkEvent`, `MissingQueueEvent`, or `ListenerContainerConsumerFailedEvent` events?
- Did the listener read/ACK a test message (if in a test environment) and update business state properly?

Example consumer error monitoring:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.listener.ConsumeOkEvent;
import org.springframework.amqp.rabbit.listener.ListenerContainerConsumerFailedEvent;
import org.springframework.amqp.rabbit.listener.MissingQueueEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class RabbitListenerDiagnostics {
    private static final Logger log =
            LoggerFactory.getLogger(RabbitListenerDiagnostics.class);

    @EventListener
    public void consumerFailed(ListenerContainerConsumerFailedEvent event) {
        log.warn("Rabbit consumer failure fatal={} reason={}",
                 event.isFatal(), event.getReason());
    }

    @EventListener
    public void missing(MissingQueueEvent event) {
        log.error("Rabbit listener queue missing: {}", event.getQueue());
    }

    @EventListener
    public void subscribed(ConsumeOkEvent event) {
        log.info("Rabbit consumer subscribed queue={}", event.getQueue());
    }
}
```

Never put `Throwable.toString()` or raw message payloads into metric labels. In logs, retain the exception class, verified non-sensitive vhost/queue names, and timestamp while stripping credentials and PII.

### 13.3. Publisher Connected but No Route

When publishing via `RabbitTemplate`, enable correlated confirms/returns if your workflow needs to know whether the broker accepted the publish and whether the message was routed:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
```

```java
// With a Spring-configured RabbitTemplate:
rabbitTemplate.setMandatory(true);
// Use CorrelationData + confirm/return per publish in business workflows;
// do not use debug publishes to work around production topology issues.
```

**A confirm ACK alone does not prove the message reached the intended queue**: an exchange can accept a message with no matching binding; with `mandatory=true`, RabbitMQ can return `basic.return` for unroutable messages. If an alternate exchange is configured, the message may be routed elsewhere without triggering a return. When a producer loses connection before receiving a confirm, the outcome is **UNKNOWN**, requiring outbox/retry with stable event IDs and idempotent consumers.

## 14. A Minimal, Easy-to-Diagnose Production Configuration

Example for Spring Boot AMQP **0-9-1** using TLS and an isolated vhost:

```yaml
# application-prod.yml — keep real secrets outside the source repository.
spring:
  rabbitmq:
    host: rabbitmq.prod.internal
    port: 5671
    virtual-host: orders-prod
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    connection-timeout: 10s
    requested-heartbeat: 30s
    ssl:
      enabled: true
      bundle: rabbitmq-prod
      verify-hostname: true
    publisher-confirm-type: correlated
    publisher-returns: true

  ssl:
    bundle:
      pem:
        rabbitmq-prod:
          truststore:
            certificate: "file:/run/certs/rabbitmq/ca.pem"

management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus"
```

Prerequisites for this configuration to work:

- The target broker actually exposes a TLS AMQP listener on port 5671 with matching DNS/SAN and CA.
- Vhost `orders-prod` exists; the service account authenticates and has role-appropriate permissions.
- Exchanges/queues/bindings are pre-declared and aligned by the platform or `RabbitAdmin`.
- Secret sources are mounted at runtime, with no fallback to demo values.
- The application uses a Spring Boot version supporting `ssl.bundle`; otherwise use the corresponding truststore properties.
- Actuator/Prometheus endpoints **must have appropriate dependencies and be network/auth protected**, never publicly exposed.

**Never keep a single "multi-environment" YAML containing all dev/staging/prod credentials.** Differences in vhost, host, CA, and identities must be injected according to deployment profile and secret policy.

## 15. System Observability When Investigating Connections and Permissions

Combine **at least three sources of evidence**:

1. **Application logs/traces:** `AmqpConnectException`, `AuthenticationFailureException`, `SSLHandshakeException`, listener events, publisher confirms/returns, retry attempts.
2. **RabbitMQ broker logs/Management:** connection accepted/closed, authentication, vhost open refused, channel exceptions, consumer subscriptions, listeners.
3. **Metrics:** connection churn, failed connections, consumer count, queue ready/unacked, channel opens/closes, redelivery, outbox pending, business completion latency.

| Observation pattern | Line of reasoning | Do not overlook |
| --- | --- | --- |
| No connections on broker, DNS failure | Wrong hostname/search domain | Runtime overrides, container namespace |
| TCP fails to open, broker not listening on port | Network/service/listener | Pod endpoints, firewall, LB |
| TCP opens, TLS failure, no auth success | TLS/cert/protocol | Port scheme, CA/SAN/mTLS, SNI |
| TLS success, auth denied | Credentials/auth mechanism | Secret version, guest restriction |
| Auth success, vhost denied | Missing vhost or user not permitted | Vhost name, per-vhost permissions |
| Vhost success, `ACCESS_REFUSED` on declare | Runtime lacks configure or wrong ownership | RabbitAdmin, resource name/permissions |
| Connection open, channels repeatedly close `404/406` | Topology mismatch | Queue name, durable/type, bindings |
| Connection open, consumer count drops to 0 | Listener startup/permissions/subscription | MissingQueueEvent, broker read ACL |
| Consumer count stable, DB not advancing | Business logic, retry, executor, transaction | No longer a simple connection issue |

### 15.1. Timestamps and Identity

Clock synchronization across app/broker/monitoring helps correlate events. Use structured connection names like **service/env/instance** (intentionally) to identify which pod owns which connection; avoid putting passwords, URIs with credentials, or high-cardinality message IDs into metric tags. During cluster restarts/rollouts, brief connection churn may be normal; evaluate it against the change timeline.

### 15.2. When Should Health Checks Fail?

- **Liveness:** temporary broker errors are not necessarily a reason for a restart loop.
- **Consumer readiness:** needs to know the listener is truly registered on the queue with valid read permissions, not merely that the process is alive.
- **Publisher readiness:** if an API can accept requests into a durable outbox, a brief broker outage may not need to fail the API immediately; without an outbox and with synchronous mandatory publishing, broker health is directly coupled.

Define health semantics based on the **business contract**, rather than copying "RabbitMQ ping = 200" across every service.

## 16. Safe-Order Troubleshooting Runbook

**Step 1 — Define the blast radius.** One pod, one namespace, all of staging, or the entire cluster? Were there recent changes to DNS/LB, deployments, secrets, certificates, vhosts, permissions, or topology?

**Step 2 — Determine the actual connection configuration.** Confirm host, `addresses`, port, scheme, vhost, TLS enabled, username, and secret version. Do not expose secrets. Check profile/overrides and any custom `ConnectionFactory` beans.

**Step 3 — Test DNS and TCP from inside the application environment.** If these fail, engage network/platform first; do not delete queues, rewrite publishers, or tweak Java listeners yet.

**Step 4 — If using TLS, verify certificates.** Run `openssl s_client` with SNI, CA, and hostname verification; for mTLS, use the proper client cert/key. Check broker logs and certificate chains.

**Step 5 — Verify auth/vhost.** Check user existence, password version, `guest` restrictions, vhost existence, and user permissions to open the vhost.

**Step 6 — Check resource ACLs and topology.** Based on actual commands: publishing requires `write` on the exchange, consuming requires `read` on the queue, active declaration requires `configure`. Check whether `RabbitAdmin` auto-declares and whether `404/406` occurs.

**Step 7 — Recover each publish/consume path.** Run a smoke test on an **authorized test** queue/exchange, verifying confirms/returns, listener subscription, database commit, and ACK. Do not purge production queues or inject test messages into live financial flows.

**Step 8 — Reconcile reliability.** Connection failures can leave **UNKNOWN** publisher results, consumer commit-before-ACK followed by redelivery, retry/DLQ accumulation, and pending outbox items. Use event IDs, idempotency, and business state sources to prevent lost or duplicated work.

**Step 9 — Monitor after recovery.** Has connection churn dropped? Is consumer count stable? Is the backlog draining, are confirm timeouts and DLQ stable, and have business SLOs recovered?

**Step 10 — Document the root cause.** Failing layer, evidence, which change resolved it, why alerts did not catch it earlier, and preventive measures.

### 16.1. What NOT to "Quick-Fix"

| Tempting but dangerous shortcut | Why you must avoid it |
| --- | --- |
| Disabling `verify-hostname` or using trust-all certs | Loses server authentication, risks rogue broker impersonation |
| Allowing remote `guest` connections | Expands attack surface with default identity |
| Granting `configure/write/read = .*` to every user | Violates least privilege, masks ownership bugs |
| Purging/deleting queues to fix declare errors | Can destroy waiting ready/unacked messages |
| Setting unlimited connection retries with no backoff | Triggers reconnect storms while the broker is weak |
| Relying solely on `RabbitTemplate.convertAndSend` throwing no exception | Does not prove routing, consumer commit, or business completion |
| Logging all properties/env to debug a wrong password | Risks leaking credentials/tokens/private keys |

## 17. Lab: Diagnosing the Four Failure Groups

Use **RabbitMQ development/Testcontainers**, test data/credentials, and a Spring Boot app with `RabbitTemplate` and `@RabbitListener`. Never run permission- or TLS-breaking experiments in production.

### Scenario A — Host, Port, and Network

1. Point the app at `localhost` inside an app container separate from the broker container.
2. Observe `Connection refused` or timeout; verify `localhost` actually resolves to the app container itself.
3. Switch to the broker's service DNS, verify `getent` and `nc` from the same network.
4. Provide the wrong port (e.g., Management HTTP instead of AMQP) to see TCP open while the AMQP handshake fails.
5. Restore the right host/port and verify the connection/channel smoke test.

**Expected outcome:** learners distinguish DNS/TCP/protocol instead of assuming every failure is a password issue.

### Scenario B — TLS and Hostname

1. Use a TLS listener with a valid dev server certificate and CA.
2. Test a client that does not trust the CA -> observe `PKIX`.
3. Test a DNS name outside the SAN -> observe hostname verification failure.
4. Test a plaintext client against a TLS port and vice versa -> compare broker handshake/protocol logs.
5. Fix CA trust, hostname, and transport **without disabling certificate verification**.

**Expected outcome:** passing TLS checks is a prerequisite before touching credentials, but does not prove publish/consume permissions.

### Scenario C — Username, Password, Vhost, and Guest

1. Create a test user and test vhost properly, initially **without permissions**.
2. Connect with the wrong password -> observe authentication failure.
3. Use the right password without vhost permissions -> observe `access to vhost refused`.
4. Grant minimal vhost permissions and reconnect.
5. To observe the `guest` remote restriction, do so only in a test network; **never modify `loopback_users` to expose guest in production**.

**Expected outcome:** distinguish invalid username/password from a missing or unauthorized vhost.

### Scenario D — Login Succeeds but Declare/Publish/Consume Fails

1. Provision exchange `orders.events` and queue `orders.jobs` using a topology admin principal.
2. Grant the publisher only `write` on the exchange, and the consumer only `read` on the queue.
3. Producer sends and consumer receives successfully when topology already exists.
4. Have the runtime consumer attempt `queue.declare` or `queue.bind` to observe operation-specific permission denials.
5. Intentionally redeclare the queue with different arguments in the test environment -> observe `406 PRECONDITION_FAILED`.
6. Fix with **proper permissions and proper topology**; do not give admin credentials to all runtimes, and do not delete queues with pending messages.

**Expected outcome:** connection/vhost authentication passes while channel operations fail are correctly identified as authorization/topology issues, not network issues.

## 18. Pre-Incident-Closure Checklist

| Item to verify | Minimum evidence |
| --- | --- |
| App connects to the right host/port | Effective ConnectionFactory config, DNS/TCP test inside app network |
| Broker is actually listening on that listener | `rabbitmq-diagnostics listeners` or listener config/metrics |
| Server TLS is trusted properly | CA chain and hostname/SAN verification succeed |
| mTLS (if required) works in both directions | Client cert/key/CA, broker config, and matching auth mechanism |
| User authenticates | Broker authentication success log, right secret version |
| Vhost exists and user is permitted | `list_vhosts`, `list_user_permissions`, broker vhost open |
| Publisher has right permissions | `write` on exchange, valid publish/confirm/return test |
| Consumer has right permissions | `read` on queue, consumer count, and listener registration |
| Topology is compatible | Exchange/queue/binding in the right vhost, no `404/406` |
| No more reconnect storms | Connection churn/errors/heartbeats are stable |
| No lost/duplicated business events | Outbox/retry/DLQ reconciled, idempotent consumer active |
| Health/SLOs recovered | Business completion rate, backlog age, p95/p99, and alerts stable |

**Summary:** when Spring AMQP "cannot connect," diagnose in order: **DNS -> TCP -> TLS -> authentication -> vhost -> resource authorization -> topology -> business logic**. Diagnosing at the right layer fixes **the one misconfiguration** without overly broad permissions, disabled TLS, or deleted queues holding critical messages.

## 19. Self-Check Questions

1. Why does `localhost:5672` work on a dev machine yet fail when the app runs in a Docker container separate from the broker?
2. At which stage do `UnknownHostException`, `Connection refused`, and `ConnectTimeoutException` differ?
3. Does a successful `nc` connection to port `5671` prove AMQP login, vhost permissions, and `basic.consume` will succeed?
4. Why is using port `15672` for `RabbitTemplate` wrong even when the Management UI is reachable?
5. If `spring.rabbitmq.host` points to production while `spring.rabbitmq.addresses` points to staging, which target is actually used by Spring Boot auto-configuration?
6. When a TLS client connects to a plaintext port or a plaintext client connects to a TLS port, what types of errors might the broker log?
7. How do `PKIX path building failed` and `No subject alternative DNS name matching` differ? How do you fix them without disabling hostname verification?
8. Does broker acceptance of an mTLS client certificate guarantee that `@RabbitListener` is allowed to read the queue?
9. Why can a user access vhost `/` yet be denied access to `orders-prod`? How must the `/` vhost name be encoded in a URI?
10. How does `ACCESS_REFUSED` during `queue.declare` differ from `ACCESS_REFUSED` during `connection.open(vhost)`?
11. A runtime producer only needs `write` on an exchange, yet `RabbitAdmin` tries to declare queues/bindings: what can happen?
12. Queue `orders.jobs` exists in vhost `/` while the app connects to `orders-prod`. Why can `404 NOT_FOUND` still occur?
13. Why must `406 PRECONDITION_FAILED` when redeclaring a classic/quorum queue not be fixed by deleting the old queue that holds a backlog?
14. Why does a publisher confirm ACK not prove the message entered the queue and the listener committed to the database?
15. After a password change, an old pod remains connected while a new pod fails login: explain why and outline a safe recovery procedure.
16. When the connection is open yet `consumers=0`, which components should you inspect before increasing listener thread counts?

## References

- [RabbitMQ — Troubleshooting Network Connectivity](https://www.rabbitmq.com/docs/troubleshooting-networking): checking DNS, TCP, listeners, timeouts, and connection churn.
- [RabbitMQ — Troubleshooting TLS-enabled Connections](https://www.rabbitmq.com/docs/troubleshooting-ssl): verifying TLS configuration, CA/chain, OpenSSL, and client/server certificates.
- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking): listeners, AMQP/Management/Stream ports, TLS, and network configuration.
- [RabbitMQ — Authentication, Authorisation and Access Control](https://www.rabbitmq.com/docs/access-control): authentication, guest restrictions, vhost access, and `configure/write/read` permissions.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): namespace scope, creating vhosts, and granting permissions.
- [RabbitMQ — URI Specification](https://www.rabbitmq.com/docs/uri-spec): `amqp/amqps` schemes, vhost path, and percent-encoding.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): TLS/mTLS, trust, certificate validation, and EXTERNAL authentication.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue declaration, per-vhost existence, and equivalence checks.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): `spring.rabbitmq.*`, `addresses`, and differences from AMQP 1.0 integration.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): configuring TLS, hostname verification, SSL bundles, and connection timeouts.
- [Spring Boot — SSL Bundles](https://docs.spring.io/spring-boot/reference/features/ssl.html): PEM/keystore trust and certificates for RabbitMQ.
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, connection recovery, and channel management.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `RabbitAdmin` and topology declaration.
- [Spring AMQP — Consumer Events](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/consumer-events.html): listener success/failure/missing-queue events.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): limits of confirms/ACKs and redelivery risks.
