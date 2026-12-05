# Credential Management

## Objectives

A Spring Modulith application can communicate with Kafka, RabbitMQ, Schema Registry, databases, HTTP APIs, and key management systems. Each connection may require a username/password, API key, token, client certificate, or private key. If credentials are hardcoded, overly shared, never rotated, or leaked in logs, a minor misconfiguration can escalate into a production security incident.

**Credential management** is the process of issuing, storing, using, rotating, revoking, and auditing workload authentication credentials. The goal is for every component to hold only the identity and permissions it needs, with a clear credential lifecycle and rapid revocation upon compromise.

After this lesson, you will be able to:

- Distinguish passwords, API keys, tokens, certificates, and private keys.
- Identify credentials per connection in an application event flow.
- Store and provision credentials via a secret manager or workload identity.
- Configure Spring Boot to reference secrets without putting secret values in source code.
- Apply least privilege with separate credentials per workload and environment.
- Rotate, revoke, audit, and respond to exposed credentials.

## 1. Credentials in the application event flow

`ApplicationEventPublisher` publishes events within the same Spring application context and does not itself require a password or API key. Credentials enter the picture when events are persisted or cross infrastructure boundaries.

Common connections:

| Component | Credentials potentially needed | Purpose |
| --- | --- | --- |
| Kafka producer | SASL username/password, OAuth token, or client certificate | Authenticates the workload allowed to publish. |
| Kafka consumer | SASL/OAuth identity or client certificate | Authenticates the workload allowed to consume. |
| RabbitMQ | Username/password or client certificate | Authenticates connections to the broker and vhost. |
| Schema Registry | API key, OAuth token, or service credential | Registers/reads schemas within granted permissions. |
| Event Publication Registry database | Database username/password, certificate, or workload identity | Stores and queries publication state. |
| Outbox/inbox database | Database credential | Stores outbound messages and processed messages. |
| HTTP webhook/API | OAuth access token, API key, or mTLS certificate | Authenticates calls to receiving systems. |
| KMS/secret manager | Workload identity or short-lived token | Fetches/unwraps keys and reads authorized secrets. |

Each connection is a distinct security boundary. Kafka credentials should not be reused to access Schema Registry or databases if those systems can issue separate identities. Nor should consumers share credentials with producers when the two roles require different permissions.

### Credentials are not event payloads

Never put passwords, API keys, access tokens, refresh tokens, private keys, or secret contents into application events, headers, message keys, or broker metadata. Events should carry only business data and necessary reference identifiers. If a consumer needs to access another system, the consumer obtains credentials using its own workload identity.

Do not send secrets over `ApplicationEventPublisher` to "pass" them to another module. Modules should call controlled internal APIs or retrieve secrets according to workload identity and authorization.

## 2. Credential types and lifecycle

Credentials come in several forms with different operational requirements:

| Type | Example | Operational focus |
| --- | --- | --- |
| Password | Database password, RabbitMQ password | Strength, privileges, rotation, avoiding leaks in logs/process arguments. |
| API key | Schema Registry key, webhook key | Scope, expiration date, service limits, and revocability. |
| Access token | OAuth2 bearer token | Audience, scope, expiry, issuer, and refresh strategy. |
| Client certificate | mTLS certificate | Certificate chain, SAN, EKU, expiry, and matching private key. |
| Private key | TLS key, signing key | Key material protection, usage permissions, and rotation/revocation procedures. |
| Cloud/workload identity | Managed identity, service account identity | Trust relationship, role binding, and permitted resource scope. |

Every credential should carry metadata:

- `credentialId`: reference identifier, not the secret value.
- `owner`: responsible service/team.
- `purpose`: permitted connection or operation.
- `environment`: dev, test, staging, or production.
- `scope`: specific topic, queue, database/schema, or API.
- `issuedAt`, `expiresAt`, `rotationDueAt` where applicable.
- `source`: secret manager, workload identity provider, or PKI.
- `status`: active, rotation-pending, revoked, or expired.
- `lastRotatedAt` and related audit metadata.

Never record password/token/private key values in a catalog. The catalog stores only metadata and references to the secret manager with appropriate access controls.

## 3. Storing credentials securely

### Secret manager as the primary source of truth

Production credentials should be stored in a secret manager or the platform's identity management system, such as Vault, a cloud secret manager, Kubernetes secret provider integration, or an organization-approved PKI/KMS service.

Secret managers typically provide:

- Encryption at rest and identity-based access control.
- Auditing of who read or modified a secret and when.
- Versioning and rotation.
- Dynamic secrets or short-lived credentials.
- Separation of read, write, rotate, and revoke permissions.
- Rapid revocation or replacement during an incident.

Applications should fetch only the exact secrets required at startup or via a supported refresh mechanism. Do not load every secret in the environment into a process if the service needs only a few credentials.

### Never hardcode secrets

Do not place secret values directly in:

- Java source files, YAML/properties, or committed configuration files.
- Dockerfiles, container images, public Helm values, or manifests stored in Git.
- Test fixtures, sample payloads, documentation, screenshots, or tickets.
- Command lines, shell history, or startup logs.
- CI outputs, build artifacts, and dump files.

Local development `.env` files must also remain outside version control, have restrictive permissions, and never serve as a production credential management mechanism.

### Environment variables are only a delivery channel

Referencing secrets via environment variables can be convenient for applications, but environment variables do not turn into a secret manager. You must control who can inspect process environments, container/orchestrator configurations, crash dumps, and debugging tools.

Where the platform supports it, prefer workload identity or mounting secrets via restricted-permission volumes. When using environment variables, inject them only into the target container/process, never dump the entire environment during debugging, and maintain a refresh/restart procedure when secrets change.

### Separation by environment

Dev, test, staging, and production must use separate credentials. Never copy production credentials onto developer laptops or CI runners. Tests use mock secrets and isolated brokers/databases. Staging should mirror production identity and permissions structurally while accessing only staging resources.

## 4. Workload identity and the principle of least privilege

When supported by the platform, use workload identity/managed identity so the application proves its identity without storing a long-lived password. Examples include Kubernetes service accounts bound to cloud IAM roles, or cloud workloads using managed identities to read secrets from a vault.

Prefer short-lived credentials and automated issuance where appropriate. Short-lived tokens shrink the window in which a leaked credential remains usable; however, issuer, audience, scope, clock skew, and refresh failures still require management.

### One identity per workload

Create dedicated identities for producers, consumers, and administrative services. For example:

| Identity | Suggested least-privilege permissions |
| --- | --- |
| `orders-event-producer` | Write to the required `orders.events` topic. |
| `inventory-event-consumer` | Read required topics and use the assigned consumer group. |
| `schema-reader-orders` | Read Orders subjects/schemas. |
| `schema-publisher-orders` | Register schemas for designated subjects. |
| `event-ops-admin` | Administrative access via break-glass procedures, never used at runtime. |

The names above are examples. Actual permissions must align with the system's ACLs and broker structure.

### Least privilege

A credential should hold only the permissions needed for a single purpose:

- Producers do not need permission to consume every topic.
- Consumers do not need permission to create/delete topics or administer the broker.
- Runtime services do not need permission to read every secret in the vault.
- Applications do not need permission to rotate/revoke their own credentials if the platform handles it.
- Production access must not be granted to developers or pipelines not responsible for production deployment.

Separate secret-read permissions from secret-administration permissions. People or workloads authorized to deploy an application do not necessarily need plaintext access to every credential the application uses.

## 5. Supplying secrets to Spring Boot

Applications should reference secrets via property placeholders or a platform-supported secret integration mechanism. Configuration files hold property names and structure, never secret values.

Kafka `SASL_SSL` example:

```yaml
spring:
  kafka:
    bootstrap-servers: ${KAFKA_BOOTSTRAP_SERVERS}
    properties:
      security.protocol: SASL_SSL
      sasl.mechanism: SCRAM-SHA-512
      sasl.jaas.config: ${KAFKA_SASL_JAAS_CONFIG}
      ssl.endpoint.identification.algorithm: https
```

`KAFKA_SASL_JAAS_CONFIG` is supplied by the secret manager or runtime injection mechanism. Never place JAAS values containing usernames/passwords into committed YAML. Mechanisms and protocols must match broker configuration.

RabbitMQ example:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST}
    port: ${RABBITMQ_PORT:5671}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:/orders}
    ssl:
      enabled: true
```

Database example:

```yaml
spring:
  datasource:
    url: ${EVENT_DATABASE_URL}
    username: ${EVENT_DATABASE_USERNAME}
    password: ${EVENT_DATABASE_PASSWORD}
```

SSL, trust store, and client certificate properties must be configured further according to the driver and Spring Boot/connector version in use. Placeholders only solve injecting values into configuration; they do not automatically enable TLS, verify certificates, or restrict database privileges.

### Validating required configuration at startup

If a required credential is missing, the application should fail fast with a message naming only the property/secret reference, without printing any secret value. Avoid falling back to default accounts, anonymous access, or plaintext just to let the service start.

You can validate typed `@ConfigurationProperties`, but never log configuration objects containing passwords/tokens. If relying on an auto-generated `toString()`, ensure sensitive fields are masked or excluded from output.

## 6. Credentials for each event infrastructure component

### Kafka

Kafka can authenticate using SASL/SCRAM, SASL/OAUTHBEARER, or TLS client certificates depending on cluster configuration. Authenticated connections using passwords/tokens must run over TLS (`SASL_SSL`) so credentials are never transmitted in plaintext.

Manage separately:

- Producer and consumer principals.
- ACLs per topic, consumer group, and transactional ID where applicable.
- Secrets/tokens per environment.
- Trust stores and client certificates if using mTLS.
- Credentials for Schema Registry if the registry is separate.

Never use superuser/admin credentials in a runtime service's `spring.kafka` configuration. When a consumer only needs to read `orders.events`, do not grant read access to the entire cluster.

### RabbitMQ

Each service should have its own RabbitMQ user or identity, bound to the appropriate vhost and permissions. Restrict configure/write/read permissions to the required exchanges, queues, and routing keys. Never use `guest` or default administrative accounts for production applications.

When using TLS/mTLS, manage client certificates and private keys per workload. The broker password and the certificate are two separate credentials, each requiring appropriate rotation and auditing.

### Schema Registry

Schema Registry typically has separate credentials and authorization from the broker. Producers registering schemas may need write access to a subject; consumers only need schema read access. Do not issue a single admin-level registry API key to all applications.

### Database and Event Publication Registry

Database credentials used for the Event Publication Registry/outbox/inbox must belong to the application's service identity. Use a dedicated runtime account rather than a migration/admin account. Separate DDL migration privileges from the DML privileges needed at runtime.

If the database supports IAM authentication or certificate-based authentication, consider short-lived credentials instead of static passwords. Enable TLS for remote database connections per platform policy.

### HTTP APIs and webhooks

Prefer OAuth2 client credentials or workload identity when supported by the target system. Tokens should have specific audiences and scopes, short lifetimes, and secure caching/refreshing. If using API keys, scope each key to a single service and required endpoint; never share keys across multiple applications.

## 7. Zero-downtime rotation

Credentials must be rotated periodically per policy and immediately upon suspected compromise. Rotation must be designed in advance to avoid downtime or creating a window with no valid credential.

A typical rotation workflow consists of:

1. Creating a new credential or new version in the secret manager/identity provider.
2. Granting equivalent least-privilege permissions to the new credential.
3. Configuring the broker/API/database to accept the new credential while keeping the old credential active during an overlap window if supported by the platform.
4. Updating the secret reference or mount for the workload.
5. Performing a rolling restart/reload according to what the application supports.
6. Verifying all instances connect successfully using the new credential.
7. Monitoring authentication failures and any traffic still using the old credential.
8. Revoking the old credential after confirming no workloads still use it.
9. Recording the timestamp, operator, and outcome of the rotation.

### Overlap strategies

If the broker allows multiple principals, you can create a new principal, roll out the application to switch to it, and then revoke the old principal. For single-active-password users, use coordinated password change mechanisms or create a replacement user to provide an overlap window.

With mTLS, update the trust store to trust the new CA/certificate first, roll out the new client certificate, verify connectivity, and only then remove trust for the old one. Exact ordering depends on the PKI and broker.

Do not assume every secret automatically reloads when the secret manager updates a version. Some libraries read credentials only when initializing the connection factory; in those cases, refresh beans, recreate clients, or execute a tested rolling restart.

### Tracking expirations

Track `expiresAt` for tokens/certificates/API keys and set alerts ahead of expiration. Alerts must trigger early enough to resolve provisioning, deployment, or multi-instance synchronization failures—never alert only on the expiration day itself.

## 8. Revoking and handling compromised credentials

When credential compromise is suspected, prioritize limiting the credential's usability and determining blast radius.

Incident response workflow:

1. Identify the credential ID, owner, service, and accessible resources.
2. Revoke or disable the exposed credential; if needed, block the principal/identity at the broker or API.
3. Issue a replacement credential and deploy it through a controlled emergency process.
4. Inspect audit logs for suspicious timestamps, sources, and operations.
5. Identify messages, topics, databases, or other secrets that may have been accessed.
6. Rotate related credentials if cross-exposure is possible.
7. Scan logs, CI artifacts, images, dumps, and repositories for remaining copies.
8. Document the incident timeline, revocation decisions, and verification evidence.

Removing a secret from the current file does not invalidate the old credential. If a secret was ever committed, rotate/revoke that value and handle repository/artifact history per incident procedures. Never treat deleting a line of code as resolving the incident.

### Break-glass access

Emergency accounts require separate controls, policy-mandated MFA/approval, short lifetimes, and full auditing. Never use break-glass credentials for runtime applications or recurring jobs. After use, review all actions taken and rotate the credential if required by policy.

## 9. Protecting secrets in logs, traces, and operational tools

Credentials can leak indirectly via exceptions, startup logs, HTTP headers, debug dumps, or actuator endpoints.

- Never log `Authorization`, `Cookie`, SASL JAAS config, passwords, or private keys.
- Mask tokens/API keys in request/response logging and tracing instrumentation.
- Never log full environment variables or `@ConfigurationProperties` containing secrets.
- Never place secrets into metric labels, span attributes, exception messages, or correlation metadata.
- Restrict access to heap dumps, thread dumps, and crash dumps because they may hold credentials in memory.
- Restrict access to actuator/configuration endpoints and disable unnecessary endpoints.
- Never send secrets in events, broker headers, or dead-letter payloads.

When diagnostics are required, log the credential reference, principal ID, logical endpoint, and error category rather than the secret value. For example, `credentialRef=secret/orders/kafka-producer` is far more useful and safer than real usernames/passwords.

## 10. CI/CD and deployment credential management

Build/test pipelines must not require production secrets. Unit and module tests use fake credentials; integration tests use ephemeral credentials for local brokers/containers or isolated test environments.

In deployment pipelines:

- Use workload identity/OIDC federation to the cloud or secret manager wherever possible.
- Avoid storing long-lived cloud access keys in CI variables if short-lived identity mechanisms are available.
- Grant production secret read access only to production deployment jobs.
- Separate artifact-building permissions from deployment and credential-reading permissions.
- Never print secrets when a step fails; mask output, though never rely on masking as the sole safeguard.
- Never package secrets into JARs, images, or build artifacts.
- Audit pipeline identities and secret access events.

Pull requests should contain only secret references and non-sensitive configuration. Real secrets are injected when the workload runs in the target environment.

## 11. Observing and auditing credentials

Production operations must know which credentials are expiring soon, which workloads are using them, and whether the most recent rotation succeeded.

Useful metrics/states:

- Credentials nearing expiration by owner/service/environment.
- Credential age since last rotation.
- Authentication failures by endpoint and principal (excluding secret values).
- Number of instances still using an old credential version after rotation.
- Secret access denials or anomalous access patterns.
- Token refresh failures and percentage of tokens nearing expiry.
- Certificate handshake failures and certificate expiry.
- Secret read/rotate/revoke events in audit logs.

Metrics must use bounded-cardinality dimensions such as service, credential type, environment, and endpoint. Never use secret values, arbitrary token subjects, or request IDs as metric labels. Credential IDs belong in controlled logs/audits if volumes are high.

### Audit trail

Audits must record who or which workload read, created, rotated, or revoked a credential; which secret reference was affected; the timestamp; and the outcome. Never write plaintext secrets to audit records. Synchronized system clocks help correlate logs across the secret manager, broker, orchestrator, and application.

## 12. Testing credential management

Tests should verify both valid configurations and rejection paths:

| Scenario | What to verify |
| --- | --- |
| Missing required credential | Application fails fast; message does not leak secret values. |
| Invalid credential | Broker/API rejects authentication and metrics/logs record the right error category. |
| Valid credential missing ACL | Authentication succeeds, but the operation is denied. |
| Separate producer and consumer identities | Each identity holds only role-appropriate permissions. |
| Secret rotated | Workloads switch to the new version and connections work. |
| Old credential revoked | Instances still holding the old credential can no longer connect. |
| Expired token | Refreshed or re-authenticated per policy; never falls back to anonymous. |
| Wrong hostname/CA certificate | TLS client rejects the connection. |
| Secret manager unavailable | Application handles per safe policy without logging secrets or falling back to default credentials. |
| Error logs/traces | No passwords, tokens, API keys, or private keys appear. |

Tests should use isolated brokers/databases/containers and synthetic credentials. Never include production credentials in integration tests, snapshots, fixtures, or CI reports.

## 13. Common credential management mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Hardcoding passwords in YAML/Git | Secrets persist in history and artifacts. | Use a secret manager and rotate exposed values. |
| Sharing admin credentials | One compromised service can control the entire system. | Dedicated identities, ACLs, and least privilege. |
| Treating environment variables as a secret vault | Credentials can leak via processes/debug/dumps. | Control injection, prefer workload identity/secret volumes. |
| Lacking a rotation plan | Credentials live too long and are hard to replace during incidents. | Rotation schedules, overlap, and expiry alerts. |
| Rotating secrets without reloading clients | Some instances continue using the old credential. | Verify connection refresh/recreation and rolling restarts. |
| Only deleting secrets from source | Already-committed credentials remain valid. | Revoke/rotate and scrub history/artifacts. |
| Logging request headers or config objects | Tokens/passwords appear in logs. | Redact and log only references/error categories. |
| Using production credentials in CI/tests | Widens exposure surface and weakens access control. | Distinct identities/secrets per environment. |
| Treating TLS as authorization | Encrypted workloads can still hold excessive privileges. | Explicit ACLs, scopes, and database grants. |

## 14. Implementation checklist

When managing credentials for a Spring Modulith application:

1. Inventory every connection: Kafka, RabbitMQ, Schema Registry, databases, HTTP APIs, and KMS.
2. Define credential type, owner, purpose, environment, scope, and expiry for each connection.
3. Create separate workload identities for producers, consumers, and admin services.
4. Store secrets in a secret manager/PKI; provision via identity or controlled secret injection.
5. Configure Spring Boot using secret references; fail fast if required credentials are missing.
6. Enforce TLS, authentication, and least privilege/ACLs across each infrastructure layer.
7. Establish rotation, overlap, reload/rolling restart, and expiration alerting.
8. Prepare revocation and incident response procedures for compromised credentials.
9. Redact secrets from logs, traces, dumps, CI output, and event payloads.
10. Test invalid/expired credentials, missing permissions, rotation, revocation, and audit trails.

Strong credential management gives each producer, consumer, and operational component its own identity, right-sized permissions, and a controllable lifecycle. When secrets are sourced from trusted stores, excluded from source/events/logs, and rotated and revoked reliably, Spring Modulith application event flows can run safely and remain straightforward to investigate in production.
