# Managing Passwords, Secrets, and Credential Rotation

## 1. Why Is Credential Rotation Important in RabbitMQ?

In RabbitMQ systems, Java/Spring AMQP applications commonly use a `username` and `password` to open AMQP connections to the broker. If a password is committed to Git, leaked in CI/CD logs, or shared across too many services, anyone holding those credentials can access every exchange, queue, and vhost permitted to that account. Merely editing a password string in `application.yml` is not enough to eliminate the risk: the broker, secret store, running instances, long-lived connections, and old-credential revocation plan must all be coordinated.

For example, `Order Service` publishes events to exchange `orders.events.x`, while `Inventory Service` consumes `orders.created.q`. The two services need different permissions. If both used `guest` or a shared administrator account, a compromise in Inventory Service would expose unnecessary publish and administrative privileges. When rotating passwords, multiple processes may keep old connections open, making it difficult to tell when the old credential is truly revoked.

This lesson belongs to the **Security** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. The module covers asynchronous messaging, exchanges, queues, bindings, routing, Java Client/Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations. Credential management underpins running those mechanisms **with least privilege and safe rotation**.

After this lesson, you will be able to:

1. Distinguish AMQP user passwords, secret stores, TLS private keys, Erlang cookies, and external service credentials.
2. Design accounts and vhosts around **least privilege**, avoiding administrative users for publishers/consumers.
3. Protect secrets in Git, deployment environments, CI/CD, Docker, Kubernetes, and logs.
4. Execute a **zero-downtime dual-account rotation** (*dual-principal rotation*) for Spring AMQP applications.
5. Verify both new and old connections before revoking the old user; understand impacts on unacked messages and publisher confirms.
6. Establish a rotation schedule, leak-response playbook, and verifiable completion criteria.

## 2. Distinguishing Types of Credentials

| Credential Type | Where Used | Appropriate Management |
| --- | --- | --- |
| **AMQP username/password** | Java Client, `RabbitTemplate`, `@RabbitListener` connecting via username/password | Dedicated account per service/role/vhost, secret manager, planned rotation |
| **RabbitMQ Management API credential** | HTTP API/UI on the Management plugin | Account with appropriate tags and rights; not blindly shared with apps |
| **Erlang cookie** | Erlang distribution auth between RabbitMQ nodes and CLI tools | Cluster infrastructure secret with its own playbook; **not** an AMQP password |
| **TLS server private key** | RabbitMQ TLS listener | Protected file/key store, rotated per certificate lifecycle |
| **Client certificate/private key** | mTLS when certificate authentication is required | Dedicated secret and cert lifecycle; never rotated merely by changing AMQP passwords |
| **LDAP/OAuth/OIDC credential/token** | Integrated auth backends or identity provider | Rotated per IdP and token/secret type; `rabbitmqctl change_password` does not suffice |
| **Password hash in definitions/internal store** | Broker-side auth storage in supported formats | Not plaintext, yet still sensitive data; keep out of public Git |

In the primary lab, we assume RabbitMQ uses the **internal authentication backend** for AMQP usernames/passwords. If your infrastructure uses LDAP, OAuth2, mTLS, or another backend, identity creation and revocation must follow that backend. Never create an internal user and assume it will take effect if the broker's auth chain delegates elsewhere.

### Who Owns Which Secret Responsibility?

```mermaid
flowchart LR
    SEC[Secret manager / CI secret store] -->|Issues versioned secret| DEP[Deployment controller]
    DEP -->|Injects secret v2| APP[Java / Spring AMQP process]
    APP -->|AMQP TLS + authentication| BROKER[(RabbitMQ broker)]
    ADMIN[Broker administrator / IaC] -->|Provisions user, vhost, permissions| BROKER
    OBS[Monitoring / audit] -->|Verifies connections & auth errors| BROKER
    OBS -->|Monitors rollout| APP
```

**A secret manager does not replace the RabbitMQ user database.** The secret manager stores and distributes values; the broker must still have a user/backend accepting the new credential. Conversely, changing a password on the broker before updating all applications causes `ACCESS_REFUSED` or connection failures on client reconnect.

## 3. Threat Model and Defense Principles

Secrets can leak through many channels: commits in source control, unprotected `.env` files, build artifacts, CI job logs, process arguments, container environments, Kubernetes manifests, database/definitions backups, or pasted ticket messages. Long password strings alone cannot protect weak storage locations.

| Risk | Typical Cause | Countermeasure |
| --- | --- | --- |
| Secret leaked in Git | Writing `spring.rabbitmq.password: actual-value` in `application.yml` | Secret references, scanners, pre-commit hooks, and revoke/rotate on exposure |
| Leak via command history/process list | Passing plaintext passwords in CLI arguments | Secure secret-provisioning channels; avoid passwords in argv/logs |
| Leak via CI/CD | Echoing variables or enabling `set -x`/full env dumps | Mask logs, least-privilege secret access, no secret echo, audit & rotate |
| Leak via container/pod spec or runtime | Environment variables readable by debug tools/host admins | Restrict RBAC and host access; prefer mounted secret volumes/workload identities where feasible |
| Shared users | All services access shared vhosts/queues as admin | Dedicated publisher/consumer accounts with narrow regexes |
| Long-lived stale secrets | No owner, rotation schedule, or revocation process | Inventory, expiry/rotation schedule, dual-principal rollout, audit |
| Incomplete revocation | Old connections stay open and continue processing | Inspect connections by username across all nodes and close old sessions cleanly |
| Unencrypted credential transit | Plaintext AMQP TCP over untrusted networks | AMQP over TLS, CA/hostname verification, network segmentation |

### Design Rules

- **Per-service and per-role accounts:** e.g., `svc_orders_publisher` and `svc_inventory_consumer`, never forcing both onto one credential.
- **Vhosts split by environment/tenant:** staging credentials have zero rights in production; permissions are scoped per vhost and resource.
- **Least privilege:** publishers get write on relevant exchanges; consumers get read on queues; configure belongs only to topology owners.
- **No secrets in source code:** never store plaintext in `application.yml`, Java constants, unit tests, or committed `docker-compose.yml`.
- **TLS and network controls:** even strong passwords can be intercepted on unprotected channels; restrict listener network access.
- **Verifiable rotation:** never mark "secret store updated to v2" as done while active connections still use the old account.

## 4. RabbitMQ Accounts and Access Permissions

RabbitMQ follows a **user + virtual host + permissions** model. An AMQP user is authenticated first, and then the broker checks `configure`, `write`, and `read` permissions against vhost resources. User tags like `administrator` and `monitoring` govern Management features; **never substitute tags for resource permissions**.

Assume the platform pre-provisions this topology:

- Vhost: `orders`.
- Exchange: `orders.events.x`.
- Target queue: `orders.created.q`.
- Publisher sends only to `orders.events.x`.
- Consumer reads only from `orders.created.q`.

| Role | Configure | Write | Read |
| --- | --- | --- | --- |
| `svc_orders_pub_v2` | Cannot self-create topology. | Exchange `orders.events.x`. | Cannot read queues. |
| `svc_inventory_cons_v2` | Cannot self-create topology. | Cannot publish. | Queue `orders.created.q`. |
| IaC/topology owner | Managed resources only. | As required for deployment. | As required for verification. |

Illustrating how permissions are granted after users are **provisioned over a secure admin channel**:

```bash
# Vhost orders and both users already exist prior to running these.
# Regex "a^" matches no resource name.
rabbitmqctl set_permissions -p orders svc_orders_pub_v2 \
  'a^' '^orders\.events\.x$' 'a^'

rabbitmqctl set_permissions -p orders svc_inventory_cons_v2 \
  'a^' 'a^' '^orders\.created\.q$'

# Verify permissions on the exact users.
rabbitmqctl list_user_permissions svc_orders_pub_v2
rabbitmqctl list_user_permissions svc_inventory_cons_v2
```

The three parameters after the username are **configure, write, read**; they are regexes, not literal exchange/queue names. This example uses an unmatchable expression `a^` to represent granting no permission in unused slots. Verify permissions against your exact broker version, vhost, and exchange types; **default exchange** and topic exchange permissions carry special rules. The commands above **do not create users or vhosts** and will fail if those do not exist yet.

With `RabbitTemplate`, `write` permission does not permit declaring queues/exchanges. If Spring Boot auto-instantiates `RabbitAdmin` or uses `@RabbitListener(bindings=...)` to create topology, an account lacking `configure` will fail. This is intentional in production: applications use pre-provisioned resources while deployment/IaC owns declarations.

### Why Avoid the `guest` User?

RabbitMQ restricts the default `guest` account to loopback connections in standard setups. Never work around remote login rejections by lifting the `guest` restriction or sharing admin credentials across services. Instead, create dedicated service accounts with vhost-scoped permissions, proper authentication, and TLS when required.

## 5. Storing and Distributing Secrets in Spring Boot Applications

### 5.1. Never Write Passwords Directly in the Repository

**Anti-pattern — do not use:**

```yaml
# ANTI-PATTERN: password value here is a dummy illustrative string.
spring:
  rabbitmq:
    username: svc_orders_pub_v2
    password: CHANGE_ME_PLAINTEXT
```

Replace with references to environment-injected config or a secret-store integration:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:orders}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
```

This uses **Spring property placeholders**, not variable substitution inside `rabbitmq.conf`. It keeps real credentials out of Git, yet **does not make the secret safe by itself**: the runtime environment and variable-read permissions must still be protected. Never add a fallback like `password: guest` or a default production password; if a secret is missing, fail fast rather than falling back to a dangerous account.

With the plain Java Client:

```java
import com.rabbitmq.client.ConnectionFactory;

ConnectionFactory factory = new ConnectionFactory();
factory.setHost(System.getenv().getOrDefault("RABBITMQ_HOST", "localhost"));
factory.setVirtualHost(System.getenv().getOrDefault("RABBITMQ_VHOST", "orders"));
factory.setUsername(requireEnv("RABBITMQ_USERNAME"));
factory.setPassword(requireEnv("RABBITMQ_PASSWORD"));

// requireEnv(...) is an app-defined helper: missing/blank -> fail fast.
// Production also requires policy-compliant TLS, timeouts, and recovery settings.
```

Never log `factory`, connection URIs containing passwords, or full environment dumps. If a password contains special characters and you embed it in an AMQP URI, URI-escape it properly; using separate properties as shown avoids syntax bugs and link-copy leaks.

### 5.2. Docker Compose: Inject from a Protected Environment

```yaml
services:
  orders:
    image: example/orders-service:1.0
    environment:
      RABBITMQ_HOST: rabbitmq
      RABBITMQ_VHOST: orders
      RABBITMQ_USERNAME: ${ORDERS_AMQP_USERNAME:?required}
      RABBITMQ_PASSWORD: ${ORDERS_AMQP_PASSWORD:?required}
```

Compose reads values from the deployment environment; **never** commit `.env` files holding real secrets. Environment variables can still be inspected by anyone with container/runtime privileges, so lock down the Docker host, CI variables, and access controls. For production infrastructure, consider a secret manager, mounted secret files, or workload-identity integrations instead of manual plaintext strings.

### 5.3. Kubernetes: Reference a Provisioned Secret

Example container snippet in a Deployment:

```yaml
containers:
  - name: orders
    image: example/orders-service:1.0
    env:
      - name: RABBITMQ_USERNAME
        valueFrom:
          secretKeyRef:
            name: orders-amqp-v2
            key: username
      - name: RABBITMQ_PASSWORD
        valueFrom:
          secretKeyRef:
            name: orders-amqp-v2
            key: password
```

Assume Secret `orders-amqp-v2` was created via pipeline or External Secrets/CSI/an organization-managed secret manager. **Never commit `stringData` containing real passwords into Git manifests.** A Kubernetes Secret is an API object whose `data` field is merely base64-encoded—**base64 is not encryption**. Enforce RBAC, encryption at rest per policy, auditing, and restricted pod/secret read permissions.

**Important during rotation:** values injected via `env` are normally read at container startup; updating the Secret does not change environment variables inside a running Java process. You need a **controlled rolling restart** or an explicit application-supported connection refresh mechanism. Mounted secret files may be updated by the platform, yet file updates **do not guarantee** an active `CachingConnectionFactory` picks up the new password and opens new connections.

## 6. Why You Should Not Just Change One User's Password and Hope Everything Updates

A RabbitMQ application typically holds **long-lived AMQP connections** and opens channels over them. Username/password authentication normally happens when the connection is established. Java/Spring clients can keep using an open connection indefinitely without re-sending passwords per message. Consequently:

- Changing the password on the broker **does not guarantee** existing open connections drop or re-authenticate immediately.
- An application whose secret store was updated **will not necessarily** use it if `ConnectionFactory` keeps the old connection or the process has not reloaded config.
- An instance restarting after the broker's password changed—while still holding the old secret—will **fail to reconnect**.
- Deleting an account or editing permissions must be verified against **the list of active connections**, not only by testing that new logins with the old credential fail.

### Two Rotation Strategies

| Strategy | Explanation | Pros / Cons |
| --- | --- | --- |
| **In-place password change** | Keep `svc_orders_pub`, overwrite its password | Fewer accounts, yet hard to support a dual-secret overlap window for **new connections**; instances risk disconnect failures during staggered rollouts |
| **Create new principal and migrate gradually** | `svc_orders_pub_v1` and `svc_orders_pub_v2` coexist for a bounded transition window | Supports rolling deployments and clearly reveals which clients still use the old user; requires managing permissions for two accounts and revoking on schedule |

With RabbitMQ internal username/password auth across multiple replicas, **dual-principal rotation** is usually much easier to control. It is a transition plan for reducing downtime, **not a reason to keep dozens of permanent users**. Once v2 is stable, revoke v1.

### Different Verification Signals During Rotation

```mermaid
flowchart TD
    A[New secret created] --> B[Broker receives new identity]
    B --> C[Vhost/exchange/queue permissions valid]
    C --> D[App deployed with new credential]
    D --> E[New connections authenticate as v2]
    E --> F[Publish / consume / confirm / ACK succeed]
    F --> G{Any connections still on v1?}
    G -->|Yes| H[Track down legacy client / continue rollout]
    H --> G
    G -->|No| I[Revoke v1]
    I --> J[Verify v1 cannot open new connections]
    J --> K[Post-rotation monitoring + audit log]
```

**Important:** "Secret updated" proves only stage A, not B–K. "Password changed in RabbitMQ" likewise does not prove application traffic has switched to the new identity.

## 7. Standard Procedure: Dual-Service-Account Rotation

Suppose the publisher currently uses `svc_orders_pub_v1` in vhost `orders`. The goal is migrating to `svc_orders_pub_v2` without halting all publishers simultaneously or leaving an uncontrolled security window.

### Step 0 — Inventory and Blast-Radius Assessment

Before making changes, document:

1. **Owner** of the user/password, vhost, and consuming services; which environment is production/staging/test?
2. Is the current authentication backend **internal RabbitMQ users**?
3. How many instances/pods, connection pools, background jobs, admin scripts, exporters, or ops tools use the old user?
4. Which resources does the old user have `configure/write/read` on? Do multiple services share one identity despite different roles?
5. Queue state, ready/unacked message counts, publisher confirms, DLQs, quorum/cluster health, and baseline connection counts.
6. Rollback policy, maximum overlap window, who is authorized to revoke credentials, and criteria for "rotation complete."

Specifically, if one user serves both publishers and consumers, altering permissions abruptly can disrupt multiple message flows. **Separate roles** as part of the plan or run a dedicated migration rather than copying overly broad legacy permissions onto v2.

### Step 1 — Generate Secret v2 Safely and Provision Account v2

Generate a high-entropy random secret via an approved secret manager or provisioning tool. Never use timestamps, service names, passwords reused across environments, or strings hardcoded in pipelines. Record versions and audit trails in the secret store.

Provision `svc_orders_pub_v2` via RabbitMQ Management API/CLI/IaC over a **secured** admin channel. When using the CLI, avoid passing plaintext passwords in arguments where they enter shell history, job logs, or process listings. If using the API, use HTTPS, least privilege, and secure payload delivery; never put tokens/passwords in URLs or request logs.

This lesson omits literal `rabbitmqctl add_user <user> <password>` commands with real passwords because copying them into terminals/CI is a common leak vector. Account v2 must be created **before** rolling out the updated application.

Verify the user exists:

```bash
# Run with admin rights on the target environment's broker/node.
rabbitmqctl list_users
rabbitmqctl list_user_permissions svc_orders_pub_v2
```

`list_users` shows identities and tags without exposing passwords. **Never attach the `administrator` tag** to a service publisher unless it genuinely needs administrative API access.

### Step 2 — Grant Narrow Permissions to the New Account

Using the pre-provisioned `orders` example, allow publishing only to the target exchange:

```bash
# User and vhost must already exist. Do not grant unnecessary configure/read.
rabbitmqctl set_permissions -p orders svc_orders_pub_v2 \
  'a^' '^orders\.events\.x$' 'a^'

rabbitmqctl list_user_permissions svc_orders_pub_v2
```

A Spring AMQP app using this user should not self-declare queues/exchanges in production. If the service currently depends on `RabbitAdmin` auto-declaration, move topology ownership to IaC/admin first or grant explicit scoped permissions per design; never rush to grant `configure = .*` on v2 just to silence errors.

Test in a test vhost or approved scope: v2 can **publish to the right exchange**, yet cannot access out-of-scope resources. Check topic permissions/default exchange behavior too if your topology relies on them.

### Step 3 — Store v2 in the Secret Store and Perform a Rolling Rollout

1. Save v2 `username` and `password` under a service-specific version/secret reference.
2. Update the Deployment/CI config or secret reference for a **canary group** to v2.
3. Start/recreate the canary's connections to confirm it **actually logs in as v2** rather than holding an old connection.
4. Publish a test message with a unique `eventId`, observing publisher confirms or downstream processing as required.
5. Monitor AMQP auth failures, connection reconnect churn, app logs, `messages_ready`/`messages_unacknowledged`, DLQs, and latency.
6. If healthy, roll out gradually to remaining replicas and jobs, avoiding restarting all consumer/quorum workloads simultaneously unless necessary.

**Spring AMQP nuance:** `CachingConnectionFactory` caches connections and channels. Updating `RABBITMQ_PASSWORD` in the secret store without recreating connections or refreshing app config leaves the process **using the credentials loaded at startup**. With Kubernetes `env` from Secrets, a rolling pod restart is usually the cleanest way to establish fresh v2 sessions.

Mid-rollout, v1 and v2 operate concurrently. If both are publishers, messages publish to the same exchange per their permissions. If both are consumers on the **same queue**, they act as competing consumers; RabbitMQ does not broadcast every delivery to both. Handlers must be idempotent, with controlled retries and redelivery so closing old connections during rollout causes no duplicate side effects.

### Step 4 — Inspect Active Connections

On **every node** in the cluster serving the workload, run a read-only check:

```bash
# List connection names, authenticated user, vhost, and state.
rabbitmqctl list_connections name user vhost state
```

Reconcile v1/v2 connections against replicas, automation, scheduled jobs, and dependent services. Zero v1 connections on one node does not prove every other node is clear. V1 connections can persist long after the secret store updates to v2 because AMQP connections are long-lived.

If v1 connections remain:

- Check un-rolled replicas, infrequently run background jobs, stuck pods, or workers outside the main deployment.
- Never revoke the old account blindly before accounting for `unacked` messages or unconfirmed publishes.
- If old connections must be closed, use selective session closure and drain procedures; abrupt disconnects cause **redeliveries** and ambiguous publish-confirm states.
- Never treat a single `0` reading as permanent proof; continue observing across an interval covering critical scheduled jobs.

### Step 5 — Revoke v1

Once all clients have switched to v2, no needed v1 connections remain, and the owner confirms no scheduled jobs still depend on it, revoke the old account:

```bash
# Execute only after verification is complete and approved.
# Example for vhost orders; modifies real broker users.
rabbitmqctl clear_permissions -p orders svc_orders_pub_v1
rabbitmqctl delete_user svc_orders_pub_v1
```

If the old account held permissions on multiple vhosts, deleting the user has broader scope than a single `clear_permissions -p orders`; audit thoroughly before running. Some auth paths and active connections may not terminate in the exact way expected solely from editing passwords/users/permissions. **Verify old sessions actually ended**, and use controlled disconnection if incident response demands immediate cutoff.

Next, attempt a **new connection** with v1 in an authorized test: it must be rejected. Never test using a `RabbitTemplate` still holding an old v1 connection and wrongly conclude the credential remains valid.

### Step 6 — Complete Audit and Post-Change Monitoring

Log the v2 issuance time, secret version, approver, rolled-out services, test cases, v1 revocation timestamp, and connection state. Never record password values in audits.

Continue watching:

- `ACCESS_REFUSED` and new authn/authz errors.
- Connection counts per user and vhost on every node.
- Reconnect/channel errors, publish/consume rates, publisher confirms, and consumer acknowledgements.
- `messages_ready`, `messages_unacknowledged`, DLQ depth, and retry rates.
- Periodic jobs or infrequent tasks that might only surface errors after the old account is revoked.

Once complete, update the inventory so v2 is the active principal with a **next scheduled rotation date**. Never keep v1 indefinitely "just as a backup" if the objective was retiring an old credential.

## 8. Rollback and Compromised-Credential Response

### 8.1. Scheduled Rotation: Prepare Rollback Before Revocation

During proactive rotation with no evidence of compromise, if canary v2 fails to connect due to permissions, vhost, or TLS:

1. **Halt rollout** to remaining replicas.
2. Identify the failure from logs, `ACCESS_REFUSED`, vhost permissions, and connection state.
3. While v1 remains valid and uncompromised, roll the canary back to **secret v1 retained in the secret manager** and restart/recreate connections cleanly.
4. Do not delete v2 while processes still depend on it; stop or migrate them first.
5. Fix the configuration, re-test v2, and only then resume rollout.

Once v1 has been revoked, **do not blindly restore the old account** to roll back—especially during a suspected credential compromise. Issue v3 and migrate forward, or follow an approved recovery playbook. Rollbacks must align secret store versions, RabbitMQ users/permissions, deployment images, and live connections; changing only one side recreates failures.

### 8.2. Incident: Secret Leaked or Suspected Compromised

In an emergency, leaving two credentials valid for an extended window may be unacceptable. Prioritize stopping abuse while communicating application impact:

1. Trigger incident response; identify the account, vhost, permissions, affected services, logs, and suspected exposure time.
2. Restrict network ingress or permissions **immediately** if needed, weighing availability impact against risk.
3. Provision a new identity with a secure secret, fast-deploy prioritized services, and verify publish/consume flows.
4. Revoke or disable the old identity and **verify/close old connections** per playbook. Changing the password alone may not drop existing connections.
5. Preserve audit evidence, investigate abnormal activity, and assess which messages/queues/vhosts may have been accessed.
6. Purge leaked secrets where applicable, yet **never treat deleting a Git commit as sufficient**: revoke/rotate and check forks, artifacts, caches, logs, and backups.
7. Verify services post-revocation, document root cause, and harden secret provisioning/storage.

**The trade-off between security and zero downtime** shifts with incident severity. During an active compromise, forcibly dropping suspected connections may trigger redeliveries or transient failures, yet remains necessary to stop abuse. Ensure safe message recovery mechanisms are in place.

## 9. How Does Rotation Impact Messaging Correctness?

Credential rotation is not merely a login event. Restarting consumers, closing connections, or changing permissions can affect unacknowledged deliveries and publishes awaiting confirms.

| Disruption Point | Possible Effect | Application Safeguard |
| --- | --- | --- |
| Consumer received message yet has not ACKed | Closing connection causes broker to redeliver unacked deliveries | Handler **idempotent** by `eventId`/business key within appropriate transactions |
| Publisher sent message yet has not received confirm | Broker may have persisted it while confirm ACK was lost on disconnect | Keep logical event ID, retry with backoff/outbox as needed; downstream deduplicates |
| Container starts with revoked old secret | Auth failure opening AMQP connection; listener stops running | Ordered v2 rollout, startup readiness checks, auth-failure monitoring |
| Publisher v2 has valid user yet lacks `write` | Connection opens yet publish fails or channel closes | Test **actual operations**, not just login |
| Consumer v2 has valid user yet lacks `read` | Connection opens yet `basic.consume` is denied | Verify queue read permission and listener logs |
| Two consumer generations run on same queue | Competing consumers; each message goes to one, not broadcast to both | Capacity planning, idempotency, ordering expectations, bounded retries |
| Mass disconnect during revocation | Reconnect storm, broker/cluster load spike, backlog | Rolling rollout, backoff/jitter, load-tested concurrency/prefetch |

### Publisher Confirms and Consumer ACKs Do Not Replace Rotation Verification

A publisher running v1 may have received confirm ACKs right before v2 deployed; that **does not prove** the application uses the new credential. Observe connections **by username** and run a test specifically from a v2 client.

A consumer that committed a DB update before sending its ACK can receive the same event again if its old connection drops. For sensitive operations like payments or inventory reservation, enforce deduplication via unique constraints or a processed-event store inside the transaction rather than assuming "rotation happens only once."

If emitting a downstream event happens alongside an inbound ACK, a failure window remains between publish and ack. A **transactional outbox** preserves publish intent durably; publisher confirms confirm broker acceptance; neither automatically provides exactly-once side effects across services.

## 10. Differences Between Rotating AMQP Passwords, Erlang Cookies, and TLS Certificates

### 10.1. Do Not Use `rabbitmqctl change_password` to Rotate Erlang Cookies

`RABBITMQ_ERLANG_COOKIE` and the Erlang distribution cookie file authenticate inter-node Erlang communication and CLI tools as configured. This is a **completely different secret** from an AMQP user's password. Rotating the cookie does not use AMQP `rabbitmqctl change_password`; it affects node-to-node/CLI trust and normally requires a dedicated cluster playbook.

In a cluster, if nodes or CLI tools accidentally hold mismatched cookies, cluster control and inter-node communication can break. **Never change cookies node-by-node casually** or restart an entire cluster at once to experiment; evaluate version, quorum, data state, and supported rollout steps.

### 10.2. Docker Bootstrap User Secrets Are Not a Rotation Mechanism

Some RabbitMQ images/entrypoints support variables like `RABBITMQ_DEFAULT_USER` and `RABBITMQ_DEFAULT_PASS` for initial bootstrapping on a fresh state. When persistent volumes already exist, changing these variables **does not necessarily update** the broker's stored user password. Never assume editing Docker Compose env vars and restarting rotates RabbitMQ credentials.

Always verify the account state on the broker, confirm fresh v2 logins succeed, and revoke v1. When using definitions import/password hashes, manage the config source and user lifecycle carefully so future bootstraps do not unexpectedly overwrite accounts.

### 10.3. When Using LDAP/OAuth2/mTLS

| Auth Mechanism | Source of Truth | Rotation Approach |
| --- | --- | --- |
| Internal user password | RabbitMQ internal authentication backend | Create/rotate RabbitMQ user via secure admin channel, then update clients |
| LDAP/Active Directory | Identity provider/directory | Follow LDAP/AD password/account rotation policies; verify RabbitMQ permission mappings |
| OAuth 2.0/JWT | Identity provider and client/token lifecycle | Rotate client secrets/keys/certificates or tokens per IdP; verify validity and audience/scopes |
| TLS client certificate / mTLS | CA/PKI and trust configuration | Issue new cert, update trust if needed, roll out clients, revoke old cert per PKI |
| Erlang cookie | RabbitMQ node/CLI Erlang distribution | Separate cluster/server playbook; never bundle with AMQP credential rotation |

Never assume "changing a user in `rabbitmqctl`" has any effect if the broker authenticates against an external backend. Know the actual **order of authentication backends and authorization mechanism**, not merely whether a same-named user exists in the internal DB.

## 11. Monitoring and Rotation Acceptance Criteria

Do not measure rotation success solely by deployment rollout counts. Define measurable criteria:

| Check | Evidence Source | Pass Condition |
| --- | --- | --- |
| New identity holds exact permissions | `rabbitmqctl list_user_permissions` and tests from v2 client | v2 accesses exact vhost, allowed ops succeed, denied ops fail |
| Replicas switched to v2 | RabbitMQ connection list + deployment inventory | Zero active required replicas/jobs remain on v1 |
| Publisher flow intact | Confirm callbacks/metrics, test message with unique `eventId` | Publishes and routes cleanly under v2 permissions |
| Consumer undisturbed beyond bounds | Consumer metrics, ready/unacked counts, DLQs | Backlog and errors within acceptable thresholds; no duplicate side effects on redelivery |
| Old credential revoked | User/permission inspection and authorized **new connection** test using v1 | Old login rejected; no unauthorized active v1 sessions remain |
| Security and audit | Secret manager audit, deployment diffs, broker logs | No plaintext in Git/logs; clear timeline and owner |
| Cluster consistency | Per-username connection lists on every node | No node still hosting stray v1 processes |

### What Should Be Logged

Log **non-sensitive account names**, service name, vhost, node, timestamp, connection ID or trace ID, action/result, and exception type. Never log:

- Passwords, tokens, Erlang cookies, private keys, Authorization headers.
- AMQP URIs containing usernames/passwords.
- Full `Environment`, `ConfigProps`, or Kubernetes Secret objects.
- Sensitive business payloads solely to prove a credential change.

When using Spring Boot Actuator or config inspection tools, protect endpoints and confirm **sanitization/redaction** rules are active; never assume every version automatically masks custom secret keys.

## 12. Pre- and Post-Rotation Test Matrix

Run user/permission edits or forced-disconnect tests on an **isolated test vhost/broker**—never disrupt shared production service connections.

| Case | Scenario | Expected Condition / Output |
| --- | --- | --- |
| **T1 — Create v2** | Provision `svc_orders_pub_v2` with narrow permissions | User exists with exact permissions on `orders` and no unneeded admin tags |
| **T2 — New v2 login** | Open AMQP/TLS connection from test client using v2 | New connection authenticates cleanly on target broker/vhost |
| **T3 — Permitted publish** | v2 sends message with unique ID to `orders.events.x` | Broker accepts publish with expected confirm/routing |
| **T4 — Forbidden operation** | v2 attempts to read an unauthorized queue in test env | Broker denies read; confirms `.*` was not granted by mistake |
| **T5 — Rolling canary** | Move one replica to v2 while others stay on v1 | Publish/consume continues; connection listing accurately shows both v1 and v2 |
| **T6 — All replicas** | Migrate all replicas and background jobs to v2 | No required v1 connections remain on any node |
| **T7 — Old credential blocked** | After revoking v1, open a **new connection** with v1 in an authorized test | Authentication fails; no unintended v1 sessions remain open |
| **T8 — Restart/reconnect** | Restart a v2 instance and observe client reconnect | Client uses v2 after restart and never falls back to old secret |
| **T9 — In-flight deliveries** | In test env, stop consumer with unacked deliveries | Redelivery creates no duplicate side effects thanks to idempotency |
| **T10 — Uncertain confirm** | Interrupt test publisher while publish awaits confirm | Outcome handled as uncertain; retry keeps logical ID without business duplication |
| **T11 — Auth/permission failure** | Run canary with wrong vhost or missing write/read | Fails with clear reason; rolls back before revoking v1 |
| **T12 — Cluster coverage** | Cross-check connections/vhosts/permissions across nodes | No missed legacy workers or load-balanced nodes |

Never use `Thread.sleep(5000)` and declare rotation done. In RabbitMQ/Spring AMQP, tests should **await concrete conditions** (fresh v2 connection, target `eventId` processed, zero v1 connections, matching confirms) with bounded timeouts and diagnostics. A daily scheduled job needs inventory/checkpoints rather than a five-second observation window.

## 13. Common Failures and Remediation

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| `ACCESS_REFUSED - Login was refused` after rollout | Wrong secret, user not provisioned, vhost/backend mismatch, client still on v1 | Match secret version with broker account, auth logs, and vhost; never print passwords |
| Connection opens yet publish closes channel | v2 lacks `write` on exchange or topic permissions | Inspect policies/regexes and actual publish target |
| Listener does not consume | v2 lacks `read` on queue, or queue/vhost missing | Check permissions on exact queue, vhost name, and listener logs |
| Spring startup fails declaring queue | Service lacks `configure` while `RabbitAdmin` declares topology | Separate ownership; pre-provision resources instead of granting admin |
| Kubernetes Secret updated yet app still uses v1 | `env` injected only at container start; old connection cached | Rolling-restart pods, recreate connections safely, inspect actual user |
| Old password changed yet `list_connections` still shows v1 | Long-lived AMQP session not closed or re-authenticated | Drain/restart/disconnect selectively; verify across every node |
| v1 deleted yet nightly job fails | Periodic job omitted from rollout inventory | Fix inventory, secret reference, and canary checks for infrequent jobs |
| Duplicate messages after rotation | Connection lost before ACK/confirm, triggering redelivery/retry | Idempotency, publisher confirms, outbox, and fault-injection testing |
| Data lost during user swap | Inbound ACK and outbound publish uncoordinated; old credential revoked too early | Use outbox/confirms, drain, and monitor pending counts before revoking |
| `RABBITMQ_DEFAULT_PASS` updated yet password unchanged | Bootstrap-only image feature, does not rotate existing state | Use proper backend user management, then test new logins |
| All pods reconnect simultaneously | Unthrottled rolling update or simultaneous secret expiry | Canary, backoff/jitter, and max-unavailable limits |
| Credentials still exposed after file deletion | Still in Git history/forks, CI logs, container images, or backups | Revoke secret, scrub/rotate per incident policy; deleting from working tree is not enough |
| CLI cannot manage users | Wrong Erlang cookie/node name/CLI rights, or external auth backend | Separate CLI/cluster issues from AMQP user issues; check actual identity source |

**Distinguishing authn vs. authz errors:** An AMQP connection can open cleanly as v2 and still have its channel closed when publishing to an unauthorized exchange. Therefore, never treat "socket connected" as sufficient proof. Test **the exact operations the service performs**, including publisher confirms and consumer ACKs where relevant.

## 14. Practice Lab: Planning Rotation for Order Service

### Part A — Baseline and Permissions

In a test broker/vhost `orders`:

1. Create exchange `orders.events.x` and queue `orders.created.q` with an admin/topology owner and add the proper binding.
2. Provision v1 service accounts for publisher and consumer using test-only dummy secrets.
3. Verify publisher has only `write` on the exchange, consumer has only `read` on the queue, and neither has the `administrator` tag.
4. Run local Spring Boot apps with environment-injected secrets; emit `evt-baseline-001` and verify publish and consume.

**Never write real passwords into Markdown, Git, logs, or shell-history-recorded commands.**

### Part B — Create v2 and Verified Rollout

1. Create both v2 accounts/secrets over a secure provisioning channel.
2. Grant the narrow permissions designed in Section 4 without copying unnecessary admin rights from v1.
3. Start one v2 publisher, verify its connection on the broker, and emit `evt-canary-001`.
4. Start one v2 consumer on the target queue; verify payload processing and absence of duplicate side effects while v1 and v2 coexist.
5. Migrate remaining instances; verify no required v1 connections remain on any node.
6. Revoke v1 in the test env, confirm **new connections** with v1 fail while v2 traffic continues smoothly.

### Part C — Fault Injection and Rollback

1. Intentionally misconfigure write permissions on **publisher v2 in the test environment**; observe authentication succeeding while publishing is denied.
2. Only while v1 remains valid and uncompromised, roll the canary back to v1 per plan without restarting all replicas simultaneously.
3. Restore correct permissions, re-verify v2, and resume rollout.
4. In the test broker, stop a v1 consumer with unacked deliveries and observe redelivery; verify idempotency.
5. Draft an incident runbook for an actual v1 compromise: blocking abuse, rotating secrets, severing old sessions, and assessing impacted messages.

The lab deliverable is an **event timeline table** recording secret versions, v1/v2 connection counts, rollout progress, test event IDs, authn/authz errors, and revocation time—with zero credential values included.

## 15. Pre-Signoff Rotation Checklist

- [ ] Verified exact auth backend, vhost, service owner, and every client using the identity.
- [ ] Created strong, unique per-environment/per-service secrets absent from Git, logs, CLI args, and artifacts.
- [ ] New user provisioned in RabbitMQ or the authoritative identity provider.
- [ ] `configure/write/read` permissions restricted to required resources; no unnecessary `administrator` tags.
- [ ] TLS, hostname verification, and secret delivery paths verified.
- [ ] Canary opened a **new v2 connection** and passed real business operations.
- [ ] All pods/instances, batch jobs, and automation received secret v2 and opened fresh connections.
- [ ] No needed v1 sessions remain on any relevant RabbitMQ node; stale ones drained/closed cleanly.
- [ ] v1 revoked and **new connections** using v1 verified rejected.
- [ ] Publisher confirms, consumer ACKs, queue backlog, DLQs, retries, and idempotency meet expectations post-rollout.
- [ ] Rollback/incident plan, audit trail, and next rotation date documented; old credentials not left around indefinitely.

## 16. Self-Evaluation Questions

1. Why is updating `RABBITMQ_PASSWORD` in a Kubernetes Secret insufficient proof that Spring Boot is using the new password?
2. How do AMQP username/password and `RABBITMQ_ERLANG_COOKIE` differ in purpose and rotation procedure?
3. Why is dual-principal rotation usually better than in-place password replacement with multiple replicas and long-lived connections?
4. Why should publishers and consumers have separate service accounts instead of sharing an administrator user?
5. In `rabbitmqctl set_permissions -p orders user configure write read`, which permission group does each regex govern?
6. Does a successful AMQP connection as v2 prove the user can publish to the main exchange?
7. Why must `rabbitmqctl list_connections` be checked on **every node** in a clustered broker?
8. After changing a password while v1 connections remain open, is it accurate to conclude "the old user can no longer do anything"?
9. When closing consumer connections during rotation, what happens to unacked messages, and what property must handlers have?
10. Does a publisher confirm timeout during a restart prove the broker never received the message?
11. When a password is pushed to Git, why is removing the password line in a new commit insufficient incident response?
12. Is `RABBITMQ_DEFAULT_PASS` from image bootstrap a password-rotation mechanism for nodes with existing data?
13. Why does base64-encoded `data` in a Kubernetes Secret not equal secret encryption?
14. If the broker uses an LDAP or OAuth2 backend, where does identity rotation belong?
15. Before revoking v1, what evidence reduces the risk of service outages and missed periodic jobs?

**Completion criteria:** learners can protect RabbitMQ passwords/secrets, scope AMQP permissions per service and vhost, plan safe v1-to-v2 rotations, verify runtime connections across all nodes, revoke old credentials, and explain impacts on publisher confirms, consumer acknowledgements, retries, and deduplication. They can also distinguish AMQP passwords from TLS keys/Erlang cookies and respond properly to credential leaks rather than just editing one config variable.
