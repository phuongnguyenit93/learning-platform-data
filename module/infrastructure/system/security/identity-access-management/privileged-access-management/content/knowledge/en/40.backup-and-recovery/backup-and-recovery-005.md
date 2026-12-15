# Offline recovery credential

## 1. Objectives and problem to solve

A Privileged Access Management (PAM) platform may protect administrative accounts very well during normal operations yet still cause a deadlock when PAM itself goes down. The hypervisor admin password sits in the vault; the vault runs on a VM needing the hypervisor to boot; the account to unlock the vault logs in through a failing Identity Provider (IdP). Backups still exist, yet nobody has a valid access path to begin recovery.

An **offline recovery credential** is authentication information or a physical authentication token prepared and stored offline to support an approved recovery path when normal access mechanisms are unavailable. It may be a local recovery account password, a hardware authentication key, a protected private key, or a component of a key-recovery mechanism. The specific form must fit the target system.

In the Backup and Recovery chapter, this lesson focuses on the question: **How do we regain the access needed to recover PAM while still controlling who uses that privilege, for what purpose, and when it ends?**

After this lesson, learners can:

- Distinguish data backups, login credentials, and key recovery material.
- Identify circular dependencies that render "backup" credentials unusable during an incident.
- Design a recovery kit with authorization, custodians, versioning, and handover trails.
- Execute activation, usage, replacement, and resealing workflows.
- Define test criteria proving the recovery path actually works.

A credential kit locked in a safe that has never been tested is insufficient to prove recoverability.

## 2. Understanding "offline" accurately

### 2.1. Stored offline differs from authenticating without a network

A password sealed on paper can be stored completely offline. When used, the corresponding account may still require network connectivity to the target service.

Similarly, a hardware security key kept in a safe does not keep a cloud service working during a provider outage. It can eliminate reliance on a phone or normal authenticator app, yet the target service must still receive and process the login request.

Answer two questions separately:

1. Where is the credential stored, and can it be retrieved when normal services fail?
2. Which systems must be operating for that credential to be accepted?

If the second answer still includes the very component suffering the outage, the design does not cover that scenario.

### 2.2. Easily confused concepts

| Component | Role | What must not be inferred |
|---|---|---|
| PAM backup | Restores data and configuration within product scope | Having a backup does not mean having backup-store access or decryption keys |
| Recovery account | Identity authorized to perform recovery tasks | Account existence does not prove the credential is current or privileges remain active |
| Offline recovery credential | Means to prove access authorization along a recovery path | Being stored offline does not guarantee authentication works without network |
| Backup decryption key | Decrypts a backup or corresponding dataset | This key is not inherently a PAM login password |
| KMS unseal or recovery material | Performs functions per product mechanism | Unlocking data does not automatically grant an administrative session |
| Runbook and manifest | Operational instructions, kit identification, version control | Guidance documents should not contain secrets in widely circulated copies |

A system may require several components from the table. Do not collapse everything into an imaginary "master password" and treat it as a universal solution.

### 2.3. Relationship to break-glass, JIT, and JEA

Break-glass is a conditional emergency-privilege workflow. An offline recovery credential is one component that workflow may use.

In normal operations, Just-in-Time (JIT) and Just Enough Administration (JEA) bound privilege duration and scope. However, the JIT granting path may depend on the failing PAM or IdP. Recovery design must predetermine which mechanisms still work in that situation.

Recovery exceptions must have purpose, owners, and compensating controls. Never automatically turn every recovery account into an unrestricted superuser across all systems.

## 3. Designing around failure scenarios and circular dependencies

### 3.1. Start from outage conditions

Before choosing tamper-evident paper, encrypted media, or hardware tokens, describe the incidents that must be survived.

| Scenario | Lost capability | Question to prove |
|---|---|---|
| PAM or vault unavailable | Secret retrieval, privilege grants, session proxy | Is there an approved target admin path that does not require the vault? |
| IdP or federation outage | SSO, certain authentication methods | Is the recovery account independent of the failing IdP? |
| Management network disrupted | VPN, bastion, DNS, routing | Do responders have an actually usable console or out-of-band management path? |
| Primary datacenter loss | Servers, on-site safes, on-site responders | Are backup copies, tools, and authorized staff at another site? |
| Intrusion incident | Trustworthiness of accounts, workstations, and logs | How to avoid typing recovery credentials onto a potentially compromised device? |
| KMS/HSM or key service fault | Backup decryption or data opening | Is there a product-supported and tested recovery mechanism? |
| Target cloud service outage | APIs, control plane, login | Which parts must wait for the provider and which parts can the organization recover? |

Credentials address only part of the recovery path. They cannot fix severed fiber, lost power, or a completely down target authentication service.

### 3.2. Illustrating a circular dependency

~~~mermaid
flowchart LR
    A[Need to boot PAM VM] --> B[Need hypervisor admin]
    B --> C[Credential lives only in PAM]
    C --> A
    D[Approved offline recovery kit] --> E[Console path and independent identity]
    E --> B
~~~

The goal of the recovery kit is to provide a usable starting point to break this loop. That starting point must still enforce physical controls, identity controls, and usage bounds.

When analyzing, map the "minor" dependencies too:

- Approvers' phone numbers are only lookupable in a failing corporate directory.
- Safe combinations are stored inside the same vault.
- Backup-reading hardware is inside the lost facility.
- Decryption tools must be downloaded from the Internet while the site is isolated.
- Local accounts are blocked by policy from logging in via the planned console path.
- The recovery workstation lacks required certificates, drivers, or configuration.

An offline-readable runbook and backup contact list can be just as critical as the credential itself.

## 4. Inventorying recovery kits by purpose and privilege boundary

### 4.1. Select the minimum privilege set to start recovery

Do not export the entire vault into an offline secret store just to "cover every case". Doing so drastically widens exposure and makes updates very hard to control.

Instead, identify the resource set required for the recovery bootstrap path:

1. Independent administrative access or console path.
2. Infrastructure hosting the PAM components requiring recovery.
3. Backup repository and backup reading tools.
4. Required decryption keys or mechanisms.
5. Administrative recovery identity of the PAM product itself.
6. Mandatory foundational services per actual architecture.

This order is an analysis checklist, not a recovery sequence applicable to every system. Relationships among databases, key services, and applications must follow the specific deployment's documentation and tests.

### 4.2. What should a credential management record show?

| Attribute | Meaning |
|---|---|
| Recovery ID | Stable management ID containing no secrets |
| System and environment | Exact target; distinguishes production, standby, and lab |
| Purpose | Permitted tasks, such as infrastructure bootstrap or configuration recovery |
| Associated identity | Corresponding account or authentication object |
| Granted permissions | Scope of privileges and rationale |
| Remaining dependencies | Network, console, independent IdP, devices, key services |
| Owner | System owner and lifecycle manager |
| Material custodians | Roles responsible for safekeeping, with alternates |
| Kit version | Used to spot outdated kits or un-updated distributions |
| Test evidence | Test date, scenario, results, and open issues |
| Replacement triggers | After use, suspected compromise, custodian change, or related config change |

Operational catalogs may record safe IDs or site codes per internal classification, but should not publicly expose full details enabling one person to locate and open every recovery kit.

Routine service accounts should not be reused as recovery accounts simply because they already hold permissions. Mixing purposes blurs usage scope, application dependencies, and accountability trails.

## 5. Safekeeping: confidentiality, availability, and accountability

### 5.1. Choosing formats by credential type

**Sealed paper** can suit a manually enterable password or recovery code. Control printing, drafts, printers, witnesses, envelopes, and tamper indicators. Paper is unsuitable for arbitrary binary data or replacing complex key-recovery workflows.

**Encrypted media** can hold bundles requiring reading tools. Test decryption on the recovery device; control required software, interfaces, batteries, and media health. The key to open the media must not depend solely on the system being recovered.

**Hardware authenticators** can protect keys without plaintext export. Prepare backup devices or alternate paths per target-system support. Some keys are non-exportable; "device backup" does not always mean cloning the same private key.

**Threshold key-recovery material** applies only when supported by the approved product or tool. Clearly understand which functions that material recovers and do not confuse it with login credentials.

### 5.2. Dual control and split knowledge are not identical

Dual control requires multiple people to participate in a sensitive action, such as two people jointly verifying and opening a recovery kit.

Split knowledge divides knowledge or secret material so no single individual holds enough information. If a system supports threshold mechanisms, it can require a minimum subset from the custodian group.

Do not cut a password in half and treat it as a cryptographic secret-sharing scheme. Ad-hoc splitting invites reassembly errors, reduces availability if one holder is lost, and lacks the security properties of properly designed threshold mechanisms.

An illustrative "two of three custodians required" model is meaningful only when:

- The actual mechanism supports the threshold or dual-control rules are clearly defined.
- Each custodian holds an appropriate scope of responsibility.
- No single person or service holds all components.
- Cases where one custodian is unreachable have been tested.
- The organization has procedures to replace custodians and rotate associated material.

This is an organizational design choice, not a universal mandatory threshold for every PAM system.

### 5.3. Backups must survive common failures

Two envelopes in the same drawer provide no site-loss resilience. Two kits at two facilities are still not independent if one person can retrieve both or all contacts depend on the same email system.

Evaluate independence across location, custodians, communication channels, power, and physical access paths. Also limit copy counts: every additional copy creates extra inventory, update, and revocation burden.

Tamper-evident seals help detect some signs of interference; they do not guarantee secrets were not copied. If a seal looks abnormal or material is missing, follow suspected-compromise procedures.

### 5.4. Do not turn evidence records into secret stores

Handover logs should record only kit ID, sender/receiver, timestamp, seal status, and necessary check results. Do not photograph credential contents to prove handover.

Avoid recording secrets in tickets, chat apps, command lines, shell history, screenshots, or session recordings. If a recording tool might capture credentials during entry, design an approved way to protect sensitive input while preserving action trails.

Do not store direct password hashes in manifests as a "non-disclosing" check. Secret hashes can aid offline guessing, especially for lower-entropy secrets. Track versions and authentication test evidence instead of publishing password fingerprints.

## 6. Packaging recovery kits and version management

### 6.1. Separating operational instructions from secret material

A recovery kit can have three management layers:

1. **Coordination documentation:** activation criteria, authorized approvers, contacts, and termination criteria.
2. **Technical manifest:** target, kit ID, related config versions, required tools, and test evidence.
3. **Secret material:** credentials, keys, or devices protected under dedicated mechanisms.

These three layers need not be three separate files. What must be ensured is that someone reading a runbook does not automatically read secrets, while someone authorized to use secrets has sufficient guidance not to target the wrong system.

The illustrative manifest below contains metadata only, not a mandatory product schema:

~~~yaml
recovery_id: PAM-REC-BOOTSTRAP-A
bundle_version: 7
environment: production
purpose: "Bootstrap PAM infrastructure recovery management path"
target: "hypervisor-management-console"
identity_reference: "local-recovery-account-A"
secret_location_reference: "SEALED-PACKAGE-A7"
approval_policy_reference: "RECOVERY-POLICY-01"
required_custodians: 2
dependencies:
  - "Tested independent management console"
  - "Controlled recovery workstation"
permitted_actions:
  - "Check infrastructure health"
  - "Start components per PAM recovery runbook"
last_test_reference: "DRILL-REC-042"
reissue_required_after:
  - "Credential use or suspected compromise"
  - "Credential change on target system"
  - "Custodian change requiring material reissue"
~~~

Names and IDs in the example are synthetic. Never insert real secrets into this template when placing it in shared documentation repositories.

### 6.2. Having backups is not enough without decryption capability

Manage relationships among backups, corresponding keys, product versions, and recovery tools. Not all key material can be exported or backed up identically.

When recovering encrypted data from an older timestamp, today's active key may not be the material needed to decrypt that data. Conversely, do not retain all historical keys indefinitely without policy: retention duration must align with data still needing recovery and access restrictions.

For HSM/KMS or hardware-bound keys, verify migration procedures, device replacement, backup restoration, and vendor conditions. A file labeled "key backed up" does not prove the target environment can use that key.

### 6.3. Updates must be a reconciled process

A recovery kit lifecycle can be depicted as:

~~~mermaid
flowchart LR
    A[Prepare] --> B[Test]
    B --> C[Seal and store]
    C --> D[Authorized activation]
    D --> E[Logged usage]
    E --> F[Replace and test]
    F --> C
    C --> G[Revoke on change]
    G --> A
~~~

When changing credentials on a target system, do not update just one copy in a repository. Inventory every managed recovery copy and every authorized storage location for that credential.

Pay special attention to transition phases:

- If changed on the target first and packaging fails, copies in the safe may already be invalid.
- If new copies are packaged before the target accepts them, new kits are not yet usable.
- If old copies are retired too early before new ones are tested, the sole recovery path can be lost.

Change runbooks need execution windows, proof that the target accepts the new credential, distribution reconciliation, and fallback plans for mid-update interruptions. Exact transition mechanics must follow product capabilities; never create multiple parallel active credentials unless the system safely supports it.

## 7. Activation and usage workflow during an incident

### 7.1. Step 1 — Confirm need and scope

The incident coordinator documents affected services, failed normal access paths, and the objective required from recovery.

Distinguish two scenarios:

- **Availability incident:** the system is down with no evidence of intrusion.
- **Suspected intrusion:** identities, devices, or configurations may be untrustworthy.

In the second scenario, using credentials on a potentially compromised machine or network can expose the recovery path itself. Coordinate with incident response to select a trusted operating environment and preserve relevant evidence.

### 7.2. Step 2 — Approve via surviving mechanisms

Verify requester and approver identities over pre-established channels. Do not rely solely on a "very urgent" message from a potentially compromised email account.

If the ticketing system is down, use backup forms or incident logs with unique temporary IDs. Synchronize evidence back to the primary system once service returns.

If a primary approver is unreachable, invoke pre-approved alternates or escalation branches in policy. Do not bypass multi-person requirements simply under time pressure.

### 7.3. Step 3 — Retrieve and inspect the recovery kit

Custodians and witnesses inspect:

- Recovery ID, version, and target match the incident.
- Seal or physical media integrity.
- Usability of tools, devices, and runbooks.
- No indication the kit has been revoked or superseded.
- Operating path meets defined trust conditions.

Open only the material needed for the current step; avoid pulling out every credential simultaneously.

### 7.4. Step 4 — Authenticate and execute scoped actions

Before entering credentials, verify you are connecting to the right target using appropriate checks: system identity, certificates, managed host key fingerprints, or physical console to the exact device.

Execute authorized tasks and log operator, time, target, changes, and outcome. If the system supports individual operator accounts, use them to strengthen accountability. If forced to use a shared recovery account, correlate technical logs with approval and witness records to attribute actions.

Never reuse that credential to access additional out-of-scope systems just because it also logs in there.

### 7.5. Step 5 — Restore normal administrative paths

Once PAM returns, verify actual required functions, not just running processes:

- Administrative authentication works via normal paths.
- Policies and permission scopes are accurate.
- Needed secrets can be delivered to authorized people or workloads.
- Access sessions and logs are handled as designed.
- Credential rotation jobs and target connections have clear status.

A working login portal does not prove full PAM service recovery.

### 7.6. Step 6 — Close emergency rights and reissue the kit

Terminate sessions, revoke temporary rights, and handle active tokens or sessions per system capabilities. For passwords or private keys exposed to operators, replace or revoke per procedure. For non-exportable hardware tokens, decide whether re-registration or replacement is needed based on whether device control was lost or compromise is suspected.

Next, test the replacement kit, redistribute managed copies, retire old copies, and reseal. Do not mark an incident closed while the sole recovery kit still holds credentials already changed on targets.

## 8. Evidence when monitoring systems are also down

Evidence design may include:

| Evidence | Required content | Content to avoid |
|---|---|---|
| Activation record | Reason, requester, approvers, scope, incident ID | Secrets or recovery codes |
| Kit-opening record | Kit ID, version, custodians, witnesses, seal condition | Photos of envelope contents |
| Action log | Operator, target, action, outcome, timestamp | Passwords in commands, tokens in URLs |
| Technical logs | Logins, privilege, config, or credential changes | Dumping full logs without assessing sensitive data exposure |
| Closure record | Session end, revocation/replacement, testing, resealing | Simply writing "done" without reconciliation |

If SIEM is down, record locally on controlled media and preserve target system logs where feasible. When services return, reconcile and ingest evidence, explicitly noting any data that could not be collected.

Record clock skew across devices to explain event ordering. Never alter history to make timestamps appear aligned.

Checksums of an evidence bundle help detect tampering if reference values are separately protected. They do not by themselves prove who created the evidence or prevent altering both data and checksum. Signing, storage, and access controls must match organizational assurance needs.

## 9. Practice scenario: PAM and SSO both unavailable

### 9.1. Hypothetical context

An organization uses PAM to deliver infrastructure admin credentials and record privileged sessions. PAM runs on virtualization infrastructure. Routine operational logins use SSO.

After an infrastructure failure, both PAM and administrative SSO are unusable. Backups exist in a separate store, yet infrastructure admin privileges are needed to stand up the recovery environment.

Prior to the incident, the organization prepared:

- A designated local recovery identity for infrastructure management.
- Sealed authentication material with managed copies at a backup site.
- Tested console paths and recovery workstations.
- Separately managed backup-store access and decryption material.
- Runbooks with alternate approvers and offline incident forms.

### 9.2. Execution

1. Coordinator confirms normal admin paths are down and declares recovery scope.
2. Two people per internal policy verify the request and hand over the exact version of the recovery kit.
3. Operator verifies the target console, logs in with the recovery identity, and restores permitted infrastructure components.
4. Recovery team uses the exact compatible backup and key material following product sequence.
5. Team verifies PAM operations, authentication, permissions, logs, and target connections.
6. Team reconciles credentials that may have drifted between the backup and running systems.
7. Close emergency sessions, handle used credentials, test new kits, and reseal.
8. Complete evidence reconciliation and capture lessons learned.

### 9.3. Hard problem: credentials in backups may be stale

Suppose the PAM backup was taken before a password rotation on a target server. After restore, PAM may hold the old password while the target server accepts the new password.

Successfully restoring the PAM database does not solve this discrepancy. A reconciliation and state-re-establishment workflow per product is required using an active authorized identity or management path.

Do not try passwords in bulk to "guess the right one", and do not roll back passwords across all targets just to match the backup without assessing workload impact.

Therefore, recovery testing must include post-backup rotation cases. This is a state synchronization issue, distinct from whether the backup file is readable.

### 9.4. Measuring recoverability

Example drill with an internal 90-minute completion goal:

| Stage | Illustrative duration |
|---|---|
| Incident confirmation and approval | 10 min |
| Retrieving recovery kit and preparing console | 15 min |
| Restoring infrastructure, data, and dependencies | 40 min |
| Verifying admin path and PAM functions | 15 min |
| Total to defined recovery milestone | 80 min |

These numbers are illustrative only, not PAM standard benchmarks. Organizations must clearly define the RTO milestone: it may be restoring a critical function or the entire planned service.

Credential replacement, evidence reconciliation, and resealing remain workflow closure conditions even if performed after service restoration. Do not omit credential-retrieval time from measurements simply because it is a physical step.

RPO reflects acceptable data loss by recovery point. Freshness of the recovery kit relates to current credentials and configurations; both metrics are related yet non-interchangeable.

## 10. Controlled testing of recovery paths

### 10.1. Document walkthroughs vs. technical drills

Tabletops help operations learn who does what and which approvals are missing. Technical drills confirm credentials are still accepted, tools read data, and console paths actually work.

A test requires approved scope, stop conditions, an owner, and safeguards against production impact. Parts can be tested in suitable environments, followed by clearly noting what was not proven against live systems.

Do not deliberately disrupt the production IdP merely to test a recovery account. Dependencies can be simulated or scoped in an authorized test environment.

### 10.2. Fault-testing matrix

| Test condition | Expected outcome | Failure indicator to record |
|---|---|---|
| Do not fetch secrets from PAM | Recovery kit obtained via backup process | Runbook or safe code stored only inside PAM |
| Normal SSO path unavailable | Recovery identity still passes designed authentication | Login redirects to the failing IdP |
| One custodian absent | Valid alternate branch still meets control requirements | Dual control dropped or no alternate available |
| Primary site inaccessible | Kit and tools retrieved at backup site | Backup copy has secrets but lacks reading hardware |
| Outdated kit mistakenly presented | Version mismatch caught before use | Missing kit ID or revocation list |
| Rotation occurred after backup | Drift detected and handled per runbook | Only checked PAM UI, skipped target connectivity |
| SIEM temporarily unavailable | Backup evidence collected and reconciled later | Unknown who used shared account |
| Credential suspected compromised | Revocation and reissue path works | Credential shared across too many targets for controlled change |

Testing frequency is driven by risk, operational requirements, and policy. Beyond periodic schedules, consider re-testing after changing auth mechanisms, access configs, custodians, storage sites, or recovery architecture.

### 10.3. Meaningful PASS criteria

A PASS result must show:

- The recovery kit was retrieved by authorized personnel within target time.
- Identities and targets were verified.
- Credentials worked under the chosen dependency-loss scenario.
- Privileges were sufficient for required tasks and properly scoped.
- Evidence of approval, usage, and outcomes exists.
- Credentials or materials requiring post-test replacement were handled.
- The recovery kit returned to ready state at the right version.

If a credential was unsealed during a drill, handle its exposure status per policy. Simply placing it back into the old envelope does not prove the lifecycle was completed.

## 11. Common design mistakes and fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Storing recovery credentials only inside the vault | No starting point when vault fails | Prepare a protected, tested independent bootstrap path |
| Putting backup decryption keys with backups without separation | Backup reader can gain decryption capability | Separate access and protect keys appropriately |
| Printing all enterprise secrets | Massive exposure, hard updates, stale copies | Select minimal recovery privilege set, version each kit |
| Assuming recovery means disabling MFA | Creates weak or non-compliant access paths | Design and test independent auth; exceptions need policy |
| Changing target passwords while forgetting offline kits | Recovery kit fails login when needed | Tie kit updates into change and reconciliation workflows |
| Only one person knows everything | Availability loss or lack of separation of duties | Maintain alternates and coordination mechanisms |
| Using recovery credentials daily | Defeats emergency purpose, increases exposure | Separate daily ops and monitor every recovery use |
| Treating offline devices as malware-proof | Credentials can be stolen when plugged in or used | Control entry environment, media, and workstations |
| Checking only that envelopes remain in the safe | Does not prove credentials, privileges, and paths work | Drill both authentication and controlled recovery tasks |
| Restoring without reissuing kits | Used secrets persist or new kits are missing | Complete revocation, replacement, testing, and resealing before closing |

## 12. Self-check questions

### Question 1: A password sits on paper offline. Is that enough to say the system can recover when the IdP fails?

Not enough. Check where that account authenticates, whether it redirects to the IdP, whether privileges remain active, and whether the access path to the target works.

### Question 2: Why not put backup decryption keys and all credentials onto one USB drive?

Consolidating creates a huge single point of data loss and privilege compromise. Beyond media protection, analyze who can retrieve each component, who can decrypt, replaceability, and impact if the USB is lost. Specific designs must balance availability with separation of duties.

### Question 3: Can a password hash prove the copy in the safe is still valid?

Hashes do not prove the target system currently accepts the credential and can create offline-guessing risk. Version management and controlled authentication tests are more appropriate for this goal.

### Question 4: PAM restored cleanly, yet connecting to a server returns bad password. Why?

The backup may contain credentials prior to the latest rotation on the server. Reconcile state and restore credential management relationships per procedure rather than checking backup file integrity alone.

### Question 5: If the primary approver is unreachable, is it reasonable to drop the two-person requirement?

Only follow alternate branches pre-approved in policy. Plans must prepare backup roles and identity verification methods; time pressure does not confer authority to bypass controls.

### Question 6: When is a recovery usage considered finished?

When recovery objectives are verified, emergency sessions and privileges are closed, credentials needing replacement are replaced, the recovery kit is ready again, and evidence is reconciled. Track this milestone separately from initial service restoration.

## 13. References

Procedures, checklists, and examples in this lesson are illustrative designs; map them to actual product capabilities and organizational policies.

- [Microsoft Learn — Manage emergency access accounts in Microsoft Entra ID](https://learn.microsoft.com/en-us/entra/identity/role-based-access-control/security-emergency-access): platform-specific example on emergency accounts, diverse auth methods, safekeeping, and testing. Do not apply Entra settings verbatim to every PAM product.
- [NIST SP 800-57 Part 1 Revision 5 — Recommendation for Key Management: General](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-57pt1r5.pdf): foundational reference on key management and key-usability recovery planning. This lesson does not classify all credentials as cryptographic keys.
