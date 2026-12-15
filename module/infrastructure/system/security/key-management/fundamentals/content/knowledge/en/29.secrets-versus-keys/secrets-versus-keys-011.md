# Secret Rotation

Secret rotation is the process of replacing a secret value currently in use by a system with a new value, distributing the new value to consumers, verifying that they have switched over, and invalidating the old value at the issuing source. Secrets can be API tokens, client secrets, database passwords, webhook signing secrets, shared secrets between two services, peppers, or sensitive configuration snippets.

In practice, secrets are typically stored in a secret manager and read by multiple workloads via SDKs, agents, volume mounts, or deployment pipelines. Merely updating the value in the secret manager is not enough to complete rotation: applications may be caching the old value, a batch job may not have run yet, a region may remain un-updated, or the target system may continue accepting the old secret indefinitely.

This lesson focuses on the secret lifecycle, versioning, consumer rollout, overlap, revocation, automation, and auditing. It distinguishes secret rotation from cryptographic key rotation so the right operations are selected for each data type in a key management system.

## 1. Objectives and Scope

After this lesson, readers should be able to:

- Explain what a secret is and distinguish secrets from cryptographic keys, credentials, tokens, and certificates.
- Identify static secrets, dynamic secrets, derived secrets, and secrets containing key material.
- Determine triggers, owners, consumers, scopes, and lifetimes for each secret.
- Design workflows for creating a new version, distributing, cutting over, verifying, and revoking the old version.
- Manage overlap windows, caches, reloads, connection pools, and intermittently running workloads.
- Use a secret manager properly, understanding versions, leases, aliases, and provider states.
- Automate rotation with idempotency, concurrency control, and appropriate approvals.
- Handle routine rotation, emergency rotation, and situations where providers do not support overlap.
- Prevent secret exposure through source code, logs, environments, images, backups, and pipelines.
- Test consumer coverage, verify rejection of old secrets, and retain audit evidence.

The primary scope is secrets used for system authentication or configuration. When a secret contains a DEK, KEK, signing key, or MAC key, corresponding key lifecycle policies must also be applied; changing a secret reference does not mean key material was replaced or cryptographic data was transitioned.

## 2. What Is a Secret?

A secret is sensitive data whose unauthorized disclosure or use could expose information, grant access, or enable unauthorized actions.

| Secret Category | Examples | Impact If Exposed |
|---|---|---|
| Service authentication secret | API keys, client secrets | Attackers can call APIs under the service's identity |
| Database secret | Passwords, connection credentials | Access or modify data |
| Shared authentication secret | HMAC secrets, webhook secrets | Forge messages or requests |
| Infrastructure secret | Cloud access tokens, deployment tokens | Take over resources or pipelines |
| Application secret | Encryption passphrases, peppers | Compromise data security or password verifiers |
| Bootstrap secret | Secrets used to enroll workloads | Opens the path to provisioning long-lived credentials |
| Recovery secret | Recovery tokens, escrow secrets | Bypass recovery procedures if exposed |

Secrets are typically high-entropy bytes or strings. A secret can represent an authentication credential, or it can be key material used by a cryptographic API. Therefore, inventories must record exact types and purposes rather than labeling everything generically as "password" or "key".

A secret does not necessarily represent data requiring decryption. For instance, an API key is typically sent to an authentication service to prove access rights; user passwords should be stored as password hashes; symmetric keys are bytes used directly or indirectly in encryption operations.

## 3. Distinguishing Secrets, Keys, Credentials, Tokens, and Certificates

| Concept | Nature | What Does Rotation Typically Change? |
|---|---|---|
| Secret | Confidential value requiring protection | Secret value or version |
| Cryptographic key | Key material with an algorithm, purpose, and key usage | Key material or key version; may entail rewrap/re-encrypt/re-sign |
| Credential | Evidence of authentication or access rights | Password, API key, certificate, or token |
| Token | Value carrying claims/privileges, usually with expiration | Token/session or signing key depending on architecture |
| Certificate | X.509 document binding a public key to an identity and policy | Certificate renewal or rekey; may require revocation |

Some secrets are themselves credentials; some secrets contain key material. However, rotation operations differ:

- Replacing an API client secret typically requires generating a new secret at the authorization server, updating the client, and revoking the old secret.
- Replacing a KEK may require rewrapping DEKs wrapped by the old KEK.
- Replacing a DEK typically requires re-encrypting dependent data.
- Replacing a JWT signing key requires publishing the new public key before the signer switches to the new key.
- Replacing a password verifier may require user re-entry of the password or a reset flow.

Never treat every secret rotation as editing one line in a secret manager.

## 4. Static Secrets vs. Dynamic Secrets

**Static secrets** persist until replaced or revoked. Examples include long-lived API keys, database passwords, client secrets, and webhook signing secrets.

**Dynamic secrets** are provisioned on demand with a lease or short lifetime, typically bound to an identity and policy. Examples include lease-based database credentials, short-lived cloud tokens, or federated credentials.

| Characteristic | Static Secret | Dynamic Secret |
|---|---|---|
| Provisioning | Typically created by admins or automation | Created by provider per request and policy |
| Lifetime | Can be long or lack explicit expiry | Has TTL/lease |
| Rotation | Usually requires coordinating consumers and issuer | Can automatically re-issue/renew leases |
| Revocation | Call revoke/disable API or change value at issuer | Revoke lease or let lease expire per policy |
| Risks | Long-lived; hard to track copies | Depends on availability, clocks, lease renewal, and provider |
| Operations | Requires inventory and rotation schedules | Requires monitoring leases, renewals, expiration, and revocations |

Dynamic secrets reduce how long confidential values exist, yet do not eliminate management needs. Consumers must still handle refreshes, provider errors, clock skew, connection pools, and leases revoked before the workload stops using the secret.

## 5. Why Rotate Secrets?

Rotation limits how long a secret can be used after being exposed, copied, or becoming unnecessary.

Common triggers:

- Signs that a secret appeared in logs, repositories, tickets, or artifacts.
- Provider notification that a credential was impacted.
- Personnel, vendors, or workloads losing authorization.
- Secret exceeding its policy-defined lifetime.
- A secret shared among multiple consumers needing identity separation.
- Changes in the secret's scopes or privileges.
- Systems moving across environments, tenants, or trust boundaries.
- Provider requiring replacement of a client secret or API token.
- Dynamic secret losing a valid lease or being revoked.
- An incident leaving the trustworthiness of the secret unassured.

Rotation does not erase data already read or actions already executed with the old secret. Upon compromise, inspect access logs, abused privileges, affected data, sessions, and related secrets.

## 6. Secret Inventory and Ownership

Safe rotation is impossible without knowing which secrets exist and who uses them.

Each inventory record should include:

| Field | Purpose |
|---|---|
| Secret ID | Stable identifier, not the secret value |
| Secret type | API key, DB password, webhook secret, pepper, etc. |
| Owner | Responsible team or service |
| Issuer/provider | Where the secret is created and validated |
| Consumers | Workloads, jobs, regions, and deployments using it |
| Purpose/scope | Permitted operations and resources |
| Environment/tenant | Deployment boundary |
| Version | Active secret version |
| Created/last rotated | Lifecycle tracking |
| Expiry/rotation trigger | Conditions for replacement |
| Last used | Evidence consumers are still active |
| Revocation method | How to invalidate at the issuer |
| Recovery dependency | Related backups, DR, restore, or bootstrap flows |

Never record secret values in the inventory. Store references to the secret manager and non-sensitive metadata. Separate permissions to read secret values from permissions to view metadata to reduce exposure risk.

Secrets lacking an owner or clear consumers must be investigated before deletion. A secret appearing unused in daily traffic may still be used by cron jobs, DR, migration tools, or rarely executed recovery workflows.

## 7. Secret Versions and Lifecycle States

Secret managers typically support multiple versions of a secret. Distinguish a logical name/alias from immutable versions.

Example:

~~~~json
{
  "secretId": "payments/provider-api",
  "activeVersion": "v8",
  "versions": [
    {
      "version": "v7",
      "state": "VERIFY_ONLY",
      "createdAt": "2026-10-01T00:00:00Z"
    },
    {
      "version": "v8",
      "state": "ACTIVE",
      "createdAt": "2026-11-28T00:00:00Z"
    }
  ]
}
~~~~

Application-level states can include:

| State | Meaning |
|---|---|
| PREPARED | New version created but not yet distributed |
| DISTRIBUTED | Consumers granted read access to the new version |
| ACTIVE | Used for new operations |
| OVERLAP | Old and new versions temporarily accepted together |
| VERIFY_ONLY | Used solely for verification or limited reads |
| REVOKED | No longer accepted by issuer/provider |
| RETIRED | No longer active regularly, metadata retained for auditing |
| DESTROYED | Secret value destroyed per provider semantics |

This is an application-layer state model. Secret managers may use different state names or only provide enabled/disabled/version stages. Map provider semantics accurately.

**Deleting a version from a secret manager does not necessarily revoke the secret at the issuer.** If the API provider still accepts the old API key, deleting the record in the secret manager will not stop an attacker from using an earlier copy. Rotation must invalidate the secret where authentication occurs.

## 8. Secret Rotation vs. Cryptographic Key Rotation

This is a vital boundary in the key management module.

| Scenario | Secret Rotation | Key Rotation |
|---|---|---|
| Partner API key | Create new API key, switch client, revoke old key | Not necessarily involves key encryption |
| Database password | Change secret at database and update consumers | Does not necessarily change DEK/KEK |
| Webhook HMAC secret | Issue new shared secret, verifier accepts via overlap | Coordinates both signer and verifier; manages MAC key usage |
| KEK stored in KMS | Rotating only a secret reference may be insufficient | Must create key version and handle wrapped DEKs |
| DEK in an envelope | Replacing the secret blob can make data unreadable | Requires re-encryption or versioned DEK design |
| JWT signing key | Secret store holds private key reference or handle | Rekey and distribute new public key; keep old public key to verify |

When a secret is only a reference to a KMS key, rotating an alias does not prove key material changed. Record the true key ID/version and provider semantics.

If a secret is private key or symmetric key bytes, do not merely copy it into a new secret store entry and call that key rotation. Define key generation, key usage, cryptoperiod, key version, backup, revocation, and dependent data.

## 9. Rotation Policies by Secret Type

No single rotation cycle fits every secret. Policies should be based on threat model, privilege level, leak detection capability, rollout time, and revocation capability.

| Secret | Triggers or Policy Factors to Consider |
|---|---|
| API key | Compromise, privilege changes, vendor policy, age, and overlap |
| OAuth client secret | Provider policy, expiration, client rollout, and token/session lifetime |
| Database password | Secret policy, principal overlap, pool lifecycle, and job inventory |
| Webhook secret | Signer/verifier support for two concurrent versions, event retry windows |
| Cloud access token | Short TTL, federation, and lease renewal |
| Service bootstrap secret | Short lifetime, enrollment-only usage, revoked post-bootstrap |
| Password pepper | Dedicated key lifecycle, verifier migration, and password availability |
| KMS credential | IAM/workload identity, provider policy, recovery dependencies |
| HMAC shared secret | Coordinated version transition on both sides, verification windows, and replay controls |

A scheduled rotation cadence can serve as one control layer, yet does not replace event-driven rotation upon compromise. For short-TTL dynamic secrets, renewing a lease is a different mechanism from generating a new static secret on a schedule.

## 10. Preparing Before Rotation

Before creating a new secret, understand the impact of cutover.

Preflight checklist:

1. Identify the Secret ID and current version.
2. Identify the issuer validating the secret and the revocation API.
3. List consumers across services, regions, environments, cron jobs, and DR.
4. Identify whether consumers read secrets via SDK, environment, file mount, or sidecar.
5. Check cache TTLs and reload mechanisms.
6. Determine whether the issuer permits two secrets active concurrently.
7. Define the overlap window and deadline.
8. Verify permissions to create, distribute, and revoke.
9. Determine whether rollback is safe.
10. Establish metrics and success criteria.
11. Identify who approves rotation and who executes revocation.
12. Prepare an emergency plan if the old secret is already compromised.

If consumers or revocation methods cannot be identified, do not automatically delete the old version yet. Investigate dependencies and align with owners.

## 11. Standard Secret Rotation Workflow

~~~~mermaid
flowchart TD
    A[Inventory and preflight]
    B[Create new secret version]
    C[Store in secret manager]
    D[Grant access to consumers]
    E[Consumers load new version]
    F[Canary and verify operations]
    G[Monitor old/new usage]
    H[Revoke old secret at issuer]
    I[Verify old secret is rejected]
    J[Retire metadata and close audit]
    A --> B --> C --> D --> E --> F --> G --> H --> I --> J
~~~~

Required steps:

**Create:** generate the new secret via a random generator or trusted issuer. Never invent secrets from timestamps, unsuitable UUIDs, or guessable passwords.

**Store:** write the secret into the secret manager under a new version with least-privilege read policies and auditing.

**Distribute:** consumers receive permission to read the new version only when needed. Never send values over chat, email, or logs.

**Cutover:** consumers transition to the new version via controlled rollout.

**Verify:** test real operations, not merely that the secret manager returns a value.

**Revoke:** disable the old secret at the issuer once sufficient evidence exists and overlap ends. If the secret was compromised, revoke immediately per the incident plan.

**Close:** update inventory, audit records, version states, and verification results.

## 12. Overlap Windows and Dual-Secret Acceptance

An overlap window is the period during which both old and new secrets are accepted so consumers can transition.

For example, a webhook verifier can temporarily accept both secret `v7` and `v8`:

~~~~text
Signer                         Verifier
  |                               |
  |---- request + signature(v7) ->| Verify v7
  |                               |
  |---- request + signature(v8) ->| Verify v8
  |                               |
  |      deploy signer v8         |
  |                               |
  |---- request + signature(v8) ->| Verify v8
  |                               |
  |       revoke v7 at issuer     |
  |                               |
  |---- request + signature(v7) ->| Reject
~~~~

Overlap is safe only when bounded by time, scope, and termination criteria. If the old secret is exposed, continuing to accept it gives attackers extra time to exploit it. In that situation, prioritize revocation/containment rather than preserving overlap merely for rollout convenience.

Overlap is also not always feasible. Some issuers allow only one active client secret. You may need to create a second client identity, create a parallel database principal, or use a maintenance window.

## 13. Consumer Rollout, Caching, and Reloading

A secret manager may return the new version while consumers keep using the old value due to caching or process lifecycles.

Common delivery patterns:

| Delivery Method | Points to Watch |
|---|---|
| SDK/API call | Cache TTL, retries, rate limits, IAM, and provider outages |
| Environment variable | Usually read only at process start; requires restart/redeploy |
| Mounted file | Watch for file replacement, inodes, symlinks, and reload semantics |
| Sidecar/agent | Health, synchronization, caching, and version visibility |
| CSI secret volume | Driver refresh semantics and application reload |
| CI/CD injection | Artifact/log masking, build-time exposure, and deploy rollout |

Never assume updating a mounted file causes an application to reload automatically. Some runtimes read files only once at startup; some frameworks cache secrets in singletons or connection pools.

Workflows must verify:

- Consumers read the right version.
- New processes use the new secret.
- New requests/connections succeed.
- Scheduled jobs have been checked.
- All regions and replicas have transitioned.
- Consumers no longer cache the old secret past the deadline.
- Rollbacks do not restore a compromised secret.

## 14. Java Example: Fetching Secrets by Version

Applications should operate with secret references and a provider abstraction. The following example defines an interface to fetch a secret value from an implementation connected to a secret manager.

~~~~java
import java.util.Objects;

public interface SecretProvider {
    SecretValue read(String secretId, String version)
            throws SecretAccessException;

    record SecretValue(
            String secretId,
            String version,
            char[] value
    ) {
        public SecretValue {
            Objects.requireNonNull(secretId);
            Objects.requireNonNull(version);
            Objects.requireNonNull(value);
        }
    }

    final class SecretAccessException extends Exception {
        public SecretAccessException(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
~~~~

A real implementation must authenticate workload identity, restrict reads by secret ID/version, avoid logging response bodies, and handle timeouts/retries per the provider. Never build a mock implementation by hardcoding secrets in source code.

### Using a Secret in One Operation

~~~~java
import java.util.Arrays;

public final class ApiClientCredential {
    private final SecretProvider secretProvider;

    public ApiClientCredential(SecretProvider secretProvider) {
        this.secretProvider = secretProvider;
    }

    public void callProvider() throws Exception {
        SecretProvider.SecretValue secret =
                secretProvider.read("payments/provider-api", "v8");

        char[] value = secret.value();
        try {
            authenticateAndCall(value);
        } finally {
            Arrays.fill(value, '\0');
        }
    }

    private void authenticateAndCall(char[] secret) {
        // Pass the secret directly to the HTTP client authentication layer.
        // Never log it or convert it to a diagnostic string.
    }
}
~~~~

This snippet illustrates ownership of a `char` array and best-effort clearing. Some SDKs or HTTP clients may require a `String` or `byte` array and create internal copies; zeroing one array does not guarantee every copy on the heap disappears. Prefer provider/client APIs that keep secrets in controlled scopes and do not retain secrets longer than needed.

In production, versions should not be hardcoded arbitrarily in source. A control plane can update the active version reference after preparing and verifying the new version.

## 15. Java Example: Controlling Cutover by Version

The example below manages a reference to the active version. It does not store secret bytes and does not perform revocation at the issuer.

~~~~java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class SecretVersionPointer {
    public record Reference(String secretId, String version) {
        public Reference {
            Objects.requireNonNull(secretId);
            Objects.requireNonNull(version);
            if (secretId.isBlank() || version.isBlank()) {
                throw new IllegalArgumentException("Invalid secret reference");
            }
        }
    }

    private final AtomicReference<Reference> active;

    public SecretVersionPointer(Reference initial) {
        active = new AtomicReference<>(Objects.requireNonNull(initial));
    }

    public Reference current() {
        return active.get();
    }

    public boolean cutover(Reference expected, Reference prepared) {
        Objects.requireNonNull(expected);
        Objects.requireNonNull(prepared);

        if (expected.equals(prepared)) {
            throw new IllegalArgumentException(
                    "Prepared version must differ from active version"
            );
        }

        return active.compareAndSet(expected, prepared);
    }
}
~~~~

`AtomicReference` only protects state within a single JVM. Across multiple instances, a control plane or transactional store with versioning/compare-and-set is needed to prevent two controllers from switching the active version concurrently. Audit events and operation IDs are required to handle retries.

Never delete the old secret immediately after switching the pointer. First verify consumers, connections, caches, batch jobs, and issuer acceptance.

## 16. Dynamic Secrets and Lease Rotation

Dynamic secrets are typically issued with a lease. Consumers can renew the lease before expiration or request a new secret.

A simple lifecycle:

~~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> ISSUED
    ISSUED --> ACTIVE
    ACTIVE --> RENEWED: Renew lease
    RENEWED --> ACTIVE
    ACTIVE --> REVOKED: Revoke lease
    ACTIVE --> EXPIRED: TTL elapsed
    ISSUED --> REVOKED: Revoke before use
    REVOKED --> [*]
    EXPIRED --> [*]
~~~~

Consumers must handle:

- Lease ID and expiration.
- Renewal ahead of expiry by a safety margin.
- Retries with backoff and jitter.
- Clock skew between client and provider.
- Provider unavailability.
- Revoked leases.
- Expired credentials while old connections remain open.
- Issuing new credentials and switching connection pools.
- Purging expired credentials from caches.

Renewing a lease does not necessarily generate a new secret value. Some providers extend the same credential; some workflows must issue a new credential. Understand the exact semantics.

If the provider cannot renew, the consumer must fail per policy and never keep using an expired secret merely because an old connection still works.

## 17. Secrets in Webhooks and Shared Authentication

Webhooks commonly use a shared secret to generate an HMAC over the request body or signing input. Rotation requires coordinating sender and receiver.

A design with a version identifier:

~~~~json
{
  "eventId": "evt-2026-00421",
  "timestamp": "2026-11-28T10:30:00Z",
  "signatureVersion": "v8",
  "signature": "BASE64_OR_HEX_MAC"
}
~~~~

The verifier can look up secret version `v8` in its registry and verify the MAC. During overlap, it can temporarily accept `v7` and `v8`. However:

- Version identifiers are not secrets.
- Never trust a sender-chosen version outside an allowlist.
- Signing inputs must bind timestamps, method/path, or context per protocol.
- Enforce replay protection via timestamp windows, event IDs, or an idempotency store.
- Enforce a hard deadline to end overlap.
- After revocation, test that requests signed with the old secret are rejected.

With HMAC, both sides can compute MACs. Access to the shared secret must be restricted; never share one secret across multiple integrations when blast-radius isolation is needed.

## 18. Secrets Containing Key Material

A secret manager can store bytes of a symmetric key or private key. While convenient for some applications, this can blur the boundary between secret management and key management.

If a secret is a DEK/KEK/signing key:

- Record algorithm, purpose, key type, size, and version.
- Specify key generation and entropy source.
- Protect export, access, and backups under key policy.
- Restrict permitted operations: encrypt, decrypt, sign, verify, wrap, unwrap.
- Identify which ciphertexts or signatures depend on the key.
- Plan rewrap/re-encrypt/re-sign workflows upon rekeying.
- Retain old public keys if historical verification is required.
- Define retirement/destruction conditions after dependencies are resolved.

A new secret version is only a new stored entry. It does not automatically update ciphertexts encrypted with the old key. If keys are non-exportable in an HSM/KMS, consumers should use key handles or provider APIs instead of downloading raw key material.

## 19. Rotation with Secret Manager and KMS

Secret managers and KMS platforms can participate together while owning distinct responsibilities:

- The secret manager stores, versions, and distributes secret values.
- The KMS/HSM manages key material and executes cryptographic operations.
- IAM/workload identity decides who can read secrets or invoke key operations.
- External issuers/providers decide which secrets remain accepted.

A flow can proceed as follows:

~~~~mermaid
sequenceDiagram
    participant R as Rotation controller
    participant S as Secret manager
    participant I as Issuer/API provider
    participant C as Application consumer
    R->>I: Create secret v8
    I-->>R: New secret value + identifier
    R->>S: Store version v8
    S-->>R: Version reference
    R->>C: Publish active version reference
    C->>S: Read v8 using workload identity
    S-->>C: Secret v8
    C->>I: Authenticate using v8
    I-->>C: Success
    R->>I: Revoke v7 after cutover
    I-->>R: Revocation result
~~~~

Some providers generate the new secret inside the secret manager; some API issuers generate the credential first and then store the secret value. Ordering must ensure the secret value is never lost before durable storage succeeds. If an issuer returns a secret only once, the rotation controller must persist it securely before marking the operation complete.

Never treat a KMS alias or secret manager label as an immutable key version. Store immutable version IDs in ciphertext metadata or dependent records whenever historical data must be read back.

## 20. Emergency Rotation Upon Secret Exposure

When a secret is exposed, the priority is stopping continued use. Normal overlap may be inappropriate.

Reference runbook:

1. Identify the secret ID, version, issuer, owner, and scope.
2. Identify where the secret was exposed and the potential exposure window.
3. Revoke/disable the secret at the issuer or provider.
4. Revoke sessions/tokens issued with that secret if possible.
5. Generate a new secret via a trusted channel.
6. Update consumers and verify operations.
7. Hunt for copies in source history, CI/CD, logs, container images, backups, and local caches.
8. Inspect for unauthorized requests or actions prior to revocation.
9. Rotate related secrets that may have been exposed alongside it.
10. Update inventory, audit logs, and incident records.

Never simply remove a secret from a repository or logs and continue using it. Attackers may have already copied the secret. Removing traces does not invalidate the old credential.

## 21. Rollback and Safety Conditions

Rollback during rotation means reverting consumers to the previous version or restoring pre-cutover configuration. This is safe only if the old secret remains trustworthy and the issuer still accepts it.

Rollback is permitted when:

- The new secret is misconfigured but not compromised.
- The old secret has not been revoked.
- The issuer still accepts the old secret.
- Rollback does not violate policies or introduce a downgrade.
- Consumers and providers can revert consistently.

Never roll back when:

- The old secret was exposed.
- The issuer already revoked the old secret.
- The old credential belonged to offboarded personnel/vendors.
- The old secret is disallowed by policy or expired.
- An attacker could continue using the old secret.

If rollback is unsafe, fix consumers to use the new secret or issue another fresh version. Never re-enable a compromised secret to restore availability.

## 22. Automation and Concurrency Control

A rotation controller can automate discovery, creation, distribution, cutover, revocation, and auditing. However, it requires explicit operational properties.

| Property | Purpose |
|---|---|
| Idempotency key | Retries do not create unintended duplicate secret versions |
| Durable state | Restarts resume cleanly at the right phase |
| Compare-and-set | Prevents two controllers from cutting over simultaneously |
| Lease/lock | Coordinates rotation for a single Secret ID |
| Approval gate | Protects high-privilege secrets |
| Least privilege | Grants only required permissions for the exact secret |
| Rate limit | Prevents mass rotations from causing outages |
| Circuit breaker | Halts rollouts when error thresholds are exceeded |
| Observability | Tracks consumers and versions |
| Reconciliation | Compares control-plane state against actual issuer/provider state |

Never let a single controller hold read access to every secret and revoke access across the entire environment. Partition permissions by namespace, team, service, and operation.

If the issuer creates a new secret successfully but the secret manager write fails, the controller must enter a recovery state. It may need to retry saving securely or revoke the newly created secret if it cannot be persisted and no consumer received it. Never mark rotation complete until the secret value is stored and verified.

## 23. Auditing and Monitoring

Rotation requires evidence answering: who replaced the secret, which version, which consumers transitioned, and where the old secret was revoked.

Useful metrics:

- Count of secrets due or overdue for rotation.
- Count of secrets lacking owners or consumers.
- Count of rotations in each state.
- Time from PREPARED to ACTIVE.
- Consumer counts by version.
- Authentication success/failure rates by version.
- Last-used timestamp of old versions.
- Leases nearing expiration and renewal failures.
- Counts of retries, rollbacks, and emergency revocations.
- Secret versions rejected by issuers after cutover.
- Secrets residing in out-of-policy locations.

Audit events should record:

- Secret ID and version, never the secret value.
- Actor/workload and issuer/provider.
- Operation, purpose, and reason.
- Timestamps for creation, distribution, cutover, and revocation.
- Approval reference and rotation operation ID.
- Consumer coverage and verification outcomes.
- Error category and final status.

Never log raw secrets, `Authorization` headers, passwords, private keys, tokens, or plaintext. Never log hashes of secrets without a clear need and an assessment of offline guessing/correlation risks.

## 24. Testing Secret Rotation

Test suites should cover success, distribution failures, stale consumers, and provider outages.

| Test | Scenario | Expected Outcome |
|---|---|---|
| Happy path | Create `v2`, cut over, revoke `v1` | Consumers use `v2`; `v1` is rejected |
| Wrong version | Consumer requests a nonexistent version | Explicit rejection, no silent fallback |
| Stale cache | Consumer keeps `v1` after cutover | Detected via metrics and resolved within overlap |
| Issuer outage | Unable to create new secret | Halt rotation, preserve safe state |
| Secret store outage | Issuer creates `v2` but cannot persist | Controlled recovery/revocation; not marked complete |
| Consumer offline | Batch job has not run yet | Do not revoke before handling dependencies or deadline |
| Expired lease | Dynamic secret exceeds TTL | Consumer renews or fails per policy |
| Revoked lease | Provider revokes lease | Consumer stops usage and handles connections/sessions |
| Duplicate request | Controller retries same operation | Idempotent, no duplicate versions created |
| Concurrent rotation | Two controllers run simultaneously | One operation wins; the other reconciles |
| Compromised old secret | Old secret exposed | Urgent revocation, no rollback |
| Wrong tenant | Tenant A workload reads tenant B secret | Authorization rejects |
| Log inspection | Rotation fails and logs error | Zero secret values in logs |
| Rollback | New secret broken, old still safe | Reverted per policy and audited |
| Post-revoke test | Consumer sends old secret | Issuer rejects |

Run tests against provider sandboxes or dedicated test identities. Never use production secrets in unit tests, fixtures, or pipeline logs.

## 25. Real-World Scenarios

### Scenario A: Payment Provider API Key

A payment service uses API key `v4`. The provider permits two concurrent active keys. Operations generates `v5`, stores it in the secret manager, grants access to the payment service, and rolls out a canary.

After requests using `v5` succeed across all instances, cron jobs, and regions, operations monitors `v4` traffic during the overlap window. Once no legitimate consumers remain on `v4`, they revoke `v4` at the provider and run negative tests. Deleting `v4` in the secret manager is only cleanup; revoking at the provider is what prevents copies of `v4` from being used.

### Scenario B: Webhook Secret

A system receives webhooks from a partner. Sender and receiver must switch their shared HMAC secret together. The receiver deploys support for both `v6` and `v7`, after which the partner switches its signer to `v7`. Once retry windows and event queues finish draining, both sides stop accepting `v6`.

If `v6` is exposed, both sides coordinate early revocation, cancel related events/sessions, and inspect for forged requests. Do not extend overlap merely because unmanaged webhook retries remain.

### Scenario C: Database Secret in Kubernetes

A workload reads its database password from a mounted secret volume. The secret manager updated to a new version, yet the application only reads the file at startup. Running pods retain the old password in memory and connection pools.

The solution is implementing reload support or a controlled rolling restart: create a new pool, run health checks, shift traffic, and drain the old pool. Once all pods and jobs have switched, revoke the old password in the database.

### Scenario D: Service Dynamic Secret

A service receives database credentials on a 30-minute lease. It must renew before expiry, update pools when the provider issues fresh credentials, and handle lease revocation. If the service merely caches the password without tracking expiration, it can keep using invalid credentials or fail when opening new connections.

## 26. Operational Checklist

### Inventory and Policy

- [ ] Every secret has a Secret ID, owner, purpose, and issuer.
- [ ] Consumer inventory covers regions, batch jobs, and DR.
- [ ] Version IDs and lifecycle states exist.
- [ ] Clear classification as credential, token, shared secret, or key material.
- [ ] Triggers, overlap windows, expiration, and revocation methods are defined.
- [ ] Metadata read permissions are separated from secret value read permissions.

### Rotation

- [ ] Preflight consumers and issuer before creating a new version.
- [ ] New secret generated from a trusted source.
- [ ] Secret stored securely before distribution.
- [ ] Consumers read the correct version.
- [ ] Caches, file mounts, environments, and connection pools are handled.
- [ ] Telemetry proves consumers have transitioned.
- [ ] Overlap has a deadline and owner.
- [ ] Old secret is revoked at the issuer.
- [ ] Negative test confirms the old secret is rejected.

### Operations and Auditing

- [ ] Automation enforces idempotency and concurrency control.
- [ ] Provider outages never mark incomplete rotations as succeeded.
- [ ] Rollbacks never re-enable compromised secrets.
- [ ] Secret values are never logged or committed.
- [ ] Secrets lacking owners/consumers are investigated.
- [ ] Backup, restore, and bootstrap dependencies are tested.
- [ ] Audits log versions and actors without logging secrets.
- [ ] Runbooks exist for emergency rotation along with issuer contacts.

## 27. Self-Check Questions

**1. What is secret rotation?**

Replacing an active secret value with a new version, migrating consumers to the new version, verifying, and revoking the old secret at the issuer.

**2. Is a secret always a cryptographic key?**

No. A secret can be an API key, password, or token; only some secrets contain key material.

**3. Why is deleting an old secret from the secret manager insufficient?**

Copies may still exist and the issuer may still accept the old value. Revocation must occur where authentication happens.

**4. How do static secrets differ from dynamic secrets?**

Static secrets persist until replaced/revoked; dynamic secrets are typically issued with a lease and TTL.

**5. What is an overlap window?**

A bounded period during which both old and new secrets are accepted so consumers can transition.

**6. Should overlap be maintained when the old secret is exposed?**

No, if continuing to accept the old secret creates risk. Perform immediate containment and emergency revocation.

**7. Why are Secret IDs and version IDs needed?**

To identify secrets and immutable versions, supporting auditing, rollouts, and controlled rollbacks.

**8. Is an `active` alias an immutable version?**

No. An alias can point to different versions; store immutable version IDs whenever historical data must be reproduced or read.

**9. Do consumers reading secrets via environment variables auto-update when the secret manager changes versions?**

Usually no. Processes typically read environments only at startup; restarts or another reload mechanism are required.

**10. Why inspect connection pools when rotating a database secret?**

Pools may keep old connections while new connections need the new secret; create new pools, shift traffic, and drain.

**11. Does renewing a lease always generate a new secret value?**

No. Semantics depend on the provider; renewal may simply extend the existing lease.

**12. Who must coordinate during webhook HMAC rotation?**

Both the sender generating MACs and the receiver verifying MACs must transition versions under the same protocol.

**13. Does a new secret version automatically change the DEK inside ciphertexts?**

No. If a secret holds a DEK, handle dependent ciphertexts per key lifecycle, usually via re-encryption.

**14. What might rotating a secret containing a KEK require?**

Rewrapping dependent DEKs and retaining old KEK versions as long as needed for recovery.

**15. When is rolling back to an old secret forbidden?**

When the old secret is compromised, revoked, expired, or disallowed by policy.

**16. How does idempotency help a rotation controller?**

Prevents retries from creating multiple secret versions or repeating cutover/revocation unintentionally.

**17. What if the provider creates a new secret but the secret manager fails to save it?**

Rotation must enter a recovery state, retry saving, or revoke the newly created secret per policy; never mark it complete.

**18. Should secret values be logged to debug authentication errors?**

No. Log only Secret ID/version, operation, issuer, and appropriate error category.

**19. Do dynamic secrets eliminate rotation completely?**

No. They shorten lifetimes, yet still require lease renewal, revocation, consumer reloads, and provider outage handling.

**20. When is secret rotation considered complete?**

When consumers use the new version, the issuer has revoked the old version, negative tests confirm the old secret is rejected, and audit evidence is saved.

## 28. References

- NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management: key lifecycle and cryptoperiod when secrets contain key material.
- NIST SP 800-63B-4 — Digital Identity Guidelines: Authentication and Authenticator Management.
- OWASP Secrets Management Cheat Sheet — inventory, storage, rotation, and access control for secrets.
- RFC 2104 — HMAC: Keyed-Hashing for Message Authentication.
- RFC 6749 — The OAuth 2.0 Authorization Framework: client authentication and client credentials.
- RFC 7517 — JSON Web Key (JWK), related to public key distribution for token verification.
- Official documentation of the deployed secret manager, cloud provider, database engine, and identity provider; specifically regarding versioning, leases, caching, revocation, and automatic rotation.
