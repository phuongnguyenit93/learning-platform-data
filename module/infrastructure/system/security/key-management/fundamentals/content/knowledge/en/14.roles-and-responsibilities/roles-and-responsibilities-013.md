# Access review: reviewing access and usage permissions for cryptographic keys

## 1. Why is access review critical in key management?

An enterprise uses **KMS/HSM** to protect the payment system's KEK and the document-issuance service's private signing key. Keys are generated with sound algorithms inside controlled hardware under rotation policies. Yet after a deployment, a reporting service account retains extra **Unwrap/Decrypt** rights across multiple keys; an employee who transferred departments keeps key-policy editing privileges; and an emergency account stays active long after an incident ended.

If teams inspect only **whether keys were exported in plaintext**, they miss the primary threat: an unauthorized principal can still **invoke keys via API**. An attacker compromising a principal with `Sign` permission can forge valid signatures without knowing the private key. Likewise, a principal holding broad KMS `Unwrap` access can recover DEKs to decrypt data even when the KEK is non-exportable.

**Access review** is the systematic review of **access rights and cryptographic operation permissions** held by users, workloads, service accounts, groups, roles, and third parties over **keys, KMS/HSMs, secret stores, data, and trust mechanisms**. Reviews confirm permissions remain **necessary, valid, properly scoped, approved, time-bounded, and owned**.

A thorough access review answers five questions:

1. **Who** can actually invoke cryptographic operations or modify policies?
2. **On which keys/resources**, belonging to which tenant, environment, and purpose?
3. **Which operations** are permitted: Encrypt, Decrypt, Sign, Unwrap, DeriveKey, Export, ChangePolicy...?
4. **Why does the permission exist**, who approved it, until when, and is it used properly?
5. **Which rights must be kept, reduced, revoked, or investigated**, and where is enforcement evidence?

Within **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, access review ties together the **key lifecycle**, **symmetric/asymmetric cryptography**, **digital signatures**, **KMS/HSM**, **envelope encryption**, **IAM**, **auditing**, and accountable key roles.

### Learning objectives

After this lesson, you will be able to:

- Distinguish access review from **policy review, access requests, recertification, technical audits**, and incident response.
- Model **subject – entitlement – resource – operation – context** in cryptographic access governance.
- Analyze **effective permissions**, including group inheritance, role assumptions, resource policies, grants, trust relationships, cross-account paths, and fallback access.
- Build a **RACI** across key owner, data owner, custodian, administrator, security reviewer, auditor, workload owner, and approver.
- Apply **least privilege, separation of duties, just-in-time access, dual control**, and emergency privilege handling.
- Review access for **DEKs, KEKs, root keys, signing keys, MAC keys, ECDH/session keys, trust stores, and recovery materials**.
- Design **periodic, event-driven, and continuous** review cadences so departed staff or retired keys never keep excess access.
- Use evidence from **KMS/HSM, IAM, inventory, runtime, audit logs, and tickets** without exporting secrets.
- Read a **Java 17** example analyzing access snapshots, flagging anomalous grants, and producing review items.
- Manage **findings, remediation owners, deadlines, retests, and sign-offs** aligned with real risk.

## 2. Where does access review sit in the control system?

Access review is not merely emailing a manager "do you still need this account?" It forms part of a closed loop:

~~~mermaid
flowchart LR
    REQ["Access request + business rationale"] --> APPROVE["Owner/approver evaluates"]
    APPROVE --> PROVISION["IAM/KMS/HSM grants scoped access"]
    PROVISION --> USE["Workload uses key"]
    USE --> LOG["Auditing and monitoring"]
    LOG --> REVIEW["Access review: effective access + need"]
    REVIEW --> DEC{"Keep / reduce / revoke / investigate?"}
    DEC -->|"Keep with justification"| USE
    DEC -->|"Reduce or revoke"| FIX["Modify grants, roles, sessions, credentials"]
    FIX --> VERIFY["Verify new effective access"]
    VERIFY --> LOG
~~~

### 2.1. Distinguishing related activities

| Activity | Core question | Primary output |
| --- | --- | --- |
| **Access request** | Should this principal receive new access? | Approval and new scoped grant |
| **Provisioning** | How do we configure IAM/key policies/grants properly? | Access provisioned in systems |
| **Access review/recertification** | Are **existing** permissions still needed and accurate? | Keep/reduce/revoke/investigate decisions, evidence |
| **Cryptographic policy review** | Are rules on algorithms, lifecycles, and access still sound? | Updated or confirmed policy baseline |
| **Key inventory review** | Are key lists, owners, custodians, and states accurate? | Reconciled inventory |
| **Key usage monitoring** | Who is actively using rights and are there anomalies? | Alerts, investigations, and audits |
| **Incident response** | Is access or a key being abused or exposed right now? | Containment, investigation, recovery |

For example, a **policy review** concludes tenant DEKs must restrict Decrypt tightly. An **access review** reveals which roles actually hold Decrypt on those key IDs and whether every one still needs it.

### 2.2. Access review does not replace runtime authorization

When an application receives an invoice-read request, it must still authenticate callers and check **tenant/resource ownership** before each sensitive call. An access review approving workload access **does not authorize the workload to read every invoice**.

**Review is a governance preventive/detective control; authorization must be enforced at operation time.** Both layers complement each other.

### 2.3. Access review does not prove key material was never exposed

Even if every grant is revoked today, an attacker who previously copied a plaintext DEK or private key **still holds that copy**. Therefore distinguish:

- **Permission exposure:** overly broad or unjustified access rights.
- **Key usage compromise:** KMS/HSM API rights abused without authorization.
- **Key material compromise:** raw secret extracted from managed boundaries.
- **Data compromise:** related plaintext or ciphertexts/DEKs accessed.
- **Policy compromise:** ability to alter grants, trust, key state, or erase evidence.

Access review outcomes must record **risk category** rather than assuming "revoking the permission fixes everything."

## 3. Units under review: subject, resource, operation, and context

To make reviews verifiable, express each permission as an **entitlement**:

~~~text
Entitlement =
  Subject/Principal
  + Resource/Key ID or resource scope
  + Action/Operation
  + Conditions/Context
  + Grant source and trust path
  + Expiry/Approval/Owner
  + Effective status and audit evidence
~~~

### 3.1. Subjects are not only humans

Common subjects include:

- **Humans:** security engineers, key admins, custodians, auditors, incident responders.
- **Workload identities:** Java microservices, batch jobs, serverless functions, container workloads.
- **Service accounts:** non-human principals for CI/CD, integrations, or backups.
- **Groups/roles:** IAM groups, assumed roles, inherited permissions.
- **Cross-account/federated identities:** external organizations or partners granted access.
- **Emergency identities:** break-glass accounts, HSM recovery operators.
- **Device/agent identities:** monitoring agents or vendor HSM clients.

A departed employee may have their personal login disabled while still holding an active **service token, smart card, or shared credential**. Reviews must inspect **real execution paths**.

### 3.2. Resources are not only key names

| Resource | Example | Impact of improper access |
| --- | --- | --- |
| **DEK** | Key encrypting tenant A invoices | Exposure of corresponding data |
| **KEK/KMS key** | Key wrapping many DEKs | Can unwrap many data keys |
| **Root/master/derivation key** | IKM deriving child keys | Broad DeriveKey access hits multiple purposes |
| **Private signing key** | Signs manifests/receipts/JWTs | Can forge signatures |
| **HMAC key** | Authenticates internal webhooks | Can forge MACs if secret/GenerateMac accessible |
| **Trust store/JWKS registry** | Trusted public verification keys | Can swap verification keys to accept rogue signers |
| **KMS key policy/grant** | Administrative rights on a key | Can re-grant revoked permissions |
| **HSM partition/quorum** | Hardware operational boundary | Can alter key attributes, recover, or destroy |
| **Backup/recovery shares** | KEK/root recovery | Can reconstruct or lose decryption capability |
| **Audit logs/control plane** | Sign/Decrypt/grant logs | Can conceal misuse |

A role lacking Decrypt yet holding **UpdateKeyPolicy/CreateGrant** can still re-grant Decrypt to itself. Never search solely for direct Decrypt actions.

### 3.3. Context of access

A grant may be valid only when conditions align:

- **Environment:** production vs. staging, never mixed.
- **Tenant/data class:** strictly authorized group resources.
- **Purpose:** wrap DEKs, sign releases, encrypt invoices, verify HMACs...
- **Operation:** Encrypt vs. Decrypt; Sign vs. Verify.
- **Resource ID/version:** explicit set of controlled key IDs or aliases.
- **Time:** grant expiration; maintenance-window constraints.
- **Network/device/workload identity:** allowed callers where supported.
- **Approval/ticket:** linked to an active approved change.
- **Cryptoperiod/key state:** whether the key remains valid for that operation.

**Resource/key permissions do not solve business authorization.** KMS may see "tenant A" in encryption context yet has no idea whether user X may view **invoice #154**.

## 4. Roles and responsibilities: who decides?

### 4.1. Role matrix

| Role | Access review responsibilities | Should not have by default |
| --- | --- | --- |
| **Key owner** | Confirms use cases, purposes, key lifetimes, and needed rights | Raw KEKs/private keys |
| **Data/application owner** | Justifies which tenants/datasets workloads require | Arbitrary key policy modification |
| **Key custodian** | Supplies inventory, states, custody, access paths, recovery evidence | Decrypt/Sign across all data |
| **IAM/KMS/HSM administrator** | Exports effective grants, applies approved changes | Self-approving own permissions |
| **Security/access reviewer** | Evaluates entitlements, risk, SoD, and exceptions | Raw key usage rights |
| **Independent verifier/auditor** | Inspects evidence and confirms closure | Modifying logs or policies |
| **Risk/exception approver** | Accepts residual risk within bounded authority | Blanket exemptions from security baselines |
| **Incident responder** | Isolates rights upon suspected misuse, preserves evidence | Permanent break-glass privileges |
| **Principal owner/manager** | Confirms identities stay active and match real job duties | Deciding technical key usage unilaterally |

### 4.2. Assigning RACI responsibilities

In RACI, **R** executes, **A** holds final accountability, **C** is consulted, and **I** is informed.

| Activity | Key owner | Custodian/KMS admin | App owner | Security reviewer | Auditor |
| --- | --- | --- | --- | --- | --- |
| Define required Decrypt/Sign | A | C | R | C | I |
| Collect entitlements/effective rights | C | R | R for app layer | A | C |
| Decide keep/reduce/revoke | A per risk scope | C | R explains need | R evaluates | C |
| Execute revocations/grant reductions | I | R | C | A/oversee | I |
| Retest/reconcile updated permissions | C | C | C | R | A or independent confirm |
| Update inventory and audits | A/C | R | C | R checks | C |
| Emergency containment | I/C | R per runbook | R when involved | A/coordinate | I |

**Not every organization uses this exact table.** What is mandatory is preventing self-approval loops: one person must never **self-request, self-grant, self-verify, and self-delete evidence** on high-risk permissions.

### 4.3. Questions to ask owners

- Does this permission still serve an **active duty**, or is it leftover from a closed project?
- Is continuous access needed, or only during a maintenance window?
- Can **full Decrypt** be replaced by an API returning filtered/masked data?
- Is **Sign** needed, or only **Verify** with a public key?
- Is **Unwrap** needed, or only **Encrypt/GenerateDataKey**?
- Which exact **key IDs, tenants, and environments** are required?
- Are **JIT, expirations, and dual approvals** protecting dangerous operations?
- If reduced, which business flows break, and can they be tested first?

If an owner cannot articulate **a specific business purpose**, flag for deep review; never blindly delete rights tied to backups/recovery instantly, yet never PASS without evidence.

## 5. Classifying cryptographic permissions by risk

Review permissions by **the actual capability they confer**, not merely action names.

| Key operation | Valid purpose | Risk when overly broad |
| --- | --- | --- |
| **Encrypt** | Protect new data | Could encrypt under wrong key/purpose, stranding data |
| **Decrypt** | Read encrypted data | Exposes plaintext or corresponding DEKs |
| **GenerateDataKey** | Issue DEKs and wrapped DEKs per KMS model | Could yield plaintext DEKs or out-of-policy ciphertexts |
| **WrapKey** | Wrap DEKs under KEK | Misusing KEK context, issuing invalid wrapped keys |
| **UnwrapKey** | Recover DEKs when authorized | Unwraps many DEKs and historical records |
| **Sign** | Generate authorized signatures | Forges releases, tokens, manifests, documents |
| **Verify** | Check signatures/MACs via proper key source | Trust-registry edits cause false accepts; raw HMAC keys allow MAC creation |
| **GenerateMac** | Generate MACs under HMAC key | Forges trusted messages |
| **VerifyMac** | Verify MACs via KMS/HSM without exporting secret | Lower risk than GenerateMac if secret stays inside; oracle/DoS risk remains |
| **DeriveKey/KeyAgreement** | Derive shared/session/subkeys | Overbroad root/static access crosses purposes |
| **Export/ImportKey** | Migration/backup per procedure | Export leaks raw keys; improper import injects rogue material |
| **Create/UpdateGrant** | Grant time-bounded crypto operations | Bypasses restrictions via self-granting |
| **PutKeyPolicy/ChangeTrust** | Modify permissions or trust roots | Escalates privileges and redirects trust to attackers |
| **Disable/ScheduleDeletion/Destroy** | Lifecycle suspension or deletion | Causes data loss or service outages |
| **Recovery/Backup admin** | Restore decryption capability | Bypasses routine IAM or obtains recovery material |
| **Audit delete/retention change** | Manage logs | Conceals prior abuse |

**API names are conceptual.** Cloud KMS/HSM providers differ in action names, key types, grant constraints, and semantics; map reviews to **actual provider permissions** rather than treating this table verbatim as IAM syntax.

### 5.1. Decrypt and Sign carry distinct meanings

**Decrypt/Unwrap** risks confidentiality loss; **Sign/GenerateMac** risks forgery. An account needing only **signature Verify** seldom needs Sign/private keys. A write-only producer may not need read access across all historical ciphertexts.

In HMAC systems, anyone holding **raw HMAC secret bytes** can cryptographically create MACs too; true "Verify-only" requires an **API boundary that never exports the key**, as supported by some KMS/HSMs.

### 5.2. Admin rights are indirect escalation paths

Never stop access review queries at:

~~~text
Who has Decrypt?
Who has Sign?
~~~

Always add:

~~~text
Who can edit policies/grants to obtain Decrypt or Sign?
Who can assume a role holding those permissions?
Who can replace trusted verification keys?
Who can read recovery shares or backup key material?
Who can alter audit retention or disable logging?
~~~

Someone without direct Decrypt who can mint grants for themselves **remains a high-risk principal**.

## 6. Effective access: actual privileges differ from declared privileges

### 6.1. Why reading one IAM policy is never enough

A principal may gain rights via many routes:

- Direct policy attachment.
- **Group memberships** and nested groups.
- **Assumed** roles or federation.
- Cross-account/project/org trust relationships.
- **Resource-based policies** on KMS keys or secret stores.
- Out-of-band **grants**.
- Namespace/partition inheritance.
- External identity providers and workload identity federation.
- Active session credentials.
- **Break-glass** or recovery channels.
- Direct HSM console, smart card, or backup vault permissions.

~~~mermaid
flowchart LR
    P["Principal: billing-worker"] --> G["Groups / assumed roles"]
    P --> F["Federated identity / session"]
    G --> I["Identity policy"]
    F --> I
    I --> E{"Effective permission evaluation"}
    K["KMS key policy / grants"] --> E
    C["Conditions: key ID, context, region"] --> E
    E --> A["Decrypt / Unwrap / Sign / Admin actions"]
    A --> B["Business authorization still required separately"]
~~~

**Effective permissions** follow **the specific IAM platform's allow/deny/condition semantics**, never a naive **union** of policies. Explicit denies, permission boundaries, and session policies restrict access, while resource grants open others. Reviewers must use **provider-accurate analyzers** and inspect conditions impacting outcomes.

### 6.2. Reading permissions as a graph

An access graph might reveal:

~~~text
contractor account
     -> federated identity
     -> group "platform-operators"
     -> assume role "kms-admin-prod"
     -> permission to edit key grants
     -> grant Decrypt to secondary principal
     -> KMS Unwrap production KEKs
~~~

Inspecting only principals **directly** named on a key misses this entire chain.

Construct **access paths** to high-risk capabilities, capturing intermediate steps like AssumeRole, CreateGrant, PassRole, credential impersonation, secret reads, and policy edits.

### 6.3. Effective access depends on conditions

A role might hold:

~~~text
Decrypt key K
IF environment=production
AND workload identity=billing-reader
AND encryption context tenant=tenant-A
AND session time < approved expiration
~~~

Reporting "role has Decrypt" while ignoring conditions **over-reports**; concluding "role only decrypts tenant A" when callers supply arbitrary encryption context **under-reports**. Check **the data source populating conditions** and whether attackers can manipulate them.

### 6.4. Record deny, allow, and unknown separately

If permissions forbid listing grants in an account or region, the accurate verdict is **INSUFFICIENT_EVIDENCE**, never "zero access." Where tooling cannot evaluate complex conditions, flag **NEEDS_MANUAL_VERIFICATION** instead of assuming denial.

Understand each evidence source's strengths and limits:

| Evidence type | Value | Limitation |
| --- | --- | --- |
| Declared IAM policy | Shows how policies are written | Omits indirect/inherited paths |
| Effective permission analyzer | Computes usable rights per provider | May miss non-IAM conditions |
| KMS/HSM access logs | Shows operations actually executed | Unused rights aren't proven harmless |
| Runtime negative tests | Confirms specific DENY cases | Doesn't automatically cover all principals/conditions |
| Inventory + owner approval | Proves access was authorized | Doesn't prove runtime grants still match |
| Business resource authZ tests | Blocks cross-tenant/record reads | Doesn't replace KMS resource IAM |

## 7. Scope: boundaries to cover

### 7.1. Selecting the complete population

An access review must explicitly cover:

- All **production accounts/projects/subscriptions** in scope.
- Key regions/partitions, including key replicas and HSM partitions.
- Data stores, backup vaults, and recovery regions.
- KMS aliases/versions, including Active/Disabled/PendingDeletion keys.
- Workload identities, humans, groups, service accounts, external principals.
- Key classes: DEKs, KEKs, roots, signing, HMAC, static DH/PSK, recovery materials.
- Admin/trust/config actions beyond Encrypt/Decrypt.
- Non-IAM paths: physical smart cards/tokens, break-glass, offline secret shares.

Reviewing only **ACTIVE** keys misses lingering Unwrap access on retired KEKs that still open backups.

### 7.2. Two-way key inventory reconciliation

~~~text
Approved key inventory ── join(key ID/version) ── Actual KMS/HSM
          |                                      |
      Inventory-only                          Actual-only
     Stale/missing key                        Unregistered key
          \                                      /
             Investigate scope, owner, grants
~~~

Every key needs **owner, custodian, purpose, environment, tenant scope, cryptoperiod, state, key usage, recovery dependencies, and approval refs**. Without a known owner, permissions cannot be recertified reliably.

### 7.3. Reviewing trust is also access review

A role lacking `Sign` yet able to **swap public verification keys** or trust stores can trick verifiers into trusting rogue signers. Include **PKI/JWKS registries, trust anchors, certificate issuance, and signer registration** in scope.

Likewise, rights to alter **TLS server identities/certificates** or disable client certificate checks break peer authentication during key establishment even if private keys stay secure.

## 8. Review cadence: periodic, event-driven, and continuous

No universal schedule fits all enterprises. Cadence reflects **blast radius, privilege sensitivity, credential lifetime, data class, and churn**.

### 8.1. Illustrative risk-based schedule

| Privilege group | Sample cadence | Extra triggers |
| --- | --- | --- |
| Root/KEK HSM admins, CreateGrant, ScheduleDeletion | Quarterly or more often by risk | Any key policy or custody change |
| Sensitive production KMS Decrypt/Unwrap/Sign | Monthly/quarterly + continuous monitoring | Role changes, key misuse, new grants |
| Service-scoped KMS Encrypt/GenerateDataKey | Tied to workload review cycles | Workload deploys, tenant scope edits |
| Public verification/trust registry admins | Per change + periodic reviews | CA/JWKS/cert rotations |
| Break-glass/recovery operators | After every use + periodic checks | Incidents/restores/key ceremonies |
| Non-human service identities | Periodic per service lifecycle | Decommissioning, secret expiry, owner change |
| Access to key material backups/escrow | Aligned to retention and sensitivity | Failed restore drills, custodian departures |

These cadences are **governance examples only**, not mandates from any specific law or standard. Automated permission-drift detection can surface discrepancies near real time, while **risk decisions** still require accountable humans.

### 8.2. Events triggering immediate review

- Staff **joiner–mover–leaver** events: onboarding, transfers, departures.
- Workload owner changes, project shutdowns, service account swaps, region moves.
- New grants or changes to **KMS key policies, trust anchors, signing keys**.
- Suspected private key/DEK exposure or anomalous KMS Sign/Decrypt activity.
- **Rotations, revocations, emergency disables, break-glass**.
- **New KMS/HSM providers**, account migrations, or backup/recovery redesigns.
- **Key inventory mismatches**, orphan keys, or expired exceptions.
- Services handling **higher-sensitivity data or additional tenants**.
- Identity federation vulnerabilities or cloud admin changes.
- Audits uncovering **shared admin accounts** or un-ticketed changes.

### 8.3. Never wait for scheduled reviews during active abuse

If evidence shows **unauthorized Decrypt**, trigger **incident response immediately**—isolate principals/grants, preserve logs, assess data—rather than waiting for quarterly email recertification. Access review follows up to find **root causes and missed controls**.

## 9. End-to-end access review workflow

### 9.1. General steps

1. **Establish baseline:** approved policy version, IAM expectations, cryptographic usage, and key inventory.
2. **Define scope:** environments, accounts, services, keys, tenants, action categories, review date.
3. **Collect evidence from trusted sources:** effective grants, group paths, role assumptions, KMS/HSM attributes, audits.
4. **Normalize entitlements:** principal, key ID/alias/version, action, conditions, source, time, effective privilege.
5. **Reconcile with owner/custodian:** accountable parties and business rationale.
6. **Classify risk:** direct rights, indirect escalation, data scope, blast radius.
7. **Decide:** KEEP, REDUCE, REVOKE, TIME_BOUND, NEEDS_INVESTIGATION, or APPROVED_EXCEPTION.
8. **Approve changes:** enforce SoD and verify approver authority.
9. **Execute changes** across IAM/KMS/HSM, trust registries, and related credential paths.
10. **Retest effective access** via new snapshots and appropriate negative tests.
11. **Record evidence and closure** with owner, deadline, actual impact, and independent reviewer.
12. **Monitor post-review**, updating inventory, metrics, and next review triggers.

~~~mermaid
flowchart TD
    A["Trigger / Review scope"] --> B["Key inventory + policy baseline"]
    B --> C["Observed IAM/KMS/HSM/trust paths"]
    C --> D{"Sufficient & trusted evidence?"}
    D -->|"No"| GAP["INSUFFICIENT_EVIDENCE"]
    D -->|"Yes"| E["Analyze effective permissions + SoD + usage"]
    E --> F["Owner/independent reviewer decides"]
    F --> G{"Keep / Reduce / Revoke / Investigate?"}
    G -->|"Keep justified"| K["Recertify with expiry + evidence"]
    G -->|"Reduce/Revoke"| H["Update IAM/grants/credentials"]
    G -->|"Investigate"| I["Security assessment / incident response"]
    H --> J["Retest effective access + DENY"]
    J --> L["Closure evidence + review packet"]
    K --> L
    I --> L
    GAP --> L
    L --> M["Monitoring / next review trigger"]
~~~

### 9.2. Handling missing evidence

If an HSM partition refuses to list grants for the reviewer, never mark **PASS** just because no accounts showed up. Record **INSUFFICIENT_EVIDENCE**, name the missing account/partition, request appropriately scoped read access, and set a resolution deadline.

If an actor holds broad access yet snapshots cannot resolve exact conditions, mark **NEEDS_MANUAL_VERIFICATION** with owner and deadline. Never **retroactively legitimize access** by creating an approval after discovery without risk analysis.

### 9.3. Review records must bind to policy versions

An entitlement valid under **policy v2** may become overbroad once **policy v3** mandates tenant isolation. Record:

~~~text
reviewId
reviewAsOf + timezone
policyVersion + effectiveDate
scope + population
entitlement snapshot source/time
reviewer/approver identity
decision + justification
remediation + retest evidence
nextReviewDate / trigger
~~~

Missing policy versions make historical decisions hard to reconstruct once roles or policies evolve.

## 10. Reviewing access across staff and workload lifecycles

### 10.1. Joiner–mover–leaver (JML)

**Joiner:** grant access only after confirming job duties, owner approval, exact keys, and conditions. Avoid cloning a predecessor's entire permission set.

**Mover:** when changing teams, enforce **remove-before-add** or controlled permission sync rather than piling new roles atop old ones. Check IAM groups, HSM operator cards, recovery shares, and trust administration.

**Leaver:** revoke console access, tokens, assumed roles, offline shares, and issued accounts. Inspect **service accounts managed by the leaver**; disabling a human login does not automatically revoke shared credentials.

### 10.2. Non-human identities

Service accounts lack a human "line manager," so explicitly maintain:

- **Workload owner** and accountable team/namespace.
- List of required key IDs/purposes.
- **Credential lifecycle:** expiry, rotation, federation/secretless auth where feasible.
- Per-environment and per-tenant isolation; never share staging–production.
- Service status: active, decommissioned, replacement.
- Audits tracking **workload–key–operation**, not only console admins.
- Expirations and reviews aligned to deployments/migrations.

A CI/CD pipeline signing releases needs no **Decrypt on customer databases**. A worker removed from a cluster whose service account/token lingers creates **orphaned privilege**.

### 10.3. External principals and federation

Partners or vendors may need short-lived support access. Check:

- Is the trust relationship approved and environment-scoped?
- Does access assume a dedicated principal or use shared credentials?
- Are key IDs, actions, conditions, and expirations restricted?
- Is there a revocation plan when the contract or ticket closes?
- Do audits distinguish which partner executed operations?
- Are controls in place barring vendors from delegating access to third parties?

Never merely delete a vendor's name from a management spreadsheet while leaving **role trust policies** or live tokens active.

## 11. Separation of duties, dual control, and emergency access

### 11.1. Separation of duties (SoD)

Permission combinations demanding close scrutiny:

| Combination | Risk |
| --- | --- |
| **Grant administrator + Decrypt** | Self-granting/expanding data read access |
| **Signer + trusted verifier registry editor** | Forging signatures and swapping trusted verification keys |
| **Key destroyer + recovery evidence editor** | Destroying data and altering tracks |
| **KMS admin + audit deletion** | Abusing keys and erasing logs |
| **Security approver + self-requester** | Self-approving risky changes |
| **HSM recovery share holder + sole operator** | Bypassing quorum / single point of control |
| **Application admin + unrestricted tenant KMS Unwrap** | Bypassing multi-tenant data authorization |

Not every pair above is **prohibited** in every company; acceptability depends on threat model and compensating controls. Reviewers must identify **self-escalation and concealment paths**.

### 11.2. Dual control and quorum

For roots, master KEKs, or critical private signing keys, policies may require:

- Two independent humans approving key policy edits.
- HSM quorums for recovery/export/destruction where supported.
- Executor distinct from verifier/approver.
- Incident-bound break-glass with mandatory post-review.

**Dual approval does not equal split knowledge.** M-of-n secret sharing divides secret reconstruction; dual approval divides decision authority. Systems may deploy both.

### 11.3. Break-glass requires immediate post-use review

Emergency privileges require:

1. **Incident/justification** and accountable owner.
2. Explicit scope (key, action, environment, tenant, duration).
3. Defined approval or emergency activation process.
4. Full, integrity-protected auditing without raw keys.
5. **Automatic expiry/revocation** where supported, plus manual verification.
6. Review of executed actions and impacted data.
7. **Independent post-use review** and remediation if rights linger.

Never maintain an unowned "break-glass super-admin" with no review schedule and unknown Decrypt/Sign reach.

## 12. Access review for KMS/HSM and envelope encryption

### 12.1. Distinguishing DEK and KEK

In **envelope encryption**:

~~~text
Plaintext ----Encrypt(AES-GCM, DEK)----> Ciphertext + tag + nonce
DEK ----------Wrap(KEK in KMS)--------> WrappedDEK

Authorized reader:
  KMS Unwrap(wrapped DEK, matching context/key policy)
  -> receives short-lived plaintext DEK
  -> AES-GCM Decrypt with expected AAD
  -> handles plaintext once tag validates
~~~

Permissions to review:

- Who can **GenerateDataKey** and receive plaintext DEKs?
- Who can **Unwrap/Decrypt KEKs**?
- On **which wrapped DEKs, belonging to which tenants/resources**?
- Who can **Rotate KEK, ChangePolicy, ScheduleDeletion**?
- Do side paths export raw DEKs/KEKs?
- Do backup services retain DEKs/KEKs beyond cryptoperiods?
- Do KMS grants and application authorization share identical boundaries?

### 12.2. KMS context does not replace business authorization

An **encryption context** may carry tenant ID/purpose/environment checked by KMS. Yet if a caller **holds Decrypt and chooses context freely** or context isn't identity-bound, tenant isolation may fail.

Reviewers should check:

1. KMS grants constrain keys/actions and conditions where supported.
2. Applications construct context from **authenticated sources**.
3. **Principal → tenant → object** authorization runs at the business layer.
4. Data ciphertext **AES-GCM AAD** binds resources properly.
5. **Key versions/nonces/tags** persist cleanly for decryption and rotation.
6. Plaintext DEKs are not cached indefinitely post-grant revocation.

**Wrapped DEK KMS encryption context, data ciphertext AAD, and business authorization are three distinct mechanisms.** Reviews must evaluate their combined behavior rather than passing on just one.

### 12.3. Non-exportable does not mean unusable

A **non-exportable** private key or KEK inside an HSM remains usable via **Sign/Decrypt/Unwrap** APIs. An overbroad Sign grant poses serious risk even if raw bytes never leave the HSM.

Conversely, a principal holding **Verify** for Ed25519 signatures via a trusted public key never needs private-key Sign; never over-provision just because "both use the same key pair."

### 12.4. Recovery pathways require independent review

When a KMS key has **backups/escrow/quorum shares**, holders of those artifacts represent **privileged key-usage paths**, sometimes operating outside routine IAM.

Reviews should cover:

- Who can trigger restores and who approves them.
- How many custodians/quorums must participate.
- Whether shares remain with active authorized holders and rotate upon departures.
- Whether restore drills run without leaking raw keys.
- Which environments/regions hold KEK backups.
- Who can delete recovery material or destroy final copies.
- Whether key dependencies appear in inventory/retention plans.

**Never strip all legacy key-read capabilities while backups still need restoration**, yet narrow operations, eligible operators, and recovery windows. Retaining historical readability is never license for standing 24/7 Decrypt-all access.

## 13. Access review for digital signatures, HMAC, KDFs, and key agreement

### 13.1. Digital signatures

A private signing key signing release manifests or webhooks is a **trust anchor**. Reviews must ask:

- Which workloads hold **Sign**, on which key IDs?
- Can they sign arbitrary payloads, or does the service validate **schema/purpose/issuer**?
- Who can modify **public verification keys/JWKS/trust anchors**?
- Are retired keys still executing **new Sign** post-rotation?
- Is **cross-purpose signing** prevented across tokens, releases, and invoices?
- Do Verify-only callers genuinely lack private signing material?

**Verify=true against an attacker-supplied public key proves no identity**; reviewing the trust registry is as vital as reviewing Sign permissions.

### 13.2. HMAC/MAC

For HMAC keys:

- Principals holding the **raw secret** can create MACs, not merely Verify.
- KMS/HSM APIs separating **GenerateMac/VerifyMac** help isolate permissions.
- Sharing one secret across too many services widens blast radius.
- Rotation must define old-tag grace windows, anti-replay, and key IDs.
- Never let debug/monitoring staff read HMAC secrets to inspect events.

Even with valid HMACs, webhook protocols needing replay defense still require **timestamps/event IDs/nonces or idempotency**.

### 13.3. HKDF/root and derived keys

A root/master secret deriving child keys via **HKDF** needs **DeriveKey** review because broad derivation access spans multiple purposes/tenants.

Principles:

- Enforce explicit **domain separation** across encrypt/MAC/wrap, tenants, versions, and roles.
- Never let users freely pick labels reaching out-of-scope domains.
- Restrict root callers; prefer separate keys for high-risk boundaries.
- Never treat fast HKDF as a password-based KDF for weak passwords.
- If the root leaks, never assume changing HKDF info labels protects legacy data.

### 13.4. Key agreement and TLS

X25519/ECDH private keys can support key establishment. For typical Java services, **TLS 1.3/JSSE** should manage ephemeral keys/session secrets per protocol. Access reviews focus on:

- Who accesses **long-term signing credentials/PSKs**.
- Who edits **TLS trust/configs** or enables key logging.
- Whether session secrets leak via debug/monitoring.
- Whether shared TLS session keys/PSKs are stored improperly.
- Whether certificate private key and keystore password reads are restricted.
- Whether peer authentication stops MITM before granting business permissions.

**Forward secrecy** against long-term key compromise does not protect traffic if an attacker extracts **session keys/traffic secrets** from logs or compromises an active endpoint. Reviews must cover access paths to those secrets too, not just certificate management.

## 14. Access review decisions: keep, reduce, revoke, or investigate?

Reviewers should not merely click "Approve" or "Reject" on an entire role. Decide entitlements at **meaningful granularity** tied to key/action/context.

### 14.1. Common decisions

| Decision | When used? | Action and evidence |
| --- | --- | --- |
| **KEEP / RECERTIFY** | Still needed, right key/action/context, compliant with policy | Owner confirms justification + next review date |
| **REDUCE** | Only subset of key IDs, tenants, or actions needed | Narrow grant, check alternate paths |
| **REVOKE** | Duty ended, principal departed, key retired, or unapproved entitlement | Revoke grant/role/token and test DENY |
| **TIME_BOUND** | Needed only for a maintenance/recovery window | Expiring grant, ticket, audit, expiry confirmation |
| **REQUIRE_SECOND_APPROVAL** | Sign/Destroy/root actions with large blast radius | Separate approver/executor, dual control |
| **INVESTIGATE** | Anomalous access or signs of abuse in audits | Security assessment/incident response |
| **INSUFFICIENT_EVIDENCE** | Missing IAM path, key owner, or policy snapshot | Gather evidence; never PASS |
| **APPROVED_EXCEPTION** | Accepted risk within scope/expiry | Risk owner + compensating controls; never pretend safe |

### 14.2. Justifications must not be vague

Weak justification:

> This account belongs to backend team and needs Decrypt.

Verifiable justification:

> Workload billing-reader-prod is permitted to Unwrap tenant A DEKs for invoices authorized by the application; key ID sits in the controlled production billing KEK list and requires only Decrypt/Unwrap; no Sign, Export, ChangePolicy, or tenant B access is needed. Permission has an owner and review date, reconciled with tickets and audits.

Reviews must document **resource, operation, principal, business need, approval, scope, and expiration**—never concluding an account is harmless simply because it is "rarely used."

### 14.3. Revoking access can affect availability

Suppose KEK-v1 stopped **wrapping new data** yet historical backups still need **Unwrap** during recovery. An access review can downgrade standing permissions to an **approved restore-only path** rather than wiping all recovery access.

**Never automatically destroy keys, delete backups, or lock emergency recovery simply because access is infrequent.** Check key dependencies, ownership, retention, and response plans before irreversible steps.

### 14.4. Every decision requires closure criteria

For **REVOKE**, a reviewer clicking Reject does not prove access disappeared. Closure requires:

1. Approved change/ticket.
2. Direct and inherited paths removed or restricted.
3. Active credentials/sessions/grant caches evaluated and cleared.
4. Fresh effective-permission snapshot and/or negative test on that action/key.
5. Audit confirming the action and executor.
6. Independent verification confirming scope closure.

For **KEEP**, closure needs **valid business justification and active approval**. For **INVESTIGATE**, it needs investigative results and follow-up—not an open status with no deadline.

## 15. Evidence, auditing, and integrity of access reviews

### 15.1. Collect the right data without exporting keys

An access review program typically needs:

| Evidence | Purpose | Do not collect |
| --- | --- | --- |
| IAM effective permission report | Understand combined policies/conditions | Access tokens, private credentials |
| KMS key policies and grants | See permissions by key ID and operation | Raw KEKs/DEKs |
| HSM partition/role metadata | Check operators and quorums | HSM root secrets/recovery shares |
| Key inventory | Reconcile owner, custodian, state, purpose, cryptoperiod | Plaintext keys |
| Joiner–mover–leaver records | Verify active principals and current roles | Unnecessary HR personal data |
| Application authorization mapping | Verify principal–tenant–resource | Plaintext customer invoices |
| KMS/HSM usage events | Inspect how granted rights were used | Secrets/sensitive payloads |
| Change approvals/tickets | Confirm who approved grants | Passwords, unredacted tokens |
| Trust registry metadata | Identify who can swap public keys/CAs | Private signing keys |
| Backup/restore results | Verify valid recoverability | Plaintext recovery material |
| CI/runtime negative tests | Prove DENY/least privilege | Production keys and key logs |

Metadata like **principal IDs, tenant IDs, and key IDs** can still be sensitive. Restrict to authorized reviewers under retention policies; never post full permission graphs publicly.

### 15.2. Snapshots require provenance

~~~yaml
evidenceId: access-review-kms-snapshot-example
reviewId: key-access-review-2026q4-example
collectedAt: "2026-11-28T02:00:00Z"
sourceType: EFFECTIVE_IAM_AND_KMS_GRANTS
sourceRef: "evidence-store://immutable/reference"
scope:
  environment: production
  services:
    - billing-api
    - payment-worker
  accountScope: "production-account"
  regionScope: "approved-key-regions"
collectorRole: security-readonly-reviewer
coverage: COMPLETE_FOR_DECLARED_SCOPE
containsRawKeyMaterial: false
integrityEvidenceRef: "evidence-store://integrity-proof"
policyBaselineVersion: "key-access-policy-v3"
~~~

This is **synthetic educational data**, not a mandatory format. `integrityEvidenceRef` alone does not prove accuracy; verify signatures/immutability/collection rights and provenance.

### 15.3. Audit trails must reflect real operations

An access review may emit events:

~~~text
REVIEW_STARTED
SCOPE_DEFINED / BASELINE_SELECTED
ENTITLEMENT_SNAPSHOT_COLLECTED
OWNER_DECISION_RECORDED
SECURITY_ESCALATION_CREATED
GRANT_CHANGE_APPROVED
GRANT_REVOKED_OR_REDUCED
EFFECTIVE_ACCESS_RETESTED
INDEPENDENT_VERIFICATION_COMPLETED
REVIEW_SIGNED_OFF
~~~

Each event should include **timestamp, reviewId, key/action/principal reference, actor role, decision, ticket/evidence reference, and outcome**, per privacy/security rules.

Never allow one account holding **CreateGrant + Decrypt + delete audit log** to execute changes and erase tracks. Audit viewing/editing/deletion require separated access and integrity protection.

### 15.4. Never infer safety from "zero observed usage"

A permission may **not appear in usage logs** because:

- It supports rare workflows like disaster recovery.
- Logging is incomplete or retention too short.
- The principal lives in an uncollected account/region.
- The service awaits year-end batch runs.
- The privilege sits idle waiting to be abused.

Therefore **unused ≠ unnecessary** and **unused ≠ safe**. Reviews demand business justification, owners, and risk analysis; usage logs serve only as supplemental context.

## 16. Sample access review packet

A strong review packet answers: **who was reviewed, for which rights, under which policy, with what evidence, what was decided, who executed it, and whether it was retested**.

~~~yaml
reviewId: access-review-billing-2026q4-example
reviewType: periodic-plus-event-driven
reviewAsOf: "2026-11-28"
policyBaselineVersion: key-access-policy-v3
scope:
  environment: production
  keyClasses: [KEK, DEK, SIGNING, HMAC]
  services: [billing, payment, release-publisher]
  identityTypes: [HUMAN, WORKLOAD, EXTERNAL, EMERGENCY]
  includesAdminAndRecoveryPaths: true
reviewRoles:
  accountableOwnerRole: security-access-governance
  keyOwnerRole: billing-platform
  custodianRole: crypto-operations
  independentReviewerRole: security-assurance
coverage:
  declaredEntitlements: 180
  resolvedEffectiveEntitlements: 174
  missingEvidenceEntitlements: 6
  sourceRef: "evidence-store://review-snapshot"
decisions:
  keep: 147
  reduce: 13
  revoke: 8
  investigate: 6
  insufficientEvidence: 6
findings:
  - findingId: AR-001
    principalId: billing-maintenance
    keyId: billing-kek-prod
    operation: DECRYPT
    severity: HIGH
    reason: grant-not-approved-for-maintenance-role
    recommendedAction: REVOKE_AND_INVESTIGATE
    remediationOwnerRole: platform-security
    dueRef: "response-sla/high-risk"
    state: OPEN
  - findingId: AR-002
    principalId: former-crypto-operator
    resource: hsm-recovery-partition
    operation: RECOVERY_ADMIN
    severity: HIGH
    reason: owner-leaver-access-remains
    recommendedAction: REVOKE_RECOVERY_ACCESS_AND_VERIFY
    remediationOwnerRole: crypto-operations
    state: READY_FOR_RETEST
residualRiskRef: "risk-register/access-review-residual"
evidenceManifestRef: "evidence-store://immutable-review-manifest"
decisionApprovalRef: "change/access-review-signoff"
nextReviewTrigger: "next-window-or-material-permission-change"
~~~

Numbers and names here **do not represent any real system**. A review with **missingEvidenceEntitlements** cannot be declared "100% pass" based solely on KEEP decisions. Findings may have distinct risk owners and residual risk; packets must state scope transparently.

## 17. Java 17: detector for access snapshot drift by key/operation

### 17.1. Simulated problem

Security receives two normalized datasets:

1. **Approved entitlements**: owner-approved, unexpired principal–key–operation–tenant tuples.
2. **Observed entitlements**: rights **determined effective by actual IAM/KMS tooling**, with source and collection time.

The analyzer flags:

- Deactivated principals retaining access.
- Observed rights **missing from approved entitlements**.
- Rights lacking clear provenance or from incomplete snapshots.
- Rights persisting past expiration.
- Environment or tenant scope mismatches.
- Keys missing owners/custodians or absent from registry.
- High-risk operations needing elevated review.
- Expired approvals whose grants weren't revoked.
- **Retired** keys still holding **new Encrypt/Sign** rights.

**This checks trusted snapshots only**, not a full engine computing effective permissions from raw IAM JSON. It **proposes findings** without automatically altering policies or deleting keys.

### 17.2. Java 17 code

~~~java
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class KeyAccessReviewDemo {

    enum Operation {
        ENCRYPT, DECRYPT, WRAP, UNWRAP, SIGN, VERIFY,
        GENERATE_MAC, VERIFY_MAC, DERIVE_KEY,
        MANAGE_GRANTS, MANAGE_TRUST, DESTROY_KEY
    }

    enum KeyState {
        ACTIVE, LEGACY_READ_ONLY, DISABLED, DESTROYED
    }

    enum Severity {
        CRITICAL, HIGH, MEDIUM
    }

    record Principal(
        String id,
        String ownerTeam,
        boolean active,
        String environment
    ) {}

    record KeyAsset(
        String id,
        String ownerTeam,
        String custodianTeam,
        String environment,
        String tenantScope,
        KeyState state
    ) {}

    // An owner-approved grant as of review time.
    // "validThrough" is inclusive of the final valid day.
    record Approved(
        String principalId,
        String keyId,
        Operation operation,
        String environment,
        String tenantScope,
        LocalDate validThrough,
        String approvalRef
    ) {}

    // Snapshot of effective permissions analyzed by the provider.
    // "expiresOn" uses the same inclusive final-day convention.
    record Observed(
        String principalId,
        String keyId,
        Operation operation,
        String environment,
        String tenantScope,
        LocalDate expiresOn,
        String accessPathRef
    ) {}

    record Snapshot(
        LocalDate collectedAt,
        boolean coverageComplete,
        List<Observed> entitlements
    ) {}

    record Finding(
        String code,
        Severity severity,
        String principalId,
        String keyId,
        String explanation
    ) {}

    // Key by both environment and tenant so a dev right is not
    // confused with an identically named principal in production.
    private static String identity(
        String principal, String key, Operation operation,
        String environment, String tenant) {

        return String.join("|",
            principal, key, operation.name(), environment, tenant);
    }

    private static boolean highRisk(Operation operation) {
        return switch (operation) {
            case DECRYPT, UNWRAP, SIGN, GENERATE_MAC,
                 DERIVE_KEY, MANAGE_GRANTS, MANAGE_TRUST,
                 DESTROY_KEY -> true;
            default -> false;
        };
    }

    private static boolean createsNewMaterial(Operation operation) {
        return switch (operation) {
            case ENCRYPT, WRAP, SIGN, GENERATE_MAC -> true;
            default -> false;
        };
    }

    private static void add(
        List<Finding> findings,
        String code, Severity severity,
        Observed grant, String explanation) {

        findings.add(new Finding(code, severity,
            grant.principalId(), grant.keyId(), explanation));
    }

    static List<Finding> review(
        LocalDate reviewDate,
        Map<String, Principal> principals,
        Map<String, KeyAsset> keys,
        List<Approved> approved,
        Snapshot snapshot) {

        Objects.requireNonNull(reviewDate);
        List<Finding> findings = new ArrayList<>();

        long ageDays = ChronoUnit.DAYS.between(
            snapshot.collectedAt(), reviewDate);
        if (!snapshot.coverageComplete()
                || ageDays < 0 || ageDays > 7) {
            findings.add(new Finding(
                "EVIDENCE-SCOPE", Severity.HIGH,
                "*", "*",
                "Incomplete or stale/future-dated evidence snapshot"));
        }

        Map<String, Approved> approvals = new HashMap<>();
        for (Approved entry : approved) {
            String id = identity(
                entry.principalId(), entry.keyId(),
                entry.operation(), entry.environment(),
                entry.tenantScope());
            approvals.put(id, entry);
        }

        Set<String> seenObserved = new HashSet<>();
        for (Observed grant : snapshot.entitlements()) {
            String id = identity(
                grant.principalId(), grant.keyId(),
                grant.operation(), grant.environment(),
                grant.tenantScope());

            if (!seenObserved.add(id)) {
                add(findings, "DUPLICATE-EFFECTIVE-ENTRY",
                    Severity.MEDIUM, grant,
                    "Duplicate in normalized effective-access snapshot");
            }

            Principal actor = principals.get(grant.principalId());
            KeyAsset key = keys.get(grant.keyId());

            if (actor == null || !actor.active()) {
                add(findings, "INACTIVE-OR-UNKNOWN-PRINCIPAL",
                    Severity.HIGH, grant,
                    "No active trusted identity for observed access");
            } else if (!actor.environment().equals(
                    grant.environment())) {
                add(findings, "PRINCIPAL-ENVIRONMENT",
                    Severity.HIGH, grant,
                    "Principal environment differs from entitlement");
            }

            if (key == null) {
                add(findings, "UNKNOWN-KEY",
                    Severity.HIGH, grant,
                    "Key reference is absent from approved inventory");
                continue;
            }

            if (key.ownerTeam() == null
                    || key.ownerTeam().isBlank()
                    || key.custodianTeam() == null
                    || key.custodianTeam().isBlank()) {
                add(findings, "KEY-OWNER-CUSTODIAN",
                    Severity.MEDIUM, grant,
                    "Key owner or custodian is missing");
            }

            if (!key.environment().equals(
                    grant.environment())
                    || !key.tenantScope().equals(
                    grant.tenantScope())) {
                add(findings, "CROSS-SCOPE-ACCESS",
                    Severity.HIGH, grant,
                    "Environment or tenant scope does not match key");
            }

            if (key.state() == KeyState.DISABLED
                    || key.state() == KeyState.DESTROYED) {
                add(findings, "KEY-STATE",
                    Severity.HIGH, grant,
                    "Entitlement remains for disabled/destroyed key");
            } else if (key.state() == KeyState.LEGACY_READ_ONLY
                    && createsNewMaterial(grant.operation())) {
                add(findings, "LEGACY-WRITE",
                    Severity.HIGH, grant,
                    "Legacy key granted new Encrypt/Sign/Wrap/MAC");
            }

            Approved expected = approvals.get(id);
            if (expected == null) {
                add(findings, "UNAPPROVED-EFFECTIVE-ACCESS",
                    highRisk(grant.operation())
                        ? Severity.CRITICAL : Severity.HIGH,
                    grant,
                    "No matching approved principal-key-operation-scope");
            } else if (expected.validThrough() == null
                    || expected.validThrough().isBefore(reviewDate)) {
                add(findings, "APPROVAL-EXPIRED",
                    Severity.HIGH, grant,
                    "Owner approval is missing expiry or already expired");
            }

            if (grant.expiresOn() != null
                    && grant.expiresOn().isBefore(reviewDate)) {
                add(findings, "EXPIRED-GRANT-STILL-EFFECTIVE",
                    Severity.HIGH, grant,
                    "Effective privilege observed after grant expiration");
            }

            if (highRisk(grant.operation())
                    && (grant.accessPathRef() == null
                        || grant.accessPathRef().isBlank())) {
                add(findings, "MISSING-ACCESS-PATH",
                    Severity.MEDIUM, grant,
                    "Sensitive privilege has no traceable access path");
            }
        }
        return List.copyOf(findings);
    }

    public static void main(String[] args) {
        LocalDate today = LocalDate.of(2026, 11, 28);

        Map<String, Principal> principals = Map.of(
            "billing-reader", new Principal(
                "billing-reader", "billing", true, "production"),
            "former-operator", new Principal(
                "former-operator", "security", false, "production"),
            "maintenance", new Principal(
                "maintenance", "platform", true, "production"));

        Map<String, KeyAsset> keys = Map.of(
            "billing-kek", new KeyAsset(
                "billing-kek", "billing", "crypto-ops",
                "production", "tenant-A", KeyState.ACTIVE),
            "legacy-kek", new KeyAsset(
                "legacy-kek", "billing", "crypto-ops",
                "production", "tenant-A",
                KeyState.LEGACY_READ_ONLY));

        List<Approved> approved = List.of(
            new Approved("billing-reader", "billing-kek",
                Operation.UNWRAP, "production", "tenant-A",
                today.plusMonths(1), "change/approved-reader"));

        Snapshot snapshot = new Snapshot(
            today, true, List.of(
                // Approved, matching tenant.
                new Observed("billing-reader", "billing-kek",
                    Operation.UNWRAP, "production", "tenant-A",
                    today.plusMonths(1), "role/billing-reader"),
                // Lingering privilege of departed staff.
                new Observed("former-operator", "billing-kek",
                    Operation.MANAGE_GRANTS,
                    "production", "tenant-A", null,
                    "group/legacy-kms-admin"),
                // Decrypt lacking owner approval.
                new Observed("maintenance", "billing-kek",
                    Operation.DECRYPT, "production", "tenant-A",
                    today.plusDays(7), "grant/maintenance"),
                // New Encrypt on read-only legacy key.
                new Observed("maintenance", "legacy-kek",
                    Operation.ENCRYPT, "production", "tenant-A",
                    today.plusDays(7), "role/legacy-worker")));

        List<Finding> findings =
            review(today, principals, keys, approved, snapshot);

        System.out.println("Findings: " + findings.size());
        for (Finding f : findings) {
            System.out.println(
                f.severity() + " | " + f.code() + " | "
                + f.principalId() + " | " + f.keyId());
        }
    }
}
~~~

Expected output:

~~~text
Findings: 5
HIGH | INACTIVE-OR-UNKNOWN-PRINCIPAL | former-operator | billing-kek
CRITICAL | UNAPPROVED-EFFECTIVE-ACCESS | former-operator | billing-kek
CRITICAL | UNAPPROVED-EFFECTIVE-ACCESS | maintenance | billing-kek
HIGH | LEGACY-WRITE | maintenance | legacy-kek
HIGH | UNAPPROVED-EFFECTIVE-ACCESS | maintenance | legacy-kek
~~~

### 17.3. What does the code prove?

1. **Granular approval:** matches principal, key, operation, environment, and tenant rather than accepting blanket approvals.
2. **Inactive principal** still holding an effective grant → finding.
3. **ManageGrants** is not ignored simply for lacking direct Decrypt.
4. **Unapproved Decrypt** on a production KEK is high-risk.
5. **Legacy keys** must not retain new Encrypt/Sign/Wrap/MAC grants in read-only mode.
6. **Owner/custodian** must be present in the registry.
7. **Incomplete or stale snapshots** never pass silently.
8. **Zero secret keys** are read or printed by the review tool.
9. The function only surfaces **findings for human review**, never deleting grants automatically.
10. Properly approved, compliant grants produce zero findings in the example.

### 17.4. Limitations to understand before real deployment

- **Principal, KeyAsset, Approved, and Observed** in the demo assume **loading from trusted sources**. Never let callers self-assert `active=true` or inject approvals.
- Effective permissions **cannot be calculated simply by taking the union of policies**. Provider-specific evaluators handling explicit denies, boundaries, resource policies, grants, and conditions are required.
- The tool does not compute **indirect** paths (`AssumeRole → CreateGrant → Decrypt`) or inspect HSM physical tokens or backup vaults. Production needs threat-driven graph analysis.
- An entitlement on a **DISABLED** key may fail at KMS runtime; spotting an entitlement on a disabled key is a **finding to clarify**, not proof operations currently work.
- `LocalDate validThrough` uses an inclusive end-day convention; production needs timezone-aware timestamps, session expirations, and consistent event times.
- Demo approvals match only key fields; production must verify **signatures/issuers, tickets, status, approval scope, expirations, and revocations**.
- Does not inspect ciphertext contents, **AES-GCM nonces/AAD/tags**, business authorization, or trust chains from grant metadata alone.
- Never auto-revoke production permissions straight from findings; recovery/maintenance rights need **impact assessment** and change controls.
- Cannot replace **KMS key policies/IAM** or constrain an attacker already holding raw keys/DEKs.
- Production must handle aliases/versions, pagination, partial access, key replicas, eventual consistency, and provider duplicate grants.
- Baselines may allow **approved exceptions** with expirations; the demo does not fully model them, so never tag a finding "exception approved" merely from a request string.

This example illustrates **"comparing granted rights against authorized rights and generating clear evidence"**, not a complete production IAM simulator.

## 18. Real-world scenario A: KMS Decrypt expanded via an IAM group

### 18.1. Context

BillingService encrypts invoices with DEKs wrapped under a production KEK. Platform granted temporary maintenance permissions during a bug fix. Three months later, the role still holds **Decrypt/Unwrap** across multiple keys and is assumable by a large group.

### 18.2. Access review uncovers

- Key inventory and algorithms are compliant.
- KMS keys are non-exportable, yet the role's Decrypt/Unwrap remains active.
- Maintenance approval expired.
- Effective access path runs through **group → assume role → KMS grant**.
- Usage logs show calls occurring after the maintenance window.
- Business owners cannot justify ongoing need.

### 18.3. Sound remediation

1. Investigate whether those Decrypt calls were valid and which data/tenants were touched.
2. If signs of active misuse exist, launch **incident containment immediately**.
3. Revoke unnecessary grants and role assumptions, rather than editing only a child-account policy.
4. Convert maintenance access to **JIT + exact key IDs + approved window**.
5. Check all related **backup access, session credentials, and DEK caches**.
6. Re-verify **effective access** and run negative tests on out-of-scope Decrypt.
7. Record evidence, remediation owner, deadline, and independent closure.

**Rotating the KEK alone fails to address root cause if overly broad KMS grants get recreated on the new KEK.**

## 19. Real-world scenario B: a recovery material holder departs

A key custodian leaves the company. IAM console access was revoked, yet the employee held an **offline recovery share** for a high-tier root/KEK.

Review must evaluate:

- Is this **split knowledge** with an m-of-n threshold?
- If one share leaks, how close is an adversary to reconstructing the secret?
- Must **shares be replaced/refreshed** or recovery settings rebuilt per procedure?
- Does the new custodian have operational rights without breaking SoD?
- Are physical share storage, smart cards, and chain of custody controlled?
- Can recovery drills still succeed if one operator or site is unavailable?
- Are KMS grants/tokens/service accounts managed by the leaver still live?

Never assume "user disabled" eliminates **offline recovery material** risk. Equally, never destroy the root/KEK blindly and lose data; conduct **key dependency analysis** and approved recovery/rotation procedures.

## 20. Real-world scenario C: signing pipeline and trust registry

A release pipeline uses an **Ed25519 signing key** inside an HSM to sign release manifests. Release engineers can call Sign. Another role in the same pipeline holds **permission to edit the JWKS/trusted verification key registry** used by artifact downloaders.

The risk extends beyond Sign:

- **Sign permission** can validly sign unapproved payloads.
- **Editing the trust registry** can swap public keys trusted by verifiers, accepting rogue keys.
- One principal holding both rights makes it easy to **forge and legitimize rogue artifacts**, especially if it can erase audits too.
- Sharing the key across releases and API tokens breaches **purpose separation**.

Remediation:

- Separate **release signer identity** from **trust registry maintainer**.
- Sign payloads carrying schemas, source commit/build provenance, and approvals.
- Require independent review on trust changes tied to release auditing.
- Scope Sign by key ID/purpose and deploy time bounds.
- Keep **private keys non-exportable**, while strictly governing **who can invoke HSM Sign**.
- Negative tests: pipeline cannot Sign with token keys or alter trust anchors itself.
- Upon incidents, evaluate **signed artifacts and previously published keys/trust**, not just signing key rotation.

## 21. Real-world scenario D: revoking rights before destroying an old KEK

A retired KEK still protects wrapped DEKs in backups. An access review proposes revoking all Unwrap permissions because it is "no longer used in production."

Distinguish clearly:

- **New Encrypt/Wrap:** can be prohibited post-rotation.
- **Historical Decrypt/Unwrap:** may remain needed via an approved **restore-only** path.
- **Key deletion:** demands dependency inventory, owner approval, and restore drills.
- **Emergency recovery operator:** needs scoped/time-bounded/quorum rights, not standing 24/7 Decrypt-all.

A sound review verdict might be:

~~~text
REVOKE: standing Unwrap grants on retired workloads.
KEEP_WITH_CONSTRAINT: restore-only access, strictly with approval,
                      time-bounded credentials, auditing, and exact key ID.
VERIFY: run restore test using older backup versions.
BLOCK: KEK destruction until dependencies clear.
~~~

**Good access reviews lower risk without accidentally breaking data recoverability.**

## 22. Findings, remediation, and closure verification

### 22.1. An auditable finding

~~~yaml
findingId: AR-2026-047-example
reviewId: access-review-billing-2026q4-example
policyVersion: key-access-policy-v3
principalId: billing-maintenance
identityType: WORKLOAD
resource:
  keyId: billing-kek-prod
  operation: UNWRAP
  environment: production
  tenantScope: multi-tenant
observedAccessPathRef: "evidence-store://snapshot/grant-path"
expectedScope: "approved-maintenance-window-only"
actualScope: "no-expiration"
severity: HIGH
findingType: EXCESS_PRIVILEGE
riskDescription: "Can unwrap DEKs outside approved maintenance window."
businessOwnerRole: billing-platform
remediationOwnerRole: iam-platform
recommendedDecision: REDUCE_OR_REVOKE
duePolicyRef: "risk-sla/high"
currentStatus: OPEN
changeApprovalRef: "change/restrict-kms-grants"
closureRequires:
  - effective-permission-snapshot
  - negative-access-test
  - independent-reviewer-verification
~~~

### 22.2. Severity must reflect blast radius

| Level | Typical situation | Action direction |
| --- | --- | --- |
| **CRITICAL** | Unknown principal holds broad Sign/Unwrap/root admin with signs of misuse | Immediate incident response/containment |
| **HIGH** | Unapproved Decrypt/Sign, key policy admin able to self-escalate | Rapid privilege reduction, usage investigation, verification |
| **MEDIUM** | Missing expiry/owner or partial access path while other constraints hold | Gather missing evidence, fix process/config |
| **LOW** | Metadata review inconsistency not altering effective rights | Update registry and recheck |

Risk severity **depends on key type, data, exposure, environment, and business impact**. A seemingly minor missing-owner flaw becomes HIGH if it blocks root recovery.

### 22.3. Distinguishing statuses

- **OPEN:** confirmed drift not yet addressed.
- **INVESTIGATING:** tracing permission origin or impacted data.
- **MITIGATED:** temporary risk reduction applied while root fix pends.
- **READY_FOR_RETEST:** executing team claims fixed.
- **RESOLVED_VERIFIED:** updated permissions independently verified.
- **ACCEPTED_RISK:** risk owner accepted with expiration; ongoing monitoring required.
- **INSUFFICIENT_EVIDENCE:** cannot conclude yet.

Never close a finding on "IAM ticket submitted" or "role owner confirmed." Require **post-change verification of effective permissions**.

## 23. Access review metrics and reporting

### 23.1. Useful metrics

| Metric | Meaning |
| --- | --- |
| **Entitlement coverage** | Proportion of effective rights reviewed out of total population |
| **Owner/custodian coverage** | Proportion of keys/entitlements with valid accountable parties |
| **Unapproved high-risk grants** | Sign/Decrypt/Unwrap/Derive/Admin rights lacking approvals |
| **Stale privileges** | Rights persisting post-JML, project close, or expiry |
| **Excess-privilege reduction** | Verified reduced/removed privileges |
| **Break-glass post-use review** | Emergency rights closed and reconciled after use |
| **Access drift detection time** | Lag from misconfigured grant to detection |
| **Remediation time by severity** | Closure speed calibrated to risk |
| **Repeat findings** | Excess permissions reappearing after closure |
| **Evidence completeness** | Review cases with full source, scope, and timestamps |
| **Independent closure rate** | Findings retested by someone other than the executor |
| **Key lifecycle access alignment** | Retired/revoked keys reducing new-use permissions |
| **Emergency recovery readiness** | Recovery capability maintained within controlled bounds |

A "100% access reviewed" dashboard misleads if it counts only **rights listed in inventory** while missing cross-account grants. Check **population, denominators, account/region coverage, and evidence limits**.

### 23.2. Signals for continuous monitoring

- New roles granting **Decrypt/Unwrap/Sign** broader than approved profiles.
- Anomalous CreateGrant, PutKeyPolicy, ChangeTrust, or ScheduleDeletion calls.
- Decommissioned workloads still showing KMS activity.
- Principals transferring teams while keeping HSM admin rights.
- Temporary incident permissions lingering unrevoked.
- Retired signing keys still receiving new Sign calls.
- Disabled KEKs while apps keep decrypting via long-lived plaintext DEK caches.
- Backup operators hitting KMS outside restore windows.
- Trusted public key registries altered without change approvals.
- KMS auditing disabled or retention unexpectedly shortened.

These signals should **open owned tickets/alerts**, not merely increment dashboard counters.

## 24. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| **Reviewing role names, not effective permissions** | Misses inherited/assumed/grant paths | Analyze effective access paths per provider |
| **Reviewing only human users** | Workloads/service accounts forgotten | Cover non-human identities |
| **Ignoring indirect admin/trust rights** | Enables self-granting Sign/Decrypt | Inspect CreateGrant, policies, trust, recovery |
| **Key owner self-approving own permissions** | Conflict of interest | Independent review/approval matching risk |
| **Approving because "always used it before"** | Perpetuates excess privilege | Require current scoped business need |
| **Omitting policy versions** | Past decisions cannot be reconstructed | Record baseline and effective dates |
| **Assuming KMS non-exportable equals zero risk** | Decrypt/Sign APIs abused | Inspect usage grants and workloads |
| **Passing unused rights based solely on usage logs** | Dormant rights stay dangerous | Rely on approvals, threat model, least privilege |
| **Removing from one group only** | Role assumptions/tokens remain open | Retest entire effective access path |
| **Trusting caller-supplied tenant claims** | Enables cross-tenant access | Derive context from authenticated identity/resource |
| **Treating Decrypt as permission to read all records** | Skips business authorization | Enforce principal–tenant–object checks |
| **Ignoring keystores/key logs** | Private/session secrets leak in debug | Secrets hygiene and runtime access review |
| **Ignoring backups/recovery** | Loses or over-exposes recovery paths | Review custodians, quorums, restore paths |
| **Wiping all retired KEK rights immediately** | Breaks old backup restores | Separate write rights from recovery-only |
| **Leaving break-glass grants unbounded** | Silent standing admin access | JIT expiry, post-use review |
| **Passing reviews missing regions/accounts** | Missed grants | Mark INSUFFICIENT_EVIDENCE |
| **Omitting remediation owners/deadlines** | Findings linger indefinitely | Severity-based SLAs, escalation |
| **Closing findings as soon as tickets open** | Permissions unchanged | Retests, negative tests, auditing |
| **Pasting raw DEKs/private keys into evidence** | Reviews leak secrets | Use key IDs, metadata, redacted evidence only |
| **Running only periodic reviews** | Bad grants persist for months | Event-driven + drift detection |
| **Assuming key rotation revokes all permissions** | Broad grants/rights may persist | Update IAM and check data/key exposure |

## 25. Key management access review implementation checklist

### Preparation and accountability

1. Are **policy/baseline version** and review window approved?
2. Does scope cover **environments, accounts, regions, partitions, tenants, and providers**?
3. Are all **DEK/KEK/root/signing/HMAC/trust/recovery assets** properly in scope?
4. Is there an inventory of **human, workload, service account, external, and emergency principals**?
5. Does each key list **owner, custodian, purpose, state, cryptoperiod, and dependencies**?
6. Do owners understand **permissions and business need** before choosing KEEP?
7. Are reviewers independent of anyone able to self-grant sensitive access?
8. Are **risk-based cadences** and immediate triggers on role/key/trust changes active?

### Effective access and least privilege

9. Are **direct, group, assumed role, cross-account, resource policy, and grant** paths analyzed?
10. Are **explicit denies/conditions/boundaries** evaluated per provider semantics?
11. Are **indirect escalation** paths (CreateGrant/ChangePolicy/AssumeRole) checked?
12. Are Decrypt/Unwrap scoped by key ID, tenant/purpose, and environment?
13. Do Sign/GenerateMac enforce purpose scope, payload authorization, and authentication policies?
14. Does Verify pull public keys/trust from **authenticated sources**?
15. Are DeriveKey/KeyAgreement/static secrets bounded on roots and key usage?
16. Do Export/Import, recovery, and raw key access have explicit policy/risk approvals?
17. Is KMS IAM separated from **tenant and record-level business authorization**?
18. Are **KMS encryption context and AES-GCM AAD** constructed from trusted sources?
19. Are DEK caches, session tokens, HSM cards, and offline recovery shares reviewed?
20. Are **inactive principals, orphaned service accounts, and unapproved shared admin credentials** eliminated?

### Lifecycle and incidents

21. Do new Encrypt/Sign permissions obey **key state and cryptoperiod**?
22. For retired keys, are historical Decrypt/Verify/Unwrap rights constrained and audited?
23. Do rotation plans check **revoking grants on old/new keys**?
24. Before revoking recovery rights, are **backup KEK/DEK dependencies** checked?
25. Does break-glass enforce time limits, auditing, and independent post-use review?
26. Upon key misuse, does **incident response trigger immediately**?
27. Are raw key compromise, key usage compromise, and policy compromise distinguished?
28. Is **session/credential caching** evaluated post-revocation?

### Evidence and closure

29. Does evidence reflect **effective privileges** from trusted sources within scope?
30. Are **timestamps, sources, accounts, regions, policy versions, and integrity references** included?
31. Do review records specify **KEEP/REDUCE/REVOKE/TIME_BOUND/INVESTIGATE** with justifications?
32. Is missing evidence documented explicitly rather than defaulting to PASS?
33. Do findings specify severity, business owner, remediation owner, and deadline?
34. Do high-risk findings enforce compensating controls and escalation?
35. Are grant modifications executed through approved workflows rather than ad-hoc edits?
36. Are **fresh snapshots and negative tests** captured post-revocation?
37. Do closures carry independent verification and audit references?
38. Are raw secrets, passwords, recovery shares, and tokens excluded from review packets?
39. Do review packets honestly disclose scope limitations and residual risk?
40. Are metrics tracked for excess privilege, remediation, access drift, and repeat findings?
41. Are next review cycles and event-driven triggers scheduled?
42. Do processes inspect **key trust registries**, certificate lifecycles, and HSM operators outside standard IAM?

## 26. Self-check questions

**Q1.** How does an access review differ from a cryptographic policy review?

**Answer:** Access review checks **who holds which rights on which keys/resources, whether rights remain needed, and whether they are properly applied**. Policy review evaluates whether **the rules themselves**—on algorithms, lifecycles, trust, recovery, and enforcement—remain sound.

**Q2.** A KEK sits inside an HSM and is non-exportable. Must workload Unwrap/Decrypt permissions still be reviewed?

**Answer:** Yes. Workloads holding Unwrap/Decrypt can invoke APIs to open DEKs or data without exporting the KEK. Protecting key material never substitutes for controlling **key usage**.

**Q3.** A user lacks direct Decrypt yet can run CreateGrant for themselves. Is this high risk?

**Answer:** Yes. Administrative access can **self-escalate into key usage**. Reviews must analyze indirect paths and SoD, not merely direct Decrypt lists.

**Q4.** A role may Decrypt tenant A's KEK, yet the application skips invoice ownership checks. Is access review enough to stop reading the wrong invoice?

**Answer:** No. Access review constrains key usage rights, whereas **business authorization** per record must still run at request time. KMS context/AAD assists without replacing full business authorization.

**Q5.** Why can a departed employee's account remain dangerous after personal logins are disabled?

**Answer:** They may retain **shared service credentials, assumed-role access, HSM smart cards, offline recovery shares, or tokens**. Leaver workflows must inspect every path.

**Q6.** Why must a review not mark PASS if an HSM region blocks listing grants?

**Answer:** That is **INSUFFICIENT_EVIDENCE**. Lack of visibility does not prove absence of dangerous grants. Collect scoped evidence or disclose the limitation.

**Q7.** A KMS Decrypt permission sat unused for six months. Can it be auto-revoked immediately without checking with the owner?

**Answer:** Not automatically. It might support rare disaster recovery. Check owner, data retention, and backup dependencies, potentially shifting to **JIT restore-only** instead of breaking recovery.

**Q8.** An Ed25519 signature validates with a public key embedded in the request. Is the signer authenticated?

**Answer:** No. Public keys must originate from a **verified trust registry/certificate/JWKS**. Permissions to modify that trust registry also need access reviews.

**Q9.** Why can VerifyMac-only differ from holding the raw HMAC key?

**Answer:** Anyone holding the raw HMAC key can compute MACs for arbitrary messages. VerifyMac-only meaningfully restricts capability only when the API/KMS/HSM **holds the secret internally** and blocks MAC generation or key export.

**Q10.** After revoking a KMS grant, are plaintext DEKs guaranteed gone from a compromised workload?

**Answer:** No. DEKs may already be cached in memory or copied by the attacker. Evaluate **key usage/material compromise, caches, sessions, and affected data**, not just updated IAM state.

**Q11.** Why must reviewers inspect backup/recovery vault permissions?

**Answer:** A principal without daily Decrypt might **restore KEKs/roots** via backups/quorums and access data. This is a privileged path often sitting outside online API IAM.

**Q12.** Does dual control mean split knowledge?

**Answer:** No. Dual control requires **multiple independent actors to approve/execute**; split knowledge divides secret reconstruction into shares. Both can be combined for HSM roots/recovery.

**Q13.** An old key passed its cryptoperiod for new Encrypt while backups still need Unwrap. How does access review handle it?

**Answer:** Revoke/remove new-data-creation rights while retaining **bounded restore-only/legacy read** if policy permits, backed by approvals, auditing, and restore tests before destroying the KEK.

**Q14.** Why is combining Sign and permission to edit trusted JWKS dangerous?

**Answer:** One actor could both **forge signatures** and **swap the public key verifiers trust**, defeating separation of duties and provenance. Reviews must cover both key operations and trust administration.

**Q15.** Why can't `KeyAccessReviewDemo` serve directly as a production IAM engine?

**Answer:** The code only compares simulated trusted snapshots and modeled approval fields. It does not resolve full **IAM semantics, key/resource conditions, cross-account paths, token sessions, physical access, or business authorization**, nor enforce policies inside KMS.

**Q16.** If a reviewer marks REVOKE without confirming the permission vanished from KMS, can the finding close?

**Answer:** No. Require **executing the change, fresh effective-permission snapshots/negative tests, and independent verification**; a decision alone does not alter runtime state.

**Q17.** When should teams trigger incident response rather than only logging an access review finding?

**Answer:** Whenever evidence or reasonable suspicion points to **active abuse, raw key compromise, hijacked privileged access, or data impact**, triggering immediate containment/investigation while review examines root causes and improvements.

**Q18.** Why might a "100% completed" review still be untrustworthy?

**Answer:** If population missed service accounts, cross-region keys, HSM recovery, or indirect grants; if missing evidence still passed; or if closures weren't retested. Inspect **scope, denominators, and provenance**.

**Q19.** Does access review replace proper AES-GCM nonces or TLS certificate validation?

**Answer:** No. Access review is one governance layer. **Cryptographic correctness** (nonce/AAD/tag, trust, authenticated key establishment) and **runtime authorization** still require separate verification and engineering.

**Q20.** What defines a safe KEEP decision?

**Answer:** Active principal, specific business need, matching key/action/tenant/environment, valid approval, no broader privilege than required, SoD/provenance reviewed, and a scheduled **next review date**.

## 27. Conclusion

**Access review is the process of validating and adjusting effective permissions allowing humans or workloads to use cryptographic keys.** What matters is not how many role names get signed off, but **who can actually Encrypt, Decrypt, Unwrap, Sign, GenerateMac, DeriveKey, Export, modify key policy, or recover secrets**, through which paths, for what purpose, and for how long.

A Java system running **KMS/HSM, DEKs/KEKs, envelope encryption, digital signatures, HMACs, KDFs, and TLS** must align **key owners/custodians, effective IAM permissions, tenant/resource business authorization, least privilege, separation of duties, JIT/break-glass governance, and auditing**. Reviews must encompass **humans, service accounts, indirect rights, trust registries, backups/recovery, and key lifecycles**.

**A review is complete only once permissions are assessed against trusted evidence, drifts have accountable owners, changes are executed, and effective access is re-verified.** Tightening permissions must never destroy data recoverability; equally, recoverability is never an excuse for unbounded Decrypt/Sign access.
