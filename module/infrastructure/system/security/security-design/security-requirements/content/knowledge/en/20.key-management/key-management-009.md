# Key recovery

## 1. Key recovery must restore both usability and security boundaries

A data backup may remain intact yet be unopenable if keys or key usage rights are lost. Conversely, a rushed recovery operation can make data readable again by handing plaintext keys to too many people or restoring previously revoked permissions.

**Key recovery** is the process of restoring key usability under a defined policy following an event that causes loss of access, environment corruption, material loss, or disruption of the key management mechanism.

The goal is not necessarily retrieving a raw key file. For keys held inside a cryptographic module or service, the appropriate outcome may be restoring permitted operations without exporting key material externally.

In security requirements design, answer:

1. Which events require recovery and which must be handled as compromise?
2. Which key types require recoverability, and which must not be retained contrary to lifecycle goals?
3. Which data copies depend on which keys and versions?
4. What are the backup mechanisms, platform recovery states, and limiting conditions?
5. Who may initiate, execute, verify, and close the procedure?
6. What evidence confirms the service operates properly within permitted scope?

Good requirements maintain availability, confidentiality, and integrity simultaneously. "Seeing the key in the console" does not prove key recovery is complete.

## 2. Classify the incident before choosing an action

Not every `Decrypt`, `Sign`, or keystore-open error is a loss of key material.

| Situation | Underlying cause to verify | Potentially suitable direction |
| --- | --- | --- |
| Workload credentials expired | Lost ability to authenticate to key service | Restore identity/permissions within granted scope |
| Policy or role misconfigured | Material may still exist, yet operations are blocked | Review changes and restore valid policy |
| Alias mispointed or mapping lost | Wrong object/version selected | Restore authoritative metadata |
| Key disabled or suspended | Possibly an intentional lifecycle state | Verify cause before considering reuse |
| Store or HSM unavailable | Service or access infrastructure outage | Failover or restore environment via supported mechanism |
| Keystore or storage medium corrupted | Lost one stored copy of material | Restore from matching, verified protection copy |
| Object within recoverable grace window | Pending deletion/destruction state per platform | Use exact supported operation and current conditions |
| Material permanently destroyed, no valid source left | No cryptographic means left to open data | Acknowledge unrecoverability; make no false promises |
| Key exposed or used unauthorizedly | Security properties may be lost | Isolate, assess impact, and replace keys per incident plan |

An automated workflow re-enabling every disabled key can reverse a valid security decision. A workflow creating a new key under the same alias likewise does not recreate material that encrypted prior data.

Therefore, classification requires evidence of state, change history, and business dependencies before executing recovery operations.

## 3. Recoverability must align with key purpose

Never set a single blanket policy to "back up and recover all private keys" across the entire system.

| Type or purpose | Needs usually requiring evaluation | Risk of choosing the wrong policy |
| --- | --- | --- |
| Keys decrypting data within retention | Preserve ability to open records that must be read | Data loss even while ciphertext backups survive |
| KEKs protecting DEKs | Restore unwrapping capability for the right wrapped-key set | Unable to open multiple dependent data groups |
| Keys signing new data | Restore service per signing policy and trust status | Re-activating a key meant to be retired or compromised |
| Public keys/certificates for historical verification | Retain trusted source and matching validation metadata | Unable to verify or mis-accepting old signatures |
| TLS private keys | Maintain or re-establish service identity per design | Restoring wrong identity or creating uncontrolled copies |
| Ephemeral protocol keys | May intentionally omit storage for later recovery | Accidentally breaking bounds on historical data exposure |
| User-password-derived keys | Require user password or a designed recovery mechanism | Promising data reset when lacking sufficient secrets |

The [OWASP Key Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html) distinguishes backup/escrow needs for data-confidentiality keys from signing-key risks, while requiring compromise-handling plans. When applying it, start from each key type's purpose.

Verifying an old signature does not require recovering the signing private key. Conversely, holding the public key of an asymmetric encryption pair cannot substitute for the private key needed to decrypt.

## 4. Recovery profile for a key group

A recovery profile should describe targets and conditions without holding real material.

```yaml
logicalKeyGroup: document-wrapping-keys
purpose: recover-read-access-to-retained-documents
owner: document-platform-team
recoveryScope:
  - required-key-versions
  - protected-backup-artifacts
  - resource-mapping
  - runtime-access-policy
targetRtoMinutes: 60
targetDataRpoMinutes: 15
keyDependencyRequirement: all-accepted-retained-ciphertexts
targetEnvironment: isolated-recovery-environment
completion: authorized-application-read-and-negative-access-checks-pass
```

This is a specification example, not a platform schema or file to create in a project. Targets of 60 minutes and 15 minutes merely illustrate product/infrastructure decisions.

The profile must clarify:

- Which incidents are in scope and which follow a different procedure.
- Which datasets/versions must be readable again.
- Recovery sources and sufficient dependencies to use those sources.
- Required permissions and where target environments may be built.
- Criteria confirming the right key, policy, and business behavior.
- How incomplete or unrecoverable outcomes are recorded.

Never use a boolean `backupEnabled: true` as evidence that this profile is satisfied.

## 5. Recovering a dependency graph, not just a single key object

In an envelope encryption system, a read path may require:

```text
Encrypted data + format and metadata
    → resource-matched wrapped DEK
    → matching KEK/version or usage capability
    → cryptographic environment supporting the format
    → identity permitted to invoke operations
    → authoritative policy and context
    → application verifies then reads data per business permissions
```

Components beyond cryptographic material may include:

- Key references, version IDs, aliases, and resource mappings.
- Algorithms, format versions, and encoding/context rules.
- Providers, modules, or security domains required by the backup.
- Bootstrap credentials and admin/workload authentication mechanisms.
- Roles, policies, network routes, endpoints, and trust configurations.
- Current authoritative sources on revoked, retired, or restricted operations.
- Owners and custodians of recovery components.

A raw database backup does not necessarily carry all these dependencies. A key-store backup likewise does not necessarily include all application-layer permission configurations.

### Avoid recovery circular dependencies

Never place the sole credential opening the backup store inside the very store the incident scenario assumes is unreachable. Never put all security domains, credentials, and operational docs inside one environment prone to simultaneous loss.

Isolation is not solely geographic location. Evaluate admin rights, accounts, deletion mechanisms, and identities capable of affecting multiple copies at once.

## 6. Data backups and key backups must align in time

Consider a self-managed keystore system with this timeline:

| Time | Event |
| --- | --- |
| 09:00 | Back up keystore, currently holding key version K1 |
| 09:10 | Create K2 and begin protecting new data with K2 |
| 09:20 | Back up data, including records requiring K2 |
| 09:30 | Lose environment holding current keystore; only the 09:00 key backup remains |

If no valid source retains K2, the 09:20 data backup cannot be fully read using K1 alone. Successful data backups do not fix key gaps.

From this scenario, a project may establish a gate:

> Prior to using a key version to accept durable data, the system must satisfy defined recoverability conditions for that version and required dependencies.

With a managed key service, this gate may rely on product-supported durability, replication, or backup mechanisms. With self-managed keystores, it may require a verified protection copy. Do not force every platform through identical manual copy steps.

The key requirement is that accepted data never falls outside the recoverability committed by the product, barring explicitly documented policy exceptions.

## 7. RTO and RPO must measure up to business usability

**Recovery Time Objective (RTO)** defines the target duration to restore needed capability post-incident within chosen scope. **Recovery Point Objective (RPO)** defines the acceptable point-in-time data loss in the recovery plan.

For key recovery, avoid two incomplete metrics:

- Stopping the clock as soon as a restore API returns a job ID.
- Assuming a key backup within the time RPO suffices while missing a version needed for retained ciphertexts.

A project completion milestone may require the application to read a dataset under authorization, unauthorized principals to be rejected, and current policies to hold accurately.

### Break down time to evaluate feasibility

A hypothetical 60-minute RTO budget might allocate:

| Stage | Illustrative budget |
| --- | --- |
| Detection and classification | 10 minutes |
| Activate recovery permissions/workflow | 10 minutes |
| Prepare environment and verify sources | 15 minutes |
| Execute restore or recover operations | 15 minutes |
| Verify and transition service state | 10 minutes |

Numbers are planning examples only. Drills must measure actual elapsed time, including dependencies like recovery custodians being off-duty or network permissions not yet ready.

Data RPO and key coverage conditions are related yet distinct. Losing one tiny key version can render a huge dataset unreadable.

## 8. Platform mechanisms cannot be guessed from the word "recover"

Services use different states and operations. Runbooks must match the exact product, key type, material origin, and current state.

### States with recovery windows

[Azure Key Vault soft-delete](https://learn.microsoft.com/en-us/azure/key-vault/general/soft-delete-overview) allows recovering objects still within configured retention. The documentation also notes that recovering a vault does not automatically restore all integrations such as role assignments or related subscriptions. Finding the vault again therefore does not prove workloads hold proper key usage rights.

[Google Cloud KMS](https://cloud.google.com/kms/docs/destroy-restore) distinguishes key versions scheduled for destruction from destroyed material. Canceling a schedule within the supported window differs from recreating material post-destruction; lingering key IDs or version numbers do not mean material remains usable. Re-importing imported material carries dedicated conditions and requires the exact original material.

### Limits once material is lost

[AWS KMS key deletion](https://docs.aws.amazon.com/kms/latest/developerguide/deleting-keys.html) distinguishes canceling scheduled deletion before completion from deleted keys. Replicas or imported material must be evaluated per service-specific conditions; never assume a universal undo button exists for all permanently deleted keys.

Accordingly, project requirements should list real platform states and response windows. Never copy one provider's retention day count as an assumption for all environments; inspect effective configuration of in-scope resources.

### Having a key name is not having the old key

Generating a fresh random key and reusing the old name or alias does not make it decrypt old ciphertexts. Recovery goals must specify the matching material or cryptographic capability, not merely the existence of a logical name.

If no authorized, eligible recovery source remains, record honestly that data cannot be opened. Never mark success by substituting empty values or skipping failing records.

## 9. Protected backups, HSMs, and security domains

A key forbidding plaintext export to applications may still have platform-supported recovery mechanisms. That does not permit inventing a plaintext export path to replace those mechanisms.

For instance, [Azure Managed HSM backup/restore](https://learn.microsoft.com/en-us/azure/key-vault/managed-hsm/backup-restore) describes protected backups bound to a security domain. Documentation also notes full restore can replace current contents and requires compatible source/target environments. These are conditions of a specific product, not universal properties of every HSM.

A project backup profile should define:

- Backup type: full store, per key, per version, or another protection mechanism.
- Which metadata and permissions are actually backed up.
- Which environments may receive that backup.
- Mechanisms verifying provenance, integrity, and completeness.
- Where backup-opening material is held and who may use it.
- Behavior when restoring into an environment holding newer data or keys.

Never conclude "backup is secure" solely because a file has a custom extension or looks like random bytes. Mechanisms, permissions, and dependencies must be verified.

### Do not overlook material protecting the backup

If a backup is protected under a separate cryptographic domain, that domain is a top-level dependency. An intact backup blob can be useless without its opening material or compatible environment.

The goal is preserving recoverability without causing raw keys to appear on personal laptops, support channels, or uninventoried temporary storage.

## 10. Quorum, dual control, and material custodians

Multi-party mechanisms help reduce concentrated privilege, yet must distinguish:

- **Dual control:** an action requires multiple principals to participate or approve per workflow/system permissions.
- **Threshold recovery:** a cryptographic mechanism requiring a sufficient threshold of valid shares to reconstruct a capability.
- **Separation of duties:** approvers, operators, and verifiers do not share identical default permissions.

A product may combine these mechanisms. For example, [Azure Managed HSM security domains](https://learn.microsoft.com/en-us/azure/key-vault/managed-hsm/security-domain) use quorum mechanisms for recovery material and require protecting related keys. Losing too many dependencies can destroy disaster recovery capability, while holding sufficient material yields broad authority.

In a hypothetical 2-of-3 design, never place all three components in one account or on one device accessible by a single person. Also plan for scenarios where one or more custodians are absent, leave the organization, or lose storage media.

Never split a key string into three chunks and call it secret sharing. Where threshold schemes are needed, use a selected and verified scheme via an appropriate platform or library.

### Human workflows must survive primary system outages

Custodian lists, contact details, and verification procedures must stay current. Never write recovery secret values or share contents inside tickets, calendars, or contact directories.

A workflow with three signatures in a ticket where one technical account can still unilaterally recover everything may fail multi-party goals. Evidence must examine actual execution paths, not just paper forms.

## 11. Recovery permissions and break-glass

Recovery permissions can exceed normal operational permissions. They must be bounded by incident, resource, operation, duration, and environment.

An illustrative responsibility matrix:

| Role | Responsibility | Permissions not automatically inferred |
| --- | --- | --- |
| Data/service owner | Defines dataset and recovery target | Reading raw keys or unilaterally editing all policies |
| Incident approver | Confirms scope and activation conditions | Holding all recovery secrets |
| Executor | Runs recovery mechanism per plan | Arbitrary publication or export of material |
| Recovery component custodian | Performs assigned share participation | Unilaterally expanding target resources |
| Verifier | Confirms permissions and business outputs | Reading all real data by default |
| Audit reviewer | Checks trails and permission closure | Retaining standing emergency access indefinitely |

Break-glass is not a shared admin password written in a README. It requires risk-appropriate strong authentication, controlled access origins, and reconciliation trails.

Upon completing or canceling an incident, revoke temporary rights, clear related sessions/capabilities per platform support, and confirm no path remains broader than normal policy.

If workflows cannot audit online because primary channels are down, use a protected recording mechanism reconciled afterward. "Audit is down so skip logging for now" must never be default behavior for sensitive operations.

## 12. Runbooks must include safe stop conditions

A runbook may be decomposed as follows:

1. **Identify incident:** determine service, resources, symptoms, and blast radius.
2. **Classify state:** distinguish lost permissions, lost environment, lifecycle states, and compromise.
3. **Confirm granted scope:** lock down keys, data, target, and participants.
4. **Verify recoverability:** validate source, versions, integrity, and remaining dependencies.
5. **Prepare isolated environment:** configure identities, networking, providers, trust, and output bounds.
6. **Execute platform-supported operations:** monitor state until actual completion.
7. **Reconcile current policy:** avoid resurrecting rights or keys removed from active scope.
8. **Verify function and negative permissions:** use synthetic/authorized data within needed scope.
9. **Restore service per plan:** transition operational state when gates pass, not merely when objects appear.
10. **Close incident:** revoke temporary rights, reconcile artifacts, and record outcomes alongside limits.

Every step needs stop conditions. For instance, a backup for the wrong tenant, missing mandatory context, or an uninventoried restore target state must halt progress rather than being skipped.

Runbooks must also note side effects of recovery operations. A full restore command may overwrite current state; know which resources are targeted and which other keys might be affected.

## 13. Enforcing current policy when restoring historical state

Backups usually capture a point in time prior to an incident. Between then and now, the organization may have:

- Revoked a principal or permission.
- Retired a key version from new signing/encryption.
- Flagged a key compromised.
- Transferred ownership or tenant scope.
- Ended retention for a data group.
- Intentionally deleted data or keys per policy.

Restoring an old snapshot must not reverse those decisions automatically.

In project design, maintain a current authoritative state source or reconciliation mechanism, protected and reachable during incident scenarios. Post-restore, verify permissions at the control plane, data plane, and application against current allowed state.

### Never resurrect intentionally deleted data

Where lifecycle goals depend on removing decryption capability, backups still able to recover material must be part of that analysis. Conversely, recovery procedures must not silently restore removed decryption capabilities into service.

Address this in retention, backup, and deletion design; it cannot be fixed merely by deleting one entry after restoring an entire store.

## 14. Unavailability differs from key exposure

When a keystore host fails without signs of material exposure, restoring an accurate protection copy may be appropriate. When a private key was copied or usage rights abused, restoring that identical key restores neither confidentiality nor trust.

A compromise response plan may require:

- Isolating affected operations or principals.
- Identifying dependent data, signatures, versions, and systems.
- Provisioning fresh material per policy, updating mappings, and distributing new trust when needed.
- Rewrapping or re-encrypting data per realistic goals.
- Maintaining controlled capability to process old data if permitted and necessary.
- Reconciling historical impact and related operational obligations.

Never re-enable a compromised signing key solely to stop service errors. Continuing to verify historical data and permitting new signatures are two distinct decisions.

If an old key is needed to migrate data, operation scope and environment must be defined separately; never turn a constrained recovery path into broad pre-incident production rights.

## 15. Verifying the right key and right service

Completion evidence should combine multiple layers:

| Layer | What to confirm |
| --- | --- |
| Material/cryptographic capability | Restored object matches required version and purpose |
| Metadata | Resource mappings, versions, context, and formats align |
| Policy | Valid principals succeed; out-of-scope principals fail |
| Application | Key-dependent flow operates per contract |
| Data | Required ciphertext groups open cleanly and pass integrity checks |
| Operations | Audits, temporary permissions, artifacts, and elapsed times reconciled against targets |

### Never print keys to compare them

Use a known test ciphertext set paired with expected context and outputs, or a platform-appropriate verification mechanism. Never expose key bytes to prove they match.

If a signing test is needed to confirm a private key, test messages and protocols must be designed so outputs cannot serve as real tokens, commands, or business messages. Verifying historical signatures does not require recovering private keys.

Permitted metadata or fingerprints must match key type and platform capabilities. Never assume every symmetric key can be exported to compute a custom fingerprint.

### Never test only the happy path

Test unauthorized users, other tenants, prohibited operations, and revoked policies. A restore environment opening data cleanly while granting `Decrypt` to every workload fails security goals.

If test datasets cover only a recent version, never claim all historical backups are supported. Sampling scope and full dependency inventory checks must be documented.

## 16. Drill environments and application integration

Key recovery drills should use test resources, synthetic data, or properly scoped data. Potentially destructive or overwriting operations must not run on real keys solely to gather evidence.

Isolated environments must control:

- Target identities and accounts.
- Network paths to key services, storage, and partners.
- Capability to send emails, webhooks, or run real business jobs.
- Dump/debug permissions and log destinations.
- Generated artifacts and who can retrieve them.
- Lifetime and cleanup conditions.

Restoring a database can trigger background jobs if applications boot with verbatim production configs. Readability must never come at the cost of firing real data or events to external targets outside test scope.

### Applications need no public "recover all keys" API

A logical orchestration flow might be written:

```text
executeApprovedRecovery(caseRef, targetRef):
    case = resolveAuthorizedRecoveryCase(caseRef)
    target = resolveApprovedTarget(case, targetRef)

    incidentState = classifyFromTrustedEvidence(case)
    plan = selectSupportedRecoveryPlan(incidentState, case.keyProfile)
    verifyRecoveryDependencies(plan, case, target)
    verifyScopeAndRequiredParticipants(case, plan)

    result = performSupportedRecoveryOperation(plan, target)
    waitForActualCompletionAccordingToContract(result)

    reconcileWithCurrentKeyAndAccessPolicy(case, target)
    verifyCryptographicAndApplicationBehavior(case, target)
    recordEvidenceWithoutKeyMaterial(case, result)

    closeTemporaryAccessAndArtifactsAccordingToPlan(case)
```

This is pseudocode describing responsibilities, not a vendor API or implementation meant to bypass controls automatically. `caseRef` and `targetRef` must resolve within an authorized catalog; they are not arbitrary caller-supplied paths or URLs.

## 17. Behavior when recovery is incomplete

A workflow may fail due to missing dependencies, wrong or corrupted backups, insufficient participants, unsupported current platform state, or incomplete operations.

Outputs must describe:

- What completed and what states remain.
- Which resources changed.
- Which data remains unreadable within requested scope.
- Which temporary rights or artifacts still need handling.
- Whether to resume, rebuild targets, or accept no recovery source remains.

Never mark complete simply because a few records read cleanly. Never switch to plaintext, use a fixed key, or generate a new key to mask unreadable old ciphertexts.

On mid-flight failures, rollback must also account for concrete operation effects and current state. Never assume every restore reverses with one generic command.

Public responses or reports must not contain key material, recovery shares, PINs, admin credentials, or real data content. Diagnostic channels require reason codes, appropriate artifact identifiers, and dedicated read access.

## 18. Verifiable security requirements template

| ID | Requirement | Acceptance evidence |
| --- | --- | --- |
| KEY-REC-01 | Each key group has defined purpose, recovery events, and limits | Recovery profile distinguishing permissions, material, platform, and compromise |
| KEY-REC-02 | Retained ciphertext sets are covered by recoverable keys/versions and metadata | Reconciliation of data inventory, key dependencies, and backup milestones |
| KEY-REC-03 | RTO and RPO have measurement points and concrete business criteria | Drill reports measuring through defined application operations/flows |
| KEY-REC-04 | Backups use supported protection without out-of-policy plaintext export paths | Inspection of artifacts, opening rights, security domains, and target environments |
| KEY-REC-05 | Bootstrap credentials and recovery dependencies are not locked inside a single point of failure | Drills losing primary environment without relying on lost dependencies |
| KEY-REC-06 | Recovery rights bounded by incident, operation, resource, and time | Valid/invalid principal tests plus permission closure |
| KEY-REC-07 | Quorum or dual control enforced on execution paths if required by profile | Tests missing participants/shares verifying no single-principal bypass |
| KEY-REC-08 | Deletion/destruction states and recovery windows read from exact platform/resource | Checks of alerts, deadlines, and supported operations on test resources |
| KEY-REC-09 | Restores never resurrect rights or keys excluded by current policy | Snapshot reconciliation against authoritative revocation/retirement data |
| KEY-REC-10 | Compromised keys never auto-return to service as safe keys | Compromise-branch drills and inspection of permitted operations/scope |
| KEY-REC-11 | Completion requires verifying cryptography, application, negative rights, and data scope | Multi-layer evidence rather than just key objects or job IDs |
| KEY-REC-12 | Audits and reports contain no raw keys, recovery secrets, or out-of-policy sensitive data | Inspection of logs, tickets, artifacts, and reports with identifiable test markers |
| KEY-REC-13 | Failures or partial recoveries recorded honestly without weak fallbacks | Faulting dependencies/backups in drills and reconciling remaining state |
| KEY-REC-14 | Runbooks and custodians stay updated as systems evolve | Handoffs, staffing changes, provider switches, and periodic drills per policy |

Requirements are examples for a project. Target metrics, platforms, identities, datasets, and owners must be locked down before serving as official gates.

## 19. Illustrative acceptance scenarios

### 19.1. Workload loses permissions while material stays intact

```text
Given:
  Key material and key state remain policy-compliant.
  Workload cannot execute operations due to a verified permission change.

When:
  Execute the granted permission recovery plan for the incident.

Then:
  Workload performs the exact operation on the exact resource.
  Out-of-scope principals remain rejected.
  No raw key is exported merely to resolve a permission error.
```

### 19.2. Restoring data with a newer key version than the key backup

```text
Given:
  Test data backup contains records requiring K2.
  A key backup source holds only K1.

When:
  Verify recoverability per plan.

Then:
  The missing K2 gap is clearly detected.
  Same-named aliases or freshly created keys are not treated as replacement material.
  Marked complete only when a valid source covers the required scope.
```

### 19.3. Insufficient recovery shares

```text
Given:
  Test profile requires a share threshold or specific participant count.
  Drill scenario lacks sufficient conditions.

When:
  Attempt recovery path within permitted scope.

Then:
  Capability cannot be restored beyond granted permissions.
  No shared credential silently bypasses multi-party controls.
  Unmet condition state is recorded without leaking shares or secrets.
```

### 19.4. Backup holds already-revoked permissions

```text
Given:
  Test backup was created before principal P was revoked.
  Current policy forbids P from using the key.

When:
  Restore into drill environment per plan.

Then:
  Policy reconciliation keeps P outside permitted scope.
  Necessary activity of valid principals is still verified.
  Never conclude safe solely because backup contents restored verbatim.
```

### 19.5. Material no longer recoverable

```text
Given:
  On test resources, state and remaining sources cannot recover required material.

When:
  Evaluate outcomes per profile.

Then:
  Output honestly records that the corresponding dataset cannot open with current sources.
  No fake values or empty data are substituted as success.
  Report notes limits and next actions per incident workflow.
```

### 19.6. Key already flagged compromised

```text
Given:
  A test key remains restorable yet its current state is compromised.

When:
  Evaluate recovery plan.

Then:
  New signing/encryption rights are never auto-enabled as pre-incident.
  Key replacement and old-data handling branch follows approved scope.
  Operational restoration is distinguished from secure restoration.
```

## 20. Evidence matrix and completion criteria

| Evidence | What it confirms | What it does not prove alone |
| --- | --- | --- |
| Backup artifact exists | A source was stored | Source has full versions, opens, and is trustworthy |
| API returns job ID | Platform accepted request | Restore finished or application can use it |
| Key appears at target | An object/capability exists at target | Right material, right policy, and right data dependencies |
| One test ciphertext opens | Specific crypto flow works | All versions and retention copies are covered |
| Valid principal works | One authorization path works | Invalid principals and stale rights are blocked |
| Audit shows events | Trail exists in observed source | Off-platform operations were also recorded |
| Technical restore time met | One stage fits budget | Business RTO reached defined completion milestone |
| Task cleanup | A set of temporary artifacts/rights handled | No uninventoried copies or sessions remain |

A completion record should state case ID, profile, test resources, backup timestamps, relevant versions, job states, permission checks, and measured times. Choose details that support reconciliation without turning reports into secret stores.

If only partial scope succeeds, results must reflect that exact scope. Never use a blanket "recovery succeeded" when a historical backup group or tenant went untested.

## 21. Sustaining recoverability across the system lifecycle

Recovery capability can erode as key versions are added, providers switched, custodians change, or authentication mechanisms evolve. One successful drill does not guarantee newly introduced dependencies remain covered.

When changing key trees, retention, or data formats, update mappings and recovery sources. When revoking rights or handling compromises, ensure historical backups cannot quietly reintroduce stale rights. During personnel transitions, transfer permissions, media locations, and duties without copying secrets through unpermitted channels.

Key recovery designs meet their objective when sufficient sources and permissions exist to restore committed functionality, right data/keys are verified, and current security limits remain intact. Whatever cannot be recovered must be identified honestly; whatever can be recovered must be rehearsed without creating new privilege escalation or material leakage paths.
