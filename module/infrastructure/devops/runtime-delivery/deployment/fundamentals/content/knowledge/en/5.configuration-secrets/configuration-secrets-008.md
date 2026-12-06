# Rotating Secrets While Multiple Versions Run Simultaneously

## 1. Why Rotate Secrets While an Application Is Running?

Secrets are sensitive data used by applications or systems to authenticate, authorize, or protect data. Examples include database passwords, API tokens, service access keys, private keys, TLS certificates, and encryption keys. **Secret rotation** is the controlled process of replacing an active secret with a new secret, updating dependent components, and revoking the old value in sequence.

Secrets may need rotation on a schedule, when personnel or access permissions change, when tokens near expiration, when required by a provider, or when compromise is suspected. Changing a value abruptly while multiple application versions are running can disconnect instances that have not yet received the new secret. This frequently happens during rollouts: old and new versions coexist for a period, each potentially holding configuration or connections established at different times.

For example, the `orders-api` service runs three replicas of version `2.4.1` while rolling out version `2.5.0`. Both versions connect to the database using a credential. If the old credential is revoked before all `2.4.1` replicas stop using it, in-flight requests or new connections from the old version may fail. A safe procedure creates a compatibility window where both credentials are valid, shifts consumers to the new credential, verifies usage, and only then revokes the old credential.

The goals of a rotation are:

- Every serving version can still authenticate throughout the transition window.
- The new secret is issued and distributed over protected channels.
- The system verifies that consumers have genuinely switched to the new secret.
- The old secret is revoked once no legitimate dependencies remain.
- A halt or recovery plan exists if any transition step fails.
- Audit evidence records secret versions, timestamps, and outcomes without logging secret values.

## 2. Participating Components and Secret States

A rotation workflow typically involves four roles:

| Component | Role |
|---|---|
| Secret issuer/provider | Generates or issues the new secret, setting lifetime and permissions |
| Secret manager/distributor | Stores, controls access, distributes, and tracks secret versions |
| Application consumers | Application versions, workers, jobs, or agents using the secret |
| Protected resource/provider | Database, API, broker, or service validating the secret on connection |

Not every secret supports two coexisting values. Support depends on the target authentication system. A database may allow two distinct users with equivalent permissions during transition; an API provider may permit multiple active tokens; a new certificate may be trusted alongside the old certificate. Conversely, some services allow only one active key at a time. For those, use secondary keys, alternate accounts, trust overlap, or a planned maintenance window with controlled downtime.

The secret lifecycle can be modeled as:

1. **ACTIVE:** the current secret actively used by consumers.
2. **PREPARED:** the new secret has been generated and stored securely, though consumers have not yet finished migrating.
3. **OVERLAP:** both old and new secrets are valid simultaneously to support running versions.
4. **NEW_ACTIVE:** consumers have migrated to the new secret; the system is monitoring and awaiting revocation criteria.
5. **REVOKED:** the old secret has been invalidated.
6. **DESTROYED/EXPIRED:** the old secret is deleted or expires per retention policy.

Exact state names vary across platforms. What matters is distinguishing creating a new secret, distributing it, verifying usage, and revoking the old secret. Merely updating a value in the secret manager does not prove all running processes have received or started using that value.

## 3. The Overlap Model: Keeping Two Credentials Valid During Transition

The overlap model allows both old and new secrets to be accepted for a bounded period. During this window, each consumer migrates independently. Only when all valid consumers use the new secret and no connections or jobs rely on the old secret does operations revoke the old value.

~~~mermaid
flowchart TD
    A[Old credential active] --> B[Generate new credential]
    B --> C[Activate new credential on target service]
    C --> D[Distribute new secret to consumers]
    D --> E[Roll out or reload each consumer]
    E --> F[Verify all versions use new secret]
    F --> G{Any consumers or connections still using old secret?}
    G -->|Yes| E
    G -->|No| H[Revoke old credential]
    H --> I[Monitor post-revocation and close rotation]
~~~

Example with a database supporting multiple users:

- User `orders_app_v1` is used by current running versions.
- The team creates user `orders_app_v2` with equivalent permissions scoped strictly to required schemas and operations.
- The secret manager stores `orders_app_v2`'s credential as a new version.
- Application versions are rolled out gradually so new connections open under the new user.
- The team confirms no active connections or jobs remain on `orders_app_v1`.
- The old user is disabled or its permissions revoked; after verification, the old credential is deleted per policy.

This avoids changing the password of a shared account in place. It also preserves a fallback path during overlap: if a new version fails to connect, unmigrated consumers can keep using the old credential while the team fixes the bug. However, overlap must be time-bounded and owned. Leaving two credentials active indefinitely widens the attack surface and makes it hard to tell which credential is still needed.

## 4. Phased Rotation Workflow

### Phase 1: Inventory Consumers and Dependencies

Before generating a new secret, identify every place using the old value. Consumers may include:

- Replicas across multiple application versions.
- Background workers, schedulers, and cron jobs.
- Scheduled migration or batch jobs.
- Deployment agents, monitoring agents, and integration systems.
- Long-lived connections, connection pools, or cached authentication sessions.
- Disaster recovery systems, operational scripts, or standby environments.

The inventory should record secret type, owner, target resource, consumers, environment, reload method, lifetime, and associated permissions. Never put secret values in the inventory. Failing to identify a consumer can cause revocation to break a rarely run job or an unverified standby environment.

Distinguish currently running consumers from consumers that may start later. A weekly batch job might not appear during a few minutes of rollout observation yet still fail with the old credential when its schedule triggers. The observation window must either span critical job schedules or update and verify them explicitly.

### Phase 2: Generate the New Secret and Activate It on the Target Resource

Create the new value using an appropriate security mechanism: secret manager, token issuer, database, or PKI. Grant only the necessary permissions and lifetime. For database credentials, the new user should receive only the permissions needed for actual operations. Do not grant broader admin rights just to avoid errors during migration.

Before distributing widely, verify the new credential using a test consumer or bounded connection check. Confirm required read/write permissions, target database/schema, endpoint, and certificates. Never expose the secret in command lines, logs, or shared documentation. Creating the new secret does not mean it is safe to revoke the old one yet.

### Phase 3: Distribute the New Secret and Deploy Compatible Consumers

Store the new secret under a separate version or identifier in the secret manager. Consumers need a way to identify which version to use—for example, configuration referencing a specific secret version or a switchable alias. Updating an alias enables coordinated cutover, but is only safe when consumers pick up changes and actually reload or recreate connections.

When rolling out a new version, ensure older still-serving versions can also handle the transition during overlap. Two common approaches exist:

- Update the secret and reload configuration in running processes if the application and platform support safe reloading.
- Roll out new processes with the new secret, wait for readiness, and gradually replace old processes.

Never assume applications automatically absorb secret changes. Environment variables are generally bound at process launch; modifying a value in a secret manager or config object does not alter the environment of running processes. Mounted secret files may be updated by the platform, but the application still has to re-read the file. Connection pools may retain connections authenticated under the old credential until recreated.

### Phase 4: Shift Traffic and Verify

Roll out consumers in waves or by version. Each cohort must pass readiness and execute expected operations before proceeding. Monitor:

- Successful connections under the new credential.
- Authentication failures, authorization errors, and retry counts.
- Remaining connections using the old credential.
- Status of connection pools, workers, and scheduled jobs.
- Error rates, latency, and business metrics after shifting traffic.
- Secondary environments, standby sites, and operational tools.

Do not rely solely on deployment completion status. A Pod may have received the new secret yet still hold an old connection pool; an old worker may not have restarted; a scheduled job may not have executed yet. Stronger evidence comes from secret-free event logs, metrics broken down by credential identity or version, target resource audit logs, and direct checks on each consumer.

### Phase 5: Revoke and Close the Rotation

Revoke the old secret only once all conditions are satisfied:

- All active consumers have switched to the new secret.
- No active connections, tokens, or valid sessions require the old secret.
- Workers, scheduled jobs, standby environments, and operational tools have been updated.
- The observation window has covered infrequent consumers.
- The new version operates stably and a contingency plan exists if post-revocation errors occur.

Revocation may mean disabling a user, revoking a token, removing a key from an active list, revoking a certificate, or blocking the credential on the target resource. Afterward, monitor for authentication failures and test critical flows. If error-free, mark the rotation complete and purge temporary copies of the old value per policy. Never leave old plaintext values in tickets, logs, chats, or pipeline variables for reference.

## 5. Coordinating Rotation While Old and New Versions Coexist

During a rolling deployment, old and new versions typically coexist temporarily. They may differ in how they read configuration, secret names, authentication algorithms, or connection lifetimes. Rotation design must maintain compatibility across the entire overlap window.

| Version or Consumer | Old Secret | New Secret | Operational Requirement |
|---|---|---|---|
| Old version | Allowed during overlap | Only if reload or new config is supported | Continues serving during rollout |
| New version | May be needed during transition | Supported | Should prefer new secret with explicit checks |
| Old worker | May still be using | Must be updated on schedule | Do not overlook background tasks |
| New worker | Per compatibility contract | Supported | Verify before accepting jobs |
| Operational tools | May hold separately stored credentials | Must migrate per inventory | Leave no old credentials outside app flow |

If an old version cannot read the new secret, overlap can still be achieved at the target resource by keeping both credentials active. The old version continues using the old secret while the new version uses the new secret; once all old versions and consumers are replaced, the old credential is revoked. This is often simpler and safer than forcing configuration reloads onto a process not built for reloading.

If the target resource allows only a single credential, a different transition design is needed. You might create a secondary account or token if supported, introduce an authentication proxy layer, or schedule a brief planned maintenance window. Never assume changing one account's password preserves existing connections or lets old versions open new ones; behavior depends on the database, API provider, and session policy.

### Example Rollout Transition Timeline

Suppose two replicas run version `2.4.1` and two run version `2.5.0`. A new credential has been created and both versions can authenticate with their respective credentials.

| Time | Action | Expected State |
|---|---|---|
| T0 | Create new credential and activate in database | Both old and new credentials are valid |
| T1 | Update secret for version `2.5.0` | New replicas connect with new credential |
| T2 | Gradually replace `2.4.1` replicas or update old consumers | No replicas depend on old credential |
| T3 | Verify workers, jobs, and connection pools | Zero old consumers or connections remain |
| T4 | Revoke old credential | All new requests use new credential |
| T5 | Monitor post-revocation and close rotation | Zero authentication errors arise |

This timeline is illustrative. Intervals between steps must be sized based on rollout duration, token lifetimes, connection pool lifetimes, and background job schedules. Never substitute a fixed sleep timer for actual consumer verification.

## 6. Secret Types with Different Rotation Mechanics

### Database Passwords and Service Credentials

If the database supports multiple users or credentials, create a new user with least privilege, update consumers, and revoke the old user after verification. If only a single user exists, check whether dual passwords, secondary credentials, or integrated identity management are supported. Connection pools must be recreated so new connections authenticate with the new credential; existing connections may stay open until closed or timed out.

### API Tokens

An API provider may allow multiple simultaneously active tokens. Create a new token with restricted scope and audience, update consumers, monitor requests by token identity, and then revoke the old token. If tokens have short TTLs and automatic issuance, use proactive renewal before expiration rather than scheduled manual rotation. Still handle renewal failures so the application is not stranded without a valid token.

### TLS Certificates and CAs

Server certificate rotation generally requires clients to trust the new certificate before the server switches to it. When rotating a CA, distribute a trust bundle containing both old and new CAs, update clients to trust both, swap the server certificate, verify connections, and only then remove the old CA. Switching certificates before clients trust the new CA breaks TLS connections. Monitor expiration dates, SAN/hostnames, chains, algorithms, and process certificate-reload capability.

### Data Encryption Keys

Encryption key rotation must separate the key used to encrypt new data from keys needed to decrypt existing data. A common strategy is generating a new key for encrypting new records while keeping older keys in decrypt-only mode as older data is re-encrypted or rewritten over time. With envelope encryption, a new key-encryption-key can re-wrap data-encryption-keys without decrypting and re-encrypting large datasets, depending on design. Never delete an old key before all required data, backups, and replicas can be decrypted by retained keys.

## 7. Handling Failures and Rollbacks During Rotation

Rotation can fail at multiple stages. Response depends on when the failure is detected:

| Failure Stage | Symptom | Remediation |
|---|---|---|
| Generating new secret | Provider rejects or grants insufficient permissions | Keep old credential, fix permissions, or re-request |
| Activating new credential | Cannot authenticate or insufficient privileges | Do not migrate consumers; check scope, endpoint, and policy |
| Distributing secret | Consumers fail to receive new version | Halt rollout of next cohort, inspect secret manager and read permissions |
| Reload or restart | Readiness failure, connection error, or invalid config | Keep healthy old consumers; fix config or roll back version |
| Traffic shift | Error rate or latency spikes | Halt rollout, reduce or shift traffic back to stable cohort |
| Post-revocation | Undiscovered consumer still uses old credential | Restore auth via emergency procedure, update missed consumer, and re-run controlled rotation |

During the overlap window, rolling back usually means halting migration and continuing with the old credential for unmigrated consumers—provided the old credential remains secure and unrevoked. If the new secret is suspected of compromise, revoke the new secret and generate another. If the old secret was compromised, never re-enable it just to roll back; instead fix consumers or roll forward to a version compatible with another safe credential.

Once the old credential has been revoked, rolling back is no longer as simple as redeploying an old application version, because the old version may only know the old secret. Ensure old versions can receive the new secret or retain a tested compatible release. Otherwise, prioritize fixing forward or rolling out a version compatible with the active credential.

Incident procedures must specify who is authorized to revoke, who can issue new credentials, how to contact service owners, and how to verify every consumer migrated. Never send secret values over tickets or chat while coordinating incident response.

## 8. Observability and Verification Evidence

Rotation must be observed like any production change. Useful signals include:

- Request or connection counts broken down by credential ID/version, excluding secret values.
- Authentication success and failure rates by consumer, version, and environment.
- Open connections still using the old identity.
- Secret reload errors, secret manager read errors, or token refresh failures.
- Issuance and revocation timestamps alongside per-consumer status.
- Audit events from both the secret manager and the target resource.

Avoid logging secrets, tokens, private keys, Authorization headers, or full connection strings. To correlate events, use non-sensitive identifiers such as secret version ID, key ID, or service account name. Logs should answer who accessed what, which consumers migrated, when the old credential was revoked, and what happened.

A rotation should be marked complete only with evidence covering every consumer in scope—including workers, infrequent jobs, standby systems, and operational tools. If a consumer cannot be verified, document the exception and assign an owner to resolve it; never treat absence of errors as proof a consumer stopped using the old credential.

## 9. Rotation Planning and Execution Checklist

**Before starting:**

- [ ] Identify secret type, target resource, owner, and rotation rationale.
- [ ] Inventory all applications, replicas, workers, jobs, and tools using the secret.
- [ ] Check whether the target resource supports multiple credentials or trust overlap.
- [ ] Determine how consumers receive the new secret: reload, restart, rollout, or token refresh.
- [ ] Size the overlap window based on TTLs, connection lifetimes, and job schedules.
- [ ] Prepare rollback procedures, emergency permissions, and accountable owners.
- [ ] Confirm logs and metrics do not leak secret values.

**During transition:**

- [ ] Create the new secret with least-privilege permissions.
- [ ] Activate the new secret on the target resource.
- [ ] Store the new version in the secret manager and verify distribution permissions.
- [ ] Migrate consumers in cohorts, monitoring readiness and authentication errors.
- [ ] Recreate connection pools or refresh tokens as required.
- [ ] Verify workers, scheduled jobs, secondary environments, and operational tools.
- [ ] Halt rollout if any consumer is incompatible or error metrics exceed thresholds.

**Before revoking the old secret:**

- [ ] No legitimate consumers depend on the old secret.
- [ ] No connections, tokens, or active sessions require the old secret.
- [ ] The observation window covers infrequent tasks, or they have been verified separately.
- [ ] Active application versions can continue running with the current secret.
- [ ] Contingency plans exist if a missed consumer surfaces.

**After revocation:**

- [ ] Verify connectivity and critical business flows remain healthy.
- [ ] Monitor authentication errors and target resource audit logs.
- [ ] Purge temporary copies of the old secret per policy.
- [ ] Record new version, transition time, revocation time, and executor.
- [ ] Update inventories, rotation schedules, and recovery runbooks.

## 10. Design Principles for Non-Disruptive Rotation

Applications should be designed so secrets can change without modifying source code. Secrets are referenced via a secret manager or controlled distribution mechanism; applications should support safe reloading or clean rollout processes that spawn fresh instances. Clients should manage connection pools, token refreshes, and session lifetimes explicitly.

Target resources should support at least one transition mechanism: multiple simultaneous credentials, secondary keys, multi-CA trust bundles, or an intermediary layer enabling cutover. For systems lacking overlap support, recognize that constraint at design time and plan coordinated cutovers or maintenance windows.

Rotation workflows require explicit states, overlap deadlines, revocation criteria, and completion evidence. Every secret needs an owner, review cadence, TTL policy, and compromise response plan. Automation can generate secrets, update references, roll out consumers, and collect signals; revocation should still depend on clear verification gates. If any consumer remains unverified, hold the rotation in transition and resolve the exception before closing.

When multiple versions run simultaneously, new secrets must be rolled out in alignment with each consumer's compatibility. Keeping both old and new credentials valid across a controlled overlap window, migrating and verifying every consumer, and revoking the old value only afterward forms the foundation of safe, zero-downtime secret rotation.
