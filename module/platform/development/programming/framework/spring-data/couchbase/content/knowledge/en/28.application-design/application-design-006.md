# Business Uniqueness Constraints and Key-Based Strategies

## 1. The Problem: A "Must Not Duplicate" Field Does Not Automatically Become a Data Constraint

A store uses Couchbase to store customer accounts, products, orders, and promo codes. The product team specifies these rules:

- A **SKU code** may appear only once **per store**.
- A **normalized email** may belong to only one active account **within a tenant**, though two tenants can share the same email.
- Each **partner-submitted order reference** must be unique within `(tenantId, partnerId)`; retrying the same command must not create a second order.
- A **legal invoice number** must not be reused within its regulated scope, even after the invoice is voided.
- A **promo code** may be globally unique across the system, not merely within a single collection.

If you only write:

```java
if (repository.findByTenantIdAndSku(tenantId, sku).isEmpty()) {
    repository.save(product);
}
```

two concurrent requests can both read an empty result and both write **two documents with two different IDs**. A secondary index or `SELECT COUNT(*)` helps find duplicates, yet it never turns check-then-write into an atomic operation.

In the **Application Design** chapter of **SPRING_DATA_COUCHBASE**, this lesson focuses on **business uniqueness constraints** and designing **document keys / unique guards** to enforce them. The module scope includes document mapping, repositories, `CouchbaseTemplate`, SQL++, buckets/scopes/collections, secondary indexes, TTL, CAS, transactions, and reactive APIs; each capability only helps when placed in the right responsibility boundary.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **unique document identity** from **unique business attributes**.
2. Define exact uniqueness scope: system-wide, per tenant, per organization, per collection, or bounded by time/status.
3. Choose between **business-derived keys** (natural/composite keys) and **stable surrogate keys + unique guard documents**.
4. Normalize inputs and encode composite keys to avoid collisions from ambiguous concatenation, Unicode issues, or ID size limits.
5. Use KV `insert` to claim keys atomically, CAS for updates, and transactions when both entity and guard must commit together.
6. Rename or release unique keys without creating a race window where two owners claim the same value.
7. Handle retries, commit ambiguity, TTL, tenant isolation, reactive flows, and concurrency testing.

> **Technical scope:** Examples use Java 17+, Couchbase Java SDK 3.x, Spring Data Couchbase via a Spring Boot-compatible BOM, and Couchbase Server supporting the features shown. Code blocks illustrate individual responsibilities rather than a complete runnable project; verify transactions, exception translation, and mapping in your actual deployment versions.

## 2. What Kinds of "Uniqueness" Exist?

### 2.1. Document IDs Are Unique Within a **Collection**

Couchbase stores documents as **key/value** pairs; each key **may appear only once within that collection**. Two different collections can both hold document key `product::SKU-42` without violating any Data Service constraint.

```text
bucket shop
└── scope sales
    ├── collection products
    │   └── key "product::SKU-42"
    └── collection product_snapshots
        └── key "product::SKU-42"   ← valid because it is a different collection
```

Keys are **immutable**: changing a key requires creating a document under the new key and coordinating deletion/migration of references from the old key; there is no "rename key in place" command that automatically updates application foreign keys.

Per current Couchbase Server documentation, document keys are generally capped at **246 bytes** in user collections; the `_default` collection carries a **250-byte** legacy compatibility exception on certain access paths. **The unit is UTF-8 bytes, not Java characters.** For consistent multi-collection design, keep keys within **246 bytes**, even if a specific environment allows slightly more.

### 2.2. Secondary Indexes Do Not Enforce Attribute Uniqueness

Example index:

```sql
CREATE INDEX ix_products_tenant_sku
ON `shop`.`sales`.`products`(tenant_id, sku);
```

This index accelerates `WHERE tenant_id = $tenant AND sku = $sku`. It is **not** a SQL `UNIQUE CONSTRAINT` like in some RDBMSs, and it does not prevent two distinct document IDs from both having `tenant_id="store-01", sku="SKU-42"`.

Therefore, a "unique SKU per tenant" requirement must be expressed via **an atomically claimable document key** or a **guard key** bound to the normalized SKU value.

### 2.3. Uniqueness Contracts Must State Full Scope

| Rule | Suggested scope | Reusable after delete? | Mutable? |
| --- | --- | --- | --- |
| SKU | `(tenantId, normalizedSku)` | Per product policy | Can rename code |
| Login email | `(tenantId, normalizedEmail)` | Per account & recovery policy | Can change |
| Community username | Often system-wide | Typically held temporarily against impersonation | Can change |
| External order reference | `(tenantId, partnerId, externalOrderId)` | Usually not reused within dedupe window | Usually immutable |
| Public promo code | `(campaignId, code)` or global | Per campaign policy | Usually immutable |
| Legal invoice number | Organization/period/series per law | Often **never** reused | Not directly editable |

Never encode a "unique per tenant" rule as a **global** key if two tenants are allowed to use the same SKU. Conversely, a globally unique username cannot be enforced with a tenant-scoped guard key if every tenant is permitted to claim the same username.

Questions to confirm before writing the repository:

1. Does uniqueness apply to **all documents** or only those with `status=ACTIVE`?
2. Are `NULL`/`MISSING` values permitted across multiple documents or rejected as validation errors?
3. Are `"SKU-42"` and `"sku-42"` treated as identical? Should leading/trailing whitespace be trimmed?
4. Can the value change after creation? If so, who manages releasing the old key?
5. Must a retry after a timeout recognize the same intent?
6. Must key ownership remain reserved after deletion/cancellation or TTL expiration?

## 3. Three Ways to Enforce a Uniqueness Constraint

| Approach | Mechanism | When suitable | Limitations |
| --- | --- | --- | --- |
| **A. Natural/composite document key** | Key derived from business fields; `insert` fails if present | The unique value is already the aggregate's stable identity | Changing the value changes the key |
| **B. Surrogate entity key + unique guard** | Entity has its own ID; guard key derived from unique value, claimed via `insert` | Email/SKU can change while entity references stay stable | Guard and entity must stay synchronized |
| **C. Query-before-write only** | `SELECT`/`findBy...` then `save` | Helpful only as pre-submit validation/UX hint | **Does not guarantee** uniqueness under concurrency |

Diagram:

```mermaid
flowchart TB
    CMD["Create/rename command"]
    CHECK{"Does unique value belong to immutable ID?"}
    A["A: primary ID = normalized business key"]
    B["B: surrogate ID + unique guard"]
    I["KV insert-if-absent"]
    TX["Entity + guard transaction"]
    BAD["SELECT then SAVE (unsafe)"]
    CMD --> CHECK
    CHECK -->|Yes| A --> I
    CHECK -->|No| B --> TX
    CMD -. "UX hint only" .-> BAD
```

Pragmatic rule: **if the entire constraint fits inside one stable document ID, prefer KV `insert` before adding complexity.** When IDs must stay stable while unique attributes can change, use a guard with transactions and clear recovery contracts.

## 4. Key Design: Namespaces, Scope, Normalization, and Byte Limits

### 4.1. Never Concatenate Strings Without Rules

Suppose a composite key uses `tenantId` and `externalOrderId`. Naive concatenation:

```text
tenant="ab"  + ref="c"  → "abc"
tenant="a"   + ref="bc" → "abc"
```

Adding `::` improves log readability, yet **fails to eliminate ambiguity** if input values themselves can contain `::`. Safer approaches:

- Enforce strict character allowlists per component.
- Use **length prefixes** per component (`2:ab1:c` differs from `1:a2:bc`).
- Encode normalized components using canonical binary/text framing and apply a strong hash (SHA-256), while storing raw components inside the document for verification.

### 4.2. Normalization Is a **Business Rule**, Not an Arbitrary `trim().toLowerCase()`

| Data | Possible normalization | Mandatory decision |
| --- | --- | --- |
| SKU | `trim`, `Locale.ROOT` uppercase, ASCII rules | Are SKUs case-sensitive? |
| Username | Controlled Unicode normalization and case folding | Are Unicode / confusable characters allowed? |
| Email | Trim, domain normalization, local-part policy | **Never** blindly strip `.` or `+tag` for all providers |
| Phone number | E.164 normalization via dedicated library | How are regions and unverified numbers handled? |
| Partner code | Per partner's exact format/contract | Case-sensitive or preserve raw bytes? |
| Invoice number | Organization + series + year + sequence | Unique within period or forever? |

Email is notoriously error-prone: domains are case-insensitive, while **local-part** rules depend on the business/provider. Do not strip dots, plus-tags, or lowercase every email and call it a universal standard; document and version your product's own **canonicalization policy**.

### 4.3. Java 17 Key Builder Example

```java
package com.example.shop.identity;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.text.Normalizer;
import java.util.HexFormat;
import java.util.Locale;

public final class BusinessKeys {
    private BusinessKeys() {}

    public static String canonicalSku(String value) {
        if (value == null) {
            throw new IllegalArgumentException("Missing SKU");
        }
        String sku = Normalizer.normalize(
                value.trim(), Normalizer.Form.NFC)
                .toUpperCase(Locale.ROOT);

        if (!sku.matches("[A-Z0-9][A-Z0-9_-]{0,63}")) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        return sku;
    }

    public static String skuKey(String tenantId, String rawSku) {
        requireTenant(tenantId);
        String material = frame("sku-v1")
                + frame(tenantId)
                + frame(canonicalSku(rawSku));

        // Fixed-length digest avoids putting raw SKU/tenant into the key.
        return checkedKey("product::" + sha256(material));
    }

    public static String emailGuardKey(
            String tenantId, String canonicalEmail) {
        requireTenant(tenantId);
        if (canonicalEmail == null || canonicalEmail.isBlank()) {
            throw new IllegalArgumentException("Missing canonical email");
        }
        // Canonical email is produced by a separate tested policy.
        return checkedKey("uniq::email-v1::" + sha256(
                frame("email-v1") + frame(tenantId)
                        + frame(canonicalEmail)));
    }

    private static String frame(String part) {
        return part.length() + ":" + part;
    }

    private static void requireTenant(String tenantId) {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Invalid tenant");
        }
    }

    private static String checkedKey(String key) {
        if (key.getBytes(StandardCharsets.UTF_8).length > 246) {
            throw new IllegalArgumentException("Key exceeds 246 bytes");
        }
        return key;
    }

    private static String sha256(String data) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(data.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
```

This is an **illustrative policy**: SKUs are constrained to ASCII and case-insensitive, whereas many systems support Unicode or case-sensitive SKUs. `emailGuardKey` accepts only an **already-canonicalized email** from an independently versioned component; it intentionally avoids inventing a one-size-fits-all email rule.

Because digests have fixed length, keys will not exceed size limits due to long inputs (though you must **still cap input lengths** to prevent CPU/memory abuse). SHA-256 collision probability is vanishingly small, yet not a mathematical impossibility: guard bodies must retain **canonical value + scope** so lookups verify exact matches instead of trusting the hash blindly. For low-entropy values where offline guessing is a concern, use HMAC with a securely managed secret; **hashing is not authorization**.

**Versioning note:** embedding `sku-v1`/`email-v1` in keys captures the specific canonicalization policy. If policy changes later, never switch straight to `v2` and forget values already claimed under v1; use migrations or dual-check/dual-claim tested under concurrency.

## 5. Strategy A: The Business Key Is the Document ID

When SKUs are immutable over a product's lifetime, `(tenantId, normalizedSku)` can be enforced directly with a **deterministic document ID**:

```text
tenant = store-01
sku raw = " sku-42 "
sku canonical = "SKU-42"

key = product::<sha256(frame(tenant) + frame(SKU-42))>
```

Two requests creating the same tenant + SKU target **the exact same document key**, regardless of which pod handles them. Different tenants produce different keys. Most critically, choose **`insert` instead of `upsert`**.

### 5.1. Java SDK: Claim Uniquely via Insert-If-Absent

```java
package com.example.shop.products.persistence;

import com.couchbase.client.core.error.DocumentExistsException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.example.shop.identity.BusinessKeys;

public final class ProductCreationAdapter {
    private final Collection products;

    public ProductCreationAdapter(Collection products) {
        this.products = products; // shop.sales.products
    }

    public String create(
            String trustedTenantId,
            String skuFromRequest,
            String name,
            String requestFingerprint) {

        String sku = BusinessKeys.canonicalSku(skuFromRequest);
        String id = BusinessKeys.skuKey(trustedTenantId, sku);

        JsonObject body = JsonObject.create()
                .put("tenant_id", trustedTenantId)
                .put("sku", sku)
                .put("name", name)
                .put("creation_fingerprint", requestFingerprint)
                .put("status", "ACTIVE");

        try {
            products.insert(id, body);
            return id;
        } catch (DocumentExistsException alreadyExists) {
            // Very likely an existing SKU. Never blindly assume retry.
            JsonObject current = products.get(id).contentAsObject();
            if (!trustedTenantId.equals(
                        current.getString("tenant_id"))
                    || !sku.equals(current.getString("sku"))) {
                throw new CorruptedBusinessKeyException(id);
            }
            if (requestFingerprint.equals(
                    current.getString("creation_fingerprint"))) {
                // Replay only if the API also verifies actor/command
                // and creation policy permits returning the initial result.
                return id;
            }
            throw new DuplicateSkuException(sku);
        }
    }
}
```

`DuplicateSkuException` and `CorruptedBusinessKeyException` are application exceptions you must define. This snippet assumes `requestFingerprint` was computed from the normalized create intent, `name` was validated, and the tenant was authenticated at the application layer. Before replaying in production, also verify **actor/authorization**; matching SKU and fingerprint alone do not prove the same caller is retrying.

**Atomicity:** `products.insert(id, body)` is a single KV operation on that key. When two requests race, only one can create the document for the vacant key; the loser receives duplicate-key failure. That is fundamentally different from `findBySku(...)` followed by `save(new UUID())`.

**Network errors:** `DocumentExistsException` clearly reports that the key existed at insert time; however, timeouts must never be treated as "definitely failed." On unknown outcomes, look up **the same key**, check canonical value/fingerprint, and use bounded retries. If the document could be deleted right after a timeout, use tombstones/receipts to tell stale retries apart from new creates.

### 5.2. Spring Data Couchbase: Entity Mapping and Insert-Only

With Spring Data, the entity can look like:

```java
package com.example.shop.products.persistence;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@Scope("sales")
@Collection("products")
public class ProductDocument {
    @Id
    private String id;

    @Field("tenant_id")
    private String tenantId;

    private String sku;
    private String name;

    @Version
    private Long version;

    public ProductDocument() {}
    // Business getters/setters/constructors in real files.
}
```

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository
        extends CouchbaseRepository<ProductDocument, String> {
    // Derived queries serve searches, not uniqueness enforcement.
}
```

`@Id` holds the document key computed by the application from canonical SKU; `@Version` holds Couchbase CAS metadata to catch overwrites on later updates. When the goal is **create-only**, never assume `repository.save` always behaves as insert-only, especially as entity state detection and `@Version` handling vary across releases.

Spring Data Couchbase provides a fluent Template API for explicit creation:

```java
import org.springframework.data.couchbase.core.CouchbaseTemplate;

ProductDocument persisted = template
        .insertById(ProductDocument.class)
        .one(newProductDocument);
```

Set `newProductDocument.id` to the **normalized key** before inserting, and verify duplicate-key exception translation in your actual Spring Data/SDK release. The creation path should **never** use `upsertById`/overwrite merely "to avoid duplicate errors."

### 5.3. When Is a Natural Key a Poor Choice?

If a SKU can be renamed from `SKU-42` to `SKU-0042` while shopping carts, historical orders, and APIs reference the SKU-derived document key, renaming becomes **resource migration**. Even if a Couchbase transaction creates the new key and removes the old key, external references and event histories **do not update automatically**.

Problems:

- Changing a business field alters document keys, cache keys, event subjects, and URLs.
- Legacy aliases may have to remain for migrations and redirects.
- Foreign references carrying old IDs cannot update atomically across distributed systems.
- Business codes may be reused after deletion while history demands permanent IDs.

**If an attribute is allowed to change, prefer an immutable surrogate ID for the aggregate and enforce uniqueness via a separate guard.**

## 6. Strategy B: Surrogate ID + Unique Guard Document

Suppose customers have a server-assigned `customerId` that never changes over their lifecycle:

```text
customer ID (stable): customer::store-01::b725...
current email:        customer42@example.com
```

Business requirement: a normalized email may belong to only **one ACTIVE account per tenant**. Emails can change, while `customerId` and references from Orders/Payments stay intact.

We separate:

1. **Customer document:** source of truth for the customer, with a stable ID.
2. **Unique guard document:** a unique key for `(tenantId, canonicalEmail)`, pointing to owner `customerId`.

```mermaid
flowchart LR
    REQUEST["CreateCustomer(email)"]
    NORMALIZE["Canonicalize + validate"]
    GUARD["guard key: uniq::email-v1::<digest>"]
    CUSTOMER["customer key: customer::tenant::<UUID>"]
    TX["Couchbase Transaction"]
    GC["collection unique_guards"]
    CC["collection customers"]
    REQUEST --> NORMALIZE
    NORMALIZE --> GUARD
    NORMALIZE --> CUSTOMER
    GUARD --> TX
    CUSTOMER --> TX
    TX --> GC
    TX --> CC
```

Example guard body:

```json
{
  "kind": "UNIQUE_EMAIL",
  "tenant_id": "store-01",
  "canonical_email": "customer42@example.com",
  "owner_id": "customer::store-01::b725",
  "state": "ACTIVE",
  "canonicalization_version": 1,
  "claim_command_id": "create-customer-K"
}
```

Because **each canonical email maps to exactly one guard key**, **insert-only guards** convert a business race into an atomic document-key race. Store guards in a **single designated collection**, such as `shop.sales.unique_guards`; if two services enforce a global email rule while writing guards into **two different collections**, both can claim the key and violate global uniqueness.

### 6.1. Why Do Guard and Entity Need a Transaction?

If written separately:

```text
T1: INSERT guard(email -> customerId)      succeeds
T2: process crash                          (no Customer yet)
```

the email is **ghost-reserved** (orphan guard): nobody else can register it, yet `owner_id` points to a nonexistent customer. Reversing the order:

```text
T1: INSERT customer(UUID)                  succeeds
T2: process crash                          (no guard yet)
```

leaves an unprotected customer; another request can claim the same email and create a second customer. When both must always exist together or not at all, a **multi-document transaction** fits well if both reside under the same ownership and Couchbase cluster.

### 6.2. SDK Transaction Pattern for Customer + EmailGuard

```java
package com.example.shop.customers.persistence;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.transactions.error.TransactionCommitAmbiguousException;
import com.couchbase.client.java.transactions.error.TransactionFailedException;
import com.example.shop.identity.BusinessKeys;

public final class UniqueEmailCustomerStore {
    private final Cluster cluster;
    private final Collection customers;
    private final Collection uniqueGuards;

    public UniqueEmailCustomerStore(Cluster cluster) {
        this.cluster = cluster;
        var scope = cluster.bucket("shop").scope("sales");
        this.customers = scope.collection("customers");
        this.uniqueGuards = scope.collection("unique_guards");
    }

    public void create(
            String trustedTenantId,
            String stableCustomerId,
            String canonicalEmail,
            String claimCommandId) {

        String guardId = BusinessKeys.emailGuardKey(
                trustedTenantId, canonicalEmail);

        // stableCustomerId and claimCommandId must remain fixed across retries.
        // Tenant/actor permissions, email verification, fingerprint,
        // and customerId format are validated by the application beforehand.
        try {
            cluster.transactions().run(ctx -> {
                JsonObject guard = JsonObject.create()
                        .put("kind", "UNIQUE_EMAIL")
                        .put("tenant_id", trustedTenantId)
                        .put("canonical_email", canonicalEmail)
                        .put("owner_id", stableCustomerId)
                        .put("claim_command_id", claimCommandId)
                        .put("state", "ACTIVE")
                        .put("canonicalization_version", 1);

                JsonObject customer = JsonObject.create()
                        .put("tenant_id", trustedTenantId)
                        .put("email", canonicalEmail)
                        .put("status", "ACTIVE");

                ctx.insert(uniqueGuards, guardId, guard);
                ctx.insert(customers, stableCustomerId, customer);
            });
        } catch (TransactionCommitAmbiguousException ambiguous) {
            // Commit may have succeeded: inspect outcome using
            // stableCustomerId + guardId + claimCommandId.
            throw new RegistrationOutcomeUnknownException(ambiguous);
        } catch (TransactionFailedException failed) {
            // Never classify every failure as "duplicate email."
            // Inspect existing guard to distinguish duplicate,
            // conflict, authorization error, timeout, or infra error.
            throw new RegistrationAttemptFailedException(failed);
        }
    }
}
```

`RegistrationOutcomeUnknownException` and `RegistrationAttemptFailedException` are application exceptions. This pattern shows only **the transactional DB mutations**, not the entire signup workflow: the application still handles idempotency, email verification, notifications, authorization, and ambiguous-outcome recovery.

Non-negotiable rules:

- **`ctx.insert`** uses the normalized guard key, never `collection.upsert` overwriting an existing owner.
- **Both `ctx.insert` calls in one transaction** prevent orphan guards or unguarded customers when transactions commit or abort properly.
- **Stable IDs and snapshots prepared outside the callback**: the SDK may retry callbacks; never generate fresh IDs, send emails, or charge payments inside the lambda.
- **Pre-transaction validation does not stop races**: `ctx.insert(uniqueGuards, guardId, ...)` is the true arbitration point.
- **On transaction failure**, classify carefully: guard exists for another owner → uniqueness conflict; guard already belongs to this owner/command → likely retry; infra/ambiguous error → inspect rather than inventing success/failure responses.
- **Couchbase transactions atomize only enlisted Couchbase mutations**—they never turn external email providers or identity services into part of the transaction.

### 6.3. Scenario: Two Pods Claiming the Same Email Simultaneously

```mermaid
sequenceDiagram
    participant A as Service pod A
    participant B as Service pod B
    participant DB as Couchbase
    A->>DB: Transaction A: INSERT guard(email E)
    B->>DB: Transaction B: INSERT guard(email E)
    Note over DB: Same guard key in the same collection
    DB-->>A: One transaction may commit
    DB-->>B: Other transaction conflicts/aborts/retries
    A->>DB: Customer A + Guard A committed
    B->>DB: Look up guard E, verify owner/command
    DB-->>B: E already belongs to Customer A
```

Do not assume pod A always wins; the sequence is illustrative. **The invariant to test** is: *no two ACTIVE customers share the same canonical email within a tenant*, regardless of how many pods run concurrently. If a request is a retry of the same command, receipts/`claimCommandId` distinguish it from a **different** customer choosing the same email.

## 7. Changing a Business Key: Claim New, Update Entity, Release Old

Changing an email is not merely updating `customer.email`. Leaving the old email's guard behind or failing to claim the new email's guard causes bugs:

- The old email stays locked even though the owner abandoned it.
- Another customer can claim the new email concurrently.
- A SQL++ query could see the new email on two customers while the guard points to only one owner.

Under a policy where **emails are unique among ACTIVE accounts and immediately reusable once released**, three steps belong in one atomic boundary:

```text
Email-change transaction:
  1. INSERT guard(newCanonicalEmail -> sameCustomerId)
  2. REPLACE customer.email = newCanonicalEmail
  3. REMOVE guard(oldCanonicalEmail) [after verifying owner]

Commit:
  Customer holds only the new email.
  New guard belongs to the customer.
  Old guard is released per policy.
```

If old emails must not be immediately reusable, **do not REMOVE the old guard**: instead transition it to a **tombstone/reserved** state with an explicit deadline, keeping insert-only guards blocking new claims until safely released.

### 7.1. SDK Transaction Pattern for Changing Email

This is the persistence layer of a `ChangeCustomerEmail` command after the Service has verified authorization, ownership, `expectedOldEmail`, the new canonical email, and a stable `commandId`.

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.transactions.TransactionGetResult;
import java.util.Objects;

public void changeEmail(
        Cluster cluster,
        Collection customers,
        Collection uniqueGuards,
        String trustedTenantId,
        String customerId,
        String expectedOldEmail,
        String newCanonicalEmail,
        String commandId) {

    String newGuardId = BusinessKeys.emailGuardKey(
            trustedTenantId, newCanonicalEmail);

    cluster.transactions().run(ctx -> {
        TransactionGetResult customer =
                ctx.get(customers, customerId);
        JsonObject current = customer.contentAs(JsonObject.class);

        if (!trustedTenantId.equals(
                    current.getString("tenant_id"))) {
            throw new CustomerNotFoundException();
        }
        String actualOldEmail = current.getString("email");
        if (!Objects.equals(expectedOldEmail, actualOldEmail)) {
            throw new StaleEmailChangeException();
        }
        if (newCanonicalEmail.equals(actualOldEmail)) {
            return; // Same canonical email: no new guard needed.
        }

        String oldGuardId = BusinessKeys.emailGuardKey(
                trustedTenantId, actualOldEmail);
        TransactionGetResult oldGuard =
                ctx.get(uniqueGuards, oldGuardId);
        JsonObject oldGuardBody =
                oldGuard.contentAs(JsonObject.class);

        if (!customerId.equals(
                    oldGuardBody.getString("owner_id"))
                || !trustedTenantId.equals(
                    oldGuardBody.getString("tenant_id"))) {
            throw new UniqueGuardInvariantViolationException();
        }

        JsonObject newGuard = JsonObject.create()
                .put("kind", "UNIQUE_EMAIL")
                .put("tenant_id", trustedTenantId)
                .put("canonical_email", newCanonicalEmail)
                .put("owner_id", customerId)
                .put("claim_command_id", commandId)
                .put("state", "ACTIVE")
                .put("canonicalization_version", 1);

        ctx.insert(uniqueGuards, newGuardId, newGuard);

        current.put("email", newCanonicalEmail);
        ctx.replace(customer, current);

        // Remove only if policy permits immediate reuse of the old email.
        ctx.remove(oldGuard);
    });
}
```

`StaleEmailChangeException` and `UniqueGuardInvariantViolationException` are application-defined domain exceptions. This snippet **omits** `TransactionCommitAmbiguousException`/reconciliation wrapping to focus on mutation ordering; production must handle it as in section 6 using **the same `customerId` and `commandId`**, never retrying with a new ID.

**Why include `expectedOldEmail`?** If users A and B submit two conflicting email-change commands, both must not apply sequentially just because the SDK retries transactions. Stale commands must be rejected once the current email no longer matches what the client observed. Alongside this check, **transactions/CAS** prevent concurrent mutations from committing as if no conflict existed.

**Important:** each transaction/SDK version has specific rules when callbacks throw exceptions and retry. Never catch and swallow business errors inside the lambda, never call external APIs inside the lambda, and never generate a fresh `commandId` per attempt.

### 7.2. Multiple Uniqueness Constraints on One Aggregate

Suppose a Customer must have both a unique **email** and a unique **username** within the tenant:

```text
Customer creation transaction:
  INSERT guard(email-v1, tenant, canonicalEmail)
  INSERT guard(username-v1, tenant, canonicalUsername)
  INSERT customer(customerId)
```

If the username collides, the transaction must roll back the email guard as well; never leave an email reserved when no customer exists. When renaming only the username, update only the username guard and customer without touching the unchanged email guard.

**Never let a separate "helper" commit each guard independently** inside an all-or-nothing use case. A `UniqueKeyService`/factory can build and validate keys, while the transaction boundary stays coordinated by the application owner and persistence adapter.

### 7.3. Changing Keys When the Aggregate ID Is the Business Key

Sometimes Strategy A from section 5 was adopted and SKU became `ProductDocument.@Id`. When a SKU must change:

1. Claim the new key via insert-only.
2. Copy/migrate validated contents with appropriate CAS/versioning.
3. Release or retain a redirect/tombstone at the old key per policy.
4. Update external **references** outside the transaction/collection in a controlled manner.

A Couchbase transaction can atomically create the new key and delete the old key within supported scope, yet it will not update bookmarked URLs, event histories, or data in another microservice. If renames occur regularly, **stable surrogate IDs + guards** are generally simpler and safer.

## 8. Deletion, Deactivation, Key Reuse, and Tombstones

"Deleting an account" does not automatically mean "that email can be re-registered immediately." You need a **lifecycle ownership policy**.

| Uniqueness policy | When entity is deleted/deactivated | Guard behavior |
| --- | --- | --- |
| Unique among ACTIVE, immediately reusable | Deactivate/delete entity and release key **atomically** | Remove guard or transition state with safe reclaim |
| Unique among ACTIVE, held 30 days against impersonation | Block new owners for 30 days | Tombstone/RESERVED, purge after retention |
| Permanently unique (e.g., legal ID) | Key must never be reused even if voided | Keep guard/tombstone long-term per policy |
| Unique per fiscal period | Key includes period/year/series | Guard scoped to period; other periods can reuse number |
| Unique tied to TTL-expiring record | Decide whether post-expiry reuse is allowed | Prevent guard/owner lifecycle skew |

### 8.1. Deleting Guard First or Entity First Is Broken Without Atomicity

**Delete guard first:** Customer remains ACTIVE with the old email briefly; another request can claim that email and create a second Customer.

**Delete entity first:** the email remains locked by an orphan guard if the process crashes right after deleting the entity.

When strong consistency across both documents is required, put `delete/soft-delete Customer` and `remove/replace guard` inside **one transaction**. Before removing a guard, read and verify `owner_id` matches; never let a delayed delete command delete a guard already **reclaimed by a new owner**.

### 8.2. Tombstones Must Have Explicit Semantics

A guard holding a reservation after deactivation:

```json
{
  "kind": "UNIQUE_USERNAME",
  "tenant_id": "store-01",
  "canonical_value": "user-42",
  "owner_id": "customer::store-01::abc",
  "state": "RESERVED_AFTER_DELETE",
  "released_at_ms": 1795595400000,
  "reuse_after_ms": 1798187400000,
  "deletion_command_id": "delete-K"
}
```

`released_at_ms` and `reuse_after_ms` are **business timestamps**, not Couchbase TTL metadata. A worker can scan and release eligible guards past the deadline using CAS/transactions so it never deletes a guard reclaimed between read and write.

**TTL does not execute a business "release unique key" command.** TTL removes documents per expiration rules. If auditability, reuse windows, old-ID reconciliation, or ABA protection matter, keep tombstones/receipts long enough with a safe cleanup workflow rather than treating expiry as a transaction callback.

### 8.3. ABA Risk When Releasing and Reclaiming

```text
T0: Guard E belongs to Customer A.
T1: A changes email; guard E is released.
T2: Customer B claims guard E.
T3: A stale delete/rename retry for A tries to delete guard E.
T4: Deleting by key without checking owner → B loses protection!
```

Prevention:

- **Always verify owner and generation/claim ID** on the guard before releasing it.
- Use CAS/transactions for read–check–write/delete; never call `collection.remove(guardKey)` blindly.
- Retried commands should carry **`commandId`** with receipts or preconditions so stale retries never act like fresh commands.
- If business rules forbid reuse, retain tombstones/guards and block fresh inserts.
- If reuse is allowed, prove delayed cleanup workers cannot delete a newer owner's guard.

### 8.4. Entity and Guard TTLs Must Be Designed Together

A common mistake is setting **guard TTL shorter than entity lifetime**. The guard expires while Customer stays ACTIVE; a second user registers the same email, leaving two ACTIVE customers.

Minimum safety condition:

```text
At all times while Customer is ACTIVE with unique email E:
    Guard(E) must exist and owner_id must point to that Customer.
```

If temporary entities use TTL, design a matching guard cleanup/release workflow that remains safe even if cleanup jobs lag or retry. Never give two documents independent TTLs and assume they expire at the exact same instant. For critical records, avoid automatic TTL on ACTIVE guards; use transactional state transitions and clean up guards only afterward.

## 9. Why "Check with SQL++ First" Is Not Enough

Suppose two Customer documents use different UUID keys:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant Q as Query Service
    participant KV as Data Service
    A->>Q: SELECT email=E => 0 rows
    B->>Q: SELECT email=E => 0 rows
    A->>KV: INSERT customer::UUID-A (email=E)
    B->>KV: INSERT customer::UUID-B (email=E)
    KV-->>A: Success
    KV-->>B: Success
    Note over A,B: Two different IDs, both succeed!
```

Even if both `SELECT` statements see the **freshest index**, the **check-then-act** race still remains. SQL++ `REQUEST_PLUS` scan consistency ensures the index catches up to mutations committed up to query start; it **does not combine** a `SELECT` and a subsequent KV insert into an atomic compare-and-write.

### 9.1. Queries Serve Search; Guards Serve Enforcement

Example query to display a customer by email:

```sql
SELECT META(c).id AS documentId,
       c.tenant_id, c.email, c.status
FROM `shop`.`sales`.`customers` AS c
WHERE c.tenant_id = $tenantId
  AND c.email = $canonicalEmail;
```

Supporting index:

```sql
CREATE INDEX ix_customers_tenant_email
ON `shop`.`sales`.`customers`(
    tenant_id, email
);
```

Indexes speed up queries and help **detect legacy duplicates**; they do not replace **insert-if-absent on guard keys**. If `Customer.email` can be `MISSING`/`NULL`, decide explicitly whether to filter it out—never treat missing values as a shared valid email claiming one common guard for everyone.

### 9.2. Key Lookups Usually Do Not Need a Secondary Index

When the normalized email is known:

```java
String guardId = BusinessKeys.emailGuardKey(
        trustedTenantId, canonicalEmail);

JsonObject guard = uniqueGuards.get(guardId).contentAsObject();
String ownerId = guard.getString("owner_id");
```

Accessing a guard by **KV key** needs no index on `canonical_email` to look up one guard. Secondary indexes remain helpful for operational dashboards or scanning guards by state/tenant, yet **never use SQL++ SELECT to claim uniqueness**.

### 9.3. "Duplicate Detection" Queries Are for Migrations, Not Business Locks

A SQL++ query to audit legacy data:

```sql
SELECT c.tenant_id,
       c.email,
       COUNT(1) AS duplicateCount
FROM `shop`.`sales`.`customers` AS c
WHERE c.status = "ACTIVE"
  AND c.email IS NOT MISSING
  AND c.email IS NOT NULL
GROUP BY c.tenant_id, c.email
HAVING COUNT(1) > 1;
```

This groups by the **stored raw email**. If business logic treats email case-insensitively, reports must group by the **policy-canonicalized value**; ad hoc `LOWER(email)` may diverge from Java canonicalization, especially with Unicode. A safe migration populates `canonical_email` using the exact canonicalizer first and audits against that field.

Index consistency also matters during audits. Never treat a "zero duplicates" query result from a lagging index as proof that enforcing new uniqueness rules has no races.

## 10. Application Boundaries: Service, Guard Coordinator, and Repository

A clean separation of responsibilities:

```mermaid
flowchart LR
    API["CustomerController"]
    APP["CustomerApplicationService"]
    CANON["EmailCanonicalizer v1"]
    AUTH["Authorization / trusted tenant"]
    PORT["CustomerRegistrationPort"]
    ADAPTER["CouchbaseCustomerRegistrationAdapter"]
    CUSTOMER["Customer entity"]
    GUARD["Unique guard"]
    API --> APP
    AUTH --> APP
    APP --> CANON
    APP --> PORT
    PORT -. "implemented by" .- ADAPTER
    ADAPTER --> CUSTOMER
    ADAPTER --> GUARD
```

| Component | Responsibility | Avoid |
| --- | --- | --- |
| Controller | DTOs, `@Valid`, 201/409/202 statuses, request ID | Building document keys or calling `Cluster` |
| Application Service | Tenant/actor authorization, canonicalization, idempotency policy, rename/delete workflows | Ignoring key conflicts by generating a new UUID |
| Domain aggregate | ACTIVE/DELETED rules, whether email can change, invariants | Knowing `QueryCriteria` or JSON paths |
| `CustomerRegistrationPort` | Contracts `claimEmailAndCreate`, `changeEmail`, `releaseEmail` | Returning raw `JsonObject` to HTTP |
| Couchbase adapter | Key builder, KV `insert`, transactions, CAS, guard mapping | Deciding which actor may edit an account |
| Read repository / query adapter | Customer search, pagination, SQL++/indexes | Enforcing uniqueness by querying before save |

An application command type:

```java
package com.example.shop.customers.application;

public record RegisterCustomerCommand(
        String trustedTenantId,
        String actorId,
        String rawEmail,
        String idempotencyKey
) {}
```

`trustedTenantId` and `actorId` in the command must come from an **authenticated principal/identity**; never trust fields supplied in the JSON body. The Service canonicalizes `rawEmail` per policy and passes `canonicalEmail`, stable `customerId`, and `commandId` to the adapter.

### 10.1. Ports Express Business Semantics, Not SQL Operations

```java
public interface CustomerRegistrationPort {
    RegistrationResult claimEmailAndCreate(
            AuthorizedRegistration command,
            String canonicalEmail,
            String stableCustomerId);

    RegistrationResult changeEmail(
            AuthorizedEmailChange command,
            String newCanonicalEmail);
}
```

`RegistrationResult`, `AuthorizedRegistration`, and `AuthorizedEmailChange` are **project-defined application types**. `AuthorizedEmailChange` carries preconditions (existing customer, expected email/version, command ID). The adapter executes guards and transactions while the Service protects workflows and authorization boundaries.

In small apps, calling `CouchbaseTemplate`/repositories directly from the Service is fine, provided there is still **one official write path** for the email constraint. Never let a profile service, admin API, and data importer each write `CustomerDocument.email` independently.

### 10.2. When Only One Aggregate/Document Exists

If the natural key is the document ID, Spring Data repositories and `CouchbaseTemplate.insertById` suffice for create-only operations. Using a transaction solely for "uniqueness" within **a single document** adds unnecessary overhead.

Conversely, when Customer and guard are **two documents**, putting `@Transactional` on a method without verifying the transaction manager and participating operations is risky. Pin your Spring Data version, configure `CouchbaseTransactionManager`/operators properly if using Spring transactions, and **test rollbacks mid-flight between both mutations**.

### 10.3. What About Multiple Services or Clusters?

One guard collection in a cluster can serve as the **uniqueness authority** across multiple entity types, provided all writers **pass through the same owner/transaction boundary**. However, if tenant A resides on cluster X and tenant B on cluster Y, separate `unique_guards` collections per cluster **cannot enforce global uniqueness**.

When a "globally unique username across all clusters" rule exists, you need a **single shared authority**: a registry service with a consistent keyspace/transaction boundary, or another store suited for global uniqueness. Never equate identical collection names across clusters with a distributed unique constraint.

Similarly, if the Customer service owns emails while Billing also writes email guards in its own database, enforcement is split. Place **write ownership** for uniqueness in one place and expose clear command APIs.

## 11. Idempotency and Ambiguous Commit Errors

Even when only one request can win a unique guard, the application must distinguish **a retry of the same command** from **a new claimant racing for the value**.

### 11.1. Scenarios Sharing the Same Guard Key

| Case | Current guard owner | Incoming command | Behavior |
| --- | --- | --- | --- |
| New registration, no guard yet | Nobody | A claims email E | Attempt insert-only / transaction |
| Retry of same command A after timeout | Customer A / command A | A claims E again | Check receipt/guard/entity, replay confirmed result |
| Customer B chooses email E | Customer A | B claims E | Return `DuplicateEmail`/409; do not create Customer B |
| Customer A changed email and B claimed E | Customer B | Stale rename/delete retry from A | **Never** delete or overwrite B's guard |
| Guard E exists without an owner | Orphan from bug/legacy | New claim | Never overwrite with upsert; route to controlled recovery |

**Duplicate key does not automatically mean "same request."** Only after checking tenant, canonical value, owner, command ID, payload fingerprint, and authorization can you decide between replay and conflict. In workflows involving payments or outbox events, an existing guard alone does not prove the entire workflow finished.

### 11.2. Use Command Receipts When Exact Replay Is Required

A receipt keyed by `(tenant, actor, operation, idempotencyKey)` can store:

```json
{
  "tenant_id": "store-01",
  "actor_id": "customer-42",
  "operation": "REGISTER_CUSTOMER",
  "command_id": "register-K",
  "fingerprint": "sha256:...",
  "state": "SUCCEEDED",
  "customer_id": "customer::store-01::b725",
  "original_http_status": 201,
  "result": {
    "customerId": "customer::store-01::b725"
  }
}
```

When a workflow requires **Customer + Guard + Receipt + Outbox** to exist together or not at all, enlist all four in one Couchbase transaction where server/config supports it. Never persist `SUCCEEDED` before the entity creation actually commits.

When account signup must send a verification email, write `VerificationRequested` to the **outbox** inside the transaction and dispatch the email after commit. Outbox workers may deliver at least once; consumers/providers need event IDs/deduplication rather than sending emails inside retryable transaction callbacks.

### 11.3. Commit Ambiguity

```text
T0: Transaction begins claiming guard + creating Customer.
T1: Server may have completed the commit.
T2: Connection drops before caller learns the final outcome.
T3: Caller sees timeout / TransactionCommitAmbiguousException.
```

Do not assume "the transaction rolled back," and do not generate a fresh `customerId` and rerun the whole workflow. Use **the exact same guard key, `stableCustomerId`, and `commandId`**, read committed state through an appropriate lookup path, verify owner/fingerprint, and return `PENDING/UNKNOWN` if proof is still unavailable.

A single KV `get` missing Customer while a transaction is ambiguous **is not absolute proof** that commit won't finalize. Run bounded reconciliation, monitor transaction/cleanup health, and never delete a guard that may belong to an in-flight attempt.

### 11.4. Non-Transactional Claims Require Leases/Fencing and Recovery

Sometimes legacy setups cannot use multi-document transactions. A trade-off alternative:

```text
INSERT guard(E, state=PENDING, owner=A, lease=fencing-42)
INSERT Customer A
CAS UPDATE guard(E, state=ACTIVE) if owner/fencing still match
```

This leaves a window for **orphan guards** or inconsistent Customers. You need:

- Bounded leases plus **fencing tokens/generations** so stalled old workers cannot write past newer ones.
- A recovery worker that inspects guard + Customer/receipt and reconciles before releasing.
- Rejection of new claims while a `PENDING` guard awaits safe resolution.
- Step-level idempotency and retry limits.
- Crash testing at every step and multi-worker concurrency tests.

**Never treat lease + TTL as equivalent to ACID.** If uniqueness must hold strictly at all times, prefer single-document keys or real transactions instead of rolling your own lock without fencing.

## 12. Historical Data and Migrating from "Query-Before-Save" to Unique Guards

Suppose a system already has millions of UUID-keyed Customers without guards. Simply deploying new `ctx.insert(guard, newEmail)` code looks safe, yet legacy data already holds that email **with no guard**. New signups can still claim an existing customer's email.

This is a **migration gap bug**, not a transaction bug.

### 12.1. Safe Migration Sequence

| Phase | Work | Go / No-go criteria |
| --- | --- | --- |
| **0. Define policy** | Scope, canonicalization version, ACTIVE/DELETED rules, reuse rules | Signed off by product and security owners |
| **1. Audit** | Scan legacy data, compute canonical values, report duplicates and missing fields | Complete conflict list ready for remediation |
| **2. Close race window** | Temporarily **pause creates/renames** touching uniqueness, or use a proven bridge gate | Zero legacy writers bypassing guards |
| **3. Resolve duplicates** | Pick rightful owners, merge/rename/quarantine per policy | At most one owner per canonical key |
| **4. Backfill guards** | Insert-only guards for each entitled entity by canonical key | Zero owner mismatches or omissions |
| **5. Verify** | Reconcile both Customer → Guard and Guard → Customer | Dataset satisfies invariant |
| **6. Enable new write path** | Enable guard-based transactional creates/renames/deletes and reopen traffic | Zero legacy bypasses |
| **7. Cleanup** | Keep metrics, update indexes, delete old check-then-save code | Regression and concurrency tests pass |

**Crucial:** if writers cannot pause, you need a transition protocol that **blocks claiming un-backfilled emails** (e.g., a canonical-key gate/authority) obeyed by **all** old and new writers. Turning on dual-writes on some instances while older instances still run `findByEmail + save(UUID)` **provides zero uniqueness guarantee**.

During backfill, define **`MISSING` vs. `NULL`** policy explicitly. If email is optional, customers lacking an email must not all fight over a shared `"null"` guard key. If email is required, remediate missing values before declaring migration complete.

### 12.2. Reading, Reconciling, and Backfill Errors

For each ACTIVE Customer:

```text
canonical = normalize(customer.email, policyVersion=1)
guardKey = emailGuardKey(customer.tenantId, canonical)

INSERT guard(guardKey -> customerId)
    - If succeeds: record backfilled
    - If duplicate with same owner/canonical: idempotent, skip
    - If duplicate with different owner: data conflict requiring resolution
    - If timeout: lookup + reconcile; never blindly mark failed
```

If mutations continue during backfill, use CAS/transactions so you never create a guard for an email **that changed** between reading Customer and inserting the guard. A stale export snapshot is not live state; compare versions/timestamps or use a clean write freeze.

**Never delete a guard just because a lagging SQL++ index says the Customer "does not exist."** Check the source key directly, inspect transaction state, and follow recovery/retention policies.

### 12.3. Changing Canonicalization Policy Is a Data Migration

Suppose `v1` was case-sensitive while `v2` is case-insensitive:

```text
v1: "User-42" != "user-42"
v2: both normalize to "USER-42"
```

Two valid `v1` records can **collide under `v2`**. Never just change `canonicalSku()` or bump the prefix to `sku-v2` and let `v2` write guards alongside `v1`. Old writers will keep claiming `v1` keys while new writers claim `v2` keys for the same semantic value.

You need:

1. Pre-deployment analysis of **collisions under the new policy**.
2. Policy-driven owner resolution for every colliding pair.
3. A dual-read/dual-claim phase or write freeze backed by a shared authority.
4. CAS-guarded migrations of documents/guards with command IDs and rollback plans.
5. Removal of `v1` only once all writers speak `v2` and orphan checks pass.

In polyglot systems (Java, Go, Node.js, etc.), character normalization, composite framing, and hashing must be specified **in UTF-8 bytes** in a shared contract. Java's `String.length()` counts UTF-16 code units; if another language counts code points or UTF-8 bytes, two services will derive **two different guard keys**. Standardize canonical encoding in UTF-8 with **byte-length prefixes** or a universal canonical format, and build cross-language test vectors before running mixed writers.

### 12.4. Backup Restores Must Also Restore the Invariant

Restoring `customers` without `unique_guards` leaves valid Customers with unclaimed emails. Restoring guards without Customers leaves orphan locks.

A recovery runbook needs:

- Point-in-time consistent restore of entities and guards/receipts together, or blocking creates/renames until reconciliation and guard backfill finish.
- Rebuilding secondary indexes if needed, **never using indexes to replace guards**.
- Bidirectional reconciliation: key → owner and owner → key.
- Running concurrent-duplicate integration tests before reopening traffic.
- Audit logging and rollback hooks when restores/migrations touch sensitive business state.

## 13. Reactive APIs: Uniqueness Still Lives in Atomic Keys

WebFlux and Reactor **do not change uniqueness rules**. Arbitration still happens at a single `insert` on a canonical key or a transaction claiming guard + entity.

### 13.1. A Reactive Fragment Using Only `findByEmail` Is Still Insufficient

```java
// INSUFFICIENT: check-then-act race still exists.
return reactiveCustomerRepository
        .findByTenantIdAndEmail(tenant, email)
        .hasElement()
        .flatMap(exists -> exists
                ? Mono.error(new DuplicateEmailException())
                : reactiveCustomerRepository.save(newCustomer));
```

Two concurrent subscriptions can both observe empty results and write two UUIDs. Do not fix it with JVM `synchronized`, because multiple pods still race.

### 13.2. Reactive Transaction Using the Same Stable Guard Key

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.ReactiveCollection;
import com.couchbase.client.java.json.JsonObject;
import reactor.core.publisher.Mono;

public Mono<?> createUniqueCustomerReactive(
        Cluster cluster,
        ReactiveCollection uniqueGuards,
        ReactiveCollection customers,
        String guardId,
        String stableCustomerId,
        String trustedTenantId,
        String canonicalEmail) {

    // guardId, customerId, tenant, and email are locked before subscription.
    return Mono.defer(() ->
        cluster.reactive().transactions().run(ctx ->
            ctx.insert(uniqueGuards, guardId,
                    JsonObject.create()
                            .put("tenant_id", trustedTenantId)
                            .put("canonical_email", canonicalEmail)
                            .put("owner_id", stableCustomerId))
               .then(ctx.insert(customers, stableCustomerId,
                    JsonObject.create()
                            .put("tenant_id", trustedTenantId)
                            .put("email", canonicalEmail)
                            .put("status", "ACTIVE")))
        )
    );
}
```

This is a **reactive SDK transaction skeleton**; it omits payload fingerprinting, actor authorization, error mapping, and reconciliation—add those before production use. Obtain `ReactiveCollection` from the matching scope, e.g., `scope.collection("unique_guards").reactive()`. Construct fresh `JsonObject` instances **inside the callback** to avoid sharing mutable state across SDK retry attempts.

**Never call `.block()` on reactive request paths.** Since transactions can retry callbacks, never send emails or charge payments inside the lambda; write to an outbox in the transaction and publish after commit. On ambiguous transaction errors, never blindly `retryWhen` and mint a new Customer ID; inspect guard/customer/receipt using **stable IDs**.

### 13.3. Testing Two Concurrent Subscriptions

Using the same `guardId` and two distinct `stableCustomerId`s:

- Run two create flows concurrently, each with its own publisher/command.
- Final state must never contain two ACTIVE Customers sharing the same canonical email.
- Re-subscribing **the same command** after a timeout must hit receipt/reconciliation rather than creating a new owner.
- `StepVerifier` checks emission/error/termination signals, yet **does not replace real Couchbase transaction integration tests**.
- Verify that mutable `JsonObject`s or state are never shared across subscriptions in ways that corrupt guard bodies.

## 14. Testing Uniqueness Constraints and Key Strategies

A test checking only that `repository.findByTenantIdAndEmail` returns one record **does not prove uniqueness**. Test the key builder, concurrent writer races, transaction atomicity, releases/migrations, and error recovery.

### 14.1. Unit Tests for Key Normalization and Scope

```java
import static org.assertj.core.api.Assertions.*;
import org.junit.jupiter.api.Test;

@Test
void sameSkuCanonicalizesToSameKeyWithinTenant() {
    String first = BusinessKeys.skuKey("store-01", " sku-42 ");
    String second = BusinessKeys.skuKey("store-01", "SKU-42");
    assertThat(first).isEqualTo(second);
}

@Test
void sameSkuHasDifferentKeyAcrossTenants() {
    String t1 = BusinessKeys.skuKey("store-01", "SKU-42");
    String t2 = BusinessKeys.skuKey("store-02", "SKU-42");
    assertThat(t1).isNotEqualTo(t2);
}

@Test
void invalidSkuFailsBeforeDatabaseCall() {
    assertThatThrownBy(() ->
            BusinessKeys.skuKey("store-01", "SKU :: 42"))
            .isInstanceOf(IllegalArgumentException.class);
}
```

Place these methods inside a JUnit class `BusinessKeysTest` importing `BusinessKeys`. Add tests for Unicode normalization, `Locale.ROOT`, composite pairs containing identical delimiters, and **cross-language test vectors** when multiple runtimes write keys.

### 14.2. Integration Test: Two Requests Racing on the Same Guard

Against real Couchbase, construct two distinct commands:

```text
Command A: tenant=it-T, email=e@example.com, customerId=A
Command B: tenant=it-T, email=e@example.com, customerId=B

Run both requests simultaneously (barrier):
  A -> transaction INSERT guard E, Customer A
  B -> transaction INSERT guard E, Customer B

Assert after all transaction attempts resolve:
  Guard(E).owner_id ∈ {A, B}
  Only the Customer matching the owner exists in ACTIVE state
  The other Customer does not exist (if transaction aborted)
  Zero pairs of ACTIVE Customers share the same canonical email
```

Tests should use **two real concurrent tasks/connections/clients** or two pods, not sequential calls. Transient conflicts may trigger bounded retries; the crucial assertion is **never having two winning owners** and ensuring guard and entity match afterward, not forcing a predetermined thread to win.

### 14.3. Failure Injection to Catch Fake Transactions

| Failure point | How to simulate | Expectation |
| --- | --- | --- |
| After claiming guard, before creating Customer | Throw exception inside test transaction | Zero orphan guards, zero new Customers |
| Guard already owned by another | Attempt create with duplicate email | Second Customer never created |
| Ambiguous transaction commit | Simulate network failure on commit | Reconcile; never mint a new ID |
| Two competing renames on same Customer | Same `expectedOldEmail` on both | One commits; stale command conflicts / re-evaluates |
| Rename to already-claimed email | New key claim hits duplicate | Old email and old guard **remain unchanged** |
| Customer deleted but cleanup lags | Simulate crash after step 1 in non-transactional design | Recovery detects inconsistent state |
| Stale delete retries after new owner claims | Delayed stale cleanup command | Never deletes new owner's guard |
| Guard TTL too short | Create ACTIVE Customer, wait past guard expiry | Test exposes duplicate risk; fix retention |
| Lagging query index | KV write then `NOT_BOUNDED` SQL++ | Empty result never used to claim uniqueness |
| Divergent v1/v2 key normalization | Run mixed-policy writers | Tests/bridge block duplicates |
| Cross-tenant | Same email in two tenants | Two distinct guard keys if tenant-scoped |
| Cross-collection / global | Same email across two collections | If global policy, both must use one shared guard authority |

**Post-failure verification:** read guards and Customers directly via KV using stable keys rather than relying solely on SQL++ secondary indexes. Afterward, run index queries with matching consistency to verify reporting views.

### 14.4. Testing Duplicate Handling by Owner and Fingerprint

| Guard lookup | Incoming command | Appropriate outcome |
| --- | --- | --- |
| No guard, no entity | New command | Claim via insert/transaction |
| Guard with same owner, same command ID | Retry of exact command | Replay verified receipt/success |
| Guard with same owner, different command ID | New edit/action request | Check state machine and permissions; never assume success |
| Guard with different owner | New claim | Conflict; do not alter owner |
| Guard with matching hash key, different canonical value | Data/hash collision or bug | Never replay; quarantine and alert |
| Guard exists without Customer | Orphan or unresolved transaction | Run recovery; never overwrite guard with upsert |
| Customer exists without guard | Migration/bug/TTL mismatch | Halt write path and repair invariant before new claims |

In multi-tenant systems, also test an attacker guessing guard IDs or Customer IDs. Never return another user's email/owner inside a "duplicate email" error if security policy forbids account enumeration; return generic messaging externally and audit internally.

## 15. Operations: Contention, Indexes, Security, and Observability

### 15.1. Is a "Hot" Guard a Problem?

If hundreds of requests race to register a popular username, all target **the same guard key**. That is **correct for enforcement**: only one owner can win. However, heavy contention can raise transaction retries, CAS conflicts, latency, and Data Service load.

Ways to reduce overhead **without breaking invariants**:

- Validate and canonicalize early; rate-limit fairly by actor/tenant/IP.
- If the guard is already ACTIVE, return a verified conflict instead of endlessly launching new transactions.
- Use bounded backoff/jitter and circuit breakers on contended workflows.
- Route extreme hot keys through a **single logical owner/queue per canonical key**, while still keeping guard insert/CAS as the final safety net.
- Ensure guard keys hash across partitions well and measure actual key distribution and throughput; never assume identical prefixes automatically collapse to one node.

**Never** resolve contention by appending a random suffix to guard keys:

```text
WRONG:
uniq::email::<digest>::random-1
uniq::email::<digest>::random-2
```

Two callers will create two distinct guards, breaking uniqueness completely. Load partitioning still requires **one single authority per canonical value**; never replicate the enforcement point for one value without strong synchronization.

### 15.2. Minimum Observability Metrics

| Metric / alert | Meaning |
| --- | --- |
| `unique.claim.success` | Count of newly claimed unique values |
| `unique.claim.conflict` | Value already held by another owner |
| `unique.claim.retry_same_command` | Valid replay after timeout |
| `unique.claim.unknown_outcome` | Transactions ending with unconfirmed outcome |
| `unique.guard.orphan_count` | Guards pointing to no valid owner |
| `unique.owner.missing_guard` | ACTIVE entities lacking a guard |
| `unique.rename.transaction_abort` | Renames aborted by contention or errors |
| `unique.cleanup.stale_attempt` | Stale worker trying to delete a reassigned guard |
| `unique.canonicalization.version` | Active policy/key format version per writer |
| `unique.transaction.latency_p95/p99` | Transaction cost and contention latency |
| `unique.migration.progress` | Percentage of entities backed by valid guards |
| `unique.guard.release_backlog` | Overdue tombstones awaiting cleanup |

Never put raw emails or usernames in **metric labels**, which explodes cardinality and leaks PII. Use uniqueness kind, allowed tenant/region, canonicalization version, categorized error codes, and anonymized correlation IDs.

### 15.3. Runbook When Real Duplicates Are Discovered

1. **Pause the affected write path** if ongoing writes could worsen invariant violations.
2. Verify canonicalization versions, tenant scopes, and whether **all writers share the same guard collection**.
3. Inspect entities and guards via KV keys; if querying SQL++, choose proper scan consistency and verify actual document keys.
4. Diagnose root cause: **legacy writer bypass**, incomplete migration, v1/v2 policy mismatch, premature guard TTL expiry, or buggy owner release.
5. Select the legitimate owner via business/authorization policy—never strip an account using arbitrary `MIN(id)` or timestamps.
6. Repair entities + guards atomically via transactions/CAS with audit logs; never delete records referenced elsewhere without a plan.
7. Add regression tests and reopen the write path only after reconciling the entire affected dataset.

### 15.4. Access Control, Personal Data, and Auditing

- `canonical_email` inside a guard is **personal data**; enforce least-privilege RBAC, encryption/retention, and data-access policies.
- Hashing emails in document keys hides addresses in keys, yet plain SHA-256 does not stop **dictionary attacks** on predictable emails/usernames. Where key confidentiality matters strongly, use HMAC with secret management and rotation.
- Never accept arbitrary `tenantId`, `ownerId`, or `guardKey` from callers as valid commands. The server derives keys from verified identity and controlled canonicalizers.
- Admin migrations require privileged roles, dry runs, audits, and recovery procedures. Never expose a "force release any guard" endpoint to end users.
- Never log full `JsonObject` payloads containing emails, tokens, or sensitive details in exception handlers.

## 16. Symptom-Based Troubleshooting

| Symptom | Likely cause | Investigation steps |
| --- | --- | --- |
| Two customers with the same email still get created | `findByEmail` + `save(UUID)`; writers target different guard collections/keys; guard TTL expired | Compare canonical keys, collections, transactions, and active writer builds |
| Same email in different casing creates two guards | Inconsistent canonicalization | Safely log policy versions; test `canonicalEmail` and key vectors |
| User cannot register even though Customer query shows no email | Orphan guard, tombstone, or index lag | KV `get(guardId)`; inspect owner, lease, and state |
| `DocumentExistsException` after request timeout | Initial insert may have succeeded | Reconcile fingerprint/owner/command; never invent a new ID |
| Transaction aborted yet a Customer exists | `collection.insert` ran **outside `ctx`**, or legacy data | Audit all mutation paths and raw KV docs |
| Rename succeeds yet old email stays locked | Old guard unreleased, intentional retention reserve, or cleanup failure | Inspect old/new guards; check transaction vs. retention policy |
| Retried delete wipes new owner's guard | Missing owner/generation/CAS check | Add fencing/preconditions and ABA tests |
| `@Version` fails to stop duplicate emails | CAS protects only **single documents** | Use guard keys or natural IDs, not version alone |
| Duplicates start appearing right after deploy | v1/v2 key builders diverged or old writer bypassed | Audit rollout versions and migration gates |
| SQL++ `COUNT=0` while guard already exists | Lagging index, mismatched scope or type filter | Read guard via KV; check scan consistency and indexes |
| Guard key length error | Long/Unicode composite values placed raw in key | Measure UTF-8 bytes; use canonical encoding + digest |
| Transaction retry spike | Hot unique value, excessive concurrent claims | Rate-limit/backoff, inspect p95/p99, avoid blind retries |
| Reactive path still creates two records | `findBy...` before `save(UUID)` or multiple subscriptions | Switch to atomic insert/transaction with stable keys |
| All guards vanish after restore | Backup/recovery omitted the guard collection | Pause writes, reconcile, and backfill before reopening |

**Pragmatic diagnostic order:** confirm uniqueness policy → canonicalization/key bytes → scope/collection → atomic insert or transaction → owner/fingerprint → TTL/tombstones → migration/version → secondary indexes/read consistency. Never start by adding another index when two requests are writing to two different keys.

## 17. Pre-Merge Decision Checklist

### 17.1. Business Contract

1. Does uniqueness have a **clear scope**: cluster-wide, system-wide, per tenant, per org/period, or by state?
2. Are policies defined for optional `NULL`/`MISSING`, unverified emails, DELETED accounts, and tombstones?
3. Can values be renamed or reused? If so, what are the reserve/anti-ABA lifetimes?
4. Are canonicalization/formatting rules, versions, and Unicode/case/whitespace handling specified?
5. In polyglot systems, do key encodings and test vectors match byte-for-byte in UTF-8?

### 17.2. Keys and Storage

1. Was natural ID vs. surrogate ID + guard chosen **by aggregate lifecycle**, not merely fewer lines of code?
2. Does every guard key map 1:1 to a canonical value in **one single authority collection**?
3. Are document IDs within byte limits, free of delimiter ambiguity, and never sourced raw from clients?
4. Do create-only paths use `insert` (SDK or Template) rather than overwriting with `upsert`?
5. Do updates use CAS/`@Version` properly without mistaking CAS for a cross-document unique constraint?
6. Do renames/deletes verify guard owner/generation and update/release **in the same transaction** when invariants demand it?
7. Are ACTIVE guards prevented from expiring before entities, and do tombstone/receipt retentions cover retry/reuse windows?

### 17.3. Transactions and Concurrency

1. Do all mutations needing all-or-nothing atomicity (entity, guard, receipt, outbox) genuinely **enlist in the transaction**?
2. Are SDK callbacks free of fresh random IDs, external side effects, and uncontrolled shared mutable payloads?
3. Are commit ambiguity handlers, bounded reconciliation, and stable-ID retries in place?
4. Do duplicate-key handlers distinguish **same command / same owner** from **business conflict / different owner**?
5. Are two pods/threads tested claiming the exact same canonical key concurrently, leaving only one valid owner?
6. Are mid-step aborts, racing renames, stale cleanups, TTL expirations, and ABA scenarios tested?

### 17.4. Production Readiness

1. Are legacy writers blocked from bypassing guards during rollout/migration?
2. Were legacy duplicates audited and resolved before enabling enforcement?
3. Are queries/indexes reserved for search and audits rather than check-then-insert "uniqueness"?
4. Are metrics active for orphan/missing guards, conflicts, unknown outcomes, transaction retries, and release backlogs?
5. Do backup/restore runbooks cover entities, guards, receipts, and post-restore reconciliation?
6. Are RBAC, privacy, auditing, rate limits, and anti-enumeration API responses enforced?

## 18. Practice Exercises

### Exercise 1 — Defining Scope

A system serves 100 tenants. Each tenant may have product `SKU-42`, but no **single** tenant may have **two** products with the same SKU. Write the uniqueness tuple, key format, and KV method used for creation.

**Suggested answer:** `(trustedTenantId, canonicalSku)`; deterministic key like `product::<digest(tenant,sku)>` in the same products collection; `insert` creates if absent, and key collisions check owner/fingerprint before returning an error or replaying.

### Exercise 2 — The `exists` Race

Two requests call `findByTenantIdAndEmail`, see empty results, and `save` Customers under different UUIDs. Why do `REQUEST_PLUS` or an index `(tenant_id, email)` still fail to guarantee safety? Sketch the guard-`insert` flow instead.

**Answer:** query and mutation remain two separate steps; both requests can observe empty results before either writes. Atomic insert on a shared guard key is the only arbitration point deciding who wins the claim.

### Exercise 3 — Concatenation Collision on Composite Keys

Given `(tenant="ab", ref="c")` and `(tenant="a", ref="bc")`, demonstrate the bug with naive string concatenation, then write length-prefixed framing and hashing. Also test when a component contains `::`.

**Hint:** `2:ab1:c` differs from `1:a2:bc`. Across multiple programming languages, base prefix lengths on **UTF-8 bytes** rather than Java-specific UTF-16 units.

### Exercise 4 — Natural Key or Surrogate ID?

Given immutable `Product.sku` versus mutable `Customer.email` referenced by thousands of orders, how would you design `@Id` for each? Why should renaming `email` not change `Customer.@Id`?

### Exercise 5 — Customer Creation Transaction

Describe three mutations: `Customer`, `EmailGuard`, and `CommandReceipt`. If the process crashes after writing the guard but before writing Customer, what broken state results? Replace the three separate KV calls with one SDK transaction using `ctx.insert` and describe rollback.

**Suggested answer:** an orphan guard locks the email without a Customer; an all-or-nothing transaction—or complex fencing/recovery workflow if transactions are unavailable—is required.

### Exercise 6 — Contested Email Change

Customer A currently holds `a@example.com` and requests changing to `b@example.com` while Customer B also registers `b@example.com`. Write the order of claiming new / updating Customer / releasing old. What happens if claiming the new guard hits a duplicate?

**Answer:** the transaction must abort A's entire change; Customer A and guard `a@example.com` remain untouched, never releasing the old guard before the new claim succeeds.

### Exercise 7 — Deletion and Reuse

Email `e@example.com` is released by Customer A and reclaimed by Customer B. A's delayed cleanup worker later calls `remove(guardKey)`. What bug occurs? Add owner/generation checks and CAS.

### Exercise 8 — TTL

ACTIVE Customers are retained for 3 years, yet email guards have a 30-day TTL. How can two Customers end up with the same email? Design independent retentions for ACTIVE guards, tombstones, and idempotency receipts.

**Suggested answer:** the guard expires while the entity stays active, letting a newcomer claim the key; cleanup TTLs must match owner lifecycles and never replace explicit release commands.

### Exercise 9 — Changing Canonicalization from v1 to v2

`v1` is case-sensitive while `v2` is case-insensitive. Two Customers exist whose emails differ only by case. Outline the plan for conflict resolution, closing write races, guard backfill, writer cutover, and `v1` key cleanup.

### Exercise 10 — Global Username Across Multiple Clusters

Tenant A lives on cluster X and tenant B on cluster Y; the product requires **globally unique usernames across the entire platform**. Do two `unique_guards` collections on X and Y suffice? Propose a shared authority and claim/reconciliation protocol.

**Answer:** no; Couchbase key uniqueness is scoped to a single collection and does not synchronize across clusters automatically. You need a shared registry/service/transaction owner acting as the single source of truth for all writers.

### Exercise 11 — Reactive

Write a `Mono` creating Customer/Guard with the reactive transaction API. Why does `findByEmail(...).switchIfEmpty(save(new UUID()))` still race? When a publisher re-subscribes, how must IDs, commands, and fingerprints stay stable?

### Exercise 12 — Concurrency and Fault-Injection Tests

Design an integration test with two requests racing on the same key, a request arriving after an ambiguous transaction outcome, and a stale cleanup after deletion. List assertions on Guard, Customer, Receipt, and state; why is asserting `COUNT(*)=1` via SQL++ right after mutation insufficient?

**Hint:** read each KV key directly and verify owner/command; check counts after index convergence at the chosen consistency while ensuring zero orphan or missing guards.

## 19. Summary

In Spring Data Couchbase, **document key uniqueness** and **business attribute uniqueness** are not the same concept. Keys are unique only **within a collection**; secondary indexes speed up lookups but never replace write-time uniqueness enforcement. Define scope, canonicalization, and lifecycle before picking APIs.

- If the unique attribute is also the aggregate's immutable identity, **deterministic document keys + KV `insert`** may be the simplest solution.
- If the aggregate needs a stable ID while the unique attribute can change, use a **unique guard document** mapping canonical value → owner, plus **transactions** to create, rename, or delete entity and guard together.
- On retries, verify **tenant, owner, command ID, and fingerprint**; a duplicate key does not automatically mean a valid retry.
- On renames/deletions, control CAS, tombstones, TTLs, and ABA hazards; never let stale cleanups delete a new owner's guard.
- During migrations, prevent legacy writers from bypassing guards and backfill existing values before claiming uniqueness; handle v1/v2 policy shifts carefully.
- Use SQL++/indexes for discovery, reporting, and migrations; use **KV/transactions on deterministic keys** as the single point of enforcement.

A sound design proves its invariants **under truly concurrent requests**, **after mid-workflow crashes**, and **on retries following ambiguous commits**—not merely in sequential tests.

## 20. Official Reference Documentation

- [Couchbase Server — Data, Items, Keys and Values](https://docs.couchbase.com/server/current/learn/data/data.html): collection-level key uniqueness, immutability, and byte limits.
- [Couchbase Java SDK — KV Data Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `insert` vs. `upsert`, `DocumentExistsException`, `get`, `replace`, CAS, and expiry.
- [Couchbase Java SDK — Distributed ACID Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): `ctx.insert/get/replace/remove`, callback retries, and transaction boundaries.
- [Couchbase Java SDK — Transaction Concepts](https://docs.couchbase.com/java-sdk/current/concept-docs/transactions.html): staged mutations, atomic commits, cleanup, and visibility.
- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Id`, `@Field`, `@Version`/CAS, and document converters.
- [Spring Data Couchbase — Template Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): entity insert/update operations and `CouchbaseTemplate`.
- [Spring Data Couchbase — Transactions](https://docs.spring.io/spring-data/couchbase/reference/couchbase/transactions.html): `@Transactional` and version-specific transaction managers/operators.
- [Spring Data Couchbase — Repository Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): repository CRUD and derived queries.
- [Couchbase Server — Indexes](https://docs.couchbase.com/server/current/learn/services-and-indexes/indexes/indexes.html): role of primary/secondary indexes in the Query Service.
- [Couchbase Server — Create Secondary Index](https://docs.couchbase.com/server/current/guides/create-index.html): index structure for queries, not uniqueness enforcement.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): parameterization, scan consistency, and audit queries.
