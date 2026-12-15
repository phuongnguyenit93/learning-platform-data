# Secret Assets

## Lesson Objectives

An unpublished price quote, an integration token, and a signing key may all need to be kept secret, yet the consequences of disclosure differ. A leaked price quote loses commercial advantage; a token can allow service access; a signing key can allow forging messages that other systems trust as valid.

In the Asset Classification chapter, **secret assets** refer to information or capabilities whose disclosure to unauthorized subjects can cause harm, requiring restrictions on who knows them, who uses them, and how they are shared according to organizational policy. Specific classification level names must be defined by the organization; the word "secret" does not prescribe an identical set of controls for every system.

After this lesson, you will be able to:

- Identify assets that must be kept confidential and distinguish business data from secrets used for authentication, decryption, or exercising permissions.
- Classify by disclosure consequence, blast radius, and duration of value.
- Build an inventory containing no actual secret values, yet sufficient in owners, usage locations, and lifecycles.
- Translate classification results into requirements for authentication, authorization, storage, logging, revocation, and recovery.
- Determine verification evidence and the limits of measures such as encryption, masking, or secret scanning.

The running example is a B2B procurement portal serving multiple enterprise customers. The policies and time thresholds in this lesson are illustrative assumptions and must be confirmed by data owners and service owners before practical application.

## 1. Identifying the Right Types of Assets to Keep Confidential

### 1.1. Confidential Data vs. Privilege-Granting Secrets

A useful grouping for writing requirements is:

| Category | Examples | Typical Consequence on Disclosure | Core Protection Question |
|---|---|---|---|
| Confidential business information | Private quotes, partnership terms, unpublished product plans | Loss of advantage, disputes, impact on customer relationships | Who has a need to know, within what scope, and where may it be shared? |
| Personal or contact information in restricted contexts | Recipient details, communication history, customer-linked profiles | Privacy violation or enabling abuse | Which fields are truly needed, who may view them, and how long are they kept? |
| Authentication or privilege-granting secrets | Passwords, session tokens, API keys, integration secrets | Impersonation or executing actions within the secret's permission scope | Who may retrieve/use it, what are its effective permissions, and how is it invalidated? |
| Cryptographic keys requiring secrecy | Signing private keys, decryption keys | Message forgery, data decryption, or impact on recoverability | Who may use the key, for what purpose, and is key export permitted? |
| Copies or derived data | Exports, error logs, memory dumps, backups | Disclosure of datasets or multiple secrets at once | What does the copy contain, who may read it, and are lifecycle policies upheld? |

Categories can overlap. A backup may contain both quotes and credentials; a config file may contain non-public system details alongside an integration secret. Identify the components and consequences rather than stopping after applying one generic label.

Not all personal data has the same sensitivity, nor is every identifier a secret. Classification must consider usage context, linkability, and disclosure consequences.

### 1.2. Easily Confused Pairs

| Concept Pair | Distinction to Make |
|---|---|
| Customer ID vs. access token | Customer ID identifies an object; the ID itself must not replace permission checks. A token can carry access capability requiring protection |
| Public key vs. private key | A public key may be distributed by design; a private key must be kept secret and have restricted use |
| Application ID vs. application secret | An identifier states which application; a secret may form part of the application's authentication proof |
| Hashing vs. encryption | Hashing is not a mechanism to decrypt and recover data; encryption allows recovering content with proper permissions and keys |
| Partial masking vs. eliminating disclosure risk | Masking a few characters or substituting identifiers does not prove content cannot be re-linked or inferred |
| Unguessable link vs. access permission | Hard-to-guess links do not prove the user has permission; a capability link granting access must also be managed as a protected capability |

For example, a signature on a token protects verification conditions per the token's design; it does not make the token's contents confidential. Do not put secret data into a signed-only structure and assume holders cannot read it.

For passwords used to sign in, systems generally need verification rather than recovering the original password. Storage requirements must reflect that purpose rather than assuming all secrets should be stored under decryptable encryption. Password verifiers remain assets needing protection because they can be abused for offline guessing if disclosed.

## 2. Classifying Based on Consequences and Context

### 2.1. Questions Before Assigning a Level

For each asset, answer:

1. **Who must not know or use it?** Could be outsiders, people in the same organization with different duties, or users in another tenant.
2. **If disclosed, what can be done?** Merely read information, access services, modify data, sign messages, or obtain additional privileges?
3. **How wide is the blast radius?** A single record, one customer, an entire tenant, one environment, or multiple systems?
4. **How long does the asset retain value?** Quotes may change over time; tokens may expire; disclosed data may still cause harm after access is revoked.
5. **Can it be revoked or replaced?** A token can be rotated, but you cannot make someone unlearn a business plan they already read.
6. **What copies exist?** Temporary files, caches, emails, logs, code repositories, system images, backups, and data at vendors.
7. **Who has authority to decide classification or sharing?** Distinguish policy owners from operators running the storage location.

A **tenant** is the private data and permission boundary of an enterprise in a shared platform. Two accounts with the same role in different tenants do not thereby gain access to the same data.

### 2.2. Sensitivity Is Not Just Field Names

A phone number published for general contact may have a different context from a phone number paired with delivery addresses and communication history. An individual transaction ID may reveal little, yet combined with timestamps, customer, and price can reveal business activity.

Data aggregation can also amplify consequences. An export file containing all quotes for a customer creates copying and analysis possibilities different from viewing one quote in the UI. Therefore, derived data must be evaluated by actual content and use.

### 2.3. Rules for Copies and Transformations

A practical policy may stipulate:

- Copies retain the protection conditions of source data unless an approved and justified change decision exists.
- Datasets mixing multiple levels must be handled sufficiently to protect the sensitive parts within them; they may be separated if the design enforces corresponding policies.
- Encryption does not automatically make data public. Keys, decryption permissions, and decrypted content copies still need protection.
- Masking, field reduction, or aggregation permits changing classification only after evaluating remaining information and inference risk.
- Unclassified data must not default to public or be sent externally merely because it lacks a label.

In the example, an encrypted quote file remains an asset requiring confidentiality. A summary report may be shared more broadly if authorized persons confirm the content and inference risk; renaming a file to "summary" is not sufficient grounds.

### 2.4. Confidentiality Labels Do Not Replace Integrity and Availability Targets

A signing key that is altered or misused can produce untrusted messages; a lost decryption key can render data unrecoverable. Thus, secret assets still require integrity and availability assessment.

These are related yet distinct dimensions. Read restrictions do not determine recovery time, and public data may still require very high integrity protection. Classification records should keep these needs explicit so requirements do not focus exclusively on encryption.

## 3. Building an Inventory Without Creating More Secret Copies

### 3.1. Asset Example for the Procurement Portal

The procurement portal allows enterprises to view private quotes, exchange delivery terms, and sync a subset of information to an ERP system. The ERP is the enterprise's related business-management system; the integration uses separately provisioned identities and permissions.

| ID | Asset | Basis for Secrecy | Policy Owner in Example | Authorized Subjects |
|---|---|---|---|---|
| SA-01 | Private quotes and terms | Disclosure harms competitive advantage and customer relationships | Business process owner with data owner | Assigned staff and designated users within the tenant |
| SA-02 | Transaction contact/delivery info | Can reveal private details or enable abuse | Customer data owner | Personnel handling transactions within task scope |
| SA-03 | PROD ERP integration token | Can execute actions with the integration's permissions | Integration service owner | Integration worker in the proper environment and role |
| SA-04 | Private key signing integration messages | Can forge messages trusted as valid by recipients | Key management lead and service owner | Components permitted to request signing per policy |
| SA-05 | Backups and export files | May contain many SA-01, SA-02, or credential copies | Data and service owners per copy type | Backup/recovery roles or users authorized to export/download |
| SA-06 | Secret usage audit trail | Can reveal identities, resources, and system behavior | Service owner with information security lead | Investigators and operators per duty |

Roles in the table are example role assignments, not conclusions on legal ownership. A vendor operating a secret store does not thereby gain authority to decide quote sharing or use tokens outside assigned duties.

### 3.2. Store Only References and Necessary Management Attributes

The inventory must not become a table collecting tokens, passwords, or private keys. Record instead:

```text
Asset ID: SA-03
Name: ERP integration credentials for PROD environment
Type: Authentication secret capable of exercising permissions
Policy owner: Integration service owner
Reference: Secret store / resource identifier / version
Permission scope: Approved integration actions
Consuming subject: PROD integration worker identity
Verifying/accepting party: ERP service via defined interface
Possible locations: Worker memory, authentication transport, release system
Prohibited locations: Code repo, build artifacts, logs, support tickets, TEST data
Lifecycle: Issuance, provisioning, version rotation, revocation, copy handling
Evidence to collect: Permission matrix, leak tests, revocation and recovery checks
```

Even references and resource names can reveal system architecture or customers. Grant inventory read access on a need-to-know basis; do not assume all metadata can be public.

### 3.3. Record All Locations Where Secrets Appear

Trace both normal processing and error paths:

- Source code, configurations, change history, and release artifact repositories.
- Environment variables, startup arguments, mounted files, and process memory.
- Headers, URLs, request bodies, traces, error logs, dumps, and support screenshots.
- Caches, temporary files, exports, emails, and internal collaboration tools.
- Backups, snapshots, recovery environments, and test datasets.

Not every system has all these copies. Inspect actual flows and document copies that can be created, rather than checking off a generic list and assuming full coverage.

Environment variables or files mounted into a process are merely delivery mechanisms. They are not inherently safe from process-read permissions, diagnostic tools, or dumps. The record must identify who can observe them in the target environment.

## 4. Lifecycle Protection of Assets

### 4.1. Creation or Ingestion

Determine source, purpose, policy owner, consumers, and classification level before putting the asset into use. Authentication secrets must be generated/issued via mechanisms suited to the verifier, not derived from customer names or predictable values.

A component uploading user files should not trust a sender-selected "public" label if policy requires additional checks. Conversely, not every file needs the maximum level if another approved classification and control workflow exists.

### 4.2. Storage and Permission Granting

Restrict both content retrieval and operational use. Someone unable to export a signing key can still cause harm if allowed to request arbitrary signatures; someone unable to read a token directly can still deploy code to extract it.

Distinguish identities reading business data, identities using integration secrets, vault administrators, and recovery operators. Each permission must bind to duties and environments. Never use PROD secrets in DEV or TEST solely for configuration convenience.

For data requiring plaintext retrieval, protect at rest and manage keys appropriately. Who can call decrypt, alter key policies, or read copies must be analyzed alongside data read permissions.

### 4.3. Usage and Transmission

Deliver assets only to required components over protected channels after verifying the intended recipient. For tokens, identify the exact target service and permission scope; never send tokens to a destination chosen arbitrarily by untrusted input.

Prefer keeping secrets out of URLs because URLs may be logged in many places along processing paths. If a capability-link mechanism is used, identify where it can leak, its lifetime, scope, and how the mechanism itself can be invalidated.

### 4.4. Modification, Sharing, or Downgrading

A price quote may move to a publishable set only upon an authoritative decision. Having sent it to one recipient does not permit publishing it to everyone.

For privilege-granting secrets, rotation must define issuing the new version, updating consumers, verifying cutover, and stopping acceptance of the old version. Editing a value in the secret store alone does not cause recipients to invalidate the old value.

### 4.5. Expiration, Revocation, Deletion, and Recovery

Expiring usage rights, revoking access capability, and deleting copies are distinct actions. A disabled token may no longer authenticate, yet copies still hold information needing management. Business data already downloaded externally cannot be re-secured merely by rotating system access keys.

When restoring from an old backup, do not automatically restore revoked secrets to active status. Reconcile current state and obtain valid versions from authoritative sources. Keys needed to read archived data have their own lifecycle and must not be discarded arbitrarily before confirming recovery needs.

Deleting a key also does not by itself prove all data copies are unreadable: check remaining key copies, plaintext copies, and residual usage rights. Any conclusions about asset disposal must match the real design in scope and evidence.

## 5. Translating Classification into Security Requirements

Classification is only valuable when it leads to concrete handling. A useful traceability chain is:

> Asset → disclosure or abuse consequence → authorized subjects → handling requirement → enforcement point → evidence.

For example, SA-03 does not just need a "secret" label. Because the token carries permissions on the ERP, we must know which worker may use it, which data is synced, who accepts the token, and how to stop acceptance if compromised.

### SA-REQ-01 — Classify and Record Before Use or Sharing

Before putting assets in scope SA-01 through SA-05 into production use or adding new sharing paths, record asset type, classification basis, policy owner, authorized consumers, appearance locations, and lifecycle rules. The record contains only management references, not tokens, passwords, or private keys.

Assets without determined sharing scope must be kept off public or outbound paths until decided. Users must not lower classification solely by editing an input field without corresponding authority.

**Risk:** unidentified data treated as public, or the inventory becoming a secret aggregation point.

**Acceptance:** reconcile asset types in implemented flows against the inventory; test unlabeled/unjustified assets and unauthorized downgrades; inspect data actually transferred externally. Having complete records does not prove other controls are operating.

### SA-REQ-02 — Authenticate and Authorize by Asset, Tenant, and Action

The server must authenticate the principal and check permissions on the specific asset before reading, modifying, exporting, downloading, or using secrets. For SA-01/SA-02, decisions must consider tenant and task scope. UI administrative roles do not inherently grant read permission over all content.

For SA-03, only the integration worker identity in the proper environment is permitted to retrieve or use the token under the chosen design. For SA-04, business interfaces must not return the private key; signing requests must be restricted to allowed message types and duties. Policy management or code deployment permissions must also be examined since they can create indirect access paths.

When required conditions cannot be verified, deny the related action; never take tokens from user input or rely solely on client-asserted tenant IDs.

**Risk:** unauthorized users reading data, or an identity using secrets beyond task scope.

**Acceptance:** test matching/mismatching duties and environments, tenant A accessing tenant B assets, read permission vs. key-usage permission, direct export/download paths, and indirect privilege-granting paths. Also test valid actions to confirm the system still serves legitimate tasks.

### SA-REQ-03 — Control Storage and Secret Delivery Channels

PROD tokens, passwords, and private keys must not appear in source code, repository history, release artifacts, or non-production datasets. They must be delivered to required components via registered mechanisms with per-environment identities, permissions, and lifecycles.

Confidential business data and copies requiring protection must be encrypted at rest per defined policy. Ciphertext read permissions, decryption permissions, key-policy change permissions, and copy-management permissions must be analyzed separately; do not treat enabling encryption as sufficient if an unnecessary identity can retrieve both data and decryption capability.

Transmission paths for protected assets must verify the proper recipient and protect content by design. Never send tokens to destinations outside permitted integration scope.

**Risk:** secrets spreading to less-controlled places, read via copies, or sent to wrong recipients.

**Acceptance:** inspect secret delivery configuration, per-environment permissions, artifact contents, and copy/key access using test identities. For transmission, test invalid recipients and destinations changed outside the allowed list. Do not include real secret values in verification reports.

### SA-REQ-04 — Prevent Secret Leakage via Logging and Support Tools

Logs, traces, error messages, alerts, and support tickets must not record tokens, passwords, private keys, or full confidential business data outside approved field sets. Removal/masking must occur before data leaves the component to unauthorized collectors, not merely at display time in a search UI.

Auditing of secret usage must record asset/version ID, principal, action, purpose or job ID, outcome, timestamp, and correlation ID. Do not record the secret value to prove usage. Audit viewing and administration permissions must be restricted by duty.

If generating dumps or diagnostics that may contain secrets is allowed, maintain a dedicated flow with corresponding classification, access permissions, storage, and retention. Do not route them into ordinary log streams.

**Risk:** protecting the primary store while leaking content via observability, errors, or support.

**Acceptance:** send easily identifiable synthetic data through success, failure, timeout, and retry flows; inspect payloads sent to collectors, boundary logs, traces, and generated diagnostics. Verify audit records retain sufficient investigative detail without secret values.

### SA-REQ-05 — Effective Rotation and Revocation at Accepting Parties

For integration tokens in the example profile, once a revocation decision is committed at the authoritative source, all new authentication requests using that token must be rejected within at most **60 seconds**. Measured from revocation commit until in-scope verifiers stop accepting it, not merely until a worker clears its cache.

List issuers, consumers, and acceptors of the token. If an integration cannot support this revocation bound, the team must change the design or escalate the limitation and mitigation plan to an authorized party; do not state 60 seconds as an existing capability.

Periodic token rotation requires a sequence of issuing new, updating consumers, verifying operation, and invalidating old. Overlap acceptance windows, if any, must be defined. For suspected compromised tokens, do not assume the same transition window as routine rotation if doing so continues enabling abuse.

**Risk:** compromised or unneeded secrets continue exercising permissions.

**Acceptance:** authenticate with the token before/after revocation across in-scope paths with workers/caches holding old copies. Measure delayed-sync cases and inspect callback behavior. A working new token does not prove the old token has been invalidated.

### SA-REQ-06 — Dedicated Scope and Expiration for Exports and Temporary Copies

Export files containing SA-01/SA-02 must be restricted by tenant, dataset, and authorized downloader. In the example, download links expire **10 minutes** after issuance, while temporary and output files must be deleted within **60 minutes** after job completion. Link validity duration and file existence duration are two distinct conditions.

The download endpoint must enforce the defined authorization policy. An unguessable link does not allow skipping recipient checks; if capability links are used, specify what link holders can do, forwarding risks, and how to invalidate them per approved policy.

**Risk:** derived copies retaining data longer than needed or downloaded outside permitted scope.

**Acceptance:** test wrong tenant/recipient, exact expiration boundary, re-download attempts, and existence of temp/output files after deletion milestones. A "cannot download" response does not prove the file was removed from storage.

### SA-REQ-07 — Recovery Preserves Secrecy and Revocation State

Backup stores holding confidential data must have permissions and protection matching the content. Recovery roles may access only copies, keys, and configurations needed for authorized tasks, with corresponding audits.

Before reopening access or enabling integrations after recovery, verify data classification/permissions and reconcile secret states against the current authoritative source. Revoked tokens must not be reinstated merely because they exist in an old backup. Decryption keys still needed for archived data must remain usable with proper permissions in the selected recovery scenario.

**Risk:** copies disclosing data, lost keys preventing recovery, or recovery reopening terminated access.

**Acceptance:** restore a backup taken prior to a revocation into a verification environment; verify valid roles can read data, unauthorized roles are blocked, old tokens remain rejected, and integrations use only permitted versions. Document assumptions about the current state source and where usable keys reside.

## 6. Linking Requirements to Risks and Enforcement Points

An asset does not necessarily have only one requirement. An export may simultaneously require classification, read permissions, encryption, auditing, expiration, and deletion.

| Asset / Flow | Risk Scenario | Related Requirements | Planned Enforcement Points | Primary Evidence |
|---|---|---|---|---|
| Private quotes across tenants | Swapping object IDs or using another customer's export | SA-REQ-01, 02, 06 | API, data access, export job, download endpoint | Cross-tenant tests and file lifecycle checks |
| Token from vault to worker and ERP | Cached or old tokens keep exercising permissions | SA-REQ-02, 03, 05 | Secret store, worker, ERP verifier | Permission matrix and revocation measurements |
| Signing key usage requests | Authorized caller signs messages outside duties | SA-REQ-02, 04 | Key usage interface, business service, audit | Message-type/scope checks and usage trail |
| Integration errors and observability | Auth headers or customer data enter traces/logs | SA-REQ-03, 04 | HTTP client, error handler, telemetry collector | Synthetic values through error paths and payload inspection |
| Backups and recovery | Copies contain old secrets or lack required keys | SA-REQ-03, 07 | Backup store, key management, recovery workflow | Drills plus permission/secret-state checks |

Planned enforcement points must be updated to match real architecture. For example, if the result download path changes from an API to direct file-store access, re-evaluate permission and expiration enforcement rather than keeping conclusions from the old path.

The token management flow can be visualized across responsibilities as follows:

```mermaid
flowchart LR
    O["Policy owner confirms purpose and scope"] --> ISS["Issuance or version rotation"]
    ISS --> SEC["Secret store or management mechanism"]
    SEC --> W["Worker with authorized identity"]
    W --> ERP["Verifying and permission-enforcing party"]
    W --> AUD["Audit recording only needed references"]
    REV["Revocation decision"] --> SEC
    REV --> ERP
    BAK["Restore from old backup"] --> CHECK["Reconcile current state"]
    CHECK --> SEC
```

The revocation path must reach where secret acceptance is decided. Blocking the worker from fetching the token from the vault may stop new uses via the worker, yet a copied token can still be sent directly to the ERP if the ERP still accepts it.

## 7. Verifying Without Spreading More Secret Assets

### 7.1. Using Synthetic Values and Testing Within Scope

In authorized verification environments, a string clearly identifiable as test data can be used:

```text
Test value with no authentication validity:
SECRET_SENTINEL_FOR_TEST_ONLY_42

Permitted locations: Test inputs and designated synthetic secret zone
Prohibited locations: Routine logs, exported traces, artifacts, support tickets
Expected result: Full value absent from prohibited destinations
Substitute evidence: Synthetic reference ID and inspection results
```

Sentinel strings help locate leak paths, but you must test realistic input forms and error modes. A filter looking only for a field named `password` may miss tokens in another header, multi-line error bodies, or re-encoded data.

If a detection tool finds a secret, the report should state location, type, and remediation reference without printing the full value into test logs or broadly shared report files. Output from detection tools must also be managed.

### 7.2. Minimum Evidence Matrix

| Verification Area | Scenario | What to Observe |
|---|---|---|
| Classification | New file without policy owner, unauthorized downgrade request | Not published/shared outside permitted conditions; undecided items assigned |
| Data permissions | Matching/mismatching tenant, task, object, field | Content and copies stay within scope |
| Secret permissions | Matching/mismatching environment worker; ordinary administrator | Distinguish retrieving, using, issuing, and changing policy |
| Storage/release | Artifacts, configs, copies created through real flows | PROD secrets never placed in prohibited locations |
| Logs/traces | Success, error, timeout, retry, diagnostics | Secret values absent from prohibited sinks; audit retains sufficient references |
| Revocation | Consumer holds old token, direct call to verifier | Meets stop-acceptance deadline across defined scope |
| Export/deletion | Expired link, file remaining in store, temp files after error | Meets download permissions, expiration, and deletion conditions |
| Recovery | Old backup has revoked token and encrypted data | Old token not reopened; authorized roles still read recoverable data |

Zero findings from a single scan does not prove the system contains no secrets. Tools may not recognize all formats or inspect memory, history, or out-of-scope copies. Conversely, alerts require verification by asset type and context before drawing conclusions.

Evidence must tie to the verified configuration version, flow, and environment. Checking application logs does not cover ingress logs, monitoring tools, integration partners, or diagnostic data.

## 8. Handling Suspected or Confirmed Disclosure

### 8.1. Identify Consequence Type Before Acting

First determine which asset, version, effective permissions, or content was disclosed, since when, and what copies exist. Do not paste real values into broad chat channels to ask everyone to verify.

For tokens or keys capable of exercising permissions, take action to stop acceptance or restrict usage at the authoritative party while preserving evidence per incident procedures. Deleting a token from the code repo or current logs does not render an already copied copy useless.

For business information, rotating passwords or tokens only blocks certain subsequent access paths; it does not un-read content already viewed. Limit further spread, identify who handles impact mitigation, and notify contacts per organizational procedure.

### 8.2. Rotating a Secret Does Not Fix All Consequences

When a token leaks, rotation must accompany verifying the old token is rejected and reviewing actions taken during the exposure window. If a decryption key leaked alongside ciphertext, rotating the key only for new data does not protect old copies already exfiltrated.

For signing keys, review which versions recipients still trust and messages issued during the impact window. Do not assume all key types share the same revocation workflow; records must specify protocols and who owns trust decisions.

If rotation fails partway, fallback plans must not default to re-enabling a confirmed compromised secret. An approved plan is needed to protect both operational continuity and prevention of continued abuse.

### 8.3. Managing Copies After an Incident

Scope all appearance points: repository history, artifacts, logs, support tools, user machines, vendors, and backups. For each, define feasible actions, handling permissions, timelines, and control limits.

Do not promise all copies are deleted if only current copies were handled or only download links were broken. Unverifiable portions must be documented as limits and residual risks with an accountable decision-maker.

Copies retained for investigation or recovery are themselves assets needing management, with dedicated purpose, permission scope, and retention limits. The need to keep evidence does not justify leaving secrets indefinitely in ordinary shared storage.

## 9. Maintaining Classification Across the Development Lifecycle

Whenever adding data fields, integrations, reports, or observability tools, review related assets and paths. Changing just a few lines of logging configuration can create secret copies at a new destination.

Minimum role clarity requires:

- Data or policy owner confirms consequences and sharable scope.
- Service owner defines operations, integrations, revocation, and recovery.
- Development team enforces requirements along processing paths and provides needed observability points.
- Verification team collects evidence without replicating real secrets out of scope.
- Authorized decision-makers handle residual risks, exceptions, and review dates.

Exceptions such as using real data in testing or letting support view content must specify asset, recipient, purpose, controls, expiration, and approver. An "internal" label does not automatically justify every form of sharing.

Common mistakes to fix:

| Practice | Gap | Improvement |
|---|---|---|
| Labeling everything sensitive simply "secret" | Unclear what information or capability leaks and how to handle it | Record type, consequences, permission scope, and lifecycle |
| Managing values only inside the secret store | Misses logs, history, memory, artifacts, and copies | Trace normal, error, and recovery flows |
| Encrypting then downgrading classification | Ignores decryption permissions and plaintext copies | Maintain content policy, analyze keys and usability |
| Deleting value from code and concluding it is safe | Old copy can still authenticate or remain in history | Revoke at accepting party, handle copies, and check impact |
| Masking only when displaying logs | Value already reached storage or third parties | Block unauthorized data before transfer points |
| Letting admins read everything for support convenience | Permissions exceed need and blast radius is hard to contain | Separate read, use, policy management, and support duties |
| Restoring all secrets verbatim | Can reopen revoked secrets | Reconcile versions and current status before enabling service |

## 10. Applied Exercise and Handoff Checklist

A team adds a feature exporting quotes to files for sales staff to download. A worker calls the ERP with a PROD token, creates a temp file, uploads to a result store, and emails a link. On error, the HTTP library logs the entire request to aid diagnosis.

Perform the following:

1. List secret assets and newly created representations.
2. Distinguish consequences of leaking quotes from leaking the ERP token.
3. Write requirements for downloader permissions, tenant, temp storage, and link/file expiration.
4. Write error-logging requirements that remain diagnosable without logging tokens or out-of-policy content.
5. Describe how to prove the old token is no longer accepted by the ERP after revocation.
6. State what to check when restoring a backup containing expired files and a revoked token.

**Self-check hints:** email, temp files, result store, and logs are all transfer points needing classification. The token could be copied and used outside the worker, so removing it from configuration alone is insufficient. Link expiration, file deletion, and token invalidation each require separate conditions and evidence.

Before handing off requirements, verify:

- [ ] Confidential information and privilege-granting secrets have been identified.
- [ ] Basis exists for consequences, blast radius, and duration of value.
- [ ] Labels and copy rules are defined per organizational policy.
- [ ] Inventory has policy owners, references, and lifecycles, without real secret values.
- [ ] Data has been traced across processing, errors, logs, sharing, backups, and recovery.
- [ ] Read, use, decrypt, sign, and policy-management permissions are separated.
- [ ] PROD and non-production have appropriate identities, secrets, and data scopes.
- [ ] Revocation is measured at verifying/accepting parties with clear realistic bounds.
- [ ] Link lifetime, file existence, and copy handling are separate requirements.
- [ ] Verification evidence uses synthetic data or authorized scope and creates no new leaks.
- [ ] Recovery does not reopen old secrets while retaining keys needed for retained data.
- [ ] Exceptions and uncontrolled portions have accountable owners and review triggers.

Secret asset classification must lead to testable decisions: who may know or use it, where content may travel, how long copies exist, and how to terminate access when no longer appropriate. Those decisions form the basis for connecting confidentiality goals to risks, architecture, and test criteria throughout the development lifecycle.
