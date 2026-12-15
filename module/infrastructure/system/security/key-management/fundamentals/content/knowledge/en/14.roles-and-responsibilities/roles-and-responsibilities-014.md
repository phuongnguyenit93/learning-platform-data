# Revoking access for departing personnel: Secure offboarding in cryptographic key management

An engineer on the payments platform is leaving the organization. Their SSO account is disabled on schedule, yet they previously held **KMS Decrypt** access, administered an **HSM partition**, used a **break-glass account**, read secrets in CI/CD, and once downloaded a **private signing key** used in a legacy system. Is disabling the SSO account enough to protect cryptographic keys?

**No.** Disabling SSO stops new logins through the identity provider, yet **valid unexpired tokens, open sessions, standalone credentials, inherited/indirect grants, copied key material, shared accounts, and systems outside SSO** may remain usable. Any data already copied earlier also cannot be "revoked" merely through IAM updates.

**Revoking access for departing personnel** (*leaver offboarding*) is a controlled workflow to **timely terminate access and resource-usage capabilities**, protect secrets previously within the leaver's reach, **transfer legitimate ownership and operational continuity**, and retain audit evidence. For key management, it must simultaneously address **access permissions**, **exported key material**, **cryptographic API usage**, **policy administration rights**, **recovery procedures**, and the **key lifecycle**.

Within the **Roles and responsibilities** chapter of **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, this topic connects HR workflows with cryptographic systems: AES-GCM, HMAC, RSA/Ed25519, digital signatures, KMS/HSM, envelope encryption, key inventory, authorization, rotation, revocation, and destruction. The goal is not blindly deleting every key the person touched, but **eliminating unauthorized access capability while preserving service security and recoverability**.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **disable identity**, **revoke session/token**, **revoke IAM grant**, **rotate credential/key**, **retire/destroy key**, and **handle exposed copies**.
2. Inventory **direct, inherited, temporary, non-SSO, shared-account, and machine-identity** rights linked to a departing person.
3. Coordinate **HR, line managers, Key owners, Security administrators, IAM operators, KMS/HSM custodians, SOC, and auditors** with RACI, effective timestamps, and evidence.
4. Design workflows covering **pre-departure, cutover time, post-departure, and exception investigation**, including involuntary/sudden departures.
5. Judge when to **rotate API keys, passwords, HMAC secrets, KEKs, DEKs, private signing keys, or HSM recovery shares** instead of merely removing roles.
6. Test real access denial, control **token/cache/propagation**, and keep key lifecycles unbroken.
7. Build an **offboarding policy** model in Java 17 to generate tasks and flag missing approvals/evidence, while recognizing the model's boundaries.

## 2. Scope: which capabilities might a departing person still retain?

From a security standpoint, **access is not just one role visible on an IAM screen**. A leaver may hold multiple *capabilities* across layers.

| Permission / asset group | Examples | What must be verified during offboarding |
|---|---|---|
| **Root identity** | SSO, IdP, directory account, VPN, workstation | Identity disabled, MFA recovery/re-enrollment locked, devices/sessions handled |
| **Cloud/KMS IAM** | KMS Encrypt, Decrypt, Sign, CreateGrant, PutKeyPolicy, DisableKey | Direct/indirect grants, group memberships, role assumptions across all accounts/projects/regions |
| **HSM administration** | Security Officer, Crypto Officer, HSM partition admin | Slot/partition rights, PINs/tokens, quorums, recovery roles, open sessions |
| **Applications/management** | Key inventory, secret vaults, CI/CD, Git, deployment dashboards | Secret view rights, policy/alias edits, pipeline runs, ability to grant others access |
| **Tokens/credentials** | API keys, SSH keys, PATs, OAuth refresh tokens, service tokens | Revoke tokens, rotate shared secrets, strip public SSH key trust, block re-issuance |
| **Exportable key material** | PEM private keys, plaintext DEKs, HMAC keys, KDF roots | Potential external copies; assess material replacement and impact scope |
| **Shared accounts** | Emergency/break-glass, operator accounts, shared automation | Rotate secrets/authenticators, remove from quorum, verify old holder cannot log in |
| **Related machine identities** | User-created bots/service accounts, CI deploy tokens, app registrations | Transfer ownership, assess credentials/certs and grants; never blindly kill live workloads |
| **Backup/recovery** | Recovery keys, HSM shares, escrow, offline vaults, DR docs | Replace recovery rights/material where risky; preserve recoverability |
| **Third parties and offline** | SaaS, Git mirrors, partner portals, exported certs/private keys | Revoke at provider/partner; offline copies cannot be wiped via SSO |

### 2.1. What disabling SSO usually fails to solve

~~~text
Disable SSO account
    |
    +-- May stop new logins through IdP
    |
    +-- Does not automatically revoke all unexpired access tokens/JWTs
    +-- Does not automatically erase issued API keys, PATs, SSH private keys
    +-- Does not automatically terminate independent HSM sessions/credentials
    +-- Does not automatically erase copied DEKs/HMACs/private keys
    +-- Does not automatically update policies in non-federated SaaS/KMS tenants
    +-- Does not automatically transfer ownership of service accounts or prod keys
~~~

Real effects of **disable**, **revoke**, and **logout** depend on **IdP, federation, token semantics, session lifetimes, and provider APIs**. Never claim all access is cut solely because `account.enabled=false`.

### 2.2. Permissions vs. copies of secrets

Someone holding **KMS Decrypt** without KEK export rights can still **abuse the API** to obtain plaintext or DEKs if policies are broad. Revoking grants and credentials stops future API calls; it **does not recall plaintext already read**.

Someone who previously downloaded a **signing private key PEM** can sign offline using that copy long after corporate accounts shut down. When evidence shows key material was copied or is untrusted, evaluate **rotation, trust revocation, DEK replacement, and re-encryption** accordingly; turning off IAM alone does not neutralize copies.

Conversely, **never destroy a production KEK simply because a leaver could view its key ID and metadata**, if they had no path to secrets and usage rights were cleanly revoked. Base decisions on **threat models and evidence**, not indiscriminate key-destruction rules.

## 3. Revocation concepts that must be distinguished

| Action | Surface affected | What cannot be concluded |
|---|---|---|
| **Disable/delete user identity** | Login and identity at IdP/directory per provider | That all sessions/tokens across all systems died instantly |
| **Remove IAM role/group/grant** | Policies evaluated on new requests at enforcement points | That exported secrets, offline creds, or live assumed-role sessions vanished |
| **Revoke refresh token/session** | Ability to continue or refresh sessions per provider | That an already-issued JWT access token is instantly rejected by offline verifiers |
| **Rotate shared credential** | New password/API key/token replaces old value | That the old value fails if receivers still accept it |
| **Disable/Suspend KMS key** | Crypto operations via KMS per policy/product | That exported private keys/DEKs vanished; or that legacy ciphertexts stay readable |
| **Rotate KEK** | Create/switch to new KEK; optionally rewrap DEKs | That an already-exposed DEK became safe again |
| **Rotate DEK** | Replace data-encrypting key; re-encrypt to move old data | That previously captured ciphertexts lost exposure risk |
| **Rotate/revoke signing key** | Replace private key and update public-key trust/JWKS/certs | That historical signatures automatically lost mathematical validity |
| **Destroy key material** | Destroy within provider-defined boundaries | That all copies, backups, caches, and derivation paths vanished |
| **Disable user-owned service account** | Tasks using that account may halt | That it was safe if the bot ran production workloads |

**Principle:** Offboarding prioritizes **revoking the leaver's capabilities**; altering key-material lifecycles is a separate decision driven by **exposure, trustworthiness, and service continuity**.

## 4. Roles and responsibilities in the leaver workflow

Organizations must document **who triggers the HR event, who assesses permissions, who revokes, who approves rotations, and who verifies independently**. One admin account may technically execute several steps, yet must never **self-approve and delete its own audits**.

### 4.1. Reference assignment table

| Role | Responsibilities | Should not do by default |
|---|---|---|
| **HR/People Operations** | Confirms leaver event, effective time, contract type, legal requirements | Grant KMS access or assess crypto exposure alone |
| **Line manager** | Lists projects, hands over assets, nominates new owner, identifies dependent services | Keep staff accounts alive to run bots or keep access post-cutoff |
| **Security administrator** | Assesses blast radius, IAM/KMS/HSM policies, scope, and coordinates revocation | Inherently Decrypt/Sign or self-approve high-risk changes |
| **IAM/IdP operator** | Disables identities, revokes sessions/tokens and directory rights | Conclude all non-IdP credentials are revoked |
| **Key owner** | Determines whether material suffered exposure; approves rotate/re-encrypt per dependencies | Destroy keys impacting data without recovery checks |
| **KMS/HSM custodian/operator** | Revokes grants/partition memberships; handles keys/custodians/quorums per policy | Export raw roots/KEKs/private keys outside control boundaries |
| **Application/service owner** | Transfers machine identity ownership, rotates credentials, tests workloads | Leave leavers owning pipelines/deploy bots |
| **SOC/Incident responder** | Investigates key exposure risks, anomalous sessions, and emergency actions | Use routine leaver tickets to mask a compromise incident |
| **Independent auditor** | Reconciles evidence, exceptions, cutover timestamps, and denial tests | Alter permissions or logs under audit |

### 4.2. Illustrative RACI

**R:** executes; **A:** holds decision accountability; **C:** consulted; **I:** informed. Abbreviations: **HR**, **LM** (line manager), **SA** (Security administrator), **IAM**, **KO** (Key owner), **OP** (KMS/HSM operator), **AU** (Auditor).

| Task | HR | LM | SA | IAM | KO | OP | AU |
|---|---|---|---|---|---|---|---|
| Confirm leaver timing and baseline info | **A/R** | C | I | I | I | I | I |
| Inventory permissions and secret exposure | I | R | **A/R** | R | C | R | I |
| Disable identity, revoke sessions and IAM | I | I | **A** | **R** | C | R | I |
| Revoke HSM custodian/quorum/admin roles | I | I | **A** | C | C | **R** | I |
| Transfer service account and key ownership | I | **A** | C | R | **R** | C | I |
| Decide rotating exposed key material | I | C | **R** | C | **A** | R | I |
| Approve key destruction / crypto-erasure | I | C | **R** | I | **A** | R | C |
| Verify zero lingering access & reconcile evidence | I | C | R | R | C | C | **A/R** |

This matrix is a **reference sample**, not a mandatory standard. High-risk steps like destroying root KEKs or exporting recovery material may require **dual control/two-person approval, Legal/Compliance, or custodian quorums** per policy. Map RACI onto real identities and provider permissions rather than leaving it on paper.

## 5. Classifying departure types and cutover timing

Do not force identical timelines across all departures:

| Case | Processing objective | Notes |
|---|---|---|
| **Planned resignation** | Prepare inventory, transfer ownership, set exact cutover time | Do not cut access prematurely before valid time without cause/approval |
| **Sudden/high-risk termination** | Coordinate HR–Security–IAM to cut access simultaneously at approved mark | Focus on blocking token re-issuance, revoking sessions and standalone creds |
| **Contractor end** | Revoke both internal identities and vendor/partner paths | Check SaaS, VPN, SSH keys, external cloud identities |
| **Department/role transfer** | Revoke old permissions per policy; grant only newly needed ones | Never leave all old permissions active just because they stay in the company |
| **Leave of absence/suspension** | Temporarily disable per policy with defined restoration conditions | Distinguish suspension from permanent offboarding and key destruction |
| **HSM share/quorum holder departs** | Ensure quorums/recovery no longer depend on the leaver | Replace share holders via documented device procedures |

**Revocation timing must follow verified HR events and policy**, rather than guessing from informal emails. Keep legal rules outside algorithms; HR/Legal govern entitlements, records, and execution timing per real context.

### 5.1. An operational timeline

~~~mermaid
flowchart LR
    A["T-: HR confirms leaver + effective time"] --> B["T-: Inventory rights, owners, secret exposure"]
    B --> C["T-: Cutover plan + continuity steps"]
    C --> D["T0: Disable identity and revoke grants/sessions"]
    D --> E["T0+: Rotate shared/compromised creds by risk"]
    E --> F["T0+: Negative tests + audit evidence"]
    F --> G["T+: Reconcile, track exceptions, complete handover"]
~~~

In the diagram, **T0** is the effective timestamp from an approved HR event/decision, not automatically midnight or resignation notice date. For high-risk departures, prep runs discreetly within authorized teams; for routine departures, handover happens collaboratively ahead of T0.

### 5.2. Never rely on a fixed hour count as a global guarantee

Organizations may define **SLAs** or target deadlines per system tier, yet **no single minute figure holds across every provider/session**. Long-TTL tokens, offline verifiers, non-federated HSM partitions, or slow SaaS integrations can extend access past a disable call. SLAs must incorporate:

- **Authenticated, synchronized effective timestamp**.
- **Risk-based priority** (KMS admins, HSM officers, secret exports, signing keys, DEK caches).
- **Data-plane state evidence**, not just command-sent events.
- **Open exceptions** with owners, reasons, deadlines, and mitigations.

Offboarding finishes only once obligations are verified or **exceptions are transparently managed**—never flip a ticket to Done solely because an API returned HTTP 200.

## 6. Step-by-step runbook: from HR notice to verified closure

### 6.1. Prep phase: map permissions and dependencies

Before T0, the Security administrator or identity governance workflow ties the **HR-confirmed person ID** to real **identities and capabilities**:

1. **Identify accounts:** employee/contractor ID, IdP accounts, external identities, privileged accounts, cloud identities, emails, and legacy usernames; match unambiguously to avoid disabling a namesake.
2. **Find direct rights:** IAM bindings, KMS key policies/grants, HSM roles, vault ACLs, secret read/export rights, PKI enrollment, CI/CD roles, Git admins, cloud access.
3. **Find inherited rights:** directory groups, nested groups, federated roles, permission sets, session policies, sudo/PAM, workspaces, project-inherited grants.
4. **Find standalone credentials:** PATs, SSH keys, API tokens, mTLS client certificates, TOTP/recovery codes, hardware tokens, app passwords, partner keys.
5. **Find touched secrets:** roots/KEKs, exported DEKs, HMAC keys, signing private keys, KDF roots, CI secrets, HSM recovery/backup shares; distinguish **permission to use** from **viewing raw material**.
6. **Find machine identities and dependent assets:** service accounts, bots, pipelines, certificate owners, webhooks, HSM custodian roles, projects lacking backup owners.
7. **Assign actions:** each asset gets target system, revocation executor, key owner, target deadline, and verification method.

**Never assume a secret was stolen simply because someone had access.** Examine **exportability, audits, access timestamps, environment, policy, and incident signs**. However, for **shared secrets like shared passwords or recovery codes**, "knowledge" cannot be revoked; evaluate rotating values and blocking old ones.

### 6.2. Plan continuity before cutting access

If one employee is the **sole owner of a KMS key, CI/CD pipeline, or HSM quorum**, cutting their account without handover can break rotation/restoration. Prepare:

- New **Key owner** and **Technical owner** with right permissions and clean SoD checks.
- Catalog of **key IDs/versions, purposes, aliases, environments, tenants, cryptoperiods, and dependent datasets**.
- Migrate automation to **organization-managed machine identities**, removing human accounts from running services.
- **Rollover/rotation** plan if shared credentials or private keys had exposure.
- HSM recovery quorums holding enough independent people without the leaver.
- Plan coordinating **identity revocation** with **credential/key rotation**, avoiding uncontrolled dual-use windows.

Transferring ownership **does not mean copying raw KEKs/private keys to the new person**. With non-exportable KMS/HSM keys, the successor receives **approved administrative authority and accountability**, while key material stays inside its original boundary.

### 6.3. At T0: cut the leaver's access capabilities

~~~mermaid
sequenceDiagram
    participant HR as HR authorized event
    participant Flow as Offboarding orchestrator
    participant IDP as IdP/Session service
    participant IAM as IAM/KMS/HSM
    participant APP as SaaS/Vault/CI/PKI
    participant Audit as Audit store
    HR->>Flow: Leaver(employeeId, effectiveAt, caseId)
    Flow->>Flow: Validate identity + scope + approvals
    Flow->>IDP: Disable sign-in, revoke session/refresh access
    IDP-->>Flow: Provider results + effective time
    Flow->>IAM: Revoke grants, privileged roles, HSM memberships
    IAM-->>Flow: Provider results + remaining sessions
    Flow->>APP: Revoke PAT/SSH/cert, vault, CI, and SaaS access
    APP-->>Flow: Revocation results or exceptions
    Flow->>Audit: Per-system actions, outcome, timestamp, evidence ref
    Flow-->>HR: Status: complete or open exceptions
~~~

**Important:** This diagram shows **operation groups** only. Real APIs may **fail to revoke already-signed access tokens**, fail to kill active HSM sessions immediately, or lack reach into third-party credentials. Log per-system results and mitigations for residual validity windows.

Actual cutover steps:

1. Disable **primary identity** and strip **group/role memberships** across IdP, cloud, and in-scope systems.
2. Revoke **active sessions, refresh tokens, device grants, MFA enrollments, app passwords** per IdP/provider support.
3. Revoke **personal access tokens, API keys, SSH authorized keys, VPN/client certs, cloud access keys** tied to the principal.
4. Cut **KMS/HSM admin rights, grants, policy/alias-editing access, partition/slot access**; inspect both direct and indirect grants.
5. Cut **CI/CD, source repos, secret managers, backup consoles, SIEM, key inventories, and provider portals**, including non-SSO accounts.
6. Remediate **shared accounts/break-glass credentials** known to the person: rotate creds, re-enroll authenticators, deliver to authorized successors, verify old creds fail.
7. Lock or wipe **devices/agents** per policy; handle local creds, SSH agents, downloaded secrets, VPN, and token caches.
8. Transfer ownership of services/bots and certificates; **never blindly disable live production service accounts**.

### 6.4. Post-T0: verify real access denial, not just configuration

For each system/role, capture evidence matching the provider contract:

| Verify | Evidence stronger than a checkbox |
|---|---|
| New logins blocked | IdP sign-in state and controlled test identity / denial result |
| Tokens cannot refresh | Refresh-token revocation result and TTL/introspection behavior |
| Old sessions lose rights | Provider session termination or recorded expiry; state check |
| KMS admin/Decrypt/Sign grants removed | Resource policy/grant listing and safe **negative test** |
| HSM officer/custodian removed | Partition membership, session/token status, quorum review |
| PAT/API key/SSH key rejected | Provider revocation result, resource denial, updated inventory |
| Shared credentials rotated | New credential version issued to valid principals; old invalidated |
| Services uninterrupted | Synthetic tests under new machine identity/owner without leaver creds |
| Complete audit | Event IDs, actor, keyRef, effective time, decision, exception records |

**Never ask the departed employee to log in to test**, nor share production passwords to "check if it still gets in." Rely on **provider-side evidence**, controlled test accounts, session metadata, or IAM/Security-approved verification methods. Ensure verifiers don't inadvertently get secrets or overbroad permissions.

### 6.5. Exceptions and case closure rules

Anything not revocable immediately must log an **exception ID**, system, key/credential ref, owner, risk level, target closure date, **compensating controls**, and monitoring results. For instance, an unexpired self-contained JWT may still pass offline verifiers; rely on TTL, denylists/session versions, justified trust updates, and resource-layer authorization per design.

**Never mark the whole ticket Completed** while **unbounded privileged access** lingers unmitigated. Equally, never destroy keys just to hit a "100% access revoked" metric. Both **user revocation** and **data continuity** must be fulfilled within their proper boundaries.

## 7. Credential types and specific handling

### 7.1. SSO, OAuth/OIDC, JWT, and live sessions

- **SSO/IdP:** disable user, strip groups, revoke sessions per service support. App sessions don't always mirror IdP sessions.
- **OAuth refresh tokens:** many providers support revoking individual tokens or entire families; verify contract and delegated clients.
- **JWT access tokens:** if verifiers check only signatures, audience, issuer, and expiry **offline**, disabling the IdP user may **not** invalidate active JWTs right away. Enforce reasonable TTLs, introspection/session revocation/versioning, resource authorization, or denylists when threat models require it.
- **OIDC/SAML federation:** apps may retain local sessions post-IdP lock; wire logout, session termination, and provisioning/deprovisioning per tech stack.
- **Temporary cloud credentials/assumed roles:** blocking new role assumptions may not kill live sessions; check provider session revocation, explicit denies, and TTLs.

**Never rotate an entire JWT issuer signing private key solely to revoke one departing user's session.** Signing-key rotation is a separate decision reserved for key-material or signing-capability compromise. When rotating signing keys, coordinate **JWKS/certificates, kid, caches, token validity, and issuer trust** to avoid outages or accepting forged tokens.

### 7.2. SSH keys, API keys, PATs, and mTLS certificates

| Type | Where to revoke? | Verification |
|---|---|---|
| **SSH public key** | Authorized keys, Git hosts, bastions, or CA/trust policy | Key rejected across all relevant hosts/providers |
| **SSH private key outside org** | Cannot erase copies by deleting local files | Strip public-key trust/credentials; rotate shared systems if needed |
| **PAT / personal API key** | Issuing provider | Specific token revoked, not just SSO disabled |
| **Shared API key** | Authenticating service | Issue new key to valid consumers then **invalidate old key** |
| **mTLS client certificate** | Cert/identity trust service, gateway, PKI revocation | CRL/OCSP or trust update per system; verify caches/expiry |
| **Service certificate/key** | Workloads and secret managers | Check leaver dependency; transfer owner/rotate if needed |

**Certificate revocation does not erase private keys.** Apps skipping certificate-status checks may keep accepting old certificates. When risk warrants, update trust and gateway/session policies rather than publishing a CRL ignored by verifiers.

### 7.3. Shared accounts and break-glass

Shared admin accounts carry high risk because **removing one member from a list never erases their memory of a shared password**. Process:

1. Inventory every shared credential the leaver could access.
2. Rotate passwords/API keys/recovery codes or authenticators per product mechanism.
3. Revoke old credentials; block access from unauthorized devices.
4. Provision new credentials to remaining authorized staff via vault/PAM and dual control.
5. Verify shared accounts cannot self-grant out-of-policy raw key exports.
6. Audit reason, actor, effective time, and test recovery paths.

For **break-glass credentials**, carefully avoid locking out all recovery before replacement owners/quorums are ready. Yet never keep old credentials out of convenience: plan replacement **ahead of or synchronized with cutover**.

### 7.4. Machine identities: never delete bots just because a leaver created them

A service account **created by** an employee **belongs to the organization** and may run production. Before disabling:

- Map dependent **workloads/certificates/deployments/pipelines**.
- Transfer to verifiable new **owners, approvers, and on-call**.
- Strip human impersonation/delegated grants of the leaver.
- Rotate secrets if the leaver could view or export copies where policy requires.
- Verify no **personal OAuth consents or PATs** power automation.
- Migrate machine identities to platform-managed workload identities/federation and approved secret stores where feasible.
- Test workloads running normally **without the old human account**; prioritize pre-T0 migration without extending the leaver's access.

**Never drop a leaver's unexpired user access token into a pipeline as a "temporary fix,"** extending personal rights and breaking audit ownership.

## 8. Revoking KMS/HSM access: commonly missed paths

### 8.1. KMS key policies, grants, and aliases

One person can hold several independent privileges:

| Privilege | Risk if lingering post-departure |
|---|---|
| **Describe/List keys** | Leaks metadata, tenant/environment layout, or datasets |
| **Encrypt/Decrypt/Wrap/Unwrap** | Uses crypto APIs to access plaintext/DEKs or encrypt improperly |
| **Sign/GenerateMac** | Issues valid signatures/tags without authority |
| **CreateGrant/ManagePolicy** | Self-grants or grants automation permissions, including key usage |
| **Create/Import/Rotate key** | Injects non-compliant key material into operations |
| **Disable/ScheduleDeletion/Destroy** | Causes outages or unrecoverable data loss |
| **Backup/Restore/Export** | Copies material or restores into unauthorized security domains |

Security administrators must inspect **IAM + resource policies + grants + trust policies + cross-account roles + assumed principals + service integrations**. Access might live inside a nested group or temporary grant created for another service account. Stripping only direct roles without checking **created grants** leaves execution paths open.

**Aliases** are naming pointers, not security boundaries. Deleting a leaver's alias does not disable key material, and **repointing an alias** can break historical decryption if apps omit real key IDs/versions.

### 8.2. HSM Security Officer, Crypto Officer, and custodian shares

HSMs may separate **security officers**, **crypto officers**, **partition admins**, **key custodians**, holders of **smart cards/PINs/tokens**, and **quorum/recovery shares**. Exact roles and actions vary by device/provider; never assume every HSM uses identical role names or backup mechanisms.

When a custodian departs:

1. Identify all **slots/partitions** they could touch, HSM clusters/backup HSMs, and open sessions.
2. Revoke or replace **smart cards, MFA devices, HSM tokens, login secrets, and recovery shares** per device procedures.
3. Ensure **quorum still has enough independent holders** to operate or restore without the leaver.
4. Rotate quorum/recovery secrets when mandated by policy and threat model; use **official HSM APIs/protocols**, never manual secret concatenation/slicing.
5. Separate permission to **swap custodians** from permission to **export/destroy key material**.
6. Inspect **secure backups, remote HSMs, DR regions, and DR drills**, not just primary partitions.
7. Log audits and completion evidence without recording key shares, PINs, or private keys.

**Revoking a share holder** does not automatically change HSM-protected key material. Whether to rekey/reshare or rotate keys depends on **backup/quorum mechanics and exposure risk**.

### 8.3. Zero-trust: verify at the data plane

A policy console might report `kms:Decrypt` removed while live tokens or role sessions keep working due to propagation/caching. Verification must confirm **effective time, enforcement point, active sessions, exact key versions, and provider sync**.

Likewise, a **non-exportable KMS KEK** never stops a process holding a cached plaintext DEK from decrypting **offline**. If the leaver controlled such a workload, revoke workload admin/control access and credentials—not merely direct KEK grants.

## 9. Must every key the leaver ever used be rotated?

**No.** "Having used a KMS key" might mean calling **Sign** on a non-exportable private key, never seeing raw private bytes. Conversely, "having secret-read rights" or "receiving raw DEKs" can create un-revocable copies. Classify by **access capability, evidence, risk, and continuity**.

### 9.1. Decision matrix by material and permission

| Asset / situation | Minimum step on departure | When to evaluate rotation/migration? |
|---|---|---|
| **Non-exportable KMS KEK; Describe only** | Revoke IAM/metadata access, check grants | If misconfiguration or out-of-policy Unwrap/Decrypt evidence appears |
| **Non-exportable KEK; holds Unwrap** | Revoke grants, sessions, workload access; audit usage | If data/DEKs may have been collected; per investigation, rotate KEK and handle DEKs |
| **Raw KEK/root secret was shared** | Block old value usage and isolate systems | **Prioritize replacing root/KEK**, rewrap/migrate data, since knowledge cannot be un-known |
| **Plaintext DEK exported or in personal files** | Cut access paths, identify records and key versions | May require **generating new DEKs and re-encrypting** data if old material untrusted |
| **Signing key via non-exportable Sign API only** | Revoke Sign/grants, sessions, inspect audits | If key material unexposed, no automatic rotation; if Sign API abused, assess tokens/signatures and policy |
| **Signing private key PEM ever sent to person** | Cut distribution path and alert key owner | **Prioritize rotate/revoke trust** per risk since offline signing is possible |
| **Shared HMAC key/API secret** | Rotate secret and block old value per plan | If known/shared with leaver, typically replace since secret knowledge persists |
| **KDF root/IKM accessible in raw form** | Revoke secret access; locate all copies | Evaluate replacing root and derived keys; changing HKDF info **does not** fix an exposed root |
| **HSM quorum/recovery share** | Revoke role, replace holder, secure hardware | Reshare/rekey/rotate per provider if old share retains value or risk |
| **Public key/certificate** | Transfer owner/trust inventory if needed | Do not rotate merely because public key is known; rotate only on private key/trust issue |
| **User-owned service account** | Transfer owner, strip human delegation | Rotate creds if possibly known/exported; never blindly kill production bots |

Holding **permission to use** a key does not mean **exporting material**. Conversely, one material export can force urgent rotation even after every grant is gone.

### 9.2. Envelope encryption: KEK rewrap vs. DEK re-encrypt

Suppose Customer Service stores AES-GCM ciphertexts and wrapped DEKs:

~~~text
plaintext --AES-GCM(DEK-v7, nonce, AAD)--> ciphertext + tag
DEK-v7  --Wrap(KEK-v3)------------------> wrapped DEK

Case A: KEK replacement only
    new wrapped DEK = Wrap(KEK-v4, DEK-v7)
    Ciphertext payload may stay unchanged if AAD/metadata contract permits.

Case B: DEK-v7 potentially exposed
    generate fresh DEK-v8
    decrypt old data via authorized path
    re-encrypt under DEK-v8 and fresh nonce per policy
    update ciphertext/tag/metadata/keyRef and test restore
~~~

If **DEK-v7 leaked**, rewrapping it under KEK-v4 **does not restore confidentiality to ciphertexts encrypted under DEK-v7**. Security administrators and Key owners must decide re-encryption and handle potentially captured data.

If **metadata embeds the KEK key version inside AES-GCM AAD**, rewrapping and altering the version field without handling AAD breaks authentication tags. Keep **payload AAD** and **wrapping metadata** cleanly separated or perform re-authentication/re-encryption accordingly.

**AES-GCM nonces must be unique per DEK.** An employee departing does not reset nonce counters or invocation totals. When replacing a DEK, retain operational/forensic awareness of the old version's nonce history; never "restore" an old snapshot's nonce counter and reuse the same DEK.

### 9.3. Digital signatures and JWKS: user keys vs. issuer keys

When an employee leaves, **never rotate a JWT issuer signing key simply because the leaver held tokens signed by that issuer**. Revoke the user's tokens via identity/session/authorization per system design.

However, if the leaver held **the raw private issuer key** or unauthorized signing capability, coordinate:

1. Generate a **new private signing key** from a trusted provider/CSPRNG.
2. Stop Sign on the old key and update consuming applications.
3. Update **JWKS/kid, certificates/trust chains**, TTLs, and verifier caches per procedure.
4. Decide which circulating tokens/sessions must be rejected immediately based on old-key trust and incident scope.
5. Retain historical signature evidence per purpose; mathematical **Verify(signature, old public key)** can remain true even after key retirement.

For **PKI certificates**, revoke via proper CA mechanisms and scope, verifying how verifiers retrieve revocation status. **KMS DisableKey does not publish CRLs or update trust stores.**

### 9.4. Root/derived keys and HMAC

A root secret can derive many keys via **HKDF**. If a leaver knows the root secret, they can re-derive child keys whenever salt/info/context are known or guessable. **Wiping a PRK/OKM from memory or changing info labels is not crypto-erasure** while the old root persists out of control.

With **HMAC**, anyone holding the shared secret can forge valid tags; tags cannot distinguish between two sharers. Rotating HMAC secrets requires coordinating sender/receiver, managing **key versions**, old-tag grace windows, expirations, and **anti-replay**, ensuring receivers eventually reject the old secret.

### 9.5. Never destroy keys at the cost of losing data

Before permanently disabling or destroying a KEK/DEK:

- Map **ciphertexts, wrapped DEKs, backups, archives, replicas, and long-term data** relying on each key/version.
- Confirm whether historical **Decrypt/Verify** is required by policy, legal disputes, or retention.
- Test **restore/migration** with authorized records.
- Ensure ownership and governance of **non-exportable keys** transferred to valid principals.
- Account for **backups/copies, escrow, cached DEKs, and derived-key paths** before claiming crypto-erasure.

**Deleting a leaver's account, deleting an alias, or dropping an inventory row never destroys key material.** Equally, destroying key material prematurely causes unrecoverable data loss.

## 10. Race conditions and lingering exposure post-revocation

### 10.1. Time-of-check/time-of-use and eventual consistency

In distributed systems, revocation might:

- Update **IdP** while an **application session** stays alive.
- Revoke a **KMS grant** while old tokens/role sessions persist within provider bounds.
- Remove an **HSM user** while an active session/handle retains distinct behavior.
- Update a **credential vault** while previously fetched copies persist.
- Strip a **Git role** while downloaded branches, archives, or local clones remain.
- Rotate a **JWT signing key** while a verifier holds a stale JWKS cache.
- Disable a **KEK** while a **cached plaintext DEK** keeps running AES-GCM inside a JVM.

Do not declare every provider "broken"; inspect **each system's contract, effective timestamps, and accepted bounds**. Never equate **request accepted** with **revocation enforced everywhere**.

### 10.2. Stop stale events from re-granting access

If offboarding syncs over an event bus:

~~~text
T1: GRANT(role=KMS_ADMIN, revision=17)
T2: REVOKE(role=KMS_ADMIN, revision=18)

Consumer receives REVOKE revision=18 first.
Delayed GRANT revision=17 arrives later.

=> Never apply stale GRANT to reopen access.
~~~

Orchestration must enforce **event IDs, revisions/correlation IDs, idempotency, and ordering**. Any grant attempts targeting a leaver after **effectiveAt** must be flagged and blocked by policy, rather than revoking once and assuming group-sync won't re-add them.

### 10.3. Distinguishing access revocation from killing workloads

An engineer with Kubernetes or CI/CD rights may leave behind a live workload running under a valid **service account**. When cutting human access:

- Do not blindly kill workloads serving legitimate business traffic.
- Remove the leaver's ability to **deploy code, swap secrets, or control workloads**.
- Transfer owners and inspect **pipeline approvals, branch protections, image provenance, and service credentials**.
- If unauthorized code or secret tampering is suspected, treat it as a **supply-chain/workload compromise incident** within scope.

An active **service-account token** does not prove the leaver is using it; inspect **controllers, token-minting rights, anomalies, and credential provenance**.

## 11. Offboarding and key inventory: essential metadata

A solid key inventory answers **"which keys could the leaver access, and with what rights?"** without ever reading raw key material.

### 11.1. Minimum key record

| Field | Meaning |
|---|---|
| **keyId + version + provider scope** | Exact key reference across accounts/partitions/regions and history |
| **key type/algorithm/purpose** | KEK, DEK, HMAC, private signing key, KDF root; Sign/Decrypt/Wrap |
| **owner and technical custodian** | Who is accountable, who holds operational/recovery authority |
| **tenant/environment** | Separates production/staging and customers |
| **lifecycle state/cryptoperiod** | Active, suspended, retired, compromised, destroyed per model |
| **exportability/storage location** | HSM/KMS/vault/local keystore, raw export policy |
| **grants/roles/authorization sources** | Users/groups/services/roles with scope and grant origin |
| **dependencies** | Ciphertexts, wrapped DEKs, JWT issuers, certificates, HSM recovery shares |
| **audit/events** | Sign/Decrypt/Unwrap, policy edits, rotations, key access exceptions |

### 11.2. Offboarding task record

~~~yaml
caseId: LEAVER-EXAMPLE-014
subjectRef: employee-internal-042
effectiveAt: "2026-12-01T09:00:00Z"
scope:
  environments: [production, staging]
  sensitiveKeyActions: [DECRYPT, SIGN, UNWRAP, MANAGE_POLICY]
actions:
  - id: disable-identity
    system: enterprise-idp
    ownerRole: IAM_OPERATOR
    requiredEvidence: [provider-status, effective-time]
  - id: revoke-kms-grants
    system: approved-kms
    ownerRole: SECURITY_ADMINISTRATOR
    requiredEvidence: [grant-diff, negative-test]
  - id: review-shared-secrets
    system: secret-inventory
    ownerRole: KEY_OWNER
    requiredEvidence: [exposure-assessment, rotation-decision]
  - id: transfer-service-ownership
    system: workload-inventory
    ownerRole: APPLICATION_OWNER
    requiredEvidence: [new-owner, continuity-test]
completion:
  unresolvedExceptionOwner: REQUIRED
  independentReview: REQUIRED
~~~

This is an **illustrative schema**, not an automated runnable config, and IDs represent no real people. HR data is sensitive PII; store only **minimal internal IDs/attributes** inside Security tickets rather than copying full personnel files into key inventories or public audits.

### 11.3. Cross-source reconciliation

Never rely solely on **one IAM export**. Reconcile **HR roster → IdP/groups → cloud roles → KMS/HSM grants/partitions → secret managers → CI/CD → app-level RBAC → SaaS/partners → service ownership → usage audits** using read-only rights. Never grant an inventory collector full Decrypt/Export just to gather metadata.

A key **unused for 12 months** isn't automatically safe to destroy—it may decrypt archives or verify long-term signatures. A permission **absent from recent logs** isn't automatically absent—log coverage or retention may be partial.

## 12. Java 17: modeling revocation planning and evidence checks

To illustrate **"offboarding is a conditional, evidenced task plan,"** the Java 17 example below accepts a leaver's **associated rights/assets** and builds a **remediation plan**:

- **Identity:** disable and clear sessions.
- **KMS grant:** revoke and verify operations fail.
- **Shared credential:** rotate and confirm old value fails.
- **Exported secret:** trigger **security review** for rotation without auto-destroying keys.
- **Machine identity:** transfer ownership and test continuity before closing.
- **HSM custodian:** revoke roles and review quorum/recovery shares.

**Security note:** This code models **policy/checklists** only; it **calls no IdP or KMS/HSM, creates/exports no keys, and runs no revocations or rotations**. Production requires authenticated APIs, authorization, auditing, retries, and provider state checks. Never trust caller-supplied booleans as proof of completion.

~~~java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class LeaverOffboardingPolicyDemo {
    enum Risk {
        STANDARD, ELEVATED
    }

    enum Category {
        HUMAN_IDENTITY, KMS_GRANT, SHARED_CREDENTIAL,
        EXPORTED_SECRET, MACHINE_IDENTITY, HSM_CUSTODIAN
    }

    enum Action {
        DISABLE_IDENTITY, REVOKE_SESSIONS, REVOKE_KMS_GRANT,
        ROTATE_SHARED_SECRET, REVIEW_KEY_ROTATION,
        TRANSFER_MACHINE_OWNER, VERIFY_SERVICE_CONTINUITY,
        REVOKE_HSM_ROLE, REVIEW_HSM_RECOVERY,
        VERIFY_ACCESS_DENIED
    }

    // Never store private keys or raw secrets in inventory.
    record Exposure(
            String resourceId,
            Category category,
            boolean rawSecretMayBeKnown,
            boolean sharedCredential,
            boolean productionDependency) {
        Exposure {
            if (resourceId == null || resourceId.isBlank()
                    || category == null) {
                throw new IllegalArgumentException("Invalid exposure");
            }
        }
    }

    record LeaverCase(
            String caseId,
            String personRef,
            String effectiveAt,
            Risk risk,
            List<Exposure> exposures) {
        LeaverCase {
            if (caseId == null || caseId.isBlank()
                    || personRef == null || personRef.isBlank()
                    || effectiveAt == null || effectiveAt.isBlank()
                    || risk == null || exposures == null) {
                throw new IllegalArgumentException("Invalid leaver case");
            }
            exposures = List.copyOf(exposures);
        }
    }

    record Task(
            String resourceId,
            Action action,
            boolean independentApproval,
            String reason) {
        Task {
            Objects.requireNonNull(resourceId);
            Objects.requireNonNull(action);
            Objects.requireNonNull(reason);
        }

        String id() {
            return resourceId + ":" + action.name();
        }
    }

    // Evidence here simulates records from a trusted verifier;
    // NOT self-authenticating security proof.
    record Evidence(
            String taskId,
            boolean providerConfirmed,
            boolean independentlyReviewed,
            String auditReference) {
        Evidence {
            Objects.requireNonNull(taskId);
            Objects.requireNonNull(auditReference);
        }
    }

    private static void add(
            Map<String, Task> result,
            Exposure exposure,
            Action action,
            boolean approvalRequired,
            String reason) {
        Task task = new Task(
                exposure.resourceId(), action, approvalRequired, reason);
        result.putIfAbsent(task.id(), task);
    }

    static List<Task> plan(LeaverCase leaver) {
        Map<String, Task> result = new LinkedHashMap<>();

        for (Exposure exposure : leaver.exposures()) {
            switch (exposure.category()) {
                case HUMAN_IDENTITY -> {
                    add(result, exposure, Action.DISABLE_IDENTITY,
                            false, "Block new logins at effective time");
                    add(result, exposure, Action.REVOKE_SESSIONS,
                            false, "Handle active sessions/tokens");
                    add(result, exposure, Action.VERIFY_ACCESS_DENIED,
                            false, "Verify IdP and applications");
                }
                case KMS_GRANT -> {
                    add(result, exposure, Action.REVOKE_KMS_GRANT,
                            false, "Revoke IAM/key grants by scope");
                    add(result, exposure, Action.VERIFY_ACCESS_DENIED,
                            false, "Verify data-plane denial");
                }
                case SHARED_CREDENTIAL -> {
                    add(result, exposure, Action.ROTATE_SHARED_SECRET,
                            true, "Old value may be known by leaver");
                    add(result, exposure, Action.VERIFY_ACCESS_DENIED,
                            false, "Old credential must be rejected");
                }
                case EXPORTED_SECRET -> {
                    add(result, exposure, Action.REVIEW_KEY_ROTATION,
                            true, "Assess raw key material exposure risk");
                    add(result, exposure, Action.VERIFY_ACCESS_DENIED,
                            false, "Cut current access paths");
                }
                case MACHINE_IDENTITY -> {
                    add(result, exposure, Action.TRANSFER_MACHINE_OWNER,
                            true, "Never leave workloads ownerless");
                    add(result, exposure,
                            Action.VERIFY_SERVICE_CONTINUITY,
                            false, "Workload must run without leaver");
                }
                case HSM_CUSTODIAN -> {
                    add(result, exposure, Action.REVOKE_HSM_ROLE,
                            false, "Remove partition/officer rights");
                    add(result, exposure, Action.REVIEW_HSM_RECOVERY,
                            true, "Replace custodian, check quorum");
                    add(result, exposure, Action.VERIFY_ACCESS_DENIED,
                            false, "Verify HSM sessions/roles");
                }
            }

            // Secondary conditions independent of primary category.
            if (exposure.sharedCredential()
                    && exposure.category() != Category.SHARED_CREDENTIAL) {
                add(result, exposure, Action.ROTATE_SHARED_SECRET,
                        true, "Shared credential may be known");
            }
            if (exposure.rawSecretMayBeKnown()
                    && exposure.category() != Category.EXPORTED_SECRET) {
                add(result, exposure, Action.REVIEW_KEY_ROTATION,
                        true, "Secret copies may exist outside system");
            }
            if (exposure.productionDependency()
                    && exposure.category() != Category.MACHINE_IDENTITY) {
                add(result, exposure,
                        Action.VERIFY_SERVICE_CONTINUITY,
                        false, "Do not break production/restore");
            }
        }

        // ELEVATED risk can accelerate SLA/handling per policy.
        // Never auto-destroy all keys solely due to high-risk leaver.
        return List.copyOf(result.values());
    }

    static List<String> incompleteTasks(
            List<Task> tasks, List<Evidence> evidences) {
        Map<String, Evidence> byTaskId = new LinkedHashMap<>();
        for (Evidence evidence : evidences) {
            if (byTaskId.putIfAbsent(evidence.taskId(), evidence) != null) {
                throw new IllegalArgumentException(
                        "Duplicate evidence for one task");
            }
        }
        List<String> missing = new ArrayList<>();
        for (Task task : tasks) {
            Evidence proof = byTaskId.get(task.id());
            if (proof == null
                    || !proof.providerConfirmed()
                    || proof.auditReference().isBlank()
                    || (task.independentApproval()
                            && !proof.independentlyReviewed())) {
                missing.add(task.id());
            }
        }
        return List.copyOf(missing);
    }

    public static void main(String[] args) {
        LeaverCase leaver = new LeaverCase(
                "LEAVER-EXAMPLE-014",
                "employee-internal-042",
                "2026-12-01T09:00:00Z",
                Risk.ELEVATED,
                List.of(
                    new Exposure("corporate-idp",
                            Category.HUMAN_IDENTITY,
                            false, false, false),
                    new Exposure("customer-kek-grant",
                            Category.KMS_GRANT,
                            false, false, true),
                    new Exposure("breakglass-console",
                            Category.SHARED_CREDENTIAL,
                            true, true, true),
                    new Exposure("legacy-signing-pem",
                            Category.EXPORTED_SECRET,
                            true, false, true),
                    new Exposure("billing-deploy-bot",
                            Category.MACHINE_IDENTITY,
                            false, false, true),
                    new Exposure("hsm-partition-a",
                            Category.HSM_CUSTODIAN,
                            false, false, true)
                ));

        List<Task> tasks = plan(leaver);
        System.out.println("Planned tasks: " + tasks.size());
        for (Task task : tasks) {
            System.out.println(task.id()
                    + " | approval=" + task.independentApproval());
        }

        // NEVER close case without provider/approver evidence.
        List<String> incomplete = incompleteTasks(
                tasks, List.of());
        System.out.println("Can close without evidence: "
                + incomplete.isEmpty());

        // Simulated Evidence illustrates completeness checking only.
        List<Evidence> proof = tasks.stream()
                .map(task -> new Evidence(
                        task.id(), true, true,
                        "AUDIT-DEMO-" + task.action()))
                .toList();
        System.out.println("All simulated tasks verified: "
                + incompleteTasks(tasks, proof).isEmpty());
    }
}
~~~

Save as **LeaverOffboardingPolicyDemo.java** and run with **JDK 17+**:

~~~bash
javac LeaverOffboardingPolicyDemo.java
java LeaverOffboardingPolicyDemo
~~~

Output prints the task ID list. Two expected summary lines:

~~~text
Can close without evidence: false
All simulated tasks verified: true
~~~

These are **simulated results**, not proof that real systems revoked access. Passing **true** into `Evidence` only exercises task-list completeness logic; reality demands verifying provider responses, policy revisions, effective times, approvals, and negative tests via an authorized service.

### 12.1. Bringing the model into real architecture

An enterprise architecture might split components as:

~~~mermaid
flowchart TD
    HR["HR event: employee ID + effective time"] --> ORCH["Offboarding orchestrator"]
    ORCH --> GOV["Identity governance: direct/inherited access"]
    GOV --> REG["Key/secret inventory and ownership"]
    REG --> PLAN["Task plan + risk/approval"]
    PLAN --> IDP["IdP, sessions, token providers"]
    PLAN --> KMS["IAM/KMS/HSM, grants, custodians"]
    PLAN --> APPS["Vault, CI/CD, PKI, SaaS, machine identities"]
    IDP --> EV["Provider evidence"]
    KMS --> EV
    APPS --> EV
    EV --> REVIEW["Independent review + exceptions"]
    REVIEW --> AUD["Audit + closure decision"]
~~~

Define **idempotency keys, retry semantics, timeouts, least-privilege executors, provider-specific capabilities, and rollback/compensation** per action. Retry transient errors only on idempotent calls; **never mint new user tokens/secrets and dump them to logs**. Destructive or high-impact rotations require separate approved workflows and restore tests first.

### 12.2. Security limitations of the code

1. **No HR event authentication:** `personRef`/`effectiveAt` lack trusted event provenance or signatures; production needs verification and replay defense.
2. **No group/role inheritance resolution:** `Exposure` lists are synthetic inputs; real systems need identity-governance connectors to reconcile effective entitlements.
3. **Executes no revocations/rotations:** code generates checklists only; success must come from verified providers.
4. **Evidence can be spoofed:** needs protected audit sources, principals, timestamps, revisions, and independent reviewers.
5. **Does not guarantee blocking issued tokens:** effective access still depends on TTLs, caches, sessions, and provider contracts.
6. **Never auto-destroys material:** `REVIEW_KEY_ROTATION` is an assessment step, not permission to swap every KEK/DEK unilaterally.
7. **Incomplete legal workflow:** HR/Legal govern deadlines, retention, and hardware return; apps must never guess.
8. **Not an SoD substitute:** `independentlyReviewed` is simulated; real workflows must block one person from acting as requester and approver.
9. **Not distributed orchestration:** lacks exactly-once delivery, ordering, durable state, and multi-region propagation.
10. **Secret-free:** key IDs/credential refs are metadata only, keeping raw keys out of the demo.

## 13. Testing: proving access is denied while services keep running

Merely sending revoke commands never suffices to declare success. Tests should verify both **security and operational continuity** tied to systems of record.

### 13.1. Offboarding test table

| Test case | Expected result | Notes |
|---|---|---|
| Leaver attempts fresh IdP login | **DENY** at effective time | Test safely per policy without logging in as the actual leaver |
| Leaver's refresh token | **DENY/Revoked** per provider | Check token family and linked clients |
| Access token issued pre-T0 | Bounded by designed **TTL/revocation contract** | Never claim every offline JWT fails instantly |
| Active cloud role session | Bounded/revoked per provider | Inspect session duration and explicit deny behavior |
| KMS **Decrypt/Sign** under leaver principal | **DENY** once policy takes effect | Test exact key ID/version, not just alias |
| Remaining team members using keys | **ALLOW** within valid scope if policy permits | Avoid breaking entire services/tenants |
| Personal API key/PAT | **DENY** at issuing service | Never just delete an inventory row |
| Old shared secret | **DENY**; new secret works for authorized clients | Cut uncontrolled overlap windows |
| HSM officer/partition role | **DENY** old privileges; new quorum complete | Check sessions and backup/DR partitions |
| Project machine identity | **ALLOW** authorized workloads post-handover | Never depend on leaver tokens |
| Historical KMS key for Decrypt/Verify | Remains usable per key lifecycle and approved principals | Never destroy simply because someone left |
| Late stale grant re-addition event | Prevent **re-grant** of leaver access | Revisions, deprovisioned markers, reconciliation |
| Previously exported key material | **Security review** and material rotation decision | IAM deny does not prove copies vanished |
| Audit event | Captures actor, time, provider, scope, outcome, evidence ref | Never log raw secrets or excess PII |

### 13.2. Testing without causing a new incident

- **Never** test production KMS Decrypt by feeding real sensitive customer records into tester scripts.
- Use **dedicated test keys/ciphertexts**, authorized environments, and principals mirroring target conditions—or verify provider denials via trusted audit/config APIs.
- **Never** lend a leaver's private key or password to an auditor just to test.
- For **service continuity**, use controlled synthetic transactions: test Sign, Wrap/Unwrap, sample decrypts, deployment pipelines, and backup/restore on permitted key versions.
- If providers offer policy simulators, use them as **supporting evidence**, not substitutes for approved data-plane validation when needed.
- Run both **negative tests** and **positive tests**: leaver rights denied while legitimate workloads keep running.

### 13.3. Distinguishing three verification levels

1. **Request acknowledgment:** an API accepted the disable/revoke request—not necessarily active everywhere yet.
2. **Configuration verified:** updated state appears in IdP/KMS/HSM—sessions/caches outside scope may persist.
3. **Effective access verified:** meaningful access paths deny per contract, and residual TTL/cache exceptions are documented and monitored.

A strong audit separates all three levels. For crypto services holding local DEKs, **offline paths** are controlled only by restricting devices/processes/copies—testing a KMS grant never proves local RAM is clean.

## 14. Auditing, privacy, and completion evidence

### 14.1. What to log?

| Field | Why needed |
|---|---|
| **Case ID and internal person reference** | Links to verified HR event while minimizing PII exposure |
| **EffectiveAt and executedAt** | Distinguishes planned cutover from actual execution |
| **System/provider, account/partition/region** | Establishes technical scope of the action |
| **Credential/key ID/version, operation** | Identifies which rights or key material were handled |
| **Actor, approver, owner** | Traces accountability and separation of duties |
| **Before/after state and policy revision** | Spots stale grants, resurrected rights, and drift |
| **Provider result and effective time** | Avoids confusing request accepted with access revoked |
| **Verification evidence reference** | Links negative tests, reconciliations, continuity tests |
| **Exception ID, risk/compensating controls** | Never hides lingering access |

**Never log** raw KEKs/DEKs, private-key seeds, HSM PINs/shares, PATs, API passwords, refresh/access tokens, customer plaintext, or unneeded HR details. Audit logs need **independent access controls, integrity protection, retention, and review workflows**.

### 14.2. Don't turn offboarding into excessive HR data collection

Key inventories need only **principal/owner references** and key permissions; HR records hold sensitive personal data irrelevant to cryptographic security. Share strictly on **need-to-know**, retention, access control, and applicable rules; never speculate on departure reasons inside technical logs.

Noting "the leaver may have known a secret" is an **exposure assessment** to verify, not an accusation of theft. When evidence of unauthorized access appears, route through authorized Incident Response/Legal channels rather than recording personal allegations in general audit logs.

### 14.3. Case closure criteria

Close a case only when:

1. HR event and person-to-identity mapping are authenticated.
2. Entitlement inventory covers relevant systems adequately.
3. Direct/indirect grants, sessions, and credentials are revoked per contract.
4. Shared secrets and raw-material exposures have approved rotation/migration decisions or risk acceptances.
5. Machine identities, key owners, and HSM recovery/quorums have successors; continuity tests pass.
6. Technical evidence of **effective denial** exists, or TTL/propagation bounds are documented.
7. Remaining exceptions carry owners, deadlines, compensating controls, and review dates.
8. Audits and independent reviews finish, with zero raw secrets in tickets.

**A closed case does not prove data copies someone carried out earlier were erased.** It proves existing access paths were terminated, exposures assessed, and evidence-based rotation/mitigation plans executed.

## 15. Threat model: common offboarding failures

| Mistake | Potential consequence | Mitigation |
|---|---|---|
| Only disabling SSO | PATs, refresh tokens, app sessions, or HSM logins stay live | Multi-system inventory, per-layer revocation/verification |
| Removing only direct IAM roles | Nested groups, cross-account roles, grants stay active | Entitlement graphs, provider reconciliation |
| Missing HSM recovery share holders | Leaver remains in or can manipulate quorums | Rotate custodian/shares per HSM procedure |
| Forgetting break-glass/shared passwords | Known shared credentials still work | Rotate and invalidate old values; enforce PAM |
| Deleting leaver-created service accounts | Breaks CI/CD, APIs, batch jobs, or business services | Transfer ownership and test continuity before/after |
| Leaving personal PATs in pipelines | Leaver rights live inside automation | Migrate to org-managed workload identities/credentials |
| Revoking KMS without checking key caches | Exported plaintext DEKs still work offline | Cache policies, workload access, session/device controls |
| Confusing **KMS key ID** with secret | Needless destructive outages while real access leaks | Assess actual exportability, key usage, and exposure |
| Only disabling Sign when PEM key was shared | Offline signing continues with copied PEM | Key replacement, trust/cert/JWKS response |
| Only rewrapping KEK on exposed DEK | Exposed DEK still decrypts ciphertexts | Replace DEK, evaluate re-encryption and impact |
| Destroying KEK before checking archives | Old wrapped DEKs become unreadable | Dependency inventory, restore/migration tests |
| Rotating signing key while forgetting JWKS caches | Valid tokens rejected or old keys trusted | Trust/version publication and revocation plan |
| Assuming all JWTs revoke immediately | Offline verifiers accept unexpired tokens | TTL/introspection/denylist/session policies |
| Ignoring multi-region/async grants | Lagging region or stale event re-grants access | Effective-time tracking, revisions, reconciliation |
| Admin self-granting, self-approving, altering audits | Loss of SoD and evidence | Dual control, immutable auditing, independent review |
| Logging raw keys/tokens to prove revocation | Creates fresh secret leak | Log metadata, provider evidence, test refs only |
| Closing cases on HTTP 200 alone | No confirmation access actually stopped | Negative tests, effective enforcement evidence |
| Speculating on departure causes | Mishandles policy and leaks HR info | Authenticated HR events, data minimization, proper roles |
| Rotating every key a leaver saw metadata for | Major outages while missing real exposure | Risk-based decisions distinguishing key material from key ID |
| Overlooking external contractors/SaaS | Standalone credentials stay open | Third-party inventory and provider-specific revocation |

## 16. Case study: KMS/HSM engineer leaving the payments team

### 16.1. Context

A platform engineer helped operate **Billing Service** and **Customer Service**. They held an SSO account, KMS admin rights on several key families, an HSM Security Officer role, legacy pipeline secret-read access, owned **billing-ci-bot**, and participated in backup recovery. Billing signs invoices with a non-exportable HSM private key; Customer Service encrypts data using AES-GCM with DEKs wrapped under a tenant KEK in KMS.

Business requirement: **cut human access on time without disrupting invoice signing, legacy data reads, or disaster recovery**.

### 16.2. Flawed approach

Automation disables only the SSO account and drops them from the **developers** group. Remaining risks:

- **HSM Officer** with standalone credentials stays active.
- Legacy pipeline **PAT** remains unrevoked.
- **billing-ci-bot** runs on the engineer's personal token.
- **Break-glass share** remains usable by the leaver.
- Previously issued KMS **CreateGrant** permissions go unchecked.
- Unknown whether private keys/HMAC secrets leaked into CI artifacts.

### 16.3. Controlled approach

1. **HR confirms T0 and person reference**; Security maps all linked privileged identities.
2. **Permission inventory:** list KMS policies/grants, HSM partitions, vault secrets, cloud roles, CI creds, bot ownership, and recovery shares.
3. **Transfer ownership:** assign new Billing owners for bot and key families, new HSM custodian, verify quorum and DR.
4. **Prepare valid successor credentials:** replace personal pipeline PATs with org-managed workload credentials; test deployment without leaver accounts.
5. **T0:** IdP/IAM revoke sessions, strip cloud/KMS grants, HSM roles, secret manager, Git, CI, and non-federated SaaS.
6. **Handle shared secrets:** rotate all known shared creds and invalidate old ones; evaluate HSM recovery shares per provider contract.
7. **Evaluate key material:** non-exportable signing key with Sign-only access receives audit/authorization review; absent raw-key leak signs, **do not destroy blindly**. If a **raw HMAC key** sat in CI artifacts they could read, prioritize rotation and verifier updates.
8. **Envelope encryption:** retain needed KEK/versions to read archives; if plaintext DEK leak evidence appears, plan DEK replacement and re-encryption.
9. **Verify:** negative tests for revoked principals, positive tests for Billing Sign, Customer Unwrap/Decrypt per policy, and backup recovery.
10. **Audit and close:** independent sign-off on evidence, time-bounded exceptions, zero secrets in tickets.

### 16.4. Expected outcome

The departing engineer can no longer **log in, run KMS/HSM commands, grant access, or use shared credentials** within offboarding scope after effective time within confirmed provider limits. Billing/Customer keep operating via **valid machine identities and key owners**. Any raw key exposure is remediated via risk-based rotation and migration—**without mass-destroying keys** protecting historical data.

## 17. Key-management-specific offboarding checklist

1. **HR trigger:** does the event come from a trusted source with person reference, effective time, and case ID?
2. **Account mapping:** are IdP, privileged/secondary identities, and external accounts identified?
3. **Direct/indirect access:** are IAM groups, role assumptions, resource policies, KMS grants, and SaaS rights reviewed?
4. **Tokens/sessions:** are refresh/access tokens, SSO/app sessions, PATs, API keys, and VPN/SSH revoked or TTL-bounded?
5. **KMS permissions:** are Decrypt/Sign/Unwrap/CreateGrant/ManagePolicy/Export/Destroy revoked per scope?
6. **HSM roles:** are Security Officer/Crypto Officer, partition access, tokens/PINs, and quorum/recovery shares handled?
7. **Shared secrets:** is every secret the leaver could know evaluated for rotation with proof old values fail?
8. **Raw material exposure:** are exported signing private keys, HMAC secrets, KEKs/roots, DEKs, or PRKs/OKMs assessed separately?
9. **Machine identities:** have bots, service accounts, CI/CD, certificate owners, and workload identities transferred ownership?
10. **Key inventory:** do key IDs/versions, owners, purposes, states, provider locations, and dependencies stay accurate post-handover?
11. **Cryptographic continuity:** do AES-GCM ciphertexts, wrapped DEKs, JWT/JWKS, HMAC verification, and archives keep functioning per policy?
12. **Rotation decisions:** are KEK rewrap, DEK re-encrypt, signing key replacement, and KDF root changes distinguished by material exposure?
13. **Data-plane enforcement:** is there provider denial evidence, not merely "API request accepted"?
14. **Multi-region/cache:** are sessions, TTLs, propagation, and stale grant events handled or tracked as exceptions?
15. **Break-glass:** do shared accounts, recovery keys, and emergency access keep valid owners/quorums post-leaver?
16. **Separation of duties:** are rotation/destruction approvers independent of executors and auditors per policy?
17. **Backup/DR:** are key-version restores tested before any destruction step?
18. **Logs/PII:** do audits capture actor/keyRef/time/outcome without leaking raw secrets or unneeded departure details?
19. **Incident response:** if key compromise or API abuse indicators appear, was a separate scoped incident opened?
20. **Closure:** does every task hold evidence—or an exception with owner/deadline/compensating control—and independent review?

## 18. Self-check questions

**Q1.** Does disabling an SSO account guarantee blocking already-issued JWT access tokens at an offline-verifying service?

**Answer:** **No.** Offline verifiers can accept unexpired JWTs until revocation/trust updates or TTL expiry. Check token policy and authorization layers.

**Q2.** An engineer held Sign permission on a non-exportable HSM private key. Must that private key be destroyed as soon as they leave?

**Answer:** **Not by default.** Revoke permissions/credentials and audit first; rotate/revoke keys if evidence shows key material or signing rights were abused per risk assessment. Indiscriminate destruction breaks historical signatures/data.

**Q3.** The leaver knew a shared break-glass password. Is removing them from the admin group enough?

**Answer:** **No.** They still remember the password. Rotate the shared secret and authenticators per provider, invalidate old values, and verify continuity of emergency accounts.

**Q4.** Why not immediately disable a pipeline's service account just because its prior owner departed?

**Answer:** It may be a machine identity powering production. Transfer ownership, separate personal credentials, rotate exposed secrets, and test workload continuity.

**Q5.** Does revoking a KMS Unwrap grant make plaintext DEKs cached in a JVM disappear?

**Answer:** **No.** Cached DEKs can keep running offline. Check workload control access, cache TTL/invalidation, sessions, and material exposure.

**Q6.** Does rewrapping an exposed DEK under a new KEK restore confidentiality to data encrypted by that DEK?

**Answer:** **No.** Anyone holding the old DEK can still decrypt those ciphertexts. Evaluate replacing the DEK, re-encrypting data, and scoping captured ciphertexts.

**Q7.** Does an HSM recovery-share holder departing require destroying the entire root KEK inside the HSM?

**Answer:** **Not necessarily.** Revoke/replace the custodian, verify quorums and provider reshare/rekey options, assess old-share risk, and protect recoverability.

**Q8.** An older GRANT event arrives after a newer REVOKE event; should the system apply the late event?

**Answer:** **No.** Enforce revisions/event ordering, deprovisioned markers, and reconciliation so leaver access never resurrects.

**Q9.** After disabling a user, may the Key owner delete a KEK before checking archives?

**Answer:** **No.** Historical data may still need the KEK to unwrap DEKs. Check dependencies, retention, and restore/migration tests before destroying.

**Q10.** If an engineer read a raw private signing key PEM, is revoking Sign access in KMS enough?

**Answer:** **No.** The PEM copy can still sign offline. Evaluate key rotation, public-key trust/certificates/JWKS, token/session revocation, and incident scope.

**Q11.** Why test both DENY and ALLOW after offboarding?

**Answer:** You must prove both that the leaver **lost access** and that legitimate workloads/owners **keep operating normally**. An offboarding that breaks production fails.

**Q12.** Should a case close immediately once all revoke APIs return HTTP 200?

**Answer:** **Never automatically.** Verify data-plane enforcement, lingering sessions/tokens, shared secret exposures, ownership, continuity, audits, and open exceptions.

**Key takeaway:** **Offboarding in cryptographic key management is far more than disabling one account.** It requires HR–IAM–Security–Key owner–KMS/HSM–Audit coordination to **locate every key-usage path, cut permissions on schedule, handle tokens/credentials/copies, decide key rotations by exposure, transfer ownership, and verify real denials**. Clearly separating **access revocation**, **key material rotation**, and **key destruction** minimizes data exposure without sacrificing decryption, signature verification, or operational recoverability.
