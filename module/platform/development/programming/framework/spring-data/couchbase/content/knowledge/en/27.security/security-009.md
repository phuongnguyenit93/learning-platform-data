# Impact of Encrypted Fields on Queries and Indexes

## Lesson Objectives

When building a data access layer with **Spring Data Couchbase**, we typically combine **document mapping**, `CouchbaseRepository`, `CouchbaseTemplate`, SQL++ queries, and **Global Secondary Indexes (GSIs)** to filter, sort, paginate, or aggregate data. However, adding `@Encrypted` to an entity field changes more than how JSON is persisted: it also changes **which queries make sense**, **what indexes can help**, **client-side read/decryption cost**, and **what information leaks through metadata**.

In this lesson of the **Security** chapter in `SPRING_DATA_COUCHBASE`, we examine the concrete consequences for SQL++, the Index Service, Search Service, Analytics, repository methods, and Java SDK read paths. The focus is on **query modeling for encrypted data**, rather than re-teaching the entire key lifecycle from previous lessons.

After completing this lesson, you will be able to:

- Explain why a client-encrypted SDK field typically becomes an `encrypted$<field>` envelope and **the Query Service sees only ciphertext**.
- Distinguish `WHERE`, `ORDER BY`, `GROUP BY`, `DISTINCT`, `SUM`, `JOIN`, `LIKE`, Search/FTS, and SQL++ projections when operating on encrypted fields.
- Design **GSI indexes** on approved plaintext fields rather than building indexes hoping to "search plaintext" inside ciphertext.
- Identify when derived repository queries/`@Query`/projections return empty results, raw envelopes, or unexpected deserialization.
- Compare three search strategies: **changing the query contract**, **filtering unencrypted fields followed by bounded client decryption**, and **security-reviewed lookup tokens/blind indexes**.
- Understand that blind indexes support equality only under a specific contract, introduce **equality/frequency leakage**, and carry an independent key lifecycle.
- Handle index rebuilds, plaintext migrations, key rotations, CAS/TTL, tenant authorization, reactive pipelines, and transactions without exposing sensitive fields.
- Write tests distinguishing **encryption errors**, **query semantics**, **missing indexes**, **index lag**, and **RBAC denials**.

> **Example Assumptions:** Couchbase Server supports scopes/collections, with bucket `training`, scope `commerce`, and collection `orders`; the Spring Boot app uses compatible Spring Data Couchbase and Java SDK versions with configured `CryptoManager`/keyrings. `paymentReference` is synthetic sample data, not real payment info. Examples use modern Couchbase Server SQL++. **Never run sensitive-data experiments against production.**

## 1. From One Java Property to Two JSON Shapes

### 1.1. Entity Before and After Enabling FLE

Spring Data entity:

```java
package com.example.orders;

import com.couchbase.client.java.encryption.annotation.Encrypted;
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@Scope("commerce")
@Collection("orders")
public class Order {
    @Id
    private String id;
    private String tenantId;
    private String status;
    private String createdAt;
    private long total;

    @Encrypted
    private String paymentReference;

    protected Order() {}

    public Order(String id, String tenantId, String status,
                 String createdAt, long total, String paymentReference) {
        this.id = id;
        this.tenantId = tenantId;
        this.status = status;
        this.createdAt = createdAt;
        this.total = total;
        this.paymentReference = paymentReference;
    }

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public String getCreatedAt() { return createdAt; }
    public long getTotal() { return total; }
    public String getPaymentReference() { return paymentReference; }
}
```

The app holds `paymentReference` as a `String` in memory. Yet when the **write path actually uses FLE-aware serialization**, the raw document persisted in Couchbase looks like:

```json
{
  "tenantId": "tenant-a",
  "status": "PAID",
  "createdAt": "2026-11-01T10:00:00Z",
  "total": 250000,
  "encrypted$paymentReference": {
    "alg": "AEAD_AES_256_CBC_HMAC_SHA512",
    "kid": "order-pii-key-v1",
    "ciphertext": "<base64-ciphertext>"
  }
}
```

`encrypted$` is the default prefix in Java SDK 3 FLE. `alg` identifies the algorithm, `kid` identifies the key used, and `ciphertext` holds the encrypted payload. The Server recognizes this JSON structure yet **never receives the client's FLE keyring**. If the raw document still has `"paymentReference": "..."`, a write path bypassed encryption; **never treat `@Encrypted` on a class alone as proof of ciphertext storage**.

**Physical schema shift:** Before encryption, SQL++ saw `o.paymentReference` as a string. Afterward, that property is typically **`MISSING`**, while data lives under the physical field `encrypted$paymentReference`. Because the field name contains `$`, quote it with **backtick identifiers** in SQL++, as illustrated on alias `o` in the SQL++ queries below.

### 1.2. Who Can Decrypt?

```mermaid
flowchart LR
    HTTP["Verified user/tenant"]
    API["Spring service + field permissions"]
    MODEL["Order entity with @Encrypted"]
    FLE["FLE-aware converter / CryptoManager"]
    RAW["Couchbase JSON ciphertext"]
    QUERY["Query / Index / Search Service"]
    HTTP --> API --> MODEL --> FLE --> RAW
    RAW --> QUERY
    QUERY -.->|"No client FLE keys"| RAW
    RAW -->|"Read ciphertext"| FLE
    FLE -->|"Typed read decrypts"| MODEL
```

Three independent paths:

1. **Typed KV read:** `repository.findById(id)` or `collection.get(id).contentAs(Order.class)`, when mapping/serialization enables FLE, yields plaintext `Order.paymentReference` in-process.
2. **Raw KV:** `collection.get(id).contentAsObject()` returns the raw JSON envelope; `JsonObject` does not auto-decrypt fields without calling `JsonObjectCrypto`.
3. **SQL++ query:** Query Service runs `WHERE`, `ORDER BY`, GSI scans, projections, and aggregates **over physically stored values**. It never invokes Java `CryptoManager` to turn ciphertext into plaintext.

**Security boundary:** A backend holding decryption keys that forgets tenant or field-permission checks can still leak plaintext via REST responses, logs, or exports. FLE, TLS, RBAC, SQL++ parameter binding, and API authorization guard **separate layers**.

### 1.3. Protection Decisions Must Start from Query Needs

| Field | Usage Need | Initial Design Direction |
| --- | --- | --- |
| `tenantId` | All tenant-scoped queries, ownership joins | Usually kept in controlled plaintext; protected by app authorization/RBAC |
| `status` | `WHERE status`, status stats | Kept plaintext when data classification permits |
| `createdAt` | `ORDER BY`, ranges, retention reporting | Kept plaintext if metadata exposure is acceptable |
| `total` | `SUM`, `AVG`, range filters | Security vs. analytics trade-off; encrypting disables standard SQL++ math |
| `paymentReference` | Displayed after auth, rarely searched | Strong FLE candidate; do not rely on plaintext queries |
| `documentId` | KV lookup, log correlation | Never embed PII in document keys; field FLE does not hide key metadata |

Encrypting `tenantId`, `status`, and `createdAt` without redesigning the API will break search and tenant isolation, not merely "run slower".

## 2. Impact Matrix of FLE on SQL++ and Indexes

| Feature | When Field Is Plaintext | When Field Uses Client-Side FLE | Conclusion |
| --- | --- | --- | --- |
| `WHERE x = $value` | Compares value `x` | `x` may be `MISSING`; ciphertext sits in another field | **Cannot natively compare plaintext** |
| `WHERE x BETWEEN ...` | Numeric/date range | Ciphertext does not preserve original order/ranges | **Unavailable on plaintext** |
| `LIKE`/`LOWER(x)` | Pattern/string matching | Query Service lacks original strings | **Cannot search original strings** |
| `ORDER BY x` | Sorts by `x` | `x` is missing or envelope is an object | **Does not sort by plaintext** |
| `GROUP BY x`/`DISTINCT x` | Groups clear values | Groups ciphertext/objects, not plaintext values | **Meaning changes** |
| `COUNT(*)` | Counts rows | Still counts rows when filtering other fields | **Works within valid scope** |
| `SUM(x)`/`AVG(x)` | Numeric aggregation | Missing/ciphertext is not a number | **No original numeric math** |
| `JOIN ON a.x = b.x` | Joins on `x` | Two ciphertexts do not produce reliable equality | **Must switch join keys** |
| `USE KEYS $id` | Fetches doc by key | Still locates the document | **Yes**, client decrypts after authorization |
| GSI on `x` | Indexes clear values | Index on `x` skips if `MISSING` | **Does not create a plaintext index** |
| GSI on `encrypted$x` | Indexes encrypted JSON envelope/metadata | Does not become plaintext-searchable | **Only for approved ciphertext/metadata use cases** |
| Search/FTS | Text analyzers see plaintext | Sees only unencrypted fields or ciphertext envelopes | **No full-text over plaintext** |
| Analytics/Eventing | Processes raw stored values | Sees ciphertext unless a separate client decrypter exists | **Does not auto-decrypt** |

**Distinguish two concepts:** "can be indexed" is a physical capability, whereas "an index finds matching business values" is a semantic requirement. Creating a GSI on `encrypted$paymentReference` will not make `WHERE o.paymentReference = $reference` work.

### 2.1. Example: Syntactically Valid `WHERE`, Semantically Wrong

```sql
SELECT META(o).id AS id
FROM `training`.`commerce`.`orders` AS o
WHERE o.paymentReference = $reference;
```

In a collection holding only `encrypted$paymentReference`, `o.paymentReference` evaluates to **`MISSING`**. Empty results do not mean parameter binding failed—they reflect a **changed physical schema**. Never add a parallel plaintext `paymentReference` field to "fix the query" without a threat review: that is a data leak.

### 2.2. Example: `ORDER BY` Ciphertext Is Not Business Sorting

```sql
-- Does NOT meaningfully sort by decrypted paymentReference.
SELECT META(o).id AS id,
       o.status
FROM `training`.`commerce`.`orders` AS o
ORDER BY o.paymentReference ASC;
```

When `paymentReference` no longer exists physically, every row evaluates to `MISSING` and order is indeterminate. Sorting on the ciphertext envelope orders by JSON structure/encrypted bytes, **not** alphabetical plaintext. With randomized encryption, encrypting the same plaintext twice produces different ciphertexts.

### 2.3. Warning on `GROUP BY` / `COUNT(DISTINCT ...)`

`COUNT(DISTINCT o.paymentReference)` does not reflect distinct reference counts once FLE removes the plaintext field. Counting ciphertext/envelopes is equally misleading: **ciphertext is not a stable business identifier**. Never use `DISTINCT encrypted...` to infer plaintext equality or detect duplicates.

Source: [Java SDK — Field Level Encryption Concepts](https://docs.couchbase.com/java-sdk/current/concept-docs/encryption.html), [SQL++ ORDER BY](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/orderby.html).

## 3. Why Doesn't GSI Automatically "Decrypt to Index"?

Couchbase Server's Global Secondary Indexes store **index keys computed from SQL++ expressions over JSON stored at the Server**. Because the Index Service holds no Java FLE keyring:

- An index on `paymentReference` sees no clear string once replaced by `encrypted$paymentReference`.
- An index on `encrypted$paymentReference` handles a JSON object, not a B-tree ordered by plaintext.
- An index on `encrypted$paymentReference.kid` (when valid and approved) reflects **key ID metadata**, not business values.
- Misdesigned indexes can **leak metadata or copies of plaintext fields**, especially in covering indexes and Query Service projections.

### 3.1. Indexes Before Enabling FLE

Suppose the system previously used:

```sql
-- PRE-FLE state: do not keep relying on this index.
CREATE INDEX idx_orders_legacy_payment_reference
ON `training`.`commerce`.`orders`(paymentReference);
```

After migrating to ciphertext, queries comparing `paymentReference` will not be rescued by that index. An **existing index definition** does not mean indexed entries match the new schema; audit unmigrated plaintext documents, leftover index data, replicas, and backups per policy.

### 3.2. Does Indexing the Envelope Help Plaintext Queries?

```sql
-- Structural illustration only; NOT recommended as a default index.
CREATE INDEX idx_orders_encryption_keyid
ON `training`.`commerce`.`orders`
    (`encrypted$paymentReference`.`kid`);
```

This index can help **key-version governance reports** in approved admin workflows, yet cannot answer `paymentReference = "LAB-..."`. Exposing `kid` can also leak key-version distribution across tenants; indexing it requires a privacy/security review and dedicated reporting roles.

**Never index `ciphertext` to look up a client-supplied raw secret.** First, clients don't hold the ciphertext; second, randomized authenticated encryption will not match bytes if you re-encrypt the plaintext. Even with deterministic primitives, equality/frequency leakage must be evaluated separately.

### 3.3. Query Planner vs. Misdiagnosed Layer Errors

| Symptom | Signal | Diagnosis |
| --- | --- | --- |
| Query returns 0 rows fast | Plaintext field is now `MISSING` | **Schema/query contract**, not a missing index |
| `WHERE status = ...` reports no index | Missing matching GSI or sequential scan disallowed | **Provisioning/index**, not FLE on `paymentReference` |
| Query returns 403 | User lacks Query Select on collection | **RBAC**, not `CryptoManager` |
| Typed `findById` fails decryption | Wrong key/algorithm or corrupt ciphertext | **FLE keyring/serializer** |
| SQL++ `rowsAsObject()` shows envelope | Query Service returns raw JSON | **Expected behavior**; decrypt typed downstream if permitted |
| Fresh query misses rows right after KV save | Index has not caught up with mutation | **Scan consistency**, not an FLE failure |

Never "fix" an encrypted field by granting Query Manage Index/Administrator to runtime, or disabling `@Encrypted` just to make a query return rows. Redesign the lookup pattern.

Source: [Couchbase Server — CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html), [Java SDK — Querying with SQL++](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html).

## 4. Designing Indexes for Fields Still Allowed to Be Queried

For the core endpoint need:

```text
GET /orders?status=PAID&sort=createdAt&direction=DESC&size=20
```

we can keep **`tenantId`**, **`status`**, and **`createdAt`** in risk-assessed plaintext while encrypting `paymentReference`. Example GSI:

```sql
-- Only a provisioning/migration identity with Index DDL rights may run this.
CREATE INDEX idx_orders_tenant_status_created_desc
ON `training`.`commerce`.`orders`
    (tenantId, status, createdAt DESC);
```

Query:

```sql
SELECT META(o).id AS documentId,
       o.status, o.createdAt, o.total
FROM `training`.`commerce`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.status = $status
ORDER BY o.createdAt DESC, META(o).id ASC
LIMIT $limit;
```

`$tenantId` must come from **server-verified authentication/membership context**, never raw headers or client requests. `$status` is validated and bound. `$limit` is a bounded JSON number. `META(o).id ASC` provides a deterministic tie-breaker when rows share `createdAt`; it can affect index-order elimination, so inspect `EXPLAIN` and real latency.

### 4.1. Verifying Indexes with `EXPLAIN`

```sql
EXPLAIN
SELECT META(o).id AS documentId,
       o.status, o.createdAt
FROM `training`.`commerce`.`orders` AS o
WHERE o.tenantId = "tenant-a"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC, META(o).id ASC
LIMIT 20;
```

**This check does not replace runtime parameter binding.** `EXPLAIN` uses fixed test literals to inspect the plan. Check the chosen index, scan/fetch/sort operators, and estimated/actual metrics per Server version. Never assume an index with `createdAt DESC` eliminates all sorting once `ORDER BY` adds `META(o).id` or projections require `Fetch`.

### 4.2. Covering Indexes and Data Leakage

A covering index serves queries solely from index entries without fetching documents **when** projections and filters align; adding columns to cover queries **is not free**. If a team adds plaintext `paymentReference` into a covering index pre-FLE and neglects cleanup, sensitive data lingers in index storage and backups, widening blast radius.

Rule: **index only attributes approved to live outside the encryption boundary.** Never create plaintext "shadow fields" like `paymentReferenceSearchable` just to speed up queries while bypassing security review.

### 4.3. Partial Indexes and Strategic Limits

SQL++ supports **partial indexes** via `WHERE` inside `CREATE INDEX`. They help static business predicates yet never enforce tenant authorization or decrypt FLE. Example for active orders only:

```sql
CREATE INDEX idx_orders_active_tenant_created
ON `training`.`commerce`.`orders`
    (tenantId, createdAt DESC)
WHERE status = "PAID";
```

The optimizer uses a partial index only when query predicates prove eligibility for your version/plan; run `EXPLAIN` against real production query shapes (including parameterized statuses). Never assume a partial index applies across all statuses. All DDL belongs to **migration/provisioning**; runtime `orders-api` holds only Query Select.

### 4.4. Secondary Index Consistency Is Independent of FLE

Right after KV insert/replace, a GSI may lag under default scan consistency. In a test needing newly written rows:

```java
import com.couchbase.client.java.query.QueryScanConsistency;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.json.JsonObject;

var result = cluster.query(
    "SELECT META(o).id AS id FROM " +
    "`training`.`commerce`.`orders` AS o " +
    "WHERE o.tenantId = $tenantId AND o.status = $status LIMIT 20",
    QueryOptions.queryOptions()
        .parameters(JsonObject.create()
            .put("tenantId", "tenant-a")
            .put("status", "PAID"))
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
        .readonly(true));
```

`REQUEST_PLUS` adds latency waiting for indexes to catch up. Use it selectively per business semantics rather than globally without benchmarks. It **does not make the Server decrypt encrypted fields**.

## 5. Spring Data Repositories, Derived Queries, and `@Query`

### 5.1. Which Repository Methods Still Make Sense?

```java
package com.example.orders;

import java.util.List;
import java.util.Optional;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.repository.query.Param;

public interface OrderRepository
        extends CouchbaseRepository<Order, String> {

    // Query on approved plaintext fields; still requires tenant authorization.
    List<Order> findByTenantIdAndStatus(
        String tenantId, String status);

    // Spring Data may parse the method name,
    // yet NEVER assume it rewrites into ciphertext search.
    List<Order> findByPaymentReference(String paymentReference);

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
           "AND tenantId = $tenantId AND status = $status")
    List<Order> findPaidOrdersForTenant(
        @Param("tenantId") String verifiedTenantId,
        @Param("status") String status);
}
```

**Notes:**

- `findByTenantIdAndStatus` works **when** those fields stay plaintext. Still pass a server-verified `verifiedTenantId`; Spring Data does not enforce business tenant authorization.
- `findByPaymentReference` is shown **to warn against an anti-pattern**: expecting SQL++ to search plaintext when the physical field is encrypted. Never assume Spring Data turns the input into matching ciphertext or a blind index. **Do not expose such a method in production endpoints** without a dedicated, tested, documented search mechanism.
- `@Query` with `$tenantId` and `$status` binds values cleanly; `#{#n1ql.selectEntity}`/`#{#n1ql.filter}` come from Spring Data mapping. Type metadata (`_class`) filters can affect results on manually seeded data; never confuse an empty type-filtered query with an encryption bug.

Inherited `findById(id)` uses KV and deserializes `@Encrypted` cleanly when configured. However, it **does not verify the tenant owner**: route through `getOwnedOrder(verifiedTenant, id)` before returning sensitive fields.

### 5.2. Can `@Query` Decrypt at Query Time?

Not through standard mechanisms. Query Service executes inside Couchbase, whereas FLE `CryptoManager`/keyrings live in the Spring Boot process. SQL++ functions like `LOWER`, `SUBSTR`, `META`, or `TOSTRING` **cannot access FLE keys**. Writing:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
       "AND paymentReference = $reference")
List<Order> searchByReference(
    @Param("reference") String reference);
```

produces a syntactically valid query that **does not search encrypted plaintext**. Never push encryption keys into custom server-side SQL++ functions just to enable search without an approved threat model—doing so completely alters the FLE security boundary.

### 5.3. Spring Data `Sort` / `Pageable`

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

// sortKey is allowlisted in the service, never raw from HTTP.
var pageable = PageRequest.of(
    0, 20, Sort.by(Sort.Direction.DESC, "createdAt"));

// repository.findByTenantIdAndStatus(...) can declare a Pageable
// overload per the Spring Data Repository API.
```

**Never** pass `Sort.by("paymentReference")` expecting plaintext order post-FLE. Spring Data `Sort` alters query structure and will sort on a missing property. Sort allowlists must match the **physical schema** and approved sensitivity tiers, not merely Java field names.

Similarly, `Page<Order>` runs an extra **COUNT query**; both list and count queries must apply identical tenant/status filters. When total counts are unnecessary, `Slice` or keyset pagination reduces load. Never decrypt millions of documents in Java just to sort and slice 20 rows.

### 5.4. Projections May Return Undecrypted Envelopes

With `@Query`/custom queries:

```sql
SELECT META(o).id AS id,
       o.status,
       o.`encrypted$paymentReference` AS paymentEnvelope
FROM `training`.`commerce`.`orders` AS o
WHERE o.tenantId = $tenantId
LIMIT 20;
```

**Note:** Identifiers containing `$` must be backtick-quoted in SQL++. This returns a **JSON envelope object**, not plaintext. Java SDK `rowsAsObject()` knows nothing about the `Order` entity unless mapped explicitly. A projection DTO lacking the expected encrypted field, `_class`, or converter metadata can yield null fields or conversion errors.

**Recommended pattern:** Query **IDs and approved plaintext fields** first, then KV GET those IDs through an **FLE-aware mapper** to decrypt only authorized documents—or let Spring Data materialize full entities via a tested query mapping rather than assuming arbitrary projections auto-decrypt.

### 5.5. `CouchbaseTemplate` and Custom Conversions

Spring Data `CouchbaseTemplate` supports fluent queries and typed mapping. Test `findByQuery(Order.class)`, `findById`, projections, and custom `ReadingConverter`/`WritingConverter` paths individually. Custom converters can bypass `@Encrypted` or double-encrypt if mixed carelessly with FLE. On SQL++ reads, `WHERE`/`ORDER BY` still run **on the Server before mappers decrypt**, so converters act **post-query** and never turn indexes into plaintext indexes.

**Avoid global `Converter<String, String>` to decrypt all strings**: it breaks `tenantId`, `status`, queries, and indexes. Prefer official FLE integration, or security-reviewed domain-type converters tested across all paths.

Source: [Spring Data Couchbase — Field Level Encryption](https://docs.spring.io/spring-data/couchbase/reference/couchbase/fieldlevelencryption.html), [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html), [Spring Data Couchbase — Template](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html).

## 6. Three Search Strategies After Encrypting a Field

There is no "one magic `CREATE INDEX`" for encrypted fields. Revisit **query requirements and acceptable information leakage**.

**Choosing by business need:**

| Strategy | When to Use | Pros | Trade-offs |
| --- | --- | --- | --- |
| **A. Do not search by the encrypted field** | Field is only displayed when ID is known | Strongest confidentiality; simple | API drops lookup/range/LIKE on that field |
| **B. Query allowed fields → bounded decrypt → exact client filter** | Other filters are selective enough; small candidate sets | No extra linkable index tokens | Client KV/KMS/CPU cost; hard paging and COUNT |
| **C. Dedicated blind index / lookup token** | **Equality** lookup mandatory and security-reviewed | GSI finds token candidates fast | Leaks equality/frequency; adds key/rotation/schema complexity |

### 6.1. Strategy A: Adjust the API Contract

Example endpoints:

```text
GET /orders/{orderId}
GET /orders?status=PAID&sort=createdAt
```

The backend filters by tenant/status and returns list DTOs omitting `paymentReference`. For details, it takes `orderId`, verifies tenant/ownership and field permissions, and runs a **typed KV read/decrypt**. This is usually the lowest-risk design for sensitive fields that do not need search.

### 6.2. Strategy B: Filter on Allowed Fields, Then Decrypt

Suppose an API searches for a reference within **a small batch of same-day orders**:

```mermaid
flowchart TD
    AUTH["Resolve verifiedTenantId + authorize field"]
    QUERY["SQL++ WHERE tenantId/status/date; LIMIT <= 100"]
    IDS["Get candidate IDs from GSI"]
    GET["Typed KV GET + @Encrypted decrypt"]
    CMP["Compare reference in server process"]
    RESP["Return authorized DTO"]
    FAIL["Reject because candidate set exceeds cap"]
    AUTH --> QUERY --> IDS
    IDS -->|"Within cap"| GET --> CMP --> RESP
    IDS -->|"Too large / unselective query"| FAIL
```

**Correctness trade-offs to accept:**

- If fetching `LIMIT 100` and filtering those 100 rows, **never** claim "not found across the entire collection" when more than 100 candidates exist. Define search scope clearly and ask callers to narrow filters when capped.
- Never decrypt millions of rows in Java just to run `Collections.sort`; pagination and `COUNT` will mislead if only a subset is scanned.
- Plaintext temporarily lives in app memory; never log streams, bodies, or unchecked DTOs.
- Provision indexes for the pre-decrypt filters, plus rate limits and timeouts on KMS/keyrings.

### 6.3. Strategy C: Blind Index When Equality Is Truly Required

A **blind index** is an auxiliary field storing an **application-computed token** under a dedicated crypto policy, e.g., `paymentReferenceLookupV2`. Query Service compares **tokens**, never plaintext `paymentReference`. However, deterministic tokens reveal **when two documents share the same value** and expose frequency distributions; on small domains, attackers with side knowledge can infer values.

**Never treat this as a built-in Couchbase `@Encrypted` feature.** Designing a blind index requires:

1. Security approval documenting data risks and restricting queries to equality (no ranges/LIKE).
2. A **separate** lookup token key—never reuse the FLE encryption key.
3. Exact canonicalization aligned with business semantics, domain separation, and tenant scoping.
4. Versioned schemas/indexes, multi-key rotation, and backfill plans.
5. Decrypting and verifying final results before returning responses, guarding against mapping bugs or token drift.
6. Per-tenant/field authorization; never expose an arbitrary HMAC token oracle to callers.

Techniques like **searchable encryption**, **order-preserving encryption**, or **homomorphic encryption** are not included in `@Encrypted`; never implement them from snippets without cryptography expertise and formal threat review.

## 7. Designing a Controlled Blind Index / HMAC Token

### 7.1. Illustrative Schema

```json
{
  "tenantId": "tenant-a",
  "status": "PAID",
  "encrypted$paymentReference": {
    "alg": "AEAD_AES_256_CBC_HMAC_SHA512",
    "kid": "order-pii-key-v2",
    "ciphertext": "<base64-ciphertext>"
  },
  "paymentReferenceLookupV2": "<hmac-sha256-hex-token>"
}
```

Two independent keys:

- **FLE key** (`kid=order-pii-key-v2`) to encrypt/decrypt the field.
- **Lookup HMAC key** (e.g. out-of-schema ID `order-ref-lookup-key-v2`) strictly to compute tokens; never store key bytes in documents.

When tokens are scoped per tenant, canonicalization must specify case, whitespace, Unicode, and punctuation rules. **Never blindly lowercase** codes where case is significant. If normalization changes later, legacy tokens require migration.

### 7.2. Java HMAC-SHA256 Example with Secret-Provider Key

```java
package com.example.orders.security;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.HexFormat;

/**
 * Illustrates computing an equality-lookup token, NOT a Couchbase FLE API.
 * Caller already verified tenantId; lookupKey comes from an approved secret store.
 */
public final class ReferenceLookupToken {
    private static final String DOMAIN = "orders.paymentReference.lookup.v2";
    private ReferenceLookupToken() {}

    public static String compute(
            byte[] lookupKey, String verifiedTenantId, String reference) {
        if (lookupKey == null || lookupKey.length < 32
                || verifiedTenantId == null || verifiedTenantId.isBlank()
                || reference == null || reference.isBlank()) {
            throw new IllegalArgumentException("Invalid lookup request");
        }
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(lookupKey, "HmacSHA256"));

            // Canonicalization is defined by business policy:
            // this example preserves case and whitespace of reference.
            // Length-prefix tenant and reference to avoid ambiguity.
            String message = DOMAIN + ":"
                + verifiedTenantId.length() + ":" + verifiedTenantId
                + ":" + reference.length() + ":" + reference;
            byte[] token = mac.doFinal(
                message.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(token);
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException("Lookup token unavailable", ex);
        }
    }
}
```

**Review points:** `lookupKey` must be a high-entropy secret from KMS/Secret Manager, **never** derived from `paymentReference` or DB passwords. Tokens appear in GSIs, query logs, and backups; never expose them to clients or treat them as auth tokens. Allowing callers to compute tokens for arbitrary plaintext and chosen tenants turns the endpoint into an **oracle** for probing sensitive values.

**Illustrative scope:** Compute tokens inside the authorized writing process after verifying the tenant. This is a **custom design**, not built into the Couchbase SDK. Require security review on canonicalization, cryptography, key storage, versioning, and leakage. Never use it directly on low-cardinality fields (booleans/statuses) without evaluating frequency leakage.

### 7.3. Indexing and Querying the Token, Not Plaintext

```sql
-- Only the migration identity creates indexes.
CREATE INDEX idx_orders_tenant_paymentref_lookup_v2
ON `training`.`commerce`.`orders`
    (tenantId, paymentReferenceLookupV2);
```

Runtime SQL++:

```sql
SELECT META(o).id AS documentId
FROM `training`.`commerce`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.paymentReferenceLookupV2 = $lookupToken
LIMIT $limit;
```

`$tenantId` is verified by the backend; `$lookupToken` is computed **by the backend** using the approved HMAC key; `$limit` is capped and bound as a number. **Never** accept raw tokens straight from clients or let callers pick query keyspaces.

After retrieving candidate IDs, the service must:

1. Typed KV GET candidates from the exact collection.
2. Verify tenant/ownership on every document.
3. Decrypt `paymentReference` via the FLE-aware mapper.
4. Compare plaintext against the reference per canonicalization rules.
5. Return only authorized DTOs; handle missing/tampered ciphertext without leaking details.

Tokens can collide in frequency/distribution, and index results can lag under GSI. `REQUEST_PLUS` addresses index consistency when required, **never** replacing ownership or cryptographic checks.

### 7.4. Dual-Token Strategy When Rotating Lookup Keys

Rotating **FLE encryption keys** (`kid=v1→v2`) and rotating **HMAC lookup keys** are **two separate lifecycles**. Changing the HMAC key breaks lookups against old tokens. One transition strategy:

| Phase | DB Lookup Fields | App Query | Conditions |
| --- | --- | --- | --- |
| L0 | `paymentReferenceLookupV1` | `v1` only | Inventory, prepare `v2` |
| L1 | `v1 + v2` via dual-write | Bounded `v1 OR v2` with plan review | Readers/writers synchronized |
| L2 | Backfill `v2` for legacy | Prefer `v2`, bounded fallback to `v1` | CAS/TTL, rate limits |
| L3 | `v2` only | `v2` only | Zero records still needing `v1` |
| L4 | Drop `v1` field/index per policy | `v2` only | DDL/backup cleanup, audit |

Avoid sprawling `OR` predicates that defeat indexes or trigger unbounded fan-out queries. Measure `EXPLAIN`/latency for transitional queries while keeping the tenant predicate intact. **Never delete the old lookup key** until migration completes; it is a **different** key from the FLE decryption key.

### 7.5. Severe Limitations of Blind Indexes

Stable HMAC tokens **intentionally** reveal equality; while hiding raw plaintext, they expose matching clusters, occurrence counts, change histories, and cross-record links. On low-entropy values, attackers can infer values from distributions or token computation oracles. **Tokens do not support ranges, prefixes, substrings, fuzzy search, or numeric ordering.** If requirements call for `ORDER BY paymentReference` or `BETWEEN` on references, equality blind indexes **will not solve them**.

Obtain independent threat-model sign-off and authorized penetration testing before adopting this pattern; never roll homegrown "searchable encryption" straight into production.

## 8. Search Service, Full-Text Search, and Vector Search

### 8.1. Analyzers Hold No FLE Decryption Keys

Couchbase **Search Service** builds search indexes from JSON ingested from buckets/scopes/collections. When a field exists only as `encrypted$paymentReference`, text analyzers **never** receive plaintext `paymentReference` to tokenize, stem, n-gram, or fuzzy-match. Full-text searches for real strings **cannot** work because encryption occurred before Server saw the document.

Enabling dynamic Search mapping across the whole collection can cause envelope internals like `alg`/`kid`/`ciphertext` to be indexed or stored depending on mapping settings. That bloats indexes, leaks metadata, and pushes ciphertext onto an unnecessary search surface—**without** enabling meaningful plaintext search.

### 8.2. Index Mappings Should Start from a Field Allowlist

For example, an order Search index needs only:

- `status`: keyword/status filter.
- `createdAt`: datetime/sort if needed by use case.
- `tenantId`: mandatory tenant filter paired with API authorization.
- A **non-sensitive** descriptive field reviewed by content/security, e.g., `publicDescription` if one genuinely exists.

**Never** let a Search index dynamically ingest every document field when schemas hold FLE envelopes. Prefer **static field mappings** and disable dynamic indexing on sensitive regions; review `dynamic`, `index`, `store`, `include_in_all`, and `docvalues` for your Couchbase version. Setting `store=false` **does not replace** authorization; the field still resides in Couchbase source docs and backups.

### 8.3. Search and Vector Are Distinct Data Surfaces

If an app computes **embeddings** from confidential text and stores **plaintext vectors** for Vector Search, vectors can leak information or semantic relationships from the original text. Encrypting `paymentReference` **does not protect embeddings** derived from it. That creates a separate data flow requiring risk review, API authorization, retention rules, and evaluation—never assume "encrypted at DB input means all derived data is safe."

Search, Vector, and Analytics pipelines create **copies of data** outside the source collection. When enabling FLE or migrating, inventory legacy search indexes, stored fields, embeddings, and backups—not just current raw KV JSON.

Source: [Couchbase Search Index JSON Properties](https://docs.couchbase.com/server/current/search/search-index-params.html), [Couchbase Java SDK — Field Level Encryption](https://docs.couchbase.com/java-sdk/current/concept-docs/encryption.html).

## 9. Analytics, Eventing, Caches, and Derived Data

### 9.1. Analytics Does Not Recover Encrypted Numbers

When Analytics Service or BI tools read FLE documents, physical fields are ciphertext envelopes. `SUM(o.total)` works **if `total` stays approved plaintext**; if `total` is also encrypted, Analytics has no clear number to sum normally.

**Three business options:**

1. Keep `total` in controlled plaintext if classification permits and analytics require it.
2. Build **materialized aggregates** from an authorized decrypting pipeline, persisting only approved aggregates protected against small-group re-identification.
3. Omit the aggregate if privacy rules forbid it.

Never expect creating an Analytics index/dataset to let SQL++ Analytics call Java `CryptoManager`. FLE keyrings live inside the client trust boundary; sharing keys with another pipeline requires its own security design.

### 9.2. Eventing and SQL++ Mutations

Eventing Functions react to data mutations, yet FLE document payloads arrive as **encrypted JSON**. Never treat triggers as built-in decrypters. If Eventing runs SQL++ `UPDATE` writing a plaintext field matching the protected field's name, it creates an **FLE bypass**.

**Watch caches and message brokers too:** a service reading a decrypted entity and publishing `Order` as plaintext JSON to Kafka/Redis/HTTP accidentally creates plaintext copies. Use **minimal domain events**, redacted/authorized DTOs, tenant namespaces, and downstream encryption where required—never dump decrypted entities wholesale into outboxes.

### 9.3. Backups/Restores and Legacy Indexes

When converting a field from plaintext to FLE, audit:

- Existing indexes on the legacy plaintext field and how index scans/cleanup reflect changes.
- Stored search fields, Analytics datasets, and exports written pre-encryption.
- Cache TTLs or logs/CDC streams holding old values that do not vanish when source docs change schema.
- Pre-migration backups/snapshots still containing plaintext under retention rules.
- Restoring FLE data requires matching keyrings/`kid`; losing keys makes restored records unrecoverable.

Only after inventorying and addressing these secondary copies is the sensitive scope truly protected.

## 10. `JOIN`, `GROUP BY`, `ORDER BY`, and Sensitive Statistics

### 10.1. `JOIN`s Should Not Depend on Ciphertext

Relationships between orders and payments can use controlled `orderId` and `tenantId`:

```sql
SELECT META(o).id AS orderId, o.status, p.paymentState
FROM `training`.`commerce`.`orders` AS o
JOIN `training`.`commerce`.`payments` AS p
  ON p.orderId = META(o).id
 AND p.tenantId = o.tenantId
WHERE o.tenantId = $tenantId
LIMIT $limit;
```

Here `paymentReference` stays encrypted while the `JOIN` never needs its plaintext. **Enforce tenant predicates on both sides of the JOIN** in case data cross-links or IDs aren't globally unique. Grant Query Select on the **actual collections used**, never Administrator just to make a JOIN run.

If business rules must link by a sensitive value, consider a random PII-free **surrogate ID** or a threat-reviewed link token. Never `JOIN` on raw ciphertext; encryption randomness and key rotations break equality.

### 10.2. `GROUP BY` and "Anonymous" Aggregates Are Not Automatically Safe

Even using only plaintext `status`, this query:

```sql
SELECT o.tenantId, o.status, COUNT(*) AS totalOrders
FROM `training`.`commerce`.`orders` AS o
GROUP BY o.tenantId, o.status;
```

leaks **other tenants' order counts** if exposed without authorization. FLE on `paymentReference` **does not protect aggregate metadata**. In a tenant-scoped API:

```sql
SELECT o.status, COUNT(*) AS totalOrders
FROM `training`.`commerce`.`orders` AS o
WHERE o.tenantId = $tenantId
GROUP BY o.status;
```

`$tenantId` must come from server-side authorization. Small groups can still pose re-identification risks; enforce minimum group sizes or redaction per data policy. **Never assume `COUNT`/`AVG` over other fields is harmless just because one PII field is encrypted.**

### 10.3. Client-Side Sorting of Decrypted Data: Honest Bounds

If an app needs sorting by plaintext reference, fetching `LIMIT 20` from SQL++ and decrypting/sorting those 20 rows **does not produce the global top 20**. Mathematically, global top-K requires evaluating the entire candidate set, which is costly and loads lots of plaintext into memory.

Better options:

- Drop this sort from the public API and sort only on approved plaintext fields.
- Bound a small candidate set with an explicit contract that sorting applies within that subset, not the entire corpus.
- Use a classified, security-reviewed **derived sort key**, accepting its leakage trade-offs.

**Never** build homegrown order-preserving encryption to satisfy sort requests: it leaks value order/distributions and is not part of standard FLE.

### 10.4. `LIMIT`/`OFFSET` and `COUNT` with Post-Decrypt Filtering

If SQL++ returns 50 rows and the client decrypts, filters by `paymentReference`, and keeps 3, you cannot claim **3 total matches exist across the database**. Server `COUNT(*)` knows nothing about client-side plaintext filters. Subsequent pages `page=1/2` will also overlap or skip items after filtering.

Choose one explicit contract: **bounded candidate search** that returns "filter too broad" when capped, or an **approved equality index token** filtering before pagination. Avoid APIs claiming "full search" while silently scanning only the first slice of an index.

## 11. CAS, TTL, Transactions, and Reactive Operations

### 11.1. CAS: Preventing Lost Updates During Migration

`@Encrypted` does not stop lost updates. While a migration reads a `v1` doc, decrypts, and re-encrypts as `v2`, another request can update `status` or fields concurrently. Backfills should use `CAS` or Spring Data `@Version` optimistic locking:

```java
// PSEUDOCODE: "encryptWithApprovedWriter" must use the exact FLE serializer.
var fetched = collection.get(documentId);
var updated = encryptWithApprovedWriter(fetched.contentAsObject());
collection.replace(
    documentId, updated,
    com.couchbase.client.java.kv.ReplaceOptions.replaceOptions()
        .cas(fetched.cas())
        .preserveExpiry(true));
```

**Do not copy as runnable code:** the helper is architectural shorthand; reading raw `JsonObject` and calling `replace` without re-encrypting properly corrupts schema expectations. On CAS mismatch, re-read, re-check tenant and field/key versions, and retry boundedly. Never `upsert` a stale snapshot over newer writes.

### 11.2. TTL Can Change on Re-Writes

TTL/expiry is document metadata outside encrypted fields. A `save`/`replace`/`upsert` during migration can reset expiry depending on APIs/options; accidentally resetting TTL to infinite violates retention policies. Test **preserve expiry** behavior on your exact Server/SDK versions, especially on nearly expired documents. CAS and TTL protect properties **orthogonal** to encryption.

### 11.3. Transactions and Query Mode

A transaction provides atomicity/rollback per Couchbase semantics, **yet never turns SQL++ DML into an FLE-aware writer**. If a transaction runs:

```sql
-- DO NOT USE on protected fields: Query Service lacks the client keyring.
UPDATE `training`.`commerce`.`orders` AS o
SET o.paymentReference = $plaintext
WHERE META(o).id = $id;
```

it risks writing a plaintext field alongside ciphertext. Transactions running SQL++ can switch to **query mode**, requiring Query Update/Select roles and permissions on the transaction metadata/ATR collection beyond KV Data roles. Verify tenant/ownership, read/write paths, and encryption across every document in the transaction—not just the first one.

### 11.4. Reactive Queries Do Not Decrypt on the Server

`ReactiveCouchbaseRepository`, `ReactiveCouchbaseTemplate`, and the Java SDK reactive API change the programming model, **not** SQL++ semantics: the database still holds only ciphertext. Verify FLE-aware typed deserialization in tests, watch latency from key/secret access, avoid blocking KMS I/O on event loops, and enforce concurrency limits and timeouts.

In Reactor, **never use `ThreadLocal` casually** for tenant/key aliases because schedulers switch threads. Pass `VerifiedTenantContext` explicitly or use `Reactor Context` with proper security wiring. Publishers subscribed after HTTP contexts change must retain the right tenant and credentials.

### 11.5. RBAC and Access Control

Runtime accounts need only KV read/write or Query Select/Update as required; **never Query Manage Index** just to use pre-provisioned indexes. FLE never stops a backend holding keys from decrypting another tenant's data if ownership checks are missing. **Document IDs are not proof of ownership:** every `findById`, `deleteById`, query, and export must verify tenant and field-level permissions.

Source: [Java SDK — Concurrent Mutations](https://docs.couchbase.com/java-sdk/current/howtos/concurrent-document-mutations.html), [Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html), [Spring Data — FLE Integration](https://docs.spring.io/spring-data/couchbase/reference/couchbase/fieldlevelencryption.html).

## 12. Migrating When a Field Starts Being Encrypted

**Adding an annotation does not migrate schemas or indexes.** If a collection already holds a million documents with plaintext `paymentReference`, new deployments create mixed states:

- Old docs: plaintext `paymentReference`.
- New docs: `encrypted$paymentReference` envelope.
- Broken docs: **both fields** coexisting due to sub-document or raw writers.
- Docs encrypted under `v1` while a reader only holds `v2`.
- Legacy GSIs on the plaintext field, Search indexes with stored fields, and raw backups.

### 12.1. Phased Rollout Plan

```mermaid
flowchart TD
    INVENTORY["1. Inventory plaintext fields/indexes/exports"]
    DECIDE["2. Agree on new query API and schema"]
    PREPARE["3. Provision keys, FLE writers, replacement indexes"]
    DUAL["4. Staged readers / migration mode if needed"]
    BACKFILL["5. Backfill: decrypt/transform/write with CAS + expiry"]
    TEST["6. Raw scan + query plan + cross-tenant tests"]
    CUT["7. Cut read/search endpoints to new contract"]
    CLEAN["8. Retire plaintext indexes/search/export copies per policy"]
    INVENTORY --> DECIDE --> PREPARE --> DUAL --> BACKFILL --> TEST --> CUT --> CLEAN
```

| Gate | Must Prove | NO-GO Signal |
| --- | --- | --- |
| Inventory | Know every field/collection/backup/index holding plaintext | Only checked entity annotations |
| Schema/query | API no longer depends on `WHERE paymentReference` | Legacy query still returns old rows by accident |
| Writer rollout | Every KV/Template/SDK/Subdoc/SQL++ path protected | A batch job still writes plaintext |
| Backfill | Every doc has valid encrypted envelope and zero plaintext | Renamed fields via SQL++ instead of encrypting |
| Indexes | New GSIs on `tenant/status/createdAt` or tokens are online | DDL unfinished; app granted Admin to bypass errors |
| Integrity | Typed decrypt works; CAS/TTL preserved per policy | Silent nulls on decryption failures |
| Cutover | Counts, paging, and exports follow the new contract | Searches a subset yet claims "not found" across full DB |
| Cleanup | Old indexes/Search/Analytics/backups have retention plans | Plaintext lingers in snapshots/indexes assumed deleted |

### 12.2. `FROM_UNENCRYPTED`: Strictly for the Plaintext Transition Phase

Spring Data / Java SDK support:

```java
import com.couchbase.client.java.encryption.annotation.Encrypted;

// Use only during a time-bounded migration phase.
@Encrypted(migration = Encrypted.Migration.FROM_UNENCRYPTED)
private String paymentReference;
```

This reads both old plaintext and new ciphertext, encrypting on writes through an **FLE-aware mapper**. Because it accepts unauthenticated plaintext, **never leave it on permanently**. Once zero plaintext docs remain and all writers are upgraded, revert to strict `@Encrypted` and add negative tests rejecting legacy plaintext.

**Do not confuse with key rotation:** when ciphertext holds `kid=v1`, readers need `v1`; `FROM_UNENCRYPTED` cannot substitute for missing keys. For legacy SDK 2 prefixes/algorithms, follow SDK 2 compatibility migration docs rather than renaming JSON keys manually.

### 12.3. Mixed-Data Pitfalls in Queries

During transition, `WHERE o.paymentReference = $reference` may return **old plaintext documents** while skipping new FLE documents. That is deceptive: returning a few hits fools teams into thinking the query works.

A safer approach is **locking down the plaintext search contract before enabling FLE writers**, or switching endpoints atomically to ID-based lookups, bounded search, or approved tokens via canary rollout. Never keep an incomplete search path active silently.

### 12.4. Why Reindexing Is Not Re-Encrypting

Rebuilding a GSI (creating a new index and waiting for online status) recomputes index keys from **currently stored JSON**—it never runs Java `CryptoManager` over documents. Thus reindexing **never** turns plaintext into ciphertext or vice versa.

Re-encryption must run inside a client holding FLE keys and a valid write path; reindexing must be provisioned with Index DDL privileges matching the new schema. Both have separate dependencies and acceptance gates. Once `paymentReference` moves to `encrypted$paymentReference`, drop legacy indexes after verifying zero queries still use them and retention/security rules allow.

### 12.5. Key Rotation and Token Indexes

- **FLE key `v1 → v2`:** Raw envelope `kid` changes; indexes on `tenant`/`status` normally **need no change** if plaintext fields stay identical. Envelope `kid` indexes (if any) reflect new versions after writes.
- **Lookup HMAC key `v1 → v2`:** Tokens change; build new fields/indexes or dual-write per plan, roll out dual queries, and backfill tokens.
- **Business canonicalization changes:** Changing case/Unicode rules requires token reindexing even with the same key.
- **Tenant collection moves:** Update keyspace resolvers, roles, indexes, and key policies; never assume `v1`/`v2` keys map automatically across collection moves.

## 13. Query/Index Test Suite for Encrypted Fields

### 13.1. Standard Fixture

Use a **dedicated integration-test bucket** `it_fle_query`, scope `commerce`, collection `orders`. Minimal fixture:

| Key | Tenant | Status | CreatedAt | PaymentReference (pre-encrypt) |
| --- | --- | --- | --- | --- |
| `order::a-fle-001` | `tenant-a` | `PAID` | `2026-11-01T10:00:00Z` | `LAB-REF-A1` |
| `order::a-fle-002` | `tenant-a` | `NEW` | `2026-11-02T10:00:00Z` | `LAB-REF-A2` |
| `order::b-fle-001` | `tenant-b` | `PAID` | `2026-11-01T10:00:00Z` | `LAB-REF-B1` |
| `order::a-fle-003` | `tenant-a` | `PAID` | `2026-11-03T10:00:00Z` | `LAB-REF-A1` |

Seed documents using the **repository/SDK FLE-aware writer**, never faking ciphertext or copying production data. From raw KV, confirm plaintext `paymentReference` **is absent** and `encrypted$paymentReference` holds `alg`, `kid`, and `ciphertext`. If tests rely on Spring Data `_class`, seed via the repository rather than metadata-free raw JSON.

Permissions: the test runtime account holds KV Reader/Writer and Query Select on **the test collection only**; index provisioning runs separately under a migration identity. **Never** run `CREATE`/`DROP INDEX` inside tests using production app accounts.

### 13.2. Test Environment Profile

```yaml
# src/test/resources/application-fle-query-it.yml
spring:
  config:
    activate:
      on-profile: fle-query-it
  couchbase:
    connection-string: ${CB_IT_CONNECTION_STRING}
    username: ${CB_IT_USERNAME}
    password: ${CB_IT_PASSWORD}
  data:
    couchbase:
      bucket-name: ${CB_IT_BUCKET}
```

Supply FLE config through the **exact same Spring Data client factory** used by integration tests, backed by a **test keyring**—never production KMS/keystores. If `AbstractCouchbaseConfiguration` reads env vars instead of Boot properties, keep test profiles aligned without spawning a second `Cluster` bean.

### 13.3. JUnit Integration: Raw Ciphertext Persisted While Public Query Fields Work

Example using `Order` from Section 1 and `OrderRepository` with `CryptoManager` configured:

```java
package com.example.orders;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryScanConsistency;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

import java.util.UUID;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
@ActiveProfiles("fle-query-it")
class EncryptedQueryIndexIT {

    @Autowired OrderRepository repository;
    @Autowired Cluster cluster;

    @Test
    void encryptedFieldIsNotPlaintextButStatusIsSearchable() {
        String bucket = System.getenv("CB_IT_BUCKET");
        assertEquals("it_fle_query", bucket,
            "Integration test must use isolated bucket");
        var collection = cluster.bucket(bucket)
            .scope("commerce").collection("orders");

        String id = "order::it-fle-" + UUID.randomUUID();
        String sensitive = "LAB-REF-ONLY-IT";
        boolean written = false;
        try {
            repository.save(new Order(
                id, "tenant-it", "PAID",
                "2026-11-01T10:00:00Z", 250000, sensitive));
            written = true;

            JsonObject raw = collection.get(id).contentAsObject();
            assertFalse(raw.containsKey("paymentReference"));
            JsonObject envelope =
                raw.getObject("encrypted$paymentReference");
            assertNotNull(envelope);
            assertNotNull(envelope.getString("ciphertext"));
            assertNotNull(envelope.getString("kid"));

            // USE KEYS avoids GSI dependencies when checking field semantics.
            var rows = cluster.query(
                "SELECT META(o).id AS documentId, o.status " +
                "FROM `it_fle_query`.`commerce`.`orders` AS o " +
                "USE KEYS $id " +
                "WHERE o.tenantId = $tenantId AND o.status = $status",
                QueryOptions.queryOptions()
                    .parameters(JsonObject.create()
                        .put("id", id)
                        .put("tenantId", "tenant-it")
                        .put("status", "PAID"))
                    .readonly(true)
            ).rowsAsObject();

            assertEquals(1, rows.size());
            assertEquals(id, rows.get(0).getString("documentId"));
            assertEquals("PAID", rows.get(0).getString("status"));

            // Typed mapper can still decrypt with the test keyring.
            assertEquals(sensitive, repository.findById(id)
                .orElseThrow().getPaymentReference());
        } finally {
            if (written) {
                repository.deleteById(id);
            }
        }
    }
}
```

**Test explanation:** `USE KEYS` proves SQL++ reads `status` on the FLE-protected document without needing a GSI to locate the row. Because it **does not** test the Index Service, add a **dedicated GSI test**. `deleteById` cleanup is appropriate only inside this guarded test bucket; production test harnesses should preserve original errors if cleanup also fails.

### 13.4. Dedicated GSI / `EXPLAIN` Test

With pre-provisioned fixtures and index:

```java
var rows = cluster.query(
    "SELECT META(o).id AS id, o.status, o.createdAt " +
    "FROM `it_fle_query`.`commerce`.`orders` AS o " +
    "WHERE o.tenantId = $tenantId AND o.status = $status " +
    "ORDER BY o.createdAt DESC LIMIT $limit",
    QueryOptions.queryOptions()
        .parameters(JsonObject.create()
            .put("tenantId", "tenant-a")
            .put("status", "PAID")
            .put("limit", 20))
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
        .readonly(true)
).rowsAsObject();
```

Goal: confirm the `tenantId/status/createdAt` index query works while `paymentReference` is encrypted. Expected row counts depend on seeded fixtures, type metadata, and index readiness; isolate concurrent test suites. Likewise, run a read-only `EXPLAIN` to confirm the optimizer selects the intended GSI without hardcoding assertions against full JSON plan operator names that vary across Server releases.

### 13.5. Mandatory Negative Tests

| Test | Condition | Expected |
| --- | --- | --- |
| Q1 | SQL++ `WHERE paymentReference = $reference` on ciphertext-only docs | Fails to find plaintext; never mistake 0 rows for a keyring bug |
| Q2 | `USE KEYS` query selecting ciphertext metadata | Returns envelope, **never** auto-decrypts to plaintext |
| Q3 | `ORDER BY paymentReference` | Cannot prove valid plaintext ordering |
| Q4 | Derived `findByPaymentReference` | Never assume Spring Data rewrites to searchable encryption |
| Q5 | Query `status` right after KV insert with matching consistency | Returns rows once index catches up; separate lag from FLE |
| I1 | Only legacy plaintext GSI exists | Does not rescue queries against new ciphertext schema |
| I2 | GSI on `tenant/status/createdAt` | Query plan uses the expected index |
| S1 | Dynamic Search index hits encrypted envelope | No full-text over plaintext; audit index field mappings |
| B1 | `v2` lookup token with right key/tenant | Returns tenant candidates; decrypts and verifies final match |
| B2 | Wrong token key or wrong tenant | No match; leaks no key or oracle |
| B3 | HMAC token version changed without backfill | Test catches missing matches in scope |
| A1 | GET another tenant's ID while app holds FLE key | Service denies/404s without leaking plaintext |
| M1 | Mixed plaintext and encrypted docs during migration | Test catches incomplete contract and verifies staged handling |
| C1 | CAS mismatch during backfill | Retries cleanly with zero lost updates or TTL resets |
| R1 | Missing FLE key/`kid` | Typed decrypt fails; never silently returns plaintext |
| P1 | API requests plaintext-equivalent sort/range on ciphertext | Reject or change API contract; never return bogus results |

**Classify results by layer:** `authorization denied` ≠ `missing document`; `no index` ≠ `MISSING field`; `decrypt failure` ≠ `empty query`. Never treat arbitrary exceptions as "test blocked access" or grant Admin to turn tests green.

## 14. Performance, Observability, and Decryption Budgets

### 14.1. How Does FLE Affect Workloads?

| Component | Observable Change | What to Measure / Bound |
| --- | --- | --- |
| Document payload | `alg`/`kid`/`ciphertext` envelope overhead vs. plaintext | JSON size, KV network, storage |
| Client CPU | Encrypt/decrypt + authenticated MAC verification | CPU/throughput across `save`/`findById`/batches |
| Key store/KMS | Key lookup/auth, caching, and versioning | Latency, retry/backoff, rate limits, outages |
| Query/GSI | Encrypted fields cannot use plaintext indexes | Filter on other fields, `EXPLAIN`, index I/O |
| Post-decrypt filtering | Must fetch/decrypt multiple candidates to match | Max candidates, bytes, time, pages, KMS calls |
| Lookup tokens | Extra HMAC math, token GSIs, token rotation | GSI size, write amplification, leakage |
| Reactive | Concurrent publishers decrypting or calling KMS | Concurrency, blocking I/O, backpressure |
| Migration | Re-encryption + CAS/TTL + index updates | Throttling, checkpoints, rollbacks, compaction |

**Never judge performance by query latency alone.** An endpoint switching from a GSI `WHERE reference = ...` lookup to decrypting 100 candidates in Java may spike client CPU/KMS latency even when the Query Service stays fast.

### 14.2. Resource Caps by Endpoint Type

Illustrative **policy examples** to benchmark against real workloads:

- List queries filter only by tenant/status/date with `LIMIT <= 100`.
- Bounded post-decrypt search: max 100 candidates; reject or ask for narrower filters when capped rather than claiming "not found".
- Cap decrypt requests/sec, bytes/response, and concurrent KMS calls.
- HMAC lookups use small business `LIMIT`s and still verify every candidate's decrypted plaintext before returning.
- Sorting/paging on clear fields includes a unique tie-breaker like `META(o).id` when required.
- If total counts are needed after client filtering, never report Server `COUNT(*)` as final; state counting bounds clearly.

**Watch the long tail:** Large ciphertexts or many protected fields raise latency; KMS outages or `unknown kid` can fail entire batches. Partial-failure handling must **never** fall back to plaintext or leak unauthorized records.

### 14.3. Metrics and Logs

Recommended metrics (application-defined names, not built-in Couchbase metrics):

```text
orders_query_duration_ms{query_template="list-by-tenant-status"}
orders_query_rows_scanned
orders_query_rows_returned
orders_decrypt_duration_ms{field_class="payment-reference"}
orders_decrypt_errors{reason="unknown-kid"}
orders_blind_index_candidate_count{version="v2"}
orders_fle_plaintext_detected{collection="orders"}
orders_migration_progress{phase="backfill"}
```

**Never** place plaintext references, HMAC secrets, raw HMAC tokens, full ciphertexts, user emails, passwords, or sensitive `tenantId` values in metric labels. Use correlation IDs or pseudonymous tenant refs per policy. Debug query logging can print bound parameters containing sensitive inputs; restrict full SQL++/JSON document logging in operations.

### 14.4. Both Query Plans and Security Are Acceptance Criteria

A fast plan running `WHERE paymentReference` that returns 0 is a broken search API. A functionally accurate API that decrypts the whole collection fails SLOs and widens privacy risk. Approve production only when **correctness, security, query plan/latency, and operations** all pass:

```mermaid
flowchart LR
    Q["Query correctness"]
    S["Security/privacy"]
    P["Query plan + latency"]
    O["Key/backup/ops"]
    GO["Production release gate"]
    Q --> GO
    S --> GO
    P --> GO
    O --> GO
```

## 15. Troubleshooting by Exact Error Layer

| Symptom | Common Root Cause | Verification / Fix |
| --- | --- | --- |
| `findByPaymentReference` always empty | Field encrypted; plaintext property absent from JSON | Inspect raw schema; redesign search contract |
| `WHERE paymentReference = $x` returns only old rows | Mixed plaintext/ciphertext migration state | Inventory/backfill, staged cutover; never leave broken query silently |
| `EXPLAIN` shows index on `paymentReference` | Legacy index still present; no new plaintext entries | Do not mistake existing index for working query; plan DDL cleanup |
| `ORDER BY paymentReference` gives odd order | `MISSING`/ciphertext breaks plaintext ordering | Sort on an approved field or change API |
| `GROUP BY encrypted$...` creates too many groups | Non-deterministic ciphertext/metadata | Never treat ciphertext as plaintext equality |
| `SUM(total)` returns partial or non-numeric | `total` encrypted or mixed types | Revisit aggregate contract; never decrypt inside SQL++ |
| Search/FTS fails to match `paymentReference` | Analyzers see only ciphertext | Fix index mapping/API; never push KMS keys to Server |
| Search index balloons after FLE | Dynamic mapping indexes encrypted envelopes | Switch to static allowlist field mappings and rebuild |
| `repository.findById` decrypts cleanly, `rowsAsObject` shows envelope | Typed FLE mapper vs. raw JSON | Expected behavior; use typed reads + DTOs/auth |
| Typed projection field is null | Missing envelope/type metadata or bad mapping | Check projection, `_class`, serializer, and raw JSON |
| KV save succeeds yet SQL++ misses row | GSI lag / index not ready | Use `REQUEST_PLUS` where needed; check index/consistency |
| Runtime query reports no index | GSI not provisioned or scan disallowed | Provision index via separate admin identity; keep FLE enabled |
| Runtime query returns 403 | Missing Query Select on collection | Fix scoped RBAC; never grant Administrator |
| FLE typed read reports unknown `kid` | Keyring missing key version or bad rotation | Restore `v1+v2` decrypter/keys per policy |
| Identical plaintext yields different ciphertexts | Randomized encryption | Never compare ciphertext equality; use approved tokens if needed |
| Blind index misses or mismatches | Canonicalization, key version, or tenant mismatch | Check HMAC inputs/version, token backfill, and verified tenant |
| Blind index lookup leaks another tenant | Token or query missing tenant predicate or ownership check | Bind server-verified tenant; verify ID/field auth post-decrypt |
| API requests 20 rows yet post-decrypt leaves 2 | Filtering happened after `LIMIT` | Fix search contract; never report bogus `totalCount` |
| Backfill loses status updates | Stale `upsert` without CAS | Use CAS/`@Version`, re-read retries, and preserve expiry |
| FLE active yet logs leak references | Decrypted entity logged/serialized | Redact/use DTOs, audit leak, trigger incident response |
| Key rotation breaks `v1` lookup index | HMAC lookup key changed without dual-write/backfill | Separate lookup token rotation from FLE key rotation |

### 15.1. Six-Question Runbook

1. **What is physically in the document?** Plaintext `paymentReference`, `encrypted$paymentReference` envelope, or both?
2. **What operation ran?** Key-based KV, SQL++ SELECT, Search, Analytics, Eventing, or client-side decrypt?
3. **Which fields does the query touch?** Java property names may no longer match JSON fields post-FLE.
4. **Does the index fit the use case?** GSI on `tenant/status/createdAt` or approved tokens; does `EXPLAIN` confirm the plan?
5. **Is authorization intact?** Tenant/field permissions, Couchbase RBAC, and keyring/KMS access are separate checks.
6. **What versions are active?** Check scan consistency, key IDs, lookup token versions, legacy plaintext, backups, and TTL.

**Never** "fix" issues by disabling FLE, dropping tenant predicates, opening cluster-wide `SELECT *`, granting admin to apps, writing plaintext shadow fields, or hardcoding encryption keys. Those shortcuts erode security boundaries and create hard-to-recover leaks.

## 16. Scenario Exercises with Answers

### Exercise 1 — Index Exists Yet Query Returns Empty

A developer already had GSI `idx_orders_reference ON orders(paymentReference)` and `findByPaymentReference`. After adding `@Encrypted`, queries stop returning new orders. What do you inspect first?

**Answer:** Inspect the raw document: physically it is now `encrypted$paymentReference`, and `paymentReference` is `MISSING`. The legacy GSI does not index ciphertext as plaintext. Redesign the search contract (IDs, other filter fields, or approved lookup tokens)—never disable FLE to fix it.

### Exercise 2 — Can a GSI on Ciphertext "Decrypt" Queries?

A team creates a GSI on physical field `encrypted$paymentReference` and runs `WHERE paymentReference = $ref`. Will it work automatically?

**Answer:** No. The Index Service evaluates expressions on physical JSON without Java FLE keyrings. Indexing the envelope helps only queries over encrypted JSON/metadata, never plaintext lookups.

### Exercise 3 — `SUM` Over Encrypted Numbers

A team encrypts `total` with FLE yet still demands monthly `SELECT SUM(total)` in Analytics. Can the query remain unchanged?

**Answer:** No. `total` is no longer a plaintext number on the Server. Either keep a risk-classified numeric field/aggregate for Analytics, or compute aggregates in a separately authorized, protected pipeline. Never ship FLE keyrings onto Query/Analytics servers carelessly.

### Exercise 4 — Sorting After `LIMIT`

A service selects `LIMIT 20` from SQL++, decrypts `paymentReference`, and sorts those 20 rows. The UI claims these are the smallest 20 references across 100,000 rows. Is that accurate?

**Answer:** False. Post-limit sorting orders only a 20-row subset, not global top-K. Change the sort contract or explicitly document bounded subset search rather than silently returning misleading rankings.

### Exercise 5 — Typed Repository Read vs. Raw SQL++ Projection

`repository.findById` returns plaintext `Order.paymentReference`, while `cluster.query(...).rowsAsObject()` returns `encrypted$paymentReference`. Should `CryptoManager` be disabled?

**Answer:** No. Java entity mapping uses FLE-aware deserialization; the Query Service returns stored JSON. Use typed mapping plus DTOs/authorization where plaintext is permitted—never expect raw query results to auto-decrypt.

### Exercise 6 — Dynamic Search Index

A Search index uses dynamic mapping on the whole collection; after ciphertext migration, index size grows and admins see many `kid` values. Is there an issue?

**Answer:** Unnecessary envelope metadata is likely being indexed, inflating storage and metadata exposure. Switch to static field allowlists, audit `index/store/include_in_all/docvalues`, and rebuild/clean legacy indexes; analyzers cannot search FLE plaintext anyway.

### Exercise 7 — Is a Blind Index Complete Encryption?

A developer computes `HMAC-SHA256(reference)` and stores it in `paymentReferenceLookupV2`, claiming it replaces `@Encrypted` and hides everything about references. True?

**Answer:** No. An HMAC token is a **derived equality lookup marker**, not reversible ciphertext for display, and it leaks equality/frequency. If the app must display the secret reference, FLE/field encryption is still required. Tokens also need separate keys, domain separation, tenant binding, and security review.

### Exercise 8 — HMAC on a Boolean/Status

A team wants a blind index on `isVip` (true/false) to "hide" the flag. Will the value stay confidential?

**Answer:** No. With only two possible values, deterministic tokens immediately expose groupings and frequencies, easily inferred from side knowledge. Revisit query needs and risk rather than HMAC-ing low-cardinality fields.

### Exercise 9 — Two Tenants Sharing the Same Reference

If a token is just `HMAC(reference)` using one system-wide HMAC key, two tenants with the same reference produce identical tokens. What is the risk?

**Answer:** Cross-tenant correlation across documents via matching tokens. Include the verified tenant ID in the HMAC input/domain per reviewed design and always filter by tenant; per-tenant keys help only when key isolation is strictly enforced. Never take tenant IDs from raw headers.

### Exercise 10 — Wrong Canonicalization

References are case-sensitive in business rules, yet the token function calls `toLowerCase()`. Why can searches return wrong matches?

**Answer:** Two distinct business references collapse to the same token. Align canonicalization with business semantics, version the contract, and test Unicode/whitespace/case; when canonicalization changes, reindex tokens and always decrypt + verify exact plaintext afterward.

### Exercise 11 — Lookup Key Rotation Differs from FLE Key Rotation

A team rotates `order-pii-key-v1` to `v2` in `CryptoManager` yet leaves `paymentReferenceLookupV1` unchanged. Will lookups keep working with old HMAC tokens?

**Answer:** FLE key rotation and HMAC lookup key rotation are **independent**. Rotating only the FLE key leaves HMAC tokens valid per policy (versions do not have to match by name). When rotating the HMAC key, plan dual-reads/writes, backfills, and query cutover—never assume FLE aliases or `kid` control HMAC tokens.

### Exercise 12 — Query Misses Newly Written Document

Right after an encrypted KV insert, `findById` reads the row while `findByTenantIdAndStatus` returns empty. Is FLE broken?

**Answer:** Not necessarily. Check GSI scan consistency (async index updates), index readiness, `_class` metadata, mapping, and tenant predicates. Test with `REQUEST_PLUS` where required rather than removing tenant filters or encryption.

### Exercise 13 — `JOIN` on Ciphertext

Two collections hold identical plaintext `paymentReference` encrypted with the same FLE key, yet `JOIN ON a.encrypted... = b.encrypted...` fails to match. Why?

**Answer:** Authenticated encryption uses randomness; identical plaintext produces different ciphertexts. Use PII-free surrogate IDs/relationship keys or threat-reviewed link tokens if genuinely required, and enforce tenant predicates on both sides of the JOIN.

### Exercise 14 — Inconsistent Migration State

During rollout, old docs still hold plaintext `paymentReference` while new docs hold `encrypted$paymentReference`. `WHERE paymentReference` still returns some hits, making QA think search works. What do you require?

**Answer:** Explicit cutover and mixed-schema inventory; test both old and new docs; backfill via an FLE-aware client preserving CAS/expiry; switch the API search contract and clean legacy indexes before retirement. Never rely on partial legacy hits to assume encrypted queries work.

### Exercise 15 — Counts and Row-Level Permissions

Tenant A's endpoint lists only A's orders, yet an aggregate `COUNT(*)` omits the tenant predicate and returns the entire system's count. FLE protected PII. Is this safe?

**Answer:** No. Aggregate metadata leaks other tenants' volumes. Counts, groups, searches, and exports must apply tenant predicates from verified context and proper authorization; FLE protects fields, not record counts.

### Exercise 16 — Does Reindexing Equal Re-Encrypting?

Operations rebuilds GSI and Search indexes after enabling FLE while raw docs still hold plaintext fields. They claim migration is done because the index built cleanly.

**Answer:** False. Reindexing only reads stored schemas and never invokes Java `CryptoManager`. Backfill/re-encrypt using an FLE-aware writer, verify raw JSON, and inventory exports, indexes, and backups per retention.

### Exercise 17 — Negative Test Lacking Fixtures

A SQL++ test `WHERE paymentReference = $ref` returns 0 rows, so QA marks it PASS assuming encryption blocked the lookup—yet no document with that reference was ever seeded. Is that sufficient?

**Answer:** No. First seed a positive control confirming the doc exists and decrypts via typed reads, then prove raw plaintext queries find nothing; distinguish empty fixtures from schema changes. GSI tests also require verified index readiness.

### Exercise 18 — Raw Writer Exposes Field

A repository entity has `@Encrypted`, yet a SQL++ `UPDATE` inside a transaction sets `paymentReference=$value`, adding a plaintext field. Because transactions provide rollback semantics, is the data safe?

**Answer:** Not yet. Transaction atomicity does not encrypt client-side; Server DML has no FLE keyring. Use an encryption-aware write path, inspect raw schemas, enforce CAS/TTL/tenant checks, and remediate exposed documents.

## 17. GO/NO-GO Acceptance Checklist

### Classification and Query Contracts

- [ ] Clearly listed protected fields, queryable fields, indexes, Search/Analytics usage, and metadata sensitivity.
- [ ] No reliance on SQL++ `WHERE/ORDER BY/GROUP BY/SUM/LIKE/JOIN` over plaintext of FLE-encrypted fields.
- [ ] Public APIs have explicit search/sort contracts: ID-based, bounded client post-decrypt, or approved tokens—never silently filtering a subset and claiming global results.
- [ ] No unreviewed shadow plaintext fields or indexes created to restore old query features.
- [ ] `COUNT`, pagination, and tenant-scoped exports remain accurate post-migration.

### SQL++, Spring Data, and Index Service

- [ ] Spring Data `@Encrypted`/`CryptoManager` active in real writers/readers; raw docs hold envelopes and zero plaintext fields.
- [ ] `CouchbaseRepository` derived methods and `@Query` never query vanished plaintext fields; `findById` checks tenant/ownership.
- [ ] `CouchbaseTemplate`, custom projections, raw `rowsAsObject`, and reactive flows tested along real deserialization paths.
- [ ] GSIs on `tenant/status/createdAt` or approved fields are provisioned; optimizer plans/`EXPLAIN` reviewed.
- [ ] Encrypted-envelope GSIs are never misused as plaintext search indexes.
- [ ] Runtime never receives Index DDL/Admin to fix query errors; migration identity stays separate.
- [ ] `REQUEST_PLUS`/mutation consistency chosen per business semantics; index lag never misdiagnosed as FLE failure.

### Search, Analytics, and Derived Data

- [ ] Search index mappings index/store only required fields; dynamic indexing of encryption envelopes disabled.
- [ ] Analytics/BI/Eventing/search never assume access to SDK plaintext keys; derived data and embeddings classified separately.
- [ ] Retention plans cover plaintext copies in logs, caches, exports, backups, and legacy Search indexes.
- [ ] Tenant-scoped counts/aggregates and small-group privacy reviewed; FLE never replaces app authorization.

### Blind Indexes (If Used)

- [ ] Blind indexes adopted only after threat modeling/security sign-off; never treated as default `@Encrypted` behavior.
- [ ] HMAC lookup key is **separate from FLE keys**, stored in KMS/secret store, and versioned.
- [ ] Canonicalization, domain separation, tenant binding, and low-entropy/equality leakage reviewed.
- [ ] Tokens computed solely by the backend after tenant verification; no client-facing HMAC oracle/token leakage.
- [ ] Token GSIs and bound query parameters verified; candidates decrypted and re-verified before returning.
- [ ] Key/token rotation, dual queries, CAS/TTL backfills, and retirement fully tested.
- [ ] Never claim equality tokens support ranges, prefix/`LIKE`, sorting, or full-text search.

### Migration, Testing, and Operations

- [ ] Inventory covers plaintext/ciphertext docs, legacy GSIs, Search/Analytics indexes, caches, exports, and backups.
- [ ] Staged `FROM_UNENCRYPTED` migration used only when needed, with a sunset date and raw-schema validation pre-cutover.
- [ ] Backfills run through FLE-aware writers preserving CAS/expiry/tenant with zero plaintext writes or lost updates.
- [ ] Tests include at least two tenants, seeded fixtures, typed-decrypt positive controls, and raw-query/authorization negative tests.
- [ ] Index tests exercise real GSI queries rather than treating `USE KEYS` success as index readiness.
- [ ] Benchmarked Query Service latency, KV/KMS costs, batch/decrypt rates, and candidate-cap paths.
- [ ] Logs/metrics redact plaintext, keys, tokens, and ciphertext; alerts fire on raw plaintext regressions and unknown `kid`.
- [ ] Backup restores tested with matching keyrings and compatible index/schema migrations.

**GO:** Fields are genuinely encrypted in raw storage; queries/indexes touch only approved fields; search contracts are explicit with valid tenant/authorization, query plans, and SLAs; migrations, tokens, keys, and backups are test-proven. **NO-GO:** Any API still queries vanished plaintext fields returning incomplete results, Search indexes silently store plaintext, or runtime disables FLE/tenant checks to work.

## 18. Official Documentation for Further Study

1. [Couchbase Java SDK — Field Level Encryption](https://docs.couchbase.com/java-sdk/current/concept-docs/encryption.html) — client-side FLE, envelopes, algorithms, and safeguards.
2. [Couchbase Java SDK — Encrypting Your Data](https://docs.couchbase.com/java-sdk/current/howtos/encrypting-using-sdk.html) — dependencies, `@Encrypted`, `CryptoManager`, `JsonObjectCrypto`, and migration.
3. [Spring Data Couchbase — Field Level Encryption](https://docs.spring.io/spring-data/couchbase/reference/couchbase/fieldlevelencryption.html) — mapping and reader/writer integration.
4. [Spring Data Couchbase — Repository Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html) — derived/`@Query` and entity mapping.
5. [Spring Data Couchbase — Query Methods](https://docs.spring.io/spring-data/couchbase/reference/repositories/query-methods-details.html) — `Pageable`/`Sort`/`Slice`.
6. [Spring Data Couchbase — Template](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html) — fluent/typed operations.
7. [Couchbase Server — CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html) — index keys, partial indexes, and DDL.
8. [Couchbase Server — ORDER BY](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/orderby.html) — expressions, ASC/DESC, index ordering.
9. [Couchbase Server — SELECT](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/select-syntax.html) — query clauses and projections.
10. [Couchbase Server — JOIN](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/join.html) — multi-collection queries.
11. [Couchbase Java SDK — Query SQL++](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html) — `QueryOptions` parameters and consistency.
12. [Couchbase Search — Index JSON Properties](https://docs.couchbase.com/server/current/search/search-index-params.html) — static/dynamic mapping, store/index/field flags.
13. [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html) — raw vs. typed JSON.
14. [Couchbase Java SDK — Concurrent Mutations](https://docs.couchbase.com/java-sdk/current/howtos/concurrent-document-mutations.html) — CAS and lost-update prevention.
15. [Couchbase Java SDK — Transactions](https://docs.couchbase.com/java-sdk/current/concept-docs/transactions.html) — query mode and transaction metadata.
16. [Couchbase Server — Roles and Privileges](https://docs.couchbase.com/server/current/learn/security/roles.html) — Query Select and Index DDL.
17. [OWASP — Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html) — key separation and encryption design.
18. [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — secret lifecycle/KMS.
19. [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — authorization by resource and tenant.

## Summary

**Field Level Encryption turns a sensitive Java property into ciphertext in the physical schema.** Because Query Service, Index Service, Search, and Analytics process stored data without Java `CryptoManager`, `WHERE`, `ORDER BY`, `GROUP BY`, `SUM`, `JOIN`, and full-text search on **plaintext of encrypted fields** stop working normally. You can index ciphertext/metadata, yet **those indexes never decrypt or become plaintext lookups**.

A sound design **keeps an approved set of non-sensitive fields** for tenant/status/date indexing, reading and decrypting protected fields along typed mapper paths after authorization. When equality lookup is unavoidable, a separate HMAC lookup token may be considered **after security review**, carrying its own equality/frequency leakage risks, key lifecycle, and index migrations; it never replaces FLE and does not solve ranges or sorting.

Ultimately, correctness must be proven **across raw JSON, typed reads, SQL++ GSI query plans, tenant isolation, and restore/migration drills**. Only when query contracts, permissions, indexes, and performance align can `CouchbaseRepository`, `CouchbaseTemplate`, and reactive APIs deliver useful queries over documents holding sensitive fields without undermining encryption.
