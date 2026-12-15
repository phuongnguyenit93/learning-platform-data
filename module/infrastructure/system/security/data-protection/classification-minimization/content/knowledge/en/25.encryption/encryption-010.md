# Decrypt Permission: Granting Decryption Rights to the Right Actor, Data, and Purpose

## 1. What Is Decrypt Permission and Why Govern It Separately?

**Decrypt permission** is the authority to **exercise a cryptographic capability to recover plaintext from ciphertext** within a defined scope. In real systems, this permission spans **multiple layers**: permission to invoke decryption in KMS/HSM or use data keys; application-level permission over a **tenant, record, field, and version**; and constraints on **purpose, recipient, action, timeframe, channel, and context**.

For example, a commerce platform encrypts **recipient_phone** prior to storage. **Delivery Service** may need that number during delivery, strictly for **assigned orders** when valid contact is required. **Analytics Service** needs only provincial totals; even if able to read ciphertext in the DB, it **must hold no capability to decrypt phone numbers**. A support agent viewing only order status should also lack permission to decrypt entire contact histories.

Crucially: **encrypting data does not automatically create fine-grained authorization**. Once a workload holds KMS permission to unwrap data keys, the application must still verify the **end caller, record relationship, purpose, and field subset**. If a backend checks only "can this service account call KMS?", it becomes a **decryption proxy** for unauthorized callers.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, decrypt-permission governance ties to **inventories, sensitivity classification, purpose mapping, data minimization, masking, sharing limits, retention, deletion, and log/backup/test safeguards**. Decryption rights must match real necessity rather than granting access to every component sharing a database.

> **Core principle:** **Holding a key or KMS access does not grant rights to view all plaintext.** Decrypt only when the **actor/workload is authenticated**, **fields and records are authorized**, **purpose is approved**, **key scope aligns**, and **outputs remain minimized**.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **KMS decrypt permissions**, **application authorization**, and **plaintext export/sharing rights**.
2. Design a matrix across **actor × workload × tenant × record × field × purpose × action × timeframe**.
3. Build a **deny-by-default** decision flow checking permissions prior to KMS calls and re-checking at sharing points.
4. Explain relationships among **DEKs, KEKs, envelope encryption, encryption context/AAD, key grants**, and permission scopes.
5. Prevent **confused deputy, IDOR/BOLA, cross-tenant decryption, decrypt oracles**, and overly broad grants.
6. Govern **JIT/temporary access, break-glass, service identities, rotation, revocation, outages**, and key compromises.
7. Design Java/Spring code, YAML policies, SQL projections, audits, and tests verifiable on live systems.
8. Connect decryption permissions with **retention/deletion, caches, logs, exports, backups, and recipient rights**.

## 2. Three Decision Layers: Cryptographic Capability, Data Authorization, Data Use

Saying someone is "allowed to decrypt" is easily misunderstood. Distinguish:

| Layer | Question | Example | If Only This Layer Exists |
| --- | --- | --- | --- |
| **1. Cryptographic capability** | Can the workload call **Decrypt/Unwrap** or use the right key? | KMS IAM allows delivery-service to decrypt key A. | Service can decrypt key A's ciphertexts, lacking awareness of **which record/field is valid for the caller**. |
| **2. Data authorization** | Is the actor/workload permitted to **read content of that object, field, and tenant**? | Agent is assigned ticket X with role allowing approved contact reads. | We know the actor is allowed, yet without keys or KMS grants decryption fails. |
| **3. Purpose/use/egress restriction** | **For what purpose, where, how long, and in what detail** may plaintext be used? | Phone used strictly inside approved delivery flow, withheld from BI. | Internal view rights never imply exporting lists to partners. |

**True authorization must satisfy all three layers.** Validity also depends on live state (active assignments, content versions, revoked keys/grants, expirations).

### Four Request Examples

| Request | Key Capability | Data Permission | Use Permission | Decision |
| --- | --- | --- | --- | --- |
| Delivery Service reads phone for an actively assigned shipment. | Yes, matching key scope. | Yes, matching tenant/order/field. | Yes, needed for approved contact flow. | May **ALLOW scoped decrypt**. |
| Analytics job pulls plaintext phones "to count customers." | Unneeded. | No field permission. | Purpose met by aggregated metrics. | **DENY**; use projections/aggregates. |
| Support agent on a valid ticket requests full `purchase_history`. | Service might hold key capability. | Ticket does not grant all fields. | Use case lacks justification. | **DENY or require review**. |
| Out-of-tenant user knows `record_ref`. | Regardless of backend keys. | No object permission. | Invalid. | **DENY before decrypting**. |

### Is Reading Ciphertext the Same as Decrypt Permission?

**No.** A job may copy ciphertext for backups, replication, or migrations without KMS decrypt rights. Conversely, a service holding decrypt capability may be barred from viewing another tenant's records. If an API lets callers submit arbitrary ciphertexts to an over-privileged key service and returns plaintext, both layers are dangerously conflated.

## 3. Decrypt Permission Differs from Encrypt, Sign, or Key Admin

Different key operations carry distinct purposes and risks. In IAM/key policies, grant **strictly required operations**, never bundling "all cryptographic operations" across services.

| Operation | Goal | Does It Require Decrypt Permission? |
| --- | --- | --- |
| **Encrypt** | Converts plaintext to ciphertext using valid keys/DEKs. | No; write-only services can encrypt without decrypting. |
| **Generate data key** | Mints DEKs, optionally returning plaintext DEKs alongside wrapped versions per API. | Not identical to Decrypt, yet **plaintext DEKs** are sensitive capabilities requiring limits. |
| **Decrypt / UnwrapKey** | Recovers plaintext or DEKs from ciphertexts/wrapped DEKs. | **Yes**, per key policy/identity/context. |
| **ReEncrypt / Rewrap** | Moves key wrapping or ciphertext to another key scope via API. | May keep plaintext out of callers in some models, yet remains a **sensitive data-transition capability** needing tight control. |
| **Sign / Verify** | Signs or verifies signatures. | Distinct operation category; signing never grants decryption. |
| **Describe / List** | Reads key metadata. | Does not grant decrypt, yet metadata can still be sensitive. |
| **Rotate / Disable / Schedule deletion** | Governs key lifecycles. | Does not equal plaintext viewing rights; can disrupt data readability. |
| **Manage grants / key policy** | Grants permissions to other principals. | Indirectly escalates access and demands strict governance. |

**Never grant key administration rights just because a workload needs encrypt or decrypt.** KMS operators managing policies should not default to exporting business plaintext. Conversely, an API returning masked phones needs neither `ManageGrants` nor key-destruction rights.

**Platform scope note:** API names, IAM conditions, and how KMS evaluates encryption contexts vary across providers/HSMs. This lesson presents core principles without assuming every KMS enforces field- or record-level policies natively.

## 4. Decryption Permission Decision Model

An authorization engine can evaluate:

~~~text
decryptDecision = evaluate(
    verified_actor,
    authenticated_workload_identity,
    action,
    trusted_tenant_and_object,
    current_asset_version_and_classification,
    requested_field_set,
    approved_purpose_and_processing_conditions,
    authorized_recipient_and_channel,
    active_assignment_or_relationship,
    approved_key_scope,
    current_grants_and_expiry,
    security_policy_version
)
~~~

### Mandatory Evaluation Dimensions

| Dimension | Verification Question | Trusted Source |
| --- | --- | --- |
| **Actor** | Who initiated the request, and are they authenticated? | Identity provider/session/verified principal. |
| **Workload** | Which service executes decryption, in which environment? | Workload identity, mTLS/service accounts, and attestation where fitting. |
| **Action** | Masked view, full view, decrypt-for-process, export, or bulk decrypt? | Action policies and endpoint contracts. |
| **Tenant** | Which tenant owns the record, and does actor belong there? | Server-verified tenant membership/object registry. |
| **Object/record** | Does actor hold a valid relationship to this exact record? | Owner, assignment, ReBAC, row-level policies. |
| **Field** | Is plaintext of phone, address, notes, or secrets truly needed? | Field registry and purpose-to-field mappings. |
| **Purpose** | What is the approved task, and is it still active? | Workflow/purpose registry and applicable processing conditions. |
| **Recipient/egress** | Does plaintext reach UI, internal services, or specific partners? | Recipient registry, export/sharing contracts. |
| **Context** | Expiry, session state, device risk, volume limits? | Policy engine and live event sources. |
| **Key scope** | Which data class and tenant own `KeyRef`/DEK? | Key registry/KMS, trusted metadata. |
| **Hold/deletion state** | Is data past purpose, restricted, or deleted? | Retention/deletion ledgers and asset lifecycles. |

### Principle Pseudocode

~~~text
ALLOW_DECRYPT only if:
    actor_authenticated
    AND workload_identity_trusted_and_approved
    AND actor_may_perform_requested_action
    AND object_belongs_to_authorized_tenant_and_scope
    AND actor_has_current_relationship_to_object
    AND requested_fields_subset_of_approved_purpose_fields
    AND object_label_version_and_processing_conditions_allow_use
    AND key_ref_belongs_to_the_allowed_tenant_asset_purpose_scope
    AND grant_is_current_and_not_revoked
    AND no_non_overridable_prohibition
OTHERWISE:
    DENY / HOLD without decrypting or returning protected data
~~~

**"HOLD" means awaiting business review**; at decryption/sharing boundaries it must behave as **not yet permitted to retrieve plaintext**, never disclosing data first and reviewing later.

## 5. Architecture: Policy Decisions vs. Decryption Enforcement

A responsible design separates:

- **PDP (Policy Decision Point):** evaluates actor, purpose, field, row, tenant, version, and action permissions.
- **PEP (Policy Enforcement Point):** enforces decisions at APIs, workers, decrypt brokers, or adapters prior to plaintext/egress.
- **Key access boundary:** IAM/KMS/HSM decides whether the workload may invoke keys and records matching events.
- **Data access boundary:** queries/repositories restrict records and fetch strictly required encrypted fields.
- **Output boundary:** serializes/transfers approved DTOs without dumping full entities or tokens.

~~~mermaid
flowchart TD
    U["Actor / caller identity"] --> API["API/service entrypoint"]
    API --> AUTH["PDP: tenant, record, field, purpose, action"]
    REG["Classification, assignment, purpose, grant registry"] --> AUTH
    AUTH --> G{"Explicit scoped allow?"}
    G -- "No / unclear" --> DENY["Deny or hold: no plaintext"]
    G -- "Yes" --> QUERY["Row/field-limited encrypted projection"]
    DB[("Data store: encrypted envelopes")] --> QUERY
    QUERY --> KEY["Key scope + KMS permission checks"]
    KMS[("KMS/HSM: managed key rights")] --> KEY
    KEY --> DEC["AEAD decrypt / verify context"]
    DEC --> MIN["Minimal business operation / masked DTO"]
    MIN --> OUT["Recipient authorization + approved channel"]
    OUT --> REC["Verified recipient"]
    DENY -. "Reason code only" .-> AUDIT[("Minimal audit")]
    KEY -. "Key operation metadata" .-> AUDIT
    OUT -. "Outcome, not raw payload" .-> AUDIT
~~~

**Do not treat PDP Allow as proof plaintext is protected end-to-end.** An adapter may ignore field subsets, misdeliver to wrong recipients, or log objects post-decryption. Test **exact data-emission points**.

### Where Should Checks Sit?

If **authorization runs after decryption**, services may already have leaked plaintext into memory, debug output, metrics, or exceptions before returning HTTP 403. Enforce **actor/record/field/purpose checks prior to fetching or unwrapping keys**, and recheck if assignments change or before crossing another boundary.

## 6. Combining Role-, Attribute-, and Relationship-Based Permissions

**RBAC** models roles; **ABAC** models attributes; **ReBAC** models relationships. For business-data decryption permissions, combining them is usually necessary since broad roles rarely capture exact scope.

| Model | Example Condition | Gap If Used Alone |
| --- | --- | --- |
| **RBAC** | `DELIVERY_OPERATOR` may handle delivery contacts. | **Which specific orders** is the operator assigned? |
| **ABAC** | Actor and record tenants match; asset label allows action. | May miss active assignments/cases and purpose limits. |
| **ReBAC** | Actor is assigned to a specific shipment or ticket. | Does not restrict fields/keys/purposes/egress alone. |
| **Field policy** | `contact_phone` used strictly for contact-needed tasks. | Must combine with row/tenant and trusted actor checks. |
| **KMS IAM/key grants** | Delivery workload can unwrap a key group. | KMS does not know whether staff is assigned order X. |

**Conclusion:** "Support staff" must never automatically decrypt all customer data. Likewise, "Service account holds Decrypt" never means "any service caller may decrypt."

### Cross-Check Scopes Against Trusted Sources

Clients submit `record_ref`, `requested_field`, and `purpose_ref` as **requests**. Servers verify them against identities, registries, active assignments, and live policies. Never trust caller-supplied `tenant=other-company`, `approved=true`, or `role=admin`.

## 7. KMS IAM/Key Policies Solve Only Part of the Problem

A KMS authenticates **workload identities**, governs key policies/grants, and enforces key conditions or **encryption contexts** where supported. However, KMS typically lacks visibility into **application-level object permissions**.

### Questions for Your KMS Setup

1. **Who may call Encrypt and who may call Decrypt/Unwrap?** Grant minimally per service role.
2. **Which keys belong to which tenants/asset classes?** Never let one tenant's service invoke another tenant's keys.
3. **Who creates/edits policies or grants?** Indirect grant-issuance powers require high control.
4. **Are context/caller constraints bound?** Where supported, bind conditions to trusted sources rather than arbitrary caller strings.
5. **Do decrypt operations log metadata?** Audits must exclude raw ciphertext/plaintext and keys.
6. **How do rotations/revocations handle cached keys?** IAM edits do not invalidate previously unwrapped DEKs in memory.
7. **Does key scope match data minimization?** A company-wide key carries a massive blast radius.

### Gap Between Key Policy and Application Policy

~~~text
KMS view:
  service identity = delivery-service
  key = tenant-A-contact-key
  operation = Decrypt
  result = permitted

Application view:
  actor = support-agent-42
  record = shipment-009
  tenant = A
  assignment = not assigned
  requested field = recipient_phone
  result = DENY
~~~

KMS **would permit the cryptographic call**, so the application must deny before invoking KMS here. This is not a KMS bug; KMS enforces cryptographic capabilities within its scope.

### Avoid Wildcards

Grants allowing **every role in an environment to decrypt all keys** defeat tenant or label separation. Apply **asset/tenant/workload-aware key selection and grant evaluation**, pruning unneeded permissions. Where key aliases exist, recognize aliases and key versions can shift—never let clients pick another tenant's alias.

## 8. Envelope Encryption: Who Actually Sees the DEK?

Under **envelope encryption**, a **DEK** encrypts actual data; the DEK is **wrapped** under a **KEK** in KMS/HSM or an approved service. Apps may store **ciphertext + wrapped DEK + key_ref + nonce/tag/AAD metadata**.

### Capability Tiers

| Component | What It Sees | Permissions Needed |
| --- | --- | --- |
| Database reader | Ciphertext, wrapped DEK, and metadata. | Scoped DB access; zero automatic plaintext. |
| Backup service | Stored ciphertext/wrapped DEKs. | Asset backup permissions; no Decrypt required. |
| Application decrypt worker | May receive **plaintext DEKs** from KMS for local decryption, per design. | Workload decrypt grant **plus** business authz before processing. |
| HSM-bound service | Requests operations inside protected boundaries without exporting keys per design. | Operation grants and policies; app data authz still required. |
| Export service | Builds plaintext DTOs when use cases demand. | Separate **read/decrypt** and **export-to-recipient** permissions. |

**KMS Decrypt on a wrapped DEK can return a plaintext DEK**, allowing the app to decrypt numerous fields locally. KMS audits often record only the **unwrap call**, missing exactly how many local records were decrypted with that DEK. This matters deeply for **key scoping, TTLs/caching, and application auditing**.

### Blast Radius of a Single DEK

If an entire customer table shares one DEK, unwrapping it once unlocks vast data without further KMS calls. Consider **partitioning DEKs by tenant/asset/object**, restricting data reads, and auditing plaintext access. Per-object DEKs carry higher metadata/recovery cost and aren't always needed—choose based on threat models, scale, and operations.

### Do Not Overlook Data-Key Generation Permissions

APIs like `GenerateDataKey` may return plaintext DEKs to apps for encryption. Though not named "Decrypt," it introduces **key material** into memory and needs tight control. Exposing this permission or logging plaintext DEKs creates an independent risk.

## 9. AAD and Encryption Context: Cryptographic Binding Does Not Replace Authorization

**AEAD Additional Authenticated Data (AAD)** is **unencrypted data authenticated alongside ciphertext**. It binds ciphertext to **tenant_ref, record_ref, field_id, format_version**. Mismatched AAD at decryption must fail tag checks.

Some KMSs support authenticated **encryption contexts** enforceable in key policies/grants per provider. **App-layer AAD and KMS encryption contexts sit at two separate layers**—they may match conceptually yet don't automatically enforce each other. Recording `tenant=A` in context **never proves** the caller belongs to Tenant A.

### Well-Formed Context Example

~~~json
{
  "tenant_ref": "tenant-demo-A",
  "record_ref": "shipment-demo-008",
  "field_id": "recipient_phone",
  "envelope_version": "v2"
}
~~~

Build contexts from **verified records, owner registries, and trusted key mappings**. Never accept APIs like:

~~~json
{
  "ciphertext": "base64-placeholder",
  "tenant_ref": "tenant-demo-B",
  "purpose": "approved",
  "approved": true
}
~~~

and pass those fields straight to KMS. That second request holds **untrusted self-declared caller claims**, never sufficient proof of authorization.

### Avoid Pitfalls When Moving Records

When fields are encrypted with **AAD binding `record_ref`/tenant**, moving them across tenants or changing IDs requires **authorized decryption under old context and authorized re-encryption under new context**. Never edit metadata alone to "reassign" ciphertext to a new tenant. Account for concurrency, audits, and active consent/processing rules.

### AAD Can Leak Metadata

AAD and encryption contexts appear in envelopes/KMS logs and **are not encrypted** by AEAD. Keep **phone numbers, emails, secrets, health notes**, or excess info out of contexts. Use **minimal, stable identifiers**, assessing linkability and retention.

## 10. Functional Decryption Permission Matrix

Suppose a tenant stores:

~~~text
order_ref, delivery_status, province_code,
recipient_phone, delivery_address, free_text_support_note,
payment_reference, api_integration_secret
~~~

| Function | What Must Be Read? | Is Decryption Needed? | Permissions That Should Not Exist |
| --- | --- | --- | --- |
| **Customer status screen** | `order_ref`, status for caller's authorized orders. | No contact/address decryption needed. | KMS grants for contacts, payments, or secrets. |
| **Carrier delivery service** | Assigned orders and strictly needed delivery data. | Phone/address conditionally per method and rules. | All tenants, purchase history, or payment details. |
| **Support ticket worker** | Fields serving assigned cases/tickets. | Conditionally by field/row and purpose. | Bulk decrypt of entire profiles or integration secrets. |
| **Analytics job** | `province_code`, period, status, or aggregates. | Normally no raw address decryption needed. | Contact decrypt permissions "just in case." |
| **Partner notification adapter** | Selected channel and minimal message content. | Conditionally email **or** phone matching channel. | Both email and phone when only one channel is used. |
| **Database operator** | Schemas, backup metadata, health. | No automatic need for business plaintext. | KMS decrypt across all keys solely from DB ops role. |
| **Key administrator** | Key states, grant policies, usage metadata. | No automatic right to view customer records. | Querying and exporting plaintext business records. |
| **External recipient** | Approved contract fields. | Plaintext delivered via valid flows or recipient-encrypted ciphertext. | Broad direct KMS decrypt calls into source systems. |

**Permissions vary by field and use case**: a `SUPPORT` role does not automatically unlock `Decrypt recipient_phone`; require ticket relationships, approved purposes, key scopes, and time bounds where suitable.

## 11. Purpose-to-Field Mapping Before Granting Key Permissions

An architectural mistake is seeing a phone number displayed on one screen and **granting KMS decrypt across all customer records to the frontend API**. First identify **purpose**, then minimal fields and representations:

| Purpose | Truly Needed Data | Preferred Approach | Full Decryption Needed? |
| --- | --- | --- | --- |
| View delivery progress. | `delivery_status`, timestamp. | SQL/DTO projection omitting contacts. | **No**. |
| Count orders by province. | `province_code` and status. | Source computation; small-group checks. | **No** raw address needed if province codes exist cleanly. |
| Verify contact channel exists. | `has_contact` or valid masked format. | Server builds flag/abbreviated value. | Service may process internally, yet **recipient gets no raw**. |
| Call recipient during delivery. | Phone for active delivery when method approved. | Restricted delivery-service decrypt; zero logging/bulk export. | **Conditional**. |
| Send reminder email. | Email for chosen channel. | Adapter decrypts `contact_email` strictly for authorized appointments. | **Conditional**. |
| Process payment reports. | Approved payment references. | Payment provider contract only. | No address/phone decrypt if payment flow needs none. |

**If raw fields aren't needed, grant no decrypt.** Even when callers view **masked phones**, trusted services may compute masks internally while withholding **decryption privileges** from frontends, analytics, and partners. What matters is who can actually decrypt and where.

### Decrypt Permissions Do Not Inherit From Labels

A **Confidential** label mandates safeguards; it **creates no grant** for a `"confidential-reader"` role. Likewise, **Internal** never grants all staff default decrypt rights; permissions stay bound to tasks, records, and purposes.

## 12. BOLA/IDOR and Row-Level Checks Prior to Decryption

**Broken Object Level Authorization (BOLA)** or **Insecure Direct Object Reference (IDOR)** occurs when callers submit object IDs and receive data without verifying permissions on **that specific object**.

### Anti-Pattern

~~~text
GET /api/contact/shipments/SHIP-009

backend:
  envelope = db.getByShipmentRef("SHIP-009")
  plaintext = kmsDecrypt(envelope)
  return plaintext
~~~

Anyone guessing or knowing a shipment ID grabs contact numbers even when the backend service account holds KMS Decrypt strictly for business use. **KMS worked as designed, yet business authorization failed.**

### Better Workflow

~~~text
1. Verify caller identity and server-derived tenant.
2. Verify shipment belongs to the same authorized tenant.
3. Verify caller has an active assignment/relation to shipment.
4. Verify purpose and requested field are explicitly permitted.
5. Verify current record/version, classification and sharing restrictions.
6. Retrieve only the encrypted field and required metadata.
7. Resolve only the approved key scope under trusted workload identity.
8. Decrypt/verify AEAD in the controlled processing boundary.
9. Deliver a minimal result to the allowed next step or recipient.
10. Audit decision and outcome without raw sensitive values.
~~~

**Never "check permissions by attempting decryption."** AEAD tags validate ciphertexts/contexts, not actor authorization. When projections return no authorized record, return safe errors avoiding sharp distinctions between **missing records** and **existing unauthorized records**.

### Multi-Tenant Joins Require Tenant Scoping

A carrier assigned shipments must read data strictly for **shipments in authorized tenants**, not colliding `shipment_ref`s across tenants. **Joins missing tenant keys** or checking tenants after reading payloads are classic bugs. Decrypt permissions require **row-level scoping** right at the source.

## 13. Confused Deputy and Decrypt Oracles

A **confused deputy** arises when a privileged component is tricked by a lower-privileged caller into performing unauthorized actions. Here, a **Decryption Service** holding broad KMS rights can become that deputy.

### A Dangerous Decrypt API

~~~json
{
  "ciphertext_b64": "UNTRUSTED_CIPHERTEXT_PLACEHOLDER",
  "key_ref": "any-key-alias",
  "tenant": "another-tenant",
  "reason": "support",
  "approved": true
}
~~~

If the service feeds caller-provided `key_ref`, `tenant`, `ciphertext`, and `approved` straight to KMS and returns plaintext, it lends its **key permissions** to unauthorized callers. Even if KMS locks access to `decryption-service`, business authorization is bypassed.

### Better API Pattern

~~~json
{
  "shipment_ref": "SHIP-DEMO-104",
  "requested_action": "CONTACT_ASSIGNED_RECIPIENT"
}
~~~

The backend **never accepts `key_ref` from callers**; it uses authenticated identities, trusted workflow purposes, live shipment metadata, and key registries to locate envelopes/keys. For notifications, the backend can **consume plaintext internally to invoke the contact channel** and return an **operation receipt** rather than handing raw phones to callers.

### Defenses Against Decrypt Oracles

1. **Expose defined business operations** instead of arbitrary ciphertext-decryption endpoints.
2. **Verify caller/tenant/object/field/purpose before** invoking KMS or unwrapping DEKs.
3. **Resolve `KeyRef` and encryption contexts from trusted registries**, never caller payloads.
4. **Scope service key permissions to narrow key sets**; avoid org-wide wildcards.
5. **Rate/bulk limits** curbing mass record extraction; don't rely on request counts alone.
6. **Minimal responses**: return task receipts if callers need no raw fields; return masked or full only per exact action.
7. **Uniform error responses** avoiding leaks of record existence, keys, or contents.
8. **Audit both authorized actors and workloads**, since service-only logs hide who triggered requests.

### Prevent Token/Claim Spoofing

Service-to-service calls carry **workload identity** alongside **end-user context**. Never trust client-supplied headers like `X-User-Role: Admin`. Use cryptographically signed tokens/claims from trusted authorities with verified audiences/scopes, evaluating policy for the **true actor + current operation**. Never treat broad service tokens as blank checks to impersonate any user.

## 14. Java/Spring Boot: Pre-Decryption Authorization Checks

This example illustrates a **business service executing contact actions for assigned shipments** rather than exposing raw-phone endpoints. Types **TrustedActor, AuthorizedContactScope, ShipmentAuthorization, EncryptedContactRepository, AuthorizedKeyGateway, CarrierContactGateway, and ContactReceipt** are hypothetical abstractions needing concrete identity, repository, KMS, and adapter implementations.

### 14.1. Layered Permission Service

~~~java
package com.example.delivery;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DeliveryContactService {

    private final ShipmentAuthorization authorization;
    private final EncryptedContactRepository repository;
    private final AuthorizedKeyGateway keyGateway;
    private final CarrierContactGateway contactGateway;
    private final SecurityAudit audit;

    public DeliveryContactService(
        ShipmentAuthorization authorization,
        EncryptedContactRepository repository,
        AuthorizedKeyGateway keyGateway,
        CarrierContactGateway contactGateway,
        SecurityAudit audit
    ) {
        this.authorization = authorization;
        this.repository = repository;
        this.keyGateway = keyGateway;
        this.contactGateway = contactGateway;
        this.audit = audit;
    }

    @Transactional(readOnly = true)
    public ContactReceipt contactAssignedRecipient(
        TrustedActor actor,
        String shipmentRef
    ) {
        // Authorize actor + tenant + shipment + field + purpose.
        // This scope is minted by a trusted service, never by the client.
        AuthorizedContactScope scope =
            authorization.requireCurrentContactPermission(
                actor, shipmentRef, "assigned_delivery_contact"
            );

        // Repository selects ciphertext only for the authorized object.
        EncryptedPhoneEnvelope envelope =
            repository.findAuthorizedPhoneEnvelope(
                scope.tenantRef(),
                scope.shipmentRef(),
                scope.currentAssignmentRef(),
                scope.assetVersion()
            ).orElseThrow(AccessNotAvailableException::new);

        // Gateway checks workload/key grant and envelope binding.
        // It must not use a caller-supplied arbitrary key reference.
        String phone = keyGateway.decryptPhone(
            scope, envelope
        );

        // A permitted action, not a bulk raw-phone API response.
        ContactReceipt result =
            contactGateway.contactForApprovedDelivery(scope, phone);

        audit.recordContactOperation(
            scope.actorRef(),
            scope.shipmentRef(),
            scope.purposeRef(),
            "recipient_phone",
            result.outcomeCode()
        );
        return result;
    }
}
~~~

**Critical limitations:** this illustrates policy sequencing and **does not compile standalone** because abstractions are unimplemented. **`@Transactional(readOnly = true)`** does not create distributed transactions across KMS and partner APIs, and holding DB transactions open across network calls may hurt production. Real systems split transactions/dispatch steps, handle **assignment changes/TOCTOU**, key versions, retries, idempotency, and avoid retaining plaintext long. Authorization must remain valid **at the moment data is actually used/transmitted**.

### 14.2. Separating "View Masked" from "Decrypt Full"

~~~text
view_status:
  query: order_ref, delivery_status
  decrypt_phone: false

view_masked_contact:
  business_authorization: required
  backend_may_decrypt: only_if_needed_for_masking
  response: masked_phone_or_contact_available_flag
  export_full_phone: false

contact_assigned_recipient:
  business_authorization: active_assignment_plus_purpose
  backend_decrypt: allowed_for_field_scope
  response: operation_receipt_or_strictly_approved_contact
  bulk_export: false
~~~

**Returning masked phones** may still require backend decryption; the difference is **recipients receive no raw numbers** and which services decrypt stays tightly governed. Whenever `contact_available=true` from a trusted derived flag suffices, avoid decrypting phones just to compute a boolean.

### 14.3. Never Rely Solely on Authorization Annotations

An endpoint may apply preliminary Spring Security role checks:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DeliveryContactControllerExample {

    private final DeliveryContactApplicationFacade facade;

    public DeliveryContactControllerExample(
        DeliveryContactApplicationFacade facade
    ) {
        this.facade = facade;
    }

    @PostMapping("/api/shipments/{shipmentRef}/contact")
    @PreAuthorize("hasAuthority('DELIVERY_CONTACT_REQUEST')")
    public ContactReceipt contact(@PathVariable String shipmentRef) {
        return facade.contactWithTrustedCurrentActor(shipmentRef);
    }
}
~~~

**DeliveryContactApplicationFacade and ContactReceipt** are hypothetical. **`@PreAuthorize`** works only when method security is enabled and properly configured. `DELIVERY_CONTACT_REQUEST` authorizes calling the endpoint, **not reading every shipment**; facades and domain services must still check **tenant, object, field, purpose, actor, and active assignment**. Test direct endpoints, internal calls, batch jobs, and non-controller paths.

### 14.4. Prevent Plaintext Leaks in Error Logs

Avoid:

~~~java
// Avoid:
// log.error("Could not contact {}: {}", phone, exception.getMessage());
// throw new RuntimeException("Phone " + phone + " invalid", exception);
~~~

Log privacy-reviewed **`error_code`, `correlation_ref`, `field_id`, and tenant-scoped `record_ref`**, strictly capturing investigation metadata. Never log **DEKs, linkable ciphertexts, session tokens, or raw phones** as routine debugging.

## 15. SQL/JPA: Restrict Rows and Fields Before Unwrapping

**Never load full entities before checking permissions.** For Confidential data, minimal queries limit unnecessary ciphertexts and metadata entering services.

### 15.1. Anti-Pattern

~~~sql
-- AVOID: lacks tenant, assignment, or field restrictions.
SELECT *
FROM shipments
WHERE shipment_ref = :requested_shipment;
~~~

### 15.2. Assignment-Scoped Projection

~~~sql
-- Illustrative SQL on hypothetical tables. Tenant/carrier derive from trusted identity.
SELECT
    s.tenant_ref,
    s.shipment_ref,
    s.asset_version,
    c.phone_ciphertext,
    c.phone_nonce,
    c.phone_tag,
    c.phone_wrapped_dek_ref,
    c.phone_key_ref,
    c.phone_format_version
FROM shipments AS s
JOIN carrier_assignments AS a
  ON a.tenant_ref = s.tenant_ref
 AND a.shipment_ref = s.shipment_ref
JOIN encrypted_delivery_contacts AS c
  ON c.tenant_ref = s.tenant_ref
 AND c.shipment_ref = s.shipment_ref
WHERE s.tenant_ref = :authorized_tenant
  AND s.shipment_ref = :requested_shipment
  AND a.carrier_ref = :authenticated_carrier
  AND a.active = TRUE
  AND s.asset_version = :authorized_asset_version;
~~~

**Note:** SQL binds **assigned objects and ciphertext fields** only. Still enforce **assignment timing, field actions, purposes, KMS key scopes, classifications, and grants** in policy layers. Guard against **TOCTOU** if assignments change between query and partner dispatch. Never let clients supply `:authorized_tenant` or `:authenticated_carrier`.

### 15.3. Status-Only Reads

~~~sql
SELECT
    s.shipment_ref,
    s.delivery_status,
    s.status_updated_at
FROM shipments AS s
WHERE s.tenant_ref = :authorized_tenant
  AND s.shipment_ref = :requested_shipment;
~~~

This query **fetches no contact ciphertext**, so this service needs zero decrypt capability. Still enforce **object authorization** ensuring callers may view that shipment; tenant membership alone is insufficient if per-user/role scopes exist inside a tenant.

### Recently Deleted or Restricted Data

When fields pass retention or purposes are revoked, stale caches/projections may persist. Policies must check **lifecycle states/current versions**, avoiding decryption or exposure solely because ciphertext still physically exists.

## 16. Key Brokers and Verifiable Decryption Scopes

A **decrypt/key broker** centralizes KMS calls, key-reference resolution, and permission checks. However, brokers become **high-risk targets** requiring stronger hardening than standard services.

### Clear Responsibilities

1. Accept verified **TrustedRequestContext** from business apps, never arbitrary raw plaintext/keys from clients.
2. Verify **actor and workload** permissions, purpose, field, tenant, object, version, recipient/action, and live policy.
3. Look up **key mappings** in governed registries; never select keys via caller-controlled aliases.
4. Call **KMS for permitted operations** strictly on matching wrapped DEKs/envelopes.
5. Verify **AAD/encryption contexts**, nonces, tags, and format versions; never ignore errors.
6. Avoid returning plaintext; where possible, execute **a narrow business operation** inside the broker and return receipts only.
7. Audit **actorRef/workloadRef/ruleRef/keyScopeRef/operation outcome** and correlations without raw data.
8. Enforce **bulk limits, rate caps, concurrency limits, and anomaly throttling**.

### Granularity of Permissions to Enforce

| Control | Example |
| --- | --- |
| **Workload identity** | Broker accepts requests strictly from authenticated, permitted services. |
| **End-user context** | When acting for users, broker validates trusted tokens/delegations. |
| **Object action** | Strictly assigned shipments, never all tenant objects. |
| **Field** | Strictly `recipient_phone`, never exposing `support_note` under the same grant. |
| **Key scope** | Keys or DEKs belonging to approved tenants/datasets. |
| **Use restriction** | Contact recipient or emit masked output; block bulk raw extraction. |
| **Expiry** | Temporary grants expire upon task/assignment closure. |
| **Auditing** | Records *who requested* and *which service acted*, without recording phone numbers. |

If the broker cannot verify a critical condition, it must **deny or hold per policy**, never inferring approval from service credentials alone.

## 17. Policy-as-Data: Decryption Permissions by Label, Purpose, and Field

The policy below is a **governance documentation example**, not live config for Spring Security, an IAM provider, or a specific KMS.

~~~yaml
policy_id: decrypt_permission_governance
policy_version: 4
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
owners:
  business: data_protection_owner
  security: platform_security
  key_technical: key_management_team
default: deny
scope:
  asset_classes:
    - delivery_contact
    - support_note
    - integration_secret
  environments:
    - production
required_conditions:
  - trusted_actor_identity
  - authenticated_workload_identity
  - active_purpose_and_processing_condition
  - current_object_tenant_and_record_authorization
  - approved_field_action_and_recipient_scope
  - current_asset_label_and_version
  - allowed_key_mapping_and_operation
  - no_non_overridable_prohibition
roles:
  analytics:
    allowed_decrypt_fields: []
    allowed_business_operations:
      - read_approved_aggregates
  delivery_service:
    allowed_key_scopes:
      - approved_delivery_contact_keys
    allowed_business_operations:
      - contact_assigned_recipient
    field_contracts:
      assigned_delivery_contact:
        allowed:
          - recipient_phone
        condition:
          - shipment_is_actively_assigned_to_verified_carrier
          - contact_method_is_necessary_and_approved
        forbidden:
          - purchase_history
          - payment_details
          - raw_integration_secret
    limits:
      permit_bulk_plaintext_export: false
      max_records_per_workflow: from_approved_contract
  support_service:
    allowed_business_operations:
      - handle_assigned_ticket
    decrypt_fields: case_scoped_allowlist
    require_active_case_assignment: true
key_controls:
  select_key_from_trusted_registry: true
  forbid_caller_supplied_arbitrary_key_id: true
  separate_test_and_production_keys: true
  restrict_decrypt_unwrap_grants_per_workload: true
  key_scope_review: tenant_asset_and_purpose_aware
  enforce_context_where_supported: true
  limit_data_key_cache_by_approved_policy: true
access_behavior:
  unknown_or_stale_object: deny_or_hold_without_decrypt
  unknown_field: deny
  wrong_tenant: deny
  expired_or_revoked_permission: deny
  policy_service_unavailable: deny_or_hold_without_decrypt
  aead_verification_failed: reject_and_security_event
  response_on_denial: safe_generic_error
break_glass:
  allowed_only_via_approved_incident_workflow: true
  require_authorized_approver_and_expiry: true
  non_overridable_prohibitions_remain_enforced: true
  independent_review_after_use: true
audit:
  store_plaintext: false
  store_raw_keys: false
  record_actor_and_workload_refs: true
  record_rule_and_field_identifiers: true
  record_kms_and_business_outcomes: true
  retention_ref: approved_crypto_audit_schedule
review_triggers:
  - new_field_or_asset_type
  - tenant_or_workload_identity_changed
  - assignment_or_processing_purpose_changed
  - key_rotation_or_grant_change
  - new_export_or_recipient
  - classification_or_asset_version_changed
  - incident_or_detected_overdecrypt
~~~

**YAML does not enforce itself.** Wire every condition into **identities, policy engines, DBs/repositories, decrypt gateways, KMS IAM, and output boundaries**, backed by tests and owners. Logical names like `approved_delivery_contact_keys` must map to governed resource ARNs, aliases, key IDs, or operations in live KMSs.

### Never Assume Policies Are Active Merely Because They Sit in a Repo

A fresh policy may not yet have rolled out to gateways/KMS/workers; legacy services may retain broad grants. Manage **versioned rollouts, compatibility plans, negative tests, effective-permission audits, and rollbacks that never widen permissions**.

## 18. Permission Lifecycle: Request, Grant, Use, Expire, and Revoke

Decryption rights should not linger forever because of a one-off use case.

~~~mermaid
stateDiagram-v2
    [*] --> NotGranted
    NotGranted --> Requested: approved_business_need_requested
    Requested --> Denied: scope_or_purpose_not_permitted
    Requested --> PendingReview: high_impact_requires_review
    Requested --> Active: conditions_satisfied
    PendingReview --> Active: authorized_approval
    PendingReview --> Denied: rejected_or_expired
    Active --> Suspended: suspected_compromise_or_policy_issue
    Active --> Expired: grant_expired
    Active --> Revoked: assignment_or_purpose_ended
    Active --> Revalidate: asset_recipient_or_rule_changed
    Revalidate --> Active: current_scope_approved
    Revalidate --> Revoked: no_longer_allowed
    Suspended --> Revalidate: approved_remediation
    Revoked --> [*]
    Expired --> [*]
    Denied --> [*]
~~~

This is a **business lifecycle model**, not claiming KMS APIs expose identical states. **Application grants** and **KMS resource grants** must be synced/reconciled; revoking a business grant does not instantaneously purge key caches.

### Just-in-Time Permissions

For high-sensitivity flows, grant time-bounded task-scoped decryption with owners and policy approvals. **JIT never means sending raw keys to browsers**, nor do all platforms support per-record one-time tokens. Pair **short-lived application grants** with workload IAM and service-side object/field checks.

### Separate Granting Permissions from Using Permissions

Approvers who **grant access** should not automatically **decrypt**; workloads that **use decrypt keys** must not **edit policies to grant broader access**. Actions like **manage grants, decrypt/unwrap, export plaintext, and bulk operations** need distinct workflows and audits.

### Revocation Must Account for Sessions and Key Caches

Post-revocation:

- Block **new requests** at authorization gateways.
- Update KMS policies/grants as required, respecting platform propagation delays.
- Clear/invalidate **cached unwrapped DEKs**, active sessions, worker jobs, batches, and live tokens.
- Revalidate **async/retry tasks** prior to decrypting/sending.
- Never promise revocation erases plaintext already downloaded by recipients.

**Revocation timestamp and when all caches/ephemeral grants actually expire can differ.** Define SLAs and monitor gaps rather than claiming "revoked everywhere" after flipping one ACL.

## 19. TOCTOU: Permissions Can Change Between Check and Decryption

**Time-of-check to time-of-use** risk occurs when an allowed request loses **assignment, label validity, record ownership, or recipient authorization** before plaintext is used.

### Illustrative Timeline

~~~text
09:00 - Carrier A is assigned shipment X; contact permission valid.
09:01 - Service evaluates policy and enqueues contact job.
09:02 - Shipment X is reassigned to Carrier B; A's access revoked.
09:03 - Worker processes queued job; if trusting 09:01 decision alone,
        it decrypts and sends phone to Carrier A out of scope.
~~~

### Mitigations

1. **Version-bound decisions:** `asset_version`, `assignment_version`, key/policy versions, target recipient.
2. **Re-check prior to use/transfer** against live authoritative sources.
3. **Short lifetimes** on task grants and queued payloads.
4. **Queries bounded strictly to current rows**, using optimistic versions/transactions where fitting.
5. **Keep plaintext out of queues**; enqueue references/approved scopes only.
6. **Retries and replays** must never reuse expired grants.
7. Where atomicity across KMS/DB/partners is impossible, maintain **reconciliation and incident workflows** for late detections.

**Successful decryption never guarantees valid egress.** As plaintext leaves services for recipients, re-verify recipients and purposes—especially when partners can change mid-job.

## 20. Key Rotation and Distinguishing Rewrap from Re-Encrypt

Key changes affect decryption rights depending on design:

- **KEK rotation / rewrap:** same DEK stays on ciphertexts; wrapping layer changes. If the **DEK leaked**, rewrapping **does not neutralize the exposed DEK**.
- **DEK rotation / re-encrypt:** mints a new DEK and re-encrypts valid data; manage nonces, AAD, versions, performance, and rollbacks.
- **Key disable/revoke:** blocks operations via key management per live state; does not prove keys vanished from memory/caches/backups.
- **Key destroy:** can render data undecryptable; inspect retained data, legal holds, and DEK/key scopes first.

### Permissions During Migrations

Migration services may temporarily need **Decrypt under old keys and Encrypt under new keys**, far more sensitive than routine writes. Enforce **scopes, owners, expirations, rate limits, audits, synthetic testing, consistency, and error handling**. Never grant permanent all-tenant production rights for a one-off migration.

### Rotating Keys Does Not Fix Wrong Object Authorization

If Analytics Service mistakenly held decrypt rights over all customer contacts, rotating keys and copying those same broad grants onto the new key **leaves the flaw intact**. Audit **why the service held permissions, for which fields, and for what purpose** prior to executing key lifecycles.

## 21. Key and Plaintext Caches: Bounding Lifetimes

Decrypt permissions operate across a **distributed system**, not only KMS. Artifacts created prior to revocation can linger in:

| Location | Potential Contents | Risk |
| --- | --- | --- |
| **Application heap** | Plaintext DEKs, phones/addresses, DTOs. | Debuggers, heap dumps, instrumentation, service compromise. |
| **DEK cache** | Unwrapped keys reused across decrypt calls. | KMS revocation does not immediately halt local decrypts. |
| **Result cache** | Plaintext or masked/full responses. | Cache hits may bypass updated authorization. |
| **Message queues** | Full payloads queued for workers. | Callers/recipients change while queues hold stale plaintext. |
| **Retries/DLQs** | Events/exceptions with raw fields. | Data lingers past business retention. |
| **Search/indexes** | Snippets or tokens from decrypted fields. | Unauthorized users infer contents. |
| **Audits/logs/traces** | Raw inputs/exceptions/decrypt contexts. | Creates sticky, hard-to-purge sensitive copies. |
| **Browsers/exports** | Plaintext delivered to recipients. | Revoking KMS cannot recall downloaded copies. |

### Mitigation Practices

- **Avoid caching raw fields unnecessarily**. Where required, scope by tenant/actor/purpose with TTLs, invalidation, and encrypted storage.
- Never store plaintext DEKs in shared distributed caches.
- Never embed raw phones/addresses or secrets in job payloads when references allow authorized workers to fetch on execution.
- Block debug dumps holding keys or plaintext; strip bodies from APM/traces.
- **Revalidate on cache hits** when underlying authorization can shift.
- Recognize that in managed runtimes like Java, **one fill call cannot guarantee wiping every plaintext copy from Strings/heaps**; curb lifetimes, copy counts, and debug access.

### Never Abuse Caches to Bypass KMS Outages

Using cached DEKs during KMS outages is a **security/availability trade-off** requiring approval, bounded TTLs, and revocation governance. Never treat cached keys as **default decryption permissions** for any workload.

## 22. Break-Glass and Emergency Decryption Exceptions

Emergencies may require **temporary out-of-band permissions** for operational recovery or security incident response. This is **break-glass** governance, never an excuse to grant wildcard KMS rights to all staff.

### Anatomy of a Controlled Exception

| Element | Must Define |
| --- | --- |
| **Incident/case ref** | Exact incident requiring exception and accountable owner. |
| **Requester and approver** | Identities, roles, and authority; separate requester from approver when policy demands. |
| **Business justification** | Why standard workflows or reduced data cannot work. |
| **Asset/tenant/object/field** | Exact decryption scope, never the entire DB. |
| **Operation** | View, decrypt-for-task, re-encrypt, export, bulk migration—never one blanket privilege. |
| **Allowed recipient** | Where plaintext travels post-decrypt; whether exports are barred. |
| **Valid window** | Start time, expiry, and automatic termination. |
| **Key grants** | Strictly needed keys/operations, never default key-management rights. |
| **Controls** | Monitoring, independent reviews, rate caps, step-up auth where fitting. |
| **Evidence** | Rules, approvals, timestamps, actors/workloads, outcomes; zero raw keys/data. |

### Illustrative Exception

~~~yaml
exception_ref: decrypt-breakglass-demo-018
incident_ref: authorized-case-demo-041
requester_ref: oncall-operator-ref-03
approved_by_ref: security-owner-ref-07
tenant_scope_ref: tenant-demo-A
asset_scope_ref: limited-shipment-case-demo
fields:
  - recipient_phone
purpose_ref: resolve_approved_delivery_incident
operation: decrypt_for_scoped_investigation
key_scope_ref: approved_tenant_contact_key_group
allow_raw_bulk_export: false
effective_from: "2026-12-01T09:00:00Z"
expires_at: "2026-12-01T10:00:00Z"
non_overridable_prohibitions_apply: true
independent_post_use_review: required
audit_ref: decrypt-audit-demo-018
~~~

IDs, timestamps, and scopes are **educational placeholders** granting no real access. Exceptions must align with **applicable laws/policies**, and certain **non-overridable prohibitions** stand even during emergencies.

### Never Let Break-Glass Become Routine Access

Daily break-glass usage signals broken standard workflows or bypassed controls. Investigate **why exceptions recur, who approves them, which fields get decrypted, and whether downstream exports occur**. After incidents close, revoke/reconcile rights and audit generated copies.

## 23. KMS Outages, Decryption Errors, and Fail-Safe Behavior

Decryption APIs face **key service unavailability, permission denials, wrong keys, invalid auth tags, stale metadata, and expired assets**. Never lump them into "keep trying keys until one works."

| Condition | Protective Response |
| --- | --- |
| **Unauthorized actor** | Deny prior to decrypt; safe error to caller, detailed metadata to authorized audit. |
| **Workload lacks KMS grant** | Fail; never self-elevate to admin or use hardcoded keys. |
| **KMS timeout/throttling** | Bounded retries or policy-driven hold/degradation; prevent retry storms. |
| **Wrapped DEK key mismatch** | Never brute-force key lists; inspect key registries, versions, migrations. |
| **AEAD tag failure** | Return zero plaintext, never skip checks; emit security events. |
| **Wrong tenant/record/field AAD** | Deny, handle as context mismatch or corruption/tampering; never fall back to "no AAD." |
| **Asset version changed** | Reauthorize and pick matching envelope version rather than reusing stale scope. |
| **Grant recently revoked** | Block new requests; inspect sessions/caches and retries. |
| **Decrypt succeeded, partner send failed** | Do not mark delivered; retry under current permissions without storing plaintext in DLQs. |

### Never Leak Data via Error Messages

Returning **"Tenant B key does not exist"** vs. **"You cannot view shipment X"** leaks metadata to unauthorized callers. Keep user-facing errors generic while recording detailed **reason codes in authorized audits**, blocking enumeration.

### Avoid "Availability at Any Cost"

Systems need fast recovery, yet **never decrypt with hardcoded fallback keys, disable TLS validation, skip AEAD tags, or drop access checks** on KMS failures. Degrade gracefully: display contact-free statuses, queue requests for delayed processing, use approved alternate channels, or run controlled emergency procedures.

## 24. Auditing: Proving Who Decrypted Without Storing Plaintext

KMS audits identify **workload/service identities, key operations, and timestamps**; they rarely capture **end users, purposes, records, fields, or recipients**, especially when apps unwrap a DEK once and decrypt locally.

### Two Event Streams to Correlate

1. **Business access audit**: actor, service, object/tenant/field, purpose, decision, and task outcome.
2. **Key operation audit**: workload, key scope/reference, operation, timestamp, and outcome.

You do not need **sensitive fields or ciphertexts** in audits to link them. Correlate via **`correlation_ref`/approved asset refs**, keeping logs minimal and access-controlled.

### Illustrative Event

~~~json
{
  "event_id": "decrypt-decision-demo-032",
  "occurred_at": "2026-11-30T08:10:00Z",
  "actor_ref": "delivery-worker-demo-08",
  "workload_ref": "delivery-service-prod",
  "tenant_scope_ref": "tenant-demo-A",
  "asset_ref": "shipment-demo-104",
  "asset_version": 12,
  "field_id": "recipient_phone",
  "purpose_ref": "assigned_delivery_contact",
  "action": "CONTACT_ASSIGNED_RECIPIENT",
  "policy_ref": "decrypt_permission_governance:v4",
  "key_scope_ref": "approved_contact_key_group",
  "decision": "ALLOW_SCOPED",
  "key_operation_status": "AUTHORIZED",
  "business_outcome": "CONTACT_ATTEMPTED",
  "recipient_category": "assigned_carrier",
  "correlation_ref": "request-demo-032"
}
~~~

**Mock data.** References remain linkable to individuals, transactions, or sensitive tasks, so govern audits via **classification, IAM, retention, tamper resistance, and export controls**. Never log raw **phones, addresses, DEKs, KEKs, tokens, full ciphertexts, request bodies, or payload-carrying stack traces** unnecessarily.

### Distinguishing Decisions from Execution Outcomes

| State | Meaning |
| --- | --- |
| **DENY_DECIDED** | Policy evaluated denial. |
| **BLOCKED_BEFORE_DECRYPT** | Enforcement proved zero plaintext exited scope. |
| **ALLOW_SCOPED** | Policy permitted a defined action, without proving decrypt/egress completed. |
| **KMS_UNWRAP_SUCCEEDED** | One KMS call succeeded; **does not prove all local decrypts were valid**. |
| **PLAINTEXT_USED_FOR_APPROVED_ACTION** | Backend holds evidence field served an approved action. |
| **TRANSFER_ATTEMPTED/CONFIRMED** | Adapter dispatched data; verify recipient and outcome at source. |
| **DETECTED_AFTER_TRANSFER** | Misdelivery caught post-egress; trigger incident response rather than claiming blocked. |

### Useful Metrics

Track **KMS decrypt/unwrap volumes, unusual key use by workload, denial rates, cross-tenant attempts, decrypt-to-business-action ratios, services holding decrypt grants, bulk plaintext export attempts, cached-key TTL compliance, and exception aging**. Metrics must hold **minimal metadata**, keeping plaintext out of observability.

## 25. Decrypt Permissions Across APIs, Exports, Emails, and Partners

**Permission to decrypt inside a service** does not mean **permission to output raw values to recipients**. Re-verify permissions at emission boundaries.

### APIs

Status endpoints must never decrypt phones. Endpoints returning **masked phones** must prevent raw phones leaking through serializers, error handlers, caches, or traces.

### Batch Exports

Rights to view one record **never imply bulk export rights**. Govern **record sets, counts, purposes, recipients, field allowlists, expiry, storage/copies, and rates**. Never use a worker's KMS rights to dump entire tables for users limited to specific cases.

### Emails and Files

Decrypting to generate CSVs, PDFs, or notification files **creates plaintext files** needing classification, transit protection, recipient checks, and retention. DB disk encryption never protects files dropped onto broad file shares. Hiding spreadsheet columns or overlaying PDF boxes never replaces **stripping data from outputs**.

### Partner Integrations

Partners may receive ciphertext encrypted **exclusively for verified recipient keys**, or plaintext over secure channels when required. Both demand **data contracts, minimal fields, row scopes, usage limits, and retention**. Never hand **source-system KMS decrypt rights** to all partners.

### Event Brokers

Never publish decrypted full entities merely because brokers run TLS/at-rest encryption. **Retries, DLQs, replays, unrelated consumers, and analytics sinks** retain plaintext. Publish minimal events or references so consumers fetch data under live authorization.

## 26. Retention, Deletion, Revocation, and Crypto-Erasure

**Decryption permissions follow data lifecycles**, never replacing deletion rules:

- **Stop use:** halt decryption once purposes expire.
- **Revoke grants:** strip actor/workload/key permissions per policy; address live caches/sessions.
- **Delete data:** purge ciphertexts/envelopes/metadata and copies once eligible under retention/deletion rules.
- **Handle downstream:** govern partner exports/files per contracts and technical reach.
- **Crypto-erasure:** evaluate strictly when key scopes and copies satisfy conditions; never equate revocation with key destruction.

### Why Revocation Is Not Deletion

When a service loses Decrypt rights, ciphertext persists in DBs, another service may hold unwrapped DEKs, and recipients may hold downloaded files. Thus:

| Action | Achieves | Does Not Prove |
| --- | --- | --- |
| **Deny app permission** | Blocks new requests per business policy if PEP enforces. | Cached/exported raw data was erased. |
| **Revoke KMS grant** | Curbs new KMS calls per policy and propagation timing. | Memory-cached unwrapped DEKs stopped working immediately. |
| **Disable key** | Blocks key usage via one management path. | Key material vanished everywhere or cannot be re-enabled. |
| **Delete ciphertext** | Removes data from targeted storage. | Backups/replicas/search/partners were also purged. |
| **Destroy isolated DEK** | Renders linked ciphertext undecryptable when all crypto-erasure conditions hold. | Zero plaintext copies or shared-key impacts remain. |

**Never destroy a key shared across 10,000 records to delete one record** while 9,999 retain valid purposes. Deletion engineering requires **key hierarchies, DEK scoping, copy inventories, legal holds, and restore safeguards**.

### Retaining Proof of Authorization

Decrypt audits and deletion ledgers may hold linkable metadata. Assign separate retention schedules; never retain raw data longer "just in case proof is needed."

## 27. Backup/Restore and Legacy Key Usage Rights

Encrypted backups contain **wrapped DEKs and ciphertexts under legacy key versions**. Safe recovery requires:

1. **Keys remain decryptable** for validly retained data and authorized restores.
2. **Restore workloads** hold strictly scoped permissions without blanket access across all keys/tenants.
3. **Never restore stale ACLs/grants** reviving revoked permissions.
4. **Reconcile deletion ledgers** before exposing recovered data; prevent resurrecting expired or deleted records.
5. **Keep test/staging separate from production keys**; never copy prod credentials/keys downward.
6. **Test restores in isolated environments** with fixtures, legacy key versions, and current policies.

### Restores Must Not "Bypass Authorization to Rescue Data"

Operators executing restores do not automatically need to **view all plaintext**. Separate **restoring encrypted bytes** from **decrypting for validation** where feasible. Emergency inspections require bounded rights, reviewers, and audits.

### Conflict Between Key Destruction and Backup Retention

Destroying keys before backups pass valid retention renders obligated data unrecoverable. Keeping keys forever "just in case" expands legacy decryption surfaces. Maintain **key retention maps** aligned with data/versions, schedules, backup lifecycles, and purposes.

## 28. Threat Scenarios and End-to-End Testing

Test beyond successful AES-GCM decrypts. Decrypt permission suites require **negative tests** covering actors, workloads, objects, keys, purposes, fields, recipients, and lifecycles.

| Test Case | Fixture/Condition | Expected Result |
| --- | --- | --- |
| **Authorized contact** | Valid actor, service, active shipment, purpose, and key grant. | Decrypts solely needed field, executes allowed action, leaks zero excess data. |
| **Unauthenticated user** | No identity. | Denied prior to queries/key calls. |
| **Insufficient role** | Can view status yet lacks contact action. | Never decrypts phone, even if service holds KMS rights. |
| **Unassigned object** | Delivery role yet unassigned to shipment X. | Denied prior to decryption; phone hidden. |
| **Cross-tenant** | Identical `shipment_ref` across tenants A and B. | Actor A never decrypts tenant B. |
| **Unknown field** | Client asks for out-of-contract `payment_details`. | Denied or queued for review; never picks arbitrary keys. |
| **Purpose mismatch** | Reporting workflow asks for raw phone. | Denied; uses province/aggregates where suitable. |
| **Unknown `keyRef`** | Client passes alternate alias or mismatched metadata. | Ignores caller key choice; validates registry, rejects. |
| **Workload lacks KMS grant** | Service lacks unwrap permission. | Never falls back to admin/raw keys; audits reason. |
| **Wrong AAD** | Valid envelope with wrong tenant/field/record context. | AEAD tag fails; zero plaintext emitted. |
| **Tampered ciphertext/tag** | Flip test byte in envelope. | Authenticated decryption fails; outputs unusable. |
| **Malformed envelope** | Bad format/base64/nonce/tag. | Safely rejected; zero raw payload logging. |
| **KMS timeout** | Key service unresponsive. | Approved hold/retry/degradation; zero fail-open. |
| **Key grant revoked** | Access grant recently removed. | New calls blocked; cached DEK behavior verified. |
| **Stale cached response** | Result cache still holds phone post-revoke. | Never returns raw field to revoked actor. |
| **Assignment TOCTOU** | Carrier reassigned immediately after policy check. | Revalidates pre-transfer; withholds from prior recipient. |
| **Async retry** | Stale job retries after purpose ends. | Never decrypts or trusts stale permissions. |
| **Bulk enumeration** | Caller queries thousands of tiny records sequentially. | Row scoping and bulk limits/monitoring block overexposure. |
| **Rotation** | Old `KeyRef`/version serves data still within retention. | Decrypts per migration policy and live rights; zero downgrades. |
| **Expired break-glass** | Exception past expiry. | No longer decrypts under old exception. |
| **DB operator isolation** | Operator SELECTs ciphertext lacking key grants. | Zero plaintext extracted via tested paths. |
| **Malicious internal caller** | Peer service calls decrypt broker with broad service token. | Broker enforces business authz + actor context; denies. |
| **Plaintext log leak** | Fixture holds distinct synthetic marker. | Marker absent from logs/traces/tickets. |
| **Export recipient mismatch** | Valid KMS grant yet unapproved external recipient. | Transfer blocked despite decryptability. |
| **Backup restore** | Legacy snapshot holds ciphertext and pre-revoke grants. | Current key/asset/deletion policies reconciled. |
| **Crypto-erasure claim** | Key shared across objects or backups holding plaintext. | Refuses claiming erasure complete when conditions fail. |
| **Schema change** | New encrypted field added to entity. | Legacy roles/services do not auto-inherit decrypt rights. |
| **Monitoring coverage** | KMS unwrap audited yet local decrypts unlogged. | Reports incomplete coverage rather than claiming full counts. |

### Which Layers Need Testing?

**Unit tests** for policy logic, AAD/formats, field mappings; **integration tests** for SQL projections, authorization, KMS adapters/mocks, caches, serialization; **system tests** for roles/tenants, async jobs, partner transfers, audits, and restores. Against live KMSs, use **approved key/tenant fixtures**, never decrypting real customer data or dumping keys into CI logs.

### Never Confuse "Key Operation Succeeded" with "Authorized Business Use"

Asserting **KMS Decrypt returned 200** never proves the actor may view the value. Conversely, a PDP `ALLOW` never guarantees PEPs stop alternate key paths. Verify **both plaintext boundaries and actual egress destinations**.

## 29. Gherkin Acceptance Criteria

~~~gherkin
Feature: Least-privilege decrypt permission

  Scenario: A status viewer does not need contact decryption
    Given a customer is authorized to view their shipment status
    And the shipment stores encrypted contact details
    When the customer requests only the shipment status
    Then the service reads only the permitted status fields
    And no contact decryption operation is performed

  Scenario: A delivery worker decrypts only the assigned shipment
    Given a delivery worker has an active assignment for shipment A
    And the worker is not assigned shipment B
    And contact is needed for the approved delivery purpose
    When the worker requests contact action for shipment A
    Then the service permits only the required contact field
    And the operation is audited without raw personal data
    When the worker requests contact action for shipment B
    Then the service denies access before decrypting contact data

  Scenario: A KMS permission cannot override a missing data permission
    Given a service account is allowed to unwrap an approved tenant key
    But the end-user lacks authorization for the requested record
    When the end-user invokes the contact operation
    Then the service does not decrypt the record
    And the key service permission is not treated as business approval

  Scenario: Caller supplied encryption metadata is not trusted
    Given the caller provides another tenant's key reference
    And the caller submits a forged approval flag
    When the decrypt broker evaluates the request
    Then it resolves the trusted asset and key scope independently
    And the request is denied for a scope outside caller authorization

  Scenario: Revocation applies to cached and asynchronous paths
    Given a carrier was previously assigned a shipment
    And a contact request remains queued
    When the shipment is reassigned to another carrier
    Then the queued request is reauthorized before data use
    And no contact data is sent to the former carrier

  Scenario: KMS outage does not enable fallback key use
    Given decrypt requires an approved managed key operation
    And the key management service is unavailable
    When a protected field is requested
    Then the workflow uses its approved safe fallback
    And no static backup key or unverified decrypt permission is used

  Scenario: Restore does not reactivate stale permission
    Given a tenant contact field was deleted under an approved policy
    And an older encrypted backup still contains that field
    When a recovery environment restores the backup
    Then deletion decisions and current access policy are reconciled
    And the field cannot be served solely using a previous key grant
~~~

These are **sample acceptance criteria**, not proof executed on a live system. When implementing, define observable signals: **DB queries omit prohibited fields, KMS adapters aren't called on denials, brokers emit no raw DTOs, caches respect auth updates, and audits exclude personal data**.

## 30. End-to-End Scenario: Decryption Rights in a Multi-Tenant Delivery Platform

### 30.1. Context

Components:

- **Orders DB**: `order_ref`, `tenant_ref`, `status`, `province_code`, and encrypted delivery contacts.
- **Delivery API**: helps assigned carriers contact recipients.
- **Customer API**: returns order statuses to authenticated customers.
- **Support**: agents handling assigned tickets occasionally needing contact details.
- **Analytics**: provincial/monthly order counts.
- **Object Export**: creates approved delivery files.
- **KMS**: manages per-tenant/dataset keys per design.
- **Redis, queues, logs, backups**: copies/tasks with separate lifecycles.

**Initial design:** engineers grant all service accounts KMS Decrypt on a shared key group. Every service invokes `getOrderFull(orderRef)` and hides fields on serialization. The decrypt broker accepts caller-provided `keyRef` and `purpose`. Audits record only `workload`, hiding the real user or actor.

### 30.2. Vulnerabilities

| Issue | Why Dangerous | Recommendation |
| --- | --- | --- |
| **Single shared KMS grant** | Analytics/status services can decrypt out-of-task fields. | Minimal per-workload key scopes/grants. |
| **`getOrderFull`** | Loads all encrypted fields needlessly. | Field- and row-scoped projections. |
| **Caller-supplied `keyRef`** | Risk of decrypt oracle / confused deputy. | Resolve keys via trusted asset registries. |
| **Caller-declared `purpose`** | Easy purpose spoofing. | Trusted workflow/purpose registries and conditions. |
| **Workload-only audits** | Cannot trace which human/actor triggered decryption. | Correlate actor/workload/purpose/field/outcome. |
| **Missing assignment check** | Carriers can grab contacts for unassigned orders. | ReBAC/row authorization on active assignments. |
| **Full plaintext caching** | Exposure persists past revocation. | Avoid caching unnecessarily; enforce scope/TTL/revalidation. |
| **Exporting all rows** | Holding key capability doesn't authorize bulk sharing. | Dedicated export contracts/recipients/fields/rows/expiry. |

### 30.3. Target Design

| Workload | KMS Capability | Business Permission |
| --- | --- | --- |
| **Customer status API** | Zero contact decrypt grants. | View status for authorized orders only. |
| **Delivery Service** | Unwrap/decrypt on approved delivery contact keys. | Contacts for active assignments, matching method/purpose, record by record. |
| **Support Service** | Field/dataset-scoped for ticket workflows. | Decrypt only when ticket and actor are assigned; zero bulk. |
| **Analytics** | Zero raw contact decryption. | Projections/aggregates within tenant scope. |
| **Data backup worker** | Copies encrypted envelopes without decrypting. | Backups per retention and separate restore rights. |
| **Security key admin** | Governs key policies per authority. | Never granted automatic export of customer plaintext. |

**Minimum requirement:** sync jobs and partner adapters must verify active assignments/recipients at data use. If states change, never send plaintext from stale decisions. **Fields needing no decryption should be dropped from flows at the source.**

### 30.4. A Hypothetical Incident

After Carrier A is unassigned, an **event retry** re-dispatches an already-decrypted contact payload. The Delivery API denies new calls, yet the retry worker consumes **plaintext from the queue**.

**Analysis:** KMS key grants and API authorization worked on fresh requests, yet **the worker/queue path skipped revalidation**. This is a **data-flow and egress** bug that rotating keys alone will not cure.

**Remediation:** restrict queue access, halt dispatch, identify leaked payloads/recipients, preserve minimal evidence, and execute incident procedures; replace plaintext queue messages with **`record_ref` + scope/expiry**, reauthorize on execution, add retry/assignment-change integration tests, and govern recipient copies.

## 31. Practical Exercise: Designing Decrypt Permissions for a Booking Platform

### 31.1. Prompt

A multi-tenant booking system stores:

~~~text
appointment_ref, tenant_ref, customer_ref, service_type,
location_code, appointment_status, appointment_time,
contact_email_ciphertext, contact_phone_ciphertext,
free_text_note_ciphertext, payment_reference,
auth_secret_ref, asset_version, updated_at
~~~

Components: **Booking API, Notification Service, Support, Analytics, Payment Adapter, KMS, DB, Redis, queues, object exports, backups, and staging**.

Business needs:

- Customers view their own appointments and statuses.
- Notification Service sends reminders via **email or SMS** per selected channel under valid processing rules.
- Support handles only assigned tickets/cases.
- Analytics needs only appointment totals by location/week.
- Payment Adapter requires data per approved payment processing contract.
- Rare emergency support cases may need bounded exceptions.

Current design **grants Decrypt to every production service**, lets callers supply arbitrary `tenant_ref`, `purpose`, `key_ref`, shares one DEK across all tenants, caches plaintext contacts in Redis, and captures request bodies in APM on errors. When users lose permissions, the app merely hides the contact button in the UI.

### 31.2. Requirements

1. Build an **actor × workload × action × tenant/object × field × purpose** matrix, listing at least four DENY cases.
2. Tabulate **who needs KMS Encrypt, Decrypt/Unwrap, GenerateDataKey, ManageGrants, and Rotate**, with rationale and approvers.
3. Explain why a **KMS IAM grant** never proves a Support Agent may view Appointment X's phone.
4. Propose **DTO/SQL projections** for Booking API status omitting encrypted contacts.
5. Design **Notification Service** to decrypt email only for email reminders and phone only for SMS reminders rather than granting both to every job.
6. Define **TrustedRequestContext** and trusted resolution of tenant/`keyRef` to block confused deputies.
7. Define **AAD/encryption context** with stable components, explaining why AAD is not authorization.
8. Select a **key hierarchy** across environments/tenants/datasets or objects, detailing cost, blast radius, and restore trade-offs.
9. Diagram **PDP → PEP → row projection → KMS/AEAD → business action → egress** with audit points.
10. Handle **ticket assignee changes** while notifications or support jobs wait in queues.
11. Design **JIT/break-glass grants** covering requester, reviewer, fields, record scope, purpose, expiry, and post-use reviews.
12. Plan for **KMS unavailability** without hardcoded backup keys or skipping access checks.
13. Describe **key rotation/revocation** and DEK cache effects without treating rewrapping as fixing DEK compromise.
14. Build a **test matrix of at least twelve cases** covering cross-tenant, wrong AAD, denied actors, KMS-allowed yet business-denied, bulk exports, stale caches/retries, key rotation, fail-safe behavior, log leaks, and restores.
15. Design audit events logging solely **`actorRef`, `workloadRef`, `keyScopeRef`, tenant/object/field IDs, purpose, rule/version, outcome, correlation ID** and proper retention.
16. Explain why **encrypted contacts** do not permit keeping exports, plaintext logs, or real test data forever.

### 31.3. Guided Solutions

| Function | KMS Decrypt for Contacts? | Application Scope |
| --- | --- | --- |
| **Booking status** | No. | `appointment_ref`, status, and time for authorized bookings only. |
| **Email reminder** | Conditional: email. | Due appointment, valid email channel, matching tenant/record and purpose. |
| **SMS reminder** | Conditional: phone. | Similar, without requiring email. |
| **Support** | Conditional per ticket. | Active assignment, permitted fields, zero bulk exports. |
| **Analytics** | No. | Aggregates by `location_code` and week. |
| **Payment** | No default contact decrypt. | Strictly payment contract fields. |
| **Backup** | Usually no decryption needed. | Back up ciphertexts/wrapped DEKs and govern restores. |

**Passing solutions** enforce **default deny at both KMS and application layers**, live authorization by tenant/record/field/purpose, plaintext-free queues, and verification that **end recipients receive zero unneeded data**.

## 32. Anti-Patterns to Avoid

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| "Service has KMS Decrypt, so all service users can view." | Confused deputy; service becomes a decrypt oracle. | Check actor/record/field/purpose before decrypting. |
| Granting wildcard Decrypt on all keys. | Huge blast radius, hard tenant isolation. | Least-privilege grants per workload/key scope. |
| Passing client `keyRef`/tenant straight to KMS. | Cross-tenant access and metadata injection. | Trusted asset/key registries + verified identity. |
| Treating AAD as proof the caller is authorized. | Authenticates ciphertext, not business actors. | Independent authorization checks. |
| Checking only generic employee/support roles. | Reads out-of-case/cross-tenant records. | ReBAC/ABAC and field-level authorization. |
| Hiding Decrypt buttons only in the UI. | APIs/SDKs/batches remain exposed. | PEPs in backends, workers, and decrypt brokers. |
| Checking permissions after decryption. | Plaintext hits heaps, logs, traces prior to deny. | Check prior to key operations and prior to egress. |
| Fetching full entities then stripping fields. | Overprocessing and leaks via caches/serializers. | SQL/DTO projections. |
| Treating KMS audits as counting all decrypted records. | One DEK decrypts many records locally unlogged by KMS. | App/business audits + key-operation audits. |
| Returning raw phones from every contact-checking API. | Over-sharing to recipients. | Flags/masked outputs or action receipts. |
| Unbounded DEK/plaintext caches. | Delayed revocation, large exposure surface. | Skip caching where unneeded; TTLs/scopes/revalidation. |
| Storing plaintext in queues for retries. | Stale jobs deliver to wrong recipients. | Queue references only; live reauthorization. |
| "Revoked grant means data is deleted." | Ciphertexts, key caches, and exports persist. | Retention/deletion and downstream governance. |
| Rewrapping KEKs to fix exposed DEKs. | Old DEK still decrypts ciphertexts. | Re-encryption/incident response. |
| Using hardcoded keys on KMS errors. | Backdoors bypassing IAM controls. | Approved safe fallbacks. |
| Skipping AEAD tags on decrypt errors. | Accepts tampered or wrong-context data. | Reject authenticated decryption failures. |
| Key admins default to exporting raw customer data. | Breaks separation of duties. | Separate key management from business data reads. |
| Unexpired break-glass grants. | Sensitive permissions persist permanently. | Scopes, expirations, approvers, independent reviews. |
| Backup restores reviving old grants. | Reopens revoked access and deleted records. | Reconcile live IAM/policies/deletion ledgers. |
| Treating disabled keys as cryptographic erasure. | Re-enableable or alternate keys remain. | Assess destruction, key copies, and plaintext copies. |
| Treating encrypted exports as waiving permissions. | Keyed recipients can read every field. | Recipient/purpose/field/row controls. |
| Logging ciphertext/`keyRef` + actor metadata forever. | Accumulates linkable personal metadata. | Audit minimization and retention. |
| Testing staging with production keys. | Opens production decryption in weaker envs. | Separate keys/environments and synthetic fixtures. |
| New schema fields auto-inheriting Decrypt rights. | Silent permission creep. | Default-deny unknown fields and schema reviews. |

## 33. Decrypt Permission Implementation Checklist

1. **Have cryptographic capabilities been separated from data authorization?** KMS allow does not become business allow?
2. **Are both actors and workloads authenticated?** Client headers/claims never trusted blindly?
3. **Are tenants and records verified against trusted sources?** Never trust object IDs without checking permissions?
4. **Are field/purpose mappings concrete?** Does the service truly need full plaintext?
5. **Are view, masked view, decrypt-for-task, and export separated?** Each action scoped distinctly?
6. **Are `KeyRef`/DEK mappings trusted?** Callers barred from picking arbitrary keys?
7. **Is KMS least privilege enforced?** No broad Decrypt/ManageGrants/Rotate grants beyond need?
8. **Are permissions narrowed per tenant/dataset or object where needed?** Does key hierarchy truly shrink blast radius?
9. **Are AAD/encryption contexts properly bounded?** Contexts secret-free and never treated as actor auth?
10. **Are decrypt brokers defended against confused deputies?** Callers barred from decrypting arbitrary ciphertexts?
11. **Does authorization run prior to key operations?** Zero raw logging/caching before denial?
12. **Are SQL/DTO projections narrow?** Never loading full entities only to drop fields later?
13. **Are key admins separated from data users?** No unreviewed all-in-one roles?
14. **Do JIT/break-glass grants expire with owners?** Independent reviews and hard prohibitions preserved?
15. **Do async/retry/TOCTOU paths revalidate?** Assignment and recipient shifts never reopen old permissions?
16. **Are DEK/plaintext caches governed?** TTLs, permissions, revocation lag, heap dumps, and distributed caches?
17. **Do KMS outages trigger safe fallbacks?** Zero hardcoded keys, policy bypasses, or skipped AEAD tags?
18. **Do audits record both actors and workloads?** Linking key ops and business actions without raw data?
19. **Are bulk decrypts/abnormal key usage detected?** Tracking rates, record counts, tenants, fields, and exceptions?
20. **Are output recipients reviewed?** Service decryption never implies unrestricted partner egress?
21. **Are events, logs, search, caches, and files protected?** Preventing uncontrolled ciphertext/DEK/PII duplication?
22. **Are rotation/re-encryption tested?** Never confusing KEK rewrapping with rotating DEKs or fixing compromised keys?
23. **Does revocation cover key caches/sessions?** Never promising instant global effect lacking proof?
24. **Are retention/deletion tied to key scopes?** Never destroying shared keys holding valid data?
25. **Do backup/restores reconcile current permissions?** Preventing deleted records or stale permissions from resurfacing?
26. **Are negative tests complete?** Cross-tenant, wrong AAD, expired grants, KMS denials, malformed envelopes, denied actors?
27. **Do test environments use synthetic data and separate keys?** Keeping production ciphertexts/keys out of CI logs?
28. **Are reviews triggered when adding services, tenants, fields, partners, or purposes?** No implicit grant inheritance?

## 34. Summary

**Decrypt permission is the authority to exercise a cryptographic capability within an approved context—not a blanket license to read all encrypted data.** A system can configure KMS cleanly yet expose plaintext if decrypting services become **confused deputies**, skip object authorization, share overly broad DEKs, return unneeded fields, or spill plaintext into queues and logs.

Solid designs unite **workload/key IAM**, **actor/tenant/record/field/purpose authorization**, **live versions/assignments**, **AEAD context validation**, **query/DTO data minimization**, **post-decrypt recipient verification**, and **minimal auditing**. Decryption should execute **immediately prior to approved actions**, inside trusted services, never broadening scope from self-declared client claims.

Within the classification and minimization module, the goal is never "more decrypting services make things convenient," but ensuring **data is collected, decrypted, used, shared, and retained strictly when genuinely required, under clear policies and verifiable evidence**. Permissions must also be **revoked, rechecked on workflow shifts, and governed across copies, key caches, backups, retention, and deletion** throughout the lifecycle.
