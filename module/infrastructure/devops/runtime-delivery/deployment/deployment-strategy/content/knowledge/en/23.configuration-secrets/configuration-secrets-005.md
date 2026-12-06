# Phased Secret Rotation with an Overlap Window for Old and New Values

> **Chapter:** Configuration and Secrets  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY  
> **Scope:** planning zero-downtime credential rotation; creating and distributing new values, maintaining a bounded overlap window where both old and new values are accepted, migrating clients in waves, verifying, and revoking old values on Kubernetes or cloud platforms.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Explain why secret rotation requires a phase accepting both old and new values simultaneously.
2. Distinguish scheduled proactive rotation from response to a compromised credential.
3. Design the sequence: prepare, add, distribute, switch, observe, and revoke.
4. Identify where authentication must accept two values and where issuance should use only the new value.
5. Manage database credentials, API keys, signing keys, encryption keys, and TLS certificates according to their characteristics.
6. Update secrets on Kubernetes/cloud without placing secret values into images, Git, or logs.
7. Verify every Pod, worker, cron, region, and client has switched to the new credential.
8. Handle rollbacks, still-valid tokens/connections, caches, retries, and failed rotation scenarios.
9. Set auditable exit conditions for ending overlap and revoking old credentials.

## 2. Why is an overlap window needed when rotating secrets?

Secret rotation is replacing an authentication or cryptographic value with a new value—for example: a database password, API key, private signing key, encryption key, or TLS certificate.

In a live serving system, many components may simultaneously hold the old credential:

- Pods running the old application version.
- New Pods that have not finished rolling out.
- Background workers, CronJobs, and queue consumers.
- Connection pools still holding connections authenticated with the old password.
- External clients that have not yet received the new API key.
- JWTs signed with the old key that have not yet expired.
- Cached certificates or trust bundles.
- Standby regions that have not synced the new secret.
- Batch jobs or partners that only run on a periodic schedule.

If you change the credential on the server side before all clients migrate, active requests can be rejected. If you update clients before the server accepts the new value, new clients fail to connect.

An **overlap window** is a bounded period during which the authentication system accepts both the old and new credentials. During this period, clients gradually transition to using the new value. After verifying no consumers still need the old value, operations revokes it.

```text
Old credential active
          |
          v
1. Create new credential
          |
          v
2. Server accepts old + new
          |
          v
3. Distribute new value to clients
          |
          v
4. Roll out clients and shift traffic
          |
          v
5. Observe, verify old value is no longer used
          |
          v
6. Revoke old credential
          |
          v
Only new credential remains valid
```

Overlap is not a permanent state. Accepting two credentials increases the number of valid authentication paths; scope, lifetime, and permissions of each value must be bounded. If the old credential has been compromised, do not keep it in a normal overlap by default: an emergency rotation process with higher revocation priority is required.

## 3. Identify the exact secret type before rotation

Not all secrets transition the same way. Before executing, identify what the credential is used for and which components verify it.

| Secret type | Who issues/uses it? | Common overlap pattern |
|---|---|---|
| Database password | App/worker connecting to database | Create new user/password; database temporarily allows both old and new principals |
| API key | Client sends key, API gateway/service authenticates | Server accepts two keys; clients migrate to the new key in turn |
| JWT signing key | Issuer signs tokens, verifier checks signature | Verifier trusts old and new public keys; issuer begins signing with new key |
| Encryption key | App encrypts/decrypts data | Decrypt with old and new keys; encrypt new data with new key; re-encrypt old data as planned |
| TLS certificate | Server proves identity; client checks trust | Update trust bundle/CA appropriately before swapping leaf certificate |
| Webhook secret | Sender signs payload, receiver verifies signature | Receiver accepts signatures from old and new secrets during overlap; sender switches to new secret |

A signing key and an encryption key carry different risks. Do not rotate an encryption key simply by swapping the secret in Pods if data is already encrypted with the old key; the application still needs to decrypt that data.

## 4. Phased standard rotation procedure

A proactive rotation can be divided into six phases. Each phase requires entry/exit criteria and evidence.

### Phase 0 — Planning and scoping

Record:

- Secret name/identifier and issuing system.
- Services, Pods, workers, crons, regions, and external clients using it.
- Purpose and permissions of the credential.
- Expiration time / rotation deadline.
- How the new credential is issued and distributed.
- Ability to accept two values concurrently.
- Rollout duration, cache TTL, token TTL, and connection lifetime.
- Owner, execution schedule, and rollback channel.
- Criteria to end overlap and revoke the old credential.

Look for infrequent consumers too. A CronJob running once a month may still hold the old secret in config even after API services finish migrating. Do not just count Ready Pods.

### Phase 1 — Create the new value

Generate the new credential from the authoritative system:

- Use a secret manager or the provider's credential management API.
- Generate a sufficiently strong value conforming to policy.
- Grant least-privilege permissions needed.
- Attach a distinct ID/version to distinguish it from the old value.
- Do not print the value into terminal output, issues, chat, or pipeline logs.
- Store metadata such as creation time, owner, scope, and expiration.

If the provider supports two active keys, create a second key. If a database only allows one password per user, consider creating a new principal with equivalent permissions instead of changing the password in place. This creates true overlap and enables revoking each principal independently.

### Phase 2 — Enable acceptance of the new value

Before switching clients, update the authentication side to accept the new credential while the old credential keeps working.

Examples:

- API gateway adds the new API key to the allowlist.
- Webhook receiver verifies signatures against both secrets.
- JWT verifier loads the new public key while keeping the old public key.
- Database creates the new user with required permissions.
- TLS client trust bundle adds the new CA before the server switches certificates.

Enable only the exact credential and scope needed. Do not turn overlap into allowing all old keys indefinitely.

### Phase 3 — Distribute the new credential to clients

Update secret references/configs for each group:

- API Deployments.
- Workers and consumers.
- CronJobs/Jobs.
- Standby regions/clusters.
- Batch jobs and integrations.
- External clients/partners on the agreed notice schedule.

You can roll out in rings: staging, one region/cell, one worker group, then everywhere. Ensure new clients actually read the new secret version; changing a Secret object does not mean processes reloaded the credential.

### Phase 4 — Shift all activity to the new value

During overlap, the goal is to **issue or use only the new credential on the client side**. The server/verifier still accepts both old and new to avoid disrupting unmigrated clients.

Monitor:

- Authentication success/failure by key ID or credential version.
- Requests/connections still using the old credential.
- Pods/workers that have loaded the new secret version.
- Tokens signed with the new key.
- Certificate chains and handshakes from clients.
- Retries, queue backlogs, and errors from unsynced secrets.

If a client still uses the old credential, identify its owner and migrate it; do not rush revocation merely because most traffic uses the new key.

### Phase 5 — Verify and revoke the old value

Revoke only when evidence shows:

- All workloads use the new secret version.
- No new requests/connections authenticate with the old value over a sufficiently long observation window.
- No batch jobs, crons, or partners need the old credential.
- Tokens/certificates/caches that might reference the old key have expired or been handled.
- Regions are synchronized.
- Smoke tests and critical business flows succeed.
- Recovery options exist if revocation causes an unexpected error.

Then disable/revoke the old credential, verify the old credential is actually rejected, and store the audit trail. Do not delete metadata/audit records needed for investigation.

## 5. Sizing the Overlap Window

Overlap must be long enough to complete rollout and handle slow clients, but no longer than necessary.

### 5.1. Determining factors

- Time to roll out all Pods and workers.
- Time for secret updates to reach every region.
- Time for processes to reload/restart.
- How long connection pools can keep old connections.
- Token TTL and clock skew.
- Cache TTL of API gateway/JWKS/clients.
- CronJob/batch run schedules.
- External partner latency.
- Visibility into credential usage.
- Time needed to verify after switching.

You can estimate:

```text
overlap_window >=
  max(client_rollout_time,
      secret_propagation_time,
      longest_scheduled_consumer_gap,
      credential_cache_or_token_lifetime)
  + verification_margin
```

This is a planning heuristic, not a safety guarantee. A weekly batch job may need to be test-run or proactively updated rather than waiting a full week to observe.

### 5.2. Use both time and signals, not time alone

Do not revoke simply because 24 hours passed if requests still use the old credential. Conversely, do not keep an old key forever just because metrics are missing.

Set both conditions:

- **Time bound:** overlap has a planned end time and owner.
- **Usage evidence:** the old credential is no longer used over an observation window covering consumers.

If usage telemetry is absent, you must have an inventory, owner confirmation, and per-consumer testing. Without evidence, the rotation status is incomplete.

## 6. Database credentials: switching user/password with zero downtime

Database passwords are a frequent case in systems with many Pods and connection pools.

### 6.1. Prefer two principals during overlap

If the database supports multiple users, the easiest approach to control is usually:

1. Keep principal v1 active.
2. Create principal v2 with equivalent least-privilege permissions.
3. Verify principal v2 can connect from the right network/workload identity.
4. Distribute secret v2 to a group of Pods.
5. Roll out APIs and workers to open new connections with v2.
6. Monitor connections/sessions still using v1.
7. Wait for v1 connections to close or drain proactively.
8. Revoke principal v1 once no consumers remain.

Do not grant broader permissions just to make rotation easy. Compare grants/roles of the new principal against actual required permissions.

### 6.2. Connection pools and old connections

Changing a secret in the secret manager does not automatically replace credentials for already-open connections. Existing connections usually stay alive until closed; connection pools may open new connections with the old credential if the process has not reloaded.

During rollout:

- Create a new pool or restart processes on a plan.
- Set an appropriate connection max lifetime.
- Monitor session user/role on the database.
- Drain old connections after traffic shifts.
- Do not close all connections at once if doing so could disrupt in-flight transactions.

If a database allows only one password on a single user, you lose the ability to have two passwords valid simultaneously. In that case, use two users, a credential broker, IAM database authentication, or a controlled cutover procedure suited to the engine. Do not assume every database supports two passwords on the same account.

### 6.3. Connection flow example

```text
Database:
  app_user_v1  -> current permissions
  app_user_v2  -> equivalent permissions, newly created

Overlap:
  API v1 / Worker v1 -----> app_user_v1
  API v2 / Worker v2 -----> app_user_v2

After rollout:
  New API / Worker -------> app_user_v2
  app_user_v1 ------------> no new sessions

Revoke:
  disable app_user_v1
  verify authentication with v1 is rejected
```

During mixed-version phases, v1 may still need the old principal. Therefore, synchronize application rollout with revocation timing.

## 7. API keys and webhook secrets

API keys are usually sent per request; webhook secrets are used to sign or verify payloads. Identify which side issues and which side verifies.

### 7.1. API key rotation

Two-key pattern:

- API server/gateway accepts both old and new keys.
- New clients receive the new key via secret manager or secure distribution channel.
- Clients switch to sending the new key.
- Server measures usage by key ID, without logging raw key values.
- Once no requests use the old key, revoke the old key.

The authentication side can emit internal metadata about key ID or version so telemetry can differentiate them. Do not write raw API keys into access logs or metric labels.

### 7.2. Webhook signing secrets

During overlap, the receiver can try verifying signatures using both the new and old secrets. If the signature matches either key, process under the same webhook idempotency rules.

- Sender switches to signing with the new secret.
- Receiver temporarily accepts signatures from both.
- Payloads include timestamp/nonce and replay protection.
- A key ID header can be used if the protocol supports it.
- After the sender switches and old retry windows expire, receiver drops the old secret.

Do not accept both secrets forever; doing so extends the window an attacker could exploit the old credential if leaked.

### 7.3. External partners

With partners, overlap depends on both parties' update schedules. You should:

1. Generate the new key and deliver it via an agreed secure channel.
2. Agree on when to enable acceptance of the new key.
3. Confirm the partner deployed the new client.
4. Monitor requests by partner/key version.
5. Define a deadline and escalation path if the partner has not switched.
6. Revoke the old key after confirming retries/backlogs are done.

Do not send secrets via ordinary email/chat if the organization has a secret exchange mechanism. If manual exchange is unavoidable, use an approved channel and omit values from tickets/logs.

## 8. JWT signing keys: verifier accepts two keys, issuer signs with new key

JWT signing rotation has an important property: already-issued tokens may remain valid after the issuer switches to the new key.

With asymmetric signing:

1. Create a new key pair in KMS/HSM/secret manager.
2. Publish the new public key to verifiers/JWKS endpoint.
3. Keep the old public key to verify old tokens.
4. Switch the issuer to sign new tokens with the new private key.
5. Set the new `kid` in the JWT header.
6. Monitor verifiers loading the new JWKS and accepting new tokens.
7. Wait for tokens signed with the old key to exceed TTL plus clock skew/cache margin.
8. Remove the old public key from the trust set once no valid tokens use it.

Do not distribute the private signing key to verifiers when the architecture only needs the public key. Private keys should remain in KMS/HSM or a secret manager with minimal signing permissions.

### 8.1. Example trust set during overlap

```json
{
  "keys": [
    { "kid": "signing-v1", "use": "sig", "status": "verify-only" },
    { "kid": "signing-v2", "use": "sig", "status": "active" }
  ]
}
```

This is a conceptual representation, not a full standard JWKS. In practice, JWKS contains public key parameters; active/verify-only states are usually managed in the issuer/internal config. Verifiers use `kid` to select the right public key.

### 8.2. When to drop the old key

Minimum retention time for the old key must consider:

```text
old_key_retention >=
  max_token_TTL
  + allowed_clock_skew
  + JWKS_cache_TTL
  + propagation_margin
```

If tokens can be refreshed or sessions extended, calculate based on the actual token policy. Do not delete the old key merely because the issuer started signing with the new key.

## 9. Encryption keys: dual-read, new-write, and re-encryption

Encryption keys differ from signing keys. If data was encrypted with an old key, changing the key in config does not convert existing ciphertext to the new key.

A safe model:

- The application can decrypt with both old and new keys.
- All new data is encrypted with the new key.
- Each ciphertext stores a key ID/version or envelope metadata.
- Old data is re-encrypted in checkpointed batches.
- Reconcile data after re-encryption.
- Disable/destroy the old key only when no ciphertext, backup, or archive requires it for decryption.

### 9.1. Envelope encryption

With envelope encryption, data is encrypted with a data encryption key (DEK), while the DEK is protected by a key-encryption key (KEK) in KMS. Rotating a KEK may only require re-wrapping DEKs; rotating a DEK may require decrypting and re-encrypting the data.

Identify which key layer is being rotated. Do not confuse master/KEK rotation with re-encrypting every payload.

### 9.2. Do not delete old decryption keys too early

The old key may still be needed for:

- Backups.
- Archives within retention periods.
- Events or files not yet re-encrypted.
- Snapshots/replicas.
- Legal holds or audit records.

You can stop using the old key for encryption while keeping restricted decryption access until all archived data reaches end-of-life. Destroying a key can cause permanent data loss; require approval and proof that no dependent data remains.

## 10. TLS certificate and CA trust rotation

TLS rotation can involve swapping a leaf certificate, intermediate CA, or root CA. The procedure depends on which certificate is changing.

### 10.1. Replacing a leaf certificate under the same CA

If the CA does not change:

1. Issue a new leaf certificate with the right hostname/SAN.
2. Update the secret/certificate store.
3. Reload/restart listeners via the supported mechanism.
4. Verify chain, expiry, hostname, and handshakes.
5. Keep the old certificate until all endpoints have switched and no listeners use it.
6. Revoke the old certificate if required by policy.

### 10.2. Changing the CA or trust anchor

If the CA changes, clients may distrust the new certificate if their trust bundle is not updated yet.

Typical sequence:

1. Add the new CA to clients' trust bundles while keeping the old CA.
2. Distribute the trust bundle and verify clients trust both.
3. Switch the leaf certificate/server chain to the new CA.
4. Monitor handshake success from clients/regions.
5. Once all endpoints use the new chain and no old certificates are needed, remove the old CA from the trust bundle.

When changing a root CA, test legacy devices/clients, agents, partners, and runtime trust stores—not just the newest browser.

## 11. Deploying secret versions on Kubernetes

A Kubernetes Secret is a mechanism for storing sensitive data in the API server; the resource itself does not replace a secret manager, encryption at rest, RBAC, or rotation processes.

### 11.1. Using separate names/versions for secrets

A traceable approach is creating a new versioned Secret object, then updating the Pod template:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: checkout-db-credential-v42
  namespace: production
type: Opaque
stringData:
  username: APP_USER_V2
  password: INJECTED_BY_SECRET_SYNC
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: production
spec:
  template:
    spec:
      containers:
        - name: api
          env:
            - name: DB_USERNAME
              valueFrom:
                secretKeyRef:
                  name: checkout-db-credential-v42
                  key: username
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: checkout-db-credential-v42
                  key: password
```

This is a structural example manifest, not a place to commit real values. Do not store passwords in Git. Use External Secrets Operator, Secrets Store CSI Driver, or an appropriate secret manager integration to sync runtime values. Names/versions must come from a secure workflow; never hardcode secret values in manifests.

### 11.2. Environment variables and mounted volumes

- Secrets injected into environment variables are typically read only at process startup; updating the Secret does not automatically change running process environments.
- Secrets mounted via volumes can be updated by kubelet via projection, but the application must re-read the file or reload properly.
- Certain mount/subPath setups do not receive updates as expected.
- Secret sync controllers can have latency; monitor sync status/version.
- Rolling out the Pod template with the new secret version/name is an explicit way to ensure processes pick up the new value.

Do not assume an updated Secret object means all Pods are already using the new secret.

### 11.3. Triggering a controlled rollout

You can use the versioned Secret name in the Pod spec or a checksum of the secret reference/config bundle to create a new Pod template. Do not put raw secrets into annotations or checksum logs if doing so exposes values through metadata. Better yet, use a version ID issued by the secret manager.

During rollout:

1. Create the new secret version.
2. Verify the secret synced to the namespace/region.
3. Update Deployment/Helm values to reference the new version.
4. Perform Rolling Update with appropriate `maxSurge`/`maxUnavailable`.
5. Verify each Pod uses the exact version.
6. Wait for worker/cron/batch rollouts.
7. Revoke the old secret only once both usage telemetry and inventory confirm it.

## 12. Compatibility in Rolling Update, Blue-Green, and Canary

### 12.1. Rolling Update

Old and new Pods run concurrently. The server/validator must accept both credentials during mixed-version windows. New Pods use the new credential; old Pods keep running with the old credential until drained.

Revocation conditions: no old Pods/workers remain, no connections/sessions use the old credential, and no unmigrated batch/cron jobs exist.

### 12.2. Blue-Green

Blue and Green can coexist. Before cutover:

- The new secret is created and distributed to Green.
- The server accepts both old and new credentials.
- Green is smoke-tested with the new credential.
- Blue continues running with the old credential.
- After cutover, monitor requests/connections and transition Blue to standby or turn it off.
- Revoke the old credential only after the rollback window or when Blue no longer needs it.

If rolling back to Blue remains a required capability, the old credential must stay valid during the rollback window unless a compromise forces immediate revocation.

### 12.3. Canary

Canary can use the new credential on a subset of Pods/tenants first. The server accepts both during overlap. Metrics must distinguish credential versions without recording raw secrets.

Do not conclude the migration is finished solely because Canary succeeded; remaining workers, regions, or clients may still use the old value. If a new key has broader permissions than the old key, Canary must verify scope/authorization before expanding.

### 12.4. Recreate

Recreate stops the old version before the new version runs. Without server-side overlap, downtime can occur if new clients have not received the credential or secret propagation is incomplete.

Prepare the new credential, verify access and config before stopping the old version. If two simultaneous credentials cannot be kept, plan a maintenance-window cutover with clear ordering and tested recovery.

## 13. Observing and verifying rotation

Do not log raw secrets. Observe IDs/versions or safe fingerprints created specifically for tracking, not values usable for authentication.

### 13.1. Signals to monitor

- Authentication success/failure by credential ID/version.
- Requests/connections still using the old credential.
- Which secret version each Pod/worker/cron references.
- Secret sync status and propagation lag.
- Database sessions by user/role.
- API key usage by key ID.
- Issued and verified JWT `kid`.
- TLS handshakes, certificate serials, and chains.
- Connection pool reconnects/errors.
- Queue retries/DLQs and failed batch jobs.
- Regions/clusters that have not received the new secret.

### 13.2. Metrics and logs

Conceptual metric example:

```text
credential_auth_total{
  service="checkout-api",
  credential_version="v42",
  result="success"
}

credential_auth_total{
  service="checkout-api",
  credential_version="v41",
  result="success"
}

secret_sync_status{
  secret_name="checkout-db",
  version="v42",
  region="region-a"
}
```

Do not put secret values, tokens, passwords, or raw keys into labels. Version labels should have low cardinality and use non-sensitive IDs only.

### 13.3. Post-revocation verification

After revoking the old credential:

- Attempt authentication with the old credential in a controlled test environment and confirm it is rejected.
- Confirm the new credential continues working.
- Monitor authentication failures to spot missed consumers.
- Check that no worker/region falls back to the old secret.
- Record revocation timestamp and actor.
- Have a recovery plan if a legitimate consumer is affected; never re-enable a compromised key just to recover quickly.

## 14. Rollback when rotation fails

Rolling back a rotation is not like rolling back an application release. When rotation fails, identify which credentials the server accepts, which clients switched, and whether the old secret is still safe.

### 14.1. Failure before clients switch

If the new credential is not yet used:

- Keep the old credential active.
- Fix the cause of the new credential creation/distribution failure.
- Revoke the new credential if misconfigured or exposed.
- Re-run the add/validate phases before rolling out.

### 14.2. Some clients have switched

If some clients use the new value and some still use the old value:

- Keep the server accepting both if there is no compromise.
- Stop rolling out failing clients.
- Determine if the failure is in secret sync, permissions, config, or networking.
- Do not hastily flip all clients back.
- Pods can be rolled back to the previous version if they still use the old credential and it remains safe.
- Continue overlap until the state is clear.

### 14.3. Old credential already revoked while a valid client still needs it

If the old credential was not compromised, consider issuing a replacement credential with restricted scope under an approved procedure, or roll forward the missing client. Do not assume the exact same old secret can be restored if the provider forbids it.

If the old credential was compromised, do not re-enable it. Fix the missed client with the new credential and follow security incident response.

### 14.4. Encryption key rotation

If the application cannot decrypt data after changing keys:

- Stop re-encryption jobs or new writes if there is risk of further data corruption.
- Keep the old key in decrypt-only state if still safe.
- Identify the key ID/version of the failing ciphertext.
- Restore appropriate key references/KMS permissions.
- Reconcile already re-encrypted data.
- Resume only when decrypt/re-encrypt tests pass.

Do not delete the old key before proving all required data migrated or retention expired.

## 15. Emergency rotation when a credential is exposed

Proactive rotation allows planned overlap. When a credential is compromised, prioritize reducing abuse risk. Faster revocation—even skipping normal overlap—may be required.

### 15.1. Incident classification

- Credential shows signs of exposure without observed unauthorized use.
- Credential has already been used unauthorized.
- Credential holds admin rights or access to sensitive data.
- Private key used to sign tokens or certificates may be forged.
- Encryption key is exposed, risking decryption of stored data.

Impact determines whether to disable immediately, restrict scope, rotate first, or isolate the service.

### 15.2. Emergency response sequence

1. Declare the incident and identify affected secrets/identities.
2. Restrict permissions or block abuse sources if possible.
3. Create a new credential through a trusted channel.
4. Distribute to critical workloads/regions first.
5. Revoke the old credential per the incident commander/security owner decision.
6. Verify the old credential is rejected and the new credential works.
7. Inspect access logs, data, and side effects during the exposure window.
8. Handle affected tokens, sessions, certificates, or ciphertexts per key type.
9. Audit everywhere the secret appeared: CI logs, repos, images, backups, tickets.
10. Document timeline, scope, evidence, and recurrence prevention actions.

In a compromise, keeping the old credential just for rollback can extend the attack window. Use an approved alternative recovery path; never re-enable an exposed secret.

## 16. Runbook: rotating database credentials for checkout-api

**Context:** `checkout-api` runs three replicas and two worker Deployments. All currently use principal `checkout_v1`. The team needs to migrate to `checkout_v2` without dropping requests. The database supports multiple principals.

### Phase A — Preparation

1. List APIs, workers, CronJobs, batches, and regions using `checkout_v1`.
2. Identify the actual permissions of the current principal.
3. Create principal `checkout_v2` with equivalent least-privilege permissions.
4. Create the new secret version in the secret manager.
5. Test connectivity from staging or a test Pod.
6. Enable metrics distinguishing database principals/sessions.

### Phase B — Distribution and rollout

1. Sync the new secret version to the namespace/region.
2. Update the API Pod template to use the new secret.
3. Rolling Update the API with sufficient capacity.
4. Verify new Pods open connections using `checkout_v2`.
5. Roll out workers, CronJobs, and batch jobs in order.
6. Drain old connection pools per policy.
7. Run safe read/write smoke tests and check business flows.

### Phase C — Observing overlap

1. Monitor session counts for `checkout_v1` and `checkout_v2`.
2. Confirm no new connections open with `checkout_v1`.
3. Verify batch/cron schedules have run at least one representative cycle or been confirmed migrated manually.
4. Confirm all regions and integrations use the new secret.
5. Maintain overlap for the scheduled duration with an assigned owner monitoring.

### Phase D — Revoke and verify

1. Disable/revoke `checkout_v1` per database procedure.
2. Test connecting with the old principal in a controlled environment and verify rejection.
3. Confirm APIs/workers continue operating with `checkout_v2`.
4. Monitor auth failures, reconnects, and queue backlogs.
5. Save the audit record and close the rotation.

### Phase E — If rollback is necessary

If application v2 fails while the old principal is uncompromised and still in overlap, you can roll back the application to v1. If the old principal was already revoked, determine whether a safe replacement credential can be issued or if rolling forward clients is required. Never re-enable an exposed old credential.

## 17. Practical exercise: rotating an API key during Blue-Green rollout

**Context:** An API gateway authenticates requests from `checkout-api` using key K1. The new release runs in Green and must use key K2. Blue still serves traffic with K1. The gateway supports multiple active keys for the same client identity. There is also a queue-processing worker and a daily reconciliation CronJob.

### Tasks

1. Inventory all consumers using K1: Blue, Green, worker, CronJob, and standby region.
2. Create K2 with equivalent least-privilege scope to K1.
3. Configure the gateway to accept K1 and K2 during overlap.
4. Store K2 in the secret manager and sync to Green.
5. Smoke-test Green via internal routes, confirming the gateway sees the right new key ID.
6. Migrate the worker/cron to K2 on schedule and drain running jobs.
7. Cut over traffic to Green while retaining Blue and K1 for the defined rollback window.
8. Monitor usage by key ID without logging raw keys.
9. Confirm no requests use K1 over an observation period covering all consumers.
10. Revoke K1 and verify requests with K1 are rejected.
11. Simulate an old CronJob still using K1; determine how to detect and recover.
12. Simulate K2 exposure before cutover; plan emergency rotation and revoke K2.
13. Write the rollback decision if Green fails before and after K1 is revoked.

### Test matrix

| Scenario | Expected result | Evidence |
|---|---|---|
| Gateway only has K1 | Blue keeps working | Auth success K1 |
| Gateway accepts K1 + K2 | Both Blue and Green connect | Auth success by key ID |
| Green uses K2 | Requests succeed with proper scope | Trace/release metadata |
| Worker still uses K1 | Unmigrated consumer detected | Usage metric and owner inventory |
| CronJob not updated | Rotation not allowed to close | Scheduled run log |
| K1 revoked | K1 rejected, K2 keeps working | Controlled negative test |
| K2 exposed | K2 revoked and replaced by new key | Incident audit |
| Rollback to Blue after K1 revoked | Safe replacement credential or roll-forward | Runbook and smoke test |

### Self-check questions

1. **Why must acceptance of K2 be enabled before switching clients?**  
   *So new clients can authenticate while old clients still run with K1.*

2. **Should clients continue issuing requests using both K1 and K2 during overlap?**  
   *Unnecessary in normal design. Clients should switch to K2; only the server temporarily accepts both to support rollout.*

3. **When can K1 be revoked?**  
   *Once all consumers have migrated, old usage disappears over an adequate observation window, and old tokens/caches/crons/partners have been addressed.*

4. **Why does updating a Kubernetes Secret not guarantee processes use the new key?**  
   *Environment variables are usually read only at process startup; volume mounts also require the app to reload properly. Rollout or reload verification is required.*

5. **How long must a JWT signing key rotation keep the old public key?**  
   *At least until old tokens reach TTL plus clock skew and cache/propagation margins.*

6. **Should an old credential known to be exposed be kept for rollback convenience?**  
   *No. Compromised credentials must be revoked per incident response; recover with a new credential and migrate remaining clients.*

## 18. Secret rotation completion checklist

**Before rotation**

- [ ] Full inventory of APIs, workers, crons, batches, regions, and external clients.
- [ ] Correct secret type and verification points identified.
- [ ] Owner, deadline, overlap window, and revocation conditions defined.
- [ ] New credential created with least-privilege scope.
- [ ] Way to verify secret version without logging raw values.
- [ ] Plan for slow clients and periodically scheduled consumers.

**During overlap**

- [ ] Server/verifier accepts both old and new values per scope.
- [ ] New clients issue/use only the new credential.
- [ ] Secret synced to all namespaces/regions.
- [ ] Pods, workers, crons, and batches reloaded/restarted appropriately.
- [ ] Connection pools, tokens, caches, and certificate lifetimes accounted for.
- [ ] Usage measured by credential ID/version.
- [ ] Authentication failures and downstream health within thresholds.
- [ ] Ability to pause/roll back if the new credential fails.

**Before revocation**

- [ ] No legitimate consumers remain using the old credential.
- [ ] Batch/cron/partner schedules covered or migration confirmed.
- [ ] Old tokens/caches/connections expired or handled.
- [ ] All regions verified.
- [ ] Smoke tests and business workflows pass.
- [ ] Owner confirms conditions to end overlap.
- [ ] If rollback might need the old credential, the decision is reviewed under security policy.

**After revocation**

- [ ] Old credential rejected in a controlled test.
- [ ] New credential continues functioning.
- [ ] No consumers automatically fall back to the old secret.
- [ ] Authentication failures and incident signals monitored.
- [ ] Audit stored: secret ID/version, timestamp, actor, and result.
- [ ] Old secret removed from runtime references per retention policy without deleting necessary audits.

**Conclusion:** safe rotation requires coordinating where credentials are verified and where they are used. Create the new value, enable its acceptance, distribute and migrate clients in waves, observe usage by version, and only then revoke the old value. Overlap duration must cover rollout, caches, tokens, connections, and periodic consumers; it requires time bounds and clear completion criteria. Database passwords, API keys, signing keys, encryption keys, and TLS certificates have distinct semantics and thus need tailored procedures. If a credential is compromised, prioritize revocation and recovery with a new value rather than retaining the old secret for rollback convenience.
