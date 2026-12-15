# Designing Key Compromise Response

## Learning Objectives

After this lesson, you will be able to:

- Distinguish key material compromise, unauthorized key usage, identity compromise, and trust/metadata compromise.
- Design incident response for KMS/HSM and systems using envelope encryption.
- Scope impact by key ID/version, principal, operation, tenant, data, and time window.
- Choose containment actions that preserve data recoverability.
- Plan rotation, rewrap, re-encrypt, revocation, and recovery by key type.
- Preserve audit evidence, chain of custody, and investigative artifacts.
- Coordinate security, platform, application, data owners, and governance teams.
- Build runbooks, decision matrices, tabletop exercises, and incident closure criteria.

## 1. Context: Key Compromise Is an Incident of Trust

Key compromise is not limited to an attacker stealing a file containing a key. Incidents can happen when raw key material is exposed, when an unauthorized principal is allowed to call `Decrypt` or `Sign`, when a key policy is altered, or when verifiers trust the wrong public key.

An effective response must pinpoint what was compromised: the key's secret material, permission to use the key, a workload's identity, or the binding between key and identity. These scenarios lead to different actions. For example, a non-exportable KMS key may still reside safely inside an HSM, yet a hijacked service account can call `Decrypt` to obtain plaintext DEKs. In that case, KEK material may not have been exported, but the authorization boundary has been breached and data may be exposed.

The response goal is to block unauthorized activity, limit impact, preserve evidence, restore trust and operability, and retain the ability to decrypt legitimate data that still relies on the key.

## 2. Distinguishing Compromise Types

| Incident Type | What Was Compromised | Example | Primary Response Focus |
|---|---|---|---|
| Key material compromise | Secret of symmetric/private key | Private key appears in a build artifact | Treat key as untrusted, replace key, and remediate dependent data/tokens |
| Unauthorized key usage | Permission to call crypto operations | Unknown role calls KMS `Decrypt` | Revoke identity/grant, identify outputs and affected data |
| Identity compromise | Credential or workload identity | CI OIDC trust abused | Disable principal/session, fix trust policy, inspect all resources accessed by principal |
| Policy compromise | Key policy, IAM, or grant modified | Attacker grants decrypt to another role | Restore baseline policy, hunt for persistence, review inherited permissions |
| Trust/key substitution | Binding between key and issuer/identity | JWKS endpoint or certificate replaced | Restore trust anchor, reject spoofed keys, refresh verifier caches |
| Ciphertext/data exposure | Ciphertext or plaintext exfiltrated | Object store downloaded in bulk | Identify affected data, related keys/DEKs, and notification obligations |

An incident can span multiple categories simultaneously. Do not loosely state "the key was leaked" if evidence only shows an identity invoking unauthorized operations; explicitly distinguish material exposure from usage abuse.

## 3. Response Principles

Response must balance four demands:

1. **Containment:** stop the attacker from continuing to use the key or identity.
2. **Evidence:** preserve logs, requests, policies, and state for investigation.
3. **Data safety:** preserve the ability to decrypt legitimate data, backups, and required archives.
4. **Trust recovery:** re-establish trusted keys/identities/policies and verify verifiers/workloads have transitioned.

Do not delay containment while unauthorized activity is ongoing. At the same time, do not delete keys or backups immediately upon seeing an alert, as doing so can destroy evidence and cause data loss. Exact sequencing depends on ongoing attack severity and availability impact.

## 4. Case Study: Multi-Tenant Invoice Service

A payment platform stores invoices for multiple tenants. Each object is encrypted with its own random DEK. DEKs use AES-256-GCM to encrypt payloads; per-tenant and per-environment KMS KEKs wrap the DEKs. Object storage holds ciphertext, nonce, tag, AAD, wrapped DEK, key ID/version, and format version.

The `invoice-api-prod` application has a workload identity allowed to call KMS `Decrypt` on the request's tenant KEK. The CI runner has deployment privileges but by design cannot call `Decrypt` on production KEKs. KMS, IAM, and object store audits are shipped to an independent security account.

```mermaid
flowchart LR
    APP[Invoice API workload] -->|unwrap request| KMS[KMS KEK per tenant]
    KMS -->|plaintext DEK| APP
    APP -->|AES-GCM encrypt/decrypt| DATA[Object storage]
    DATA --> META[Wrapped DEK, nonce, tag, AAD, key version]
    CI[CI runner] -->|deploy only| APP
    IAM[Workload identity and IAM policy] --> APP
    IAM --> KMS
    KMS --> AUDIT[KMS audit log]
    DATA --> STORE[Object access log]
    AUDIT --> SIEM[Security monitoring]
    STORE --> SIEM
```

During a pipeline change, the OIDC trust policy is overly broadened. Simultaneously, a resource policy referencing an overly broad CI group inadvertently grants `Decrypt` across a set of production KEKs to the release role. An attacker abuses a CI runner token to assume the `ci-release-prod` identity. Security monitoring detects this role calling KMS `Decrypt` at high frequency outside any change window, while object storage logs numerous reads of objects containing wrapped DEKs and ciphertexts.

The KMS KEK is configured as non-exportable. Thus, there is no evidence raw KEK bytes left the HSM/KMS. However, each successful `Decrypt` call can return a plaintext DEK to the caller. If the attacker obtained both the DEK and its corresponding ciphertext, they can decrypt that object outside KMS.

## 5. Pre-Incident Architecture and Assumptions

To investigate soundly, the team needs prior answers to:

- Does each DEK protect a single object or a group of objects?
- Are KEKs separated by tenant, environment, or data domain?
- Does KMS `Decrypt` return plaintext DEKs or decrypt data directly inside KMS?
- Does the encryption context bind tenant, object, and purpose?
- Do KMS audits record principal, key ID, request ID, operation, and outcome?
- Can object store audits correlate requests to object IDs and callers?
- How quickly can tokens/sessions and policy grants be revoked?
- Do verifiers/workloads cache key references or plaintext DEKs?
- Which backups, replicas, legal holds, and historical datasets still depend on which keys?

If any of these facts are missing, incident response must explicitly document the gaps and adopt conservative assumptions for unknown scope.

## 6. Initial Detection

Signals may originate from:

- Sudden spikes in `Decrypt`, `UnwrapKey`, or `GenerateDataKey` calls.
- Principals invoking keys outside normal environments, regions, subnets, or operating hours.
- A CI runner invoking operations intended solely for runtime services.
- Multiple tenants or key IDs accessed within a single session.
- Anomalous object store downloads coinciding with KMS decrypts.
- Policy/grant/key attributes modified prior to unusual operations.
- Missing, delayed, or retention-altered audit events.
- Alerts regarding credential federation, runner images, or repository compromise.

A `Decrypt` call alone does not prove plaintext was exfiltrated by an attacker. Correlate KMS results, callers, object accesses, network egress, application traces, and other indicators. However, if output destination cannot be determined, record the uncertainty rather than concluding safety.

## 7. Response Objectives and Closure Criteria

An incident may be closed only when appropriate conditions are met:

- Abused principals/sessions can no longer invoke unauthorized operations.
- Trust policies and key policies have been inspected, fixed, and verified.
- Scope across keys, tenants, objects, ciphertexts, plaintext DEKs, and backups has been assessed.
- Confirmed compromised keys/DEKs have been replaced or remediated per risk decisions.
- Legitimate workloads can still encrypt/decrypt authorized data.
- Verifiers, caches, replicas, and recovery services reflect the new trust state.
- Audit evidence is preserved and any gaps have assigned remediation owners.
- Notification, legal, and customer obligations are evaluated by authorized teams.
- New monitoring detects similar behavior and runbooks are updated.

## 8. Incident Response Roles

| Role | Responsibilities |
|---|---|
| Incident commander | Sets priorities, coordinates response, and records risk acceptances |
| SOC/forensics | Analyzes alerts, preserves logs, and builds timelines |
| IAM/platform operator | Revokes identities, sessions, trust relationships, and policy grants |
| KMS/HSM custodian | Inspects key states, operations, rotation, and recovery |
| Application owner | Identifies data flows, workloads, and rollouts |
| Data owner | Assesses objects, tenants, backups, and data impact |
| Legal/privacy/compliance | Evaluates notification obligations and evidence retention |
| Communications lead | Prepares stakeholder updates per approvals |

One individual may hold multiple roles in smaller organizations, though sensitive actions such as exports, restores, policy overrides, or destruction still require separation of duties per policy.

## 9. Severity Classification

Severity must consider key type, data, scope, duration, and whether an attacker can still use the key.

| Level | Example | Priority Focus |
|---|---|---|
| Critical | Private signing key/HMAC secret exported; master KEK exposed; attacker can forge identities broadly | Contain immediately, reject old trust, emergency rotation, and review all dependent tokens/data |
| High | Bulk unauthorized decryption; plaintext DEKs potentially captured; production key policy broadened | Revoke identity/grants, isolate objects/tenants, remediate affected DEKs and data |
| Medium | Single key or tenant accessed without authorization at small scope, no plaintext/data exfil seen | Contain, verify outputs, rotate per risk, and heighten monitoring |
| Low / near miss | Requests denied, no successful operations, or only non-sensitive metadata touched | Preserve evidence, fix policy, and monitor recurrence |

This table is an internal classification example. Final severity must follow organizational data classification, legal obligations, business impact, and incident policies.

## 10. Illustrative Timeline

The timestamps below are playbook design examples, not universal SLAs:

| Time | Event and Actions |
|---|---|
| 09:10 | SIEM detects CI role invoking KMS `Decrypt` anomalously |
| 09:15 | SOC opens incident, preserves alerts, and confirms principal/key ID |
| 09:20 | Incident commander approves disabling CI session/trust and blocking unauthorized `Decrypt` |
| 09:30 | Preserves KMS, IAM, CI, and object store audit logs |
| 10:00 | Correlates request IDs, key IDs, tenants, and object accesses |
| 10:45 | Identifies successful decrypts and exposure window |
| 11:30 | Isolates affected objects/tenants; blocks egress and compromised workloads |
| 13:00 | Provisions fresh KEKs/DEKs and begins data-scoped migration |
| 16:00 | Tests new data, historical data, and backup restores |
| Next day | Completes impact assessment, approved notifications, and post-incident review |

## 11. Phase 0: Pre-Incident Preparation

Effective response depends on pre-assembled information. At a minimum maintain:

- Key inventory with owners, purposes, key IDs/versions, and data dependencies.
- Diagrams of workload identities, IAM trusts, and KMS/HSM policies.
- Runbooks to revoke credentials, sessions, grants, and key operations.
- Controlled emergency access with approvals and auditing.
- Independently stored KMS/HSM audits, CI logs, object access logs, and network egress logs.
- Procedures for rotation, rewrap, re-encrypt, and verifier cache invalidation.
- Periodically tested key/backup recovery.
- Contact roster for incident teams, data owners, legal/privacy, and vendors.
- Tabletop exercises for each critical key type.

Never wait for an incident to discover which key protects which data or who can call `Decrypt`.

## 12. Phase 1: Confirm and Open Incident

Upon receiving an alert:

1. Record detection timestamp and alert source.
2. Preserve raw events, alert IDs, and correlation/request IDs.
3. Identify principal, key ID/version, operation, and outcome.
4. Compare against change windows, deployments, and workload baselines.
5. Determine whether activity is ongoing.
6. Open an incident record and assign an incident commander.
7. Make an initial severity assessment and initial containment decision.

Never dismiss an alert or close an incident merely because the principal is a legitimate service account. A valid identity may be under attacker control.

## 13. Phase 2: Preserve Evidence

Collect and protect:

- KMS/HSM audit events, key policy snapshots, and grant histories.
- IAM trust policies, role sessions, federation claims, and credential issuance logs.
- CI/CD runs, commits, artifact digests, runner images, and job logs.
- Object store access logs, download events, and object version histories.
- Application logs, traces, request IDs, and tenant/object mappings.
- Network egress, DNS, proxy, and endpoint telemetry.
- Pre-/post-incident key inventory and metadata changes.
- Alerts, tickets, approvals, and containment actions.

Store read-only copies in an independent security account or evidence store. Record hashes, collection timestamps, collectors, sources, and chain of custody. Never modify raw logs to clean or scrub sensitive data; create a separate redacted analysis copy instead.

Containment must not be delayed while an attacker remains active. Quick snapshots may be taken before disabling access if doing so does not meaningfully raise risk.

## 14. Phase 3: Identify Identity and Access Path

Trace the identity chain:

1. Which principal called KMS?
2. Which identity provider issued the credential/session?
3. Do OIDC `issuer`, `subject`, `audience`, repository, branch, and environment match the trust policy?
4. Which runner, build job, or workload used the token?
5. Was the credential copied to another host or process?
6. Which other keys can that principal access beyond the key under investigation?
7. Are there new policies/grants or unusual role assumptions?

Revoke both active sessions/credentials and the source capable of issuing new credentials. Deleting a CI variable alone is insufficient if the trust relationship or runner remains compromised.

## 15. Phase 4: Identify Affected Keys and Operations

Compile an inventory per key:

| Attribute | Investigation Questions |
|---|---|
| Key ID/version | Which key was invoked? Did an alias point to another version? |
| Key type/purpose | KEK, DEK, HMAC, signing, or key agreement? |
| State | Active, deactivated, disabled, compromised, or pending deletion? |
| Operation | Decrypt, unwrap, sign, export, policy update, or describe? |
| Principal | Who called it and under which role/session? |
| Result | Allow/deny, success/failure, error code, and request ID? |
| Scope | Tenant, object, region, environment, and time window? |
| Dependency | Which ciphertexts, tokens, certificates, backups, or services depend on it? |

Do not search logs for key IDs alone. Also inspect policy changes, key aliases, grants, replicas, versions, and related keys in the hierarchy.

## 16. Phase 5: Assess Material Exposure vs. Usage Abuse

Evaluate along two independent axes:

| Question | No Evidence | Evidence or Cannot Rule Out |
|---|---|---|
| Did raw key material leave its boundary? | Provider confirms non-exportable, no successful export path | Export succeeded, key bytes seen in artifacts/memory dumps, or boundary uncertain |
| Did unauthorized crypto operations succeed? | All requests denied or zero successful operations | Successful decrypt/sign/unwrap or other out-of-policy operations |
| Were plaintext/key outputs captured? | No output path or evidence outputs never left boundary | Caller received plaintext DEK/signature/data or output may have been exfiltrated |
| Were related ciphertexts/data captured? | No access observed and logs cover the path | Object/storage/network evidence shows access or logs are insufficient to exclude |

"No logs" does not mean "nothing happened." Document log coverage, retention gaps, and conclusion confidence levels.

## 17. Phase 6: Contain Identity and Permissions

In this case study, the first containment action is stopping the CI runner from acquiring the identity and calling KMS:

1. Disable or revoke active credentials/sessions of the CI role.
2. Narrow the OIDC trust policy to legitimate repositories, branches, audiences, and environments.
3. Disable suspected compromised runners/jobs and isolate related artifacts.
4. Remove `Decrypt` grants from the CI principal and inspect resource/key policies.
5. Block issuance of new credentials from the abused trust relationship.
6. Preserve the legitimate workload identity of `invoice-api-prod` under a separate verified policy.
7. Monitor for subsequent role assumptions or KMS operations.

If disabling a key is necessary to stop all decrypts, evaluate availability and recovery impact first. Prioritize revoking the abused identity/grant when that suffices to block the attacker without breaking legitimate workload decryption.

## 18. Phase 7: Contain Keys and KMS/HSM

Possible actions include:

- Transitioning the key to disabled/deactivated state per KMS semantics.
- Revoking grants and policy bindings.
- Adding temporary deny rules for affected principals or operations.
- Restricting network paths, regions, endpoints, or partitions.
- Blocking export/import and out-of-band policy modifications.
- Preserving key metadata, versions, and audit references.

Do not blindly disable an entire KEK upon seeing a single unauthorized caller. If production services need the key to read data, disabling it can cause an outage or block recovery. The incident commander and key custodian must decide based on ongoing attacker activity, scope, and alternatives.

If a raw private/symmetric key was exported, treat the material as untrusted even after KMS policies are fixed. Policy updates do not revoke copies already held by an attacker.

Disabling a key at KMS/HSM blocks new service operations, but does not invalidate raw key copies or plaintext DEKs that previously left the boundary. If material was exported, replace keys and remediate dependent ciphertexts/DEKs; never treat disabling as revoking stolen copies.

## 19. Phase 8: Determine Data Scope

In this case study, each KMS decrypt request may correspond to a wrapped DEK. Correlate:

- KMS request IDs with application traces.
- Key IDs/versions and encryption contexts.
- Authenticated tenant/object IDs.
- Wrapped DEKs and ciphertext versions.
- Object store reads/downloads and network egress.
- Operation timestamps and callers.

Classify objects into:

- **Confirmed affected:** successful unauthorized unwrap/decrypt with evidence outputs or ciphertexts were captured.
- **Potentially affected:** successful unauthorized operation where output exfiltration cannot be confirmed or ruled out.
- **Access attempted:** request denied or failed before returning output.
- **Unaffected with evidence:** complete audits prove no unauthorized operation/access occurred in scope.

If audits lack detail to differentiate, classify as potentially affected and document why. Never narrow scope simply to reduce remediation volume.

## 20. Remediation Decisions by Key Type

| Key Type | When Material Is Exposed | When Only Unauthorized Usage Occurred |
|---|---|---|
| DEK | Generate new DEK and re-encrypt affected data | Determine if plaintext DEK/output was captured; if unclear, treat as potentially affected |
| KEK | Create new KEK, rewrap DEKs; if attacker may have captured DEKs/plaintext, re-encrypt affected data with new DEKs | Revoke identity/grants; assess operations/outputs; migrate key hierarchy per risk |
| HMAC secret | Replace secret on issuer and all verifiers; revoke dependent tokens/sessions | Revoke principal authorized to use secret; evaluate MACs/tokens issued during abuse window |
| Private signing key | Generate new key pair, reject old key ID/certificate, remediate tokens/signatures | Revoke signing access, investigate issued signatures, replace key if trust boundary breached |
| Public verification key | Verify origin, trust binding, and certificate/JWKS integrity | Fix trust source, refresh caches, and reject spoofed keys |
| KMS/HSM admin credential | Rotate credentials, audit modified policies and key objects | Revoke sessions, restore policies, and audit all changes |

Do not apply identical actions across all key types. Impact depends on key purpose, operation, protected data, and whether the attacker obtained outputs.

## 21. KEK Compromise and Limits of Rewrap

KEKs typically wrap DEKs; data is encrypted with DEKs. If a raw KEK is exposed, an attacker can unwrap any wrapped DEKs they collected. A new KEK must be created and valid DEKs rewrapped under the new KEK.

However, rewrap only updates protection on stored DEKs. It does not invalidate older wrapped DEK copies an attacker already stole, and it does not revoke plaintext DEKs the attacker previously obtained.

If there is a chance the attacker captured plaintext DEKs or held both ciphertext and wrapped DEKs during the compromise window, generate new DEKs and re-encrypt affected data. For historical data, assess backups, replicas, and legal holds; never declare data safe solely because a new KEK was created.

## 22. DEK Compromise and Re-Encryption

When a DEK is exposed, an attacker can decrypt ciphertext encrypted under that DEK if they possess the ciphertext. Rewrapping the same DEK under a new KEK does not restore confidentiality because the attacker already holds the DEK.

Procedure:

1. Identify all objects/records using affected DEKs.
2. Generate fresh DEKs via CSPRNG or KMS `GenerateDataKey`.
3. Re-encrypt plaintext using the new DEKs and fresh nonces.
4. Create new wrapped DEKs under a trusted KEK.
5. Write new metadata/key versions/AAD per format version.
6. Verify decryption via an independent read path and verify integrity.
7. Update objects atomically or use versioned writes to avoid data loss.
8. Handle old ciphertexts/backups per retention and destruction policies.

If plaintext lacks a trusted source, ciphertext cannot simply be re-encrypted with a new key. Verify whether the original data remains intact and untampered.

## 23. HMAC and Signing Key Compromise

With HMAC, any party holding the shared secret can forge valid MACs. When a secret is exposed, an attacker can mint fraudulent tokens or messages. For routine rotation, a brief overlap allows staged deployment across verifiers and issuers. For confirmed compromise, stop accepting MACs under the old secret as soon as possible, replace the secret on the issuer and all verifiers, and revoke dependent tokens/sessions; do not keep an overlap accepting a compromised secret just to avoid disruption.

With asymmetric signing, an exposed private key allows an attacker to mint new tokens/signatures. Response requires:

- Stopping signing with the old private key.
- Generating a new key pair in KMS/HSM.
- Publishing the new public key before issuers switch signing.
- Rejecting the old `kid` at verifiers when compromise requires immediate rejection.
- Purging/refreshing JWKS caches and CDNs per runbook.
- Revoking refresh tokens/sessions and forcing re-authentication per risk.
- Auditing signatures/tokens issued during the suspect window.

Do not merely remove the old public key from one JWKS origin and assume all verifiers updated. Caches, offline verifiers, and replicas must be addressed.

## 24. Identity Compromise When Key Material Remains Non-Exportable

In this case study, the KMS KEK is non-exportable. If only the CI role was abused to call `Decrypt`, the raw KEK may still reside inside the HSM/KMS. Nonetheless, the attacker may have received plaintext DEKs.

Analysis must separate:

- Was KEK material exported?
- Did KMS succeed in executing unauthorized operations?
- Which principals received plaintext DEKs?
- Did the caller read corresponding ciphertexts/objects?
- Could outputs have been written to runner logs, memory dumps, artifacts, or network egress?

If only an identity was compromised with no evidence of material exposure, do not automatically conclude the KEK was exported. Yet if plaintext DEKs could have been captured, the associated data may still be compromised. Decisions to rotate KEKs and re-encrypt data must be driven by operation/output scope, not solely the non-exportable flag.

## 25. Emergency Rotation and Safe Rollout

Emergency rotation differs from scheduled rotation in speed and scope, yet still requires dependency control.

A safe rollout:

1. Provision the new key in KMS/HSM via a verified provisioning identity.
2. Verify algorithm, attributes, owner, purpose, and policy.
3. Grant least-privilege access to legitimate workloads.
4. Cut writers over to the new key.
5. Maintain a controlled reader path for older data if the old key material was not compromised.
6. Rewrap or re-encrypt per data classification.
7. Monitor decryption errors, access denials, and key usage.
8. Disable/revoke the old key when dependencies and risk allow.
9. Archive audit evidence and update inventory.

If old key material was exposed, do not keep it in the active trust set merely for convenience reading old data. If data recovery is required, run it via an isolated recovery enclave/service with independent approval and output controls.

## 26. Caches, Replicas, and Offline Clients

Key compromise responses often fail if state is fixed in only one control plane.

Inspect:

- KMS grant/policy caches and IAM propagation.
- Unexpired STS/OIDC access tokens and sessions.
- Application memory/caches holding plaintext DEKs.
- JWKS caches, CDNs, and offline verifiers.
- HSM replicas, KMS multi-region replicas, and backups.
- Secret manager caches, sidecars, and CSI mounts.
- Queues/jobs holding wrapped DEKs or key references.
- CI artifacts, crash dumps, heap dumps, and temporary files.

Set explicit deadlines for invalidation. If immediate purging is impossible, enforce deny rules at verifiers or service layers to block compromised key IDs/principals.

## 27. Data Recovery and Preserving Decryptability

Containment can strip systems of decrypt privileges. Before broadly disabling keys, identify:

- Which production data must be read immediately.
- Which backups and archives still depend on the key.
- Whether standby key versions or valid replicas exist.
- Whether a temporary recovery role can be provisioned under independent approval.
- Whether a recovery service can operate inside an isolated network boundary.
- Whether DEKs need rewrapping or data needs restoring before retiring the old key.

Recovery paths must never become permanent backdoors. Temporary credentials must expire, operations must be audited, and outputs scoped by object/tenant.

## 28. Verifying Data After Re-Encryption

Do not declare a re-encryption job successful based solely on processed record count. Verify:

- Object counts and tenant coverage match the manifest.
- New key ID/version is persisted properly.
- Fresh nonces follow policy.
- AAD binds the right tenant/object/purpose/schema version.
- Tags validate on re-decryption.
- Plaintext hashes or business invariants match a trusted source.
- Backups/replicas are updated or held within the recovery boundary.
- Failed records retry idempotently without being dropped.
- Audits record requests, outcomes, key references, and batch IDs.

For large datasets, use batch manifests, checkpoints, and reconciliation. Never delete old ciphertexts before obtaining proof that new data is readable and recovery policies are met.

## 29. Assessing Exfiltration and Data Impact

The scope of key compromise does not automatically equal the scope of a data breach. Evaluate:

- Did the attacker obtain key material or plaintext DEKs?
- Did the attacker obtain corresponding ciphertexts?
- Did ciphertext use AEAD with proper metadata/AAD checks?
- Were plaintext caches, exports, or application responses captured?
- What data classifications and tenants are impacted?
- Are backups or replicas outside controlled boundaries?
- Can specific objects be proven unaccessed?

Distinguish "ability to decrypt" from "evidence of plaintext access." Both may require incident handling, while severity and notification obligations depend on policy and legal review.

## 30. Communications and Notification

Communications must be accurate and consistent. Never claim "no data was exposed" when audits are incomplete; equally, never claim "all data was decrypted" if only limited operations occurred.

Internal updates should cover:

- Incident ID, detection time, and severity.
- Affected key types/tenants/services at an authorized level of detail.
- Containment actions taken.
- Confirmed scope versus remaining unknowns.
- Availability and data recovery impact.
- Rotation/re-encryption/revocation decisions.
- Assigned owners and time of next update.

Customer, regulatory, or partner notifications must be approved by legal/privacy/compliance and authorized leaders under applicable obligations. Never transmit raw keys, wrapped keys, tokens, or secret-bearing logs over communication channels.

## 31. Java Example: Modeling a Compromise Assessment

The record below helps represent distinct assessment dimensions. It does not automatically decide whether a key is compromised; the incident commander and key management specialists must judge from evidence and policy.

```java
import java.time.Instant;
import java.util.Set;

enum ExposureLevel {
    NO_EVIDENCE,
    SUSPECTED,
    CONFIRMED,
    UNKNOWN
}

enum KeyMaterialType {
    DEK,
    KEK,
    HMAC_SECRET,
    PRIVATE_SIGNING_KEY,
    PUBLIC_KEY
}

record KeyCompromiseAssessment(
        String incidentId,
        String keyId,
        int keyVersion,
        KeyMaterialType keyType,
        ExposureLevel materialExposure,
        ExposureLevel unauthorizedUsage,
        ExposureLevel outputExposure,
        Set<String> affectedTenants,
        Instant firstSuspiciousEvent,
        Instant lastSuspiciousEvent,
        String evidenceReference,
        String confidence) {}
```

`UNKNOWN` must never be automatically downgraded to `NO_EVIDENCE`. When logs are missing or uncorrelated, document uncertainty and widen investigative scope. Never place raw keys, plaintext DEKs, or bearer tokens inside an assessment record.

## 32. Pseudocode for Response Workflow

Conceptual workflow:

```text
open incident and assign incident commander
preserve current audit, IAM, KMS and application evidence
identify principal, key IDs, versions, operations and time window
revoke compromised identity sessions and stop unauthorized access
restore least-privilege policy for trusted workloads
assess raw key exposure separately from unauthorized operation output
map keys to ciphertext, DEKs, tokens, tenants and backups
if raw key material is confirmed exposed:
    mark key material untrusted
    provision replacement key and reject old trust
    rewrap or re-encrypt dependent data as required
else if unauthorized DEK/plaintext output may have escaped:
    treat corresponding data objects as potentially exposed
    create fresh DEKs and re-encrypt affected objects
else:
    retain key only under verified policy and continue monitoring
verify workload, recovery, cache and audit behavior
document residual risk and close only with owner approval
```

This is reference logic. All destructive operations, broad disables, retaining compromised keys for recovery, or external notifications must follow organizational approvals and runbooks.

## 33. Post-Containment Monitoring

After revoking identities and rotating keys, continue monitoring:

- Whether the old principal still invokes KMS or assumes roles.
- Whether updated trust policies are reverted or modified.
- Whether old key IDs are still used to sign/decrypt/unwrap.
- Whether legitimate workloads fail due to caching or permission propagation.
- Whether new credentials, runners, or artifacts originate from the compromised source.
- Whether re-encryption batches skip objects or cause nonce collisions.
- Whether audit pipelines show gaps or duplicates after replay.
- Whether the attacker pivots to another key/region/identity.

Keep heightened detection rules active for a risk-based period. Temporary cessation of alerts does not mean the incident is fully resolved.

## 34. Post-Incident Review and Corrective Actions

After containment and recovery, evaluate:

- Root cause: trust policy, credential, CI runner, source code, KMS grant, or process failure.
- Why detection did not trigger earlier.
- Which logs lacked principal, object, outcome, or correlation ID.
- Which permissions exceeded need.
- Whether rotation/recovery met RTO/RPO.
- Whether any keys/DEKs remain unmigrated or backups untested.
- Elapsed time from alert to containment and verification.
- Whether approval, communication, and escalation paths were clear.

Corrective actions should have owners, due dates, priorities, and completion evidence. Examples: narrowing OIDC subjects, removing `Decrypt` from CI roles, enforcing per-tenant encryption context, adding principal/key anomaly alerts, shortening token lifetimes, and rehearsing emergency rotation.

## 35. Tabletop Exercise

A tabletop exercise can use the following injects:

| Inject | Questions to Answer |
|---|---|
| KMS Decrypt alerts spike 20x | Who declares the incident and confirms the principal? |
| CI role holds valid active tokens | Where are sessions revoked and new tokens blocked? |
| KMS audits omit object IDs | Can requests be correlated via request ID and application traces? |
| 5,000 successful unwraps occurred | How do you distinguish output exposure from ciphertext access? |
| KEK is non-exportable, yet DEKs returned to caller | Which data scope requires re-encryption? |
| Disabling KEK breaks invoice API reads | Which recovery path and approvals are invoked? |
| JWKS cache retains old signing key | How do you reject the old key ID across all verifiers? |
| Backups are not yet rewrapped | How long is the old key retained inside the recovery boundary? |

Exercise results must capture decisions, timings, missing evidence, owners, and runbook updates. Never use tabletops to execute destructive operations in production.

## 36. Anti-Patterns to Avoid

1. **Rotating keys without revoking identity.** The attacker can keep invoking the new key if the principal remains compromised.
2. **Assuming non-exportable means unabusable.** KMS operations can still return plaintext or signatures to callers.
3. **Rewrapping the same DEK after the DEK was leaked.** The attacker still holds the DEK and can decrypt old ciphertext.
4. **Disabling all keys immediately without considering recovery.** Can render legitimate data undecryptable.
5. **Deleting audits or runner artifacts before preserving evidence.** Destroys forensic trails.
6. **Treating every KMS decrypt as data exfiltration.** A successful operation does not prove ciphertext or plaintext was stolen.
7. **Treating missing logs as no compromise.** Retention gaps or disabled logging may be hiding activity.
8. **Removing a key only from the JWKS origin.** Caches and offline verifiers may still trust the old key.
9. **Keeping compromised key material for long-term decryption convenience.** Extends the window an attacker can exploit the key.
10. **Communicating unverified scope as fact.** Skews decisions and legal obligations.
11. **Ignoring backups/replicas.** Older data may still depend on remediated keys.
12. **Closing the incident once alerts stop firing.** Persistence, caches, and data impact may remain unaddressed.

## 37. Key Compromise Response Checklist

- [ ] Incident commander and severity established.
- [ ] Material exposure, unauthorized usage, identity, policy, and trust compromise distinguished.
- [ ] Key ID/version, type, purpose, owner, and provider identified.
- [ ] KMS/HSM, IAM, CI, application, storage, and network evidence preserved.
- [ ] Abused credentials/sessions/trust relationships revoked.
- [ ] Least-privilege policies restored and effective permissions audited.
- [ ] Successful/failed operations and potentially exposed outputs identified.
- [ ] Keys mapped to DEKs, ciphertexts, tokens, tenants, backups, and replicas.
- [ ] Raw key exposure evaluated separately from plaintext DEK/data exposure.
- [ ] Disable/revoke/rotate actions chosen per key type and availability dependencies.
- [ ] DEKs rewrapped when only KEK protection changes and DEKs remain trusted.
- [ ] Re-encrypted with fresh DEKs when DEKs/plaintext may have been exposed.
- [ ] Old signing keys rejected across all verifiers; caches/sessions cleared.
- [ ] Legitimate workloads and recovery services verified operational.
- [ ] Backups, archives, legal holds, and historical ciphertexts checked.
- [ ] Audits, approvals, residual risk, and chain of custody recorded.
- [ ] Notification obligations evaluated with legal/privacy/compliance.
- [ ] Monitoring heightened and owner-assigned corrective actions completed.

## 38. Self-Check Questions

**1. Does key compromise always mean raw key bytes were stolen?**

No. It can also be unauthorized usage, identity compromise, policy compromise, or trust/key substitution.

**2. Does a non-exportable KMS key eliminate all risk?**

No. Authorized callers can still invoke `Decrypt`/`Unwrap` and receive plaintext outputs.

**3. Why must identity be revoked in addition to rotating keys?**

If an identity remains compromised, the attacker can continue using the new key or other resources.

**4. Does a successful KMS Decrypt prove data exfiltration?**

No. You must inspect outputs, ciphertext access, network egress, and application traces.

**5. When is rewrapping DEKs sufficient?**

When DEKs remain trusted and only the KEK protecting them needs replacement; insufficient if plaintext DEKs were exposed.

**6. When must data be re-encrypted with fresh DEKs?**

When DEKs or plaintext may have been exposed and ciphertext must remain protected.

**7. What is the impact of raw KEK exposure?**

An attacker can unwrap wrapped DEKs they have collected; replace the KEK and assess affected data.

**8. What is the impact of HMAC secret exposure?**

Any party holding the secret can forge valid MACs; attackers can forge tokens/messages.

**9. What must be done when a private signing key is exposed?**

Replace the key pair, reject old key IDs/certificates, refresh verifier trust, and handle dependent tokens/sessions.

**10. Why preserve evidence before modifying policies?**

To preserve timelines, principals, requests, and initial state; containment still takes priority if the attacker is active.

**11. Does having no logs mean there was no compromise?**

No. Logs may be missing, delayed, disabled, or lack sufficient correlation.

**12. Why can disabling a KEK cause an outage?**

Applications and recovery services may need the KEK to unwrap DEKs and read legitimate data.

**13. How do nonces/AAD relate to re-encryption?**

Re-encryption requires fresh nonces and reconstructed/validated AAD matching tenant, object, and format version.

**14. Which caches must be checked after revocation?**

IAM/sessions, KMS grants, plaintext DEKs, applications, JWKS/CDNs, replicas, sidecars, and offline clients.

**15. When can an old key be retained for recovery?**

Only when risk is assessed, permissions are restricted, approvals exist, and the recovery boundary is controlled; never treat exposed key material as trusted.

**16. Who decides on customer or regulator notifications?**

Legal/privacy/compliance and authorized leaders under applicable obligations.

**17. When is an incident closed?**

When containment, scope, recovery, trust, audits, residual risk, and corrective actions meet approved criteria.

**18. Why inspect backups after rotation?**

Backups may still contain wrapped DEKs or ciphertexts depending on the old key.

**19. Why conduct tabletop exercises?**

To uncover missing permissions, evidence, dependencies, decision owners, and recovery paths before a real incident occurs.

**20. What must a sound response balance?**

Containment, evidence, data safety, and trust recovery.

## 39. Conclusion

Designing a key compromise response begins by accurately classifying what was compromised: key material, usage permissions, identity, policy, or trust binding. Responders must then preserve evidence, revoke attacker access paths, map key/data dependencies, and select actions by key type. Non-exportable KMS/HSM keys reduce raw key leakage risk, but do not stop abuse of authorized operations.

With envelope encryption, rewrapping replaces the protection layer around DEKs; if a DEK is exposed, a fresh DEK and re-encryption of affected data are required. For signing keys, old keys must be rejected across all verifiers, alongside cache/session handling. A complete response also preserves recoverability, verifies data integrity, evaluates notification obligations, tightens monitoring, and turns lessons into owner-assigned corrective actions. Rotation is only one part of restoring trust.
