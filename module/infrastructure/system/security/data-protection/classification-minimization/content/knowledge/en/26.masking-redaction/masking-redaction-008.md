# Dynamic masking: Masking data dynamically by recipient, purpose, and access context

> **Chapter:** Masking and redaction  
> **Topic:** Dynamic masking  
> **Scope:** Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, dynamic masking is an access-time disclosure control. It connects inventory, sensitivity labels, purpose, field/record-level permissions, masking and redaction, encryption, retention, deletion, and data controls across logs, APIs, files, copies, and test environments.

## Learning objectives

After this lesson, learners can:

1. Explain **dynamic masking** as obscuring or transforming values **based on policy and read-time context**, rather than modifying source values in the data store.
2. Distinguish **full masking, partial masking, format-preserving display, tokens/references, derived statuses, and aggregation** from **static masking, true redaction, encryption, pseudonymization, and anonymization**.
3. Design display decisions by **actor, action, tenant, purpose, task relationship, label, field, record, channel, time, and data state**.
4. Enforce the sequence **row authorization → field disclosure decision → projection/transformation at trusted boundary → output minimization**, never substituting masking for authorization.
5. Apply these principles in **APIs/DTOs, Spring Boot, SQL/views, data warehouses, GraphQL, exports, search, logs, and streaming**, recognizing the limits of database dynamic data masking.
6. Control **side channels** via filtering/sorting/counting, pagination, errors, caching, query inference, metadata, data linkage, and downstream-collected content.
7. Integrate dynamic masking with **application-level encryption, key access, retention, data accuracy, access revocation, label conflicts, and data copies**.
8. Write pseudo policy-as-code, illustrative code, and test matrices proving raw data does not cross boundaries to unauthorized recipients.

## 1. What is dynamic masking?

**Dynamic masking** is a mechanism that produces **a disclosure-permitted representation at the moment an actor/consumer accesses data**, grounded in active policy and context. Source values typically remain unchanged inside protected systems; responses or query results are **omitted, masked, aggregated, or converted into less-disclosing forms** for recipients who do not need raw values.

For example, consider a verified contact number in a delivery system:

~~~text
Raw in protected zone:       +84 90 123 4567
Support viewing status:      •••• 4567
Assigned courier:            Contact relay reference
Regional analytics:          No phone number
Investigation reviewer:      Raw only per approved case and permission
Unassigned user:             No record access
~~~

The values above are illustrative only. Specific masking forms must fit purpose; **the last 4 digits can still be personal data** or aid identity correlation. Often a **contact relay or verified status** is safer and more sufficient than exposing a partial raw contact.

Core point: **the same source field can yield different outputs for different actors and purposes**. It does not automatically update or delete raw data in the database, nor fix already-existing copies.

### 1.1. What is dynamic about it?

Dynamic behavior lies in evaluating **active policy on each request/job/query** or at designed reauthorization checkpoints. Decisions can change when:

- an actor changes roles or leaves a case;
- a shipment moves from `IN_PROGRESS` to `COMPLETED`;
- a label escalates in sensitivity after review;
- purpose or processing conditions change;
- a temporary JIT grant expires;
- a recipient needs only aggregates instead of raw;
- a record is flagged as disputed;
- a new policy version is published.

**Replacing characters with asterisks on the frontend is not real security-grade dynamic masking.** If the browser receives full values and masks them via CSS/JavaScript, raw data sits in network responses, memory, DevTools, and possibly analytics.

## 2. How masking differs from redaction, encryption, and deletion

| Mechanism | Primary effect | Does source remain? | What is NOT guaranteed |
|---|---|---|---|
| **Dynamic masking** | Transforms/reduces data on read by context | Usually yes | Does not delete data or all copies |
| **Static masking** | Creates persistently transformed data, typically for copies/tests | Source may remain; test copy changes | Not automatically anonymous; does not solve all linkage risks |
| **True redaction** | Strips information from documents/releases | Source may remain | Does not automatically recall earlier releases |
| **Application-level encryption** | Protects data before storage/crossing boundaries | Remains as ciphertext | Does not reduce need for raw or decrypt permissions |
| **Tokenization** | Replaces values with tokens; mapping managed separately | May remain in vault | Tokens remain linkable |
| **Pseudonymization** | Reduces direct linkage via pseudonyms with separate extra info | Usually linkable via mapping | Not anonymization |
| **Anonymization** | Processes to prevent identification under evaluated criteria/context | Depends on design | Cannot be assumed merely from masking one field |
| **Data deletion** | Removes data from scope/stores per lifecycle | Copies/exceptions may remain | Does not automatically revoke all permissions elsewhere |
| **Access revocation** | Blocks new access by actor when rights end | Usually remains | Does not erase files already downloaded by recipient |

**Dynamic masking is a disclosure control**, not permission to collect more. If a consumer only needs a status code, **sending neither raw nor masked fields** remains the more minimal option.

### 2.1. Distinguishing document redaction

A PDF **covered visually in black** while retaining text layers or annotations still leaks content; that is not **verified true redaction**. Dynamic masking in a viewer can assist reading sessions, whereas **downloaded files** must be produced as truly redacted/limited versions with hidden layers inspected if the recipient may not see raw.

## 3. Threat model: whom and what does dynamic masking protect against?

Common risks:

- Internal staff looking up order statuses without needing plaintext contact numbers.
- Partners needing only to know whether a profile is verified.
- BI roles holding query access to more columns than statistics require.
- APIs returning raw entities while clients drop sensitive fields.
- Logs/traces recording raw responses prior to masking.
- Shared caches saving raw responses and serving them to lower-privilege users.
- Callers guessing raw values via filters, sorts, counts, errors, or exports.
- A service retaining stale `ALLOW` policy caches after losing an assignment.
- OCR text or free-text fields holding sensitive info lacking explicit field labels.
- Users with masked access hitting another endpoint to download raw files.

### 3.1. Trust boundaries

A design goal is ensuring **plaintext never leaves trusted boundaries to unapproved recipients**. Distinguish:

1. **Storage:** may store raw or ciphertext per policy.
2. **Trusted compute:** processes data needed to mask/aggregate.
3. **Decision boundary:** verifies actor, task, purpose, row, field, and label.
4. **Egress boundary:** emits responses, events, files, logs, or data products to recipients.

If masking occurs **after** a gateway logged full bodies or a producer emitted raw events, excess data already crossed the boundary before masking.

### 3.2. Key limitations

Dynamic masking does not by itself defend against actors holding authorized raw permissions who misuse data, compromised client devices, or plaintext in service RAM. **Least privilege, audits, rate limits, purpose controls, monitoring, and endpoint security** are still required.

## 4. Identifying which fields to mask by purpose

Dynamic masking begins with **field inventory and purpose**, not regexes.

| Field/category | Illustrative purpose | Less-disclosing form that may suffice | Notes |
|---|---|---|---|
| `recipientPhone` | Confirm right order | Last 4 digits or `contactVerified` status | Trailing digits remain identifying |
| `recipientPhone` | Delivery contact | Relay contact/token | Raw only when genuinely needed |
| `deliveryAddress` | Operational reporting | `RegionCode`/zone aggregate | Never emit detailed street addresses |
| `paymentInstrument` | Identify payment method | Brand + last 4 if policy allows | Never expose full PAN |
| `email` | Confirm registration | Masked email or status | Domain/prefix can still be sensitive |
| `dateOfBirth` | Verify age eligibility | `ageEligible` or `ageBand` | Thresholds require control |
| `identityDocument` | Confirm verification | Verified status + `evidenceRef` | Images and OCR carry separate lifecycles |
| `healthNote` | Coordinate non-medical ops | Do not emit field | Masking does not substitute for purpose |
| `freeTextNote` | Specialized task | Reviewed excerpt or hide fully | PII may sit inside free text |
| `GPS`/location | Logistics stats | Coarse region/time | Assess small groups and linkage |
| `IP`/`device ID` | Technical diagnostics | Event code or scoped hash/token | Hashes are not automatically anonymous |
| `signed URL`/`token` | Display or support | Omit from logs/BI | May act as bearer secrets |

**Do not apply a single generic mask to every `Confidential` field.** One field may need **full suppression**, another **status-only**, while raw access needs dedicated authorization.

### 4.1. "Optional" and "mask" are separate questions

A field **unneeded for collection** should not be collected just to mask it later. A field needed for task A yet unneeded for task B should be **omitted from B's output**, rather than always returning masked values. Minimize data first, then pick representations for fields that genuinely belong.

## 5. Disclosure/masking modes

| Mode | Behavior | Example | Risk |
|---|---|---|---|
| **`OMIT`** | Field absent from output | Do not return `recipientPhone` | Clients might infer via field presence if schemas fluctuate |
| **`NULL`/`UNAVAILABLE`** | Return unauthorized/unavailable status per contract | `phoneStatus=RESTRICTED` | Must distinguish genuine `NULL` from withheld |
| **`FULL_MASK`** | Replace full value with placeholder | `"••••"` | Length or special placeholders may leak |
| **`PARTIAL_MASK`** | Keep only approved slice | `"•••• 4567"` | Trailing digits/domains remain identifying |
| **`COARSE_GRAIN`** | Reduce precision | District instead of exact address | Small groups may remain identifying |
| **`STATUS_ONLY`** | Return task conclusion only | `documentVerified=true` | Conclusions can still be sensitive |
| **`REFERENCE`/`TOKEN`** | Replace with controlled access handle | `contactRelayRef` | Mapping needs protection; remains linkable |
| **`AGGREGATE`** | Controlled summaries | `ordersByRegion` | Query differencing and small groups |
| **`REDACTED_DOCUMENT`** | Generate document with true region removal | Narrowly released PDF | Must verify text layers/metadata |
| **`RAW`** | Expose source value | Exact address | Only when authorization and purpose align |
| **`DENY`** | Refuse resource/action access | Safely designed HTTP status | Never substitute masking for denying the entire record |

**`OMIT` differs from `DENY`**: an actor lacking record access must be blocked cleanly rather than receiving a star-filled object revealing the sensitive resource exists.

### 5.1. A less-disclosing representation is not always character masking

If Support only needs confirmation that a valid contact exists, a **boolean `contactVerified`** beats `"****4567"`. If Analytics only needs regional order counts, **aggregation** beats sending masked address records.

## 6. From policy to runtime decision

Dynamic masking typically requires at least these attributes:

| Dimension | Example |
|---|---|
| Actor identity | `userRef`/`serviceRef`, `tenantRef`, account state |
| Role/entitlement | Support, Courier, Analytics; specific permissions |
| Relationship | `assigned_to` shipment/case, delegated access |
| Action | `read_summary`, `read_masked`, `read_raw`, `export`, `share_external` |
| Purpose | `active_delivery`, `support_case`, `incident_review` |
| Record scope | `orderRef`, `caseRef`, tenant, owner |
| Field | `recipientPhone`, `address`, `identityDocument` |
| Label/category | `Confidential`/`Restricted` and category |
| Lifecycle | `active`/`completed`, disputed, retention-restricted |
| Channel | API, UI, export, event, webhook, BI |
| Device/session/time | Approved context, validity |
| Policy version | Published rule, effective decision |

### 6.1. Example permission matrix

| Actor/purpose | Order permitted? | `recipientPhone` | `address` | `document` |
|---|---|---|---|---|
| Customer viewing own order | By ownership | `MASKED` or raw in dedicated flow | Shown per subject rights | Approved files only |
| Support handling status | Assigned cases only | `MASK_LAST4` when verification needed | `REGION_ONLY` | `OMIT` |
| Courier delivering | Active assigned trip only | `RELAY` or limited `RAW` | `RAW` delivery address | `OMIT` |
| Courier post-delivery | No active assignment | `DENY` raw; task status allowed | `DENY` raw | `DENY` |
| Analytics | Approved datasets/reports only | `OMIT` | `REGION_AGGREGATE` | `OMIT` |
| Security reviewer | Per case/JIT/break-glass | `RAW` if genuinely needed | `RAW` if genuinely needed | Controlled viewer |
| Partner notification | Approved events | `OMIT` | `OMIT` | `OMIT` |
| Stranger/other tenant | No | `DENY` | `DENY` | `DENY` |

This is a **reference business matrix**, not a universal legal rule. Data subject rights to their own information and essential operational tasks must follow applicable policies rather than copying an illustrative matrix verbatim.

### 6.2. Do not choose modes by role alone

An actor with role `Support` unassigned to Case A **has no masked-access right to Case A solely by role**. Conversely, a specially authorized reviewer may receive time-bounded raw access. **Row/case/purpose** conditions must evaluate before picking a mask.

## 7. Proper enforcement order: Row, field, output

A secure design typically follows this order:

~~~mermaid
flowchart TD
    A[Actor/consumer request] --> B[Authenticate + trusted tenant]
    B --> C[Authorize action and row/case scope]
    C --> D{Authorized on resource?}
    D -->|No| E[Safe DENY + audit metadata]
    D -->|Yes| F[Load purpose, field labels, assignment, policy]
    F --> G[PDP selects field mode + obligations]
    G --> H{Raw needed for output?}
    H -->|No| I[Project status/ref/aggregate]
    H -->|Yes, permitted in trusted compute| J[Minimal fetch/decrypt]
    J --> K[Server-side mask or raw per decision]
    I --> L[Response DTO allowlist]
    K --> L
    L --> M[No raw logging/cache/export outside policy]
    N[Revoke/label/workflow changes] --> F
~~~

### 7.1. Row-level authorization is a prerequisite

Even a message saying "this order has a contact number" can reveal **the existence or linkage of a record**. Therefore, verify the actor may know the record/case exists before returning any masked field.

### 7.2. Mask early without leaking inside the pipeline

Ideally, **projection/granularity reduction happens as close to the authorized source as possible**. If the backend loads raw, passes it across several services, and masks just before the UI, data can linger in logs, traces, queues, caches, or intermediate services.

### 7.3. `DENY`, `OMIT`, `MASKED`, and `RAW` carry distinct meanings

A policy engine should return explicit **actions and obligations**, not a single object-wide boolean `ALLOW`. On the same record, an actor may hold `read_status` without `read_raw_phone`; the latter must be denied or served only masked via a contract-compliant endpoint, never silently upgraded to raw.

## 8. PDP/PEP, PIP, and where masking executes

- **PAP** governs policies, approvals, and versions.
- **PDP** computes disclosure-mode decisions from actor, purpose, labels, and resource.
- **PIP** supplies verified attributes: roles, assignments, tenants, labels, workflows, revocation versions.
- **PEP** enforces decisions when fetching data, building DTOs, running queries, or downloading files.
- **Audit/reconciliation** verifies effectiveness across real read paths.

### 8.1. Where to mask?

| Point | Advantage | Limitation |
|---|---|---|
| Database view / policy engine | Limits data leaving DB for some roles/queries | Privileged SQL readers or other queries may bypass |
| Backend application / service | Understands purpose, case, assignment, recipient; returns narrow DTOs | Raw entered process; must control logs and code paths |
| API gateway | Uniform egress enforcement | May lack full field/row context; bodies may already be logged |
| BI semantic layer | Expressive dataset/role rules | Direct queries/other tables may bypass |
| File export service | Produces dedicated redacted/projected files | Issued files become independent copies |
| Browser/frontend | UX display support | **Not a security boundary** if browser receives raw |

Complex systems may combine multiple PEPs; ensure **every path to sensitive data obeys policy**, avoiding the assumption that the main API is the only door.

### 8.2. Avoid trusting client-asserted PIP data

Never accept requests sending **`role=admin`, `dataLabel=Public`, `canViewRaw=true`, or another `tenantId`** as decision inputs. Resolve roles/relationships from trusted sources, labels from catalogs/owners, and context from the server.

## 9. Dynamic masking in databases: useful, with limits

Some database engines offer **dynamic data masking** returning masked values to unprivileged principals. Enforcement strength and bypass vectors depend on **product, configuration, and version**. Never assume a DB feature blocks every SQL-querying actor.

### 9.1. Distinguishing output masking from data-at-rest protection

A DB may store raw phones in a table while returning `"****4567"` to certain roles. **`SELECT` privileges on tables, views, bulk exports, schema owners/admins, query predicates, backups, and replication** can provide alternate ways to read or infer data. **Dynamic data masking does not encrypt columns.**

### 9.2. Row filtering must work alongside

If an actor may view only tenant A's orders, masking phones across every record **does not stop the actor from seeing tenant B's order IDs**. Enforce **row-level security or service-verified predicates** first, then apply field modes.

### 9.3. Illustrative query-time SQL

~~~sql
-- Pseudo-SQL illustrating projection, not a complete security mechanism.
-- :trusted_tenant and :approved_mode come from server-side PDP;
-- never read directly from the client.

SELECT
    order_ref,
    status,
    CASE
        WHEN :approved_mode = 'RAW'
            THEN recipient_phone
        WHEN :approved_mode = 'LAST4'
            THEN CONCAT('**** ', RIGHT(recipient_phone, 4))
        ELSE NULL
    END AS recipient_contact_display
FROM orders
WHERE tenant_ref = :trusted_tenant
  AND order_ref = :authorized_order_ref;
~~~

Limitations of this pattern:

- The DB engine **still accesses raw `recipient_phone`** while evaluating the expression.
- `RIGHT`/`CONCAT` behave inconsistently across DBs and cannot handle all formats.
- Does not protect against accounts able to query the table directly without DB/role isolation.
- **`:approved_mode`** must derive from a verified decision for actor, purpose, and record.
- Reading raw and exporting may need **separate endpoints, views, or principals**.
- For unneeded fields, **not `SELECT`ing raw columns** beats masking in the output.

### 9.4. If using built-in database masking

Verify via exact-version documentation and live tests:

- which roles/principals see raw;
- how `UNMASK` or equivalent privileges are granted;
- whether bypasses exist via views, functions, copy/export, or owners/admins;
- what predicates, sorts, aggregates, joins, and errors expose;
- what snapshots, replicas, logs, and backups store;
- whether policies support purpose/assignment or roles only;
- how shared DB/service accounts affect role mapping.

**Never rely solely on a DB DDM attribute to stop broad-query adversaries from reading raw.**

## 10. SQL views, row-level policies, and data products

A design may create **detailed views for authorized actors** and **restricted views** for other needs. For example, reporting uses only:

~~~sql
-- Illustrative example: tenant filtering, dataset permissions,
-- and small-group protection thresholds must be enforced separately.
SELECT
    region_code,
    COUNT(*) AS order_count
FROM approved_orders_for_reporting
GROUP BY region_code;
~~~

Instead of letting Analytics query the full `OrderEntity` and mask addresses, **a data product exposing only region and aggregates** shrinks raw exposure.

### 10.1. Views do not enforce policy if owners still have table `SELECT`

If a BI account keeps `SELECT` on the base table, it bypasses the view. Separate principals, revoke direct privileges, and audit **notebooks, ETLs, warehouses, BI extracts, and scheduled exports**.

### 10.2. Avoid query rewrites that alter meaning

Masking a field to `NULL` can mislead consumers into thinking **no real value exists**, corrupting reports and decisions. Use explicit contracts representing **`REDACTED`/`UNAVAILABLE_BY_POLICY`** when needed rather than fabricating a business value.

## 11. Spring Boot: narrow DTOs and policy decisions

A status endpoint need not decrypt raw phones. For endpoints displaying contacts, the service should **authorize the record first**, choose a mode, and handle raw only inside a controlled boundary.

### 11.1. Pseudo Java domain model

~~~java
// Structural illustration; not a standalone compilable application.
public enum DisclosureMode {
    DENY, OMIT, FULL_MASK, LAST4, RELAY_REF, RAW
}

public record DisclosureDecision(
    DisclosureMode mode,
    String policyVersion,
    String reasonCode
) {}

public record ContactDisplay(
    String orderRef,
    String contactState,
    String contactDisplay,
    String contactRelayRef
) {}

public interface DisclosurePolicy {
    DisclosureDecision evaluate(
        AuthenticatedActor actor,
        OrderContext order,
        String purpose,
        String fieldPath);
}
~~~

`DisclosureDecision` must reflect a single mode applied to a specific action/recipient. Never accept `RAW` from a request parameter without rechecking permissions.

### 11.2. Service flow

~~~java
// Java pseudocode: illustrative repositories/services.
public ContactDisplay getContactDisplay(
        AuthenticatedActor actor,
        String orderRef) {

    OrderContext order = orders.requireRowAuthorized(
        actor, orderRef, "read_order_contact");

    DisclosureDecision d = policy.evaluate(
        actor, order, "assigned_delivery", "delivery.recipientPhone");

    return switch (d.mode()) {
        case DENY -> throw new AccessDeniedException("Denied");
        case OMIT -> new ContactDisplay(
            order.ref(), "NOT_DISCLOSED", null, null);
        case FULL_MASK -> new ContactDisplay(
            order.ref(), "MASKED", "••••", null);
        case RELAY_REF -> new ContactDisplay(
            order.ref(), "RELAY", null,
            contactRelay.issueScopedReference(actor, order));
        case LAST4 -> {
            // Fetch/decrypt raw inside trusted boundary post-policy check.
            String normalized = contacts.readApprovedCanonicalPhone(order);
            yield new ContactDisplay(
                order.ref(), "MASKED",
                PhoneMasker.lastFour(normalized), null);
        }
        case RAW -> {
            String normalized = contacts.readApprovedCanonicalPhone(order);
            yield new ContactDisplay(
                order.ref(), "RAW", normalized, null);
        }
    };
}
~~~

This snippet uses hypothetical types/helpers, and `FULL_MASK` need not read raw if only knowing presence is required. Production code must distinguish real absence from policy restriction; if disclosing presence itself is disallowed, **`OMIT`/`DENY`** is the right outcome.

### 11.3. An illustrative last-four helper with limits

~~~java
public final class PhoneMasker {
    private PhoneMasker() {}

    public static String lastFour(String validatedCanonicalE164) {
        if (validatedCanonicalE164 == null ||
            !validatedCanonicalE164.matches("\\+[1-9][0-9]{5,14}")) {
            throw new IllegalArgumentException("Invalid canonical phone");
        }

        String digits = validatedCanonicalE164.substring(1);
        String last4 = digits.substring(digits.length() - 4);
        return "•••• " + last4;
    }
}
~~~

This example **assumes valid E.164 input** and demonstrates display formatting, not a full phone parsing library. Never apply generic substring formulas to Unicode, emails, names, addresses, cards, and IDs. **`LAST4` is used only when policy authorizes trailing-digit disclosure**; never treat outputs as anonymized.

### 11.4. Do not return entities relying on Jackson partial-mask annotations

Serializer annotations masking fields can help, yet easily miss **Maps, new records, nested objects, pre-serialization logging, GraphQL, and file exports**. Use **explicit response DTOs/output contracts**, test every endpoint, and keep raw entities out of unnecessary layers.

## 12. Dynamic masking in REST APIs and JSON

An endpoint can return status outputs instead of raw:

~~~json
{
  "orderRef": "ORDER-DEMO-031",
  "status": "IN_DELIVERY",
  "contact": {
    "visibility": "MASKED",
    "displayValue": "•••• 4567"
  }
}
~~~

A recipient needing only status receives:

~~~json
{
  "orderRef": "ORDER-DEMO-031",
  "status": "IN_DELIVERY"
}
~~~

An unauthorized recipient **must not receive a masked object** merely disclosing that the order exists. Policy may return `403` or `404` per threat model and contract, avoiding identifier leaks in error messages.

### 12.1. Contracts must disambiguate state

Avoid overloading one `"****"` string with multiple meanings:

- field exists but is masked;
- field has no value;
- field is no longer permitted for use;
- data is disputed or unverified;
- request was denied altogether.

**Visibility/status metadata** can help, though metadata itself must be assessed for disclosure risk. For some actors, omitting the field completely is best.

### 12.2. Do not use masking as a data-quality fix

If a phone number is wrong, displaying `"****1234"` does not fix accuracy. Run **rectification, invalidation, or restriction** workflows to stop bad values from driving decisions. Masking only limits what recipients see.

## 13. GraphQL, gRPC, and nested fields

**GraphQL** lets clients pick nested fields, aliases, or fragments, creating bypasses if resolvers mask only top-level fields. **gRPC/protobuf** uses explicit contracts yet still involves nested messages and streaming.

### 13.1. Points to inspect

- Every sensitive field has **actor/row/purpose policy** at the resolver or service layer.
- Query aliases cannot alter permissions of the underlying field.
- Nested collections must not leak raw through separate serializers.
- Introspection/schema visibility does not equal read permission, yet can be sensitive metadata in some systems.
- Masked fields must never leak via **error extensions, debug traces, or exception messages**.
- Batching/DataLoader caches must never share raw results across actors/tenants.
- Enforce appropriate query complexity, page size, and bulk export limits.
- WebSocket/subscriptions and gRPC streams must reauthorize per approved strategy.

### 13.2. Avoid divergence between GraphQL and REST

If REST returns masked phones while a GraphQL resolver returns raw `entity.phone`, dynamic masking fails system-wide. Put **disclosure policy in a shared service boundary**, not only inside one protocol's controllers.

## 14. Filters, sorting, counts, and inference attacks

Someone seeing only masked values can still **infer raw values** if allowed to filter/query on raw fields and observe differing results.

For instance, an actor barred from viewing birthdates filters via API:

~~~text
GET /people?birthDate=YYYY-MM-DD
Response: count=1 or 0
~~~

With repeated attempts, they can deduce hidden details via counts or membership responses. Similarly:

- sorting by masked raw salary leaks income rank;
- filtering by exact phone confirms whether a number belongs to a profile;
- search autocomplete suggests raw emails;
- pagination cursors/buckets expose underlying distributions;
- small-group aggregates expose single records;
- differing error paths on raw-value matches reveal data.

### 14.1. Control principles

1. Apply authorization to **predicates/filters/sorts/groupings**, not output columns alone.
2. Permit only **approved fields and operators** in query contracts.
3. For analysts barred from raw, use **safe aggregates/data products** rather than predicates over raw.
4. Cap query rates, group sizes, link joins, and repeated queries per threat model.
5. Check **differencing**: subtracting two summary results can isolate an individual.
6. Never emit error messages echoing raw fields used in match attempts.

### 14.2. Counts can be sensitive data

Aggregates are not automatically safe when groups are tiny or combinable with public info. Thresholds, query budgets, or statistical disclosure controls may be needed per use case; no universal threshold guarantees anonymity across every dataset.

## 15. Partial masking: principles to avoid unintended leaks

Partial masking often keeps a fragment to assist verification, like the last 4 digits. Questions to resolve:

- Which purpose genuinely needs those remaining characters?
- Could **last4 collisions** misidentify someone?
- For very short strings, does the mask accidentally expose the entire value?
- Are lengths, email domains, area prefixes, or formats sensitive?
- Could a **reference/relay code** replace partial raw?
- Can masked fields be combined to re-identify?
- Do users understand "masked" vs. "missing"?
- Must masked outputs stay consistent across views?

### 15.1. Avoid leaking length

Transforming one name to **`A***`** and another to **`A*********`** lets observers infer length and initial letter. For sensitive fields, **constant placeholders** or `OMIT` often beat preserving original shapes.

### 15.2. Unicode and grapheme clusters

Slicing by bytes/code units corrupts Vietnamese diacritics, emojis, or combining characters. Where policy genuinely permits partial Unicode names/emails, use proper Unicode/grapheme libraries and test normalization. Never apply ASCII slicing to all text.

### 15.3. Fixed-pattern masking can corrupt semantics

Masking `"0"` to `"****"` in a numeric status field, or inserting `"unknown"` into unpopulated records, can distort business logic. Outputs need **dedicated types and semantics**, never overloading literal masks as source values.

## 16. Dynamic masking and application-level encryption

When data is **application-encrypted**, masking may need decryption to build partial values. Design must decide whether decryption is warranted at all.

~~~mermaid
flowchart TD
    A[(Ciphertext + envelope)] --> B[Policy: row, field, actor, purpose]
    B --> C{Disclosure mode}
    C -->|DENY| D[Do not query/do not decrypt]
    C -->|OMIT or STATUS| E[Project from approved metadata]
    C -->|RELAY| F[Scoped contact capability]
    C -->|MASKED LAST4| G[Authorized decrypt in trusted service]
    C -->|RAW| G
    G --> H[AEAD tag + AAD verification]
    H --> I[Server-side render per mode]
    I --> J[Response DTO allowlist]
    E --> J
    F --> J
~~~

### 16.1. Never grant KMS Decrypt just for status

Notifications or Analytics can rely on producer-emitted statuses inside trusted boundaries without phone decryption keys. If a service must unwrap a DEK merely to show "contact exists," the architecture has not separated **business status from raw values** enough.

### 16.2. Decrypt permission does not equal `RAW` disclosure

A workload may be authorized to decrypt temporarily to build a masked output, yet **end users must not receive raw**. Controls at service egress and logging are critical; workload KMS permissions do not replace recipient authorization.

### 16.3. Never corrupt AEAD by altering ciphertext

Dynamic masking operates on **plaintext inside trusted boundaries or derived data**. Never slice bytes off AES-GCM ciphertext hoping to "mask half the number" and still decrypt it. When producing new copies, use proper algorithms and key lifecycles.

## 17. Caching: risk of serving raw responses to lower-privilege users

A dangerous bug is caching **by URL/`recordRef`** without keying by **actor, tenant, purpose, disclosure mode, and policy version**:

~~~text
T1: Reviewer with RAW permission calls /orders/31/contact
T2: CDN/application cache saves raw response under key /orders/31/contact
T3: Support without RAW permission calls same URL
T4: Cache returns raw response verbatim, bypassing dynamic masking
~~~

### 17.1. Design controls

- Prefer **no shared caching** for sensitive responses; set appropriate `Cache-Control`.
- If caching, key by **actor/tenant/purpose/field policy/authorization version** and invalidate when roles/assignments change.
- Never rely on generic `Vary` headers while overlooking session or current permissions.
- Invalidate cached `ALLOW` and masked/raw projections on revocation, label changes, purpose changes, or case state shifts.
- Check **reverse proxies, API gateways, CDNs, GraphQL DataLoaders, Redis, and browser storage**.
- Avoid storing raw DTOs in shared caches and masking only when rendering at another endpoint.
- If internal raw caching is genuinely needed, protect it as raw data with separate ACLs and TTLs.

### 17.2. Cache mode does not replace authorization

A masked result built for user A may still be unauthorized for user B because **B may lack permission to know the record exists**. Therefore, cache isolation must account for **row-level access**, not merely `RAW`/`MASKED` tiers.

## 18. Permission changes mid-session: dynamic masking and revocation

A worker may be assigned a case when a request begins, yet revoked before an export file or stream finishes.

### 18.1. Points requiring re-checks

- When the API starts handling a request and before reading sensitive fields.
- Before calling KMS/decrypt for encrypted fields.
- Before serializing/sending responses containing raw.
- When export jobs fetch data or publish files.
- Before WebSockets/subscriptions emit new events.
- When users fetch subsequent pages via cursors.
- When signed URLs are issued or redeemed.
- Whenever a role/group/assignment changes in the system.

### 18.2. Stale JWTs and policy caches

A JWT with an old role claim remains cryptographically valid. The PEP must enforce **current effective permissions** via versioning/introspection/revocation tuned to risk. Never grant `RAW` solely because an unexpired token exists after assignment loss.

### 18.3. Already-sent bytes cannot be recalled

If a stream already delivered raw data prior to revocation, closing the socket only halts remaining chunks. Never claim already-transmitted data was deleted. Mitigate via **scoped chunk streaming, reauthorization, narrow scope, and avoiding unnecessary raw streams**.

## 19. Events, queues, webhooks, and CDC

Producers often emit events to many consumers. If events carry raw contacts for everyone, expecting each consumer to apply dynamic masking afterward fails minimization: raw already crossed brokers, retries, DLQs, and logs.

### 19.1. Project before publishing

~~~text
Order Service
  -> OrderStatusChanged:
       orderRef, status
     (Notification)

  -> ShipmentAssigned:
       shipmentRef, deliveryRegion, contactRelayRef
     (Assigned Shipping)

  -> RegionalOrderCount:
       regionCode, totalOrders
     (Analytics)

  -> IncidentEvidenceReference:
       caseRef, evidenceRef, classification
     (Authorized Security)
~~~

Never copy `CustomerEntity` onto every topic assuming consumers will mask properly. Consumer-side dynamic masking can be a supplemental layer, while **producer-side minimization** prevents unnecessary raw copies upfront.

### 19.2. CDC is a separate path

Change data capture can emit **before/after source values** depending on configuration. If tables hold raw or encrypted fields, downstream needs data contracts, broker ACLs, and schema controls; **API masking does not automatically cover CDC**.

### 19.3. Retries, DLQs, and replays

An event valid earlier can replay after actor/purpose expires. Consumers must check current processing context rather than treating past decisions as eternal raw rights. DLQ TTLs and retention also represent copies requiring governance.

## 20. Exports, spreadsheets, reports, and files

A support screen showing masked phones while an **Export CSV** button emits raw phones is a widespread failure.

| Surface | What must be verified |
|---|---|
| CSV/TSV | Columns and cells strictly within permitted tier; formula injection and encoding handled separately |
| XLSX | Hidden sheets, formulas, comments, pivot caches, metadata, embedded objects |
| PDF | Text layers, annotations, form fields, embedded files, metadata, obscured text |
| HTML print | DOM/print styles carry no CSS-hidden raw values |
| Screenshots | Raw values could be captured prior to masking |
| Signed URLs | Is recipient still authorized to download at use time? |
| Email attachments | Sent documents become independent copies |
| BI reports | Exporting underlying data differs from display views |
| Dashboard downloads | Do datasets and filters bypass masking? |

### 20.1. Server builds recipient-specific artifacts

Never export full datasets and mask in Excel or the browser. Export services must **verify actor, purpose, row/field/`action=export`, and policy version**, then generate an **artifact genuinely omitting out-of-scope fields**. Inspect binary/metadata post-build.

### 20.2. Downloads after permissions change

If a `READY` file was built while the actor had access yet the assignment ended before download, the download endpoint must reauthorize per policy. The file might remain under separate retention, while **the user loses download permission**.

### 20.3. True redaction for PDFs/images

A blurred/blacked-out region in a viewer is insufficient if source images, OCR text, text layers, or metadata remain downloadable. When releasing sanitized documents, **apply true redaction before distribution and verify via tooling/inspection**, not merely overlays.

## 21. Free text, OCR, documents, and images: never rely solely on field names

A `deliveryNote` field may contain:

- alternate phone numbers;
- medical conditions or safety details;
- third-party names;
- detailed street addresses;
- card details or access codes typed in the wrong box.

A PDF can hold **images containing text, OCR layers, signatures, QR codes, and EXIF**, while video/audio holds speech or faces.

### 21.1. Structured and unstructured dynamic masking differ

- **Structured fields:** policy knows `fieldPath`/category and can `OMIT`/`MASK`/`RAW`.
- **Free text:** sensitive spans must be understood or reviewed; regex/NER can misfire.
- **Documents/images:** require true redaction/derivative assets for released files; dynamic overlays only assist viewers inside appropriate boundaries.
- **OCR outputs:** form independent plaintext copies requiring labels and permissions as derived sources.
- **AI summaries:** summaries can inadvertently re-disclose masked details.

### 21.2. Scanners are not absolute truth

Regex, OCR, and NER suffer **false positives and false negatives**, especially on Vietnamese text, proper nouns, abbreviations, handwriting, and image text. Never assign `Public` solely because a scanner found no PII. For high-impact documents, **authorized human review** and testing on fake/authorized data may be needed.

### 21.3. Avoid letting redaction break safety obligations

If a note contains essential emergency or safe-delivery instructions, policy must **distinguish who genuinely needs what**. Approved **safety guidance flags** can be provided instead of blasting raw free text to every actor or wiping everything with no alternative path.

## 22. AI, RAG, prompts, and analytics

If an app uses LLMs to summarize records, dynamic masking must apply **when building context/prompts and on outputs**, not only in UI rendering answers.

~~~mermaid
flowchart LR
    A[Data inventory + classification] --> B[Retrieval by tenant/row/purpose]
    B --> C[Policy field projection/redaction]
    C --> D[Minimal prompt/context]
    D --> E[Approved model/provider]
    E --> F[Output review + policy]
    F --> G[Recipient-allowed answer]
    D --> H[Provider logging/retention review]
~~~

### 22.1. Prompts do not replace authorization

Never write "do not reveal phone numbers" in a prompt while feeding the full raw profile to a model/provider. If the consumer is barred from processing raw fields, **remove or minimize data before sending**. Model outputs can still repeat or memorize context details, so output filtering needs review and testing without replacing input minimization.

### 22.2. Embeddings and vector stores

Embeddings, document chunks, search indexes, and reranking payloads can retain or expose personal data. If UI masks the source while vector indexes hold raw text, another RAG query can retrieve it. Require **lineage, retention, access scoping, and deletion of derived copies**.

### 22.3. Providers are recipients

Evaluate providers, purposes, onward sharing, logs, and retention. Never infer "masked" means data is anonymous or cleared for transfer to any party.

## 23. Logs, traces, metrics, and error responses

Dynamic masking fails if loggers record raw values anywhere along the request path.

### 23.1. Common leak paths

- HTTP gateways logging request/response bodies.
- Exception handlers calling `toString` on entities holding raw phones.
- APM recording `Authorization` headers, SQL params, or span attributes.
- Metrics using emails, order notes, or sensitive IDs as labels.
- Error JSON echoing rejected inputs.
- Debugging middleware saving responses prior to mapper masking.
- Internal audits logging both before/after values for "easy reconciliation."
- Query logs saving predicates over masked fields.
- Helpdesk tickets attaching raw screenshots.

### 23.2. Minimal audit

~~~json
{
  "eventType": "field.disclosure.decided",
  "actorRef": "USER-DEMO-021",
  "resourceRef": "ORDER-DEMO-031",
  "fieldRef": "recipientPhone",
  "purposeRef": "support_case",
  "disclosureMode": "MASK_LAST4",
  "policyVersion": "masking-v4",
  "outcome": "ALLOWED_MASKED"
}
~~~

Never put raw or half-truncated values into logs to prove masking happened; audits remain linkable via refs and require separate permissions and retention.

### 23.3. Log masking differs from API policy

A logging library might redact secrets in logs while **API responses stay raw**. Conversely, API responses are masked while SQL query logs capture raw params. Both layers must be verified independently.

## 24. Label conflicts and unclassified data

A field can carry multiple labels across **category, sensitivity, purpose, retention, and recipient**; never collapse every dimension into one "highest" bucket. When scanners and owners disagree:

- preserve **provenance/version** of each label proposal;
- determine whether it is a real conflict or valid multi-dimensional metadata;
- apply risk-appropriate interim protection while unreviewed;
- never default to `Public` or `RAW`;
- review with owner/authority and update the catalog;
- invalidate cached disclosure decisions;
- test events/APIs/exports using the new label version.

### 24.1. High classification does not mean full masking everywhere

A `Restricted` document may need raw viewing by an authorized case reviewer. Controls must match **actor and task**, rather than blocking legitimate work solely due to a high label. Exceptions require **scope, purpose, duration, and audit**.

### 24.2. Conversely, a `Public` label does not permit all access

If a dataset has restricted tenant/record relationships, one `Public`-labeled field must not disclose the record's existence to everyone. **Row/purpose/relationship authorization** still applies.

## 25. Retention, accuracy, and data deletion after masking

Dynamic masking alters read-time presentation, yet **raw sources and existing copies remain subject to separate retention/deletion**.

For example:

- Contact for a delivered shipment is no longer needed operationally: raw access revokes and caches clear per lifecycle.
- Document kept under an approved exception: raw stays in a vault with narrow access; support sees only metadata/status.
- Contact linked to the wrong person: **rectify/unlink/restrict**, rather than merely masking partially.
- Legacy events and exported files: reconcile recipients rather than assuming source API masking edits old copies.
- Immutable backups holding raw: govern backup retention, restore reconciliation, and usage limits.

### 25.1. Data quality is not resolved by masking

An inaccurate field hidden in the UI can still drive **decisions, notifications, deliveries, or analytics**. When errors surface, trigger data-quality workflows and prevent misuse; never use masking to hide bad data.

### 25.2. Masked outputs do not extend retention

Never retain masked snapshots indefinitely because they are "no longer raw." Person-linkable metadata, exported files, and analytics artifacts are copies requiring purpose, permissions, retention, and deletion plans.

### 25.3. Restores can resurrect old policies

After backup restores, reconcile **labels, policy versions, grants/revocations, retention/deletion states, and cached projections** before opening APIs. Never let old policies inside snapshots serve `RAW` to revoked actors.

## 26. Policy-as-code: contextual disclosure decisions

The pseudo YAML below is **not live runnable configuration** for a policy engine. It illustrates decisions that PDP/PEP, APIs, databases, and exports must enforce.

~~~yaml
policy_id: dynamic_masking_data_protection
version: 4
taxonomy_ref: company-classification-v2

defaults:
  unknown_actor_or_tenant: deny
  unverified_record_access: deny
  missing_label: review_or_restrict
  missing_purpose: deny_raw
  unknown_field: omit
  unapproved_recipient: deny
  unreviewed_secondary_use: deny
  raw_personal_value_in_operational_log: forbidden

rules:
  - id: support_order_contact
    resource_type: order
    field: recipientPhone
    require:
      - authenticated_active_actor
      - same_tenant
      - assigned_support_case
      - purpose_support_case
    disclose: MASK_LAST4
    prohibit:
      - raw_export
      - onward_share_without_review

  - id: active_delivery_contact
    resource_type: shipment
    field: recipientPhone
    require:
      - same_tenant
      - active_shipment_assignment
      - approved_delivery_purpose
      - current_grant_version
    disclose: CONTACT_RELAY
    raw_exception:
      require:
        - specific_task_needs_raw
        - authorized_raw_action
        - time_bounded_scope
      disclose: RAW

  - id: analytics_address
    field: deliveryAddress
    require:
      - approved_reporting_dataset
      - purpose_operations_analytics
    disclose: REGION_AGGREGATE
    prohibit:
      - raw_address
      - record_level_export

  - id: notification_status
    recipient: notification_service
    allowed_fields: [orderRef, status, notificationRef]
    forbidden_fields:
      - recipientPhone
      - deliveryAddress
      - identityDocument

enforcement:
  row_authorization_before_field_decision: true
  server_side_projection_before_egress: true
  client_supplied_disclosure_mode: ignored
  recheck_on_revoke_or_label_change: true
  output_schema_allowlist: true
  deny_raw_in_shared_cache: true
  verify_export_and_download_separately: true
  audit_metadata_only: true
~~~

### 26.1. Do not infer `RAW` from clearance alone

Policies must check **need-to-know and purpose**, not merely clearance tiers. An actor cleared for `Confidential` does not automatically view every `Confidential` field on every record.

### 26.2. Rules when context is missing

When assignment, purpose, label, or state is missing, **withhold raw by default**; essential tasks can use approved, audited emergency mechanisms. Never unlock data globally because a PDP errored or cache expired.

## 27. Pseudocode for a masking decision engine

~~~text
function buildResponse(actorToken, resourceRef, purpose, channel):
    actor = authenticateTrustedActor(actorToken)
    resource = resolveTrustedResource(resourceRef)

    if not authorizeRowAndAction(actor, resource, channel):
        return DENY_WITHOUT_DISCLOSING_RECORD_EXISTENCE

    labels = loadApprovedLabels(resource)
    policy = resolveCurrentMaskingPolicy(
        actor, resource, labels, purpose, channel
    )

    if labels missing or policy cannot be trusted:
        return RESTRICT_OR_REVIEW

    allowedFields = policy.outputFieldAllowlist
    response = new MinimalResponse()

    for field in allowedFields:
        mode = policy.disclosureMode(actor, resource, field)
        if mode == DENY:
            return DENY
        if mode == OMIT:
            continue
        if mode == STATUS_ONLY:
            response[field] = approvedDerivedStatus(resource, field)
            continue
        if mode == AGGREGATE:
            return buildApprovedAggregateDataset(...)
        if mode == RELAY_REF:
            response[field] = issueScopedRelay(actor, resource)
            continue
        if mode == FULL_MASK:
            response[field] = approvedConstantPlaceholder(field)
            continue

        # LAST4 or RAW requires reading value inside trusted compute.
        raw = fetchOrDecryptAuthorizedField(resource, field)
        if mode == LAST4:
            response[field] = safeMaskFromValidatedCanonical(raw)
        if mode == RAW:
            requireSeparateRawAccess(actor, resource, field, purpose)
            response[field] = raw

    auditDecisionMetadataOnly(actor, resource, policy.version)
    return serializeWithoutUnknownFields(response)

# Specific controls for errors, logs, streams, caches,
# pagination, exports, and recipients must apply separately.
~~~

### 27.1. Engines must not check only at the end

If `fetchOrDecryptAuthorizedField` runs **before knowing the mode**, the service may unnecessarily pull and log/cache raw values. Separate **status/reference/aggregate** paths from raw paths, projecting as early as possible.

### 27.2. Fail-safe must remain operable

When PIP or label registries go down, raw actions can be blocked and cases routed to review. Still, provide operational continuity for legitimate work per policy: minimal statuses, retries, escalation, or controlled emergency paths. Never turn policy outages into global `RAW` access.

## 28. End-to-end testing

| Scenario | Expected outcome |
|---|---|
| Assigned Support views order | Masked per field rules, no raw |
| Unassigned Support | Denied before returning masked object |
| Tenant A user requests record B | Denied, no presence leak |
| Courier with active assignment | Only approved contact relay/fields |
| Courier after delivery completion | No lingering raw contact from old task |
| New role lacking policy | Never defaults to `RAW` |
| Unlabeled field | Restricted/reviewed rather than `Public` |
| Label escalates mid-session | Cache invalidated/re-evaluated |
| Request sends `displayMode=RAW` | Server ignores client-supplied mode |
| Status API | Never decrypts phone needlessly |
| DTO gains new sensitive field | Field excluded outside allowlist |
| GraphQL aliases/nested fields | Never bypass masking/row policies |
| DataLoader cache across two actors | Never serves another actor's raw/masked object |
| Query filtering raw phone | Cannot confirm unauthorized values |
| Sorting by masked salary | Does not expose unauthorized raw order |
| Small-group aggregate | Prevents single-record inference where required |
| Search/autocomplete API | Never leaks raw contacts in suggestions |
| Error handler exceptions | Never echoes fields or raw requests |
| Audits/APM/logs | Zero raw secrets/PII |
| Proxy/CDN caches | Never serves raw to lower-privilege actors |
| CSV/XLSX exports | Only approved columns/cells; no hidden raw sheets |
| PDF overlay viewer | Downloads truly redacted artifact |
| OCR text/indexes | No raw retrieval via side paths |
| Event producers/CDC | Never emits out-of-contract raw fields |
| Consumer DLQs/replays | Never expands data permissions |
| WebSockets/subscriptions | Reauthorizes per policy when grants change |
| Job queued before revocation | Never builds/releases raw export post-revocation |
| Stale JWT role claims | Never uses stale claims to grant raw |
| KMS decrypt | Only post-policy; never emits plaintext beyond mode |
| Mobile/offline | Downloaded copies carry bounds and lifecycles |
| Backup restores | New policies are not overwritten by old grants |
| Staging/CI | Synthetic fixtures only or approved exceptions |
| Accessibility | Users distinguish restricted fields from missing data |
| Unicode/short-string masking | Never accidentally exposes full text or splits glyphs |
| Correcting bad info | Never hides data errors in place of correction workflows |

### 28.1. Given–When–Then

~~~text
Given:
  - a Support agent with the right role yet unassigned to the case
  - the case belongs to another tenant
When:
  - the agent calls the contact-view API
Then:
  - the PEP denies record access
  - the API returns neither masked phone nor record-disclosing metadata
  - the audit records only safe reference IDs and reason code

Given:
  - Support assigned to the case
  - mode permits LAST4 only
When:
  - Support calls REST, GraphQL, or case export
Then:
  - raw contact is absent from network responses and files
  - zero raw contact appears in logs/caches/traces
  - GraphQL aliases and nested fields cannot bypass policy

Given:
  - a Courier assigned to a trip
  - the assignment ends and permission is revoked
When:
  - the Courier calls endpoints with old tokens or cursors
Then:
  - the server evaluates current permissions
  - stops issuing raw/relays outside the workflow
  - handles caches and streams per approved effective time

Given:
  - a PDF has text covered by an overlay
When:
  - the file is downloaded and inspected for text layers/metadata
Then:
  - the released file contains none of the redacted content
  - if unprovable, never treat redaction as complete
~~~

### 28.2. Negative tests matter more than UI screenshots

A screenshot showing masks proves only part of the UI. Tests must inspect **raw response bytes, serialized DTOs, database query permissions, error payloads, events, export artifacts, caches, and provider inputs** using fake fixtures. For PDFs/images, inspect actual contents and hidden layers.

## 29. Performance, operations, and consistency

Dynamic masking can add overhead for PDP calls, field fetches, decryption, projection, and policy caching. Optimizations must preserve permission boundaries.

### 29.1. Controlled cost-reduction techniques

- **Early projection:** status endpoints never load raw phones.
- **Batch policy evaluation:** evaluate multiple fields/records for the same versioned actor/purpose.
- **Contextual policy caches:** key by tenant/actor/role/purpose/resource/decision version when appropriate; invalidate on permission changes.
- **Precomputed derived statuses:** use verified flags when policy allows instead of decrypting raw on every display.
- **Narrow data products:** analytics queries aggregates rather than scanning raw records.
- **KMS only on decrypt paths:** skip KMS for `OMIT`/`STATUS`.
- **Rate limiting and query budgets:** curb inference and abnormal load.
- **Explicit revocation SLAs:** measure stale `ALLOW`/`RAW` propagation across PEPs.

### 29.2. Cache trade-offs

Caching masking decisions boosts speed yet must account for **freshness** and assignment/label changes. For high-risk fields, runtime re-checks can outweigh long caches. Never hardcode one cache TTL as safe for every data type.

### 29.3. Progressive policy delivery

When changing policies:

1. Record version, owner, basis, and scope.
2. Test the role/record/field matrix.
3. Run shadow decisions or canaries with synthetic/authorized data if suitable.
4. Track `RAW` decisions, denials, mask misses, and raw leaks.
5. Invalidate caches/consumer state and test exports/jobs.
6. Keep safe rollback plans that never silently restore broader `RAW` rights upon version revert.

## 30. Monitoring and evidence of effective masking

| Metric | Question | Limitation |
|---|---|---|
| `RAW` disclosure decisions by purpose | Are too many `RAW` disclosures occurring? | May be legitimate in narrow workflows |
| Field mode distribution | How do `OMIT`/`MASK`/`RELAY`/`RAW` ratios shift? | Do not treat mask counts as sole quality signal |
| Unknown/missing label decisions | Are there data gaps or policy drift? | Scanners can err |
| Cross-tenant/row denial attempts | Are out-of-scope requests happening? | Do not assume malice automatically |
| Masking bypass findings | Are endpoint/SQL/file bypasses occurring? | Each path needs testing |
| Export artifacts with raw values | Are out-of-privilege copies generated? | Scan with fake/authorized data |
| Raw values in logs/APM | Is leakage occurring pre-masking? | Scanners have false negatives |
| Stale cached `RAW` post-revocation | Are permission caches lagging? | Track per target/version |
| Query inference controls triggered | Are predicates/rates/groups risky? | Avoid false positives breaking tasks |
| Policy evaluation latency | Is PDP overhead acceptable? | Never disable checks to optimize blindly |
| Masked response verification coverage | Are APIs, BI, events, files tested? | Coverage does not prove zero bugs |
| OCR/redaction failure rate | Do released files keep raw layers? | May need manual review |
| Downstream recipient confirmations | Did recipients respect scope? | `ACK` differs from `VERIFIED` |
| Restore masking state drift | Did backups revive old policies/grants? | Requires restore drills |

### 30.1. Do not create new sensitive data to measure masking

A metric tracking `LAST4` never needs the 4 digits in its labels. Use **`policyRef`, `mode`, `resultCode`, source version, and target PEP** with matching access controls and retention. Avoid logging raw customer data just to prove the system protected it.

## 31. End-to-end scenario: an order platform and delivery partners

An application holds these tables and assets:

~~~text
orders(
  order_ref, tenant_ref, customer_ref, status,
  recipient_phone, delivery_address, delivery_note,
  amount, updated_at, version
)

assignments(
  shipment_ref, courier_ref, tenant_ref,
  state, valid_until, version
)

documents(
  document_ref, order_ref, object_ref,
  ocr_text_ref, classification, version
)
~~~

Current flows:

1. Support uses a portal to view statuses and confirm the right order.
2. Assigned couriers need to reach the drop-off point and occasionally contact recipients.
3. Analytics needs only regional trip statistics.
4. Notifications send status and `receiptRef`.
5. Security reviewers may need evidence for assigned cases.
6. Export jobs build CSVs using the same `OrderEntity` for all roles.
7. GraphQL resolvers return nested customer objects.
8. APM logs raw responses on errors.
9. PDF documents are covered with a CSS layer in the viewer, while raw file URLs remain downloadable.
10. An `OrderUpdated` event emits the full order object to the broker.
11. Caching by `orderRef` ignores actors.
12. A courier who finished a trip still holds an old token.
13. Legacy downloaded files and backups contain pre-policy-change snapshots.
14. Staging copies production data for screen demos.

### 31.1. Data classification and minimization

| Data | Task need | Preferred mode | When is `RAW` needed? |
|---|---|---|---|
| `orderRef`/status | Most record-authorized workflows | Status DTO | N/A |
| `recipientPhone` | Support verifying order | `LAST4` if approved or `CONTACT_STATUS` | Specific task only |
| `recipientPhone` | Courier contacting | `RELAY_REF` | When relay is insufficient and separately authorized |
| `deliveryAddress` | Active courier delivering | Granularity sufficient to deliver | When exact address is essential |
| `deliveryAddress` | Analytics | `REGION_AGGREGATE` | Typically never |
| `deliveryNote` | Conditional delivery | `OMIT` or reviewed excerpt | Only when task requires |
| Document/PDF | Assigned reviewer | Redacted viewer/metadata | Raw under narrow case permissions |
| OCR text | Authorized document search | Controlled index/preview | Only when needed and authorized |
| Payment data | Status notification | `OMIT` | Never |
| Support audit logs | Access investigation | Decision metadata | Raw logging is never default |

### 31.2. Sample Support output

~~~json
{
  "orderRef": "ORDER-DEMO-031",
  "status": "IN_DELIVERY",
  "recipientContact": {
    "visibility": "MASKED",
    "displayValue": "•••• 4567"
  },
  "deliveryRegion": "REGION-DEMO"
}
~~~

### 31.3. Sample Notification output

~~~json
{
  "eventType": "OrderStatusChanged",
  "orderRef": "ORDER-DEMO-031",
  "status": "IN_DELIVERY",
  "notificationRef": "NOTIFY-DEMO-012"
}
~~~

### 31.4. Sample active Courier output

~~~json
{
  "shipmentRef": "SHIP-DEMO-022",
  "status": "IN_PROGRESS",
  "dropoffReference": "DROP-DEMO-014",
  "contactRelayRef": "RELAY-DEMO-028"
}
~~~

The sample assumes `contactRelay` enforces appropriate permissions and time validity. If a raw delivery address is genuinely required, a dedicated API must enforce **same tenant + active assignment + purpose + field authorization**, rather than using a generic masked customer profile.

### 31.5. Improved architecture

~~~mermaid
flowchart TD
    A[Actor request/API/GraphQL/export] --> B[Authenticate + tenant]
    B --> C[PDP: row + actor + purpose + classification]
    C --> D{Authorized record?}
    D -->|No| E[DENY + metadata audit]
    D -->|Yes| F{Field disclosure mode}
    F -->|Status/OMIT| G[Minimal DTO]
    F -->|Mask| H[Trusted masking adapter]
    F -->|Relay| I[Scoped contact relay]
    F -->|Raw| J[Extra raw privilege + workflow]
    H --> K[Response contract]
    I --> K
    J --> K
    G --> K
    L[Policy/label/revoke version] --> C
    K --> M[No raw shared cache/log]
    K --> N[Recipient-specific egress]
~~~

### 31.6. Bugs to fix and priorities

| Bug | Risk | Control |
|---|---|---|
| Frontend CSS hides phone | Raw sits in network | Server-side projection/masking |
| `OrderEntity` used for all responses | Over-sharing and schema drift | Use-case DTOs |
| Full order events | Brokers/consumers get excess data | Recipient-specific projections |
| GraphQL nested customer | Bypasses REST policy | Resolvers/service boundary share PEP |
| `orderRef`-keyed cache | Raw leaks across actors | `no-store` or cache key/policy isolation |
| Raw exports | Uncontrolled copies | Export actions and output allowlists |
| Overlay-only PDF | Text layer/raw URLs exposed | Truly redacted artifacts + download authz |
| APM logs raw bodies | Floods observability with data | Disable body capture, metadata audits |
| Ended assignments | Actors still use old tokens | Reauthorization, invalidation, and tests |
| Staging clones production | Out-of-scope copies | Synthetic fixtures, separate permissions/TTL |
| Backups hold old policies | Restores serve unauthorized `RAW` | Reconcile policies/grants before opening traffic |

### 31.7. Verifiable implementation plan

1. **Inventory** fields, categories, classifications, sources/derivatives/copies.
2. Define the **recipient–purpose–field matrix** and lock modes (`OMIT`/`STATUS`/`MASK`/`RELAY`/`AGGREGATE`/`RAW`).
3. Add row-level authorization by tenant and assignment; ignore client-supplied modes.
4. Split API DTOs for status, Support, Courier, Analytics, and reviewers.
5. Place policy decisions in the shared service boundary across REST, GraphQL, jobs, and downloads.
6. Replace frontend-only masking with server-side output projections.
7. For encrypted fields, verify permissions before decrypting, unwrapping only when needed.
8. Design caches/response headers around authorization and policy versions.
9. Block filters/sorts/search/counts from inferring unauthorized raw values.
10. Update event producers, CDC, DLQs, and webhooks to recipient contracts.
11. Audit loggers, APM, gateways, query logs, BI exports, and CSV/PDF attachments.
12. For PDFs, produce truly redacted releases; inspect text layers and metadata.
13. Test assignment/token revocation, stale caches, streams, and queued exports.
14. Govern retention across sources, masked artifacts, logs, backups, and recipients.
15. Move staging/CI to synthetic fixtures; isolate real-data privileges.
16. Run end-to-end tests and explicitly record `VERIFIED`/`PENDING` targets.

### 31.8. Acceptance criteria

- Support receives only truly needed fields, with zero raw phones in network/GraphQL/exports.
- Unassigned staff receive no masked responses exposing record existence.
- Active couriers see only data needed to fulfill the trip.
- Post-delivery couriers retain zero raw paths via old tokens/cursors/caches.
- Notifications and Analytics receive neither raw contacts nor full order events.
- REST, GraphQL, WebSockets, batch exports, BI, and signed URLs align on policy.
- Caches never serve a reviewer's `RAW` response to Support or another tenant.
- Filters/sorts/counts cannot infer masked fields beyond approved permissions.
- Zero raw data appears in audits/APM/error logs generated by masking flows.
- PDFs/OCR/exports contain zero unauthorized layers/metadata in releases.
- Retention/holds operate independently of masked display.
- Backup restores never re-enable old permissions/policies.
- Tests use synthetic data without cloning production needlessly.
- Test evidence explicitly documents scope and limitations.

### 31.9. Self-check questions

1. How does dynamic masking differ from static masking?
2. Why is CSS masking not a security boundary?
3. In what order should row authorization and field masking run?
4. Why might a `Support` role still be denied masked contact on a case?
5. When is `OMIT` better than `LAST4`?
6. Why can `last4` still be considered personal data?
7. Does database DDM replace TDE or application encryption?
8. Why is `SELECT` from a masked view insufficient if the account still holds base-table privileges?
9. How can filtering on raw `birthDate` expose masked info?
10. Why do query sorts or counts also require authorization?
11. How can a CDN cache bypass masking?
12. What risks do GraphQL aliases or nested resolvers introduce?
13. Why must producers minimize event payloads prior to emission?
14. Why is an overlay-only PDF not complete redaction?
15. Does source encryption hide OCR text inside search indexes?
16. Why must raw access be re-checked when assignment or purpose changes?
17. Does revoking viewer permission delete already-downloaded files?
18. Why does dynamic masking not replace retention or correcting inaccurate data?
19. Which tests prove masking works across exports and logs?
20. When labels/owners are unclear, should the engine default to `RAW`?

## 32. Common mistakes

**Mistake 1 — "Stars on screen mean it's safe."**  
Raw may still reside in HTML source, network traffic, debuggers, caches, or file exports.

**Mistake 2 — "Masking is access control."**  
Unauthorized records must be `DENY`ed within scope rather than returning masked objects revealing their existence.

**Mistake 3 — "Every `Confidential` field only needs `last4`."**  
Purpose, field semantics, and risk dictate modes; sometimes full `OMIT` is required.

**Mistake 4 — "A single role suffices to grant `RAW`."**  
Tenant, assignment, action, purpose, field, lifecycle, and policy version are needed.

**Mistake 5 — "DB DDM protects against every SQL reader."**  
Base-table rights, `UNMASK`/admin roles, predicates, backups, exports, or copies can bypass it.

**Mistake 6 — "Mask only returned columns; `WHERE` doesn't matter."**  
Filters/sorts/counts create oracles inferring hidden values.

**Mistake 7 — "`Null` means the user left it blank."**  
It may mean masked or unauthorized; contracts must disambiguate.

**Mistake 8 — "Masked values are automatically anonymized."**  
`Last4`, region codes, references, and masked emails remain linkable to individuals.

**Mistake 9 — "A JSON serializer hiding fields suffices."**  
GraphQL, logging, events, exports, and background jobs take separate paths.

**Mistake 10 — "Encrypted fields need no masking."**  
Post-decrypt raw can still be over-shared; the two controls play distinct roles.

**Mistake 11 — "Redact images with black rectangles."**  
PDF text layers, annotations, EXIF, or original objects can retain content.

**Mistake 12 — "Revoking a role deletes downloaded files."**  
Revocation only blocks new paths inside your control; it never recalls existing copies.

**Mistake 13 — "Logs are masked, so traces must be safe."**  
Gateways and APM may capture raw before masking executes.

**Mistake 14 — "One UI test proves zero leakage."**  
Must test response bytes, roles, rows, GraphQL, BI, events, files, caches, and restores.

**Mistake 15 — "Just mask bad data."**  
Accuracy requires correction, never hiding errors behind masks to keep making bad decisions.

## 33. Dynamic masking implementation checklist

Before releasing a new policy to production, verify:

- **Purpose:** Every recipient and field has a clear processing purpose.
- **Necessity:** Evaluated non-collection/non-sharing, status, relay, coarsening, or aggregation before partial masks.
- **Inventory:** Assets, field paths, categories, lineage, owners, and copies are known.
- **Classification:** Approved labels; conflicts/unknowns controlled.
- **Row authorization:** Actors cannot see records outside tenant/assignment/case.
- **Action scope:** `read_status` separated from `read_masked`, `read_raw`, `export`, `share_external`.
- **Field policy:** `OMIT`/`MASK`/`RELAY`/`AGGREGATE`/`RAW` defined and tested.
- **Trusted context:** Roles/purposes/tenants/labels never taken from client claims.
- **PDP/PEP:** Enforced at real processing boundaries, not frontend alone.
- **Projection:** Narrow DTOs; never load or decrypt unneeded raw.
- **DB:** Never confuse DDM with encryption; restrict base-table `SELECT`.
- **APIs:** REST/GraphQL/gRPC verified consistently.
- **Inference:** Filters, sorts, counts, search, and pagination governed.
- **Cache:** No shared raw responses; invalidate on revocation/label shifts.
- **Events:** Producers minimize payloads; CDC, DLQs, and replays scoped.
- **Files:** CSV/XLSX/PDF/images/OCR genuinely exclude out-of-scope parts.
- **AI:** Prompts, retrieval, embeddings, outputs, and providers reviewed.
- **Logs:** Proxies, apps, APM, audits store no out-of-purpose raw.
- **Encryption:** Narrow decrypt rights; raw handled inside trusted boundaries.
- **Retention:** Masked artifacts and sources carry distinct lifecycles.
- **Deletion/accuracy:** Never use masking in place of deletion or rectification.
- **Access revocation:** Assignment/token states and policy versions updated.
- **Backup/restore:** Reconcile labels, permissions, policies, and copies before serving.
- **Testing:** Negative tests for cross-tenant, stale roles, exports, raw logs, PDF layers.
- **Evidence:** Record `VERIFIED` targets/versions; call out `PENDING` gaps.
- **Safety/accessibility:** UI distinguishes restricted vs. missing; authorized essential workflows supported.

## 34. Summary

**Dynamic masking** is a tool for **controlling how much data is disclosed at read time**. It goes far beyond replacing characters with asterisks: the system must **verify whether the actor may know the record, whether the purpose and task are valid, which fields are genuinely needed, which labels and policies apply, and what minimal representation suffices for the recipient**.

The operational chain is **inventory + classification → purpose/recipient necessity → row/action authorization → field disclosure policy → projection or masking at trusted boundaries → API/GraphQL/DB/BI/event/export/log/cache controls → inference and hidden-file checks → tracking revocation, retention, deletion, backups → end-to-end testing and audit metadata**.

A design succeeds when **raw data never reaches actors or systems that do not need it**, including via side paths or copies; legitimate access needs remain conditionally supported; and masking effectiveness is proven at runtime rather than assumed from asterisks on screen.
