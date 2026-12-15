# Cryptographic Key Assets

## 1. Why Classify Keys as Dedicated Assets?

Cryptographic keys are inputs that determine authority to perform cryptographic transformations such as encryption, decryption, signing, signature verification, or message authentication. In a system, a key's value usually lies in the **power the key grants to its holder or an authorized service**. A tiny key in byte size can govern the ability to read millions of records or release a software update trusted by all customers.

Therefore, asset classification does not stop at recording "this is confidential data." Security requirements authors must be able to answer:

- What actions does the key permit, and across which data or system scope?
- Who administers the key, who invokes cryptographic operations, and who can extract key material?
- What happens if the key is disclosed, replaced, abused, or becomes unusable?
- Which mechanisms prevent, detect, and recover from each scenario?
- What evidence demonstrates those mechanisms work?

In the **Asset Classification** chapter, this lesson places cryptographic keys into the security requirements process: identifying assets, assessing impact, linking to threats, and defining test criteria. The ultimate goal is to turn "manage keys securely" into concrete, measurable, and verifiable requirements across design, implementation, and operations.

## 2. Defining Proper Boundaries for Key Assets

### 2.1. Key Material vs. Key Management Object

**Key material** is the actual cryptographic value used in operations. The **key management object** also includes identifier, version, algorithm, intended purpose, access policy, status, and lifecycle metadata.

For example, a logical name `orders-data-prod` may point to an active key. That key has multiple versions, where the newest encrypts new data and older versions remain needed to decrypt stored data. Logical name, key, and key version are not the same concept. If documentation records only the logical name without knowing which version data references, operations cannot assess the impact of destroying an old version.

A useful inventory has two levels:

- **Policy or key-class level:** general rules for session keys, data encryption keys, release-signing keys, and other classes.
- **Tracked-object level:** individual long-lived keys or versions with dedicated owners, data dependencies, usage history, and revocation plans.

Individual session keys lasting a few seconds need not be manually entered into an inventory table. However, generation, lifetime limits, usage scope, and memory handling of that session-key class must still be specified.

### 2.2. Components to Examine Alongside Keys

| Component | Role in Asset Classification | Attributes Requiring Attention |
|---|---|---|
| Symmetric secret keys | Shared for operations by design, e.g., data encryption or MAC generation | Confidentiality, integrity, purpose restriction, and usage scope |
| Asymmetric private keys | Decryption or signing, per scheme and granted purpose | Confidentiality, operation controls, revocability, or replaceability |
| Public keys | Signature verification, encryption, or key establishment per protocol | Integrity, authenticity, and accurate identity binding |
| Certificates and trust anchors | Bind identity to public key and decide who is trusted | Integrity, distribution source, validity period, and trust update mechanism |
| Root keys and key-derivation seeds | Can generate or protect many child keys | Large blast radius, isolation, and strict access controls |
| Backups, exports, and in-memory copies | Alternate paths to access or recover key material | Protection commensurate with original key, retention, and traceability |
| Policies, aliases, and version metadata | Define who can use which key under what conditions | Integrity, change management, and preventing redirection to unauthorized keys |

Public keys generally do not require secrecy yet remain critical assets. If an attacker replaces a public key used to verify updates with one they control, public-key secrecy is irrelevant; the issue is that the system trusted the wrong signing source.

Passwords, access tokens, and API keys can all be managed secrets. However, not every string called a "key" is a cryptographic key. An API key may merely be a credential for looking up permissions. Inventories must distinguish **authentication secrets**, **cryptographic material**, and **trust objects**, while recording dependencies among them.

## 3. Classifying by Purpose and Capability

No single "secret" label adequately describes every key. A payment-command signing key and a backup encryption key may both require secrecy, yet their risks, recovery criteria, and usage permissions differ greatly.

| Key Class | Protected Asset or Action | Typical Consequence on Abuse | Points to Capture in Requirements |
|---|---|---|---|
| Data Encryption Key — DEK | Record, file, or storage object content | Unauthorized reading of data within key scope | Data scope, decryption capability, and version dependencies |
| Key Encryption Key — KEK | Protects DEKs or other keys | Expands access across many data keys | Separation of wrap/unwrap permissions, dependency-tree analysis |
| Token-signing key | Issues tokens accepted by other services | Forging identities or permissions within trust scope | Signing permissions, allowed payload, verification key distribution |
| Software-signing key | Confirms release origin and integrity | Distributing unauthorized software under valid identity | Release approval, signing-service limits, and trust updates |
| Server certificate private key | Authenticates server in chosen protocol | Impersonation when protocol-required attack conditions hold | Issuance, usage permissions, certificate/key rotation |
| MAC key | Verifies message integrity and authenticity among key holders | Forging messages recipients believe valid | Identifying key-holder set and each party's MAC-creation capability |
| Backup encryption key | Keeps recovery-stored data confidential | Historical data exposure or loss of recoverability | Copy independence, key storage location, and recovery testing |
| Session keys, short-lived derived keys | Protects narrow-scope exchanges or operations | Data or permission exposure within corresponding session | Proper context derivation, lifetime, and post-use handling |

For shared-key MACs, any party holding enough key material to verify usually can also generate MACs. Do not specify "non-repudiation" based solely on MAC usage. Likewise, digital signatures support origin conclusions only when identity binding, key custody, and verification workflows are all trustworthy.

A useful design principle is **separating keys by purpose and trust domain**. Separating data encryption keys from token-signing keys prevents data-read permissions from granting identity-issuance capability. Separation by environment, tenant, or data domain must follow desired isolation and operational cost rather than assuming one shared key suffices.

## 4. Assessing Impact Across Multiple Dimensions

### 4.1. Confidentiality, Integrity, and Availability

For each key or key class, assess at least three dimensions:

1. **Confidentiality:** who can read data or perform actions if key material is obtained? Are previously stolen ciphertexts affected?
2. **Integrity and authenticity:** who can swap keys, change policies, alter aliases, sign without authorization, or cause the system to trust a wrong identity?
3. **Availability:** if the key, key service, or access permission disappears, which functions halt and which data cannot be recovered?

Never infer that losing a key affects only confidentiality. For data existing only in encrypted form, permanently losing all usable copies of the key can mean data loss. For signing systems, losing a private key can halt new releases while verifying old signatures may continue if public keys and needed verification info remain.

### 4.2. Blast Radius and Time

Impact also depends on:

- Number of tenants, environments, objects, and systems depending on the key.
- Role in the protection chain: root key, KEK, or single-object DEK.
- How long information must stay confidential and how long signatures must verify.
- Ability to export key material, invoke key-usage APIs, or change policies.
- Where copies reside: KMS, devices, process memory, backups, support tools.
- Ability to revoke usage permissions and speed of key rotation across dependent parties.

Classification level cannot be concluded solely from key length or algorithm name. A key using a sound algorithm can still be abused via overly broad API call permissions. Conversely, having a hardware protection device does not prove all requirements for authorization, signable content, and recovery are satisfied.

### 4.3. Business-Impact Classification Example

Suppose a platform stores customer profiles using a separate DEK per tenant and a shared KEK to wrap production DEKs.

| Asset | Prominent Impact | Conclusion for Requirements |
|---|---|---|
| Tenant A's DEK | Disclosure or inability to read A's data within version scope | Bind unwrap operations to tenant A's identity and context |
| Production KEK | Can affect multiple DEKs and multiple tenants | Requires strong admin controls, usage monitoring, and dependency-inventoried rotation plan |
| Public key verifying tokens | Replacement can cause services to accept forged tokens | Control distribution source and integrity of trusted key set |
| Release-signing private key | Can cause customers to trust malware-laced software | Separate from routine deployment permissions and bind signing to approved release process |

This is a scenario-based assessment, not a rule that KEKs always share the same level across all organizations. Wrapping scope and isolation architecture dictate actual impact.

## 5. Building an Inventory Profile for Requirements Specification

A key inventory should suffice to answer "where is this key used, who is accountable, and what depends on it" without containing the key material itself.

| Field | Question to Answer |
|---|---|
| Asset ID and version identifier | Which object is referenced; are logical keys and versions distinguished? |
| Purpose, key type, and operations | Is the key permitted to encrypt, decrypt, sign, verify, or wrap keys? |
| Business owner and operations unit | Who decides impact level, who operates, and who handles incidents? |
| Environment, tenant, and trust domain | Across what boundaries may the key operate? |
| Dependent data and systems | What does the key protect, and how does data reference versions? |
| Per-dimension impact levels | What are the consequences of disclosure, replacement, abuse, or loss? |
| Custody and exportability | Where does material reside; does it enter app memory or exports? |
| Identities and permissions | Who administers, who invokes operations, and who can alter policies? |
| Lifecycle | When created, activated, retired from new writes, retained, and destroyed? |
| Recovery and operational dependencies | What copies exist, who can open them, and which services/identities are needed to restore? |
| Requirements and evidence | Which requirement IDs, tests, logs, or records apply? |

The following example is an **illustrative profile template**, not configuration for a specific product. Values express decisions needed in specification:

```yaml
asset_id: KEY-ORDERS-KEK-PROD
purpose: wrap_and_unwrap_order_data_keys
environment: production
scope:
  data_domain: customer_orders
  tenant_binding: required_per_request
owners:
  business: order_platform_owner
  operations: key_operations_team
impact:
  disclosure: high
  unauthorized_use: high
  loss_of_access: high
custody:
  service: managed_key_service
  raw_key_export: prohibited
permissions:
  unwrap: orders_runtime_identity
  policy_change: key_policy_operator
  deletion_approval: two_distinct_approved_people
dependencies:
  data_key_catalog: order_encryption_version_index
  recovery_runbook: order_key_recovery_procedure
requirements:
  - KR-02
  - KR-03
  - KR-04
  - KR-09
```

Do not include real key values, key exports, or recovery secrets in this profile. Key identifiers and dependency links can also reveal system structure, so inventories still need appropriate read access controls.

## 6. Linking Key Architecture to the Threat Model

### 6.1. Envelope Encryption Example

In envelope encryption, data is encrypted with a DEK; the DEK is protected by a KEK. One implementation stores ciphertext alongside the wrapped DEK and KEK version identifier.

```mermaid
flowchart LR
    A[Application with service identity] -->|Unwrap request with context| K[KEK management service]
    P[Key policy and context binding] --> K
    S[(Ciphertext, wrapped DEK, key version)] --> A
    K -->|DEK per designed mechanism| A
    A -->|Decrypt data within permitted scope| D[Data serving the request]
    A --> E[Business and data-access logs]
    K --> L[Key-usage and admin logs]
```

This diagram illustrates the case where the application receives the DEK for processing. In that case, the DEK can appear in application memory even though the KEK never leaves the key service. Classification must follow the actual path of each key type; never generalize that "no keys ever leave the KMS."

Tenant context has protective value only when properly bound to the operation and checked by an appropriate policy or verification mechanism. A text field freely editable by the caller does not create tenant isolation on its own.

### 6.2. Attack Paths to Include in Specification

| Threat | Condition or Weakness | Consequence | Requirements to Derive |
|---|---|---|---|
| Stolen service identity | Leaked credentials or compromised workload execution rights | Legitimate API decryption calls for improper purposes | Restrict identities, assets, operations, context, and abuse detection |
| Reading DEK from memory or dumps | Overly broad diagnostics, error reporting, or host access | Exposure of data protected by the DEK | Restrict dumps, diagnostic contents, and DEK retention time |
| Changing key alias or policy | Single person holds overly broad admin privileges | Encryption redirection or expanded usage permissions | Change approval, separation of duties, and admin logging |
| Deleting or disabling keys | Operational error or sabotage | Data unreadable, service outage | Waiting periods, dependency checks, and permitted recoverability |
| Abusing signing service | Unexportable key yet overly broad signing API | Valid signatures for unauthorized content | Control both callers and signable content or workflows |
| Stealing key backups | Backup store weakly monitored | Bypasses primary system protections | Protect copies, separate permissions, and test recovery procedures |
| Swapping trusted public key set | Modified config or update channel | Accepts forged identities or signatures | Source authentication, integrity controls, and controlled trust updates |

Making a private key "non-exportable" reduces one key-material theft vector. It does not prevent all unauthorized signing or decryption calls. Thus, requirements must govern **key-usage permissions** alongside **access to key material**.

## 7. Translating Classification Results into Verifiable Requirements

### 7.1. Structure of a Requirement

A verifiable requirement should state: **target + mandatory behavior + applicability condition + constraint + acceptance evidence**. Each requirement should link back to assets and risks so testers understand why the constraint exists.

Insufficient example: "Keys must be well protected and rotated regularly." This fails to state which keys, who has permissions, when rotation occurs, or how old data is handled.

More concrete example: "For the production KEK of the orders domain, the system must reject unwrap requests from unlisted identities or with a tenant context mismatching the caller's permissions; integration tests must prove both cases are rejected before any data is returned."

### 7.2. Illustrative Requirement Set

Timeframes and thresholds below are **illustrative values for a hypothetical project** requiring risk-owner approval per business impact. They are not default values for every system.

| ID | Requirement | Acceptance Evidence |
|---|---|---|
| KR-01 | Prior to activating a long-lived production key, asset ID, owner, purpose, data scope, custody location, and loss/compromise handling procedure must exist. | Deployment records blocked when required fields are missing; activated key profiles complete. |
| KR-02 | Production KEKs must not be exported as raw material; any supported recovery export or copy path must be inventoried and separately approved. | Config and admin permission checks, plus testing export requests across relevant roles. |
| KR-03 | Only the designated orders workload identity may unwrap orders-domain DEKs; shared user accounts must not be used on application runtime paths. | Valid identity succeeds; other service identities, personal identities, and unauthenticated requests are rejected. |
| KR-04 | Decryption requests must bind to tenant derived from authenticated context; altering tenant fields in requests must not unlock reading another tenant's data. | Tests swapping tenant IDs, wrapped DEKs, and data objects; none return out-of-scope data. |
| KR-05 | Token-signing keys and data-encryption keys must have separate identifiers, purposes, and permission sets; data-decryption roles must not sign tokens. | Permission matrix and negative tests for out-of-purpose operations. |
| KR-06 | KEK policy changes and key destruction requests require approval from two distinct authorized people; the initiator must not self-complete both approvals. | Attempt self-approval and step bypass; all supported admin paths enforce the rule. |
| KR-07 | In production, every key-usage attempt and admin operation must emit an audit event with identity, key ID/version, operation, outcome, timestamp, and correlation ID; events must reach monitoring storage within 5 minutes. | Reconcile test calls of known outcomes against received events; measure latency and test alerting on collection loss. |
| KR-08 | Applications, logs, traces, error messages, and permitted diagnostics dumps must not contain raw key material or decrypted plaintext. | Use tagged test data to inspect operational outputs and error paths alongside dump configuration checks. |
| KR-09 | Recovery plan for decryption keys and order data must meet 60-minute RTO and 15-minute RPO, including links across data, key versions, and needed permissions. | Drill with real copies and approved recovery identities; measure time and verify readable data at recovery point. |
| KR-10 | After declaring suspected compromise of a token-signing key, block issuance with that version within 15 minutes and execute the approved plan for still-valid tokens. | Incident drill checking both issuers and verifiers, recording actual effective cutoff times. |
| KR-11 | When the key service is unavailable, requests requiring decryption must fail per specified behavior; never fall back to plaintext storage or shared default keys. | Key-service outage test verifying responses, transaction states, stored data, and alerts. |
| KR-12 | Permanently destroy a key version only after checking all retained dependencies, recovery copies, and verification obligations, with documented approval evidence. | Attempt destruction while dependencies remain; controlled system or workflow blocks it and logs rationale. |

For KR-07, specify event counting units on implementation: one API request may trigger multiple retries, and one business transaction may invoke multiple operations. Correlation IDs and attempt IDs enable accurate reconciliation. If the platform aggregates or emits partial events, design must add evidence at another layer or log the gap for risk treatment.

A verifiable requirement need not be enforced purely automatically by software. Approval workflows or drills may be required. However, evidence must show the workflow applies to actual execution paths and cannot be easily bypassed.

## 8. Specifying Key Lifecycles

### 8.1. States and Permitted Operations

Each system must define states by behavior because state names vary across products.

| Stage | Decisions to Specify |
|---|---|
| Creation or import | Is generation randomness fit for purpose; if imported, who may import and how is provenance verified? |
| Pending activation | Check profile, policy, trust domain, recoverability, and permissions before enabling use. |
| Active | Exactly which operations are allowed, by which identities, under what limits and logging? |
| Retired from new data or signatures | Block new encryption/signing with old version; specify whether decryption or verification continues. |
| Suspected or confirmed compromised | Contain, block dangerous operations, assess affected data and trusting parties. |
| Retained for remaining obligations | Retain decryption or verification capability for needed duration, restrict permissions, and monitor access. |
| Permanently destroyed | Handle copies and dependencies per approved scope; retain destruction evidence without secrets. |

Do not use a single "inactive" flag and assume all operations stop. For data encryption keys, stopping new encryption may still require allowing historical decryption. For signing keys, retiring a private key from new signing does not mean deleting the public key from every verification store.

### 8.2. Rotation and Re-Protecting Data

"Key rotation" can refer to several distinct actions:

- Creating a new version for new encryptions or signatures.
- Re-wrapping DEKs with a new KEK.
- Decrypting and re-encrypting data with a new DEK.
- Updating public key sets and overlap windows for verification.
- Updating certificates, identities, or key-reference configurations.

These actions are not equivalent. Creating a new KEK does not re-wrap all stored DEKs. Re-wrapping a DEK does not replace the DEK used to encrypt data. If a DEK was compromised, merely re-wrapping it with a new KEK does not restore data confidentiality. Likewise, rotating keys does not recover plaintext an adversary already read.

Rotation requirements must specify triggers, completion deadlines, target objects to migrate, progress tracking, error handling, and conditions to retire old versions. Key lifetimes should reflect type, usage volume, impact, environment, and applicable requirements rather than applying one cycle to every key.

Certificate lifetimes, active key-generation windows, and retention windows for verification or decryption are distinct milestones. Specifications must distinguish them to avoid outages when certificates expire or keys change versions.

## 9. Logging, Monitoring, and Limits of Evidence

Key-usage logs help answer "which identity requested what operation on which key, when, with what outcome." Admin logs trace creation, policy edits, alias swaps, disabling, and destruction.

An illustrative event might look like:

```json
{
  "event_type": "key_operation",
  "timestamp": "2026-01-12T08:30:00Z",
  "actor": "orders-runtime-prod",
  "key_id": "orders-kek",
  "key_version": "v7",
  "operation": "unwrap",
  "result": "denied",
  "reason_code": "scope_mismatch",
  "correlation_id": "req-example-001"
}
```

Events contain no key material, plaintext, or caller credentials. Identifier and context fields must also be minimized per investigative need, with access controls and approved retention.

Logs must be protected for integrity and against unauthorized deletion. Worthwhile anomalies to observe include spikes in decryption calls, usage outside known operational domains, repeated denials, permission changes, and key disabling or destruction.

However, a DEK-unwrap event does not prove every record read is audited. If an application caches the DEK in memory and decrypts multiple objects, the key service sees only calls made to it. Therefore, data-access traceability often requires combining logs from the application, data store, and key service.

Similarly, an operation outcome of "success" only proves the system accepted the request under current mechanisms. It does not prove business legitimacy if a valid identity was compromised.

## 10. Recovery, Compromise Handling, and Key Destruction

### 10.1. Recovery Must Include Permissions and Dependencies

Data backups alone are insufficient without corresponding keys and decryption permissions. Conversely, having keys without version metadata, wrapped DEKs, or needed configs can also render data unrecoverable.

A recovery plan must specify:

1. Which data, key material/objects, version info, and policies must be restored together.
2. How recovery identities receive permissions during primary system outages.
3. Which dependencies could cause deadlocks, such as recovery secrets encrypted with the very key currently inaccessible.
4. Whether copies are sufficiently independent of targeted failures, including region failures, permission errors, and admin mistakes.
5. How RTO, RPO, and post-recovery data checks are measured.

Do not apply the same backup strategy to every key type. Long-lived data decryption keys may require recoverability; session keys generally do not need long-term storage; backing up signing private keys must weigh the risk of increasing places capable of generating signatures. Base decisions on classified purpose and impact scenarios.

### 10.2. On Suspected Key Compromise or Abuse

Procedures must distinguish **key-material disclosure** from **abuse of operation permissions**. In the second case, key material may stay inside secure storage while data is decrypted or unauthorized signatures are created.

Decisions required in incident scenarios include:

- Which keys, versions, data, signatures, and trusting parties are in blast radius?
- Must identities be blocked, policies changed, signing halted, or keys disabled immediately?
- What containment preserves evidence while limiting unintended availability impact?
- Must keys be rotated, DEKs re-wrapped, data re-encrypted, or trusted key sets updated?
- What rules govern already issued tokens, signatures, or ciphertexts?
- Who decides residual risk acceptance and who confirms service resumption?

Rotating a token-signing key does not automatically invalidate old tokens. Outcome also depends on token lifetimes, key sets trusted by verifiers, and designed revocation mechanisms. Requirements must account for cache refresh lag and dependent services.

For historical signatures, post-incident evaluation depends on verification policies, signing-time information, and retained evidence. Do not naively prescribe "deleting the public key resolves all already created signatures."

### 10.3. Key Destruction and Cryptographic Erasure

Key destruction can support making encrypted data inaccessible, but only when every in-scope decryption path is addressed. Account for child keys, copies, exports, caches, recovery locations, and previously created plaintexts.

If one DEK is shared across multiple objects, destroying the DEK to erase one object impacts the remaining objects. Thus, key granularity must match the required erasure or isolation granularity. Asset classification design and data-deletion requirements directly depend on one another.

Do not promise "data is completely erased" merely from an alias-deletion event. An alias may just be a pointer while the underlying key object or version persists. Destruction evidence must state scope, effective time, copies handled, and conclusion limits.

## 11. Example Traceability from Asset to Test Criteria

Consider reading customer order records for tenant A. The application uses a service identity to obtain a DEK via a KEK, then decrypts data for an authorized request.

| Traceability Element | Content |
|---|---|
| Asset | `KEY-ORDERS-KEK-PROD`, tenant A's DEK, and related order data |
| Security goal | Read only data belonging to authenticated tenant and business permissions |
| Threat | Caller swaps tenant in request or uses B's wrapped DEK to fetch B's data |
| Risk | Cross-tenant order exposure even through a valid service |
| Requirements | KR-03, KR-04, KR-07, and KR-08 |
| Architectural decision | Derive tenant from authenticated identity; check permissions in app; bind cryptographic context to matching object and policy |
| Positive test | User in A with read permission on A's object receives exact content of A |
| Negative test | Changing tenant to B, swapping wrapped DEKs, or changing object reference all reject and return no unauthorized data |
| Operational evidence | Correlation ID connecting app access and key calls; denial events sufficient for investigation without secrets |

Testing must occur at each relevant boundary. Testing only the HTTP interface without checking key-service permissions can miss other identities able to decrypt directly. Testing only key policy can miss application bugs returning wrong plaintext after valid decryption.

For availability requirements, a specific test case is temporarily disabling the key in a controlled test environment. Acceptance criteria go beyond "an error appears" to verify no plaintext is saved to bypass the error, no out-of-policy fallback key is used, no false success is reported, and recovery proceeds per defined behavior.

## 12. Common Specification Mistakes

| Mistake | Why Insufficient | Specification or Design to Add |
|---|---|---|
| "All keys are top secret" | Ignores public-key integrity and decryption-key availability | Classify by purpose, impact, and trust domain |
| "Using KMS makes it safe" | Fails to specify API permissions, export paths, and policy-edit rights | Specify identities, operations, scope, conditions, and evidence |
| "Only administrators matter" | Applications may hold decryption or signing rights with wide impact | Inventory both admin permissions and usage permissions |
| "Periodic rotation handles old data" | Old versions, old DEKs, or old ciphertexts may remain unchanged | Specify creating new versions, re-wrapping, or re-encrypting |
| "Backing up keys to the same store is enough" | Same permission error, deletion, or region failure destroys both | Define failure domains and run real recovery drills |
| "Delete the key ASAP during an incident" | Can lose data or evidence and may not stop all abuse paths | Pre-define containment actions, destruction decisions, and recovery conditions |
| "Decryption logs prove every data read" | A DEK can be reused many times after one unwrap | Combine evidence from app, data store, and key service |
| "Unexportable keys cannot be abused" | Authorized callers can still invoke signing or decryption improperly | Bind operations to identity, context, and business workflows |

## 13. Expected Deliverables After Key Asset Classification

Deliverables go beyond a list of key names. For each key class and each individually managed long-lived key, learners should produce:

1. **Asset profile:** purpose, owner, scope, custody, copies, and dependency relationships.
2. **Impact assessment:** consequences of disclosure, replacement, abuse, or loss of access.
3. **Permission model:** separating administration, operation invocation, and key-material access.
4. **Lifecycle requirements:** creation, activation, rotation, historical retention, incident handling, and destruction.
5. **Acceptance criteria:** positive tests, negative tests, outage tests, and appropriate recovery evidence.
6. **Traceability links:** asset → threat → risk → requirement → architectural decision → tests and operational evidence.

When these deliverables are clear, the development team can evaluate a permission change, key rotation, or key destruction decision by concrete impact. That is how cryptographic key classification directly supports building security requirements across the system development lifecycle.
# Cryptographic Key Assets

## Lesson Objectives

In the **Asset Classification** chapter, cryptographic keys must be viewed as assets that govern the protection or usability of many other assets. A well-encrypted database can still be read if an attacker captures the decryption key. Conversely, losing a valid key can render data unrecoverable even when data backups remain intact.

This lesson belongs to security requirements design: moving from information security goals and threat models to concrete key requirements tied to architecture, accountable owners, and test evidence. After this lesson, learners can:

- Identify key material and key management components to include in an asset inventory.
- Classify keys by confidentiality, integrity, availability, blast radius, and recoverability.
- Specify requirements for authentication, authorization, storage, usage, logging, rotation, and key incident response.
- Write verifiable acceptance criteria instead of vague statements like "keys must be securely protected."

## 1. What Kind of Asset Is a Cryptographic Key?

### 1.1. Key Material and Its Role

A cryptographic key is an input value used by an algorithm to perform functions such as encryption, decryption, signing, or authenticity verification. Required protection depends on function and key type.

- **Symmetric key:** used in schemes where authorized parties hold the same secret, such as encrypting data or generating message authentication codes.
- **Private key:** the secret part of an asymmetric key pair, used per scheme purpose such as signing or decryption.
- **Public key:** the distributable part of a key pair. Its value generally needs no secrecy, yet binding the key to the right identity and purpose must be protected.
- **Root secret or derivation seed:** input used to derive other keys. If disclosed, many child keys can be compromised together.
- **Key Encryption Key (KEK):** a key used to encrypt or wrap other keys.
- **Data Encryption Key (DEK):** a key directly protecting data.

Digital certificates contain a public key and identity-binding information; certificates are not synonymous with private keys. Passwords, access tokens, and API tokens are also sensitive assets, though not automatically cryptographic keys. They can grant permission to invoke key-using services, so they still must be linked in the threat model.

### 1.2. A Key Asset Is More Than a Byte String

A useful classification examines both key material and the components determining who may use it:

| Component | Examples | Consequence When Control Is Lost |
|---|---|---|
| Key material | DEK, signing private key, root secret | Data reading, forgery, or loss of recoverability |
| Identifiers and versions | Key ID, version, alias | Selecting wrong key or unable to decrypt historical data |
| Usage policies | Decryption rights, signing rights, environment limits | Invalid identities still perform cryptographic operations |
| Trust relationships | Trusted public keys, certificates, trust store | Accepting attacker signatures or servers |
| Copies and recovery media | Key backups, copies in standby devices | Key exposure via recovery path or inability to recover |
| Lifecycle records | Owner, status, validity period | Expired, orphaned, or suspected compromised keys stay in use |
| Logs and alerts | Decryption events, permission changes, disabling | Failure to detect or investigate abuse |

Not all components must merge into one record, yet traceability links must exist. For example, a KEK profile must indicate which permission policy protects it, which DEK groups depend on it, and who is responsible for restoring when the key service experiences an outage.

## 2. Identifying Common Key Groups

| Asset Group | Purpose | Primary Risk | Requirements to Clarify |
|---|---|---|---|
| Customer-data DEKs | Encrypt databases, files, or backups | Data disclosure within key scope | Data scope, where plaintext key appears, recovery method |
| KEKs protecting DEKs | Wrap and unwrap DEKs | One leaked key can affect many datasets | Key-export limits, unwrap permissions, dependency links |
| Token-signing private keys | Sign authentication tokens or authorization assertions | Forging tokens accepted by the system | Who signs, signing scope, verification-key distribution, incident handling |
| TLS server private keys | Prove server identity in corresponding TLS configuration | Service impersonation when required attack conditions hold | Key storage, usage permissions, certificate renewal, and revocation |
| Certificate Authority keys | Sign certificates within a trust domain | Issuing forged certificates, spreading impact across systems | Role separation, strict controls, and replacement plan |
| Webhook HMAC keys | Verify message authenticity and integrity | Crafting messages with valid authentication codes | Which parties share the secret, partner scope, key transition |
| Software-signing keys | Confirm origin of software packages | Distributing malicious updates under publisher identity | Signing permissions, release workflow, supply-chain protection |
| Public keys and trust stores | Verify signatures or identities | Swapping trusted keys to legitimize forged objects | Integrity, distribution source, and update controls |

An HMAC key shared among multiple parties does not prove uniquely which key-holding party created a message. Do not assume all message authentication schemes provide the same level of creator evidence.

A system also should not reuse one key for all purposes simply because the algorithm allows it. Data encryption keys, token-signing keys, and test-environment keys need clear boundaries for purpose, environment, and usage permissions.

## 3. Classifying Keys by Security Impact

### 3.1. Assessing Confidentiality, Integrity, and Availability Separately

These three attributes answer different questions:

- **Confidentiality:** if the key value becomes known to unauthorized parties, which data or behaviors are affected?
- **Integrity:** if the key, version, policy, or key-to-identity binding is altered, what can the system falsely trust or misprocess?
- **Availability:** if the key cannot be used for a period, which services stop and which data becomes inaccessible?

Illustrative examples:

| Asset | Confidentiality | Integrity | Availability | Rationale |
|---|---|---|---|---|
| Sensitive-profile DEK | High | High | High if continuous profile reads are needed | Key leak exposes profiles; key loss can lose data |
| Access-token signing private key | High | High | Depends on token-issuance requirements | Leak or unauthorized use can forge tokens |
| Token-verification public key | Usually requires no value secrecy | High | High if continuous verification is needed | Swapping key can cause forged tokens to be trusted |
| KEK used for multiple datasets | High | High | Depends on all linked datasets | Impact spreads across multiple DEKs and recovery paths |
| Release-package signing private key | High | High | Tied to schedule and emergency-release capability | Signature abuse can affect many installers |

These levels are examples. Official labels must reflect organizational data, business logic, and impact thresholds. It cannot be concluded that all keys share the same availability level merely because they all require high security.

### 3.2. Assessing Blast Radius

Start with five questions:

1. Does a key protect one object, one customer, one service, or the entire system?
2. Does the key protect or derive other keys?
3. In which environments, regions, and systems is the key accepted?
4. After key rotation, how long before dependent parties stop trusting or using the old key?
5. If lost, do valid copies and a verified recovery procedure exist?

A KEK protecting thousands of DEKs usually has a larger blast radius than a DEK for a small object group. Yet a single DEK can remain critically important if it is the sole way to read non-regenerable business data.

Separating keys per customer can reduce blast radius on key compromise, but only when usage permissions, data paths, and customer contexts are also isolated. Creating many Key IDs while one application identity can decrypt all data still leaves a wide attack path.

### 3.3. Considering Both Abuse and Loss

Classification must cover at least three incident classes:

- **Key exposure:** unauthorized entities obtain key material.
- **Abuse of key-usage permissions:** entities cannot extract material yet can ask the key service to decrypt or sign on their behalf.
- **Loss of legitimate usability:** keys deleted, misconfigured policies, vendor outage, or unusable recovery copies.

Using a dedicated vault helps govern key material, yet does not stop a compromised application from invoking decryption operations its own identity is permitted to perform.

## 4. Creating a Traceable Key Asset Profile

A profile should answer "which key, protects what, managed by whom, used where, and recovered how." Common fields needed:

| Information | Content to Record |
|---|---|
| Identifiers | Stable Key ID, versions, and how aliases map to versions |
| Purpose | Data encryption, key wrapping, token signing, signature verification, or other specific purpose |
| Key type | Symmetric, private, public, or derived secret |
| Owners | Business accountable person/team and operations team |
| Scope | Services, environments, customers, datasets, and deployment regions |
| Impact classification | Confidentiality, integrity, availability levels with rationale |
| Custody location | Key management service, HSM, trust store, or approved location |
| Usage permissions | Authorized identities, allowed operations, and attached conditions |
| Lifecycle | Status, creation date, lifetimes per purpose, review schedule |
| Dependencies | Data, DEKs, KEKs, certificates, verifiers, and related backups |
| Recovery | Fallback plan, runbook reference, recovery targets, and drill history |
| Evidence | Policies, admin logs, test results, and risk references |

Concise profile example containing only management info:

```yaml
assetId: key-customer-document-kek-prod
keyReference: kms-reference/customer-document-kek
keyVersion: v3
purpose: wrap-document-dek
keyType: symmetric-kek
environment: production
businessOwner: customer-data-owner
technicalOwner: security-platform-team
protectedAssets:
  - encrypted-customer-documents
  - wrapped-document-deks
impact:
  confidentiality: high
  integrity: high
  availability: high
allowedOperations:
  document-service: [wrap, unwrap]
lifecycleState: active
recoveryProcedure: KEY-RECOVERY-02
riskReferences:
  - R-KEY-01
  - R-KEY-03
```

This is a descriptive model, not configuration syntax for a product. Asset documentation must not contain real key material. Use identifiers and versions for matching; for public keys, appropriate fingerprints may be added. Never put secret keys or secret-derived values into inventories merely for lookup convenience.

Even metadata can be sensitive because it reveals protection architecture and data scope. Restrict inventory read access per operational need.

## 5. Distinguishing Key Storage, Key Usage, and Key Administration

A requirement stating "only administrators may access keys" is insufficiently clear. Separate at least these permissions:

| Permission Group | Example Operations | Questions to Specify |
|---|---|---|
| Key usage | Encrypt, decrypt, sign, verify, wrap, unwrap | Which identity may perform which operation on which asset set? |
| Reading management info | View Key ID, version, status | What info is needed for operations and investigations? |
| Management changes | Edit policies, change aliases, enable, disable | Who can alter usage paths and what approval is needed? |
| Export or backup | Export key via permitted mechanism, create recovery copy | Is export permitted, in what form, and who can restore? |
| Destruction | Schedule deletion or permanently destroy | What data could be affected and how are accidental actions prevented? |

**Non-exportable** does not mean **unabusable**. A private key can stay completely inside a hardware protection device yet still be used to sign malicious content if signing-call permissions are too broad.

Designs commonly need:

- Dedicated service identities per environment and function.
- Usage permissions constrained by operation, asset, and verified context.
- Separation between lifecycle administrators and data-processing identities, commensurate with risk.
- Strong authentication for administration and extra controls on high-impact operations.
- Emergency procedures with time limits, justification, approval, and full logging.

Never treat a caller-submitted customer label as proof of authorization. Cryptographic context binding must accompany identity authentication, resolving the customer from a trusted source, and checking permissions in the application.

## 6. Key Lifecycles and Decisions Requiring Specification

### 6.1. Generating or Importing Keys

Requirements must specify suitable random generation sources, approved algorithms and parameters, key purpose, generation location, import method, and authorized actors.

When importing keys externally, protect generation, transfer, and cleanup of temporary copies. Landing in a secure key store does not make a key that leaked prior to import safe again.

For public keys, requirements focus on authenticating origin, binding the right identity, and preventing unauthorized substitution.

### 6.2. Activation and Usage

Before activation, a key must have an owner, usage scope, permission policy, and monitoring path. Allow use only for the registered purpose. The system must know which version produced ciphertext or signatures to handle data spanning multiple key rotations.

Do not assume the same key may be used for encryption, signing, and authentication codes. If the design uses key derivation, specify purpose separation and root-secret protection conditions.

### 6.3. Rotation and Transition

**Rotation** creates or activates a new key version. It does not automatically migrate old data to the new key, nor automatically invalidate the old key at all dependent parties.

Distinguish:

- When new data starts using the new version.
- Whether old data continues decrypting with the old version or must be migrated.
- How long old verification keys remain trusted for checking issued objects.
- When the old key may be retired and destroyed.
- Whether backups containing old data still require the old key.

Key lifetimes must be decided by purpose, risk, usage volume, algorithm properties, and operational capacity. A figure like "90 days" has meaning only when tied to context and transition criteria; it is not a universal rule for every key.

### 6.4. Retirement, Revocation, and Handling Suspected Compromise

A key can be retired from creating new ciphertexts while still permitting historical decryption via a controlled path. States and allowed operations must be clearly defined, avoiding confusion between "not used for new data" and "all operations forbidden."

When suspecting key compromise or abuse, coordinate:

1. Restrict or block the affected usage path.
2. Identify related versions, data, signatures, and identities.
3. Issue replacement keys and update policies, apps, and verifiers.
4. Migrate data or invalidate issued objects per scenario.
5. Preserve logs and assess potentially disclosed or forged info.
6. Destroy keys only after handling necessary dependencies and retention decisions.

Issuing a new key does not restore confidentiality to information already read. Rotating a signing key also falls short if verifiers still trust the compromised key and accept objects created by it.

### 6.5. Retention and Destruction

Key destruction must account for active data, backups, standby copies, exports, and temporary copies. Deleting an alias or application record does not prove key material was destroyed.

If using key destruction as part of cryptographic erasure, prove remaining keys do not allow recovering data in the erasure scope. Copied plaintext, exported keys, or surviving DEKs elsewhere alter that conclusion.

## 7. Architectural Example: Envelope Encryption for Customer Documents

Suppose a service storing sensitive documents must encrypt data and support recovery from backups. A design might use envelope encryption:

```text
Service identity + document permissions
                 |
                 v
        Document processing service
           |              |
           |              +-- calls key service with authenticated identity
           |                             |
           |                             v
           |                         Protected KEK
           |                             |
           +-- DEK in memory <--- unwrap DEK when authorized
                 |
                 v
       Encrypt/decrypt document content

Data store saves:
- Ciphertext and encryption scheme metadata
- Wrapped DEK
- KEK reference and version
- Document-bound context per design
```

On writes, the app generates or receives a DEK via the designed mechanism, encrypts the document, and stores the DEK wrapped. On reads, the app checks document permissions before unwrapping the DEK and decrypting. This describes the flow, not instructions to implement custom cryptographic algorithms.

Architectural questions to clarify:

- Can the KEK be exported in plaintext; if not, which interfaces and permissions enforce that?
- Where does plaintext DEK appear, for how long, and can it enter heap dumps, core dumps, swap, or logs?
- How is metadata binding data to customers and keys verified?
- Are tampered ciphertexts, swapped DEKs, or wrong contexts detected and rejected?
- When the key service has an outage, which read/write paths are affected, and what approved fallbacks exist?
- Do backups include sufficient ciphertext, wrapped DEKs, key references, and ability to use the right keys for recovery?

Authenticated associated data in encryption schemes can help detect context swapping if properly designed. It does not decide whether the caller may access the document, and associated data itself is not automatically kept confidential.

When rotating a KEK, only DEKs may need re-wrapping if design and mechanisms support it; re-encrypting all content is not automatically required. When a DEK leaks, merely re-wrapping that same DEK with a new KEK does not remove decryption capability from someone already holding the DEK. Assess replacing the DEK and re-encrypting affected data instead.

## 8. Translating Risks into Measurable Requirements

### 8.1. Specification Formula

A verifiable requirement should contain:

> Target and applicability condition + mandatory behavior + measurable limit + acceptance evidence.

Insufficiently clear example:

> Keys must be stored securely and rotated periodically.

Clearer example:

> For the KEK protecting production documents, the key management system must reject any request to export plaintext key material. The service identity may only wrap and unwrap DEKs within granted scope; every permission or key-state change must be recorded in the audit logging system.

This requirement still ties to deployment configuration, identity sets, test scenarios, and time targets when relevant.

### 8.2. Illustrative Requirement Set for the Document Service

Time thresholds below are **assumptions of a learning scenario**, not mandatory levels for every system. Business and information security owners must approve real thresholds before treating them as commitments.

| ID | Related Risk | Security Requirement | Acceptance Criteria |
|---|---|---|---|
| KEY-REQ-01 | R-KEY-01: KEK material exposure | Production KEKs must reside in an approved key management mechanism providing no plaintext export function for application or ordinary operational identities | Config checks and attempts across in-scope identities fail to extract plaintext KEK; collect evidence from the key management mechanism |
| KEY-REQ-02 | R-KEY-02: out-of-scope decryption | Each environment uses distinct identities; production DEK unwrap permissions are granted only to declared services and scopes | Test identities, unauthorized identities, and out-of-scope requests are rejected; valid cases still succeed |
| KEY-REQ-03 | R-KEY-02: cross-customer access | Document read paths must resolve customer from authenticated session and verify permissions before requesting DEK unwrap | Customer A user cannot read B's documents when swapping IDs, metadata, or context params across test cases |
| KEY-REQ-04 | R-KEY-03: side-channel DEK exposure | Plaintext DEKs must not be written to logs, traces, config stores, or temp files; diagnostic settings must limit capturing memory containing DEKs | Inspect success, error, and diagnostic outputs using test data; no tagged DEK detected in in-scope outputs |
| KEY-REQ-05 | R-KEY-04: unauthorized permission edits | Adding unwrap rights, permitted-mechanism exports, or destroying critical keys requires two independent approvers; initiator cannot self-approve completely | A single identity cannot complete sensitive operations; positive and negative workflow tests have linked logs |
| KEY-REQ-06 | R-KEY-05: missing audit trail | All in-scope policy, status, and key-usage operations emit audit events with principal, Key ID/version, operation, outcome, time, and correlation ID | Test cases reconcile completely against logs; error and denial paths also emit proper events without key material |
| KEY-REQ-07 | R-KEY-05: slow detection | Alerts when production KEK policy grants unwrap rights to unlisted identities must reach on-call channels within 5 minutes of the test event | Measure event time and alert receipt time; verify content suffices to identify the key and change |
| KEY-REQ-08 | R-KEY-06: flawed key transition | After activating KEK v4, new data must use v4 within at most 15 minutes; old data and backups within retention must remain recoverable per policy | Inspect data created before, during, and after cutover; read version references and execute recovery of old data |
| KEY-REQ-09 | R-KEY-07: key or key-service outage | Decryption paths must not fall back to storing or returning plaintext sensitive data out of policy when keys are unreachable; failures must be controlled | Simulate disconnect and permission denial: requests fail cleanly, writing neither keys nor plaintext to fallback paths |
| KEY-REQ-10 | R-KEY-07: unrecoverable data | For failure-tolerant region-loss scenarios, priority datasets and key usability must recover within 60-minute RTO; acceptable data loss is 15-minute RPO | Drill from real copies in isolated environment including identities, policies, and keys; measure time and recovered data point |
| KEY-REQ-11 | R-KEY-08: slow isolation of compromised key | For supported token-signing keys, after approved incident command, verifiers must stop accepting tokens using affected keys within 10 minutes | Test tokens signed by revoked key across all registered verifier groups, including key-caching cases |
| KEY-REQ-12 | R-KEY-09: accidental destruction or lingering copies | Prior to permanently destroying a KEK, perform dependency inventory, KEY-REQ-05 approvals, and evidence of handling in-scope data and backups | Workflow blocks destruction while readable dependencies remain; valid destruction has sign-off and managed-copy handling evidence |

Do not interpret a zero-finding scan for keys as absolute proof that no copies exist in memory. For restricting plaintext DEKs, combine design checks, diagnostic configuration, and defined execution paths. If the platform cannot guarantee immediate memory wiping, specifications must accurately state actual capabilities.

Requirements for KEKs, DEKs, and signing keys need not be implemented with identical mechanisms. They share traceability from risks to acceptance criteria while having distinct operational approaches.

## 9. Specifying Logging and Safe Observability

### 9.1. Recording Sufficient Detail for Investigation

A key-management or usage event typically needs:

- Calling identity and needed authentication context.
- Key ID, version, or related asset identifier.
- Requested operation, outcome, and appropriate reason code.
- Timestamp from a managed time source.
- Request correlation ID to match application logs with key-service logs.
- Approval info for additionally controlled administrative operations.

Never log key material, valid tokens, decrypted data, or sensitive details in error messages. A document name or context parameter can also hold sensitive data; log only necessary fields with appropriate protection.

For public keys cached at verifiers, not every local verification triggers a call to the key service. Logging requirements must specify which layer provides evidence, avoiding expectations on a log source that cannot observe that action.

### 9.2. Protecting the Logs Themselves

Logs are assets tied to keys and require:

- Appropriate write and read permissions; key-using apps must not freely edit or delete evidence.
- Integrity protection, retention policies, and query mechanisms.
- Monitoring for log-collection outages and alert latency.
- Ability to correlate events during investigations without needing to recover secret keys from logs.

Log retention periods must reflect investigative needs, data policies, and applicable obligations. Do not apply a single default number to every event type.

## 10. Key Recovery Tied to Data Recovery

### 10.1. Having Data Copies Is Not Enough

A successful recovery typically requires all of these simultaneously:

1. Ciphertext and encryption-scheme metadata.
2. Wrapped DEKs or architectural equivalents.
3. The right KEK or ability to perform appropriate unwrap operations.
4. Version references and links between data and keys.
5. Identities, permission policies, networking, and configs needed for recovery.
6. Authorized operators and procedures.

Missing any essential element can render backups unusable. A key-configuration backup is not necessarily a key-material backup; a data backup does not necessarily include key usability in a standby region.

**RTO** is the service recovery time target; **RPO** is the acceptable data-loss target, typically expressed as a time interval. Define start and end measurement points, datasets, and applicable scenarios. Time to restore keys, permissions, and identities must be included in corresponding tests.

### 10.2. Do Not Back Up All Key Types the Same Way

For long-retention data decryption keys, losing the key can mean losing the data, so recovery paths are usually critical requirements.

For signing keys, backing up private keys must weigh forgery risks and operational needs. In some designs, issuing a new signing key and updating verifiers is preferable to restoring an old private key. Public keys and related evidence may still need retention to verify historical data.

Every key copy must have protection matching the original key. A KEK strictly protected in the primary system yet kept in an uncontrolled file backup creates an easier attack path.

## 11. Verifying Requirements Across the Development Lifecycle

Tests must bind to requirement IDs and risks rather than merely checking "is encryption enabled?".

| Stage | Verification Question | Evidence |
|---|---|---|
| Design | Are keys, owners, dependencies, and trust boundaries identified? | Asset inventory, flow diagrams, threat model, architectural decisions |
| Build | Do code and configs inadvertently contain keys or overly broad permissions? | Code, configuration, and permission-policy inspection results |
| Functional testing | Do encrypt, decrypt, sign, or verify behave properly per purpose? | Positive cases with test data and known key versions |
| Rejection testing | Are wrong identities, wrong customers, wrong purposes, or invalid keys blocked? | Negative test cases and corresponding logs |
| Transition | Do old data, new data, caches, and dependent parties behave properly during key rotation? | Transition results verifying timeline milestones |
| Recovery | Are backups readable when primary systems and normal permissions are unavailable? | Drill records and RTO, RPO measurements |
| Response | Are suspected compromised keys isolated and replaced within committed bounds? | Drill scenarios, handling times, and dependent-party test results |

Also test these scenarios:

- Operators allowed to view metadata yet barred from decryption.
- Test identities attempting to use production KEKs.
- Valid users swapping document IDs to access another customer's data.
- Tampered ciphertext, wrapped DEK, or context.
- Disabling an old version while dependent historical data remains.
- Key provider returning errors or audit logs stopping forwarding.
- Forged tokens signed with a revoked key still presented to caching verifiers.

Use dedicated test keys and test data. There is no need to copy production keys into test environments to prove a design requirement.

## 12. Practical Scenario: Token-Signing Key Compromise

A system uses a private key to sign access tokens. The public key is cached by multiple services. Operations rotates the signing key immediately upon detecting suspected compromise, yet fails to update trust rules at verifiers. Tokens signed by the old key continue being accepted for hours.

### Asset and Risk Analysis

- Directly affected assets are the private key and signing permission.
- Related assets are the trusted public key set, verifier caches, token-validation policies, and user identities.
- Business risk is attackers minting tokens with forged permissions and using them while the old public key remains trusted.
- Remaining limit covers sessions or tokens already exchanged into other authenticated states; changing the key list does not automatically terminate all sessions.

### Translating into Requirements

A complete specification must state:

1. Verifier scope must be registered and have an owner.
2. Upon compromise revocation, all verifiers must enforce rejecting the affected key within committed time.
3. Cache refresh or state-distribution mechanisms must be tested even when a verifier loses connectivity.
4. Policies for existing tokens, created sessions, and reissuing credentials must be defined.
5. Evidence must include test results for tokens using revoked keys, update logs, and exact timestamps each party began rejecting.

This scenario demonstrates that a public asset can still govern security outcomes. Public keys need not be hidden, yet the list of trusted keys and when trust stops must be tightly controlled.

## 13. Common Specification Errors

| Phrasing or Decision | Problem | Correction |
|---|---|---|
| "All keys are top secret" | Misses difference between private-key secrecy and public-key integrity | Classify each attribute separately with rationale |
| "Storing in KMS is safe enough" | Fails to address abuse of granted operations | Specify identities, operations, scopes, and monitoring |
| "Rotating keys finishes handling compromise" | Old keys, old data, or verifiers may still be affected | Have response plans and transition tests per asset type |
| "One key for all environments" | A test incident can spill into production | Separate keys, identities, and permissions per environment |
| "Data backups are enough" | May lack keys, versions, or recovery permissions | Drill reading data from backup sets and real key paths |
| "Log keys for easier debugging" | Logs become a secret-leak source | Log only identifiers and necessary management info |
| "Deleting alias means key destroyed" | Key material or versions may still exist | Verify destruction and inventory copies, dependencies |
| "Rotating KEK fixes all DEK leaks" | Leaked DEK still decrypts corresponding data | Replace DEK, handle ciphertexts, and assess exposed data |
| "Separate Key IDs already isolate customers" | Invocation rights and document checks may still be overly shared | Verify both app authorization and key-operation permissions |

## 14. Self-Check Exercises

### Exercise 1: Asset Classification

An application has a DEK for backups, a KEK protecting DEKs, a private key signing tokens, and a public key distributed to verification services.

For each asset, record:

- Purpose and owner.
- Impact levels for confidentiality, integrity, and availability.
- Consequences of disclosure, replacement, and loss of usability.
- Dependent assets or systems.

**Hint:** public keys may not require secrecy yet still need high integrity. KEKs must be assessed alongside the scope of DEKs they protect. Decryption keys must be reviewed alongside how long backups must remain readable.

### Exercise 2: Writing Measurable Requirements

Rewrite the statement:

> The system must protect keys and recover quickly on error.

A satisfactory answer must specify key type, dataset, permitted identities, behaviors to reject, incident scenario, time targets, and measurement method.

**Hint:** split into key-usage authorization requirements and recovery requirements. Each requirement needs dedicated acceptance criteria linked to risks and owners.

### Exercise 3: Distinguishing Key Rotation from Incident Remediation

A document group's DEK was disclosed. Operations re-wraps the DEK with a new KEK and declares the documents safe.

**Suggested answer:** re-wrapping does not change the disclosed DEK. Assess replacing the DEK and re-encrypting affected data, handling copies and access rights, and determining whether data was read. Re-encryption does not retract information an attacker already obtained.

## 15. Output Template When Classifying a Key Asset

Upon completing design, learners should produce a concise profile with traceability links:

```text
Asset:
  KEK protecting customer documents in production.

Goal:
  Only authorized services unwrap DEKs.
  Data within retention remains recoverable on primary-region loss.

Classification:
  Confidentiality: high.
  Integrity: high.
  Availability: per document service recovery objectives.

Risks:
  R-KEY-01: unauthorized KEK exposure or export.
  R-KEY-02: abuse of DEK unwrap permissions.
  R-KEY-07: inability to restore decryption path.

Architectural decisions:
  KEK inside approved key management mechanism.
  Identities and permissions separated per environment.
  DEKs stored wrapped with KEK version reference.
  Recovery path includes keys, identities, and policies.

Requirements:
  KEY-REQ-01, KEY-REQ-02, KEY-REQ-06, KEY-REQ-09, KEY-REQ-10.

Evidence:
  Tests rejecting export and unauthorized access.
  Key-usage and management-change logs.
  Recovery drill for dataset together with DEK unwrap capability.

Owners:
  Data owner and key platform management team.

Acceptance conditions:
  Criteria for each requirement are met.
  Residual risk has an accountable reviewer.
```

Cryptographic key asset classification is complete when protection-level decisions have led to concrete requirements for each usage, management, and recovery path, backed by appropriate evidence to verify those requirements.
