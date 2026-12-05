# Managing Passwords, Certificates, and Secrets per Environment

A **Spring AMQP** application may send messages with `RabbitTemplate` and receive them with `@RabbitListener` quite reliably in development, yet drop connections repeatedly once deployed to staging or production. The cause does not necessarily lie in exchanges, queues, bindings, or listeners: a RabbitMQ account targeting the wrong vhost, a rotated password, an expired TLS certificate, an untrusted CA, or a hostname mismatch against the certificate can all prevent connections from being established.

More dangerously, applying temporary workarounds such as **writing passwords into `application.yml`**, sharing the `guest` account, or **disabling certificate verification** may get the system running again while opening risks of data leakage, broker spoofing, or unauthorized publish/consume access.

This lesson belongs to the **Security** chapter of the **SPRING_AMQP** module and focuses on **managing passwords, certificates, and secrets per environment**. The scope covers connecting to RabbitMQ via Spring Boot/Spring AMQP, identity management, authorization, TLS/mTLS, secret lifecycles, and verification practices so asynchronous flows remain reliable across environment transitions and credential changes.

After this lesson, you will be able to:

- Distinguish **authentication**, **authorization**, **TLS connection encryption**, and **business data protection**.
- Configure `spring.rabbitmq.*` without writing passwords or private keys into Git, container images, or logs.
- Choose among environment variables, file-mounted secrets, `configtree:`, and secret managers per environment.
- Set up one-way TLS or mTLS with **CA trust**, **certificates**, **private keys**, **hostname verification**, and `SslBundle`.
- Apply RabbitMQ **vhosts and role-based permissions**, separating publisher, consumer, and admin accounts.
- Design a **password, certificate, and CA rotation** procedure that verifies connectivity, publish latency, consumer recovery, and rollback capability.

## 1. Distinguishing Four Protection Layers

A secure RabbitMQ connection cannot be evaluated solely by asking "does it have a password?".

| Protection layer | Question | Common mechanisms | If missing |
| --- | --- | --- | --- |
| **Authentication** | Who is this application? | Username/password, X.509 authentication via `EXTERNAL` when configured | Unauthorized actors can impersonate the application |
| **Authorization** | What can the account do, and in which vhost? | RabbitMQ vhosts, `configure/write/read` permissions, topic permissions | Consumers could publish or delete topology outside their responsibility |
| **Transport security** | Is it connecting to the real broker, and is traffic protected from eavesdropping? | TLS, CA trust, certificate and hostname verification; mTLS when needed | Passwords and payloads risk exposure or delivery to a spoofed broker |
| **Data/application security** | How are payloads, logs, and stored data protected? | Keeping secrets out of messages, schema validation, encrypting sensitive data, disk encryption, retention | Even with safe TLS, data can leak in DBs, logs, DLQs, or on disk |

**One-way TLS** usually means the client **verifies the broker**, while still using username/password to log into RabbitMQ. **mTLS** adds a client certificate so the broker verifies the connection's identity at the TLS layer. However, **mTLS does not automatically replace username/password**: only when both RabbitMQ and the client configure a compatible SASL `EXTERNAL`/X.509 authentication mechanism can the certificate serve as the login identity instead of a password.

```mermaid
flowchart LR
    A["Spring AMQP app<br/>RabbitTemplate / @RabbitListener"] -->|"TLS: verify broker<br/>and encrypt connection"| B["RabbitMQ"]
    A -->|"Username/password<br/>or EXTERNAL if enabled"| C["Authentication"]
    C --> D["Authorization<br/>vhost + configure/write/read"]
    D --> E["Exchange / Queue / Binding"]
    E --> F["Business processing<br/>DB + ACK + retry"]
    S["Secret manager / mounted secrets"] -.->|"Provides credentials<br/>and CA/client key"| A
```

Delivery confirmation mechanisms like `publisher confirm`, `publisher return`, and consumer `ack/nack` do not replace authentication or TLS. Conversely, a successfully authenticated connection **does not guarantee a message was routed or business state committed**.

## 2. Separating Configuration by Environment, Without Copying Secrets

An application typically has at least three environments:

| Component | Development | Staging | Production |
| --- | --- | --- | --- |
| RabbitMQ | Local broker or isolated sandbox | Production-like test cluster/environment | Monitored production cluster with SLAs |
| Accounts | Dedicated dev user | Dedicated staging service accounts | Dedicated service accounts per app/role |
| Vhost | `orders-dev` | `orders-staging` | `orders-prod` |
| TLS | Internal CA or trusted dev CA; plaintext ports only on truly isolated loopback | Mandatory TLS, full verification | Mandatory TLS, full verification; mTLS if required |
| Secret source | Uncommitted local secrets | Secret manager / protected volumes | Secret manager, provisioned access/auditing and rotation |
| Permissions | Restricted to test needs | Mirrors production, **never shares credentials** | Least privilege, split publish/consume/admin permissions |
| Rotation | Practicable | Rehearse real changes first | Change workflow with canary, rollback, and checks |

**Never share one password across all three environments.** If a developer laptop or CI job leaks dev credentials, those credentials must never grant access to production. Similarly, never share client private keys/certificates across namespaces, applications, or teams with separate lifecycles.

### 2.1. What Belongs in Source Control

Git may store **non-sensitive configuration**: hostnames, logical vhosts, SSL bundle names, environment variable names, timeouts, retry/backoff settings, and queue/exchange/binding names. Never commit:

- Real usernames/passwords in `application.yml`, `application-prod.yml`, `docker-compose.yml`, Helm values, or tracked `.env` files.
- Client **private keys**, PKCS#12/JKS files containing private keys, keystore passwords, access tokens, or secret manager API keys.
- Connection URIs containing `amqp://user:password@host` or `amqps://user:password@host`.
- Debug files, crash dumps, or logs printing `Environment`/`ConnectionFactory` details that might expose secrets.

**Public CA certificates are not the same as private keys.** A CA certificate used for standard server verification can be distributed via config or trust store infrastructure, though the trusted CA source must still be governed to prevent unauthorized substitution. The client certificate is the **public** part of an mTLS identity; **its matching private key must stay secret**.

## 3. Spring Boot: Reading Credentials from External Configuration

For Spring Boot using `spring-boot-starter-amqp` and RabbitMQ **AMQP 0-9-1**, common properties live under `spring.rabbitmq.*`. A baseline config **containing no real secrets**:

```yaml
# application.yml — safe to commit to Git
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST}
    port: ${RABBITMQ_PORT:5671}
    virtual-host: ${RABBITMQ_VHOST}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    ssl:
      enabled: true
      verify-hostname: true
      validate-server-certificate: true
```

`${RABBITMQ_PASSWORD}` is a **placeholder** resolved by Spring at runtime, not a password. Never provide fallback defaults like `${RABBITMQ_PASSWORD:admin123}` for secrets; when a secret is missing, the application should **fail startup clearly** rather than connecting with an unexpectedly weak password.

Spring Boot supports relaxed binding—for example, an environment variable `SPRING_RABBITMQ_PASSWORD` maps directly to `spring.rabbitmq.password`. If using a custom variable like `RABBITMQ_PASSWORD`, reference it explicitly with a placeholder as shown above.

**Environment variables improve on hardcoding, yet are not ideal secret storage for every system.** Values can be exposed through process/container inspection permissions, diagnostic snapshots, debugging, or ops tooling. Where the platform supports secret volumes/secret managers, source secrets under strict ACL/RBAC.

### 3.1. Never Embed Credentials in Connection URIs

Avoid:

```yaml
# DO NOT DO THIS: URL embeds the password directly in the config file.
spring:
  rabbitmq:
    addresses: "amqps://orders-api:real-password@rabbitmq.prod.example:5671"
```

Instead, separate host/port (or URIs **without userinfo**) from username/password. URIs with credentials easily appear verbatim in logs, tracing, dashboards, error reports, or config dumps.

If both `addresses` and `host/port` are declared, Spring Boot prioritizes `addresses` for connection targets; keep configuration consistent so you do not think the app uses the hostname in `host` while it actually connects to another URI.

### 3.2. `RabbitTemplate` and `@RabbitListener` Sharing the Same Credential Source

When Boot creates `CachingConnectionFactory` from the properties above, `RabbitTemplate`, listener containers, and `RabbitAdmin` can use that connection factory:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class SecureOrderMessaging {
    private final RabbitTemplate template;

    public SecureOrderMessaging(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(String eventId, String payload) {
        template.convertAndSend(
                "orders.events", "order.created", payload,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    return message;
                });
    }
}

@org.springframework.stereotype.Component
class SecureOrderListener {
    @RabbitListener(queues = "orders.jobs")
    public void handle(String payload) {
        // Call business service: transaction, idempotency, retry...
    }
}
```

**Do not pass passwords into the constructor of each publisher/listener** and do not put passwords in message headers. Connection configuration should be managed centrally. This code only illustrates sharing the connection factory; the `orders.events`/`orders.jobs` topology and bindings must be declared ahead of time or created by a component with sufficient privileges.

## 4. Using File-Mounted Secrets and Spring `configtree`

When Docker/Kubernetes or a secret manager mounts secrets into a volume, Spring Boot can read each file as a property via `spring.config.import=configtree:...`.

Suppose a workload has directories mounted:

```text
/run/secrets/rabbitmq/
  spring.rabbitmq.username  # content: service account name
  spring.rabbitmq.password  # content: real password, NEVER put in Git

/run/certs/rabbitmq/
  ca.pem                    # CA verifying the RabbitMQ server
```

When filenames are `spring.rabbitmq.username` and `spring.rabbitmq.password`, they map directly to those exact properties:

```yaml
# application-prod.yml — contains paths only
spring:
  config:
    import: "configtree:/run/secrets/rabbitmq/"
  rabbitmq:
    host: rabbitmq.prod.example
    port: 5671
    virtual-host: orders-prod
    ssl:
      enabled: true
      bundle: rabbitmq-trust

  ssl:
    bundle:
      pem:
        rabbitmq-trust:
          truststore:
            certificate: "file:/run/certs/rabbitmq/ca.pem"
```

Choose **`configtree:` without `optional:`** when the secret mount is mandatory. If the mount is missing, startup should fail; use `optional:configtree:` only when a controlled fallback path has genuinely been designed.

**Never maintain two conflicting credential sets** across environment variables, configtree, and profile files while guessing which one wins. Spring Boot follows a defined property source precedence; inspect which source binds into the connection factory **without printing secret values**.

Secret files need minimal permissions scoped to the application's UID/GID, container security context, and platform RBAC. **A base64-encoded Kubernetes Secret in a manifest does not mean it is securely encrypted**; encryption at rest, API access control, GitOps storage, and mount permissions are separate responsibilities.

### When to Use a Secret Manager?

In larger environments, Vault, AWS Secrets Manager, Azure Key Vault, Google Secret Manager, or an internal secret manager can issue/rotate secrets. Depending on integration, values can be injected via volumes, runtime environment, sidecars, or Spring Config integrations.

Evaluate based on: **workload-identity access**, auditing, versioning, TTL/expiry, rotation, encryption, network isolation, and behavior during temporary secret-service outages. Avoid making the application call the secret manager on every message when credentials can be securely provisioned/cached for the connection lifecycle.

## 5. TLS: Trust the Broker Certificate, Not Just Port 5671

AMQP 0-9-1 is unencrypted by default on plaintext connections (usually **5672**). Direct TLS connections commonly use **5671**, though the actual port is configured by operations; a port number alone does not prove TLS is active.

In **server-authenticated TLS**, RabbitMQ presents its certificate chain and the Spring client checks:

1. Does the certificate chain terminate at a CA the application trusts?
2. Is the certificate within its validity dates, valid for its purpose (EKU), and compliant with TLS policy?
3. Does the **hostname** the application connects to match an entry in the certificate's **Subject Alternative Name (SAN)**?
4. Are TLS protocol versions and cipher suites compatible on both sides?

If the app connects to `rabbitmq.prod.example` while the certificate only lists `DNS:rabbitmq.internal`, trusting the CA **is not enough**; hostname verification must reject the connection.

**Never use these "fixes" in production:** `verify-hostname=false`, `validate-server-certificate=false`, a trust-all `TrustManager`, or disabling TLS to bypass handshake failures. The proper fix is using the right DNS name, reissuing the cert with the proper SAN, and distributing the valid CA.

### 5.1. PEM `SslBundle` for One-Way TLS

With Spring Boot supporting SSL bundles, an example using `spring.rabbitmq.ssl.bundle` and a CA source under `spring.ssl.bundle.pem`:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.prod.example
    port: 5671
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    ssl:
      enabled: true
      bundle: rabbitmq-client-trust
      verify-hostname: true

  ssl:
    bundle:
      pem:
        rabbitmq-client-trust:
          truststore:
            certificate: "file:/run/certs/rabbitmq/ca-chain.pem"
```

In this setup, the **truststore** contains the trusted CA/chain used to verify the **broker**. It does not hold any client private key and **does not enable mTLS**. `rabbitmq-client-trust` is just a logical bundle name; the file path must exist, be readable by the service, and contain the right certificates.

**SSL bundles are a Spring Boot version-dependent feature**; confirm `spring.rabbitmq.ssl.bundle` is supported in your running Boot version, especially when upgrading from older Boot releases.

### 5.2. Alternative: JKS/PKCS12 Truststore

If the organization manages trust material as Java KeyStores, you can configure direct properties instead of an SSL bundle:

```yaml
# Alternative to SSL bundle; DO NOT mix both configurations arbitrarily.
spring:
  rabbitmq:
    host: rabbitmq.prod.example
    port: 5671
    ssl:
      enabled: true
      trust-store: "file:/run/certs/rabbitmq/truststore.p12"
      trust-store-type: PKCS12
      trust-store-password: ${RABBITMQ_TRUSTSTORE_PASSWORD}
      verify-hostname: true
      validate-server-certificate: true
```

The **truststore password** protects access to the container file, not RabbitMQ login. It must also come from a secret source—never place it alongside a keystore file committed to Git. If bundles are already adopted, keep one consistent TLS configuration strategy and verify with integration tests.

## 6. mTLS: Client Certificates and RabbitMQ Identity Are Separate Concerns

With **mutual TLS (mTLS)**:

- The client verifies the **broker's certificate** by CA and hostname.
- The broker requests and verifies the **client's certificate** against trusted CAs.
- The client needs a matching **client certificate + private key**, restricted to the right application.

Add a `keystore` to the bundle so the client can present its certificate:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.prod.example
    port: 5671
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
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

This example **still uses username/password** to authenticate at the AMQP layer. The client certificate validates connection identity at the TLS layer; the broker must be configured to request/verify client certificates (e.g., `verify_peer` and `fail_if_no_peer_cert`), since client-side configuration alone is insufficient.

If you want **X.509-only authentication instead of passwords**, RabbitMQ must enable and configure the `rabbitmq_auth_mechanism_ssl` plugin, the `EXTERNAL` mechanism, mapping rules from certificate identity to RabbitMQ users, and matching permissions; the Java client must also use SASL `EXTERNAL`. **Do not remove `username/password` from YAML and assume mTLS automatically logs in.**

### 6.1. Certificate Artifacts and Lifecycles

| Artifact | Contains | Lives where | Keep secret? |
| --- | --- | --- | --- |
| `server.crt` and chain | Broker public certificate | Broker, sent during handshake | Not secret; must ensure authenticity |
| `server.key` | Broker private key | Broker/secret manager | **Yes, strictly protected** |
| `ca.pem` / truststore | CAs for verifying broker or client | Client/broker per role | Public, but must protect integrity |
| `client.crt` | Application public certificate | Client, presented in mTLS | Not secret; bound to identity |
| `client.key` | Application private key | Secret mount/client key store | **Yes, strictly protected** |
| `client.p12` | May hold certificate and private key | Client secret store | **Yes**, both file and password |
| `username/password` | AMQP identity | Broker auth backend and client secret source | **Yes**, never put in logs/Git |

Do not confuse an **expired certificate** with a **wrong password**. They belong to different security layers with distinct error symptoms and rotation procedures.

## 7. RabbitMQ: Vhosts and Least Privilege

In RabbitMQ, a user holds permissions on **specific vhosts** across three resource permission groups:

- **`configure`:** create/alter/delete or declare eligible resources.
- **`write`:** publish to permitted exchanges/resources.
- **`read`:** consume from permitted queues/resources.

Access to a vhost **does not grant all permissions by default**. Regexes are matched by the broker against **resource names**, not arbitrary business event logic. Topic exchanges may additionally require **topic permissions** if routing-key restrictions are enforced.

Suppose the platform **already created** vhost `orders-prod`, exchange `orders.events`, queue `orders.jobs`, and their binding. Two service accounts receive least-privilege permissions:

```bash
# Illustrative admin commands, run by an authorized operator.
# User orders-api may only publish to exchange orders.events.
rabbitmqctl set_permissions -p orders-prod orders-api \
  '^$' '^orders\.events$' '^$'

# User orders-worker may only consume from queue orders.jobs.
rabbitmqctl set_permissions -p orders-prod orders-worker \
  '^$' '^$' '^orders\.jobs$'
```

Here **`^$`** is a regex that matches no normal resource name, used to deny that permission group. These users **cannot create queues/bindings themselves**; topology is managed by operators/IaC or a dedicated provisioning principal.

Permissions must match **actual operations used**. If an application uses `RabbitAdmin` to auto-declare exchanges/queues/bindings at startup, it needs corresponding extra permissions; you must decide whether that trade-off against least privilege is acceptable. In production, **topology provisioning** is usually separated from **data-plane producers/consumers**.

### 7.1. Role-Based Permission Separation

| Identity | Typically needed permissions | Should not be granted by default |
| --- | --- | --- |
| `orders-api` | Publish to exact exchange in dedicated vhost | Read any queue, delete queues, `administrator` tag |
| `orders-worker` | Consume exact queue; optionally publish results to a specific exchange if needed | Vhost-wide configure permissions |
| `orders-topology-deployer` | Declare/modify topology within managed scope | Used as runtime message-handler credentials |
| `monitoring` | View metrics/management via appropriate backend and tags | Arbitrary publishing or reading payloads from all queues |

**Do not use `guest/guest` in production.** RabbitMQ restricts the `guest` user to loopback connections by default; enabling remote access for that default account—especially with its default password—is unsafe. Create dedicated service users and store secrets securely.

## 8. Spring Boot Profiles and Deployment Models

The goal is for **the same application artifact** to run across dev/staging/prod via externalized configuration, rather than building separate JARs baking in three sets of secrets.

Example of separating **non-sensitive configuration**:

```yaml
# application-dev.yml
spring:
  rabbitmq:
    host: localhost
    port: 5671
    virtual-host: orders-dev
    ssl:
      enabled: true
      bundle: rabbitmq-dev-ca
```

```yaml
# application-staging.yml
spring:
  rabbitmq:
    host: rabbitmq.staging.example
    port: 5671
    virtual-host: orders-staging
    ssl:
      enabled: true
      bundle: rabbitmq-staging-ca
```

```yaml
# application-prod.yml
spring:
  rabbitmq:
    host: rabbitmq.prod.example
    port: 5671
    virtual-host: orders-prod
    ssl:
      enabled: true
      bundle: rabbitmq-prod-ca
```

Each profile needs a **separate** CA source and credential set injected at deploy time. The `rabbitmq-dev-ca`, `rabbitmq-staging-ca`, and `rabbitmq-prod-ca` bundles must be declared via runtime configuration or appropriate profile files; the snippets above show **connection target properties**, not a complete runnable config.

When running:

```bash
# Example selecting profile; never pass passwords via CLI arguments.
java -jar app.jar --spring.profiles.active=staging
```

**Never allow dev/staging to connect to production simply by switching a profile manually** without access controls. Enforce network policies, RBAC, workload identity, secret policies, and release gates so a staging service can never obtain production credentials.

### Additional Defense Layers

- **Network:** expose only required broker ports on controlled networks; TLS does not replace firewalls/NetworkPolicies.
- **Secrets:** mount secrets only into the target workload; keep them out of image layers, build args, CI artifacts, public Helm values, or test snapshots.
- **Observability:** redact passwords/tokens/keys from logs, Spring Actuator config endpoints, APM, exception traces, and support tools.
- **Broker:** govern Management UI/API, vhosts, user tags, and audit logs separately from AMQP permissions.
- **Messages:** if payloads carry PII or financial data, apply data classification and retention/DLQ policies; TLS does not encrypt messages "end-to-end" once the broker decrypts the connection.

## 9. Password Rotation: Avoiding Fleet-Wide Disconnects

Suppose `orders-api` currently uses an old password. Changing the password on the broker before deploying the application can cause **new connections to be rejected**. Previously authenticated AMQP connections may remain open and working, hiding the failure until a broker restart or listener reconnect.

**Never assume updating a secret file or environment variable immediately causes `CachingConnectionFactory` to use the new password.** Depending on property binding, bean lifecycle, and client implementation, credentials may be read only at startup or cached by the connection factory. You must have a **controlled restart/refresh/reconnect procedure**, and test the exact behavior.

### Recommended Workflow for Username/Password

1. **Inventory scope:** identify all apps, instances, connections, and vhosts using the old credential; know which publishers/consumers are affected.
2. **Create new credential:** if the backend does not support two simultaneous passwords for one user, create a **new service user** with equivalent least-privilege permissions to allow an overlap window.
3. **Provision new secret:** place the credential into the right environment's secret manager/volume; never print it in logs, CI output, or commands containing literal passwords.
4. **Canary/rolling rollout:** let a subset of instances pick up the new secret, establish TLS/authentication, and verify actual publish/subscribe permissions.
5. **Observe traffic:** watch connection errors, consumer count, outbox pending, publisher confirms/returns, queue depth, DLQ, p95/p99 latency, and redeliveries.
6. **Roll out all instances:** restart or refresh connections following the verified procedure; ensure the old credential is no longer in use.
7. **Revoke old credential:** disable/delete the old user, inspect and **close stale connections if immediate revocation is required**, and record an audit entry.
8. **Close the change:** reconcile business events/outbox and verify zero message loss or duplicate side effects from recovery.

**Do not edit a single live user across hundreds of instances simultaneously and hope every connection updates itself.** A **two-identity overlap** plan reduces risk, provided you enforce scope and lifetime limits on the old identity and remember to revoke it.

### 9.1. Relationship to Message Reliability

Rotation can interrupt channels mid-publish or mid-consume:

- Producer loses connection before publisher confirm: **uncertain whether the broker accepted the message**. Use a transactional outbox, retries with the same event ID, and idempotent consumers.
- Consumer commits DB transaction but connection drops before `basicAck`: the broker may redeliver when the subscription recovers; an idempotency key is required.
- Listener lacks `read` permission on the queue after rotation: the app looks "alive" while business processing stalls; monitor readiness/alerts at subscriber level.
- New credential lacks publish permission on the exchange: login succeeds yet publishing fails; test actual operations, not just TCP/TLS handshakes.

Rotation succeeds only when **the new identity works against real business exchanges/queues/bindings**, not merely when TLS connects.

## 10. Rotating TLS, mTLS Certificates, and CAs

There are typically three distinct lifecycles:

| Rotating artifact | Owner | Risk if done wrong |
| --- | --- | --- |
| Broker **server certificate** | RabbitMQ/PKI ops team | Clients do not trust server or SAN mismatches |
| Client **certificate/private key** for mTLS | Platform or service team | Broker rejects client cert; leaked private key risks identity theft |
| **CA/root/intermediate** | PKI/security team | Broad client/broker outages when new certs are signed by an undistributed CA |

### 10.1. Safe CA Rotation Order

1. Distribute a **trust bundle containing both old and new CAs** to eligible clients in the target environment.
2. Verify clients still connect to the current broker without disabling hostname verification.
3. Replace the broker certificate with one signed by the new CA, with valid SAN/EKU/validity window.
4. Verify new instances connect and running instances reconnect cleanly.
5. After an observation window, remove the old CA from truststores once no longer used.

For **mTLS client certificates**, the opposite trust direction also needs updating: the broker must trust the new CA **before** clients present certificates signed by it. When rotating both directions, plan an explicit sequence and rehearse on staging.

**Never assume replacing `ca.pem` or `client.key` on a volume automatically reloads all open connections.** TLS handshakes establish session state; services may require a rolling restart or explicit framework/version-supported SSL-context reload. Verify with a **new connection** after the change, not just heartbeats on an existing connection.

### 10.2. Tracking Expiration and Protecting Private Keys

- Alert ahead of certificate/CA expiration with enough lead time for your issuance process.
- Track certificate chains, SANs, EKUs, issuers, and revocation status per PKI policy.
- Mount private keys read-only with minimal permissions; avoid copying them to logs/artifacts or sharing across workloads.
- Rehearse certificate loss, CA rollover, and rollback in a test environment.
- Treat **private key compromise** as a security incident: revoke/reissue, update trust/authorization, and audit access.

## 11. Troubleshooting Errors: Password or Certificate?

| Symptom | Likely failure layer | What to check |
| --- | --- | --- |
| `SSLHandshakeException` / `PKIX path building failed` | TLS trust | Did the CA in truststore sign the broker cert; is the intermediate chain complete? |
| `No subject alternative DNS name matching...` | TLS hostname | Do the configured hostname and broker certificate SAN match? |
| `certificate expired` / `unknown_ca` / `bad_certificate` | TLS certificate | Validity window, issuer, EKU, broker/client CAs, and mTLS requirements |
| `ACCESS_REFUSED - Login was refused` | AMQP authentication | Username/password, vhost, `guest` loopback restriction, auth backend |
| Login succeeds; declare/publish/consume hits `ACCESS_REFUSED` | RabbitMQ authorization | `configure/write/read` permissions, topology owner, topic permissions |
| TLS connection is healthy yet `@RabbitListener` gets no messages | Subscription/topology | Queue, binding, routing key, consumer count, `read` permission, listener startup |
| Only some pods fail after rotation | Secret propagation/lifecycle | Which pods hold which secret version, old vs. new connections, rollout status |
| Publisher confirm timeouts spike, outbox backs up | Connection, broker, or publish fault | Don't assume it's only auth; check connections, flow control, disk, quorum |

### 11.1. Inspecting Handshakes Without Leaking Secrets

In an authorized environment, you can use OpenSSL to inspect the broker certificate **without passing any password**:

```bash
# Run only in authorized environments using the appropriate CA.
openssl s_client \
  -connect rabbitmq.staging.example:5671 \
  -servername rabbitmq.staging.example \
  -CAfile /run/certs/rabbitmq/ca.pem \
  -verify_return_error
```

This checks the **TLS certificate/chain**, not full RabbitMQ publish/consume permissions. Even with valid TLS, run a real application-level test using a least-privilege account.

**Do not carelessly use `curl -v`, wire debug logging, or dump `ConnectionFactory`/`Environment`** when they could expose Authorization headers, connection URIs, or secrets. When sharing logs for support, redact sensitive values and retain only error codes, logical hosts, vhosts, and safe certificate metadata.

## 12. Hands-On Practice: One Configuration, Three Environments

Use a small Spring Boot service where `RabbitTemplate` publishes `order.created` and `@RabbitListener` reads `orders.jobs`. Prepare three isolated vhosts or test brokers and **dummy** secrets—never use production secrets for learning.

1. **Remove secrets from source:** strip any real passwords from `application.yml`, using placeholders or `configtree:`. Scan repo/history/CI artifacts per internal policy; if a committed secret is found, **rotate** it rather than just deleting the line.
2. **Dev with internal CA:** issue a broker certificate with a SAN matching the dev hostname, configure the trust bundle; verify TLS connection and publish/consume succeed.
3. **Test wrong CA:** swap the trust CA for one that did not sign the broker cert in the test environment. Expect the TLS handshake to be rejected; **do not** fix by disabling verification.
4. **Test wrong hostname:** connect using a DNS name not present in the SAN. Expect hostname verification to fail; fix DNS/certificate.
5. **Test wrong password:** use invalid test credentials. Expect auth rejection; distinguish it clearly from `SSLHandshakeException`.
6. **Test least privilege:** verify the producer account can publish to the target exchange but cannot consume queues; verify the consumer account can read the queue but cannot create/delete queues. Inspect broker audit/connection logs.
7. **Test missing secret mount:** remove the mount or omit `spring.rabbitmq.password`. Confirm the service fails fast instead of silently falling back to `guest`.
8. **Test overlap rotation:** create a new user, deploy one instance with new credentials, test publish/consume, then migrate remaining instances before revoking the old user.
9. **Test mTLS (if deployed):** test both a valid client certificate and one from a CA untrusted by the broker. Distinguish mTLS handshake from SASL `EXTERNAL`.
10. **Test recovery:** kill a connection right after DB commit but before consumer ack. Verify redelivery, idempotency, backlog/outbox behavior, and logs/metrics during recovery.

**Pass criteria:** no secrets appear in artifacts or logs; invalid CAs or hostnames cannot connect; accounts have only their granted permissions; rotation causes zero lost messages or duplicate business side effects; staging and prod share no identities.

## 13. Security and Reliability Monitoring During Secret Changes

Do not monitor `rabbitmq_connection_open` alone. A successful TLS connection does not mean all listeners are subscribed or that producers are authorized to publish to exchanges.

| Layer | Indicators to watch | Action if abnormal |
| --- | --- | --- |
| Secret lifecycle | Password/token/cert expiration, deployed version, workloads still on old version | Prepare rotation, isolate rollout |
| TLS | Handshake failures, certificate/hostname validation errors, expiring certs | Inspect CA, SAN, clock, TLS config |
| Authentication | Login failures by service/vhost, unusual attempts | Distinguish misdeployed credentials from attacks |
| Authorization | Permission denied on publish/consume/declare | Fix **least-privilege** permissions; don't grant vhost-wide `.*` for convenience |
| Publisher | Confirm ACK/NACK/unknown, returned messages, outbox age | Ensure events are not lost during connection disruption |
| Consumer | Consumer count, redeliveries, unacked, listener restarts, DLQ | Measure queue drain capacity and duplicate prevention |
| Business | Unfinished events breaching SLA, idempotency hits, missing results | Verify end-to-end reliability |

Never attach **passwords, tokens, private keys, or full PEM certificates** as metric labels. You may attach service name, environment, logical vhost, and **non-sensitive secret versions** per policy, while avoiding high-cardinality labels or unnecessary internal exposure.

### Readiness vs. Liveness

- **Liveness:** is the process still running and capable of continuing?
- **Readiness:** is the instance eligible to accept/produce work for its role (authenticated connection, active consumer subscription, required permissions working)?

If rotation revokes a listener's `read` permission, the process may remain "live" yet **not ready to process messages**. Design role-appropriate health checks; avoid failing liveness continuously for transient dependency hiccups, which triggers restart loops.

## 14. Real-World Scenarios and Sound Decisions

### Scenario A: A Password Was Committed to Git Weeks Ago

Removing the password in a new commit **does not erase it from Git history, caches, images, or existing clones**. Treat the secret as compromised: **rotate or revoke** it, find everywhere it was used, inspect audit logs, fix pipelines to prevent recurrence, and then handle repository history cleanup per policy.

### Scenario B: Broker Certificate Expires Overnight

Every instance opening a new connection risks handshake failure; existing connections may stay up until they need to reconnect. Never disable verification "to survive the night". Deploy a valid certificate, verify SAN/chain, test a new connection, and monitor listener/outbox recovery.

### Scenario C: Staging Shares Production Credentials

This is an environment-isolation failure. Create separate identities and vhosts, grant least-privilege permissions, redeploy from the right namespace's secret manager, revoke the shared credential, and audit access. Never rely solely on a `staging` profile in code to restrict a credential that holds production permissions.

### Scenario D: mTLS Is Enabled Yet Wrong-Password Errors Still Appear

The TLS handshake can succeed because the broker accepts the client certificate, while RabbitMQ still requires username/password under its active SASL mechanism. Decide explicitly: keep two-layer **mTLS + password**, or properly enable **X.509/EXTERNAL authentication**. Never confuse "client cert accepted" with "authorized to consume queue".

### Scenario E: Queue Backlog Spikes Right After Password Rotation

Check whether new consumers actually subscribed, whether the new account has `read` permission, which secret version each pod mounted, and whether `@RabbitListener` is stuck in retries. Recovery may trigger redeliveries; idempotency and DLQ/retries must work. Changing a password in the secret manager does not mean the incident is over.

## 15. Pre-Production Checklist

| Check question | Pass criterion |
| --- | --- |
| Are secrets present in source/JAR/image/CI output? | **No**; only references to the secret source |
| Does each environment have separate users/vhosts/certs? | Yes, with no unnecessary overlapping permissions |
| Does TLS verify CA and hostname? | Yes, no trust-all or `verify-hostname=false` |
| Are client certificates/private keys managed separately? | Yes, restricted mounts, tested rotation/revocation |
| Do runtime users follow least privilege? | Exact `configure/write/read` per operation; topology-admin separated if applicable |
| What happens when a secret is missing? | Fail fast or mark unready; no fallback to weak credentials |
| How do active connections react to credential/cert changes? | Tested refresh/rolling restart plan |
| How does rotation impact publishers/consumers? | Monitor confirms, outbox, consumer count, redeliveries, and business outcomes |
| Is emergency revocation possible? | Yes, including terminating old connections if needed |
| Could secrets leak in logs, metrics, messages, or DLQs? | Verified with redaction and retention controls |

**Summary principle:** separate **secrets** from **non-sensitive configuration**, separate **identities across environments and roles**, verify the **broker with proper TLS**, and treat **rotation as an infrastructure change affecting message flow**. Security and delivery reliability must be verified together, never as two disconnected tasks.

## 16. Self-Check Questions

1. Why is `spring.rabbitmq.password=...` inside an `application-prod.yml` committed to Git a risk even in a private repository?
2. Distinguish the roles of **truststore**, **client keystore**, **server certificate**, and **private key** in TLS/mTLS connections.
3. What risk arises if TLS is enabled with the right CA but hostname verification is disabled?
4. Why does mTLS with a client certificate not automatically replace RabbitMQ username/password login?
5. How do `configure`, `write`, and `read` permissions apply to a producer that only sends to an exchange and a consumer that only reads from a queue?
6. How does `configtree:/run/secrets/rabbitmq/` differ from placing secrets in environment variables? When should a missing imported file fail startup?
7. Why might rotating a password in the secret manager not immediately cause an open connection to use the new password?
8. When rotating the CA that signs the broker's certificate, should client truststores be updated first or the server certificate replaced first?
9. After rotation, a producer loses connection before confirm and a consumer loses connection before ACK. What are the two uncertain states, and what mechanisms prevent lost or duplicated business effects?
10. A staging service connects to production successfully yet cannot consume a queue: could this be authentication, authorization, or topology? How do you classify it without logging passwords?

## References

- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): `spring.rabbitmq.*` and RabbitMQ client configuration.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.ssl.enabled`, `bundle`, `verify-hostname`, `trust-store`, and related properties.
- [Spring Boot — SSL Bundles](https://docs.spring.io/spring-boot/reference/features/ssl.html): configuring CA trust and client certificates/keys from PEM/JKS/PKCS12.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): placeholders, per-environment configuration, and `configtree:` for secret files.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): TLS/mTLS, certificate verification, server/client certificates.
- [RabbitMQ — Authentication, Authorisation, Access Control](https://www.rabbitmq.com/docs/access-control): users, vhosts, permission regexes, topic permissions, and access management.
- [RabbitMQ — Credentials and Passwords](https://www.rabbitmq.com/docs/passwords): password management and certificate authentication.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): impact of connection drops between publish/confirm and processing/ack.
