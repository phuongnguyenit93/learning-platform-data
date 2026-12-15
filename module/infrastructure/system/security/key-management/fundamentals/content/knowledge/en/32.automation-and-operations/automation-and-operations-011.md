# Runbook key compromise

A key compromise runbook is operational and security guidance for responding when a cryptographic key shows signs of exposure, unauthorized access, or use outside its approved purpose. The runbook helps responders identify impacted keys and data, constrain attacker activity, replace or revoke keys, restore services, and preserve evidence.

In cryptographic key management, incidents can involve multiple asset classes: DEKs encrypting data, KEKs wrapping DEKs, digital signing keys, TLS private keys, HMAC keys, system root keys, or credentials authorized to call the KMS. Each has distinct impacts. An exposed encryption key compromises data confidentiality; an exposed signing key enables forged signatures; an exposed authentication key opens access to key management services. The runbook must distinguish these cases to select the right response controls.

## 1. Learning objectives

After this lesson, you can:

- Recognize indicators and scope of a key compromise incident.
- Distinguish key material exposure from credential or KMS access privilege compromise.
- Assess impact by key type, usage purpose, and envelope encryption structure.
- Mobilize response teams, classify severity, and preserve evidence.
- Select appropriate containment controls such as revoking credentials, restricting permissions, disabling keys, or blocking operations.
- Plan new key generation, rotation, rewrapping, re-encryption, and certificate revocation.
- Recover services in a controlled manner and verify proper adoption of new keys.
- Document decisions, timelines, blast radius, and post-incident lessons.

## 2. What is key compromise?

Key compromise is a situation where the confidentiality or integrity of a cryptographic key is no longer assured. The key may have been copied, accessed without authorization, used by an unpermitted principal, or placed in an environment no longer meeting protection requirements.

Not every KMS access incident proves key material itself was exposed. For instance, a workload may invoke `Decrypt` unauthorized while the key stays non-exportable inside an HSM. That is an unauthorized key-usage incident; its impact can still be severe even though the attacker has not extracted a copy of the key material.

Conversely, a private key copied from a backup file may be compromised even before anomalous KMS events appear. Investigations must evaluate raw key-material exposure, remote key usage, and administrative control over systems holding keys.

## 3. Distinguishing key-related incident types

| Incident type | Examples | Primary impact |
|---|---|---|
| Key material exposure | Private key, AES key, or HMAC key copied outside | Attacker can independently run cryptographic operations using the exposed key |
| Unauthorized key usage | Unknown principal calls `Decrypt` or `Sign` via KMS | Data may be decrypted or messages forged even without key material export |
| Credential compromise | KMS API token, service account key, or cloud credential exposed | Attacker can act under the permissions of the hijacked identity |
| Key administrator compromise | Admin account compromised, modifies policies, or creates new roles | Blast radius can extend across many keys and workloads |
| HSM boundary compromise | HSM device, partition, or admin control compromised | Assurances around HSM key-material protection may no longer be trusted |
| Signing key compromise | Signing private key exposed or used without authorization | Forged signatures may be trusted by relying parties |
| Certificate compromise | Private key matching a TLS certificate exposed | Endpoints or clients within trust scope may be impersonated |

The runbook must specify the suspected incident type and supporting evidence. Until key-material exposure is ruled out, manage risk per the key's sensitivity and maintain `suspected compromise` status until conclusions are established.

## 4. Key types and blast radius

### 4.1. Data Encryption Key (DEK)

DEKs directly encrypt data. If a DEK is exposed, an attacker possessing corresponding ciphertexts can decrypt data protected by that DEK. Impact depends on how many records, files, tenants, or backups share that DEK.

Remediation typically requires generating a new DEK and re-encrypting data still requiring protection. If the DEK covered a small dataset, scope may be limited. If a DEK was broadly reused, assess all associated data and copies.

### 4.2. Key Encryption Key (KEK)

KEKs protect DEKs in envelope encryption. If a KEK is exposed, an attacker can find encrypted DEKs and attempt to unwrap them with the stolen KEK. Identify which encrypted DEKs are wrapped by that KEK, where copies reside, and whether they were accessed.

If evidence shows the KEK was exposed while plaintext DEKs remained unexposed, you can generate a new KEK and re-wrap trusted DEKs. If you cannot prove DEKs remained unexposed or the attacker could unwrap DEKs, consider generating new DEKs and re-encrypting data.

### 4.3. Digital signing keys

An exposed signing private key lets attackers produce new signatures verifiable by the corresponding public key. Identify which systems trust the key, which tokens or artifacts it signs, and the window during which signatures could have been forged.

Measures typically include halting signing with the old key, generating a new key pair, updating trust stores or key registries, revoking certificates if bound to one, and re-verifying signatures produced during the suspect window.

### 4.4. TLS or mTLS private keys

An exposed TLS private key can enable impersonating endpoints or clients depending on certificate roles and authentication constraints. Identify SANs, issuer, serial number, client/server role, consuming endpoints, and client revocation-checking behavior.

Generate a new key pair, issue a new certificate, deploy across all endpoints, and revoke the old certificate per policy. For mTLS, coordinate both client and server sides so neither keeps trusting the compromised certificate.

### 4.5. HMAC keys and authentication keys

An exposed shared HMAC key allows generating valid MACs. Credentials used to call KMS allow attackers to act under a workload's identity. Distinguish the two: an exposed HMAC key requires key replacement and updating all verifiers; an exposed KMS credential requires revoking credentials, restricting principals, and auditing executed operations.

## 5. Envelope encryption model and blast radius

In envelope encryption, DEKs encrypt data; KEKs protect DEKs. When a KEK is compromised, do not assume all data has automatically been decrypted. Map out:

- Affected KEK and KEK versions.
- Encrypted DEKs wrapped by each KEK version.
- Data or objects referencing each DEK.
- Backups, replicas, archives, and exports containing encrypted DEKs.
- Workloads holding unwrap or decrypt permissions.
- Suspect access timestamps and scope.

The goal is bounding the blast radius: the set of assets impacted by a key or principal. Do not rely solely on key names; examine metadata, inventories, encryption contexts, and available audit events.

If an attacker only stole encrypted DEKs without the KEK or unwrap permissions, data may still be protected. If the attacker obtained both the KEK and encrypted DEKs, that safety assumption no longer holds.

## 6. Indicators of key compromise

Common signals include:

- Key material appearing in repositories, artifacts, tickets, logs, crash dumps, or unauthorized shares.
- Out-of-process export or key-material download commands.
- Unknown principals or ownerless workloads calling `Decrypt`, `UnwrapKey`, or `Sign`.
- Sudden spikes in cryptographic operations or traffic from anomalous network sources.
- Unscheduled changes to KMS policies, role bindings, HSM partitions, or export rights.
- Secret manager logs showing secret access from new identities or environments.
- Private keys copied, file permissions altered, or unauthorized backup access.
- Certificates used from unregistered endpoints or signs of impersonation.
- A key version disabled, enabled, or scheduled for deletion without a change request.
- Missing audit events, disabled subscriptions, or unexplained gaps in logs.

A single alert may stem from misconfiguration or a legitimate batch job. Cross-check deployments, change tickets, owners, operational schedules, and independent log sources before concluding.

## 7. Severity classification

Incident severity should reflect key sensitivity, attacker usability of the key, data scope, active exploitation, and availability impact.

| Level | Reference scenario | Response |
|---|---|---|
| Critical | Evidence of exposed key material for root keys, production signing keys, or wide-scope KEKs; active attacker usage; critical data or identities impacted | Trigger emergency incident response, immediate containment, incident command, and continuous impact assessment |
| High | Credentials with Decrypt/Sign rights or a production service's private key exposed; scope identifiable with no wide exploitation seen yet | Revoke affected credentials or keys, deploy replacements, and investigate full scope |
| Medium | Anomalous access or secret placed in a risky location without evidence of unauthorized usage | Restrict permissions, preserve evidence, verify exposure level, and replace keys per assessment |
| Low / Informational | Expired test copy found or verified false positive with no path to sensitive assets | Record, remediate detection source, and update inventory |

Do not downgrade severity simply because data exfiltration has not yet been observed. An attacker's capability to decrypt, sign, or use the key is already a risk requiring action.

## 8. Roles during response

A key incident often spans multiple teams. Assign accountable owners for each area:

| Role | Responsibility |
|---|---|
| Incident Commander | Coordinates, sets priorities, decides escalations, and tracks progress |
| Key Owner | Identifies key purpose, consumers, dependent data, and replacement options |
| KMS/HSM Operator | Executes approved disables, policy updates, rotations, rewraps, or HSM actions |
| Security Incident Responder | Analyzes intrusion indicators, collects evidence, and bounds attacker scope |
| Application Owner | Updates workloads, tests functionality, and verifies data post-recovery |
| IAM/Platform Operator | Revokes credentials, sessions, role bindings, and restricts impacted identities |
| Audit/Compliance Contact | Preserves records, assesses reporting obligations, and tracks evidence |

For severe incidents, one person should hold command so teams do not make conflicting changes. Actions risking loss of decryption capability or destruction of evidence must be explicitly coordinated.

## 9. Response principles

When key compromise is suspected, apply these principles:

1. Prioritize protecting people, systems, and critical data.
2. Limit the attacker's ability to keep using the key or credential.
3. Preserve audit logs and evidence before they are overwritten or deleted.
4. Scope impact by key ID, version, principal, resource, and timeframe.
5. Replace keys appropriately for their type and purpose.
6. Verify data recoverability before destroying or deleting old keys.
7. Confirm systems use the new keys and access permissions are tightened.
8. Record every decision, actor, timestamp, and outcome.

Never send suspected exposed key material in tickets, chat, emails, or incident reports. Reference controlled key IDs, fingerprints, and storage locations instead.

## 10. First 15-minute checklist

Initially, the goal is confirming the signal, establishing coordination, and preventing escalation:

- [ ] Open an incident record and log the detection timestamp.
- [ ] Appoint Incident Commander and Key Owner.
- [ ] Record key ID, key version, key type, purpose, environment, and owner.
- [ ] Classify as suspected or confirmed compromise.
- [ ] Document the detection source: audit event, alert, repo scan, reporter, or vendor.
- [ ] Preserve relevant logs and configuration snapshots.
- [ ] Inspect `Decrypt`, `Sign`, `Export`, `UnwrapKey`, and policy changes near detection time.
- [ ] Identify principals and workloads authorized to use the key.
- [ ] Assess whether unauthorized activity is ongoing.
- [ ] Decide initial containment controls and notify relevant owners via internal incident channels.

If evidence indicates an attacker is actively exploiting a production key, do not delay containment to finish the entire investigation. Capture available evidence and continue investigating in parallel while restricting access.

## 11. Collecting and preserving evidence

Before changing key state or policies, gather fast, safe evidence:

- KMS audit events and HSM audit logs.
- Key metadata, key versions, purpose, protection level, and current state.
- IAM role bindings, key policies, resource policies, and change histories.
- Secret manager access logs and secret version histories.
- Cloud audit logs, identity provider logs, sessions, and token issuance events.
- Application logs, API gateway logs, trace IDs, and deployment histories.
- Repositories, CI/CD, artifact registries, or file paths where secrets may have leaked.
- Backup/replica inventories and KEK–DEK–data mappings.

Store copies under organizational evidence-protection procedures, logging source, collection time, collector, and checksums if required. Restrict access to the evidence store.

Never download suspected exposed key material onto personal machines to inspect. If files or copies must be verified, use a controlled investigative environment and sensitive-data handling workflows.

## 12. Scoping impact

The investigation must answer:

1. Which key is suspected? What are the exact key ID and version?
2. Key type, algorithm, purpose, and protection level?
3. Where is the key created, stored, or used?
4. Which principals hold admin, export, or usage permissions?
5. Which data, tenants, certificates, tokens, or artifacts depend on the key?
6. Are there copies in backups, caches, snapshots, repositories, or test environments?
7. What are the earliest possible exposure time and latest possible usage time?
8. Is there evidence of unauthorized access, decryption, signing, or export?
9. Is the key shared across multiple environments or applications?
10. Are any child keys or encrypted DEKs protected by the affected key?

Categorize resources as: `confirmed affected`, `potentially affected`, `investigated and cleared`, or `unknown`. Do not lump all resources into one bucket when evidence differs.

## 13. Containment: restricting key usage

Containment reduces the attacker's ability to keep using the key. Measures must suit the incident type and service availability needs.

Options may include:

- Revoking exposed access tokens, service account keys, or credentials.
- Disabling hijacked sessions or workload identities.
- Removing role bindings or narrowing permissions of suspect principals.
- Blocking calling sources at gateways or network policies once identified.
- Pausing jobs or workloads generating anomalous requests.
- Disabling export permissions or updating policies to block key-material retrieval.
- Disabling the key or key version if cryptographic operations must stop immediately.

Disabling a key can disrupt dependent services, including historical decryption. Before doing so, assess impact and prepare recovery options. If an attacker is actively causing damage with the key, prioritize stopping unauthorized activity and work with owners to manage outages.

Never merely rotate the key while ignoring exposed credentials. If the attacker retains KMS admin access, they can re-grant permissions, use the new key, or change policies again.

## 14. Containment by key type

| Affected asset | Priority containment | Notes |
|---|---|---|
| DEK | Halt suspect consumers or decryption operations; restrict read access to affected data | Pinpoint exact ciphertext sets and copies using the DEK |
| KEK | Narrow unwrap/decrypt rights, block suspect principals, consider disabling key | Requires encrypted DEK and data dependency inventory |
| Signing key | Stop signing with suspected key, block signers, notify verifiers per workflow | Prepare new key pair and trust metadata |
| TLS/mTLS private key | Replace key pair, deploy new certificate, block affected endpoints if needed | Coordinate servers, clients, load balancers, and trust stores |
| HMAC key | Stop old-key verification where possible, transition parties to new key | Signers and verifiers must switch consistently |
| KMS credential | Revoke credentials/sessions, disable principal, or reduce role | Review all key operations executed by that principal |
| HSM administrator credential | Revoke or replace credentials, inspect audits and partition configs | May require device admin workflows and dual control |

Containment does not necessarily mean destroying the key. In many cases, retaining the old key in a restricted state is essential to decrypt historical data or preserve forensic evidence during investigation.

## 15. Deciding between disable, revoke, and rotate

These three actions have distinct meanings:

- **Disable:** temporarily prevents a key or version from performing some or all operations per platform capabilities. The key still exists and can be re-enabled if policy allows.
- **Revoke:** revokes a certificate or credential whose status is checked by others—for example, certificate revocation via OCSP/CRL.
- **Rotate:** replaces the current key with new key material, updates consumers, and manages the old version.

Do not use these terms interchangeably. For an exposed TLS private key, you typically generate a new key pair and revoke the old certificate. For an exposed KEK, you may need to disable the old version, create a new KEK, and re-wrap DEKs. For an exposed KMS credential, you must revoke the credential and review permissions; rotating key material alone does not resolve credential compromise.

## 16. Rotation and key replacement

Once key replacement is decided:

1. Create a new key inside the KMS/HSM or an approved environment.
2. Specify algorithm, length, purpose, protection level, and policy.
3. Grant least-privilege permissions to the right workloads and operators.
4. Update the key reference or key version in secret/config stores.
5. Roll out consumers in groups or canary if appropriate.
6. Verify encrypt, decrypt, sign, or verify operations using the new key.
7. Monitor audit events to confirm legitimate principals have switched.
8. Narrow or disable the old key as planned.
9. Audit remaining consumers, backups, and batch jobs still using the old key.

For signing keys, update public keys, certificates, JWKS, or trust stores at verifiers. For HMAC, all MAC producers and verifiers must switch to the same key version. For encryption keys, decide whether existing data must be re-encrypted.

## 17. Rewrap and re-encrypt in envelope encryption

These two operations address different scopes:

### 17.1. Rewrap DEK

Rewrap uses a new KEK to re-protect existing DEKs. Data encrypted with the DEK can retain its ciphertext; only the encrypted DEK changes. This fits when the KEK is exposed or needs replacement while DEKs are still assessed as safe.

Procedure:

1. Create a new KEK and grant necessary permissions.
2. Retrieve encrypted DEKs from metadata or data stores.
3. Unwrap DEKs in a controlled mechanism if still safe to do so.
4. Wrap DEKs with the new KEK.
5. Persist new encrypted DEKs alongside new key references/versions atomically.
6. Verify applications read data via the new path.
7. Track converted DEK counts and objects still referencing the old KEK.

### 17.2. Re-encrypt data

Re-encryption decrypts data with the old key and re-encrypts it with a new DEK. Consider this when the DEK itself is exposed or evidence shows plaintext was accessed unauthorized. Rewrapping alone does not alter ciphertexts encrypted under a compromised DEK.

Re-encryption workflows must handle batches, checkpoints, data integrity, retries, concurrent writes, and rollback capability. Never delete encrypted DEKs or old keys until new data is verified and required backups remain restorable.

If an attacker already read plaintext during the compromise window, re-encryption only protects data going forward; it cannot restore confidentiality to plaintext copies already exfiltrated.

## 18. Handling compromised signing keys and certificates

For signing keys:

1. Stop using the suspected private key to sign new content.
2. Generate a new key pair inside the KMS/HSM.
3. Update the public key in JWKS, key registries, or trust stores.
4. If tied to a certificate, request the CA to revoke the old certificate and issue a new one.
5. Bound the timeframe from earliest possible exposure to when signing halted.
6. Inspect tokens, artifacts, firmware, packages, or documents signed within that window.
7. Re-verify signatures with appropriate public keys and trust states; flag or reissue artifacts as needed.
8. Notify consumers of the new key ID and when trust in the old key ID ends.

With JWTs or self-contained tokens, consumers may continue trusting old signatures if the old public key remains in JWKS caches. Plan key removal, cache refreshes, and handling of tokens issued during the suspect window. Never replace the private key on the signer side while forgetting verifiers.

## 19. Service recovery

Recovery must bring the system back to operation with new keys and reviewed permissions. Before reopening traffic:

- Confirm the new key is active with the right purpose.
- Confirm role bindings, key policies, and IAM grant only required permissions.
- Test cryptographic operations with test data and permitted data.
- Verify all replicas, regions, and consumers have updated.
- Check that new audit events record exact principals, key IDs/versions, and operations.
- Confirm backups and restore procedures function under the new key design.
- Monitor errors, latency, quotas, and alerts post-cutover.

Reopen services in phases where possible. Maintain rollback readiness, yet never roll back to a key confirmed compromised. If the old key must remain for decrypting historical data, restrict usage permissions, monitor closely, and record an explicit handling deadline.

## 20. Verifying data integrity and coverage

After rotation or re-encryption, verify data remains readable and unaltered unexpectedly:

- Compare object or record counts before and after conversion.
- Verify hashes, checksums, authentication tags, or appropriate integrity checks.
- Run decryption checks on data samples and critical datasets.
- Verify metadata, encryption context, tenants, and key references.
- Confirm backups, replicas, and archives restore per policy.
- Log unconverted objects, errors, and reasons.

Do not treat KMS operation success as proof data was fully recovered. Verify at the application and data layers.

## 21. Retaining old keys and destruction criteria

Post-incident, you may need to retain the old key to:

- Decrypt authorized historical data.
- Restore backups or archives.
- Verify signatures or investigate legacy artifacts.
- Support forensic investigations and audit mandates.

Retaining the old key does not mean leaving unrestricted usage open. You can disable unnecessary operations, limit decrypt rights to dedicated recovery workloads, isolate the key version, and heighten monitoring.

Destroy the key only after confirming dependent data has migrated or no longer needs recovery, retention and legal holds are reviewed, backups no longer need it, and the owner approves. Destroying keys too early can cause permanent data loss; keeping compromised keys uncontrolled prolongs risk. Decisions must be documented.

## 22. Concrete scenario: production KEK suspected exposed

Suppose the system detects an unowned principal calling `UnwrapKey` on the KEK protecting DEKs for the Customer Data service.

1. Incident Commander opens a High or Critical incident based on data scope and confirms principal, key ID/version, timestamps, and request IDs.
2. Security Responder preserves KMS audit logs, IAM logs, key policies, and encrypted DEK metadata.
3. IAM Operator revokes credentials or sessions of the suspect principal, removes invalid role bindings, and blocks re-granting.
4. Key Owner lists encrypted DEKs, tenants, objects, backups, and workloads depending on the KEK.
5. KMS Operator assesses disabling the old KEK without breaking required data readability.
6. Create a new KEK, configure policies, and grant least privilege to valid workloads.
7. If DEKs are assessed unexposed, re-wrap DEKs with the new KEK; if DEKs may be exposed, generate new DEKs and re-encrypt data per risk level.
8. Deploy consumers and verify data readability via the new key reference.
9. Disable or restrict the old KEK, monitor any requests still targeting it, and resolve unconverted objects.
10. Complete investigation, assess potentially accessed data, and document the decision to retain or destroy the old key.

This scenario illustrates coordinating containment, investigation, and recovery. Actual sequencing must adapt to the KMS, HSM, data architecture, and level of attacker activity.

## 23. Checklist-style operations runbook

### Detection and coordination

- [ ] Record detection time, alert source, and reporter.
- [ ] Open incident record and assign Incident Commander.
- [ ] Identify key ID, version, owner, purpose, and environment.
- [ ] Classify suspected vs. confirmed and severity level.

### Evidence preservation and scoping

- [ ] Collect KMS/HSM audit logs, IAM logs, and secret access logs.
- [ ] Save key metadata, policies, and role bindings.
- [ ] Identify suspect principals, workloads, resources, and timeframe.
- [ ] List dependent data, DEKs, certificates, or artifacts.
- [ ] Inventory backups, replicas, and copies that may hold key material.

### Containment

- [ ] Revoke exposed credentials or sessions.
- [ ] Restrict invalid principals and permissions.
- [ ] Stop workloads or jobs generating anomalous activity.
- [ ] Decide key/version disablement based on availability impact and exploitation level.
- [ ] Monitor events to verify the attacker can no longer use old privileges.

### Replacement and recovery

- [ ] Create new key and verify purpose, algorithm, and protection level.
- [ ] Grant least privilege to valid consumers.
- [ ] Execute rewrap or re-encryption per compromise type.
- [ ] Update signers, certificates, JWKS, or trust stores if applicable.
- [ ] Deploy across all consumers and verify endpoints.
- [ ] Verify data integrity and restorability.

### Incident closure

- [ ] Verify anomalous activity has stopped.
- [ ] Audit remaining permissions, secrets, backups, and copies.
- [ ] Decide old-key status and destruction criteria.
- [ ] Complete impact report, evidence archive, and decisions.
- [ ] Record preventive action items and assigned owners.

## 24. Example incident record template

The template below shows an incident logging structure without key material:

~~~yaml
incident:
  id: INC-2026-0042
  type: suspected-key-compromise
  severity: high
  detected_at: 2026-11-28T04:15:00Z
  commander: security-incident-lead

affected_key:
  key_id: key/customer-data-kek
  key_version: v7
  purpose: key-encryption
  environment: production
  owner: customer-platform

assessment:
  key_material_exposed: unknown
  unauthorized_usage: confirmed
  affected_data_scope: under-investigation

containment:
  credential_revoked: true
  principal_restricted: true
  key_disabled: pending-impact-review

recovery:
  replacement_key_id: pending
  rewrap_status: not-started
  data_integrity_check: pending

evidence:
  audit_case: SEC-CASE-1042
  request_ids:
    - req-example-001
~~~

Values are illustrative. Real incident records must match organizational schemas and incident management systems. Never store secrets, private keys, or plaintext in records.

## 25. Communication and reporting during an incident

Information should be shared on a need-to-know basis following response procedures:

- Incident Commander needs status, severity, decisions, and blockers.
- Key Owner needs consumer lists, dependent data, and transition plans.
- Application Owners need ETAs, key reference changes, and verification steps.
- Security and audit need evidence, scope, timeline, and handling decisions.
- Affected stakeholders need accurate updates per organizational notification procedures.

Never send key material or credentials over reporting channels. To identify keys, use key IDs, versions, certificate serials, or appropriate fingerprints.

Each update should distinguish verified facts from unknowns, next actions, owners, and update timestamp. Avoid claiming data is safe before completing scope and access assessments.

## 26. Post-incident: root cause and improvements

After recovery, hold a post-incident review:

1. Construct a timeline from initial indicator to containment, rotation, and recovery.
2. Identify root causes: overly broad permissions, misplaced secrets, unmonitored pipelines, application bugs, or operational gaps.
3. Evaluate why existing preventive and detective controls did not catch the incident sooner.
4. Identify affected data, systems, and stakeholders.
5. Document decisions to disable, revoke, rotate, rewrap, re-encrypt, and retain old keys.
6. Create action items with owners, deadlines, and completion criteria.
7. Update inventories, policies, runbooks, alert rules, and access review procedures.
8. Re-drill the scenario after changes to verify improvements are effective.

Never use post-incident reviews to assign personal blame. The objective is understanding the technical and procedural conditions that allowed the incident and reducing recurrence risk.

## 27. Mistakes to avoid

- Rotating keys without revoking exposed credentials or administrative privileges.
- Disabling a key immediately without assessing decryption and restore impact, unless urgent containment demands it.
- Re-wrapping DEKs and concluding data is safe when DEKs themselves may be exposed.
- Re-encrypting while forgetting backups, replicas, archives, or unconverted objects.
- Destroying the old key before verifying dependent data and recoverability.
- Replacing a private signing key without updating public keys or trust stores at consumers.
- Reissuing a certificate without revoking the old certificate when the private key was compromised.
- Assuming non-exportable keys cannot be abused via `Decrypt` or `Sign` APIs.
- Inspecting only KMS logs while ignoring IAM, secret manager, application, and deployment logs.
- Putting suspected exposed key material or credentials into incident tickets.
- Failing to verify whether principals can re-grant permissions after containment.
- Closing the incident once dashboards quiet down without verifying consumers and dependent data.

## 28. Pre-incident readiness checklist

- [ ] Every production key has an owner, purpose, classification, and consumer inventory.
- [ ] KEK–DEK–data object mappings exist for envelope encryption systems.
- [ ] Emergency procedures exist to revoke credentials, restrict principals, and disable keys.
- [ ] Designated KMS/HSM operators and incident commanders are assigned.
- [ ] Audit logs ship to a separate domain with integrity protection and proper retention.
- [ ] Events are queryable by key ID, version, principal, operation, and request ID.
- [ ] Copies of policies, metadata, and configurations needed for investigation are retained.
- [ ] Procedures exist to generate new keys and grant permissions to valid workloads.
- [ ] Rewrap and re-encryption workflows have been tested.
- [ ] Plans exist to update signing keys, certificates, JWKS, and trust stores.
- [ ] Backups and restores have been tested with required key versions.
- [ ] Criteria exist to decide keeping, disabling, or destroying old keys.
- [ ] Runbooks include owner contacts and severity-based escalation.
- [ ] Key compromise drills have been held and containment/recovery times recorded.

## Conclusion

A key compromise runbook turns responses to key exposure or abuse into a coordinated, verifiable, and repeatable workflow. Responders must distinguish key material exposure, unauthorized key usage, and credential compromise; identify key types and dependent data; preserve audit evidence; and restrict attacker privileges and activity. Replacement methods depend on the key's role: DEKs may require data re-encryption, KEKs may require DEK rewrapping, signing keys require updating trust metadata and related certificates, and KMS credentials require revoking identities and permissions. Recovery completes only when consumers use new keys, data is verified, permissions are reviewed, and old keys sit in controlled states. Runbooks must be drilled periodically so operations teams respond rapidly while preserving recoverability and forensic evidence.
