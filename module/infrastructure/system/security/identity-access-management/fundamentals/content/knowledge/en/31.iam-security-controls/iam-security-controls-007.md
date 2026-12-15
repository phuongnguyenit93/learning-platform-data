# Credential rotation: controlled credential replacement

## 1. What problem does credential rotation solve?

**Credential rotation** is the process of replacing an active credential with a new one, transitioning relevant parties to the new version, and terminating usability of the old version according to policy.

Credentials can include passwords, API keys, client secrets, workload key pairs, or certificates tied to private keys. In IAM systems, certain other secrets also require their own replacement lifecycle, such as token signing keys or MFA enrollment secrets.

The goal of rotation is to control the age, distribution, and revocation of credentials. If a secret was copied without detection, terminating the old version's validity limits how long that version remains usable.

However, rotation does not automatically guarantee the new secret will not be stolen. If secrets continue to be logged, stored in source code, or delivered to a compromised machine, changing values repeatedly will not address the root cause.

End-to-end example: the `report-exporter` service uses a credential to read contract data for An Binh's reporting. That credential is used across multiple service deployments. Changing the value in the secret store is only one step; it is necessary to ensure deployments pick up the new value and the old value is actually rejected.

## 2. Distinguishing rotation, renewal, revocation, and rehashing

| Concept | Meaning | Distinction to note |
| --- | --- | --- |
| Rotation | Transitioning to a new credential or key version | Must have an end point for using the old version |
| Renewal | Extending or re-issuing the validity period | If using the same secret or private key, that secret has not been replaced |
| Revocation | Terminating usability | Can occur immediately without waiting for a replacement to be ready |
| Password rehashing | Recomputing hash values when password storage settings change | Does not mean the user has a new password |
| Renaming or versioning | Changing a management label | Does not create a new secret if secret material is unchanged |

For example, issuing a new certificate with the same private key can extend validity of the certified identity, yet does not eliminate the risk of a compromised old private key.

Similarly, putting a new API key into a newly named configuration variable does not complete rotation if the old key can still call the API indefinitely.

Rotation also does not equal revoking all permissions. A subject can keep the same duties while using a new credential. Conversely, when a subject is no longer authorized to operate, merely changing secrets while leaving permissions intact for an unauthorized party is insufficient.

## 3. Identifying the exact type of information to replace

A single procedure should not be applied uniformly to all credential types.

| Type | Using or verifying parties | Replacement considerations |
| --- | --- | --- |
| User passwords | Users and password verification system | Changing a password does not automatically terminate all issued sessions or tokens |
| API keys, client secrets | Integrations or workloads and receiving services | Must update all consumers and bound the acceptance window for the old key |
| Database credentials | Applications, drivers, and database servers | Open connections may have a different lifecycle from new authentications |
| Workload private keys and certificates | Workloads and identity verifiers | Must account for key provisioning, certificates, and trust distribution |
| Token signing keys | Issuers and signature verifiers | Signed tokens and verification key caches affect transition duration |
| Refresh tokens | Clients and token-issuing system | Can rotate per use and detect reuse by design |
| MFA method secrets | Users, devices, and authentication system | Requires re-enrollment flow, user verification, and revoking the old method |

Short-lived credentials also need lifecycle management. Automatically issuing a new credential before the old one expires can be part of rotation, yet must still check re-issuance conditions and invalidation of the old version.

An automatically managed credential does not inherently carry fewer permissions. Limiting permissions and limiting lifetime are complementary controls.

## 4. Starting with inventory and owner identification

Before replacing a secret, you need to know who it serves and what depends on it.

A management record may include:

```text
credentialId: cred-report-exporter
principalId: workload-report-exporter
purpose: read data for reporting tasks
environment: production
scope: granted resource scope
owner: reporting operations team
currentVersion: version-12
consumers: registered deployments and jobs
rotationState: STABLE
```

Questions to answer:

- Who has permission to create, read, distribute, activate, and revoke?
- Where is the credential stored?
- Which services, deployment regions, or scheduled jobs use it?
- Do consumers reload secrets dynamically or read them only at startup?
- Does the verification system accept two versions simultaneously?
- Are there connections, sessions, or tokens outliving authentication?
- How do we know the old version is no longer in use?
- If transition fails, how far can we roll back safely?

A job running only at month-end may not appear in observations over the past few hours. Do not deduce that "no usage observed" always means "no consumers exist".

A secret without an owner or clear purpose is a governance issue to resolve, not a reason to skip rotation indefinitely.

## 5. Controlled replacement lifecycle

An illustrative lifecycle for a workload credential:

```text
STABLE
  -> PREPARED
  -> DISTRIBUTED
  -> SWITCHED
  -> VERIFIED
  -> RETIRED
```

| State | Required evidence |
| --- | --- |
| `STABLE` | Current version serves its intended purpose |
| `PREPARED` | New version is created, protected, and bound to the right identity and permissions |
| `DISTRIBUTED` | Authorized consumers have a way to receive the new version |
| `SWITCHED` | Consumers begin using the new version |
| `VERIFIED` | Mandatory consumers operate with the new version per criteria |
| `RETIRED` | Old version is no longer accepted within the defined scope |

These are illustrative workflow states, not a mandatory product schema.

The most important checkpoint is not confusing `DISTRIBUTED` with `RETIRED`. Updating a secret store does not prove that every process has read the new value or that verifiers have stopped accepting the old version.

If risk is detected during transition, move into incident handling or an explicit error state. Do not leave a rotation stalled in dual-acceptance mode without an expiration deadline and an accountable owner.

## 6. Generating and distributing the new credential

### 6.1. Generate an independent secret

The new credential must be generated using a generator appropriate for the credential type. For random secrets, use a cryptographic random source; do not modify secrets by incrementing a number, adding a timestamp suffix, or tweaking predictable characters.

A new key must genuinely be a new key if the goal is replacing key material. Changing a certificate, key name, or metadata while keeping the same private key does not satisfy that goal.

### 6.2. Preserve exact identity and permission scope

The new version must be bound to the right principal, tenant, environment, and intended purpose.

Do not grant broader permissions merely to avoid errors during transition. For example, replacing database login info for `report-exporter` should not turn a read-only workload into a database administrator account.

Compare effective permissions, not only role names. Inherited permissions, conditions, and resource restrictions can affect outcomes.

### 6.3. Distribute through protected channels

Consumers should receive only credentials they are authorized to use, via authenticated, access-controlled mechanisms.

Do not send secrets in URLs, logs, audit records, or inappropriate support channels. Manually copying secrets into multiple files makes replacement hard to control and hard to prove the old version was eliminated.

If using a secret store, protect both permission to read secrets and permission to update versions. Someone able to alter the active version can cause applications to use credentials under their control.

### 6.4. Resolving identity to fetch secrets

Workloads need an initial way to authenticate to fetch new credentials. If that method is another static secret, that secret also needs lifecycle management.

Environment workload identity mechanisms can be used where appropriate, yet you must still restrict which principal may read which version. Moving secrets into a managed store does not automatically solve all access control to the store.

## 7. Cutover and overlapping acceptance windows

### 7.1. When the system supports two versions

A common pattern:

1. Create the new credential.
2. Allow verifiers to accept both old and new versions within the transition scope.
3. Switch consumers to the new version.
4. Verify operation and usage of each version.
5. Stop accepting the old version before the defined deadline.
6. Re-verify that the old version is rejected.

An overlapping acceptance window helps prevent disruption, yet it is also a window during which the old version remains usable. You need a deadline, completion criteria, and a plan for unmigrated consumers.

If the old version is suspected compromised, continuing to accept it to maintain availability must be evaluated under incident response; do not mechanically apply the normal transition procedure.

### 7.2. When only one credential is active

Some systems do not support holding two secrets for the same subject. In that case, you may need coordinated change timing, configuration reloads, connection refreshes, or a controlled maintenance window.

If creating a replacement principal, define the exact identity, permission scope, auditing, and how to revoke the old principal. Do not create a second broad-permission account and forget the first one.

Do not promise "zero-downtime rotation" when verifiers and consumers lack mechanisms supporting it.

### 7.3. Caches and connections have separate lifecycles

Consumers may cache secrets, keep configuration in memory, or maintain connection pools. Updating a value in the secret store may affect only the next load.

Verify all of the following:

- Do new connections authenticate with the new credential?
- Must existing connections be terminated or re-authenticated?
- Can an old deployment restart and read a retired credential?
- Do infrequently run jobs receive the new version?
- How far across deployment regions has state updated?

Changing a database password does not necessarily strip access from open connections immediately. This behavior depends on the system and configuration, so evidence of the actual revocation path is required.

## 8. Token signing keys need a different transition flow

For signing keys, the issuer holds the private key to sign, while recipients use appropriate verification keys to check tokens.

A normal key change flow may include:

1. Prepare a new key with a distinct version identifier.
2. Distribute new verification material to authorized recipients.
3. Ensure recipients recognize the new key.
4. Begin signing new tokens with the new key.
5. Maintain verification capability for old tokens within policy limits.
6. End acceptance of the old key once conditions are met.

Account for old token lifetimes, key caches, distribution latency, and each recipient's update mechanism.

A key identifier helps locate the right key in an accepted key set; it is not by itself proof of trust. Recipients should not accept an arbitrary key source merely because a token points to that source.

If an old signing key is compromised, someone holding the key can forge tokens that look valid to parties still trusting that key. Merely switching to sign new tokens with a new key does not reject forged tokens under the old key. You need a plan to remove trust in the old key and handle affected sessions or tokens per the scenario.

Data encryption keys have different retention requirements from authentication keys. Historical data may still need old keys for decryption, even while encrypting new data with those keys is disallowed. Do not apply a "delete all old keys immediately" rule to every key type without examining data recovery and retention policies.

## 9. Passwords, MFA, and refresh tokens have distinct characteristics

### 9.1. User passwords

When changing a password, the system must verify who is authorized to change it, protect the change or recovery flow, and store password verification values via an appropriate mechanism.

Changing a password is not changing the hash algorithm or generating a new salt for the same password. Nor should you adopt a dual-password acceptance window merely because that pattern is convenient for workload API keys.

When handling suspected account takeover, examine login sessions, tokens, recovery methods, and MFA. If an attacker added another recovery method, changing the password alone may not block returning to the account.

Deciding when to require password changes must rely on policies matched to account type, risk signals, and authentication method; do not deduce that every credential type must follow the same periodic rotation schedule.

### 9.2. MFA method secrets and recovery codes

Replacing an MFA method's secret may require re-enrolling a device or method. This flow must ensure the rightful user performs it and old methods are invalidated as needed.

A compromised recovery code does not become safe merely because the user changed their password. If issuing a new set of recovery codes, define usability of the old set and send appropriate notifications.

### 9.3. Refresh token rotation

In a refresh token rotation design, each token exchange can return a new refresh token and terminate reuse of the previous token according to system rules.

This is a per-use mechanism, distinct from an operations team periodically replacing an API key.

Concurrent requests, lost responses, retries, and reuse detection for old tokens must be handled properly. If reuse detection and revocation of the associated token family exist, that scope and behavior must be clearly defined; do not merely delete one record while leaving another token-issuing path unexpectedly active.

## 10. Planned rotation vs. incident rotation

| Aspect | Planned | When compromise is suspected |
| --- | --- | --- |
| Immediate goal | Lifecycle management and controlled replacement | Block unauthorized use and regain control |
| Dual acceptance | Can be used if supported and bounded | Must assess risk of continuing to accept old version |
| Execution order | Can prepare and verify before revocation | May require immediate revocation, accepting disruption |
| Rollback to old version | Only if still safe and controlled | Never restore a credential considered compromised |
| Additional work | Confirm consumers and revoke | Investigate leak source, prior access, and persistence mechanisms |

During an incident, inspect the distribution path for the new credential. If receiving machines or secret store admin accounts are controlled by an attacker, new credentials can be leaked immediately upon creation.

Also identify permissions or credentials derived from the old credential: issued tokens, newly created accounts, new integration keys, or policy changes. Replacing the initial credential does not automatically undo those changes.

Revoking an access token or key cannot reclaim data already downloaded earlier. Rotation is part of containment and recovery, not an operation that erases past consequences.

## 11. Automating with clear states and criteria

The following pseudocode illustrates replacing a workload credential when the verifier supports controlled transition:

```text
function rotateCredential(credentialId):
    plan = loadAuthorizedRotationPlan(credentialId)
    requireNoConflictingRotation(plan)

    newVersion = prepareIndependentCredential(
        principal = plan.principal,
        allowedScope = plan.approvedScope
    )

    storeProtectedVersion(newVersion)
    configureVerifierForControlledTransition(plan, newVersion)
    publishVersionToAuthorizedConsumers(plan, newVersion)

    observations = collectConsumerTransitionEvidence(plan, newVersion)

    if not requiredConsumersMeetTransitionCriteria(observations):
        recordIncompleteRotation(plan, observations)
        applyApprovedFailureProcedure(plan)
        return INCOMPLETE

    stopAcceptingOldVersion(plan.oldVersion)
    verifyOldVersionIsRejected(plan.oldVersion)
    verifyNewVersionStillWorksWithinScope(newVersion)

    recordRotationCompleted(plan, newVersion)
    return COMPLETED
```

The `applyApprovedFailureProcedure` function must not be interpreted as always re-enabling the old version. It must consider whether the old version remains safe, transition deadlines, and approved limits.

Automated workflows must tolerate mid-execution interruption:

- Record the created version and completed steps.
- Use a run identifier or equivalent mechanism to avoid creating infinite new credentials on retry.
- Prevent two rotation runs from modifying the active version simultaneously without coordination.
- On resume, inspect actual state at verifiers and consumers.
- Separate provisioning errors, distribution errors, and revocation errors for proper handling.

If the revocation step fails, do not report completion merely because consumers can use the new version. Status must show that the old version is still accepted and who must handle it next.

## 12. Completion evidence and audit

A rotation should produce sufficient evidence for both successful transition and termination of the old version.

Example secret-free audit event:

```json
{
  "eventType": "CREDENTIAL_ROTATION_COMPLETED",
  "credentialId": "cred-report-exporter",
  "principalId": "workload-report-exporter",
  "oldVersionId": "version-12",
  "newVersionId": "version-13",
  "environment": "production",
  "oldVersionAcceptance": "DISABLED",
  "rotationRunId": "rotation-88",
  "result": "SUCCESS"
}
```

Depending on the system, add the initiating user or workload, approvals, timestamps, migrated consumers, and revocation verification results.

Recording credential values is unnecessary to prove rotation occurred. Writing the new secret into audit logs creates another place that must be protected and rotated.

Useful operational signals include:

- Credentials approaching expiration without a replacement plan.
- Runs stalled in the transition phase.
- Consumers still authenticating with the old version.
- Old versions still accepted past the deadline.
- Credentials without an owner.
- Authentication error spikes after version switching.
- Requests reusing revoked credentials.

Monitoring must distinguish "not seen used recently" from "rejected at all verifiers in scope". Those two pieces of evidence are not equivalent.

## 13. Pre- and post-replacement testing

| Scenario | What to confirm |
| --- | --- |
| New credential invokes valid action | Authenticates successfully within exact scope |
| New credential invokes out-of-duty action | Does not receive broader permissions |
| Old version used after transition ends | Rejected at relevant verifiers |
| A consumer has not reloaded configuration | Detected before reporting completion |
| An infrequently run job reaches its schedule | Has a way to receive the new version, not relying on the retired secret |
| Rotation process interrupted and retried | Resumes at the right state without creating infinite versions |
| Two rotation runs execute concurrently | Does not corrupt active version or revoke the wrong one |
| Old connections or sessions still exist | Behavior matches defined revocation policy |
| Revocation step encounters an error | Does not report full success |
| Old signing key removed from accepted set | Tokens using that key cease to be trusted outside policy |
| Old credential considered compromised | Failure procedure does not automatically re-enable it |
| Secret store or logs inspected | Secret values do not appear in unnecessary observability data |
| Wrong tenant or environment updated | Does not switch or grant permissions outside plan |

Beyond authentication checks, verify actual data and tasks. A service might authenticate successfully with a new key while running with broader permissions or pointing to the wrong environment.

## 14. Applying to An Binh's report-exporter

The operations team identifies all deployments and jobs using `version-12`, confirms the workload only needs to read reporting data within its granted scope, and prepares `version-13` with matching permissions.

If the receiving service supports two versions, the team opens a bounded transition window, lets consumers load the new version, and confirms each consumer group operates properly. Connections and jobs retaining old state are handled according to their lifecycles.

Next, the team stops accepting `version-12`, retests to confirm the old version is rejected, verifies the new version still performs its intended task, and records audit logs using version identifiers.

If `version-12` is discovered compromised mid-process, the team switches to incident containment, investigates the leak source, and does not use rolling back to the old secret as a routine recovery method.

Credential rotation is complete when the new version is used with the right identity and permissions, the old version's validity ends per policy, and operational evidence confirms both.
