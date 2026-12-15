# Secondary credential storage for break-glass

## Lesson objectives

In Privileged Access Management (PAM), credentials are normally managed via a vault and standard provisioning workflows. When the vault, IdP, or a dependent component is unavailable, an organization may still need an emergency access path to recover systems.

**Secondary stored credentials** are credentials or recovery materials held via an additional mechanism with a dedicated break-glass purpose and lifecycle. They must be sufficiently available when needed yet protected so they do not become an uncontrolled standing access path.

After this lesson, you will be able to:

- Distinguish vault backups, credential copies, and independent emergency credentials.
- Analyze dependencies across storage location, decryption keys, identities, and access paths.
- Design custody rights, retrieval rights, and two-person controls where appropriate.
- Manage versions and updates after credential rotation.
- Execute usage, revocation, and readiness-restoration procedures.
- Verify usability without writing secrets into records.

Account names, states, durations, and data models in this lesson are illustrative. They are not a specific product's configuration or universal requirements for every organization.

## 1. “Having a copy” differs from “being able to recover”

Suppose an emergency admin password is encrypted and stored outside the primary vault. When the vault suffers an outage, operations need to open that copy.

However:

- The decryption key can only be fetched through the failing vault itself.
- Signing in to the copy's storage requires the disconnected IdP.
- The password in the copy became stale after the latest rotation.
- The target account was disabled, and re-enabling it depends on the failing system.
- The custodian of recovery material cannot be reached.

The copy exists, yet the recovery path does not work.

A sound design must check the entire path:

```text
Accountable person
    -> Verify and authorize break-glass activation
    -> Access secondary storage
    -> Obtain required material/keys
    -> Retrieve valid, current credential
    -> Have source and access path to asset
    -> Authenticate and recover within scope
    -> Revoke, rotate, and re-establish readiness
```

If a required step depends on the component being recovered, a circular dependency may arise.

## 2. Distinguishing three common models

| Model | What is stored or prepared | Strengths | Limitations to evaluate |
|---|---|---|---|
| Vault system backup or replica | Data and config needed to restore the vault | Supports platform recovery | May need infrastructure, keys, and restore time before secrets are readable |
| Secondary copy of the same credential | One credential held in an additional location | Can access secret when primary path fails | Must always know which version remains valid at the target |
| Dedicated emergency credential | Account, key, or method prepared specifically for break-glass | Can reduce dependencies on primary flow | Adds identities/privileges that must be protected and reviewed |

Models can be combined, but they should not all be called the same solution.

A replica in another region may still share IAM, keys, admin accounts, or a control plane. A different physical location does not automatically prove independence against every failure mode.

Nor is a dedicated credential inherently safer. If overly broad, unmonitored, and unverified, it becomes an extra point of weakness.

### 2.1. Backups do not replace immediate access plans

An encrypted backup may satisfy vault data recovery goals yet fail to meet immediate emergency credential retrieval timelines.

Clearly state whether the plan requires restoring the whole system, reading a pre-prepared artifact, or using a separate identity already accepted at the target.

### 2.2. Emergency credentials must be accepted by the target system

A carefully stored secret string creates no access if the account does not exist, the public key is unregistered, or target policies block that method.

Conversely, a disabled account may be useless if the only person authorized to enable it needs the very sign-in path that was lost.

Account settings and activation conditions must be tested under incident scenarios, not just normal conditions.

## 3. Dependency analysis by failure scenario

### 3.1. Layers to examine

| Layer | Question |
|---|---|
| Identity | Who may receive the credential, and how are they verified when the primary IdP is down? |
| Storage | Is it accessible if primary networks, regions, or service accounts are unavailable? |
| Decryption key | Is the key source sufficiently independent for the scenario under review? |
| Device | Is there a suitable admin source to open the artifact and perform the work? |
| Network and console | Does the path to the asset depend on a failing gateway? |
| Target | Are the account, certificate, key, and auth policy still accepted? |
| People | Are custodians and approvers available as planned? |
| Evidence | If primary logging is unavailable, how is activity recorded and preserved? |

“Independence” must be tied to a scenario. A secondary store may survive a single-region outage yet fail if an IAM administrator is compromised.

### 3.2. Availability incidents differ from compromise incidents

If the goal is handling an IdP disconnect, a prepared separate auth path can help.

If IdP or vault compromise is suspected, evaluate the trustworthiness of related data, keys, accounts, and copies. Do not restore or reuse everything from a suspected path assuming it is clean.

Plans should distinguish these scenarios along with who has authority to decide which recovery path may be used.

### 3.3. Do not create a default open path

Break-glass does not mean anyone can use a backup password whenever normal sign-in fails.

Activation criteria, assets, accountable owners, scope, duration, and access closure are required. A single connectivity error does not automatically grant extra authority.

## 4. Choosing the scope of secondary credentials

It is not necessary to copy every organizational secret. Doing so increases the surface to protect and maintenance overhead.

Start from specific recovery objectives:

- Restoring an identity component.
- Accessing the management platform needed to fix the vault.
- Reaching a console or network device in a defined scenario.
- Opening a path to a minimal asset set to restore critical services.

Each item should have an owner, rationale, privilege scope, and usage conditions.

### 4.1. Different credential types back up differently

| Material type | What to understand |
|---|---|
| Password | Can change at target; secondary copy must be updated |
| Private key | Secret material must be protected; know which assets accept it |
| Certificate | Must consider private key, certificate expiry, and trust status |
| Recovery code | May be single-use or invalidated after generating a new set |
| Physical authenticator | May need a separately registered backup method |
| Decryption key or recovery material | Unlocks data; not necessarily a target sign-in credential |

A copy of a public certificate does not replace a private key. A hardware-bound non-exportable key cannot be “backed up” by saving its public part; a platform-supported backup option is needed.

Do not apply the same export and storage method to every credential type.

### 4.2. Reducing blast radius

Where possible, separate credentials by asset or recovery scope. One secret unlocking the entire infrastructure carries severe consequences if exposed.

Emergency accounts need sufficient capability for the defined objective, not out-of-scope permissions merely for convenience. Cases requiring very high privileges must be identified and protected proportionally.

## 5. Storage, encryption, and custodians

### 5.1. Secondary electronic storage

An electronic store must be evaluated for access control, encryption, key management, monitoring, and usability during primary component outages.

Do not assume “encrypted” is enough. Answer:

- Who can obtain the ciphertext?
- Who can use the decryption key?
- Are both permissions combined into one easily compromised identity?
- Does the key depend on the failing IdP, vault, or region?
- Is there a way to verify artifact provenance and version?
- Who can modify, delete, or swap it with another copy?

Use properly governed cryptographic mechanisms and tools rather than inventing encryption algorithms or manual password-splitting rules.

Hashes help verify data against a trusted baseline. They do not protect secret confidentiality or prove provenance if the baseline itself is altered.

### 5.2. Offline or physical material

Some plans use encrypted artifacts on managed media or sealed physical material at appropriate locations.

Controls needed:

- Authorized holders and retrievers.
- Locations, access conditions, and contingency when a location is unavailable.
- Tamper-evident seals, package IDs, and handover history.
- Version, update date, and readiness status.
- Opening procedure via a trusted device.
- Post-use replacement or handling procedure.

Seals help detect some physical tampering; they do not guarantee the secret was never copied. Nor is a USB drive or encrypted file inherently safe if opened on a compromised machine.

Do not send photos of secret packages, recovery codes, or decryption keys over normal messaging channels “as a backup.”

### 5.3. Dual control and cryptographic secret sharing

There are two distinct concepts:

- Two people must participate in the decision or action to retrieve a credential.
- Material is split via a cryptographic threshold scheme requiring a quorum of shares to recover.

A two-person procedure does not turn into cryptographic secret sharing on its own. Conversely, assembling enough cryptographic shares does not prove the retriever is authorized to use the secret.

If using a threshold scheme, use an evaluated solution with managed share holders, share rotation, and drills. Do not split a password string into chunks and assume equivalent protection.

Also consider availability: if a tiny group holds shares and all are absent, the emergency path may become unusable. Backup plans must be designed while preserving accountability and limits.

### 5.4. Separate storage administration from usage rights

Storage system operators do not necessarily need to view every secret value. Break-glass approvers do not necessarily need standing custody of credentials.

Assess indirect rights such as reassigning roles, altering key policies, or reading snapshots. UI separation is insufficient if one person retains full control at the underlying layer.

## 6. Versioning and synchronization after rotation

This is where backup plans most easily become invalid.

### 6.1. A copy accurate at creation may be wrong at use

Suppose a password is changed from version 17 to 18 at the target. The primary vault updates, while the secondary copy remains at version 17.

If the target no longer accepts version 17, the secondary copy fails recovery even though the file opens cleanly.

Backup frequency or a generic RPO target does not prove a credential is valid. Actual state per item and how that credential changes must be tracked.

### 6.2. Metadata does not contain secret values

```yaml
secondary_credential_record:
  record_id: BG-REC-142
  target_reference: recovery-target-07
  account_reference: emergency-account-02
  credential_type: password
  credential_version: 18
  storage_package_reference: sealed-package-309
  key_custody_reference: custody-plan-12
  owner_reference: identity-recovery-team
  authorized_use: restore_identity_service
  updated_at: "2026-12-08T16:30:00+07:00"
  validation:
    checked_version: 18
    checked_at: "2026-12-08T16:45:00+07:00"
    evidence_reference: validation-evidence-901
  readiness_status: validated
```

This sample only describes the record. Never put the password into metadata or validation evidence.

The `validated` status needs basis. Matching version numbers across two records does not prove the target accepts the credential; verification must match credential type and platform.

Point-in-time validation also does not guarantee the credential remains valid indefinitely afterward.

### 6.3. Rotation is a chain that can partially fail

Many environments lack atomic transactions spanning the target, primary vault, and secondary store.

Define states such as:

| Observed state | Meaning |
|---|---|
| Target and expected stores hold same verified version | Evidence of readiness within test scope |
| Target changed, secondary store not yet updated | Secondary copy may be unusable |
| Artifact updated but not yet verified | Insufficient evidence to mark ready |
| Unknown whether target change succeeded | Must reconcile before retrying or proceeding |
| Older update job arrives after newer version | Risk of overwriting with stale data |

Procedures must protect candidate material, persist state reliably, check versions, and handle failures. Do not let a retry job overwrite a new version with an old one.

If the platform supports two keys or methods active concurrently during transition, a bounded overlap window can be designed. Do not assume every account supports two simultaneous passwords.

If secondary updates fail after the target changed, reflect degraded readiness, assign an owner, and apply the designed recovery plan. Do not mark “rotation completed” as if every copy works.

### 6.4. Dedicated credentials have their own lifecycles

A dedicated emergency account may not rotate secrets on the same cadence as daily accounts. That does not mean rotation or checks are unnecessary.

Track certificate expiry, auth methods, account status, policy changes, custodians, and material exposure. Upon use or suspected exposure, handle according to credential type and platform revocation capability.

Do not keep old passwords valid indefinitely just to avoid updating artifacts.

## 7. Retrieval and usage procedure during break-glass

### 7.1. Confirm the situation

Record the failing component, recovery objective, scope, and authorizing person. Verify the operator via a prepared channel, even when normal communication tools are down.

Someone claiming to be an admin over the phone is insufficient to receive credentials.

### 7.2. Retrieve the right artifact

Verify target, account, version, and status. Custodians record who retrieved it, reason, timestamp, and incident ID per procedure.

If the artifact shows anomalies or unverified provenance, handle per plan rather than trusting it blindly due to urgency.

### 7.3. Open from a suitable source

Use authorized devices and tools. Do not decrypt on a daily machine suspected compromised, put secrets into chat tools, or leave them in command history or tickets.

Credentials should only be accessed by those needing to use them. If session establishment without secret disclosure works in the incident scenario, evaluate that option.

### 7.4. Execute within scope

Prioritize minimum necessary recovery actions. Do not use a break-glass event to perform unrelated tasks.

If PAM or primary session recording is down, apply authorized alternative recording and protect the data. Do not describe a session as fully recorded if that evidence does not exist.

### 7.5. Verify and close

Confirm the system recovered per criteria, terminate sessions, and handle temporary privileges. Record actual changes, still-running tasks, and incomplete items.

A closed ticket does not revoke credentials or end created sessions.

## 8. Post-use: closing privileges and re-establishing readiness

A break-glass event is not finished just because the service works again. Accessed or used credentials must be handled per policy.

### 8.1. Actions to consider

- Terminate created sessions, tokens, or grants.
- Rotate passwords or revoke used material where appropriate.
- Replace consumed recovery codes and verify the new set.
- Update secondary artifacts to the currently valid version.
- Check accounts, keys, or tasks created during recovery.
- Confirm storage, keys, and custodians have returned to required states.
- Review evidence and exceptions.

Credential type dictates specific actions. A physical authenticator does not follow the same replacement flow as a password; an exposed key may need replacement and revocation everywhere it is accepted.

Rotation must also consider dependencies. Do not change a shared service credential without knowing how to update and verify consumers.

### 8.2. Do not equate changing a secret with ending sessions

An authenticated session may remain valid after a password change, depending on platform and mechanism. Tokens, session keys, or target processes may need separate handling.

Execution evidence is required, not just confirmation that “the password changed.”

### 8.3. Post-incident readiness state

The lifecycle can be represented as follows:

```text
Prepared and verified
        |
        v
Issued for emergency situation
        |
        v
In use / accessed
        |
        v
Revoked and handled post-use
        |
        v
Artifact updated + re-verified
        |
        v
Returned to ready state
```

If new artifacts are unverified or credential handling is unfinished, status must reflect that. Do not reset to “ready” just because the incident ticket closed.

## 9. Practice scenario: vault inaccessible

### 9.1. Context

An identity component fails and the primary vault cannot be accessed via normal flows. The recovery team needs to enter the console of a platform defined in the plan.

The organization prepared a dedicated emergency account for this goal. Related material is stored secondarily using a tested method, with custodians and verification paths not wholly dependent on the failing IdP.

This illustrates a scenario, not a recommendation to create a shared account with organization-wide privileges.

### 9.2. Progression

| Milestone | Event | Required action |
|---|---|---|
| Detection | Cannot reach vault via standard flow | Identify situation and recovery objective |
| Activation | Authorized person confirms break-glass | Record scope, operator, and conditions |
| Material retrieval | Custodian hands over artifact per procedure | Verify recipient, package ID, and version |
| Pre-sign-in | Check administrative source and console path | Do not open secrets on unsuitable endpoints |
| Recovery | Execute minimal actions within scope | Record evidence and actual changes |
| Post-recovery | Normal flow operates again | End emergency access and reconcile |
| Re-establishment | Credentials and artifacts handled | Verify and return to ready state |

### 9.3. Variant: stale secondary copy

The recovery team sees metadata showing version 17, while update logs show the target moved to 18.

Do not brute-force a series of old passwords until one works. That risks account lockout and fails to resolve record trustworthiness.

Use the plan designed for stale credentials, determine target state, and contact accountable roles. Post-incident, fix the update mechanism so this gap does not recur.

### 9.4. Variant: decryption key caught in circular dependency

The package is encrypted, but custodians can only fetch the key via the primary vault.

This is a design failure of availability for the scenario under consideration. Do not fix it by dropping encryption or sending plaintext keys in chat. A properly designed and pre-tested recovery material management plan is needed.

If no such path exists during an incident, records must accurately state the limitation rather than claiming a working backup exists.

### 9.5. Variant: target account blocked by unmet conditions

The credential is right, yet authentication policies or network paths disallow sign-in when a dependent component fails.

Test the full flow, not just the secret value. Do not strip all protections from emergency accounts. Conditions and alternate paths must be risk-designed, appropriately protected, and verified through drills.

### 9.6. Variant: suspected vault compromise

If the incident shows signs of compromise, do not assume vault copies are trustworthy or that the credential remains unknown.

Assess provenance, timing, potential secret exposure, and target systems. A different recovery path or credential rotation per prepared procedures may be needed.

Restoring availability and restoring trust are related but distinct goals.

## 10. Periodic drills and verification

Drills need scope, accountable owners, and impact controls. Do not arbitrarily shut down production identity infrastructure for testing.

Combine record checks, tabletop exercises, suitable environment testing, and planned controlled tests.

| Test | What to confirm |
|---|---|
| Primary flow unavailable per scenario | Material accessible without circular dependencies |
| Primary IdP unusable | Recipient verified and storage accessed as planned |
| One custodian or location unavailable | People and physical backup plans work |
| Artifact valid but key unretrievable | Dependency caught; no false ready status |
| Version check after rotation | Secondary copy matches target state |
| Target updated but secondary update failed | Degraded readiness status recorded and handled |
| Stale update job runs after newer version | Does not overwrite with outdated credential |
| Certificate or method nearing expiry | Detected with replacement plan before unusable |
| Target account locked or conditions changed | Detectable before real emergency need |
| Opening artifact on suitable admin source | Tools and workflow work without leaking secrets to logs |
| Credential retrieved but unused | Access still handled per policy |
| After a single use | Sessions/tokens and material properly revoked or rotated |
| Primary logs lost | Backup evidence has accountability and proper protection |
| Verification completed | System returned to verified ready state |

A successful sign-in test only confirms certain conditions at that moment. Know which subsequent changes force re-testing: rotation, policy edits, custodian changes, key replacements, network shifts, or auth method updates.

Also guard testing so it creates no unplanned secret copies. Do not take photos or paste secret values into reports to prove retrieval succeeded.

### Useful metrics

Track:

- Items lacking an owner.
- Artifacts overdue for verification per policy.
- Version mismatches and resolution time.
- Time to complete drill steps.
- Failures due to custodians or dependencies.
- Emergency uses and post-use remediation status.

Metrics must reflect practical scope. “Enough backup files exist” is not an adequate metric for break-glass capability.

## 11. Records and evidence to retain

A record set should link:

```text
Recovery objective
    -> Asset and account/method
    -> Credential version
    -> Secondary artifact and key custody mechanism
    -> Custodians and release authority
    -> Retrieval/use instance
    -> Changes and recovery outcome
    -> Revocation + update + re-verification
```

Useful contents include:

- Owner, scope, and supported scenarios.
- Dependency diagram and uncovered conditions.
- References to artifacts, keys, custodians, and versions.
- Check results with timestamps.
- Authorizer, recipient, and incident ID.
- Usage timestamps, target, sessions, and related actions.
- Post-use actions and execution results.
- Evidence gaps, exceptions, and remediation.

Do not store secret values, decryption keys, OTPs, recovery codes, or tokens in normal records. Metadata can also be sensitive because it reveals emergency paths, so enforce access control and integrity protection.

When retiring or replacing old artifacts, follow a defined lifecycle. Do not leave decommissioned copies containing still-valid credentials scattered in uninventoried locations.

## 12. Common mistakes

**Putting the secondary copy where opening it needs the primary vault.** Analyze all dependencies per incident.

**Treating cross-region replicas as completely independent.** They may still share IAM, keys, or control planes.

**Copying every secret without a target objective.** Expands protection surface and staleness risk.

**Failing to update after rotation.** Copy remains readable yet fails target authentication.

**Assuming matching version numbers mean usability.** Verification must match target state.

**Manually splitting passwords and calling it threshold cryptography.** Distinguish multi-person procedures from cryptographic solutions.

**Saving a public certificate and assuming a backup key exists.** The public part does not replace secret material or backup methods.

**Disabling emergency accounts without checking re-enablement paths.** May create a self-inflicted circular dependency.

**Changing passwords while ignoring old sessions.** Revocation must address tokens, connections, and tasks.

**Closing incidents without re-establishing artifacts.** The emergency path may no longer be ready next time.

## 13. Self-check

1. Why might a vault backup fail to meet immediate credential retrieval needs?
2. How does a copy of the same credential differ from a dedicated emergency account?
3. Which dependencies beyond the file storage location must be examined?
4. What happens when the target changes its password while the secondary copy remains un-updated?
5. Is two-person control automatically cryptographic secret sharing?
6. Can a copy of a public certificate replace a private key?
7. After using break-glass, why handle both sessions and artifacts?
8. When suspecting primary system compromise, why not simply restore a copy and continue?

### Suggested answers

1. Platform restoration, key retrieval, and dependencies may be required before secrets can be read.
2. One must stay synchronized with the same secret; the other has a separate identity or method that adds lifecycle governance overhead.
3. Identity, keys, custodians, devices, network/console, target account, and evidence.
4. The backup path may fail; degraded readiness must be recorded and resolved.
5. No. They are distinct mechanisms that can complement each other.
6. No. Platform-accepted secret material or methods are required.
7. Secrets may be known, sessions may persist, and secondary artifacts need updating for next time.
8. Data, keys, or credentials may have lost trustworthiness; restoring trust must be evaluated alongside availability.

## Conclusion

Secondary stored credentials only hold value when retrievable via a path suited to the incident scenario and still accepted by the target system. Storage, keys, identities, custodians, and access paths must be treated as a complete recovery chain.

In PAM, that chain must have minimal scope, managed versions, accountable issuance, and post-use handling. Drills and verification evidence distinguish a merely existing copy from a truly ready break-glass capability.
