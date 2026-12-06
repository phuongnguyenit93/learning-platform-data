# Rotating Secrets and Verifying Applications Have Adopted New Values

## 1. Rotation Completes Only When Consumers Actively Use the New Credential

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, an **Internal Developer Platform (IDP)** is an internal product enabling developers to self-create services, provision resources, and deploy along standardized paths (*golden paths*). The **service catalog** supplies metadata/ownership; **software templates** standardize configuration; the **self-service API** orchestrates provisioning, secret bindings, and policy-driven rotation. A service may receive database passwords, API tokens, cloud credentials, signing keys, or certificates via secret managers and workload identities. These values follow a lifecycle: created, delivered to consumers, used, renewed, rotated, and revoked.

**Secret rotation** is the process of replacing a credential or key version with a new version, updating every dependent consumer, and retiring the old version from use per policy. The goal is not merely generating a new value inside the secret manager. The goal is ensuring **running applications, every replica, and related jobs all use the new value**, after which the old version can be safely revoked.

Consider **orders-api** connecting to staging PostgreSQL with a secret-manager password. If the app reads its password once at startup, running Pods keep holding the old password in memory and connection pools. If a controller immediately revokes the old password, new connections fail even though the secret manager shows the new version.

That is why you must separate:

- **Secret version created:** new value has been generated.
- **Secret version published:** new version is readable by authorized consumers.
- **Consumer updated:** process/configuration received the new version.
- **Consumer verified:** evidence confirms the app authenticates with the new version.
- **Old version retired/revoked:** old version is no longer used or accepted.

Only after the final step across all in-scope consumers can a routine rotation close. In a compromise incident, order changes because urgent revocation takes priority; impact is accepted and recovery planned.

### Learning Objectives

After this lesson, learners can:

1. Distinguish rotation, renewal, reissuance, version updates, and revocation.
2. Build a consumer inventory before changing passwords, tokens, keys, or certificates.
3. Design dual-version overlap, dynamic leases, and staged rollout strategies.
4. Update applications, connection pools, sidecars, jobs, and replicas in a controlled manner.
5. Verify consumers actually use the new version via meaningful evidence.
6. Design state machines, idempotency, retries, reconciliation, and rollbacks.
7. Handle failed rotations, provider outages, un-reloaded consumers, and compromise incidents.
8. Measure rotation completion rates, transition times, consumer coverage, and credential debt.

## 2. Distinguishing Rotation, Renewal, Reissue, and Revoke

Providers, secret managers, and operations teams use these terms inconsistently. An IDP should define them clearly in APIs, catalogs, and audits so actions are never conflated.

| Term | Meaning | Example |
| --- | --- | --- |
| **Rotation** | Replace credential/key with a new value or version, switch consumers, retire old version | Old DB password → new password |
| **Renewal** | Extend validity of a credential/certificate via issuer; may keep or swap keys per policy | Certificate reissued before `NotAfter` |
| **Reissue** | Re-mint credential/certificate, typically to fix profile, SAN, owner, or issuer | Reissue certificate with corrected SAN |
| **Version update** | Create a new version in the secret store | Secret manager now holds version 12 |
| **Revocation** | Invalidate old credential/version prior to natural expiry | Revoke API token or certificate |
| **Lease renewal** | Extend lifetime of a currently leased dynamic credential | Database lease extended |
| **Credential replacement** | Switch to a different mechanism or identity | Migrate static cloud key to workload identity |

Creating a new version is not a complete rotation. Certificate renewal may keep the same private key. Token refresh may issue a new access token while keeping the old refresh token. Dynamic lease renewal extends the current credential rather than necessarily changing the secret value.

### 2.1. Rotation by Goal

- **Routine rotation:** scheduled or policy-triggered replacement to cap credential age.
- **Event-driven rotation:** triggered when owner, permissions, environment, or dependencies change.
- **Compromise rotation:** urgent replacement due to suspected credential/key leak.
- **Migration rotation:** moving from static credentials to identity federation or dynamic credentials.
- **Algorithm/key rotation:** changing algorithms, key sizes, or keypairs due to crypto policy.

Each type differs in overlap and sequence. Routine rotation prioritizes zero disruption. Compromise rotation prioritizes blocking old-credential use, even with controlled disruption.

### 2.2. Separating Version from Credential Identity

A secret can have logical alias `orders-db-writer`, version `v12`, and provider-side database user `orders_app_v2`. These identifiers differ:

- Alias identifies purpose/binding.
- Version identifies the secret value revision in the store.
- Database principal identifies the database-level identity.
- Consumer state tracks which process currently uses which version.

Never rely on version numbers alone as proof the database received the new password. The secret store can increment its version while the database password remained unchanged or consumers still hold cached values.

## 3. Why Rotate and Risks of Doing It Wrong

Credentials can linger longer than intended in memory, files, CI variables, caches, or external systems. Rotation bounds how long a copied value remains usable while enabling updates to permissions or algorithms.

### 3.1. Reasons for Rotation

- Cap active lifespan of passwords/tokens/keys.
- Satisfy policies, compliance, or issuer/provider rules.
- Replace credentials after user/staff/vendor changes.
- Narrow permissions and replace overly broad credentials.
- Respond to suspected secret exposure or workload compromise.
- Transition to identity-based authentication or dynamic credentials.
- Upgrade keys/algorithms per cryptographic policy.
- Ensure services do not depend on long-lived bootstrap credentials.

### 3.2. Risks of Rotating Without Checking Consumers

| Mistake | Consequence |
| --- | --- |
| Revoking old immediately after writing new version | Un-reloaded replicas lose connectivity |
| Checking only that secret manager has new version | Applications may still run on stale caches |
| Checking only one Pod | Other replicas/regions may still hold old credentials |
| Ignoring connection pools | Processes keep old sessions or fail opening new connections |
| Non-idempotent retries | Creates multiple credentials; unclear which version is active |
| Missing consumer owners | Consumers get forgotten until old version is revoked |
| Rolling back by restoring old secret | May reactivate a compromised credential |
| Rotation controller over-privileged | Single bug/compromise impacts many services |
| Not persisting operation state | Timeouts leave `unknown` state; repeated calls cause outages |

### 3.3. Defining Outcomes Before Executing

Before every rotation, establish:

1. Which credential is changing and what is the old version?
2. Does the provider support two simultaneous credentials?
3. Which consumers must migrate, including batch jobs and external integrations?
4. Can consumers hot-reload, or do they need restarts or redeployments?
5. What evidence proves consumers use the new version?
6. When is it safe to retire/revoke the old version?
7. If cutover stalls, what is the rollback or emergency revocation plan?

If these questions cannot be answered, do not automate production rotation yet.

## 4. Credential Classification and Cutover Strategies

Not every credential type supports overlap. Rotation strategies must match the authentication semantics at the consumer's target.

| Type | Common Strategy | What to Verify |
| --- | --- | --- |
| Database password | Dual users/credentials if DB supports; ordered password change | New connections, pools, transactions, and replicas |
| API key/token | Dual keys active during overlap window | Which consumer uses which key; provider usage telemetry |
| OAuth client secret | Add secondary secret/credential if provider supports | Token issuance and client instances |
| Cloud access key | Create new key, update workloads, disable old key post-verification | All jobs/regions and IAM usage |
| SSH key | Add new public key to authorized set, migrate clients, drop old key | Batch, automation, bastion, external systems |
| TLS/mTLS certificate | Issue new cert/key, distribute, reload, verify handshake | SAN, trust, all replicas/peers, sessions |
| Signing key | New key version; verifiers trust updated public key set first | Token/artifact lifetime, key ID, verifier rollout |
| Encryption key | Re-encrypt or envelope-key rotation per design | Ciphertext inventory, data migration, decrypt capability |
| Dynamic lease | Renew or mint new lease, switch consumers, revoke old lease | Lease ID, expiry, consumer disconnects |

### 4.1. Providers Supporting Dual Credentials

When a provider permits two active credentials simultaneously, create an **overlap window** to update consumers. Bound overlap duration and scope. Two simultaneous credentials double the active values open to abuse, so never leave overlap open indefinitely.

### 4.2. Providers Allowing Only One Active Password

Some systems allow a single password per database user or account. Changing it invalidates the old value at the provider immediately. Options include:

- Create a second database user with equivalent least-privilege roles.
- Use provider/database native credential rotation supporting atomic switching.
- Use a proxy/credential broker managing the transition.
- Schedule a maintenance window if zero-overlap switching is unavoidable.

Never assume every provider supports dual passwords. Verify semantics and test in staging.

### 4.3. Static Credentials vs. Dynamic Credentials

Static credentials can live long-term, requiring rotation and consumer inventories. Dynamic credentials are issued with leases, scopes, and TTLs—shrinking lifespans while increasing dependence on secret brokers, renewals, and lease expiry handling. Both require consumer verification.

## 5. Mapping Consumers Before Rotation

A secret binding often serves more processes than the catalog shows. Before changing values, build a **consumer graph** and assign owners.

### 5.1. Frequently Forgotten Consumers

- Deployments/StatefulSets/DaemonSets and all replicas.
- Workers, cron jobs, scheduled tasks, and batch pipelines.
- CI/CD deploy jobs, release automation, and migration jobs.
- Sidecars, init containers, agents, and service mesh proxies.
- Serverless functions and autoscaling instances.
- Data integrations, ETL, webhook consumers, and partner connectors.
- Developer local tooling if authorized to use that credential.
- Disaster recovery regions, standby clusters, and warm pools.
- Legacy processes running unmanaged outside current deployments.

### 5.2. Consumer Inventory

| Field | Purpose |
| --- | --- |
| Secret/binding alias | Identifies logical credential |
| Consumer ID | Deployment, job, function, or external client |
| Service/environment | Separates ownership and environments |
| Owner | Accountable person/team |
| Delivery mode | File mount, SDK, env injection, CSI, sidecar, federation |
| Refresh behavior | Poll, watch, TTL, restart, manual |
| Verification method | Version report, auth telemetry, connection test |
| Criticality | Impact if consumer fails to cut over |
| Last seen | Most recent active evidence |
| Status | `discovered`, `active`, `stale`, `unknown`, `retired` |

Never store credential values in inventory. Use references, consumer identities, and authorized metadata.

### 5.3. Discovering Consumers Across Multiple Sources

An IDP can correlate:

- Catalog service-to-resource bindings.
- Secret manager access audits.
- Workload identity/token issuance logs.
- Deployment manifests and runtime metadata.
- CI/CD workflow definitions.
- KMS/HSM usage audits.
- Database/API provider authentication telemetry.
- Service mesh identity/connection records.
- Owner declarations in templates and the service catalog.

Every source has blind spots. Access audits miss rarely running consumers; manifests miss out-of-cluster jobs; provider usage may not map cleanly to service owners. Cross-check sources and note confidence levels.

### 5.4. Unknown Consumers Must Be Addressed

If it is unclear whether a consumer still uses a credential:

- Mark it `unknown` or `needs_review`.
- Trace owner and most recent usage source.
- Assess criticality and schedule (e.g., weekly batch job).
- Include in pilot/verification planning.
- Never mark rotation `completed` merely because a consumer did not appear in one scan.

On credential compromise, you may have to revoke before locating every consumer; assign an incident owner and handle resulting impact according to risk.

## 6. Dual-Version Overlap and Controlled Cutover

Where providers permit multiple active credentials, the common strategy creates the new version first, updates consumers, verifies, and then revokes the old version. This is **overlap rotation**.

### 6.1. Two Versions Do Not Mean Unlimited Dual Authority

During cutover, the secret store may track:

~~~yaml
binding: orders-db-writer
versions:
  - id: v11
    state: active_for_existing_consumers
    created_at: "2026-10-01T08:00:00Z"
  - id: v12
    state: staged
    created_at: "2026-11-01T08:00:00Z"
rotation:
  operation_id: rot-orders-2026-11
  phase: consumer_rollout
  old_version: v11
  new_version: v12
  overlap_deadline: "2026-11-01T12:00:00Z"
~~~

Illustrative metadata example, not a secret value. Both versions require clear states and deadlines. Never leave old versions active indefinitely simply because nobody cleaned up.

### 6.2. Distinguishing Staged, Current, and Retiring

- **Staged:** new value created, not yet broadly distributed to consumers.
- **Current:** version selected by policy for new reads.
- **Retiring:** old version no longer issued to new consumers yet still valid during overlap.
- **Revoked:** provider no longer accepts the old version.
- **Destroyed/deleted:** key material erased per system capability and retention policy.

Some secret managers track only `current` and `previous`, lacking a `retiring` state. The IDP can track rotation states separately, yet must never assume IDP metadata makes the provider revoke credentials automatically.

### 6.3. Cutover Sequence

~~~mermaid
flowchart TD
    A[Inventory consumers] --> B[Create new credential]
    B --> C[Store new version as staged]
    C --> D[Validate new credential independently]
    D --> E[Publish/select new version]
    E --> F[Roll out to consumer cohort]
    F --> G[Reload or reconnect]
    G --> H[Verify new version at runtime]
    H --> I{All required consumers verified?}
    I -- No --> J[Retry / remediate / extend bounded overlap]
    J --> F
    I -- Yes --> K[Stop issuing old version]
    K --> L[Revoke old credential]
    L --> M[Confirm old credential rejected]
    M --> N[Close rotation and update inventory]
~~~

This is the routine flow. On compromise, skip or sharply compress overlap, with an incident owner assessing consumer impact and recovery.

### 6.4. Overlap Deadlines and Exceptions

Every rotation requires:

- An overlap expiration deadline.
- An owner for each un-migrated consumer.
- Escalation triggers as the deadline nears.
- Criteria allowing overlap extension.
- Designated approvers for exceptions.
- Evidence explaining why revocation was delayed.

Never auto-extend overlap endlessly because one consumer is unresponsive. A stale consumer may represent technical debt or an abandoned account.

## 7. State Machine for Rotation

Rotation is a multi-step workflow that can span hours and fail mid-flight. An explicit state machine prevents mistaking timeouts for success, executing duplicate actions, and losing track after outages.

### 7.1. Suggested States

~~~mermaid
stateDiagram-v2
    [*] --> requested
    requested --> inventory_checked
    inventory_checked --> approved
    inventory_checked --> blocked
    approved --> new_credential_created
    new_credential_created --> staged
    staged --> provider_validated
    provider_validated --> rollout_started
    rollout_started --> consumers_verifying
    consumers_verifying --> partial
    partial --> consumers_verifying: retry / remediate
    consumers_verifying --> all_verified
    all_verified --> old_credential_disabled
    old_credential_disabled --> old_credential_rejected
    old_credential_rejected --> completed
    staged --> failed
    rollout_started --> failed
    consumers_verifying --> blocked
    old_credential_disabled --> recovery_required
    recovery_required --> consumers_verifying
    blocked --> [*]
    failed --> [*]
    completed --> [*]
~~~

Production state machines may add `unknown`, `reconciling`, `cancel_requested`, `expired`, `manual_review`, or `emergency`. Never advance states solely on an HTTP 200 response; each transition requires verified conditions and evidence.

### 7.2. State Transition Conditions

| Transition | Minimum Condition |
| --- | --- |
| `requested` → `inventory_checked` | Consumer inventory built; owners/criticality clear |
| `inventory_checked` → `approved` | Policy and approval fit credential type |
| `approved` → `new_credential_created` | Provider confirms operation and version/reference |
| `staged` → `provider_validated` | New credential authenticates via matching test principal/consumer |
| `rollout_started` → `consumers_verifying` | Consumer list, rollout plan, and deadline exist |
| `consumers_verifying` → `all_verified` | All required consumers show new-version evidence |
| `all_verified` → `old_credential_disabled` | No valid consumers still depend on old version |
| `old_credential_disabled` → `old_credential_rejected` | Test/telemetry proves old credential is rejected |
| `old_credential_rejected` → `completed` | Inventory, audit, and status synchronized |

### 7.3. Partial States Must Be Visible

If 8 of 10 consumers transitioned, rotation is **partial**, not `completed`. The catalog must display:

- Total in-scope consumers.
- Count verified.
- Count pending/failed/unknown.
- Owners of remaining consumers.
- Overlap deadline.
- Next actions and correlation ID.

Never print secret values or raw provider responses to explain rotation status.

## 8. Orchestration, Idempotency, and Reconciliation

A rotation can time out after the provider creates a credential yet before the workflow receives the response. Blind retries can mint extra credentials or disable the wrong version.

### 8.1. Operation IDs and Idempotency Keys

Every rotation needs:

- A stable rotation operation ID.
- Idempotency keys per provider call where supported.
- Binding ID and old/new version references.
- State version or optimistic concurrency token.
- Correlation ID spanning all components.

Never use secret values as idempotency keys or correlation IDs.

### 8.2. Timeout Does Not Mean Failure

When a credential-creation request times out:

1. Mark state `unknown` or `reconciling`.
2. Query the provider using the operation ID / idempotency key if available.
3. Inspect provider-side inventory and binding state.
4. Determine whether the credential was actually created.
5. Resume from actual state without creating duplicates if it already succeeded.

Never treat a timeout as permission to blindly repeat every operation.

### 8.3. Orchestration Pseudocode

~~~typescript
async function rotateBinding(bindingId: string, operationId: string) {
  const state = await loadRotationState(operationId);
  if (state.phase === "completed") return state;

  const providerState = await reconcileProviderOperation(operationId);
  if (providerState.newVersion) {
    await recordNewVersion(operationId, providerState.newVersion.ref);
  } else if (state.phase === "approved") {
    const created = await createCredential({
      bindingId,
      idempotencyKey: operationId
    });
    await recordNewVersion(operationId, created.versionRef);
  }

  return await continueRotation(operationId);
}
~~~

This is pseudocode. Real provider calls need concrete idempotency or reconciliation; this omits credential values and must never write plaintext into workflow state.

### 8.4. Concurrency and Overlapping Rotations

Two controllers may request rotation on the same binding simultaneously due to schedules, manual triggers, or incidents. Enforce:

- Distributed locks or compare-and-swap on binding state.
- At most one active operation per binding/purpose, unless explicitly permitted by policy.
- Versioned state transitions.
- Rejecting or queuing duplicate requests.
- Preventing an older operation from retiring a version adopted by a newer operation.
- Auditing who or what automation started the operation.

Locks with TTLs must handle lease expiry and fencing tokens; a lock name alone cannot stop a stalled worker from writing stale state after its lock expires.

## 9. Validating New Credentials Before Broad Rollout

Never distribute a new value to every consumer before confirming the provider accepted it and its profile/permissions are accurate.

### 9.1. Independent Validation Steps

Depending on credential type:

- Database: open a test connection using the new identity/role; check database/schema and required privileges.
- API token: call a health endpoint or a tightly scoped read-only operation.
- Cloud identity/key: execute a safe, scoped read-only API call.
- SSH key: verify public key installation on the proper test account/host.
- TLS certificate: verify chain, SAN, validity, EKU, and test handshake.
- Signing key: sign a test payload and verify with the new public key version.
- Encryption key: test decrypting an approved fixture/test ciphertext.

Avoid mutating production operations when testing credentials if a read-only test endpoint works.

### 9.2. Checking New-Version Permissions

The new credential must match the intended scope:

- No broader than the old version unless an authorized permission change occurred.
- Never inadvertently inheriting admin privileges from template/provider defaults.
- Has an owner and expiry/lease where supported.
- Bound to the right environment and workload identity.
- Audited upon use.

Rotation must not silently escalate privileges. If permissions must change, separate that into a reviewed policy change or approved decision.

### 9.3. Never Log Values During Validation

A connectivity check needs only:

~~~json
{
  "operation_id": "rot-orders-2026-11",
  "credential_version_ref": "v12",
  "validation": "passed",
  "test_type": "database_read_only",
  "reason_code": null,
  "correlation_id": "trace-rot-12"
}
~~~

Illustrative metadata. Never print passwords, Authorization headers, or connection strings to prove tests ran.

## 10. Updating Applications to Adopt the New Version

The secret manager can publish a new version, yet applications need a **refresh** mechanism. Delivery modes behave differently; controllers must never assume writing a file or updating an environment source means running processes switched.

### 10.1. Distribution Mechanisms

| Delivery Mode | How Consumers Receive Changes | What to Verify |
| --- | --- | --- |
| Direct SDK/API | Poll/watch or re-read before opening connections | Caches, TTLs, refresh errors, atomic swaps |
| Environment variable | Usually read only at process start | Requires restart/redeploy or custom handling |
| File/volume mount | Runtime/agent updates file or symlink | Does app watch/reopen files? Are updates atomic? |
| CSI/secret sync | Driver/controller updates mounted contents | Refresh interval, propagation lag, app reload |
| Sidecar/agent | Agent gets new version and notifies/writes for app | Local socket/file permissions, health, acknowledgements |
| Dynamic lease | App renews or acquires fresh lease | Lease expiry, credential replacement, disconnects |
| Service mesh | Proxy/agent updates identity/certificate | Proxy reload, trust bundle, connection draining |

### 10.2. Environment Variables Do Not Mutate Inside Running Processes

If a container starts with `DB_PASSWORD`, the running process's environment usually does not change simply because the secret manager updated. A newly launched Pod gets the new value while existing Pods retain the old one.

Therefore:

- Use controlled rolling restarts/rollouts if apps read env vars only at startup.
- Wait for readiness and health checks before terminating old replicas.
- Avoid restarting the entire service simultaneously unless necessary.
- Never print environment variables to prove versions changed.
- Record version references or generation metadata separately for observability.

### 10.3. File Mounts and Atomic Reloads

With file-based secret delivery, an application can:

1. Watch the directory or listen for an agent signal.
2. Read the new file into a private buffer.
3. Validate format, version, and usability.
4. Build new client/connection configuration.
5. Switch traffic to the new configuration.
6. Close old resources after completion or a grace period.

Never read partially written files. Agents should use atomic renames/symlink switches or documented snapshots. Applications must handle coalesced, duplicate, or dropped file-watch events; inspect actual version metadata after reading.

### 10.4. Refreshing via SDK

An SDK may provide callbacks or a refresh loop. Ensure:

- Refresh before credential expiry.
- Single-flight coordination so threads do not stampede for new versions.
- Backoff on secret manager failures.
- Never overwrite a valid current credential with an error or empty response.
- Validate structure and permissions of the new version before swapping.
- Protect caches from process dumps/logs.
- Track `last_successful_refresh` and version reference.

On refresh failure, behavior depends on credential type and threat model. Continuing with the current version during a grace period may suit routine outages, yet never continue using a version revoked in a compromise incident.

## 11. Connection Pools and Open Sessions

A frequent bug occurs when apps report loading the new secret yet existing connections still authenticate with the old credential or pools fail to refresh.

### 11.1. Credentials Are Checked at Connection Establishment

For database passwords, connection pools authenticate when opening connections. Changing the database password does not necessarily drop already-open sessions. However, new connections opened by the pool will fail if the pool still caches the old password.

Rotation planning must check:

- Are credentials read at process start or per new connection?
- Can the pool spin up a parallel pool?
- What are connection idle and max lifetimes?
- Are long-running transactions or jobs active?
- Can the old pool drain without dropping requests?
- Does the database driver cache auth tokens/credentials?

### 11.2. Blue-Green Connection Pools

One pattern:

1. Keep the old pool serving active traffic.
2. Read the new credential version.
3. Create a new pool and open test connections.
4. Verify required read/write permissions.
5. Route new requests to the new pool.
6. Drain the old pool as transactions finish.
7. Close old connections and report consumer verified.

If the application cannot run two pools, schedule a rolling restart or maintenance window. Never assume updating the secret store automatically updates pool credentials.

### 11.3. Distinguishing Old Sessions from Fresh Authentication

A successful query over an existing connection does not prove the new credential works. To verify:

- Open a **fresh connection** after updating.
- Check which principal/role the database authenticated.
- Run a safe read-only operation or probe.
- Record the loaded version/reference.
- Confirm the old pool drained if eliminating old sessions is required.

Provider audits can identify which principal authenticated, which you cross-check against operation/consumer identity. Never put passwords in queries or logs.

## 12. Rotating Database Credentials

Database credentials tie into users, roles, connection pools, migration jobs, and batch processes. Strategy depends on database engine, multi-login support, replication, and role design.

### 12.1. Two Database Users Sharing a Group Role

When the database supports it, create two separate logins granted identical privileges via a group role:

~~~sql
-- Conceptual PostgreSQL example; passwords are managed separately via secret manager.
CREATE ROLE orders_app_role NOLOGIN;
GRANT CONNECT ON DATABASE orders TO orders_app_role;
GRANT USAGE ON SCHEMA app TO orders_app_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA app TO orders_app_role;

CREATE ROLE orders_app_v2 LOGIN;
GRANT orders_app_role TO orders_app_v2;
~~~

This least-privilege example must be adapted to actual application needs, default privileges, sequences, functions, and schemas. Never embed passwords in repository SQL scripts. The secret manager issues credentials for the new login; once every consumer switches, disable the old login.

### 12.2. Database Rotation Sequence

1. Identify database, old user, roles, all consumers, and pools.
2. Confirm database supports dual logins/credentials.
3. Create new user/credential with equivalent least-privilege grants.
4. Store new secret version and validate with test connection.
5. Update consumers by cohort.
6. Open new connections using the new login and verify required permissions.
7. Drain old connections and verify all batch/cron jobs.
8. Disable/revoke the old login.
9. Verify authentication with the old credential fails.
10. Update catalog, audits, and inventory.

### 12.3. Avoid Over-Granting When Creating the New User

Copying roles directly from an old user can carry over stale permissions no longer needed. Use approved group roles or policy templates for exact scope. If rotation coincides with new permissions, separate that into a reviewed change for clean auditing.

### 12.4. When Only One Database User Is Possible

If the database or managed service disallows dual logins:

- Check provider native rotation/overlap features.
- Determine whether password changes affect only new connections or existing sessions too.
- Prepare pool refresh/reconnect logic.
- Pick a maintenance window if seamless cutover is unsupported.
- Execute the change and update consumers in a tested sequence.
- Plan recovery matching database semantics; never assume the old password can be restored.

## 13. Rotating API Keys, OAuth Client Secrets, and Cloud Access Keys

These credentials often provide provider-side key IDs or audit telemetry, making consumer transition easier to prove.

### 13.1. Dual-Active API Keys

Where the provider supports two keys:

1. Create a new key with equal or narrower scope.
2. Store the new key in the secret manager.
3. Update consumers by cohort.
4. Watch provider usage/audits for the new key ID.
5. Confirm all clients use the new key over an appropriate window.
6. Disable the old key.
7. Confirm requests using the old key are rejected.

Never log raw API keys to tell them apart; use non-authenticating key IDs/references.

### 13.2. OAuth Client Secrets

Providers may support multiple client secrets or require minting a new client credential. Distinguish:

- The client secret used to request access tokens.
- Already-issued access tokens still within validity.
- Refresh tokens/sessions capable of minting new access tokens.
- Consumer instances caching client secrets or tokens.

Swapping a client secret does not automatically expire existing access tokens. On compromise, evaluate revoking grants/sessions/tokens per issuer semantics. Verify fresh tokens are minted by the new client credential and actively accepted for consumer calls.

### 13.3. Cloud Access Keys

When rotating static access keys:

- Mint a new key for a properly scoped principal.
- Update all CI jobs, functions, VMs, clusters, and DR regions.
- Watch provider audits by access key ID/principal.
- Disable the old key once legitimate usage drops to zero.
- Verify the old key fails and no workload loops retrying it.

Where feasible, use rotation as an opportunity to migrate onto workload identity federation and retire long-lived static keys.

### 13.4. SSH Keys

SSH rotation typically overlaps public keys:

1. Generate a new keypair where the private key stays protected.
2. Add the new public key to `authorized_keys` on target accounts/hosts.
3. Update clients, automation, bastions, and scheduled jobs.
4. Verify logins succeed with the new key from authorized consumers.
5. Remove the old public key.
6. Verify the old key is rejected.

Never send private keys over chat or tickets to "help install them." If a private key leaked, drop the old public key immediately per incident policy and deploy a new keypair.

## 14. Rotating Signing Keys and Encryption Keys

Keys used for signing or encryption follow different lifecycles than passwords. Manage producers, verifiers, ciphertexts, and historical data signed/encrypted by older versions.

### 14.1. Signing Keys: Verifiers Must Trust the New Key First

When rotating a signing key:

1. Create a new key version inside KMS/HSM or a protected boundary.
2. Publish the new public key/JWK to verifiers.
3. Verify all verifiers loaded the updated public key set.
4. Switch producers to sign using the new key ID.
5. Observe new tokens/artifacts carrying the new key ID.
6. Wait for older tokens/artifacts to expire or handle per policy.
7. Remove the old public key from trust sets once valid dependencies end.

Never delete the old public key the instant producers switch if verifiers still validate valid tokens signed earlier. If the old private signing key was compromised, evaluate previously signed tokens/artifacts and revoke/reject early if needed.

### 14.2. Encryption Keys: Rewrap vs. Re-Encrypt

With envelope encryption, data keys encrypt payloads while key-encryption keys (KEKs) wrap data keys. Rotating a KEK may require only **rewrapping** data keys if supported, avoiding decrypting and re-encrypting every payload.

| Action | What Changes | Evidence |
| --- | --- | --- |
| KEK rotation + rewrap | Data keys re-wrapped under new KEK | Wrapped-key version metadata and decrypt test |
| Data key rotation | Data re-encrypted under new data key | Migration coverage and decrypt/read checks |
| Algorithm migration | Encryption format/algorithm updated | Consumer compatibility and migrated data checks |

Never destroy old keys until all ciphertexts/wrapped keys needing reads are migrated or governed by a clear archive/restore plan. For long-lived data, ciphertext and key-version inventories are mandatory.

### 14.3. Dual Control for Signing/Encryption Keys

Key creation, policy edits, exports, signing, decryption, and destruction should enforce risk-tiered permissions. Automated rotation does not mean one controller should rotate every key across every environment.

## 15. Dynamic Secrets and Lease Rotation

Dynamic credentials are minted on demand with lease IDs, TTLs, owners, and policies. Rotating or replacing leases also requires consumer updates and verification.

### 15.1. Lease Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> requested
    requested --> issued
    issued --> delivered
    delivered --> active
    active --> renewal_due
    renewal_due --> renewed
    renewed --> active
    active --> replacement_requested
    replacement_requested --> new_lease_active
    new_lease_active --> old_lease_revoked
    old_lease_revoked --> completed
    active --> expired
    active --> revoked
~~~

Lease renewal extends the existing credential, whereas replacement creates a fresh credential/lease. Know which behavior the provider implements.

### 15.2. Consumers Must Manage Lease Expiry

Applications must:

- Track lease expiry and renewal deadlines.
- Renew early enough to survive retries and provider outages.
- Stop renewing once owner/workload is revoked.
- Open new connections using replacement leases before old leases expire when overlapping.
- Close connections/sessions bound to old leases per semantics.
- Report status if renewals are denied or leases are revoked.

### 15.3. Never Keep Leases Longer Than Needed

Match TTLs to workloads, task durations, and renewal ability. Long batch jobs may need longer leases or renewal loops; short tasks never need credentials lasting all day. Yet avoid TTLs so brief that every workload collapses during a momentary control-plane blip.

### 15.4. Revoking When Workloads Terminate

When a job/Pod ends or an identity is disabled, controllers may revoke leases. Handle race conditions: a job might be finishing a transaction or cleanup. Policies must clarify when graceful shutdown is permitted versus immediate revocation on compromise.

## 16. Verifying Consumers Adopted the New Version

This is the decisive step of rotation. **The secret manager shows which version was stored or issued; consumer verification proves which processes loaded and use the new version.**

### 16.1. Four Tiers of Evidence

| Tier | Evidence | What It Proves | Limitation |
| --- | --- | --- | --- |
| 1. Published | Secret store holds new version | Version exists / is readable | Does not prove consumers read it |
| 2. Delivered | Agent/CSI/SDK reports transferring version | Delivery channel sent to target | Does not prove process loaded it |
| 3. Loaded | Process/agent confirms loaded generation/version | Runtime updated config | Does not prove live requests use it |
| 4. Used and verified | Consumer opens new connection/request and provider confirms new credential/principal | Live usage path transitioned | Needs telemetry/identity distinguishing old vs. new |

For critical rotations, require tier 4 for every mandatory consumer; tiers 2 and 3 are intermediate states.

### 16.2. Why a Simple ACK Is Insufficient

An agent may report mounting a new file while the app still holds old configs in memory. A process may reload config while connection pools keep old connections. A health check might pass via caches or pre-authenticated sessions.

Verify **at the exact point where credentials are used**:

- Open a new connection with the new credential.
- Execute a fresh API request with the new key/token.
- Sign a test payload with the new key version and verify with the matching public key.
- Complete a fresh TLS/mTLS handshake with the new certificate version.
- Observe provider audits or new key IDs/principals.

### 16.3. Consumer Verification Contract

A consumer can report:

~~~json
{
  "rotation_operation_id": "rot-orders-2026-11",
  "consumer_id": "orders-api-staging-pod-7",
  "binding_id": "sb-orders-db-staging",
  "loaded_version_ref": "v12",
  "last_successful_use": "2026-11-01T10:42:00Z",
  "verification_type": "new_database_connection",
  "verification_result": "passed",
  "correlation_id": "trace-rot-12"
}
~~~

Illustrative metadata. Consumer reports must be authenticated via workload identity; never trust arbitrary clients self-reporting new version adoption. Cross-verify with provider audits or key IDs whenever possible.

### 16.4. Never Send Secret-Value Fingerprints

Do not hash passwords/tokens and send digests to the control plane for verification. Hashes of low-entropy secrets can be brute-forced and still act as linked secret identifiers. Use non-authenticating version references, key IDs, principals, lease IDs, or provider-issued IDs.

### 16.5. Verification Freshness

A consumer using the new version yesterday may have restarted onto stale config today. Bind evidence to:

- Consumer instance identity/generation.
- Rotation operation/version.
- Timestamp.
- Verification type/result.
- Workload deployment revision or runtime generation where applicable.
- Provider-side evidence if available.

Evidence must be fresh enough to justify retiring the old version. For weekly batch jobs, schedule or trigger a controlled test run instead of inferring adoption from a few quiet minutes.

## 17. Verification by Credential Type

Each credential type demands proof aligned with how its provider authenticates.

### 17.1. Database Passwords

**Strong evidence:**

- Consumer opens a new connection after updating.
- Database audit/connection metadata shows the new principal if rotation used a new user.
- Read-only query or health check succeeds over the new connection.
- Old pool drained or unused.

If passwords change on the same database user, the provider may not report password version post-login. Combine runtime generation, fresh connection timestamps, and auth outcomes—never claim success solely from principal name.

### 17.2. API Keys

- Provider assigns distinct key IDs per key.
- Usage telemetry confirms the new key ID handles successful requests.
- Every in-scope consumer reports fresh requests/ACKs.
- Old key is disabled and test calls with it fail.

Never log raw keys in telemetry; non-authenticating key IDs are the right identifier.

### 17.3. OAuth Client Secrets and Access Tokens

- Consumer fetches a fresh access token after changing the client credential.
- Token issuer/audience/scope match.
- Resource servers accept requests using the new token.
- Client instances caching tokens/refresh tokens are accounted for.
- On compromise, revoke old grants/sessions/tokens per semantics.

An active access token does not mean the old client secret is still in use; distinguish token issuance time from client credential version.

### 17.4. Cloud Access Keys

- Workloads use the new access key ID/principal.
- Cloud audits record successful calls from the new identity.
- All regions, CI jobs, functions, and DR workloads switched.
- Old key is disabled and requests using it fail.

### 17.5. TLS/mTLS Certificates

- Endpoints serve the new certificate fingerprint/serial.
- SAN, issuer, EKU, and validity match.
- Clients pass handshakes and trust validation.
- All required replicas, ingresses, regions, and peers received updated trust/certs.
- Old certificates/keys stop being served per policy.

### 17.6. Signing Keys

- Producers sign test payloads with the new key ID/version.
- Verifiers accept signatures under the new public key.
- Fresh tokens/artifacts carry the new key ID.
- Verifiers keep honoring valid older tokens signed by the old key during the transition window.
- Post-deadline, the old key leaves the signing path; public verification keys stay or retire per retention.

### 17.7. Dynamic Leases

- Consumers hold new lease IDs with valid expirations.
- Consumers open fresh connections/requests under the new lease.
- Old leases revoke/expire per plan.
- No connections/sessions remain tied to old leases beyond grace windows.

## 18. Cohort Rollouts, Canaries, and Fleet-Wide Verification

Updating every consumer simultaneously is often unwise. Cohort rollouts catch defects early with bounded blast radius.

### 18.1. Choosing Cohorts

Slice by:

- Development → staging → production.
- Region/zone.
- Replica group or deployment.
- Consumer criticality.
- Delivery mode.
- Service owner/team.
- Batch/scheduled workload windows.

Never make your sole canary an instance configured differently from production; it must exercise the real consumption path.

### 18.2. Gates to Advance to the Next Cohort

- New credential validated.
- Canary loaded and actively uses new version.
- Health/readiness pass.
- Error rates, auth failures, and latency stay within bounds.
- No unexpected consumers affected.
- Owner/automation records outcomes.

If gates fail, pause rollout and hold `partial`/`blocked`. Never advance merely because a rotation schedule hit its deadline.

### 18.3. Fleet Verification

To close rotation, compile mandatory consumers and check each instance/job:

| Consumer | Owner | Loaded Version | Last Successful Use | State |
| --- | --- | --- | --- | --- |
| `orders-api` pod-1 | `orders-team` | `v12` | recent | `verified` |
| `orders-api` pod-2 | `orders-team` | `v12` | recent | `verified` |
| `orders-api` pod-3 | `orders-team` | `v11` | old | `pending` |
| `nightly-reconcile` | `finance-platform` | `unknown` | not run | `scheduled` |

Table uses dummy data. Infrequently running consumers need scheduled tests or controlled triggers. Never mark `verified` merely because a process shows no errors.

### 18.4. Autoscaling and Instance Churn

During rotation, autoscalers may launch new Pods/VMs or wake scaled-to-zero apps. Ensure:

- New instances default to fetching the `current` version.
- Old instances cannot continue fetching the old version after cutoff.
- Templates/manifests do not pin an old version unintentionally.
- Init containers/sidecars do not cache indefinitely.
- HPA/rollouts do not spawn untracked consumers outside inventory.
- Instance identities/generations are logged for reconciliation.

### 18.5. Batch and Infrequent Consumers

For weekly/monthly cron jobs, you cannot wait for a natural run if overlap windows are shorter. Options:

- Trigger a safe verification run.
- Update credential references before the next run.
- Verify via dry-run or tightly scoped test endpoints.
- Pause/revoke legacy jobs with owner consent.
- Place consumers under an explicit time-bounded exception.

Never treat "no observed usage" as proof of migration; the job may simply not have fired yet.

## 19. Retiring and Revoking Old Versions

Once all required consumers are verified, stop issuing the old version and revoke it at the provider. This is a distinct action requiring authorization and evidence.

### 19.1. Pre-Conditions Before Routine Revocation

- Consumer inventory has sufficient coverage and owners.
- Mandatory consumers verified using the new version.
- Batch/DR/external integrations accounted for.
- Provider usage shows zero old-credential calls over a proper window.
- Old version is no longer served to new consumers.
- Overlap deadlines and approvals satisfied.
- Recovery plan ready if revocation causes unexpected impact.

### 19.2. Revoking and Confirming Rejection

After revoking:

1. Provider confirms old credential is disabled/revoked.
2. An authorized safe test confirms the old credential no longer authenticates.
3. Consumer health and error rates stay clean.
4. Provider audits show zero continued use of the old credential.
5. Secret manager/IDP marks the old version `retired`/`revoked`.
6. Inventory and catalog synchronize.

Never test an old credential by printing it to terminals or logs. Tests must run safely inside approved boundaries.

### 19.3. Deletion Is Not the Only Step

Secret stores may retain old versions per retention, backup, or recovery rules. `Revoked` means the provider refuses the credential; `deleted`/`destroyed` is a separate storage decision. Never delete metadata/audits needed for traceability.

### 19.4. Old Usage Reappearing Post-Revoke

If provider audits show continued attempts with the old credential:

- Halt closing rotation and locate the source/consumer.
- Check caches, jobs, regions, replicas, or forgotten external partners.
- Verify event timestamps and provider semantics.
- Re-revoke/disable if provider allows and incident policy demands.
- Update the consumer graph and alert owners.
- Never re-enable the old credential just to restore routine ops without evaluating compromise.

## 20. Rollback When Some Consumers Fail to Migrate

Rollback is not simply restoring the old secret value. Mid-rotation, some consumers may use the new version, others the old, and the provider may have altered credential states. Rollback must honor **provider semantics and actual per-consumer state**.

### 20.1. Scenario Breakdown

| Scenario | Handling Approach |
| --- | --- |
| New credential not yet published | Cancel/disable new credential if safe; keep old |
| New credential published, not yet rolled out | Keep old active; fix rollout bug or cancel operation |
| Some consumers already migrated | Maintain bounded overlap; finish cutover or revert per plan |
| Consumers migrated, provider new credential broken | Inspect provider state; issue replacement or run recovery path |
| Old credential already revoked | Never assume restorable; mint fresh credential and roll forward |
| Old credential suspected compromised | Never roll back to old value; treat as incident |

### 20.2. Routine Rollback While Old Credential Is Still Safe

If no compromise is suspected and the provider still honors the old version:

1. Pause further rollout.
2. Identify which consumers migrated and which did not.
3. Diagnose why the new credential failed.
4. If needed, move updated consumers back to the old version via an audited operation.
5. Verify connections/requests under the old credential.
6. Keep or revoke the new credential per policy.
7. Fix root cause and reschedule rotation.

Rollbacks require owners and time bounds. Never leave old credentials running indefinitely simply because rotation failed.

### 20.3. When the Old Credential Is Already Revoked

Never re-enable an old credential just to save time. Mint another new version, validate, and roll out via the state machine. If the provider cannot mint quickly, trigger an approved DR/maintenance plan. This situation may warrant incident status because live service is degraded.

### 20.4. Never Roll Back State by Manually Editing the Database

Workflow history, secret manager versions, and provider states must stay consistent. If the state machine says `completed` while the provider never revoked, run reconciliation/compensating actions—never hack status to `partial` bypassing audits. Record:

- State before and after.
- Which operations actually executed.
- Provider references and consumer evidence.
- Who approved recovery.
- Remaining compensating actions.

## 21. Emergency Rotation on Suspected Compromise

Emergency rotation differs from routine rotation. When attackers may hold a credential, keeping long overlap windows for availability preserves unauthorized access.

### 21.1. Goals and Priorities

1. Block or constrain use of the affected credential.
2. Revoke associated sessions/leases/keys/permissions as needed.
3. Mint a new credential/key inside a clean boundary.
4. Update critical consumers and verify.
5. Investigate prior activity and access reach.
6. Clean copies in logs, Git, artifacts, caches, and backups per incident policy.

### 21.2. When Routine Overlap Must Be Skipped

- Bearer token potentially under active misuse.
- Broadly privileged cloud key or anomalous activity.
- Exposed private key / signing key.
- Database credential exposed externally.
- Compromised workload identity/agent.
- Provider confirms credential theft or demands immediate revocation.

The incident commander / security owner decides acceptable disruption. Developers must never unilaterally extend overlap on a suspected compromised credential.

### 21.3. Emergency State Machine

~~~mermaid
flowchart TD
    A[Suspected compromise] --> B[Declare incident and scope]
    B --> C[Contain old credential]
    C --> D[Disable sessions / revoke / restrict]
    D --> E[Create replacement in trusted boundary]
    E --> F[Update critical consumers]
    F --> G[Verify new authentication and service health]
    G --> H[Search for remaining old usage]
    H --> I[Investigate activity and copies]
    I --> J[Close incident actions and improve controls]
~~~

Revocation may need to precede full consumer migration. Status must honestly reflect `degraded`/`blocked` with a recovery owner—never pretend rotation completed.

### 21.4. Handling Tokens Issued from Client Secrets

When a client secret leaks, swapping the client secret does not necessarily invalidate already-issued access tokens. Check:

- Token TTL and audience/scope.
- Refresh tokens/grants/sessions.
- Ability to revoke tokens or disable the client.
- Whether resource servers check introspection/revocation.
- Where tokens may be cached or copied.

Emergency responses must match identity provider semantics, not just swap one field in the secret manager.

## 22. Common Rotation Failure Modes

### 22.1. Secret Manager Outage

- Never overwrite `current` version with error or empty payloads.
- Keep `reconciling` state and retry with backoff.
- Track remaining lifetime on the old credential.
- Never export credentials from plaintext backups to bypass the control plane.
- Trigger tested DR/failover if warranted.
- Never revoke old versions until new versions are validated, except under emergency policy.

### 22.2. Provider API Timeout After Changing Password

The provider may have changed the password while the response was lost. Never repeat password changes blindly. Query provider state, test authentication with candidate credentials via a safe test path, and reconcile the operation. If indeterminable, mark `unknown` and page recovery owners.

### 22.3. Consumer Fails to Reload

Check:

- Does the process read files/env only at startup?
- Did sidecar/CSI/agent update the right path/version?
- Did file watchers receive events or symlink switches?
- Does the app cache config in a singleton/memory?
- Must connection pools be recreated/drained?
- Do readiness probes check the new connection path?

Never restart the entire fleet blindly before understanding cause and impact. Use cohorts and telemetry.

### 22.4. Orphaned Consumer Without an Owner

If the owner left the team or the service was abandoned:

- Trace ownership via catalog/repo/deployment metadata.
- Assign a temporary platform/security owner to investigate.
- Check whether live traffic or job schedules still depend on it.
- Set a deadline to assign a new owner or retire the resource.
- If compromise risk exists, prioritize containment per incident policy.

### 22.5. Consumer Quiet During Observation Window

A monthly batch job may emit zero requests during overlap. To prove migration:

- Trigger a controlled verification run if safe.
- Update config and test in a representative environment.
- Check provider audits by principal/key ID if supported.
- Set a deadline for the next live run before retiring old.
- Log an owned, risk-accepted exception.

Never conclude a consumer transitioned merely because old usage wasn't seen.

### 22.6. Clock Skew and TTL

Tokens/leases can expire early or late if clocks drift. Synchronize clocks, add renewal buffers, evaluate expiry against reliable clocks, and avoid retrying right up against `NotAfter`.

## 23. Protecting Rotation Controllers and Self-Service Authority

Rotation controllers create, publish, and revoke credentials. They are privileged components requiring strict separation of duties and bounded blast radius.

### 23.1. Separation of Permissions

| Action | Appropriate Principal |
| --- | --- |
| Request rotation | Service owner or authorized automation |
| Approve sensitive rotation | Owner/security approver per policy |
| Create credential | Rotation worker scoped to specific bindings |
| Update consumer | Deployment/runtime controller |
| Verify consumer | Workload identity or trusted verifier |
| Revoke old version | Rotation controller post-verification; separate emergency authority |
| Change rotation policy | Platform/security policy owner |
| View status | Developer/owner/operator in scope |

Never grant one service account permission to rotate all production secrets when workers can be scoped by binding, environment, and purpose.

### 23.2. Never Let Callers Choose Arbitrary Old/New References

APIs must validate binding ownership and current state. Callers must not revoke arbitrary versions simply by passing a version ID. Policy must verify:

- Which versions are `current` and `old`.
- Which versions belong to the active operation.
- Consumer scope.
- Approvals and overlap deadlines.
- Permitted state transitions.

### 23.3. Approvals and Break-Glass

Routine rotations can automate when profiles/policies permit. High-risk actions like revoking production keys, rotating signing keys, or altering trust domains require approvals/dual control.

Break-glass requires:

- Clear principal and scope.
- Reason / incident ID.
- Time expiration.
- Audits.
- Permitted actions and post-incident review.

Never use break-glass as a daily workaround for un-reloaded consumers.

### 23.4. Protecting Data Inside Rotation Workflows

Rotation workflows store only:

- Binding ID and operation ID.
- Old/new version references.
- Consumer lists/statuses.
- Approval/policy versions.
- Deadlines, retries, and reason codes.
- Verification evidence metadata.

Never store plaintext credentials, private keys, raw provider responses, or credential-bearing URLs in workflow history, task outputs, retry queues, or notifications.

## 24. Metrics, SLIs/SLOs, and Operating Rotation

A dashboard counting newly created secret versions cannot tell whether rotation succeeded. Measure consumer-level outcomes and verified old-credential retirement.

### 24.1. Suggested Metrics

| Metric | Definition |
| --- | --- |
| Rotation completion rate | % of operations completing full consumer verification and old-credential retirement |
| Consumer verification coverage | Required consumers with new-version proof / total in-scope consumers |
| Time to verified rotation | Duration from request until final consumer verified |
| Overlap duration | Time both credentials remain active simultaneously |
| Old credential usage after cutoff | Calls using old credential past stop deadline |
| Rotation failure rate | % of operations ending `blocked`/`failed`/`unknown` |
| Reconciliation backlog | Operations stuck in `unknown`/`reconciling` past threshold |
| Consumer discovery coverage | Consumers with assigned owners and delivery/verification metadata |
| Emergency rotation time | Containment and consumer cutover duration by severity |
| Stale credential count | Active credentials with unclear owners/consumers |

### 24.2. Separating Success Rate from Issue Rate

An operation that mints a new credential yet fails to update consumers is **incomplete**. SLIs should use eligible initiated rotations as the denominator and count success only when:

- Consumer coverage is met.
- New version is actively used.
- Old version is retired/revoked per policy.
- Inventory/catalog/audits are synchronized.

Cases canceled by change requests or denied by policy must be categorized separately, never arbitrarily counted as successes.

### 24.3. SLOs by Credential Type and Criticality

Do not apply one SLO across all credentials:

- Production databases may require zero-disruption transitions.
- Partner API keys depend on external coordination windows.
- Signing keys involve verifier rollouts and token lifetimes.
- Dynamic leases have short TTLs and require automated refresh.
- Emergency rotations prioritize containment over availability.

Build baselines by credential type, environment, consumer count, and provider behavior; publish exceptions and formulas.

### 24.4. Dashboard Visibility

Dashboards should surface:

- Rotation operations by phase.
- Verified/pending/failed/unknown consumers.
- Approaching overlap deadlines.
- Post-cutoff old usage.
- Credentials/versions nearing expiration.
- Provider/secret manager errors and retry backlogs.
- Owners of un-migrated consumers.
- Active emergency rotations.

Never put secret values, password hashes, or token fingerprints in metric labels.

## 25. Scenario A: Rotating Database Credentials Across Multiple Replicas

### 25.1. Context

`orders-api` staging runs six Pods plus a nightly reconciliation job sharing a database login. The secret manager holds the `database-write` binding. The app reads credentials at startup into a connection pool. The database supports dual logins sharing a group role.

### 25.2. Consumer Inventory

| Consumer | Delivery Mode | Refresh Behavior | Verification |
| --- | --- | --- | --- |
| `orders-api` Pods 1–6 | Secret file/agent | App reloads and creates new pool | New DB connection and runtime generation |
| `nightly-reconcile` | Job environment | Reads at job start | Trigger controlled test run or scheduled check |
| Migration job | CI workload identity | Fetches credential at job start | Migration dry-run / read-only probe |
| DR cluster | CSI/secret integration | May scale from zero | Test before traffic cutover |

### 25.3. Executing the Rotation

1. Create new database login with least-privilege group role.
2. Generate new password and store under a new binding version.
3. Run a test connection verifying the new login and required privileges.
4. Publish the new version to consumers.
5. Roll out one canary Pod, build its new pool, and execute a read-only query.
6. Expand to remaining Pods; monitor auth failures and latency.
7. Trigger the nightly job safely or update it so the next run picks up the new reference.
8. Verify DR cluster and migration pipelines.
9. Confirm old pools drained and no connections remain on the old login.
10. Disable the old login; verify old credentials are rejected.
11. Update inventory/catalog and close the operation.

### 25.4. When the Nightly Job Has Not Run Yet

Never assume the job migrated merely because no old usage appeared. Trigger a safe verification run or record an owned, time-bounded exception. If unverified before the overlap deadline, decide between approved overlap extension or disabling the job based on risk. Never let an old job silently keep using the old login indefinitely.

### 25.5. Acceptance Criteria

- All Pods opened fresh connections using the new login.
- Nightly/migration/DR consumers verified.
- Database audits show zero old-login usage over the window.
- Old login disabled and negative auth tests fail.
- Health, latency, and error rates remain stable.
- Catalog shows `completed` with operation evidence.

## 26. Scenario B: API Provider Supporting Two API Keys

### 26.1. Context

A payments integration shares an API key among `orders-api`, `refund-worker`, and a reconciliation job. The provider supports two active keys simultaneously and logs key IDs in usage audits.

### 26.2. Plan

1. Inventory all three consumers and confirm owners.
2. Mint a new key with equal or narrower scope.
3. Store the new key in the secret manager; workflow tracks only key ID/reference.
4. Validate the new key with a read-only request or sandbox call.
5. Update `orders-api` canary and confirm provider audits record the new key ID.
6. Roll out `refund-worker` and reconciliation job.
7. Watch all consumers and request error rates.
8. Confirm the old key receives zero legitimate traffic over an observation window.
9. Disable the old key and verify requests using it fail.
10. Update catalog, owners, and rotation evidence.

### 26.3. Evidence and Limits

Provider-side new key IDs provide stronger proof than consumers merely reporting they read a secret version. Yet if provider audits lag or aggregate by account, combine runtime loaded-version reports with request success. Never log raw API keys to verify.

### 26.4. When Old Key Usage Persists

Trace sources using provider audits, client versions, IPs/workload identities, or permitted request metadata. It may be a missed consumer, an old deployment, or unexpected traffic. Never silence findings by dropping sources from inventory without owner sign-off.

## 27. Scenario C: Exposed OAuth Client Secret and Emergency Rotation

### 27.1. Context

A production client secret may have leaked in CI logs. The client uses it to fetch access tokens while several refresh tokens/sessions remain active. Security demands rapid containment.

### 27.2. Analysis

Changing a client secret stops the client from using the old secret to fetch new tokens per provider semantics. Already-minted access tokens may stay valid until expiry; refresh tokens/grants may still mint new access tokens. Determine:

- Affected client ID and secret version.
- Access token TTLs, audiences, and scopes.
- Whether refresh tokens/sessions/grants can be revoked.
- How resource servers validate tokens.
- Which CI jobs and production instances use the client.
- Whether provider audits trace token issuances per client identity.

### 27.3. Emergency Response

1. Open an incident and lock down affected CI logs.
2. Disable/revoke the old client secret via provider API.
3. If misuse risk warrants, revoke refresh grants/sessions and access tokens where supported.
4. Create a new client credential or new client identity if needed.
5. Update workloads/CI via secret manager or workload identity.
6. Acquire fresh tokens and verify resource requests from consumers.
7. Confirm the old client secret is rejected.
8. Investigate prior issued tokens and suspicious activity.
9. Handle log copies and fix pipelines to stop leaking tokens.

### 27.4. Completion Criteria

Old credentials cannot mint tokens; old sessions/tokens are handled per policy; required consumers verified; zero CI jobs use the old secret; incident record documents anything un-revocable immediately alongside its natural expiration timestamp.

## 28. Scenario D: Signing Key Rotation with Multiple Verifiers

### 28.1. Context

A platform service signs JWTs or artifact attestations with a KMS signing key. Multiple API gateways, workers, and verifiers verify signatures against a public key set. Policy requires rotating the old key.

### 28.2. Proper Sequence

1. Generate a new key version in KMS/HSM.
2. Publish the new public key and key ID to verifiers.
3. Confirm all verifiers loaded the updated public key set.
4. Sign a test payload with the new key; verify across every verifier type.
5. Switch the producer to sign with the new key ID.
6. Monitor new tokens/artifacts and verifier acceptance.
7. Retain the old public key while older valid tokens/artifacts still need verification.
8. Stop signing with the old key.
9. After policy/lifetime windows expire, drop the old public key from trust sets.
10. Disable/destroy the old private key per retention and incident rules.

### 28.3. When the Old Private Key Is Compromised

Do not keep the old public key around just for routine overlap if attackers can forge signatures. Assess tokens/artifacts signed under the old key, revoke/reject per policy, notify consumers, and execute an emergency key rollover. You may have to accept invalidating previously valid items.

## 29. Workshop: Designing Evidence-Based Rotation

### 29.1. Context

An IDP manages three bindings:

**A. `orders-db-writer`:** database password shared by an API, cron job, and DR cluster.

**B. `payments-api-key`:** vendor key supporting dual-active mode with key IDs in usage audits.

**C. `platform-signing-key`:** signing key used by a producer and multiple verifiers.

The platform team currently has only a secret-version dashboard, with no consumer inventory or verification contracts. Some apps read env vars only at startup.

### 29.2. Task A — Build Consumer Graphs

For each binding, document:

- Consumers/instances/jobs/regions.
- Owners and criticality.
- Delivery modes and refresh behaviors.
- Schedules, caches, and connection pools.
- Verifiable evidence sources.
- Unknown consumers needing remediation.

### 29.3. Task B — Choose Strategies

Define:

- Whether dual credentials are supported.
- Overlap windows and deadlines.
- Order of create/publish/update/verify/revoke.
- Cohorts and canaries.
- Halt/rollback triggers.
- Emergency revocation conditions.

### 29.4. Task C — Design Verification Contracts

Fill in examples:

| Consumer | Loaded Version Proof | Used Version Proof | Revocation Gate |
| --- | --- | --- | --- |
| `orders-api` Pod | Runtime generation | New DB connection / provider principal | All Pods verified; old pools drained |
| Cron job | Job config/version ref | Controlled run using new login | Run verified or exception approved |
| Payments worker | Loaded key ID | Provider audit with new key ID | Zero old-key usage; old key rejected |
| Signing producer | Active KMS key ID | Signature verifies with new public key | Zero old signing calls |
| Verifier | Public key set version | New tokens/artifacts accepted | Old token lifetime/policy met |

### 29.5. Task D — Simulate Failures

Walk through these scenarios:

1. Provider creates credential, yet response times out.
2. Two rotation operations start simultaneously on one binding.
3. One Pod fails to reload mounted files.
4. Cron job never runs inside the overlap window.
5. Old credential keeps getting used past cutoff.
6. Secret manager outage occurs close to expiration.
7. New credential published, yet provider rejects it.
8. Credential suspected compromised mid-rollout.

For each case, specify state machine behavior, owner, actions, evidence, and operation closure criteria.

### 29.6. Rotation Plan Example

~~~yaml
# Workshop template, not a production provider config.
rotation:
  operation_id: rot-orders-db-2026-11
  binding_id: orders-db-writer
  mode: routine
  old_version_ref: v11
  new_version_ref: v12
  overlap_deadline: "2026-11-01T12:00:00Z"
  consumers:
    required:
      - orders-api
      - nightly-reconcile
      - dr-cluster
  rollout:
    strategy: canary_then_cohorts
    require_runtime_verification: true
  verification:
    loaded_version_report: required
    new_authentication: required
    provider_audit: required_when_available
  retirement:
    stop_old_distribution: after_all_verified
    revoke_old_credential: after_consumer_coverage
    verify_old_rejected: true
  recovery:
    owner: orders-team
    escalation: platform-security
status: planned
~~~

### 29.7. Self-Check Questions

1. Why does a new secret version not prove apps are using the new value?
2. What separates `delivered`, `loaded`, and `used`?
3. Why do connection pools require special handling when rotating database passwords?
4. When should you use two database users instead of changing one user's password?
5. What benefits and risks come with providers supporting dual API keys?
6. Why does changing an OAuth client secret not necessarily invalidate issued access tokens?
7. Why must verifiers receive the new public key before producers switch signing keys?
8. How does dynamic lease renewal differ from lease replacement?
9. Why do timeouts after provider calls require reconciliation?
10. How do you stop two rotation controllers from mutating the same binding concurrently?
11. Why can you never treat a silent batch job as migrated?
12. When must overlap be shortened or skipped?
13. How should rollback proceed once the old credential has already been revoked?
14. What evidence is required before marking `completed`?
15. How do you measure consumer verification coverage and old-credential usage?

## 30. Rotation Acceptance Checklist

### 30.1. Pre-Rotation

- [ ] Binding, credential type, owner, and rotation goal identified.
- [ ] Routine, event-driven, migration, and compromise rotations distinguished.
- [ ] Consumer inventory covers Pods, jobs, CI, sidecars, DR, and external clients.
- [ ] Unknown consumers have owners/deadlines and handling paths.
- [ ] Provider semantics verified: dual-active, immediate revoke, leases, sessions, audits.
- [ ] Overlap windows, deadlines, cohorts, and canaries chosen.
- [ ] Approvals obtained for production/high-impact changes.
- [ ] Rollback/recovery and emergency plans exist.

### 30.2. Creating and Publishing New Versions

- [ ] New credentials generated inside trusted boundaries.
- [ ] New credentials hold no broader privileges than needed.
- [ ] Versions/references recorded; zero plaintext written to workflows.
- [ ] New credentials independently validated.
- [ ] Publish/`current` selection controlled.
- [ ] Consumers receive new versions by cohort.
- [ ] App reload/restart/reconnect paths explicitly handled.
- [ ] Old connection pools/sessions drained per plan.

### 30.3. Verifying Consumers

- [ ] Consumers authenticate with workload identities when reporting status.
- [ ] `Delivered` and `loaded` evidence captured.
- [ ] Runtime new-authentication/usage evidence captured.
- [ ] Provider audits / key IDs / principals checked where supported.
- [ ] All in-scope replicas, regions, jobs, and DR consumers checked.
- [ ] Unrun batch jobs covered by verification runs or owned exceptions.
- [ ] Verification records timestamps, operation IDs, and consumer generations.
- [ ] Never use secret hashes/fingerprints or plaintext logs as evidence.

### 30.4. Retiring and Closing Rotation

- [ ] Zero valid consumers still depend on the old version.
- [ ] Old credential stopped from new distribution.
- [ ] Provider revokes/disables old credential.
- [ ] Tests/telemetry confirm the old credential is rejected.
- [ ] Any post-cutoff old usage investigated.
- [ ] Catalog, inventory, workflow history, and audits synchronized.
- [ ] Overlap exceptions closed or clearly resolved.
- [ ] Rotation marks `completed` only after mandatory conditions pass.

### 30.5. Operations and Security

- [ ] Rotation controllers scoped by binding/environment/purpose.
- [ ] Idempotency, locking, fencing, and reconciliation designed.
- [ ] Retries never create duplicate credentials or revoke wrong versions.
- [ ] Workflow states/logs/notifications hold metadata only.
- [ ] Alerts watch `partial`/`unknown`/`reconciling` states and overlap deadlines.
- [ ] Runbooks cover provider outages, consumer reload failures, and compromises.
- [ ] Metrics track completion, coverage, duration, and old usage.
- [ ] Tests use synthetic fixtures, never production credentials.
- [ ] Accountable owners assigned per consumer and operation.

## 31. Applied Conclusion

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, rotation is an end-to-end operational capability. The secret manager creates and manages versions; the IDP identifies consumers, owners, and policies; runtime integration distributes versions; applications reload or rebuild resources; provider telemetry and consumer identities supply proof; and the rotation controller retires old versions only when conditions are met.

A trustworthy rotation never stops at **new version created**. It proves **every required consumer loaded and actively uses the new credential**, handles old connections/sessions, revokes old versions, and synchronizes inventory/audits. State machines, idempotency, reconciliation, overlap deadlines, cohort rollouts, and emergency paths keep this safe through timeouts, outages, and unresponsive consumers.

That turns secret rotation from an isolated value swap into a self-service, observable, verifiable, and recoverable workflow inside the IDP.
