# Data Tokenization – Reducing Direct Access to Sensitive Information

**Data tokenization** is the technique of replacing a sensitive data value with a **representative code (token)** so systems that do not need to view the original value can still reference, route, or process portions of a workflow. Instead of spreading phone numbers, emails, national IDs, or payment details across every service, a system can keep original values inside a **protected zone** and pass controlled tokens to components that only need an object reference.

For example, a delivery platform has many components: orders, dispatch, warehousing, notifications, customer support, and statistics. Most services only need to know **which order belongs to which recipient**, without storing full phone numbers. A dedicated service managing contact channels can store the original number and return tokens to the remaining services. When sending a notification is genuinely needed, an authorized system invokes an approved operation rather than distributing phone numbers to every consumer.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, tokenization is an **access minimization** measure: after inventorying and classifying data and defining purposes, sharing scope, and necessity, we reduce how many people and services can read sensitive information directly. It must work alongside **masking, collection limits, retention, deletion, and protecting logs, copies, and test data** throughout the entire lifecycle.

> **Core point:** A token holds no magic power. It only reduces risk when issuance, scoping, storage, and especially **detokenization permissions** genuinely narrow access to original values.

## 1. What Problem Does Data Tokenization Solve?

Suppose `contactPhone` is copied from `customer-service` to `delivery-service`, `notification-service`, `analytics-service`, queues, caches, and logs. Every copy increases the number of places requiring authorization, secret protection, personnel controls, and deletion once purpose ends.

**Tokenization** changes that pattern: full values are governed in a dedicated system; other services process tokens or invoke task-specific APIs to complete workflows.

| Before tokenization | After properly designed tokenization |
| --- | --- |
| Multiple databases store full emails/phones | Original values stay centralized in controlled storage; others hold tokens if needed. |
| Events carry full contact details | Events primarily carry references or clearly scoped tokens. |
| Support staff directly view all phone numbers | UI renders masked values; only roles with valid purpose view full values. |
| Analytics joins on real emails | Can use scope-permitted tokens, or less detailed aggregated data. |
| Messaging job receives both phone number and template | Dedicated service sends by token, limiting exposure of raw numbers. |
| Every copy must store and delete many sensitive attributes | Fewer copies of raw data; tokens, mappings, and remaining copies still require governance. |

**The primary goal is reducing access**, not multiplying how many systems can join identities via a universal code. Creating one static token used enterprise-wide allows multiple services to track a person even without seeing their phone number.

## 2. Tokenization vs. Hashing, Masking, and Encryption

The term "token" is easily confused with other mechanisms. Specifically, "token" here means a **data surrogate**, not a language-model lexical token or an API authentication access token.

| Technique | Nature | Recoverability of original data | Risks/limitations |
| --- | --- | --- | --- |
| **Data tokenization** | Replaces value with token backed by controlled mapping or transform | Possible depending on architecture; some designs do not support reversal | Tokens can allow linking or be resolved by over-privileged services. |
| **Masking** | Hides part of a value on display or restricted copy | Original may still exist elsewhere | UI masking does not remove raw data from APIs, DBs, or logs. |
| **Redaction** | Removes/blacks out content from derived copies | Unrecoverable from properly redacted copy without another source | PDFs, images, OCR, and metadata may retain unremoved layers. |
| **Encryption** | Transforms data with cryptographic algorithms and keys | Decryptable with valid key | Does not automatically restrict who has decryption rights; requires key and access governance. |
| **Hashing** | Generates a digest from data | In principle irreversible directly, yet guessable | Low-entropy emails/phones can be dictionary/brute-force guessed; static hashes enable linking. |
| **Pseudonymization** | Replaces or separates direct identifiers so linkage requires extra info | Re-linkable via additional information | Not automatically anonymization; mapping tables and keys must be protected. |
| **Anonymization** | Processes so individuals are no longer identifiable under applicable criteria | No longer re-identifiable within required thresholds | Cannot be self-declared solely from tokenizing, masking, or hashing. |

**Tokenization is often a form of pseudonymization**, depending on design and context. Even if a token looks like a random string, it can link multiple transactions of the same individual or be resolved back to original data. Therefore it typically still requires classification and governance under data protection policies.

### When Not to Create Tokens

If a service only needs **monthly processed order counts**, tokenizing every email so that service can continue tracking customers is excessive. Using aggregation and stripping personal data from the flow is better minimization. When looking up original values or linking records is unnecessary, consider **dropping identifiers at the consumer** instead of tokenizing everything.

## 3. Components of a Tokenization System

A common design comprises:

| Component | Responsibility | What must be protected |
| --- | --- | --- |
| **Sensitive data source** | Supplies values permitted for collection/processing | Verify source, purpose, and necessity before accepting. |
| **Tokenizer / token service** | Issues tokens within approved namespaces and scopes | Input validation, authorization, anti-abuse on token creation. |
| **Token vault** | Stores token ↔ original data mappings (in vault-based architectures) | Narrow access, encryption, key management, auditing, backups, deletion. |
| **Token registry / metadata** | Stores scope, owner, purpose, expiry, version, status | Avoid exposing registries capable of linking users. |
| **Detokenization gateway** | Verifies who may receive original values | Actor, action, purpose, recipient, field, environment, result limits. |
| **Consumer** | Processes tokens for authorized functions | Never request plaintext when tasks only need references. |
| **Policy decision point** | Decides whether to issue/resolve/share tokens | Policy version, authoritative label sources, and context. |
| **Audit/monitoring** | Records actions, error rates, anomalies, lifecycle | Minimal metadata logs; never store sensitive inputs or outputs. |

Not every architecture has an explicit token vault. Some **vaultless** designs use keyed cryptographic transformations; they carry distinct operational characteristics and risk surfaces. Never assume every mechanism marketed as tokenization offers the same anti-linkability or retrieval controls.

## 4. Access-Minimizing Tokenization Flow

~~~mermaid
flowchart TD
    A["Authorized collection channel"] --> B["API verifies necessity, purpose, and permissions"]
    B --> C["Token service in protected zone"]
    C --> V["Vault stores raw data + mapping, encrypted and access-restricted"]
    C --> T["Returns token + scope metadata"]
    T --> O["Order service stores token only"]
    T --> Q["Minimal event/queue DTO"]
    Q --> D["Delivery service uses token"]
    Q --> N["Notification service uses token"]
    D --> G["Gateway performs authorized action"]
    N --> G
    G --> P{"Valid actor + purpose + action + scope?"}
    P -->|No| X["Deny, minimal audit"]
    P -->|Yes| V
    V --> Z["Return minimal value or execute task inside trusted zone"]
    Z --> L["Audit without raw data"]
    V --> R["Verified retention, revocation, and mapping deletion"]
~~~

**Acting instead of disclosing** is usually preferable to detokenizing for every consumer. For instance, `notification-service` sends a command "send notification via `contactToken`" to the gateway; the gateway forwards to a valid delivery channel without ever returning the full phone number to `notification-service`.

If a service must detokenize, it must prove **why it must read the original value** and bound duration, returned scope, recipient, inspection permissions, and ability to store new copies.

## 5. Token Types: Random, Deterministic, and Scoped

Do not choose token generation purely for short or memorable strings.

| Type | Property | Considerations |
| --- | --- | --- |
| **Random opaque token** | Unpredictable code carrying no raw data itself | When stable references are needed within a bounded scope. |
| **Deterministic token** | Same input and parameters/scope yield same token | Supports joins/dedup, yet increases linkability. |
| **Scoped token** | Token depends on tenant, consumer, purpose, or domain | Reduces ability for systems to join data beyond purpose. |
| **Rotatable token** | Can issue new surrogates and govern old mappings | When mitigating leaks or changing scope. |
| **Time-bound token** | Valid only during a specific window or workflow | For short transactions or limited retrieval rights. |
| **Format-constrained token** | Formatted to fit legacy systems | Must evaluate code space, guessability/collisions, and format assumptions. |

### Random Tokens

Tokens can be generated via cryptographic random generators with sufficient entropy, uniqueness checks, and vault-stored mappings. **Never generate sensitive tokens from sequential integers, raw timestamps, or predictable strings.** Random tokens prevent guessing raw values from syntax, yet do not automatically eliminate all linking or API abuse risks.

### Deterministic Tokens

Using the same token for an email across multiple systems lets partners spot records belonging to the same subject without knowing the email. This may be needed for an approved join purpose, yet introduces **linkability** and tracking capability. Bound scopes or use distinct tokens per domain/purpose.

### Scoped Tokens

For instance, the same underlying contact point can map to:

~~~text
support-service:      tok_support_opaque_A
delivery-service:     tok_delivery_opaque_B
external-processor:   tok_partner_opaque_C
~~~

Values are illustrative. In real designs, never rely on string prefixes to enforce permissions: **scope and permissions must be verified from trusted server-side metadata**, not merely from client-passed tokens. Cross-scope mapping, if any, must be controlled and backed by business justification.

## 6. Deciding Which Fields Warrant Tokenization

Tokenization is itself a data processing activity. Before adopting it, establish:

1. Does the original data truly need to be collected, or can it be **dropped altogether**?
2. Does the consumer only need a **reference, status, or check**, or genuinely the full value?
3. Is the same token needed across multiple transactions, or should tokens vary by scope?
4. Which category and sensitivity does the data hold per policy?
5. Who may tokenize, look up, detokenize, rotate, and revoke?
6. Can services finish tasks via dedicated APIs without ever receiving plaintext?
7. How long will tokens and mappings be retained, and under which retention triggers?
8. When users modify/delete info or purpose ends, may old tokens still be used?

| Data or need | Solution to consider | What to avoid |
| --- | --- | --- |
| Service only needs to know orders share a recipient | Scoped contact token or opaque reference | Copying email/phone into every table. |
| Sending delivery notifications | Token-based send API on authorized service | Returning phone numbers to every notification worker. |
| Counting daily orders | Identifier-free aggregation | Issuing stable per-person tokens just to count. |
| Displaying contact channel to staff | Masked view and separate reveal rights if truly needed | Frontend receiving plaintext and hiding via CSS. |
| Card/payment data | Appropriate provider tokenization and approved scope | Inventing custom token strings and assuming payment compliance. |
| API access token leaked in logs | Scrub secrets from logs and run incident response | "Tokenizing" a leaked access token without handling the underlying secret. |

For payment systems, evaluate provider requirements and applicable standards/regulations with appropriate specialists. Never claim an arbitrary tokenization setup automatically confers compliance certification.

## 7. Detokenization: The Most Critical Permission Boundary

**Detokenization** is the operation of returning or reusing the original value from a token. This is typically the highest-risk point: if anyone can invoke the detokenization API, tokenization becomes merely an indirect lookup layer without meaningfully shrinking data exposure.

A detokenization decision must evaluate all conditions:

| Condition | Example questions |
| --- | --- |
| **Identity** | Which user or service is requesting; is it authenticated? |
| **Authorization** | Does this principal hold rights to read the original field or only to use the token? |
| **Purpose** | Is the current task sending a notification, handling an assigned support case, or something else? |
| **Resource ownership** | Does the token belong to a customer/order/ticket within the actor's allowed scope? |
| **Recipient** | Which service/person/partner will receive the output? |
| **Field scope** | Is the full value needed, or only a masked/status portion? |
| **Token scope** | Does the token match the tenant, domain, environment, and issued purpose? |
| **Lifetime/status** | Is the token still active, or revoked/expired for deletion? |
| **Request context** | Is it anomalous, rate-limited, or requiring extra approval? |
| **Policy version** | Does the current policy permit this action? |

### Separating Operation Privileges

Do not grant one `TOKEN_ALL` privilege allowing every service to create tokens, list mappings, detokenize, bulk export, and delete arbitrarily.

| Illustrative privilege | Permitted task | Bounds |
| --- | --- | --- |
| `TOKEN_CREATE` | Create token from valid data for defined purpose | Approved data types and sources only. |
| `TOKEN_RESOLVE_MASKED` | Receive masked value or status metadata | Must not infer full plaintext across multiple calls. |
| `TOKEN_USE_FOR_ACTION` | Instruct gateway to act on original data | Never returns plaintext to consumer. |
| `TOKEN_DETOKENIZE` | View original value within approved scope | Privileged right, audited, purpose- and result-bounded. |
| `TOKEN_REVOKE` | Revoke links or token usage rights | Must not mistakenly delete records under retention obligations. |
| `TOKEN_ADMIN` | Administer policies and mappings | Separation of duties, privileged monitoring. |

Someone authorized to view a token code in logs **must not automatically have permission to retrieve the original value**. Likewise, a service permitted to send messages may only need to trigger the send action without receiving the phone number.

## 8. Designing Tokenization APIs Without Exposing Raw Data

An illustrative API can split into three endpoint or action types:

1. **Create token:** executed inside an authorized internal boundary after verifying the raw data is permitted.
2. **Use token:** executes business operations by reference, returning no plaintext when unneeded.
3. **Detokenize:** privileged action with extra permission/context checks and safe logging.

### Example Token Issuance

~~~json
{
  "purposeRef": "DELIVERY_CONTACT",
  "tenantRef": "tenant-17",
  "scopeRef": "delivery-service",
  "fieldType": "PHONE",
  "sourceRecordRef": "contact-point-opaque-8"
}
~~~

When an original exists in the SoR, it is better to pass an **authorization-checked `sourceRecordRef`** to the authorized service rather than re-sending the phone number in the request. If plaintext must be accepted initially, the collection endpoint must be separate, tightly controlled, and keep raw values out of access logs.

### Example Token-Only Response

~~~json
{
  "tokenRef": "tok_delivery_opaque_B",
  "tokenType": "CONTACT_POINT",
  "scopeRef": "delivery-service",
  "purposeRef": "DELIVERY_CONTACT",
  "status": "ACTIVE",
  "vocabularyRef": "DATA_LABELS@2.0",
  "sensitivity": "CONFIDENTIAL"
}
~~~

### Example Task API Returning No Raw Number

~~~json
{
  "action": "SEND_DELIVERY_NOTICE",
  "tokenRef": "tok_delivery_opaque_B",
  "orderRef": "ORD-204",
  "templateRef": "DELIVERY_DELAY_NOTICE",
  "purposeRef": "DELIVERY_CONTACT"
}
~~~

**Client-supplied `purposeRef` or `scopeRef` fields are merely request inputs**, not proof of authorization. The server must validate against principal, order, contact channel, policy, and authoritative data sources. Bound templates, recipients, and notification content so a "send by token" API cannot become a spam or info-leak vector.

## 9. Token Vault and Source Data Controls

When using vault-based tokenization, the vault concentrates risk and must be governed commensurately.

### Design Requirements

- **Partitioning:** by tenant, environment, and business scope; avoid unnecessary shared mappings.
- **Authorization:** only specific services or flows may write raw values or read mappings; operators do not read plaintext by default.
- **Encryption:** protect data at rest and in transit; manage and rotate keys per proper procedures.
- **Never log secrets:** request bodies, errors, exceptions, traces, and audits must exclude original data.
- **Rate limiting and detection:** detect abnormal detokenize volumes or token enumeration.
- **High availability and incidents:** design operations never to widen permissions in degraded mode.
- **Backup/restore:** vault backups hold sensitive values and need permissions, retention, and post-restore reconciliation.
- **Data lineage:** know which source data a mapping serves and which consumers hold tokens.
- **Retention/deletion:** when purpose or obligations end, mappings and copies are dispositioned verifiably.

**A centralized vault does not automatically mean safe by default.** It reduces the number of plaintext-holding spots, yet becomes an attractive target. A token service incident can impact many workflows; segment access, enforce permission guardrails, detect anomalies, and prepare recovery plans.

## 10. Vaultless Designs, Formats, and Predictable Token Risks

Some systems use keyed transformations to generate tokens without storing per-value mapping tables. This option can fit certain architectures, yet requires specialized cryptographic and key-usage assessment.

### Key Distinctions

1. **No vault does not mean no secrets:** keys, configurations, or detokenization services remain sensitive assets.
2. **Format-preserving transformations** can produce outputs resembling raw numbers, yet are not inherently safe against guessing, linking, or replay.
3. **Low-entropy inputs** such as phone numbers, postal codes, or birth dates should not simply be hashed directly and called secure tokens.
4. **Short guessable tokens** can be enumerated if lookup APIs lack authorization and rate limits.
5. **Deterministic outputs** enable cross-system record matching even when the raw value cannot be reversed.

Never invent custom cryptographic algorithms for tokenization. When using cryptographic mechanisms, rely on reviewed designs and libraries, proper key management, threat modeling, and adequate testing. Predictable values—especially paired with APIs returning distinct responses for valid vs. invalid tokens—leak information via guessing.

## 11. Metadata and Policies for Scoped Tokens

A tokenization system needs sufficient metadata to enforce policies without copying raw values into other catalogs. The YAML below is an **illustrative structure**, not direct product configuration.

~~~yaml
dataTokenizationPolicy:
  policyId: CONTACT_TOKENIZATION
  version: "2.0"
  ownerRole: data_security
  businessPurposeRefs:
    - DELIVERY_CONTACT
    - SUPPORT_RESPONSE
  labelVocabularyRef: DATA_LABELS@2.0
  sourceOfRecordRef: contact-service

  tokenNamespaces:
    - id: DELIVERY_CONTACT_TOKENS
      scopeBy: [tenant, consumer, purpose]
      tokenKind: RANDOM_OPAQUE
      sourceCategory: CONTACT_DATA
      sensitivity: CONFIDENTIAL
      resolutionActions:
        - SEND_APPROVED_MESSAGE
      allowPlaintextReturn: false

    - id: SUPPORT_REVEAL_TOKENS
      scopeBy: [tenant, assigned_ticket]
      tokenKind: RANDOM_OPAQUE
      sourceCategory: CONTACT_DATA
      sensitivity: CONFIDENTIAL
      resolutionActions:
        - RESOLVE_MASKED
        - REVEAL_WHEN_APPROVED
      privilegedRevealPolicyRef: SUPPORT_CONTACT_REVEAL

  vault:
    encryptionPolicyRef: SENSITIVE_VAULT_ENCRYPTION
    accessPolicyRef: TOKEN_VAULT_ACCESS
    auditPolicyRef: TOKEN_USAGE_AUDIT
    backupPolicyRef: TOKEN_VAULT_BACKUP

  lifecycle:
    tokenRetentionPolicyRef: CONTACT_TOKEN_RETENTION
    mappingRetentionPolicyRef: CONTACT_SOURCE_RETENTION
    revokeOnSourceDeletion: true
    revokeOnPurposeEnd: true
    reconcileCopiesPolicyRef: TOKEN_LINEAGE_RECONCILIATION

  enforcement:
    denyUnknownToken: true
    denyCrossTenantResolution: true
    denyCrossScopeResolution: true
    requireAuthorizedPurpose: true
    requireFieldLevelAuthorization: true
    rateLimitPolicyRef: TOKEN_RESOLUTION_RATE_LIMIT
    logMode: METADATA_ONLY

  reviewTriggers:
    - new_consumer
    - new_purpose
    - new_sensitive_category
    - cross_border_recipient
    - source_record_changed
    - data_retention_changed
~~~

References only have meaning when backed by real registries, decisions, and enforcement. For example, `revokeOnSourceDeletion` is a policy requirement; it **does not prove tokens and copies were disabled or deleted**. For records with retention obligations, appropriate action may be restricting access and processing scope rather than immediately deleting every mapping.

### Catalog Metadata for a Token

~~~yaml
tokenAsset:
  tokenRef: tok_delivery_opaque_B
  tokenNamespace: DELIVERY_CONTACT_TOKENS
  sourceAssetRef: contact-point-opaque-8
  tenantRef: tenant-17
  consumerRef: delivery-service
  purposeRef: DELIVERY_CONTACT
  sourceCategory: CONTACT_DATA
  sensitivity: CONFIDENTIAL
  vocabularyRef: DATA_LABELS@2.0
  createdAt: "2026-11-30T09:00:00Z"
  lifecycleState: ACTIVE
  retentionPolicyRef: CONTACT_TOKEN_RETENTION
  tokenPolicyRef: CONTACT_TOKENIZATION@2.0
  lineageRef: DELIVERY_CONTACT_TOKEN_COPIES
  lastReviewedAt: "2026-11-30T09:05:00Z"
~~~

`tokenRef`, `sourceAssetRef`, and `tenantRef` can all aid record linking and are not automatically PUBLIC. Catalogs need separate metadata read permissions and must never store real contact values.

## 12. Pseudocode Example: Safe Token Issuance and Usage

The pseudocode below emphasizes authority checks and avoiding raw data returns. It does not replace real implementations of authentication, encryption, transactions, replay protection, or error handling.

~~~text
function issueContactToken(actor, contactPointRef, consumerRef, purposeRef):
    assertAuthenticated(actor)
    contact = trustedContactSoR.getAuthorizedRecord(actor, contactPointRef)
    assertApprovedPurpose(actor, purposeRef, contact)
    assertAllowedConsumerAndScope(actor, consumerRef, purposeRef, contact.tenant)

    token = secureRandomOpaqueToken()
    while trustedVault.hasCollision(token):
        token = secureRandomOpaqueToken()

    trustedVault.storeMapping({
        tokenRef: token,
        sourceRef: contactPointRef,
        scope: { tenant: contact.tenant, consumer: consumerRef,
                 purpose: purposeRef },
        encryptedValueRef: trustedVault.protect(contact.value),
        policyRef: "CONTACT_TOKENIZATION@2.0",
        status: "ACTIVE"
    })

    safeAudit("TOKEN_CREATED", token, purposeRef, consumerRef)
    return { tokenRef: token, scopeRef: consumerRef }

function sendNoticeUsingToken(actorService, tokenRef, orderRef, templateRef):
    assertAuthenticatedService(actorService)
    order = trustedOrders.getAuthorizedOrder(actorService, orderRef)
    mapping = trustedVault.getTokenMetadata(tokenRef)

    if mapping is null or mapping.status != "ACTIVE":
        deny("UNKNOWN_OR_REVOKED_TOKEN")
    if mapping.scope.tenant != order.tenant:
        deny("TENANT_SCOPE_MISMATCH")
    if mapping.scope.consumer != actorService.identity:
        deny("CONSUMER_SCOPE_MISMATCH")
    if mapping.scope.purpose != "DELIVERY_CONTACT":
        deny("PURPOSE_SCOPE_MISMATCH")
    if not trustedPolicy.canSendNotice(actorService, order, mapping, templateRef):
        deny("NOT_AUTHORIZED")

    trustedNotificationGateway.sendFromVault(
        tokenRef, approvedTemplate = templateRef, orderRef = orderRef
    )
    safeAudit("TOKEN_USED_FOR_NOTICE", tokenRef, orderRef, templateRef)
    return { status: "ACCEPTED" }
~~~

In practice, it is unnecessary to store multiple `encryptedValue` copies for the same contact point: the vault can keep **one controlled original** and multiple scoped mappings/tokens. Specific designs depend on availability, consistency, deletion requirements, and inter-service authentication.

In delivery scenarios, possessing `orderRef` does not prove an actor may contact the recipient. Check order state, task scope, frequency limits, and appropriate templates. Tokens must never serve as **substitute authentication** bypassing business authorization checks.

## 13. Linkability and Re-Identification Risks

Tokenization reduces direct access to raw values yet can still allow recognizing activities belonging to the same subject.

### Easily Linkable Scenarios

| Design | Risk | Mitigation |
| --- | --- | --- |
| One token across all services | Links shopping, support, delivery, and ad behavior | Per-purpose/consumer tokens or omit identifiers when unneeded. |
| Deterministic token from email/phone | Cross-record token comparison | Bound scopes and evaluate join necessity. |
| Token paired with order ID and timestamp | Linkability with external data | Reduce metadata, restrict log access, limit exports. |
| API responds differently when token exists | Enumeration and membership inference | Check permissions first, normalize responses, rate-limit abuse. |
| Analytics keeps cross-source mappings | Can reconstruct personal profiles | Limit purpose, avoid global mappings, use aggregation. |
| Logs hold tokens with IP addresses and userIds | Individual tracking even without plaintext | Minimize logs, restrict permissions, enforce retention. |

**Tokens can still constitute personal-related data**, particularly when a party can access mappings, combine sources, or track event sequences. Never automatically downgrade labels from CONFIDENTIAL to PUBLIC solely by replacing emails with tokens.

### Tokens Are Not Automatically "Anonymous IDs"

Suppose a dataset retains only customer tokens, delivery locations, and purchase timestamps. Even without names/emails, event sequences can identify or infer personal activity when combined with external sources. Evaluate the **specific derived dataset and recipient** before calling data anonymized.

## 14. Tokens in APIs, Message Queues, Caches, and Logs

A major benefit of tokenization is reducing plaintext across distributed systems, yet tokens themselves have lifecycles and risks.

| Location | Appropriate design | What to watch out for |
| --- | --- | --- |
| **API responses** | Return only tokens or masked values per permissions | Frontend still receives full plaintext in hidden fields and masks visually. |
| **Events/queues** | Scoped tokens and minimal business info | New consumers misuse tokens or DLQs hold expired codes. |
| **Caches** | Cache references/metadata when needed with TTL and invalidation | Post-detokenize plaintext cached unprotected or unpurged. |
| **Search indexes** | Do not index raw values when references suffice | Snippets, OCR outputs, search filters still carry sensitive data. |
| **Analytics** | Aggregate before sharing; tokens for joins only when justified | Static tokens enable out-of-purpose tracking. |
| **Access/debug logs** | Log actions, outcomes, `policyRef`, and carefully assessed `tokenRef` | Logging tokens like passwords; leaking tokens alongside unchecked APIs. |
| **CSV/PDF exports** | Export-scoped tokens or de-identified copies where appropriate | Global tokens let files join easily with outside sources. |
| **External partners** | Partner-scoped tokens, processing contracts, expirations | Partners detokenize out of purpose or retain past expiry. |

### Minimal Audit Example

~~~json
{
  "event": "token_action_evaluated",
  "action": "SEND_APPROVED_MESSAGE",
  "tokenRef": "tok_delivery_opaque_B",
  "purposeRef": "DELIVERY_CONTACT",
  "principalRef": "notification-worker",
  "policyRef": "CONTACT_TOKENIZATION@2.0",
  "decision": "ALLOW",
  "correlationRef": "req-078"
}
~~~

Never log plaintext, keys, OTPs, or secrets. If a token itself grants broad usage rights or can be replayed, **even `tokenRef` must be restricted or replaced with a safer audit reference**. Audits require separate retention and permissions, never public by default.

## 15. Token Lifecycle: Issuance, Usage, Revocation, and Deletion

Tokenization is sustainable only when both tokens and mappings are governed.

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> ACTIVE: Purpose and scope approved
    REQUESTED --> REJECTED: Insufficient rights / unneeded
    ACTIVE --> ROTATING: Rotate code per policy
    ROTATING --> ACTIVE: New code issued and consumers synced
    ACTIVE --> REVOKED: Usage rights revoked
    ACTIVE --> EXPIRED: Permitted duration elapsed
    REVOKED --> DISPOSITION_REVIEW: Assess mapping and copies
    EXPIRED --> DISPOSITION_REVIEW: Assess mapping and copies
    DISPOSITION_REVIEW --> RETAINED_UNDER_HOLD: Valid hold/obligation
    RETAINED_UNDER_HOLD --> DISPOSITION_REVIEW: Lift hold / review
    DISPOSITION_REVIEW --> DISPOSED: Disposition targets and verify
    REJECTED --> [*]
    DISPOSED --> [*]
~~~

### Token Revocation Differs from Deleting Original Values

- **Revocation:** Prevents a token from continuing to be accepted or resolved within a scope.
- **Detokenization disabled:** Blocks returning original values while mappings may persist for obligations/lifecycle.
- **Mapping deletion:** Removes the token ↔ original value link in the vault per policy.
- **Source deletion:** Deletes or dispositions originals in the SoR and relevant copies.
- **Copy cleanup:** Handles tokens/originals exported to caches, events, indexes, files, partners, or backups.

Deleting mappings stops vault resolution yet **does not delete every record, log, or previously detokenized data**. Conversely, deleting tokens at consumers while leaving plaintext in many places fails to minimize access effectively.

### Rotation and Idempotency

When rotating tokens, an overlap period may exist where old and new tokens both operate. Define transition windows, backward mapping rules, consumer permissions, replay prevention, and post-revocation state. For issuance APIs, retries must not spawn uncontrolled duplicate copies; use task- and scope-bounded idempotency.

## 16. Retention and Deletion by Purpose, Not Token Appearance

A token may look meaningless yet still link to personal data. Retention of tokens and mappings must establish:

1. **Authoritative source and owner:** Which contact record, and who manages it?
2. **Processing purpose:** Does the token serve delivery, support, payments, or statistics?
3. **Ongoing need:** Is the order open, ticket closed, relationship ended, or token expired?
4. **Retention policy and triggers:** Duration per record class and obligations, never inferred from sensitivity.
5. **Valid holds:** Must any mapping or evidence remain retained?
6. **Destinations:** Consumer tokens, vault mappings, detokenized plaintext, indexes, logs, backups, and vendors.
7. **Disposition actions:** Revoke, block permissions, delete mappings, minimize metadata, or delete copies per policy.
8. **Evidence:** Per-destination status, failed tasks, exceptions, and approved decisions.

For example, when a customer changes phone numbers, evaluate whether old tokens remain valid for in-flight orders. Never notify the old number because a consumer cached an old token or a retry job re-ran. Nor delete needed historical records without checking related obligations/cases.

### Backup and Mapping Recovery

Token vault backups may hold raw data, mappings, and history. When restoring old snapshots:

- Never automatically re-activate `REVOKED`/`EXPIRED` tokens.
- Reconcile deletion/update/revocation decisions occurring after the snapshot timestamp.
- Preserve permissions, tenant partitions, and protection labels matching restored data.
- Document exceptions if backups do not support immediate per-mapping deletion.
- Ensure only authorized services invoke detokenization during recovery.

Never claim tokens and mappings vanished from all backups without evidence or matching snapshot lifecycle policies.

## 17. Cases Where Tokenization Is Insufficient

| Scenario | Why it is insufficient | Additional controls |
| --- | --- | --- |
| Every service can detokenize | No remaining boundary narrowing access | Policy gateway, purpose/field authorization, restrict reveals. |
| Consumer receives token, immediately detokenizes, and saves plaintext | Sensitive copies still proliferate | Prefer action APIs, ban unneeded plaintext storage, check logs/caches. |
| One static token used across purposes | Easy cross-service data linking | Scoped tokens, purpose-specific references, aggregation. |
| Token has predictable structure | Vulnerable to enumeration or lookup abuse | Sufficient entropy, non-derivable from raw, auth/rate limits. |
| Vault lacks deletion policy | Original identifiers kept indefinitely | Source/purpose-based retention, cleanup, auditing. |
| Authentication access token leaked | Data tokenization does not handle leaked auth secrets | Prevent logging, evaluate revoking/rotating keys or auth tokens. |
| Payment data subject to special requirements | Not every tokenization setup meets those requirements | Architecture/scope certified per applicable standards. |
| Tokenized analytics data retains detailed profiles | Re-identifiable from behavioral sequences | Reduce dimensionality, aggregate, assess linkability risk. |

**Layered controls:** reduce collection → classify and define purpose → tokenize when references are needed → protect vault and detokenization → constrain APIs/events/analytics → govern full-lifecycle retention/deletion. Never use tokenization as an excuse to skip any preceding or succeeding layer.

## 18. Testing Tokenization and Real Access Reduction

A system is trustworthy only when tested across happy paths, error paths, and cross-service behavior.

| Test case | Expected result |
| --- | --- |
| **Consumer lacking detokenize rights** | Receives no plaintext; no bypass via logs/indexes/caches. |
| **Service authorized to send notices** | Sends through gateway without receiving full phone numbers. |
| **Cross-tenant token** | Cannot resolve another tenant's token even when knowing the string. |
| **Cross-purpose token** | `DELIVERY_CONTACT` token cannot be reused for `MARKETING`. |
| **Unknown or revoked token** | Denied or handled cleanly without leaking mappings in error messages. |
| **Token guessing / bulk enumeration** | Rate-limited, anomaly alerted, no membership leakage. |
| **Retry token creation** | Creates no redundant mappings beyond idempotency policy. |
| **Rotation with queued messages** | Consumers handle states properly without resurrecting revoked tokens. |
| **Frontend masked view** | Browsers receive no plaintext via hidden fields or SDKs. |
| **Logs/tracing on vault errors** | Never record contact values, keys, or raw requests/responses. |
| **Exporting tokenized data** | No out-of-purpose global tokens; separate permissions and retention. |
| **Source contact changes** | Tokens/consumers updated or invalidated per rules, avoiding misdirected notices. |
| **Valid deletion request** | SoR, mappings, tokens, and copies processed per policy; clear exception states. |
| **Restore vault backup** | Does not re-enable legitimately revoked tokens/metadata. |
| **Test environment** | Uses synthetic data and fake mappings; no production vault copies without exceptions. |
| **Unknown label/policy version** | Never auto-grants detokenization or treats tokens as PUBLIC. |
| **Models/analyzers using tokens** | Receive only task-needed fields; no out-of-scope raw mapping lookups. |

### Useful Metrics

- Number of services **authorized to read plaintext** before vs. after implementation.
- Percentage of workflows completed **without returning raw data to consumers**.
- Detokenization counts by purpose, principal, field, and outcome without logging plaintext.
- Count of tokens/mappings missing valid owners, purposes, or retention.
- Counts of denied cross-tenant, cross-scope, unknown token, and enumeration attempts.
- Count of plaintext copies remaining in events, caches, logs, analytics, or exports.
- Rate of revoked tokens still accepted by consumers or resolvable.
- Remediation and reconciliation time for mappings/copies upon valid requests.
- Rate of restore tests confirming revoked tokens do not reactivate.

**Do not measure success by total tokens generated.** A system generating many tokens while still replicating plaintext across every service may carry equal or greater risk than before.

## 19. Scenario Exercise: Reducing Recipient Phone Number Visibility

An e-commerce platform has the following flow:

~~~text
customer-service:
  customerId, name, email, phone

order-service:
  orderId, customerId, shippingAddress, phone

delivery-service:
  orderId, driverId, shippingAddress, phone

notification-service:
  phone, messageTemplate, status

analytics-service:
  orderId, customerId, phone, deliveryStatus

shared-logs:
  requests/responses across services, some containing phone

backup-and-test:
  production snapshots and test copies
~~~

Security wants to **reduce the number of services able to read full phone numbers**, while still enabling contacting recipients for delivery. Analytics only needs successful delivery rate statistics by region. One team member proposes using **the same static token for email and phone across every service** and letting any service call the detokenization API because "the real numbers are no longer visible in databases."

### Tasks

1. Map the **before/after data map** of tokenization and identify where `phone` is genuinely required.
2. Define how to issue **scope/purpose** for tokens and which services should **use actions instead of detokenizing**.
3. Identify risks of using one global token and opening the detokenization API to every service.
4. Design policies for creating, using, revealing, revoking, and deleting tokens.
5. Propose minimal API/metadata contracts and safe logging practices.
6. Handle customer phone changes, order completion, token leaks, and restoring old backups.
7. Select tests and metrics proving actual plaintext exposure decreased.

### Reference Solution Guidance

**Task 1 – Data map.** Keep `phone` in the authoritative contact source and places truly required by business workflows. `order-service` can store `contactPointRef`; `notification-service` invokes send commands by token; `analytics-service` uses delivery status and coarsened regions, needing neither `phone` nor stable user tokens.

**Task 2 – Scope.** Issue tokens scoped by tenant, purpose, and consumer. Delivery tokens must not automatically work for advertising. For couriers, consider an intermediary contact API if supported; reveal numbers only with approved business basis and policy.

**Task 3 – Risks.** A global token lets parties join profiles across delivery, support, and analytics; an open detokenization API nullifies access reduction. The set of people/services authorized to read originals must be narrowed and monitored.

**Task 4 – Permissions.** Separate `CREATE`, `USE_FOR_ACTION`, `RESOLVE_MASKED`, `DETOKENIZE`, and `REVOKE`. Verify actor, order ownership, purpose, duration, tenant, and recipient; log decisions without plaintext. Guessed or cross-tenant tokens must never serve as proof of authority.

**Task 5 – API.** Pass `tokenRef` and `orderRef` instead of `phone`; the gateway executes the task inside the protected boundary. Metadata records `policyRef`, category, scope, and expiry without placing real contacts into events/traces. When display is needed, prefer masked values with controlled reveals only.

**Task 6 – Lifecycle.** When `phone` changes, invalidate or update mappings cleanly for active flows; when purpose ends, revoke and apply retention/hold/deletion per policy. On token leaks, assess misuse potential, scope, detokenize activity, and rotation/revocation. On restore, prevent old tokens from reactivating out of scope.

**Task 7 – Verification.** Measure services storing plaintext `phone`, detokenize counts, ability to send messages via tokens alone, cross-tenant/cross-purpose tests, failure behavior, retries, value-free logs, caches/indexes/exports, and backups/tests. If analytics still receives `phone`, the minimization goal has not been met.

## 20. Common Mistakes

| Mistake | Why it is wrong | Remediation |
| --- | --- | --- |
| Tokenized means anonymous data | Mappings or activity linkability remain | Continue classifying and governing by content/context. |
| Same token enterprise-wide for easy joins | Enables cross-purpose tracking | Scoped tokens or drop identifiers when unneeded. |
| Tokens in every API make it safe | Broad detokenization still leaks plaintext | Action APIs, purpose/field authorization, auditing. |
| Generating sequential tokens | Predictable or enumerable | Unpredictable random tokens, authz checks, rate limits. |
| Hashing emails directly makes safe tokens | Emails are guessable; static hashes link | Choose threat-model-appropriate mechanisms; avoid raw hashes. |
| Frontend masking means no plaintext | JavaScript may still receive raw values | Omit plaintext when unneeded; mask at trusted source. |
| Holding a token grants data read rights | References do not replace authorization | Verify actor, resource, purpose, scope, and state. |
| Revoking token deletes all data | SoR, old detokenized copies, logs, backups remain | Data maps, retention, per-target disposition, reconciliation. |
| Centralized vault is inherently safe | Vault becomes a concentrated risk target | Partitioning, encryption, tight permissions, monitoring, backups. |
| Test data needs no labels | Production copies still carry sensitive data | Prefer synthetic data; never auto-downgrade classification. |
| Tokenization replaces collection minimization | Excess data was still collected and vaulted | Verify necessity prior to issuing tokens. |
| Tokens can be kept forever | Tokens can still relate to individuals | Retention by purpose, record class, and obligations. |
| Missing API version drops labels | Can accidentally widen detokenize access | Unknown labels/policies require safe fallbacks. |
| No plaintext logged means token logs need no protection | Tokens can trace back to data or link people | Restrict access, retention, and keep audit content minimal. |

## 21. Self-Assessment Checklist

- Can I distinguish **data tokenization**, API auth tokens, and NLP tokenization?
- Before tokenizing, have I considered **not collecting, reducing fields, using references, or aggregating**?
- Do I know which systems truly need **raw values** vs. only tokens?
- Is there a clear boundary between **vault, token service, consumers, and detokenization gateway**?
- Are tokens scoped appropriately by **tenant, purpose, consumer, or transaction**?
- Have **linkability, membership inference, and enumeration** risks been assessed?
- Do tokens have sufficient entropy or reviewed cryptography, avoiding predictable strings?
- Does the detokenization API authenticate and **authorize per resource/field/purpose/recipient** rather than trusting `tokenRef` as a ticket?
- Is **`USE_FOR_ACTION`** preferred over returning plaintext to consumers?
- Are privileges separated across creation, usage, reveal, revocation, and mapping administration?
- Is the vault protected for **encryption, key management, audits, rate limits, backups, and restores**?
- Do events, logs, caches, indexes, exports, and third parties achieve **real plaintext reduction**?
- Do tokens and mappings have **owners, purposes, policy versions, retention, and expiration conditions**?
- When source data changes/deletes, are tokens, detokenized copies, caches, backups, and partners handled?
- When restoring backups, are revoked tokens or invalid mappings prevented from reactivating?
- Do test environments use **synthetic tokens and fake data** when appropriate?
- Are there tests for **cross-tenant, cross-purpose, unknown tokens, token rotation, replay, and permission bypass**?
- Do metrics measure **services reading plaintext and sensitive copies** rather than merely counting tokens?

**Expected learning outcome:** Learners can design tokenization as an **access minimization** measure, determine which fields should be tokenized vs. dropped, select scopes and mechanisms suited to the threat model, restrict detokenization by permission and purpose, protect vaults, APIs, logs, and distributed systems, and govern versioning, retention, revocation, deletion, and copies throughout the data lifecycle.
