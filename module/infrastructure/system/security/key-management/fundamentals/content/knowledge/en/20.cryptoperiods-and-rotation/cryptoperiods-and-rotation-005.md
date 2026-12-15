# Rotation on Personnel Changes

## 1. Why Do Personnel Changes Directly Relate to the Key Lifecycle?

In a secure system, a **cryptographic key** is not governed solely by algorithm and usage duration. It is also tied to **people, accounts, services, and operational privileges**. When an employee leaves the company, transfers teams, loses administrative rights, changes contractors, or ceases to be a key custodian, the organization must assess **whether key material must be rotated or whether revoking access and credentials suffices**.

Example: A DevOps engineer leaves the company. That person previously had permission to read a secret exported in plaintext on their workstation. Disabling their corporate account is **necessary but not sufficient** to guarantee they did not keep a copy of the secret. If that secret is a shared HMAC key, the organization must evaluate **generating a new secret, updating consumers, and stopping acceptance of the old key**.

Conversely, an engineer who only held permission to invoke **KMS Decrypt** via an IAM identity, could never export a plaintext KEK, and shows no signs of key exposure may require **revoking IAM/sessions/grants and auditing logs and permission scope** as the primary action—rather than blindly re-encrypting every dataset across the enterprise.

Within the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, **Rotation on personnel changes** belongs to the **Cryptoperiods and rotation** chapter and connects:

- The key lifecycle from **generation, distribution, storage, usage, rotation, and revocation to destruction**.
- **DEKs/KEKs** in symmetric cryptography, KMS/HSM, and envelope encryption.
- **Private signing keys**, HMAC/PSKs, SSH keys, API credentials, and certificates.
- **IAM, least privilege, Separation of Duties (SoD), dual control**, inventory, and auditing.
- **Joiner–Mover–Leaver (JML)** workflows, incident response, backup/DR, and enforcement evidence.

**Core Principle:** A personnel change is **a mandatory signal to re-evaluate access and risk to keys**, not an automatic mandate to replace all key material in every case. The right decision depends on **who could know, obtain, or use the material**, key type, blast radius, and control evidence.

## 2. Distinguishing Access Revocation, Credential Replacement, and Key Rotation

The actions below serve distinct purposes:

| Action | Primary Effect | Replaces Key Material? |
|---|---|---|
| **Disable user / remove IAM role** | Blocks an identity from accessing systems | Usually **no** |
| **Revoke sessions/tokens** | Invalidates issued sessions/credentials | Usually **no**, though tokens/credentials become invalid |
| **Revoke KMS grants** | Blocks principal's Encrypt/Decrypt/Sign/Unwrap calls | **No** |
| **Rotate API token/SSH key/password** | Replaces credential proving identity or granting access | **Yes** for that credential |
| **Rotate HMAC/PSK/shared secret** | Replaces secret used for authentication/MAC across systems | **Yes** |
| **Rotate KEK** | Creates/selects new material to wrap DEKs | **Yes** for the KEK; DEKs may stay unchanged |
| **Rewrap DEK** | Changes wrapping of a DEK under a new KEK | **Does not** necessarily replace the DEK |
| **Rotate DEK + re-encrypt** | Replaces key directly encrypting data | **Yes**, usually requires re-encrypting payloads |
| **Rotate signing key pair** | Generates new private/public key pair for signatures | **Yes** |
| **Revoke certificate/trust** | Stops verifiers from trusting a credential/key per policy | Does not necessarily delete/erase the existing private key |
| **Destroy key material** | Eliminates usability of material in controlled domain | Irreversible; requires dependency inventory |

### 2.1. Why Disabling an Account Alone Can Be Insufficient

If a departing person already **knows or holds a copy of a secret**—such as an HMAC string on a laptop, an API token in a script, an SSH private key, or a plaintext DEK in logs—locking their account **cannot erase copies outside your control**.

Distinguish:

1. **System invocation authority:** controlled by IAM, KMS policy, SSH server, IdP, or API gateway.
2. **Possession/knowledge of secret material:** may persist after the account loses access.
3. **Ability to use the secret elsewhere:** e.g., an exposed private signing key can sign outside the HSM.
4. **Historical data already viewed:** changing a key cannot make an attacker forget plaintext already read.

### 2.2. Why You Do Not Always Rotate Every DEK

When an employee previously held permission to **call KMS Sign/Decrypt**, could not export material, the KMS was properly controlled, and there is no evidence of compromise, the primary response may be **revoking roles, sessions, and grants and verifying audits**. Replacing every DEK across every dataset could cause downtime, introduce migration risk, and break backups if done hastily.

However, if `Decrypt` rights were **abused to exfiltrate plaintext data**, or material/credentials may have been copied, evaluate **potentially exposed data scope and key replacement needs** separately.

## 3. Cryptoperiods and Event-Driven Rotation

A **cryptoperiod** is the usage span of key material according to policy-permitted purpose and state. Key governance typically distinguishes:

- **Originator-usage period:** phase permitted to create new ciphertexts, MACs, or signatures.
- **Recipient-usage period:** phase still permitted to decrypt/verify historical data, depending on key type and policy.
- **Retirement/revocation:** halting one or more operations; not necessarily equivalent to immediate material deletion.
- **Destruction:** destroying material once dependencies, retention, and recovery are handled.

### 3.1. Scheduled Rotation vs. Event-Driven Rotation

| Event Type | Signal | Typical Action |
|---|---|---|
| **Scheduled** | Policy deadline or usage budget reached | Replace material per cryptoperiod; planned cutover |
| **Transfer (Mover)** | Roles/scopes change | Revoke old grants, assign new scope; assess previously known secrets |
| **Departure (Leaver)** | Identity deactivated | Revoke sessions/accounts/credentials immediately per workflow; assess material exposure |
| **Key admin privilege revoked** | No longer a key custodian | Reassign role, SoD, quorum, recovery custody; rotate if keys/shares are at risk |
| **Contractor offboarded** | Access must end | Revoke access; rotate shared/exposed credentials if needed |
| **Lost laptop/token** | Credential/secret may be exposed | Incident workflow, rotate credentials, assess exported keys |
| **Suspected insider threat** | Ongoing misuse risk | Containment, priority revocation, rotation per exposure scope, forensics |
| **IAM/KMS grant incident** | Unexpected permissions detected | Close grants, audit invoked operations, consider key material compromise |

### 3.2. A Cryptoperiod Is Not Just an Expiration Date

A key set to expire next year may need **early retirement today** if suspected compromised during a staffing change. Conversely, a key past its **originator-use period** may still need to exist to **Decrypt/Verify historical data** per retention.

**Do not simply delete all old keys when staff change.** Keys may protect archives, encrypted DEKs, certificate histories, or retained records.

### 3.3. Event-Driven Rotation Does Not Replace Scheduled Policy

A system should maintain **both scheduled cryptoperiods** and **event-driven reassessment**. Never say "we just rotated because someone left" as an excuse to drop monitoring of nonce limits, usage quotas, or expiry policies.

## 4. JML: Joiner, Mover, Leaver in Key Management

~~~mermaid
flowchart TD
    H["HR / manager event"] --> I{"JML event type"}
    I -->|Joiner| J["Approve role, least privilege, training"]
    I -->|Mover| M["Revoke old rights, grant new scope, assess secret exposure"]
    I -->|Leaver| L["Revoke identity/sessions/credentials, reclaim devices"]
    J --> R["Key inventory + access graph"]
    M --> R
    L --> R
    R --> D{"Could key material have been copied/exposed?"}
    D -->|No, sufficient evidence| A["Revoke/adjust access, audit, skip material rotation if unnecessary"]
    D -->|Yes or cannot rule out| K["Rotate affected keys, rewrap/re-encrypt/trust cutover per type"]
    A --> V["Verify + evidence"]
    K --> V
    V --> Z["Close change/incident, monitor residual risk"]
~~~

### 4.1. Joiner: Grant Least Privilege from Day One

When a new employee takes on duties:

- Assign **functional roles**; never send master secrets over chat or email.
- Prefer **workload identities** and **KMS operations** over raw key copies.
- Establish device trust, MFA, token lifetimes, approvals, and logging.
- Never reuse credentials known by former staff out of convenience.
- Separate **operator, approver, auditor, and data owner** responsibilities.

### 4.2. Mover: Revoke Old Roles Before Privileges Accumulate

An engineer moving from production operations to QA should likely **no longer hold production KMS Decrypt or KeyAdmin**. Adding the QA role without removing the old role causes privilege accumulation.

Every Mover event must:

1. Identify **old permissions no longer needed**.
2. Revoke roles, grants, sessions, and access across relevant systems.
3. Review secrets the employee could previously **export or read in plaintext**.
4. Grant new permissions under least privilege and check cross-role assumptions.
5. Record evidence/approval; never assume "changed teams" automatically removed access.

### 4.3. Leaver: Act by Effective Time and Risk

For routine departures, offboarding schedules must ensure **timely identity/session/credential revocation** and inventory of secrets known by that person. When misuse is suspected, execute **proactive containment**—potentially off-hours—while properly preserving evidence.

Never treat an HR email saying "employee departed" as technical proof that every token, API key, SSH access, grant, and certificate has been invalidated.

## 5. Classifying Assets Impacted by Personnel Changes

| Asset Type | What May Persist After Departure | Triage Action |
|---|---|---|
| **IdP account and SSO sessions** | Unexpired access sessions, refresh tokens | Disable, revoke sessions, verify propagation |
| **IAM role / KMS grant** | Rights to assume role or invoke Decrypt/Sign | Revoke roles/grants and check indirect permissions |
| **SSH keys** | Private key on personal/work laptop | Remove authorized key/cert access; rotate credentials/key pairs as needed |
| **API token / PAT** | Tokens in scripts, browsers, or CI | Revoke/rotate tokens, check service dependencies |
| **HMAC/PSK/shared secret** | Secret could be memorized/copied | Generate new secret, redistribute, stop accepting old |
| **Private signing key** | Possible export or retained copy | Check HSM non-exportable status; rotate key/trust if at risk |
| **KEK in KMS/HSM** | Operator could previously grant/modify rights | Revoke grants/policies; assess export/backup/material exposure |
| **Data DEKs** | Plaintext DEKs may have sat in RAM/logs/exports | Assess which DEKs leaked; re-encrypt per risk |
| **Certificate/client identity** | Certificate/private key on endpoint | Revoke/rotate cert and update trust |
| **Recovery shares / backup keys** | Holder still retains recovery share | Replace custodian, evaluate quorum/reconstitution |
| **Application service accounts** | Credentials shared among multiple people | Assign owner; rotate if a departing person knew the secret |
| **Key management scripts/CI secrets** | Secrets in repos, job logs, artifacts | Scan, revoke, migrate to secure secret provisioning |

**Do not confuse directory credentials with key material**: if a credential used to **log into KMS** is exposed, rotate/revoke that credential; that does not automatically mean every KEK inside KMS leaked. Conversely, if a raw KEK was exported, changing login credentials **does not stop** an attacker from using the KEK outside KMS.

## 6. Deciding Whether Key Material Must Rotate

Base the decision on **exposure paths to the material**, **secret type**, and **verifiability**.

| Personnel Scenario | Evidence / Risk | Typical Appropriate Action |
|---|---|---|
| Employee only read KMS audit dashboard | No Decrypt, export, or grant rights | Revoke dashboard access; do not auto-rotate DEKs/KEKs |
| Employee had KMS Decrypt but could not export KEK | Principal loses access; audit shows no misuse | Revoke grants/sessions, check accessed data; assess further per threat model |
| Person knew shared HMAC secret | May hold a copy | **Rotate shared HMAC secret**, update all peers |
| Person held PAT / SSH private key | Credential likely still on device | Revoke/rotate credential and remove old trust |
| Person held copy of plaintext DEK | Risk of offline decryption | **Replace DEK and evaluate re-encrypting** affected data |
| Person held plaintext KEK or backup key | Can unwrap many DEKs offline | **Replace KEK**, assess exposed DEKs, rewrap/re-encrypt per incident |
| HSM operator changes roles; private key non-exportable | No sign material left HSM, yet held Sign rights | Revoke Sign/KeyAdmin; check misuse audit and trust policy |
| Private signing key exported or copied | Can create signatures outside HSM | **New key pair**, update certificates/JWKS/verifiers, evaluate signatures |
| Recovery share holder departs | May still hold share | Replace custodian/share or reconstitute secret per threshold/quorum policy |
| Suspected insider data exfiltration | Cannot trust "no leak" conclusion from incomplete logs | Containment + incident assessment + scoped material rotation |

### 6.1. When Access Revocation Suffices vs. When It Does Not

**Access revocation** primarily stops **in-system usage** after revocation takes effect. **Key material rotation** addresses the risk of secrets that may already reside **outside system control**.

When unsure whether an employee could copy a secret, do not guess. Inspect **exportability, KMS API permissions, audit events, secret manager reads, endpoint posture, access logs, source/CI artifacts, and backup paths**. Where evidence is incomplete, document **residual uncertainty** and assess risk by data sensitivity.

### 6.2. Rotating Every Key Is Not Always Safer

Uncontrolled mass rotation can cause:
- Unreadable ciphertexts or archives.
- Loss of ability to verify historical signatures.
- Outages while consumers lag updates.
- Leaking new keys into CI, chat, and logs during an emergency rush.
- Temporarily widening IAM permissions to push migration through.

**Rotation requires scope, cutover, verification, and a rollback/recovery plan.** Urgency is never an excuse to abandon secret hygiene.

## 7. Human Roles and Separation of Duties

In key management, the following roles should not default to the same person:

- **Key owner:** defines purpose, cryptoperiod, and risk acceptance.
- **Key custodian/HSM operator:** operates key lifecycle and protects material.
- **KMS/IAM administrator:** governs policies and grants per procedure.
- **Data owner:** approves who may use keys to process business data.
- **Rotation executor:** runs key-transition workflows and consumer cutover.
- **Security approver:** approves sensitive operations, especially export/delete/recovery.
- **Auditor:** independently inspects events and evidence.

### 7.1. When a Privileged Role Holder Departs

If the sole **key custodian** or approver leaves that role, execute simultaneously:

1. **Revoke privileges** and personal credentials.
2. **Appoint a replacement** per SoD/maker-checker.
3. **Update quorum, HSM operator cards, or recovery shares** where used.
4. **Inspect effective permissions** across indirect roles, trust boundaries, and emergency accounts.
5. **Protect availability:** ensure the organization does not lose rotation/recovery capability due to missing authorized personnel.
6. **Assess material exposure:** must any secrets/shares rotate immediately?

### 7.2. Dual Control and Split Knowledge

Sensitive workflows use **two-person approval** or split key shares so no single person can recover/export a master secret alone. When one share holder leaves, replacing the entire master secret is not always required if threshold and risk remain intact, yet you must **evaluate re-sharing/reconstitution per policy**, inventory share copies, and revoke participation rights.

**Never send an entire share or master key over chat** to onboard a replacement quickly.

## 8. Key Offboarding Must Integrate with IAM and IdP

~~~mermaid
sequenceDiagram
    participant H as HR / Manager
    participant I as IdP / IAM
    participant K as KMS/HSM
    participant A as Application / Secret Manager
    participant S as Security/Audit
    H->>S: Notify mover/leaver + effective time
    S->>I: Disable/modify roles, revoke sessions/tokens
    I-->>S: Effective permissions readback
    S->>K: Remove grants/roles, protect key policy
    K-->>S: Key permission state + audit
    S->>A: Revoke PAT/SSH/shared secrets when needed
    A-->>S: Recipient cutover + ownership evidence
    S->>S: Assess exposure and decide rotation per key type
    S-->>H: Closure evidence, exceptions, residual risk
~~~

### 8.1. Permission Paths to Inspect

An employee without direct KMS Decrypt may still hold:

- **`AssumeRole`** into a decryption workload.
- **`CreateGrant`/`ChangeKeyPolicy`** for themselves.
- **IAM `PassRole`**, able to deploy pods/jobs under a privileged service account.
- Read access to a **secret manager** storing HMACs/credentials.
- Access to **CI/CD logs and deployment secrets**.
- Access to **break-glass roles** or vault unseal/recovery ceremonies.
- Management rights over trusted JWKS/CA, able to alter verifier-trusted public keys.

Evaluate **effective permissions and self-escalation paths**, not just visible HR/IdP group names.

### 8.2. Identity Revocation May Not Propagate Instantly

Credentials or client sessions may have TTLs, caches, or offline validity. After `DisableAccount`, verify:

- Are old sessions/tokens still usable?
- Must KMS grants or role sessions be revoked independently?
- Are endpoint certificates/SSH keys still accepted by servers?
- Do service accounts have credentials shared outside the IdP?
- Do any services run on static credentials belonging to the departing person?

**Marking an HR ticket "closed" does not prove every technical access path is dead.**

## 9. Cryptoperiods When Key Owners or Custodians Change

### 9.1. Key Ownership vs. Material Possession

Changing the **key owner** in inventory does not change key material. However, the new owner must:

- Assume accountability for approving purpose, usage limits, and cryptoperiod.
- Inspect grants, dependent services, and key policies.
- Confirm valid recovery paths and backups/DR.
- Review audits, policy exceptions, and who holds export privileges.
- Decide whether **event-driven rotation** is needed based on material exposure.

### 9.2. Originator-Use and Recipient-Use Across Personnel Changes

Example: a signing key used for years:

- The departing employee must no longer be permitted to **Sign** new items after leaving the role.
- The system may still need to **Verify** historical signatures using the associated public key/certificate per policy.
- If the private key leaked, revoke trust/certificates or adjust Verify policies per the incident.
- Deleting a public verification key does not erase old signatures; it can break verification of valid data.

**Do not set a single timestamp to "wipe all traces of the key"** while legal, audit, and recovery obligations remain.

### 9.3. Decisions Driven by Security Strength and Usage Budgets

Even when personnel never change, a cryptoperiod may have to end due to key age, AEAD Encrypt count, nonce/counter budget, algorithm policy, or internal standards updates. **Personnel rotation is an additional trigger**, not a substitute for technical key-usage governance.

## 10. Standard Runbook: Event Intake, Access Revocation, Assessment, and Rotation

A reliable workflow **connects HR–IAM–KMS–application–security–data owner**, with idempotency, effective timestamps, and readback evidence.

~~~mermaid
flowchart TD
    A["HR/manager: confirm JML event"] --> B["Identify identity, effective time, severity"]
    B --> C["Revoke roles, sessions, tokens, grants per scope"]
    C --> D["Inventory related keys and credentials"]
    D --> E["Assess exposure + off-system usability"]
    E --> F{"Must secret/material change?"}
    F -->|Not needed, sufficient evidence| G["Verify access denial + audit"]
    F -->|Yes or suspected compromise| H["Generate replacement per policy"]
    H --> I["Cut over producers, consumers, trusted recipients"]
    I --> J["Rewrap / re-encrypt / trust update per key type"]
    J --> K["Verify, restore, stop old use"]
    G --> L["Store evidence and residual risk"]
    K --> L
    L --> M["Close change/incident and monitor"]
~~~

### 10.1. Step 1: Receive Event and Determine Urgency

Minimum inputs:

- Stable **Event ID**, type JOINER/MOVER/LEAVER/INCIDENT.
- Identity/person and aliases across IdP, cloud, source control, CI, VPN, secret manager.
- Effective timestamp and affected systems/teams.
- Risk tier and whether credential or key compromise is suspected.
- Coordinator, approver, and policy deadline.
- Special conditions: legal hold, active investigation, sudden involuntary termination.

If insider threat is suspected, **do not wait for monthly rotation**; trigger appropriate containment.

### 10.2. Step 2: Revoke Access Before Further Abuse Occurs

Depending on event and policy:

1. Disable/restrict identity; revoke active sessions, refresh tokens, PATs, and SSH access.
2. Revoke **KMS grants**, AssumeRole/PassRole, KeyAdmin, Sign/Decrypt/Unwrap.
3. Lock down edits to **key policies, IAM roles, HSM settings, and audit destinations**.
4. Revoke VPN, bastion, CI deployment credentials, Kubernetes access, and secret manager grants.
5. Read back **effective permissions** and run appropriate negative access tests.
6. Never destroy or delete logs of investigative value.

**Order may need adjustment** to avoid tipping off an insider or keep services available; any adjustment must follow approved incident/HR/security workflows, not ad-hoc developer judgment.

### 10.3. Step 3: Build the Access Graph and Key Inventory

Trace paths:

~~~text
Employee identity
    |
    +-- SSO / IAM roles
    |      +-- KMS Sign / Decrypt grants
    |      +-- CreateGrant / ChangeKeyPolicy / AssumeRole
    |
    +-- Device / SSH / API tokens
    |
    +-- Secret manager / CI / source / logs
    |      +-- Shared HMAC, PSK, database credential
    |
    +-- HSM custodian / recovery shares
    |
    +-- Datasets / tenant scopes
           +-- DEKs --> encrypted DEKs --> KEKs
           +-- Signing keys --> public trust/JWKS/certs
~~~

If key inventory lacks the mapping **key material ↔ owner ↔ consumers ↔ datasets ↔ backups**, scoping rotation without causing outages becomes difficult.

### 10.4. Step 4: Classify by *Exposure*, Not Just Job Title

The critical question: **Could the departing person have taken a copy of the key and used it after losing IAM?**

- Is the KMS truly **non-exportable**?
- Did they hold **Decrypt** to retrieve plaintext DEKs or data?
- Did they hold **`GenerateDataKey`** returning plaintext DEKs to the JVM?
- Did the secret manager let them read plaintext HMAC/PSK?
- Did they access source/CI/logs/backups holding secrets?
- Was a device lost, or a token used from an untrusted endpoint?
- Did self-escalation paths exist to export keys or issue grants?

Record findings as **NO_EVIDENCE_OF_MATERIAL_ACCESS**, **POTENTIALLY_EXPOSED**, **CONFIRMED_EXPOSED**, or equivalent, along with **evidence confidence**. Never infer safety from "no `ExportKey` event seen" if logging coverage is incomplete.

### 10.5. Step 5: Plan Cutover by Secret Type

If rotation is needed:

- Generate **genuinely new material**, not just an alias swap.
- Define **new key ID/version, algorithm, purpose, owner, and cryptoperiod**.
- Update consumer inventory, cutover schedule, and negative tests.
- Distribute wrapped keys or credentials via authenticated channels; never send raw keys over chat or plaintext HTTP.
- Verify old-key acceptance stopped within the intended scope.
- Destroy only once **backups/retention/key dependencies** are verified.

### 10.6. Step 6: Verify and Close

Close a change only with evidence from **IdP/IAM/KMS and applications**, not merely a ticket status. Document **which keys rotated, which only had access revoked, rationale, test results, and residual risk**.

## 11. Rotating HMACs, PSKs, and Multi-Person Shared Secrets

**Shared secrets** are typically first in line for rotation whenever someone had plaintext visibility, because no remote control can reliably erase copies they retained.

For example, a team uses a **shared HMAC key** to authenticate webhooks across multiple apps. One member transfers to an unrelated department. If that member had read access to the raw HMAC secret in the secret manager, the organization must evaluate replacing the secret for that scope.

### 11.1. Safe Rotation Flow

1. **Generate a new secret** via an approved CSPRNG/KMS/secret manager.
2. Create a **new version** (e.g., v2) with proper purpose and owner.
3. **Provision v2** to producers/consumers over an authenticated, least-privilege channel.
4. Allow MAC verification **by key ID/version** during a short window if policy and protocol require.
5. Switch producers to **sign/MAC exclusively with v2**.
6. Confirm every consumer received v2 and monitor old-version traffic.
7. **Stop accepting v1** at the policy deadline, including offline workers.
8. Revoke or destroy v1 per retention/dependencies and incident severity.
9. Audit consumer cutover evidence and rollback/replay errors.

### 11.2. Temporary Dual-Read Carries Risk

During migration, verifiers may temporarily accept v1 and v2 to prevent downtime. Yet if **v1 was exposed**, accepting v1 allows an attacker to keep forging. Decide **whether a compatibility window is permissible** based on severity rather than defaulting to dual-read for every incident.

### 11.3. Replay and Key Versions

A valid webhook MAC under v1 can be replayed if the protocol lacks timestamps/challenges/nonces/operation state. Rotation does not replace **anti-replay**. Once v1 is blocked, verification must **reject v1**, never falling back indefinitely just because a legacy consumer lagged.

### 11.4. Avoid Organization-Wide Master Shared Secrets

If one HMAC/PSK spans multiple environments, services, or tenants, every personnel change can force wide rotation. **Scope secrets by purpose, environment, tenant, and consumer** from the beginning to shrink blast radius and simplify leaver rotation.

## 12. Rotating KEKs in KMS/HSM When Key Custodians Change

A **KEK (Key Encryption Key)** typically protects many DEKs. Someone leaving a KMS/HSM operator role does not automatically mean they know the KEK in plaintext.

### 12.1. When the KEK Is Non-Exportable and Audits Are Trustworthy

If the KEK was generated inside the KMS/HSM, policy blocks raw-byte export, and the person held only controlled admin privileges, priority actions usually include:

- Revoke **KMS KeyAdmin/ChangeKeyPolicy/CreateGrant** and their logins.
- Check indirect privileges, KMS grants, and role sessions.
- Update custodians/quorum and recovery rights if they held a share.
- Inspect KMS logs: Sign/Decrypt/Unwrap, policy changes, and attempted exports.
- Assess **KEK rotation** per key policy and confidence in controls.
- Verify availability of DEKs/datasets/backups before replacing material.

**Never equate "non-exportable" with "zero risk."** A principal with `Decrypt` rights could have **fetched plaintext DEKs** via API or abused KMS as a decryption oracle.

### 12.2. When the KEK May Have Been Copied

If the KEK was exported in plaintext, backups lacked protection, or the person held enough material to reconstruct the KEK:

1. Handle as **potential/confirmed KEK compromise** per evidence.
2. Stop new Wrap operations under the old KEK.
3. Generate a **new KEK** inside an approved protection boundary.
4. Rewrap DEKs still needing use, updating `keyRef`/material version.
5. Evaluate **encrypted DEK blobs** an attacker might have collected previously.
6. If the attacker could unwrap old DEKs, evaluate **replacing DEKs and re-encrypting** at-risk data.
7. Test restores and confirm consumers cut over.
8. Retain/retire/destroy the old KEK according to dependencies without stranding valid data.

### 12.3. Rewrapping a DEK Is Not Re-Encrypting the Payload

~~~mermaid
flowchart TD
    P["Ciphertext + AES-GCM nonce/tag"] --> D["DEK-A"]
    D --> W1["Wrapped DEK under KEK-v1"]
    W1 --> R["KMS Rewrap"]
    R --> W2["Wrapped DEK under KEK-v2"]
    W2 --> P
    N["Payload still uses DEK-A; ciphertext unchanged"] --> P
~~~

This diagram shows the logical relationship, not a direct ciphertext transformation. While **DEK-A is unexposed**, rewrapping under KEK-v2 may suffice for **planned KEK rotation**. Once DEK-A is exposed, **rewrapping does not make the DEK secret again**.

### 12.4. KEK Rotation Does Not Reset DEK Nonce State

Changing the KEK while keeping **DEK-A** for AES-GCM does not create a new nonce namespace. All writers using DEK-A must still prevent reusing **(DEK-A, nonce)** across rotations and restarts.

## 13. Rotating DEKs When Personnel May Have Exfiltrated Data

A **DEK (Data Encryption Key)** directly protects ciphertexts. If someone may have obtained a **plaintext DEK**, current ciphertexts and old copies can be decrypted offline outside the system.

### 13.1. DEK Replacement Procedure

1. Identify the DEK material and **all objects/tenants/backups** encrypted under it.
2. Containment: block new Encrypt under the old DEK as severity dictates.
3. Generate a new DEK meeting algorithm, entropy, and key-usage policies.
4. Decrypt/verify old ciphertexts under approved permissions.
5. **Re-encrypt payloads** under the new DEK with fresh nonces/tags/AAD.
6. Wrap the new DEK under the policy-appropriate KEK.
7. Update encrypted DEK, nonce, ciphertext/tag, and key reference/version **consistently**.
8. Verify integrity, tenant authorization, and backup restores.
9. Cut over readers/writers; retire/revoke old material after dependency review.

**Changing `keyRef` in metadata does not replace the DEK** if the ciphertext remains encrypted under the old DEK.

### 13.2. Consequences of Already-Exposed Data

Even after re-encryption finishes, an attacker who captured plaintext earlier still possesses that content. Evaluate **data exposure, data sensitivity, notification duties, and evidence** per policy.

### 13.3. Avoid Destroying the Old DEK Before All Consumers Switch

During migration, some readers may still need the old DEK for historical data; yet **never allow producers to keep Encrypting new records under revoked or compromised material**. Transition duration depends on incident severity and business continuity—do not default to a long compatibility window.

## 14. Rotating Private Signing Keys and Trust When Signers Change

Digital signatures have two sides:

- **Private signing key:** creates signatures; must be protected and restricted to authorized signers.
- **Public verification key/certificate:** verifies signatures; may remain needed for history even after the private key retires.

### 14.1. Authorized Signer Who Could Not Export the Private Key

An authorized signer leaves the role. If the private key is **non-exportable in an HSM**, signatures were generated via the HSM, and audits are trustworthy, primary steps may be:

1. Revoke their **`Sign` authorization and sessions**.
2. Revoke permissions to alter signing policies/quorum and approvals.
3. Inspect signatures created around the role transition.
4. Update owners/approvers and signer identity mappings.
5. Check whether policy requires a **new signing key when the signer changes** (especially keys bound to personal identities).

**Do not treat an organizational signing key and a personal signing key as identical.** Keys tied to individual identities typically follow different policies from application/enterprise keys.

### 14.2. When the Private Key May Be Exposed

If the departing person could retain a copy of the private key:

- Generate a **new key pair** inside an HSM/KMS or appropriate security boundary.
- Update **certificates/JWKS/trust stores/recipients** as appropriate.
- Revoke/disable old signing authorization and **notify verifiers** per trust policy.
- Assess issued tokens/signatures, signing timestamps, and timestamping mechanisms.
- Execute a **cutover** so new outputs use the new key while historical data follows evidence policy.
- Do not merely call `DisableKey` in the HSM: the attacker can sign **outside the HSM** with their stolen copy.

### 14.3. JWT Signing Keys and `kid`

If departing personnel held the JWT private signing key or could push secrets to CI, assess the risk of **forged tokens**. Rotation requires:

1. New key, new `kid`, and public JWKS distributed via a trusted issuer.
2. Signing producer switches keys; verifiers update trust and algorithm allowlists.
3. If the old key is compromised, handle **old tokens, revocation/expiry, and cache refreshes** per severity.
4. Never trust arbitrary JWKS URLs or `kid` values supplied by unverified tokens.
5. Audit issuer/trust-chain updates and confirm no verifier still trusts the old compromised key.

### 14.4. Viewing a Public Key Does Not Require Rotation

Knowing an organization's **public key** is not a reason to rotate the private key. Yet if someone could **alter public keys in the trust store** or distribute rogue keys, remediate **authorization and trust distribution** due to impersonation/MITM risk.

## 15. SSH Keys, API Tokens, Certificates, and Departing Devices

These credentials relate more to **access rights** than encrypted data at rest, yet they can serve as stepping stones to compromise KMS or secret managers.

### 15.1. SSH

- Remove the departing user's public key from **`authorized_keys`**, bastions, Git hosts, or SSH CA policies per architecture.
- Invalidate SSH certificates/sessions as needed; reclaim laptops/devices holding private keys.
- If multiple people shared an SSH private key, **replace the shared key pair** and eliminate shared usage.
- Audit automation using personal private keys; migrate to **service identities** with clear owners and rotation.

### 15.2. API/PAT and Service Credentials

- Revoke personal PATs/API tokens.
- Locate scripts/bots running on the departing person's tokens.
- Provision new credentials via a service account/workload identity **independent of that person**.
- Update consumers and confirm no hidden jobs rely on old tokens.
- Never paste old tokens into tickets for "handover."

### 15.3. mTLS/Client Certificates

If a client certificate's private key resides on an employee's device:

- Determine whether the certificate represents a **user identity or a service identity**.
- Revoke/rotate the certificate/key pair accordingly and update trust anchors if needed.
- Verify the revoked cert is rejected after cache/OCSP/CRL policy intervals.
- Do not rotate all TLS server keys if risk is confined to a client credential with no wider exposure.

### 15.4. Devices, Browser Sessions, and Local Vaults

Reclaim laptops, phones, FIDO tokens, local vault sessions, VPN access, and SSH agent credentials per policy. A **remote wipe command** lowers risk yet is not absolute proof that every copied secret vanished.

## 16. HSM Custodians, Recovery Shares, and Break-Glass Access

Some organizations store keys in HSMs or use **threshold recovery/unsealing**. When a custodian departs, assess their ability to participate in key recovery or control.

### 16.1. Scenarios to Evaluate

| Scenario | Risk | Action |
|---|---|---|
| Holds HSM operator login only | Can execute operations under old rights | Revoke identity/policy, audit |
| Holds operator smartcard/token | Physical credential may remain | Reclaim, replace/revoke credential, test denial |
| Holds unrevoked recovery share | Can participate in quorum unexpectedly | Replace share/custodian or reconstitute per policy |
| Sole approver | Breaks SoD / availability | Appoint replacement, maker-checker |
| Holds copy of raw KEK/backup material | Can unwrap offline | Incident rotation and DEK exposure assessment |
| Can edit audits/configs | Can conceal misuse | Revoke admin rights, protect evidence |

### 16.2. Re-Sharing Does Not Mean Rekeying Everything

In a **threshold scheme**, shares/custodians can often be rotated via the scheme's mechanism without rotating every DEK across the enterprise. However, if **enough shares to meet the threshold** may be exposed, evaluate **master secret compromise** and rotate/reconstitute per the scheme's properties.

### 16.3. Proper Break-Glass Access

If a departing person held emergency access, the organization must:

- Keep at least one **valid recovery path** after revocation.
- Use **JIT emergency roles** with TTLs, approvals, and audits.
- Never share "one common emergency password" everyone knows.
- Run controlled recovery drills rather than discovering missing custodians during an outage.

## 17. Managing Inventory for Rotation Decisions

A key registry should support querying **key/material ↔ person/role ↔ principal ↔ consumers ↔ data**.

| Attribute | Example | Use During Leaver/Mover |
|---|---|---|
| `keyId`/`materialVersion` | `orders-dek-v12` | Identifies exact material |
| `keyType`/`algorithm`/`usage` | AES-GCM DEK; HMAC-SHA256; ECDSA Sign | Selects corresponding rotation method |
| `owner`/`custodian` | `team-payments` / `role-key-admin` | Identifies decision-makers and executors |
| `exportability`/`provenance` | HSM non-exportable; imported; generated | Assesses material copy risk |
| `recipient principals` | `svc-orders-prod`, `contractor-role` | Identifies who ever held access |
| `IAM grants`/`policy revision` | `grant-219`, `policy-v4` | Revoke and read back exact changes |
| `data dependencies` | `invoices-2024..2026`, backups | Weighs re-encrypt/rewrap and destruction |
| `cryptoperiod` | `originator-use-end`, `recipient-use-end` | Determines when to stop new Encrypt/Sign |
| `rotation history` | `priorKeyId`, `cutoverTime` | Traces old keys and rollback handling |
| `audit refs` | KMS event IDs, approval IDs | Proves actions occurred |
| `status` | `active`/`retired`/`revoked`/`pending-destroy`/`destroyed` | Distinguishes logical lifecycle from provider state |

### 17.1. What If You Do Not Know Which Secrets They Saw?

**Lacking an inventory** does not mean risk is zero. Inspect source code, CI, secret manager access histories, key export logs, endpoint configurations, and runbooks. Record **missing or unenabled evidence sources** before accepting risk.

### 17.2. Never Store Plaintext Secrets in the Inventory

The inventory needs only **references, metadata, and permissions**—never raw KEKs, DEKs, or private keys. A central table holding all plaintext secrets becomes a single point of compromise.

## 18. Auditing and Evidence for Closing Offboarding

Illustrative audit event for technical revocation and rotation:

~~~json
{
  "changeId": "jml-event-2087",
  "eventType": "LEAVER",
  "identityRef": "employee-archived-42",
  "effectiveAt": "2026-11-28T02:00:00Z",
  "action": "REVOKE_KMS_GRANT",
  "keyRef": "kms/prod/orders-kek",
  "grantRef": "grant-219",
  "executedBy": "iam-automation-prod",
  "result": "SUCCESS",
  "verifiedAt": "2026-11-28T02:02:00Z",
  "evidenceRef": "audit-event-4491"
}
~~~

**Never place passwords, plaintext keys, bearer tokens, or full PII into audit logs.** Identity references may require pseudonymization and access controls per privacy policy.

### 18.1. Evidence to Collect

- HR/manager event and approved effective timestamp.
- IdP disable / session revocation results.
- IAM/KMS grants and **effective permissions readback**.
- Secret manager/CI/SSH/API token revocation status.
- Key inventory & impact matrix for material requiring rotation.
- Evidence of **new material generation, distribution, and consumer cutover**.
- Negative tests proving the old principal no longer has access.
- If DEKs changed: re-encryption coverage and restore tests.
- If signing keys changed: trust propagation / JWKS / certificate status.
- For outstanding exceptions: owner, deadline, and risk acceptance.

### 18.2. Do Not Treat HTTP 200 or Ticket DONE as Final Verification

A successful API call may only mean the request **was accepted**, not that all regions/consumers updated, grants took effect, or the old key stopped being accepted.

### 18.3. Protect Audits from the Revoked Person

If the employee held privileges to **delete logs, edit KMS policies, or alter CI evidence**, revoke and isolate those rights while preserving independent evidence. Never conclude "no misuse" if auditing was not fully enabled.

## 19. Data Recovery, Backups, and Crypto-Shredding on Personnel Changes

A major impact of rotation is preserving the ability to **continue Decrypting/Verifying historical data**.

### 19.1. Backups Need Both Ciphertexts and Key Access

Ciphertext / encrypted-DEK backups can be restored only when retaining:

- Nonce, authentication tag, AAD/context schema, and format version.
- Encrypted DEK and the **exact KEK material/key reference**.
- Valid KMS/HSM recovery paths, permissions, and DR roles.
- Readers compatible with historical algorithms/versions.

**Destroying a KEK because an operator left while archives still hold DEKs wrapped solely by that KEK can permanently lose data.**

### 19.2. Retire vs. Destroy

**Retire** can block new Encrypt/Sign while keeping historical Decrypt/Verify per policy. **Destroy** removes material once dependencies are gone. A Leaver event is not an automatic reason to destroy every key an employee once administered.

### 19.3. Crypto-Shredding and Assurance Limits

If the goal is rendering data unreadable by destroying a key, you must know all copies/recovery paths and the **key's scope**. Never destroy a multi-tenant shared KEK just to erase one employee's data. Moreover, **deleting a key in KMS cannot erase raw key copies that person already carried away**.

### 19.4. DR When a Key Custodian Leaves

Another operational risk is **only one person knowing how to recover HSM/quorum state**. Offboarding must hand over procedural knowledge, recovery roles, and sufficient evidence for restore drills—without **copying raw master keys into wikis or tickets** for handover.

## 20. Java 17: Planning Tool for Evaluating Rotation on Personnel Changes

Offboarding automation should **classify and generate verification tasks**, rather than blindly calling `DeleteKey` or `Reencrypt` across all data on an HR event. The Java 17 example below takes **JML event type, secret kind, and material exposure possibility** to produce review actions for authorized human verification.

**This is a policy-planning demo**, not a KMS/IdP implementation. It **makes no cloud API calls, revokes no real accounts, and rotates no real keys**. Production requires authoritative permission sources, human approvals for risky operations, idempotency, security evidence, and provider status checks.

~~~java
import java.util.EnumSet;
import java.util.Objects;
import java.util.Set;

public final class PersonnelRotationPlanner {
    public enum ChangeType {
        JOINER, MOVER, LEAVER, SECURITY_INCIDENT
    }

    public enum KeyKind {
        API_CREDENTIAL,
        SHARED_HMAC_OR_PSK,
        DATA_ENCRYPTION_KEY,
        KEY_ENCRYPTION_KEY,
        PRIVATE_SIGNING_KEY,
        NON_EXPORTABLE_KMS_KEY,
        RECOVERY_SHARE
    }

    public enum ReviewAction {
        APPROVE_LEAST_PRIVILEGE,
        REVOKE_OLD_ACCESS,
        REVOKE_ACTIVE_SESSIONS,
        REVIEW_EFFECTIVE_IAM,
        REVIEW_KMS_AND_SECRET_AUDIT,
        PRESERVE_EVIDENCE,
        ASSESS_MATERIAL_EXPOSURE,
        ROTATE_API_CREDENTIAL,
        ROTATE_SHARED_SECRET,
        ASSESS_NEW_DEK_AND_REENCRYPT,
        ASSESS_NEW_KEK_AND_REWRAP,
        ASSESS_SIGNING_KEY_AND_TRUST,
        ASSESS_RECOVERY_SHARE_RECONSTITUTION,
        VERIFY_CONSUMER_CUTOVER,
        VERIFY_BACKUP_RESTORE
    }

    public record PersonnelEvent(
        String changeId,
        ChangeType type,
        boolean suspectedCompromise
    ) {}

    public record KeyObservation(
        KeyKind kind,
        boolean plaintextMaterialAccessPossible,
        boolean materialCopySuspected,
        boolean keyWasNonExportable
    ) {}

    public record ReviewPlan(
        String changeId,
        Set<ReviewAction> requestedReviews,
        boolean requiresSecurityApproval
    ) {}

    public static ReviewPlan plan(
            PersonnelEvent event,
            KeyObservation observation) {
        Objects.requireNonNull(event);
        Objects.requireNonNull(event.changeId());
        Objects.requireNonNull(event.type());
        Objects.requireNonNull(observation);
        Objects.requireNonNull(observation.kind());

        if (event.changeId().isBlank()) {
            throw new IllegalArgumentException(
                "Missing change ID");
        }

        EnumSet<ReviewAction> actions =
            EnumSet.of(
                ReviewAction.REVIEW_EFFECTIVE_IAM,
                ReviewAction.REVIEW_KMS_AND_SECRET_AUDIT);

        if (event.type() == ChangeType.JOINER) {
            actions.add(ReviewAction.APPROVE_LEAST_PRIVILEGE);
            return new ReviewPlan(
                event.changeId(), Set.copyOf(actions), false);
        }

        // Mover/Leaver/Incident: must verify privilege revocation.
        actions.add(ReviewAction.REVOKE_OLD_ACCESS);
        actions.add(ReviewAction.REVOKE_ACTIVE_SESSIONS);
        actions.add(ReviewAction.ASSESS_MATERIAL_EXPOSURE);

        if (event.suspectedCompromise()) {
            actions.add(ReviewAction.PRESERVE_EVIDENCE);
        }

        boolean materialRisk =
            observation.plaintextMaterialAccessPossible()
            || observation.materialCopySuspected();

        if (materialRisk) {
            switch (observation.kind()) {
                case API_CREDENTIAL ->
                    actions.add(
                        ReviewAction.ROTATE_API_CREDENTIAL);
                case SHARED_HMAC_OR_PSK ->
                    actions.add(
                        ReviewAction.ROTATE_SHARED_SECRET);
                case DATA_ENCRYPTION_KEY -> {
                    actions.add(
                        ReviewAction.ASSESS_NEW_DEK_AND_REENCRYPT);
                    actions.add(
                        ReviewAction.VERIFY_BACKUP_RESTORE);
                }
                case KEY_ENCRYPTION_KEY -> {
                    actions.add(
                        ReviewAction.ASSESS_NEW_KEK_AND_REWRAP);
                    actions.add(
                        ReviewAction.VERIFY_BACKUP_RESTORE);
                }
                case PRIVATE_SIGNING_KEY ->
                    actions.add(
                        ReviewAction.ASSESS_SIGNING_KEY_AND_TRUST);
                case RECOVERY_SHARE ->
                    actions.add(
                        ReviewAction
                            .ASSESS_RECOVERY_SHARE_RECONSTITUTION);
                case NON_EXPORTABLE_KMS_KEY -> {
                    // "Non-exportable" must be verified at the provider,
                    // not inferred solely from a record label.
                    actions.add(
                        ReviewAction.REVIEW_KMS_AND_SECRET_AUDIT);
                }
            }
            actions.add(ReviewAction.VERIFY_CONSUMER_CUTOVER);
        }

        if (event.suspectedCompromise()
                && observation.kind()
                    == KeyKind.PRIVATE_SIGNING_KEY) {
            actions.add(
                ReviewAction.ASSESS_SIGNING_KEY_AND_TRUST);
        }

        // Even if material is non-exportable, still inspect
        // API abuse, grants, and plaintext outputs.
        if (observation.keyWasNonExportable()) {
            actions.add(
                ReviewAction.REVIEW_KMS_AND_SECRET_AUDIT);
        }

        boolean approvalRequired =
            materialRisk || event.suspectedCompromise();

        return new ReviewPlan(
            event.changeId(),
            Set.copyOf(actions),
            approvalRequired);
    }

    public static void main(String[] args) {
        var event = new PersonnelEvent(
            "jml-2087", ChangeType.LEAVER, false);
        var exposure = new KeyObservation(
            KeyKind.SHARED_HMAC_OR_PSK,
            true,
            false,
            false);

        ReviewPlan review = plan(event, exposure);
        System.out.println(review.changeId());
        System.out.println(review.requestedReviews());
        // Never print raw secrets or IAM credentials.
    }
}
~~~

### 20.1. What the Example Teaches

- **JOINER** focuses on approving least privilege, not blindly rotating keys.
- **MOVER/LEAVER** always triggers permission and session reviews.
- When **plaintext HMAC/PSK could be known**, evaluate **material rotation**, not merely IAM revocation.
- When a **DEK risks exposure**, include **re-encryption assessment** in the plan.
- When a **KEK risks exposure**, include **rewrapping alongside DEK assessment**.
- When a **signing private key risks exposure**, evaluate **public trust and historical signatures**.
- When a **recovery share** holder departs, review quorum/custody.
- **KMS non-exportable** is no excuse to skip reviewing Sign/Decrypt misuse or decrypted data.

### 20.2. Limitations Not to Overlook

This code **neither concludes safety nor executes key rotation**. Real systems need:

1. Verifying observations from **KMS/IdP/secret manager/endpoints**.
2. Separating **plaintext key exposure** from **having permission to invoke Decrypt APIs**.
3. Defining **key scope** and all relevant consumers/datasets.
4. Adding **maker-checker/approval** workflows scaled to risk tier.
5. Durable event logs, idempotency keys, retries, and reconciliation.
6. Execution via provider SDKs with least-privilege IAM and zero hardcoded keys.
7. Collecting readback, negative tests, restore tests, and evidence.
8. Ability to **halt/cancel an unsafe plan before execution**.

In particular, **a review action is not an automatic mandate to replace material**; the final choice depends on policy, threat model, and evidence.

### 20.3. Why Never Call `DeleteKey` Inside an HR Event Listener?

Listening to an event and immediately invoking **KMS `ScheduleDeleteKey`** can destroy DEKs, backups, or retained data, even from an accidental HR event. Irreversible operations must pass **dependency checks, approvals, and provider confirmations**; listeners should only kick off observable, haltable workflows.

## 21. Designing an Execution Workflow with Consistent State

A production system must cleanly separate **request accepted**, **access revoked**, **material rotated**, **consumers cut over**, **old material retired**, **backups restored**, and **closure verified**.

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED: HR event received
    RECEIVED --> IDENTITIES_VERIFIED: Resolve principals
    IDENTITIES_VERIFIED --> ACCESS_REVOKING: Execute revocation
    ACCESS_REVOKING --> ACCESS_VERIFIED: Readback + negative tests
    ACCESS_VERIFIED --> EXPOSURE_ASSESSED: Inventory + evidence
    EXPOSURE_ASSESSED --> ROTATION_PLANNED: Material risk / policy trigger
    EXPOSURE_ASSESSED --> CLOSED: No rotation required + approval
    ROTATION_PLANNED --> MATERIAL_GENERATED: KMS/HSM create version
    MATERIAL_GENERATED --> CONSUMERS_UPDATING: Distribute credentials
    CONSUMERS_UPDATING --> CUTOVER_VERIFIED: Producers/readers validated
    CUTOVER_VERIFIED --> DEPENDENCIES_CLEARED: Restore + archive checks
    DEPENDENCIES_CLEARED --> CLOSED: Retirement/revocation completed
    CLOSED --> [*]
~~~

### 21.1. Idempotency and Event Duplication

HR webhooks/queues can redeliver an event. If each delivery spawns a new key or revokes rights out of order, churn and downtime result.

- Use a stable **`changeId`/`eventId`**.
- Persist workflow state and provider results.
- On redelivery, reconcile before re-running steps.
- Never treat a KMS API timeout as "not executed"; perform **readback/reconciliation**.
- Never lose recoverability because a workflow ran twice.

### 21.2. Ordering Revocation vs. Rotation

When compromise is suspected, **access containment** usually comes first; yet if a secret was copied, **new material** and consumer cutover must be prepared concurrently. Exact ordering accounts for:

- Urgency and likelihood the attacker continues using credentials.
- Which systems break when the old secret stops working.
- Which data must be decrypted for migration.
- Whether a **parallel verified path** with the new key can stand up first.
- Who approves keeping the old key for any short window.
- Whether **dual-verify** is permissible during compatibility (never by default for compromised keys).

### 21.3. Separation of Duties in Automated Workflows

A service handling HR events **should not hold combined KMS `CreateGrant`, `Decrypt`, `Delete`, and audit-log modification rights**. Split into:

- HR event validator.
- Access revocation executor.
- Risk assessor + key owner.
- Rotation approver.
- Restricted key rotation worker.
- Independent verification/audit worker.

Grant each service **only the exact operations and resource scopes** it needs.

## 22. Case Study A: Contractor Knew Shared HMAC Webhook Secret

An integration team receives partner webhooks. The shared HMAC secret sits in a secret manager where every engineer on the team previously had raw read permission. A contractor finishes their contract at month-end.

### 22.1. Why Deleting the Account Alone Is Insufficient

That person could have saved a copy of the HMAC secret. The secret can be used **outside the secret manager** to generate valid MACs. Account revocation cannot erase copies already downloaded.

### 22.2. Remediation Plan

~~~mermaid
sequenceDiagram
    participant H as HR / Owner
    participant V as Secret manager
    participant P as Webhook sender
    participant R as Webhook verifier
    participant A as Audit
    H->>V: Revoke contractor access + active sessions
    H->>V: Create new HMAC secret v2
    V-->>P: Provision v2 via IAM/TLS
    V-->>R: Provision v2 via IAM/TLS
    P->>R: New webhook signed with v2
    R-->>A: Verify + record version usage
    H->>R: End old-key acceptance v1
    R-->>A: Denied requests under v1
~~~

1. Revoke the contractor's account, roles, sessions, and secret manager read access.
2. Generate a **new HMAC secret** and pick version/cryptoperiod.
3. Provision to **all producers/consumers** under least privilege.
4. Switch senders to v2 and confirm webhook verifier v2 succeeds.
5. Stop accepting v1 after an interval aligned with policy and risk level.
6. Search for copies of v1 in **CI logs, code, wikis, backups, DLQs**.
7. Audit old secret usage and investigate suspected forged requests.

### 22.3. Compatibility Risk

If the verifier temporarily accepts both v1 and v2, the contractor can keep forging MACs using v1. With evidence of misuse or high suspicion, **do not keep a long compatibility window** just to spare a legacy service from disruption.

### 22.4. Long-Term Design

- Never let all developers read production HMAC secrets.
- Separate secrets by partner/application/environment.
- Use explicit key IDs/versions, expirations, and anti-replay on messages.
- Assign an owner and maintain tested automated rotation.
- Never paste raw secrets into email/chat/tickets for handover.

## 23. Case Study B: KMS Administrator Transfers Teams

A KMS administrator moves from production to a QA team. The payment system's KEK lives in cloud KMS, configured **non-exportable**, wrapping encrypted DEKs for numerous invoices.

### 23.1. Common Mistake

The project team proposes **re-encrypting the entire invoice store immediately** because that person was a KeyAdmin. That may be unnecessary if:

- KMS safely guards key material and blocks export.
- The person held policy/admin rights only, never Decrypt/Unwrap.
- There are no signs of grant/credential compromise or misconfigured policies.
- Rights were protected by SoD and trustworthy audits.

**Never skip rotation checks based only on the label "non-exportable"**: verify effective permissions, grant/policy change logs, and KMS operations.

### 23.2. Proper Assessment Workflow

1. Revoke old **`KeyAdmin`, `ChangeKeyPolicy`, `CreateGrant`, `AssumeRole`** rights.
2. Revoke production-related sessions/credentials for that person.
3. Check whether they could **grant themselves Decrypt/Unwrap** via indirect privileges previously.
4. Inspect policy changes, grants, and KMS Decrypt/Sign/Unwrap events.
5. Look for evidence of **plaintext DEK exposure** via KMS-authorized apps.
6. Reassign owner/approver roles, preserving SoD and recovery paths.
7. Decide based on exposure: possibly **IAM revoke + audit** alone, or KEK rotate/rewrap if policy or material risk requires.
8. If DEKs/plaintext data leaked, evaluate **re-encryption** and data incident handling.

### 23.3. If Policy Dictates Rotating the KEK

- Create KEK v2.
- Move **new DEK** wrapping to KEK v2.
- Rewrap old DEKs needing migration, recording exact key references/material versions.
- Test decryption and backup restores.
- Retire KEK v1 per dependency/recipient-use period.
- Never reset AES-GCM nonce state on retained DEKs.

**Lesson:** Rotation on personnel changes must follow **actual permissions and material-possession risk**, not job titles alone.

## 24. Case Study C: Employee Holding Private Signing Key Leaves

A system signs JWTs using a private key stored in a file on a server managed by one engineer. The engineer leaves the company while many services verify tokens using the corresponding public key.

### 24.1. Threat Model

- The engineer may have kept a copy of the private key.
- An attacker holding the private key can create **valid signatures off-server**.
- Disabling the employee in IAM does not block external use of the private key.
- Changing **`kid` in config** without changing private key bytes does not reduce risk.
- Verifiers may cache JWKS or accept the old key until token TTL expires.
- Old tokens and historical signatures have distinct retention/trust semantics.

### 24.2. Controlled Key-Replacement Plan

1. Revoke the engineer's account, sessions, CI/deployment rights, and SSH server access.
2. Generate a **new key pair** in KMS/HSM or an appropriate security boundary.
3. Update the signing service to use the new private key and new `kid`.
4. Distribute the public verification key through the **trusted issuer/JWKS**.
5. Verify verifier algorithm/issuer/audience/trust policies.
6. Handle old-key trust and valid JWTs per severity (expiry, revocation, caches).
7. If the old key is compromised, halt new token issuance and assess forged historical tokens.
8. Retain historical evidence/certificates if policy requires historical verification.
9. Monitor old-`kid` usage and lagging verifiers.

### 24.3. Must All Old Tokens Be Rejected Immediately?

Depends on **compromise severity, token lifetime, key scope, and service availability requirements**. If an attacker can use the private key to forge tokens, continuing to trust the old key carries severe risk and must follow incident policy. For a planned change with no material exposure, a bounded overlap window with clear scope and deadline may be approved.

**Lesson:** Digital signatures require managing **both private material and verifier trust**, not just changing signer permissions.

## 25. Case Study D: Recovery Share Holder Departs

An organization uses multi-person quorum for HSM backup/recovery. A custodian leaves while still holding one recovery share.

### 25.1. Dangerous Mistakes

- Revoking only the IAM account while ignoring the physical smartcard/share.
- Taking a photo of the share and sending it to the replacement via ticket.
- Creating a shared plaintext master secret to avoid quorum complexity.
- Immediately destroying the HSM key to "invalidate old shares," losing historical data.
- Removing one custodian without appointing a replacement, **dropping below the recovery threshold**.

### 25.2. Proper Governance

1. Inventory related **HSM operator cards, shares, tokens, and recovery quorum**.
2. Reclaim physical credentials and revoke software privileges of the departing holder.
3. Appoint a trained, approved replacement.
4. Per scheme properties, **re-share/reconstitute** or rotate secrets if share exposure warrants it.
5. Rehearse recovery under supervision without putting raw master keys in chat/wikis.
6. Keep key owner/approver/auditor separated and preserve logs.
7. Retain DEKs/KEKs needed for backups per retention; destroy only when dependencies clear.

**Lesson:** For key custody and HSMs, rotation on personnel change also means **governing recovery authority holders**, not just data encryption keys.

## 26. Priorities, Timelines, and Cutover Planning

No single **key-rotation SLA** fits all personnel roles, data classes, and key types. Organizations must set deadlines based on **threat model, data classification, compromise level, contractual/legal requirements, and automation capability**.

### 26.1. Illustrative Priority Tiers

| Risk Tier | Indicator | Response |
|---|---|---|
| **Critical** | Confirmed leak of private signing key/KEK/DEK or active insider misuse | Immediate containment per incident policy; generate replacement and cut over per scope |
| **High** | Departing person knew shared production HMAC/PSK and may retain a copy | Revoke access; rotate secret and stop accepting old version by approved deadline |
| **Medium** | Former Decrypt/KeyAdmin role changes duties with unclear exposure | Revoke privileges, forensic/audit review, decide material rotation per findings |
| **Low** | Read-only public metadata/audit access only, no key access | Update role/owner, readback, and close evidence |

This is an **illustrative classification**, not a global rule; an event involving sensitive data or regulatory impact may escalate priority even if exposure likelihood is low.

### 26.2. Why a Cutover Plan Is Essential

Issuing a new secret before transitioning consumers can cause:

- Mass token/MAC verification failures.
- Services losing KMS Decrypt/Sign capability.
- Old producers continuing to emit data under the old key.
- New DEK versions saved with mismatched wrapped DEKs.
- Backup restore failures if old KEKs were deleted.
- Verifiers with stale JWKS/certificate caches rejecting new signatures.

Therefore verify **end-to-end**, not just that a KMS `RotateKey` call succeeded.

### 26.3. Rollback and Its Limits

When rotating credentials due to a **secret leak**, "rolling back" to the compromised old secret reopens the vulnerability. Rollback plans must prioritize **restoring service using the valid new version**—e.g., fixing consumer configs/grants/metadata—rather than reviving compromised material.

In planned rotations with no compromise, a bounded transition window may be approved if key policy allows, accompanied by **old-key usage monitoring** and an absolute cutoff date.

## 27. JML and Personnel-Rotation Test Matrix

| Scenario | Expected Outcome |
|---|---|
| New hire assigned `KeyAdmin` without approval | Policy denies |
| Mover from production to QA | Production roles/grants removed; new rights limited to QA |
| Leaver SSO disabled | Related sessions/tokens revoked per policy |
| Leaver retains active `AssumeRole` session | Actual check detects and blocks remaining privilege path |
| User lacks `Decrypt` yet holds `CreateGrant`/`ChangeKeyPolicy` | Effective-permissions review detects self-escalation path |
| Departing person has SSH key on bastion | Public key/cert removed from trust and login test denied |
| Leaver has Git PAT in CI pipeline | PAT rotated/revoked; pipeline migrated to service account |
| Employee only viewed KMS audit dashboard | No mandatory raw KEK rotation solely for knowing key ID |
| User held Decrypt with non-exportable KEK | IAM revoked and audit reviewed; material action per exposure |
| Person knew production HMAC | New material generated, consumers cut over, old acceptance halted |
| Webhook consumer has not received HMAC v2 | Workflow does not report cutover complete |
| HMAC v1 compromised yet verifier accepts v1 indefinitely | Negative test fails; policy must block |
| Leaver holds one recovery share | Custody/quorum reviewed; re-share/reconstitute per scheme |
| Revoking an HSM custodian drops quorum below threshold | Recovery availability test detects gap |
| Private signing key may have been exported | Rotation/trust/JWKS/verifier updates executed per incident |
| Only `kid` changed while reusing private key bytes | Review rejects as invalid key rotation |
| Token signed with compromised old key still accepted | Verifier risk policy detects/denies per plan |
| Rotate KEK-v1 to KEK-v2 | Wrapped DEK/keyRef updated; DEK/ciphertext may stay if appropriate |
| KEK rotated and DEK nonce counter reset | Test detects wrong key identity handling |
| Plaintext DEK exposed yet only rewrapped | Review requires evaluating DEK replacement / re-encryption |
| Successful DEK rotation | Payload nonce/tag/ciphertext and encrypted DEK consistent |
| KMS outage during rotation | Never falls back to raw KEK in chat/config |
| Rotation worker holds overly broad `DeleteKey` | Least privilege / SoD test denies |
| HR event delivered twice | Idempotent; no unintended duplicate material changes |
| KMS API times out after succeeding | Readback/reconciler determines true state |
| Consumer offline during cutover | Tracks version/epoch; never declares early completion |
| Old service keeps Signing past leaver effective time | Alerted and blocked per policy |
| Snapshot holds encrypted DEK wrapped only by KEK-v1 | Destruction guard blocks deleting v1 |
| Destroying KEK without restore test | Workflow denies until dependency clearance |
| Admin tries to self-approve exporting recovery key | Maker-checker policy denies |
| Audit sink altered/deleted by departing user | Independent audit control detects or blocks |
| JML event missing identity aliases | Workflow never silently skips surviving accounts |
| Leaver account disabled yet token still works | Negative test catches propagation gap |
| Cryptoperiod deadline hits despite no JML event | Scheduled rotation still runs |
| Incident re-encrypted yet data leaked earlier | Residual risk reported; never claims past data is secret again |
| Key inventory lacks owner or dataset dependencies | Never auto-destroy; opens remediation ticket |
| Rotation audit record | Contains actor, approver, key refs/versions, outcomes; zero raw key material |

### 27.1. Negative Tests Matter More Than "Ticket DONE"

Verify the **former holder can no longer perform prohibited actions**:

- KMS `Decrypt`/`Sign`/`Wrap`/`Unwrap` calls via the old principal.
- Role assumption or `CreateGrant` through indirect privilege paths.
- Previously issued SSH/VPN/API tokens.
- Secret manager read/export.
- Old-key Sign/Verify acceptance per policy.
- Out-of-scope data/tenant access after a Mover event.

Never run destructive tests or read real production data with real credentials outside authorized test environments. Execute only policy-compliant checks without exposing secrets in test output.

### 27.2. Tests Cannot "Prove a Negative"

Audits with coverage gaps can miss an export or read. Where evidence is incomplete, **document uncertainty** and adjust plans to risk. Never treat the absence of a leak log as certainty that a secret was never copied.

## 28. Common Pitfalls

| Mistake | Why Risky | Alternative |
|---|---|---|
| Re-encrypting the entire database on every Leaver | Ignores permission type and exposure; causes downtime | Exposure-based scope/approval |
| Disabling IdP only, skipping sessions/tokens/grants | Old access may remain valid | Revoke sessions/credentials; read back effective IAM |
| Departing person knew HMAC secret, only revoking account | They may keep the raw secret | Rotate shared secret and block v1 |
| Renaming key alias and calling it rotated | Material did not change | Generate genuinely new material version |
| Treating KMS KEK auto-rotate as rotating all DEKs | DEK bytes may stay identical | Distinguish KEK rewrap from DEK re-encryption |
| Rewrapping an exposed DEK | Attacker still holds plaintext DEK | Replace DEK and evaluate re-encryption |
| Assuming non-exportable means unabusable | KMS can still serve as Sign/Decrypt oracle | IAM/SoD/audit/business authorization |
| Checking only role names, missing `CreateGrant`/`AssumeRole` | Allows self-escalation | Effective permissions and role graph |
| Leaving CI PAT unrotated after leaver | Token keeps running automation | Migrate to workload identity; revoke credential |
| Emailing/chatting shared secret to replacement | Creates uncontrolled copy | Provision via KMS/secret manager |
| Revoking role but leaving HSM recovery share | Former custodian still holds recovery factor | Re-share/custody update/quorum checks |
| Deleting master key when key custodian leaves | Loses dependent data | Dependency graph, restore test, then destroy |
| Rotating private signing key without updating verifiers | New signatures fail or compromised key stays trusted | JWKS/cert/trust rollout and audit |
| Changing `kid` while keeping private key bytes | Key is no less exposed | Generate new key pair from trusted source |
| Letting verifier trust keys specified by tokens | Attacker can supply rogue key | Trusted issuer/JWKS and allowlist |
| Forgetting offline consumers during rotation | Old secret stays in use | Inventory, cutover evidence, and expiry |
| Allowing indefinite dual-verify after compromise | Old key can still forge | Time-bounded; block per severity |
| Ignoring snapshots/backups in migration | Restores fail under new key | Backup/DR dependency testing |
| Creating raw KEK backup "in case custodians leave" | New copy expands leak surface | Policy-compliant HSM recovery/quorum |
| HR event directly invoking `DeleteKey` | Erroneous event can delete keys | Approvals/verification/dependency guards |
| Putting plaintext DEKs into audit logs | Creates secret-leak vector | Refs and metadata only |
| Letting KeyAdmin delete KMS audits | Conceals misuse | Independent audit/SoD |
| Skipping scheduled rotation because "we just offboarded" | Key can still exceed cryptoperiod/usage | Manage both triggers independently |
| Skipping negative access tests | Never know if old rights truly stopped | Test denies by role/scope |
| No backup owner/recovery custodian | Hurts business continuity | SoD handover and DR rehearsals |

## 29. Self-Check Questions

**Q1. Does an employee leaving always force replacing every KEK/DEK?**

**Answer:** No. Assess whether they could have known/obtained material or abused privileges. Revoking identity, sessions, IAM grants, and auditing are always vital; material rotation depends on key type, exposure, and policy.

**Q2. What is the key difference between revoking access and rotating key material?**

**Answer:** Revocation blocks system usage via an identity; rotation replaces key/credential bytes to mitigate copies that may exist outside system control.

**Q3. An employee knew an HMAC secret in plaintext before leaving; does disabling SSO suffice?**

**Answer:** Usually no. They may hold a copy, so evaluate rotating the shared secret and stopping verifiers from accepting the old version.

**Q4. Does switching a KMS alias from v1 to v2 create a new key?**

**Answer:** Never assume so. Verify that key material actually changed; an alias may just be a pointer.

**Q5. Why can KEK rotation often use rewrap?**

**Answer:** When DEKs are unexposed, wrapping the same DEKs under the new KEK avoids re-encrypting payloads. Yet upon DEK/KEK compromise, assess exposure and replace DEKs accordingly.

**Q6. If a plaintext DEK leaked, is rewrapping enough?**

**Answer:** No. Old copies of the DEK can still decrypt data; evaluate replacing the DEK and re-encrypting.

**Q7. Does a non-exportable HSM key prevent an employee with `Sign` permission from forging documents?**

**Answer:** Not automatically. An authorized caller can abuse the HSM as a signing oracle if business approvals and key-usage controls are lacking.

**Q8. When a digital signer changes roles, what must happen at verifiers?**

**Answer:** Review `Sign` rights and trust policies; if the private signing key changes or leaked, update public verification trust/JWKS/certificates and evaluate historical signatures/tokens.

**Q9. For a Mover event, is adding the new role sufficient?**

**Answer:** No. Revoke old roles/grants/sessions to prevent privilege accumulation.

**Q10. What risk arises if someone lacks direct `Decrypt` yet holds `CreateGrant`?**

**Answer:** They may grant themselves permissions or open key-API abuse paths. Check effective permissions and self-escalation.

**Q11. Why should a KEK not be destroyed immediately when a key custodian leaves?**

**Answer:** Encrypted DEKs, archives, and backups may depend on that KEK; premature destruction can cause permanent data loss.

**Q12. How should a departing employee holding an HSM recovery share be handled?**

**Answer:** Reclaim physical tokens and revoke rights, review threshold/custody, re-share/reconstitute or rotate per scheme and evidence, and preserve recovery capability.

**Q13. Why is sending a new key over chat for handover inappropriate?**

**Answer:** It creates uncontrolled copies outside access and retention policies. Use KMS/secret manager, authenticated provisioning, or proper HSM key ceremonies.

**Q14. Should an HR event delivered twice cause KMS to generate two new keys?**

**Answer:** Not by design. Workflows must be idempotent by `eventId`/`changeId` and read back state before retrying.

**Q15. Why does a successful KMS API call alone not prove rotation finished?**

**Answer:** Consumers, JWKS verifiers, backups/DR, and old-key acceptance may not have transitioned; run cutover/readback/end-to-end tests.

**Q16. If audits show zero `ExportKey` events, is it certain a secret never leaked?**

**Answer:** No, if provider/export paths/log coverage are incomplete or the secret leaked via CI/logs. Document uncertainty and assess risk.

**Q17. How do cryptoperiods remain relevant after offboarding an employee?**

**Answer:** Keys must still obey originator/recipient-use periods, expiration, algorithm strength, usage limits, and scheduled rotation; JML is only an additional trigger.

**Q18. Does replacing a private signing key automatically make old signatures unverifiable?**

**Answer:** No. Historical signatures may need the matching public key/trust; acceptance or rejection depends on verification/revocation policies and timestamp evidence.

**Q19. Why can re-encrypting data after an incident not revoke already-leaked information?**

**Answer:** The attacker may already hold plaintext or copies of the old key/ciphertext before migration; a new key does not delete their copy.

**Q20. What technical evidence is needed to close a Leaver event?**

**Answer:** Readback of IdP/IAM/KMS/credential revocations, material exposure assessment, consumer cutover if rotated, negative access tests, backup/restore validation, and audit/approval references.

## 30. Implementation Checklist for Rotation on Personnel Changes

Before closing a JML event touching key management:

- **Event:** Identified JOINER/MOVER/LEAVER/INCIDENT, identity aliases, effective time, approver, and severity?
- **Owners:** Proper data owner, key owner, custodian, and security approver assigned?
- **Scope:** Identified which keys/credentials the person had access to or possessed material for?
- **Identity:** IdP, SSO sessions, VPN, SSH, PATs, and workload credentials revoked/scoped?
- **Effective IAM:** Checked role assumptions, `CreateGrant`, `ChangeKeyPolicy`, `PassRole`, and self-escalation paths?
- **Material vs. access:** Distinguished credential replacement and grant revocation from rotating KEK/DEK/signing/HMAC material?
- **Exposure:** Gathered evidence of exportability, plaintext access, secret manager/CI reads, endpoint incidents, and KMS logs?
- **HMAC/PSK:** If the secret could be known, provisioned new version, cut over consumers, and enforced old-acceptance cutoff?
- **Private signing key:** Verified non-exportable status, Sign audits, verifier JWKS/certs/trust, and signing history?
- **KEK:** If rotated, rewrapped encrypted DEKs in scope, recorded `keyRef`/versions, and tested restores?
- **DEK:** If possibly exposed, evaluated DEK replacement/re-encryption and data incident impact?
- **Nonce:** Confirmed KEK rewrap did not reset nonce namespaces of retained DEKs?
- **HSM/recovery:** Replaced custodians, smartcards, shares/quorum while preserving policy-compliant recovery paths?
- **Distribution:** Zero plaintext keys sent via chat, email, plaintext HTTP, logs, or CI artifacts?
- **Cryptoperiod:** Originator-use/recipient-use periods, scheduled rotation, and usage budgets respected?
- **Continuity:** Plan for producer/consumer cutover, retries, idempotency, and KMS timeout recovery?
- **Audit:** Event IDs, approvals, key IDs/versions, and operation outcomes logged without raw secrets?
- **Verification:** Negative tests proving old principal cannot Sign/Decrypt/Export/AssumeRole?
- **Backups:** Encrypted DEKs, key material/versions, retention, and restore tests reviewed?
- **Revocation:** Tokens/certs/grants, caches, and old-key acceptance handled per severity?
- **Destruction:** No key with active dependencies deleted; `PENDING_DELETION` distinguished from verified `DESTROYED`?
- **Residual risk:** Data/secrets potentially copied recorded and handled per incident policy?
- **Closure:** All exceptions have clear owner, deadline, risk acceptance, evidence, and final state?

**Takeaway:** **Rotation on personnel changes** is not "rotate every key whenever someone resigns." It is a **process of assessing and cutting identity-bound privileges, then replacing exactly the credentials and keys at risk of continued use outside system control**. **Revoking IAM, rotating shared secrets, rewrapping KEKs, re-encrypting under new DEKs, and updating signing-key trust** are distinct operations. Only by combining **JML, key inventory, KMS/HSM, IAM, SoD, cryptoperiods, envelope encryption, auditing, backup/DR, verification, and incident response** do staffing changes avoid leaving key-abuse gaps or losing data recoverability.
