# Impact of SDK Updates on Mapping, Auditing, and Metadata

## 1. Problem Statement: Valid Data in Couchbase Is Not Automatically Valid in Spring Data

In the **SPRING_DATA_COUCHBASE** module, we build our Couchbase access layer with **Spring Data**—spanning document mapping, repositories, and `CouchbaseTemplate` to SQL++ queries, bucket/scope/collection design, indexes, TTL, CAS, transactions, and reactive APIs.

Across the Sub-document lessons, the Java SDK's `Collection.lookupIn(...)` and `Collection.mutateIn(...)` let us read or update part of a JSON document without transferring the entire body. Yet whenever an application uses **both Spring Data and the Java SDK directly**, extra questions arise:

- Does the Java SDK understand `@Field("display_name")`, `@TypeAlias`, or `CouchbaseCustomConversions`?
- Do `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, and `@LastModifiedBy` update automatically after `mutateIn`?
- When do entity callbacks and validation run?
- Does `@Version`/CAS on an in-memory Java entity refresh after an SDK mutation?
- What happens to `_class`, TTL/expiry, durability, XATTRs, and Couchbase metadata?
- Does a successful JSON update immediately keep SQL++/GSI, repository readers, and audit logs consistent?

The central answer is: **the raw Couchbase Java SDK operates directly on JSON and server metadata, bypassing Spring Data mapping, auditing, and the entity lifecycle.** A mutation can succeed in KV while leaving other layers seeing misnamed fields, wrong types, stale audit timestamps, or Java objects holding stale CAS.

This lesson focuses on **boundaries between those layers**, not just `MutateInSpec` syntax.

### Learning Objectives

After this lesson, you will be able to:

1. Diagram the repository/Template write path versus the raw Java SDK write path.
2. Distinguish Java property names from JSON field paths, type hints, and custom conversions.
3. Explain why SDK mutations do not automatically trigger auditing annotations or entity callbacks.
4. Include audit fields inside **the same atomic `mutateIn`** when required by the application.
5. Distinguish CAS, `@Version`, `schema_version`, and expiry/durability metadata.
6. Distinguish JSON body metadata `_class` from XATTRs and virtual XATTRs.
7. Design consistent updates across SDK, Spring Data, SQL++, and reactive consumers.
8. Build a test matrix verifying JSON representation, auditing, optimistic locking, TTL, query visibility, and rollback.

## 2. An Illustrative Document for Both Spring Data and the SDK

Suppose bucket `shop`, scope `sales`, collection `orders` holds key `order::1001`:

```json
{
  "_class": "order-document",
  "schema_version": 2,
  "customer_id": "customer::42",
  "shipping": {
    "status": "READY",
    "tracking_code": null,
    "carrier": "VN-EXPRESS"
  },
  "money": {
    "currency": "VND",
    "amount_minor": 150000
  },
  "created_at_ms": 1795104000000,
  "created_by": "checkout-service",
  "modified_at_ms": 1795104000000,
  "modified_by": "checkout-service",
  "last_operation_id": "",
  "history": [
    {
      "event_id": "order-created-1001",
      "status": "CREATED"
    }
  ]
}
```

Data categories in this example:

| Component | Where Is It Stored? | Who Owns It? |
| --- | --- | --- |
| `order::1001` | Document key, outside JSON body | Application and `@Id` mapping. |
| `_class` | JSON field used by Spring Data as a type hint per config | Spring Data converter/mapping contract. |
| `schema_version` | Application-defined JSON field | Application schema migration logic. |
| `shipping.status` | JSON body | Domain layer and persistence adapter. |
| `created_at_ms`/`modified_at_ms` | JSON body | Spring Data auditing on supporting write paths, or explicit SDK adapter writes. |
| `created_by`/`modified_by` | JSON body | Spring Data auditing or explicit actor tracking. |
| CAS | Metadata managed by Couchbase Server | SDK/server and Spring Data `@Version` mapping. |
| TTL/expiry | Document metadata | SDK options, `@Document`/policy, bucket settings. |
| Durability | Write/request policy + bucket minimum | SDK/Template policy and server. |
| XATTR | Separate extended-attributes namespace | Framework/SDK with XATTR permissions and design. |
| GSI | Indexes maintained by the Query service | Server, index definitions, and query consistency. |

**Note:** `created_at_ms` and `modified_at_ms` are shown as epoch milliseconds under an **application-specific storage contract**. Not every `Instant` or `Date` in Spring Data defaults to this representation; always verify your actual converters. `_class` can also store different class names or aliases depending on configuration.

## 3. Where Do the Spring Data Flow and Java SDK Flow Diverge?

```mermaid
flowchart TD
    A["Business service"] --> B{"Choose write API"}
    B -->|"Repository / Template entity operation"| C["Entity mapping / configured converters"]
    C --> D["Callbacks / auditing when supported by API path"]
    D --> E["Couchbase KV operation"]
    B -->|"Raw Collection.mutateIn"| F["Caller supplies JSON path + JSON-compatible value"]
    F --> E
    E --> G["Couchbase Server: body, CAS, expiry, XATTR"]
    G --> H["Repository readback: converters + mapping"]
    G --> I["SQL++/GSI: indexes and scan consistency"]
```

This diagram shows **two distinct processing paths**. It does not imply that *every* Template operation runs all callbacks of a full-document `save`. Check each operation and version individually.

### 3.1. Repository/Template Has Entity Context

When using entity-managed Spring Data APIs, the framework can:

- Know the entity type and collection mapping.
- Map Java property names to JSON keys via `@Field`.
- Convert value types via `MappingCouchbaseConverter` and custom conversions.
- Read/write type hints and apply optimistic locking via `@Version`.
- Run auditing and entity lifecycle infrastructure **for write paths documented as supporting them**.
- Translate certain exceptions into Spring's `DataAccessException` hierarchy.

### 3.2. Raw Java SDK Only Sees Keys, Specs, and Options

Example:

```java
Collection orders = cluster.bucket("shop")
    .scope("sales")
    .collection("orders");

orders.mutateIn(
    "order::1001",
    List.of(
        MutateInSpec.replace(
            "shipping.status", "SHIPPED")
    )
);
```

The SDK sees the string `"shipping.status"` and value `"SHIPPED"`. It has **zero awareness** that the Spring application defines an `OrderDocument` class, a `shippingStatus` property, auditing annotations, a `ship()` domain method, or currency converters.

### 3.3. A Critical Verification

Run a write via repository and a write via SDK, then read back through all three paths:

1. Raw SDK `Collection.get(...).contentAsObject()`.
2. Spring Data repository `findById(...)`.
3. SQL++ using the exact JSON paths.

Only when **all three read paths** agree on the storage contract can you trust that your adapters are compatible.

## 4. Sample Spring Data Entity with Mapping and Auditing

This is an abbreviated class; constructors, getters/setters, validation, and configuration belong to your actual project.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
@TypeAlias("order-document")
public class OrderDocument {

    @Id
    private String id;

    @Version
    private Long version;

    @Field("schema_version")
    private int schemaVersion;

    @Field("customer_id")
    private String customerId;

    @Field("shipping")
    private Shipping shipping;

    @CreatedDate
    @Field("created_at_ms")
    private Long createdAtMs;

    @CreatedBy
    @Field("created_by")
    private String createdBy;

    @LastModifiedDate
    @Field("modified_at_ms")
    private Long modifiedAtMs;

    @LastModifiedBy
    @Field("modified_by")
    private String modifiedBy;

    @Field("last_operation_id")
    private String lastOperationId;

    // Other currency/history properties and application accessors.
}
```

With nested class:

```java
public class Shipping {

    @Field("status")
    private String status;

    @Field("tracking_code")
    private String trackingCode;

    @Field("carrier")
    private String carrier;

    // Accessors / constructors
}
```

### 4.1. Why Choose `Long` for Audit Timestamps?

Spring Data Commons supports temporal types such as `Instant` as well as numeric types like `Long` for auditing. This example picks `Long` to store epoch-milliseconds cleanly in JSON, yet you must still **integration-test** that auditing infrastructure in your Spring Data Couchbase version actually writes numeric `created_at_ms`/`modified_at_ms`.

If your application stores ISO-8601 strings, Unix seconds, or uses a custom `Instant -> String` converter, raw SDK writes must use **the exact same representation**. Never send `Instant.toString()` into a field Spring Data stores as a number.

### 4.2. `@Version` Is Not a JSON Field Named `version`

In Spring Data Couchbase, the `@Version` field maps to **CAS metadata**. When repository/Template reads an entity, the framework populates `version` with the current CAS. Do not assume the JSON body must contain a `"version"` field.

### 4.3. `@TypeAlias` and `_class`

Depending on converter configuration, Spring Data writes a type hint in the JSON body, typically `_class`. `@TypeAlias` keeps type names more stable than full class names when supported by mapping config.

**Raw SDK mutations do not generate type hints for new documents**, nor do they verify that `_class` holds a valid alias. Preserve the type discriminator per your storage contract.

## 5. Mapping Property Names to JSON Paths: Risk Number One

Suppose Java has:

```java
@Field("tracking_code")
private String trackingCode;
```

Then the field stored in JSON is `tracking_code`, not `trackingCode`.

### 5.1. Writing Correctly with the Raw SDK

```java
orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.upsert(
            "shipping.tracking_code", "VN123456")
    )
);
```

### 5.2. Writing Wrongly Yet **Still Succeeding**

```java
orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.upsert(
            "shipping.trackingCode", "VN123456")
    )
);
```

If `shipping` is an object, the raw SDK creates a **brand-new** `trackingCode` field; JSON now holds both:

```json
{
  "shipping": {
    "tracking_code": null,
    "trackingCode": "VN123456"
  }
}
```

A Spring Data reader mapped with `@Field("tracking_code")` ignores `trackingCode` as unknown data and returns Java property `trackingCode=null`.

### 5.3. Why Does `replace` Help Catch Schema Drift?

When a field must exist with an exact JSON name, `replace("shipping.tracking_code",...)` fails if absent. `upsert` easily "papers over" the mistake by creating a misnamed field, especially alongside `createPath()`.

Still, do not use `replace` purely for error detection if the domain genuinely allows an optional field to be absent. Pick operations per schema contract and verify raw JSON in tests.

## 6. Nested Paths, Type Hints, and Multi-Version Schemas

In a long-lived collection, you may encounter:

- V1 storing `trackingCode` at root.
- V2 storing `shipping.tracking_code`.
- V3 storing `shipping.tracking.code` inside a nested object.
- A non-Java producer adding `tracking_code_v2`.
- A custom converter serializing the entire `shipping` object as a string.

Raw SDK `mutateIn` knows nothing about schema versions. Calling `upsert("shipping.tracking.code",...)` with `createPath()` creates a new branch **without** removing old fields or bumping `schema_version`.

### 6.1. Migration Is Not an Automatic Side Effect

A proper migration must:

1. Read raw JSON and `schema_version`.
2. Classify MISSING, NULL, and wrong-type parents.
3. Determine the authoritative source if V1 and V2 coexist.
4. Transform values into the target representation.
5. Write new fields, remove old fields, and update `schema_version` **in a single CAS-guarded `mutateIn`** when within one document.
6. Read back the raw body, repository entity, and SQL++ query.

Never enable `createPath()` blindly to turn `PathNotFound` errors into silent successes.

## 7. Custom Conversions: Java Values Are Not Always Raw JSON Values

Spring Data supports `CouchbaseCustomConversions` and custom converters. For example:

- Java `Money(150000,"VND")` may serialize as object `{"amount_minor":150000,"currency":"VND"}`.
- Another app may serialize it as string `"VND:150000"`.
- Java `Instant` may use ISO strings or epochs depending on configuration.
- An `Enum` may store a business code different from `name()`.
- Value objects may be encoded or encrypted before storage.

The raw SDK serializes only the values it receives using its SDK codec. It **does not automatically invoke Spring Data `@WritingConverter` and `@ReadingConverter`**.

### 7.1. Example: Converter Storing Money as a String

Suppose the actual storage contract is:

```json
{
  "money": "VND:150000"
}
```

The command:

```java
MutateInSpec.replace(
    "money.amount_minor", 170000);
```

is invalid because `money` is a scalar string, not an object holding `amount_minor`. Nor should `createPath()` ever convert a string parent into an object, wiping V1 data.

Choose one of:

- Replace the entire `money` field with a converter-encoded valid string.
- Or migrate the whole schema to the new object version with CAS and tests.
- Or prefer the Spring Data entity path when converter pipelines are required.

### 7.2. Do Not Hand-Encode Domain Objects Carelessly

```java
// Do not assume this JsonObject matches the Spring Data converter:
JsonObject raw = JsonObject.create()
    .put("amount", 150000)
    .put("currency", "VND");

orders.mutateIn(
    orderId,
    List.of(MutateInSpec.replace("money", raw))
);
```

If the application converter expects `amount_minor`, the new JSON violates the storage schema even though the SDK mutation succeeded. Sending `java.time.Instant` or `BigDecimal` through the SDK's default serializer also requires verifying semantics, scale/timezone, and precision.

### 7.3. Risk with Sensitive Data

If the application protects a field using custom encryption/conversion in the Spring Data layer, writing plaintext via the raw SDK **bypasses** that protection. Never extend raw SDK patches to currency, token, secret, or PII fields without an adapter tested against security and storage contracts.

## 8. At Which Layer Does Spring Data Auditing Run?

Spring Data auditing uses annotations:

- `@CreatedDate`.
- `@CreatedBy`.
- `@LastModifiedDate`.
- `@LastModifiedBy`.

It requires proper auditing configuration, such as `@EnableCouchbaseAuditing` and `AuditorAware<T>` or `ReactiveAuditorAware<T>` for blocking/reactive paths. Spring Data Couchbase documentation emphasizes `@Version`'s role in distinguishing create vs. update so creation auditing runs accurately.

This is **Java/Spring infrastructure**, not a Couchbase Server trigger that fires whenever any SDK modifies a JSON path.

### 8.1. Auditing Configuration Example

```java
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.couchbase.config.EnableCouchbaseAuditing;

@Configuration
@EnableCouchbaseAuditing
class CouchbaseAuditConfiguration {

    @Bean
    AuditorAware<String> auditorAware() {
        // Production: obtain actor from security context/tenant.
        // Fallback "system" only when permitted by business policy.
        return () -> Optional.of("order-service");
    }
}
```

This example shows a fixed auditor, **not a production identity provider**. For user-driven requests, extract the authenticated principal, reject unauthenticated actions when required, and never trust a client-supplied `modifiedBy` without verification.

### 8.2. Why Does Spring Data Auditing Not Run on Raw SDK Calls?

```java
orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.replace(
            "shipping.status", "SHIPPED")
    )
);
```

This call never passes through the Spring Data auditing handler, so it **does not automatically** update `modified_at_ms` or `modified_by`. The server sees only the JSON mutation specs and metadata options sent by the SDK.

Nor does an in-memory Java entity **automatically refresh `modifiedAtMs`** just because the raw SDK edited the document with the same key.

## 9. Audit State After a Raw SDK Patch

Before mutation:

```json
{
  "shipping": {"status": "READY"},
  "modified_at_ms": 1795104000000,
  "modified_by": "checkout-service"
}
```

After sending only:

```java
MutateInSpec.replace(
    "shipping.status", "SHIPPED");
```

the document becomes:

```json
{
  "shipping": {"status": "SHIPPED"},
  "modified_at_ms": 1795104000000,
  "modified_by": "checkout-service"
}
```

The timestamp and actor **remain stale** unless updated by another mechanism. Spring Data auditing annotations themselves are not database triggers.

### 9.1. Practical Consequences

- Reports querying "orders modified after timestamp X" miss the mutation.
- Cache invalidation keyed on `modified_at_ms` misses the update.
- Transaction investigation alerts attribute the change to the wrong actor.
- Repositories read the new status alongside a stale audit timestamp.
- CDC/eventing pipelines or timestamp-based SQL++ queries miss the change.
- Incident analysis loses traceability to the operation ID.

The server's CAS changed, yet CAS **is no substitute** for audit timestamps or actors because it records neither "who" nor "why."

## 10. Solution: Writing Audit Fields **in the Same `mutateIn`**

When an application chooses the raw SDK for a workflow, the service must **explicitly supply**:

- Business data.
- `modified_at_ms` in the agreed clock and representation.
- `modified_by` from the verified actor.
- `last_operation_id` for tracing/retries.
- History events if required by the contract.

### 10.1. Obtaining Values from the Service Layer

```java
import java.time.Clock;
import java.time.Instant;

Clock clock = Clock.systemUTC(); // Inject Clock in production.

String actor = "shipping-service";
String operationId = "ship::1001::request-001";
String tracking = "VN123456";

long modifiedAtEpochMs =
    clock.instant().toEpochMilli();
```

In production:

- Inject `Clock` for deterministic tests.
- Take identity from the authenticated context, never trusting arbitrary JSON body inputs.
- Use a deterministic business idempotency key as the event ID.
- Validate tracking code, state transition, and tenant authorization.
- Ensure timestamp format matches Spring Data converters.

### 10.2. One Atomic Request Combining Business Fields and Auditing

```java
import java.util.List;

import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.MutateInOptions;
import com.couchbase.client.java.kv.MutateInResult;
import com.couchbase.client.java.kv.MutateInSpec;
import com.couchbase.client.core.msg.kv.DurabilityLevel;

JsonObject event = JsonObject.create()
    .put("event_id", operationId)
    .put("status", "SHIPPED")
    .put("at_ms", modifiedAtEpochMs)
    .put("actor", actor);

MutateInResult result = orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.replace(
            "shipping.status", "SHIPPED"),
        MutateInSpec.upsert(
            "shipping.tracking_code", tracking),
        MutateInSpec.replace(
            "modified_at_ms", modifiedAtEpochMs),
        MutateInSpec.replace(
            "modified_by", actor),
        MutateInSpec.upsert(
            "last_operation_id", operationId),
        MutateInSpec.arrayAppend(
            "history", List.of(event))
    ),
    MutateInOptions.mutateInOptions()
        .cas(expectedCas)
        .durability(DurabilityLevel.MAJORITY)
        .preserveExpiry(true)
);

long updatedCas = result.cas();
```

Assumptions:

- `expectedCas` comes from a matching `lookupIn`/`get`.
- All required paths `shipping.status`, `modified_at_ms`, and `modified_by` already exist.
- `history` is an array; `shipping` is an object.
- Actor and values are validated; `modified_at_ms` is a numeric JSON field per storage contract.
- SDK/server support the chosen options and the bucket/collection policies match.

If any spec fails, **none of the mutation commits partially**. Thus the new status, audit timestamp, actor, and history update together or not at all.

### 10.3. Never Edit `created_at_ms`/`created_by` During Normal Updates

Creation fields record **initial creation**. A raw `mutateIn` changing status should never rewrite creation timestamps or creators unless an approved historical-data correction workflow requires it.

When **creating a document via the raw SDK**, Spring Data does not populate creation fields either: the creation adapter must initialize complete JSON, type hints/mapping contracts, created/modified audit fields, and expiry/durability per policy.

## 11. Timestamps and Actors: Correctness Matters More Than Syntax

### 11.1. Clocks and Timezones

If using UTC epoch milliseconds, every producer must agree on the unit. Confusing **seconds** with **milliseconds** shifts timestamps by three orders of magnitude. If using ISO-8601, keep timezone/offset and precision consistent.

```java
Instant now = clock.instant();
long millis = now.toEpochMilli();

// If the contract stores an ISO string instead of a number:
String iso = now.toString();
```

Never mix `millis` and `iso` into the same storage field without explicit schema versioning.

### 11.2. Actor Identity

`@LastModifiedBy` is populated by Spring Data from `AuditorAware` when the auditing pipeline runs. Raw SDK adapters must resolve the actor themselves:

- Authenticated user ID.
- Service principal for background jobs.
- Tenant/role context when authorized.
- Operation/correlation ID for traceability.

Never trust a client-supplied `modified_by` string and persist it directly.

### 11.3. Inline Audit History Does Not Replace an Immutable Audit Log

`modified_at_ms`/`modified_by` retain only **the latest edit**, not a full history. A JSON `history` array helps, yet if edits or deletions are allowed, it is not an immutable ledger.

For strict audit compliance, use append-only events, separate event documents, idempotency keys, retention policies, and transactions/outboxes when needed. Never claim an inline document audit field is tamper-proof evidence.

## 12. Auditing via Repositories and Template: Do Not Generalize to Every API

With repository `save(entity)` and entity-managed Spring Data operations, the framework hooks into configured auditing and callbacks.

`CouchbaseTemplate` offers many APIs, including fluent `mutateInById`. Current Template documentation describes Sub-document mutations supporting:

- `withInsertPaths(...)`.
- `withUpsertPaths(...)`.
- `withReplacePaths(...)`.
- `withRemovePaths(...)`.

Example:

```java
couchbaseTemplate.mutateInById(OrderDocument.class)
    .withReplacePaths("shipping.status")
    .one(patch);
```

`patch` is an entity holding the ID and properties to mutate. **Do not assume** mutate-by-ID operations run the full `repository.save` lifecycle or refresh auditing automatically. Verify that per framework version, code path, and integration tests.

### 12.1. Sharing the Name "Template" Does Not Mean Sharing One Pipeline

- `upsertById(...).one(entity)` may handle entity conversion/auditing differently from `mutateInById(...).one(entity)`.
- `findById` returns an entity materialized by converters.
- `mutateInById` patches selected property paths without necessarily loading the whole aggregate.
- Raw `Collection.mutateIn` goes straight to the SDK.

If business rules **require** audit timestamps and actors to update immediately, either set audit fields explicitly in the request or verify callback behavior with tests rather than relying on annotations alone.

### 12.2. Never Split One Action Into Two KV Mutations

Wrong when status + audit require atomicity:

```java
// Request 1:
orders.mutateIn(orderId, List.of(
    MutateInSpec.replace(
        "shipping.status", "SHIPPED")
));

// Request 2:
orders.mutateIn(orderId, List.of(
    MutateInSpec.replace(
        "modified_at_ms", modifiedAtEpochMs)
));
```

If the second request fails, status changed while the audit timestamp stayed stale. When both fields live in the same document, combine them into **one `mutateIn`** as in Section 10 for atomicity.

### 12.3. Template Is Not a Superset of the Java SDK

Never assume `withArrayAppendPaths`, `withIncrementPaths`, `withXattrPaths`, or `lookupInById` exist in undocumented Spring Data versions. When SDK-only specs are needed, use raw `Collection.mutateIn` inside an adapter responsible for mapping and auditing.

## 13. Entity Callbacks and Lifecycle Hooks

Spring Data Commons and Spring Data Couchbase provide events/callbacks for tasks like:

- Normalizing fields before conversion/save.
- Computing derived fields.
- Checking invariants.
- Updating audit metadata.
- Running configured integrations on supported persistence paths.

**The raw Java SDK does not execute inside the Spring entity lifecycle.** Rules living exclusively inside callbacks will not run when a service calls `orders.mutateIn(...)` directly.

### 13.1. Real-World Bug Example

Suppose on every `OrderDocument` save, a callback normalizes `trackingCode` to uppercase. If the raw SDK sends `"vn123456"`, the document stores lowercase. `CouchbaseRepository` reads that string back with zero error indicators.

A callback updating `searchText`/`normalizedName` behaves the same way: raw-patching the source field without updating the derived field breaks SQL++ search queries.

### 13.2. Never Treat Callbacks as Business Transactions

Even when a callback runs on a write path, it does not make HTTP calls, message publishes, or writes to other documents atomic with the KV mutation. External effects need transactions, an outbox, or dedicated workflows.

### 13.3. Three Architectural Options

1. **Keep all domain logic in the service:** callbacks stay purely technical, and both repositories and SDK adapters share validators/normalizers.
2. **Restrict SDK patches to independent fields:** any callback-dependent fields go through the entity path.
3. **Move derived/audit fields into one `mutateIn`:** the adapter formats JSON properly and bundles all specs on the document.

Pick one clear policy; never let one caller go through callbacks while another silently skips them.

## 14. Bean Validation Is Not Automatically Invoked by the SDK

An entity may declare:

```java
@NotBlank
@Field("tracking_code")
private String trackingCode;
```

And the project may register a validation listener/callback on entity saves. Raw SDK:

```java
MutateInSpec.upsert(
    "shipping.tracking_code", "");
```

does not run Jakarta Bean Validation / JSR-303 on the entity. Couchbase Server checks whether paths and JSON values are syntactically valid; it **knows nothing** about `@NotBlank` or domain tracking-code regexes.

To prevent invalid data:

- Validate actors and inputs in the service layer.
- Use typed commands or domain methods.
- Convert values through contract-compliant mappers.
- Test API boundaries (HTTP, message consumers, scheduled jobs).
- Block raw paths/values from unauthorized callers.

## 15. `@Version` and CAS After an SDK Mutation

Couchbase CAS is an **opaque server-generated token** tied to the document version. Spring Data maps CAS onto the entity property annotated with `@Version`.

Example:

```java
OrderDocument before = repository.findById(orderId)
    .orElseThrow();

// On this entity, before.version holds the CAS at read time.
// Raw SDK calls underneath do not update before automatically:
MutateInResult mutation = orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.replace(
            "shipping.status", "SHIPPED")
    )
);

long newCas = mutation.cas();
```

After the mutation:

- The server holds a new CAS.
- In-memory `before` still holds the old version and properties from the prior read.
- Repository `save(before)` with optimistic locking configured throws `OptimisticLockingFailureException`.
- Without CAS on full saves, a stale snapshot can overwrite the raw SDK mutation.

### 15.1. Never Increment CAS Manually

`newCas` has type `long`, yet **must never** be used as a monotonic counter or timestamp. Never call `before.setVersion(before.getVersion()+1)`. To get a fresh entity, re-read from the server or handle the new CAS via documented APIs.

### 15.2. When Is CAS Mandatory?

If the rule is "only transition `READY → SHIPPED`," read status and CAS in the same snapshot, validate domain rules, then send a multi-spec mutation with:

```java
MutateInOptions.mutateInOptions()
    .cas(expectedCas);
```

CAS guards only **the document version** and has no idea whether the status transition is legal; the application must validate that beforehand.

### 15.3. Hot Documents Cause High CAS Conflicts

A continuously incrementing `stats.views` counter changes CAS on every view, causing unrelated auditing/shipping workflows to conflict. You can split hot counters into separate documents when eventual consistency is acceptable, trading away joint single-`mutateIn` atomicity.

## 16. Does `@Version` Automatically Audit Raw SDK Patches?

**No.** `@Version` enables optimistic concurrency on supported Spring Data paths and exposes CAS on read. When a raw SDK mutation succeeds, the server assigns a new CAS, yet:

- `@LastModifiedDate` does not run.
- `@LastModifiedBy` does not run.
- `@CreatedDate` is untouched.
- Callbacks and validation do not run.
- Stale in-memory Java entities do not magically receive new fields or versions.

CAS itself carries neither wall-clock time nor trusted actor identity for auditing.

## 17. Metadata Inside the Body, Outside the Body, and in XATTRs

This is one of the easiest areas to confuse:

| Category | Example | How Raw SDK Reads/Writes It |
| --- | --- | --- |
| JSON body property | `shipping.status`, `_class`, `modified_at_ms` | `LookupInSpec.get`, `MutateInSpec.replace/upsert` by JSON path. |
| Outer document key | `order::1001` | Key parameter of `Collection` KV methods. |
| CAS | Version token | `GetResult.cas()` / `LookupInResult.cas()` / `MutateInResult.cas()`. |
| Expiry/TTL | Document expiration time | KV options/metadata APIs, not a default `ttl` JSON path. |
| Durability | Replication/persistence level | `MutateInOptions.durability(...)` and bucket minimum. |
| User XATTR | Library/framework-managed metadata | Subdoc spec with `.xattr()` when authorized. |
| Virtual XATTR | `$document` and read-only macros | Subdoc XATTR lookup per supported API. |
| Spring `@Version` | Java field holding CAS | Converter during entity read/write, not a body JSON version field. |

A JSON body field named `"expiry"` or `"cas"` is merely application data and never alters Couchbase expiry/CAS metadata automatically.

### 17.1. `_class` Is Not Inherently an XATTR

In standard Spring Data Couchbase mapping, `_class` is a **type hint field inside the JSON body**. It is neither an XATTR nor CAS metadata.

If raw SDK code runs `MutateInSpec.remove("_class")`, the framework loses type-mapping metadata; writing the wrong alias breaks subtype materialization on repository reads. Never expose this path to clients.

## 18. XATTRs: A Separate Metadata Namespace from the JSON Body

Couchbase **Extended Attributes (XATTRs)** build on the Sub-document protocol yet live in a namespace separate from the regular JSON body. Couchbase docs position them primarily for library/framework metadata rather than general business fields.

### 18.1. An Application-Controlled XATTR (Illustrative)

```java
orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.upsert(
            "app_meta.last_operation_id", operationId)
            .xattr()
            .createPath()
    )
);
```

Calling `.xattr()` switches the target from the JSON body to an extended attribute. Permissions, namespace naming, protocol limits, and spec ordering must be verified against your SDK/server version. Do not copy-paste `.xattr()` onto all audit fields.

### 18.2. An XATTR and a Body Field in the Same Mutation

The Java SDK can combine XATTR specs and body specs in **one `mutateIn`** when following server Sub-document rules.

```java
orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.upsert(
            "app_meta.last_operation_id", operationId)
            .xattr()
            .createPath(),
        MutateInSpec.replace(
            "shipping.status", "SHIPPED")
    )
);
```

Here, XATTR ordering and spec constraints matter. Even though atomic on the key, another framework or SQL++ consumer will not read XATTRs like normal body properties. Do not use them as a default home for `@LastModifiedBy`.

### 18.3. Virtual XATTRs: Metadata Synthesized on Read

The SDK provides `LookupInMacro.EXPIRY_TIME` to read expiry metadata via an XATTR lookup:

```java
import com.couchbase.client.java.kv.LookupInMacro;
import com.couchbase.client.java.kv.LookupInSpec;
import com.couchbase.client.java.kv.LookupInResult;

LookupInResult metadata = orders.lookupIn(
    orderId,
    List.of(
        LookupInSpec.get(
            LookupInMacro.EXPIRY_TIME).xattr()
    )
);
```

Decode the value per Javadoc/SDK version and note the timestamp format. Virtual XATTRs differ from **user-defined XATTRs**: they are synthesized by the server for reading metadata, not writable application fields.

### 18.4. Do Not Confuse Metadata Visibility with a Security Boundary

XATTRs use dedicated APIs and permissions, yet that does not automatically make them a secure secrets vault or full audit compliance log. RBAC, system/user namespaces, retention, backups, and service permissions remain separate requirements.

## 19. TTL/Expiry When the Raw SDK Patches Part of JSON

Spring Data Couchbase supports expiry policies via `@Document(expiry = ...)` or `expiryExpression` in supporting versions, and durability via `@Document`.

Raw SDK `mutateIn` **does not read `@Document(expiry=...)` on Java entities**. It follows only `MutateInOptions`, bucket policies, and server semantics.

### 19.1. Preserving TTL

```java
orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.replace(
            "shipping.status", "SHIPPED")
    ),
    MutateInOptions.mutateInOptions()
        .preserveExpiry(true)
);
```

`preserveExpiry(true)` is supported starting in Couchbase Server 7.0 per Java SDK documentation. On older servers or different policies, verify actual behavior on your dependencies/server rather than assuming support.

### 19.2. Setting a New TTL

```java
import java.time.Duration;

orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.upsert(
            "shipping.tracking_code", tracking)
    ),
    MutateInOptions.mutateInOptions()
        .expiry(Duration.ofDays(7))
);
```

**Warning:** this is an API example, **not a recommendation to put a 7-day expiry on long-lived orders**. TTL applies to **the entire document**, not only the edited tracking field. If events need a 7-day retention window, store events in separate documents or use a different retention design.

### 19.3. A Path Named `"expires_at"` Is Not TTL

```java
MutateInSpec.upsert(
    "expires_at", "2026-12-01T00:00:00Z");
```

writes a JSON body field. It **does not set server expiry**. If an application uses both this field and TTL metadata, keep them explicitly synchronized and test clock/expiry changes.

## 20. Durability: Framework Policy Does Not Apply Automatically to the Raw SDK

Spring Data can configure durability on entities/Template, such as `@Document(durabilityLevel = ...)` or fluent `withDurability(...)`.

Raw SDK mutation:

```java
orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.replace(
            "shipping.status", "SHIPPED")
    ),
    MutateInOptions.mutateInOptions()
        .durability(DurabilityLevel.MAJORITY)
);
```

Specify `DurabilityLevel` per policy, or accept the default/bucket minimum. Never assume the raw SDK inherits a durability annotation from a Spring Data entity repository.

### 20.1. CAS, Durability, and Expiry Together as Options on One Mutation

```java
MutateInOptions options = MutateInOptions.mutateInOptions()
    .cas(expectedCas)
    .durability(DurabilityLevel.MAJORITY)
    .preserveExpiry(true);
```

These are three **distinct** guarantees:

- CAS: prevents writes based on stale snapshots.
- Durability: requires replication/persistence at the requested level.
- Preserve expiry: retains document lifecycle per policy.

A successful request does not mean SQL++ GSI indexes immediately reflect the new state.

## 21. `schema_version` Is an Application Field, Not CAS

`schema_version` may be the number `2` in JSON. It describes the data contract:

```json
{"schema_version": 2}
```

CAS, by contrast, is an opaque server token. `schema_version` **does not change automatically** when the raw SDK patches a field; CAS **changes** on every successful mutation.

During a V2 → V3 migration, explicitly update `schema_version` in the same mutation when appropriate and protect with CAS. Never store `schema_version` in `@Version`, or use `schema_version` as optimistic locking.

## 22. Query Consistency and GSI After Raw SDK Patches

Raw `mutateIn` by document key does not need GSI to locate the record. Yet if an index includes `shipping.status`, the server must still maintain that index.

```sql
CREATE INDEX ix_orders_status
ON `shop`.`sales`.`orders`(
    shipping.status,
    modified_at_ms
);
```

```sql
SELECT META(o).id AS orderId,
       o.shipping.status,
       o.modified_at_ms,
       o.modified_by
FROM `shop`.`sales`.`orders` AS o
WHERE o.shipping.status = "SHIPPED";
```

If the raw SDK updated `shipping.status` yet forgot `modified_at_ms`:

- Queries filtering by the new status return the record.
- Queries filtering "modified recently" by timestamp miss it.
- An index keyed by audit timestamp still holds the old timestamp because the JSON body **genuinely was not updated**—not due to indexing lag.

### 22.1. Separating Data Bugs from GSI Lag

After mutating:

1. Read raw JSON via KV `get`/`lookupIn`.
2. Verify JSON field names, values, and audit fields.
3. If KV is right while SQL++ misses it, check query scan consistency and index state.
4. Use scan consistency `REQUEST_PLUS` when tests need read-after-write, trading off latency.
5. Run `EXPLAIN` to inspect the query plan and index coverage.

Durability and CAS never substitute for query consistency.

## 23. Spring Data Repository Save After a Raw SDK Patch

Suppose:

```java
OrderDocument snapshot =
    repository.findById(orderId).orElseThrow();

orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.replace(
            "shipping.status", "SHIPPED")
    )
);

// snapshot still holds stale status/version in memory.
repository.save(snapshot);
```

If `@Version` is working properly, `repository.save(snapshot)` is rejected for stale CAS. Never catch `OptimisticLockingFailureException` and resave the stale body with the new CAS: that erases the earlier writer's mutation.

### 23.1. Proper Retry

- Re-read the entity/JSON.
- Inspect domain state and audit fields.
- Re-apply the business decision if still valid.
- Save with the new CAS/`@Version`.
- Stop if business preconditions changed.

### 23.2. Both Write Paths Need One Shared Contract

Especially test when:

- A repository creates an entity with `_class`/type alias.
- The raw SDK updates a nested field.
- The repository reads it back and materializes the right subtype.
- A repository save with the new CAS preserves audit fields.
- SQL++ queries on the path still match.
- TTL and durability policies do not shift unexpectedly.

This is interoperability testing—it cannot be covered merely by mocking `Collection` in unit tests.

## 24. Raw SDK Patches Can Also Skip Derived Fields

Suppose an entity holds:

```json
{
  "profile": {"display_name": "Lan"},
  "search": {
    "display_name_folded": "lan"
  }
}
```

On the `repository.save` path, the app may use a callback or service to compute `search.display_name_folded`. If the raw SDK changes `profile.display_name` to `"Hà"` without updating the derived field, search queries on `display_name_folded` break logically.

**Solution:** identify dependent fields that must update together, encode/normalize consistently, and write them in one `mutateIn`:

```java
orders.mutateIn(
    id,
    List.of(
        MutateInSpec.replace(
            "profile.display_name", newName),
        MutateInSpec.replace(
            "search.display_name_folded", normalized)
    )
);
```

This illustrates the design; `id`, `newName`, and `normalized` must be produced and validated by the service. Never scatter inconsistent normalization rules across multiple adapters.

## 25. Distinct Auditing for HTTP vs. Background Jobs

Applications typically have three command entry points:

| Command Source | Auditor in Spring Data | Auditor with Raw SDK |
| --- | --- | --- |
| HTTP user request | `AuditorAware` reads authenticated principal | Service passes verified actor. |
| Message consumer | Can read context/message identity when configured | Message handler supplies service principal + event ID. |
| Scheduled job | System auditor per policy | Explicit `"scheduler:<job>"` or service identity. |

In reactive pipelines, Spring Data auditing can use `ReactiveAuditorAware` and Reactor context. Yet **raw reactive SDK `Collection.reactive().mutateIn` still never runs auditing**, even inside a `Mono` running in Spring WebFlux.

### 25.1. Never Spoof a User Actor

If a request has no authenticated principal, never write `modified_by="admin"` to avoid null. Pick explicitly:
- Reject the unauthorized action;
- Or record an auditable service identity;
- Or record `"unknown"` per approved policy and emit an alert.

## 26. Reactive SDK: Ensuring Auditing in the Right Mutation

```java
import reactor.core.publisher.Mono;

Mono<MutateInResult> update =
    orders.reactive().mutateIn(
        orderId,
        List.of(
            MutateInSpec.replace(
                "shipping.status", "SHIPPED"),
            MutateInSpec.replace(
                "modified_at_ms", modifiedAtEpochMs),
            MutateInSpec.replace(
                "modified_by", actor)
        ),
        MutateInOptions.mutateInOptions()
            .cas(expectedCas)
            .durability(DurabilityLevel.MAJORITY)
    );
```

A `Mono` starts I/O upon subscription; verify completion and errors. Even when calling the raw SDK inside a Reactor context, **auditing annotations do not fire automatically**.

### 26.1. Never Split Audit Updates Into a Separate `then(...)`

```java
Mono<Void> unsafe = orders.reactive()
    .mutateIn(
        orderId,
        List.of(
            MutateInSpec.replace(
                "shipping.status", "SHIPPED")
        )
    )
    .then(
        orders.reactive().mutateIn(
            orderId,
            List.of(
                MutateInSpec.replace(
                    "modified_by", actor)
            )
        )
    )
    .then();
```

These are **two independent mutations**. If the second fails, status updated while auditing stayed stale. Combine them in one request whenever atomicity is required.

### 26.2. Never Use Unconditional `retry(3)`

If a mutation also contains `increment`, `arrayAppend`, or external effects, an ambiguous timeout can cause retries to double-apply. Use operation IDs, CAS/readback, and proper error classifiers.

## 27. Combining Spring Data Auditing and Raw SDK: Three Strategies

| Strategy | Approach | Pros | Risks |
| --- | --- | --- | --- |
| Repository / Template entity path only | All critical updates flow through verified Spring Data paths | Reuses mapping, auditing, and callbacks | May require full reads/saves; CAS conflicts; Template exposes a spec subset. |
| Raw SDK adapter with explicit auditing | Single `mutateIn` writes business + audit + operation ID | Small payloads, single-document atomicity | Must handle JSON mapping, actor/time, validation, and testing manually. |
| Hybrid by field category | Core domain aggregates use entity path; metrics/tags use SDK | Balances performance and consistency | Easy to drift without a shared storage contract. |

**No single strategy fits every module.** Base your choice on invariants, write frequency, field count, lifecycle hooks, audit criticality, and testability.

### 27.1. Suggested Policy

- Fields tied to money, permissions, or state transitions: prefer domain-validated paths with CAS and explicit auditing.
- Independent fields like view counts: SDK `increment` works well with a separate audit policy.
- Fields with complex custom converters: avoid raw SDK patches unless mappers are standardized.
- Schema migrations: versioned, CAS-guarded, with readback; never mix old and new types.
- All paths: whitelist strictly; never accept raw paths from clients.

## 28. Drift Symptoms and Diagnostics Table

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| Repository reads `trackingCode=null` after successful SDK mutate | SDK wrote `trackingCode` instead of JSON `tracking_code` | Inspect raw JSON and `@Field`. |
| Audit timestamp stays stale | SDK bypassed `@LastModifiedDate` handler | Compare raw `modified_at_ms` before/after. |
| Wrong audit actor | Adapter trusted input or used wrong service identity | Check security context and audit policy. |
| Repository save hits stale conflict | CAS changed after SDK mutation | Compare entity `@Version` vs. SDK `result.cas()`. |
| Entity materializes wrong subtype | `_class`/alias removed or overwritten | Check raw type hint and mapping config. |
| Wrong date/time parsed | SDK wrote ISO string while converter expects number | Check raw type, timezone, and unit. |
| Money loses precision | SDK sent float/number outside contract | Verify converter, scale, and decimal format. |
| Derived search field stale | Callback did not run | Compare source vs. normalized fields. |
| Document expires unexpectedly | SDK expiry options differed from `@Document` | Check expiry metadata and options. |
| SDK write lacks expected durability | SDK does not read `@Document(durability)` | Check options and bucket minimum durability. |
| SQL++ does not see changes | GSI lag or scan consistency too weak | KV read, index state, `EXPLAIN`. |
| SQL++ shows new status with old audit | Body audit fields were not patched | Inspect raw JSON; do not blame GSI alone. |
| XATTR invisible in JSON body | XATTR lives in a separate namespace | Lookup with `.xattr()`. |
| `@Version` JSON lacks `version` field | CAS is server metadata | Inspect `GetResult`/`LookupInResult.cas()`. |
| History contains duplicate events | Retried non-idempotent mutation after timeout | Operation ID, readback, idempotency. |

## 29. A Typed Adapter Constraining Raw SDK Access

```java
public interface OrderShippingPort {
    long markShipped(
        String orderId,
        String trackingCode,
        String operationId,
        String actor,
        long expectedCas
    );
}
```

Illustrative implementation:

```java
import java.time.Clock;
import java.util.List;
import java.util.Objects;

import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.MutateInOptions;
import com.couchbase.client.java.kv.MutateInResult;
import com.couchbase.client.java.kv.MutateInSpec;
import com.couchbase.client.core.msg.kv.DurabilityLevel;

public final class OrderShippingGateway
        implements OrderShippingPort {

    private final Collection orders;
    private final Clock clock;

    public OrderShippingGateway(
            Collection orders, Clock clock) {
        this.orders = Objects.requireNonNull(orders);
        this.clock = Objects.requireNonNull(clock);
    }

    @Override
    public long markShipped(
            String orderId,
            String trackingCode,
            String operationId,
            String actor,
            long expectedCas) {

        if (trackingCode == null ||
            trackingCode.isBlank()) {
            throw new IllegalArgumentException(
                "Tracking code is required");
        }

        if (operationId == null ||
            operationId.isBlank()) {
            throw new IllegalArgumentException(
                "Operation ID is required");
        }

        if (actor == null || actor.isBlank()) {
            throw new IllegalArgumentException(
                "Trusted actor is required");
        }

        long nowMs = clock.millis();

        JsonObject event = JsonObject.create()
            .put("event_id", operationId)
            .put("type", "SHIPPED")
            .put("at_ms", nowMs)
            .put("actor", actor);

        MutateInResult r = orders.mutateIn(
            orderId,
            List.of(
                MutateInSpec.replace(
                    "shipping.status", "SHIPPED"),
                MutateInSpec.upsert(
                    "shipping.tracking_code",
                    trackingCode),
                MutateInSpec.replace(
                    "modified_at_ms", nowMs),
                MutateInSpec.replace(
                    "modified_by", actor),
                MutateInSpec.upsert(
                    "last_operation_id", operationId),
                MutateInSpec.arrayAppend(
                    "history", List.of(event))
            ),
            MutateInOptions.mutateInOptions()
                .cas(expectedCas)
                .durability(DurabilityLevel.MAJORITY)
                .preserveExpiry(true)
        );

        return r.cas();
    }
}
```

**Limitations of this example:** it does not fetch expected CAS itself, check state transitions, or implement authorization/idempotency reconciliation. The calling service must read the snapshot, verify `status=READY`, confirm actor authorization and operation non-duplication, and then invoke the gateway with the current CAS. Never expose this implementation as a standalone API permitting arbitrary callers to write `SHIPPED`.

### 29.1. Why Never Pass Raw Paths?

An API shaped like:

```java
patch(String key, String userPath, Object userValue);
```

lets clients alter `_class`, `created_by`, `roles`, `price_minor`, `schema_version`, or inject rogue fields. A typed gateway permits only reviewed operations.

### 29.2. Do Not Treat Event IDs as Automatic Exactly-Once

If the first request committed and lost its response, retrying appends the event and updates audit fields again. CAS and `last_operation_id` help reconciliation, yet a "last" marker can be overwritten by another command. For long-lived or multi-document exactly-once guarantees, use a ledger/idempotency store, transactions, or reconciliation per business contract.

## 30. Testing: Three Layers to Verify

### 30.1. Unit Tests for Mapping/Adapter Logic

Mock `Clock` and the actor source to test:

- Correct string normalization.
- Correct timestamp units and timezones.
- Converters invoked explicitly in adapters where required.
- No paths built outside the whitelist.
- CAS/durability/expiry options configured accurately.
- Raw SDK never called when authorization/validation fails.

Unit tests alone cannot verify Couchbase JSON path traversal or server CAS semantics.

### 30.2. Integration Tests Against Real Couchbase

Use an isolated test bucket/scope/collection such as `shop_test.sales.orders`. Seed fixtures compatible with repository mapping before patching via the SDK.

### 30.3. Cross-Path Contract Tests

Essential workflow:

1. Repository saves a new entity with auditing.
2. SDK `get` reads raw JSON.
3. SDK patches the exact nested paths and explicit audit fields.
4. Repository reads back the entity.
5. SQL++ queries verify indexes, paths, and consistency.
6. Attempt saving the stale entity via repository to verify optimistic locking.
7. Verify TTL and durability policies.
8. Verify type hints and `schema_version` remain intact.

Never stop at asserting `mutateIn` returned success.

## 31. Fixtures and Test Setup

Use key `order::subdoc::test-010` in an isolated test collection:

```java
import com.couchbase.client.java.json.JsonArray;
import com.couchbase.client.java.json.JsonObject;

String testId = "order::subdoc::test-010";

JsonObject fixture = JsonObject.create()
    .put("_class", "order-document")
    .put("schema_version", 2)
    .put("customer_id", "customer::42")
    .put("shipping", JsonObject.create()
        .put("status", "READY")
        .put("tracking_code", "")
        .put("carrier", "VN-EXPRESS"))
    .put("created_at_ms", 1795104000000L)
    .put("created_by", "checkout-service")
    .put("modified_at_ms", 1795104000000L)
    .put("modified_by", "checkout-service")
    .put("last_operation_id", "")
    .put("history", JsonArray.create());

orders.insert(testId, fixture);
```

**Important:** `_class="order-document"` works as a type alias only if the test's mapping configuration defines that matching alias. To verify auditing end-to-end, create the fixture **via repository `save`** in a separate test instead of only inserting raw JSON. Use unique keys per test and clean up so tests do not mutate each other's state.

## 32. Testing That an SDK Patch **Does Not** Auto-Update Auditing

1. Seed a fixture with `modified_at_ms = T0` and `modified_by = "checkout-service"`.
2. Send only one spec:

```java
orders.mutateIn(
    testId,
    List.of(
        MutateInSpec.replace(
            "shipping.status", "SHIPPED")
    )
);
```

3. Read the raw body.
4. Assert the new status, `modified_at_ms == T0`, and `modified_by` unchanged.
5. Read the entity if fixture/mapping match.

This tests **the raw SDK bypassing auditing**—not a desired business outcome. Once verified, test the proper adapter with explicit auditing.

## 33. Testing a Patch Including Both Auditing and CAS

Initialize a fresh fixture; capture CAS:

```java
LookupInResult before = orders.lookupIn(
    testId,
    List.of(
        LookupInSpec.get("shipping.status")
    )
);

String state = before.contentAs(0, String.class);
long cas = before.cas();
assert "READY".equals(state);
```

Send mutation:

```java
long modifiedAt = 1795593600000L;

MutateInResult updated = orders.mutateIn(
    testId,
    List.of(
        MutateInSpec.replace(
            "shipping.status", "SHIPPED"),
        MutateInSpec.replace(
            "modified_at_ms", modifiedAt),
        MutateInSpec.replace(
            "modified_by", "shipping-service")
    ),
    MutateInOptions.mutateInOptions()
        .cas(cas)
);

long casAfter = updated.cas();
assert casAfter != 0L;
```

Read back raw JSON and assert **all three fields updated**. If entity timestamp mapping uses `Long` epoch milliseconds, verify compatibility via a repository read. Never assert `casAfter > cas` because CAS is an opaque token, not a monotonically increasing sequence.

## 34. Testing Atomic Failure Prevents Audit Drift

On a fixture with `modified_at_ms`, send:

```java
orders.mutateIn(
    testId,
    List.of(
        MutateInSpec.replace(
            "shipping.status", "SHIPPED"),
        MutateInSpec.replace(
            "modified_at_ms", modifiedAt),
        MutateInSpec.insert(
            "modified_by", "bad-duplicate")
    )
);
```

`insert("modified_by",...)` fails because the field already exists. Catch the exception and read back:

- `shipping.status` remains `READY`.
- `modified_at_ms` remains `T0`.
- `modified_by` keeps its original value.

This atomicity test matters more than merely asserting the API throws. A multi-spec `mutateIn` is atomic on **one document**, without automatically spanning other documents.

## 35. Testing Mapping Aliases, Converters, and Type Hints

Create three scenarios:

1. **Right name:** SDK replaces `shipping.tracking_code`; repository reads the new `trackingCode`.
2. **Wrong name:** SDK upserts `shipping.trackingCode`; raw JSON gains a new field while repository still reads the old storage field.
3. **Wrong type hint:** on a separate fixture, set `_class` to an invalid alias and inspect the reader/mapping error.

If a custom converter stores `Money` as a string, try patching nested path `money.amount_minor` via the raw SDK and confirm the type/path failure. Never "fix" it with `createPath()`; tests exist to catch storage-contract drift.

## 36. Testing TTL, Durability, and XATTRs

### 36.1. TTL

- Create a test document with an expiry.
- Mutate with `preserveExpiry(true)` on a supporting server.
- Inspect the virtual expiry XATTR or appropriate metadata API.
- Confirm TTL matches policy.
- Test `expiry(Duration)` separately to observe when TTL updates.
- Never apply short TTLs to real order records in production tests.

### 36.2. Durability

- Send a raw SDK mutation with `DurabilityLevel.MAJORITY` when cluster topology permits.
- Verify success or expected cluster error.
- Compare against entity/Template policies; **never** assume the raw SDK inherits them automatically.
- Never silently downgrade durability when replicas are unavailable.

### 36.3. XATTR

- Write a test user XATTR via `.xattr().createPath()`.
- Read it back via `LookupInSpec.get(...).xattr()`.
- Confirm the XATTR does not appear as a regular JSON body field.
- Do not use XATTRs when business logic simply needs standard JSON audit fields.

## 37. Testing Stale CAS After an SDK Mutation

1. Repository loads entity `E1` at version/CAS `C1`.
2. Raw SDK `mutateIn` updates status and audit fields, yielding CAS `C2`.
3. Repository `save(E1)` with optimistic locking detects the stale version.
4. Re-read the entity and confirm the updated status and audit fields were not overwritten.
5. For retries, re-read domain state and apply the command if still valid.

If the test still overwrites cleanly, inspect `@Version` and the actual save path instead of concluding CAS is ineffective.

## 38. Testing Reactive Flows and Event Callbacks

### 38.1. Raw Reactive SDK

```java
import reactor.test.StepVerifier;

StepVerifier.create(
    orders.reactive().mutateIn(
        testId,
        List.of(
            MutateInSpec.replace(
                "shipping.status", "SHIPPED")
        )
    )
)
.assertNext(result -> {
    assert result.cas() != 0L;
})
.verifyComplete();
```

Then read raw audit fields and assert **they did not change automatically**. Never call `Mono.block()` on an event-loop thread.

### 38.2. Spring Data Reactive Entity Path

In a separate test, use `ReactiveCouchbaseRepository.save(entity)` or `ReactiveCouchbaseTemplate` with `ReactiveAuditorAware` configured. Verify callback/auditing behavior via raw JSON rather than inferring it merely from `Mono` completion.

When comparing both paths, document exact SDK and Spring Data versions, configuration, entity aliases/converters, test fixtures, and actor contexts.

## 39. Production-Readiness Test Matrix

| Case | API | Expectation |
| --- | --- | --- |
| Entity create + audit | Repository save | Created/modified fields match auditing config. |
| Raw SDK status-only patch | `mutateIn` | Status updates; audit fields **stay unchanged**. |
| Raw SDK business + audit patch | Single `mutateIn` | All fields update atomically. |
| One failing spec | Multi-spec `mutateIn` | No partial commit; no audit drift. |
| Java property alias | `@Field` + SDK | SDK must use stored JSON name. |
| Custom converter | Entity vs. raw SDK | JSON values/types match storage contract. |
| Date epoch unit | `Long` audited field | Never mix seconds and milliseconds. |
| Timezone | `Instant` conversion | Consistent JSON representation/offset. |
| Type hint | `_class` / `@TypeAlias` | Entity materializes right subtype. |
| Metadata ID | `@Id` / key | Correct key routing; never assume ID is a body field by default. |
| `@Version` | Repository read/save | Server CAS mapped; optimistic conflicts trigger. |
| CAS after SDK | SDK mutate | Old entity is stale; not synced in memory. |
| `schema_version` | JSON field | Does not change automatically when CAS changes. |
| Created fields | Raw update | Creation metadata never overwritten. |
| Last-modified fields | Raw update | Explicitly set from trusted actor and clock. |
| Callback normalization | Repo vs. SDK | SDK skips callbacks; derived fields kept in sync. |
| Bean Validation | Raw SDK | Service validation runs before mutation. |
| Expiry | `preserveExpiry` / `expiry` | Follows lifecycle policy without reading `@Document`. |
| Durability | SDK options | Follows request options and bucket minimum. |
| XATTR | `.xattr()` | Separate from JSON body; right permissions and namespace. |
| SQL++ | Query by status/audit | Appropriate indexes and scan consistency. |
| Async/reactive | SDK variants | Accurate error/completion signals; no auto-auditing. |
| Ambiguous timeout | Non-idempotent specs | Reconciliation; no blind retry. |
| Security | Client-supplied JSON paths | Whitelisted; sensitive metadata rejected. |
| Multi-document | Order + inventory | Never expect one `mutateIn` to span keys atomically. |

## 40. Hands-on Exercises

### Exercise 1 — Two Write Paths, One Document

Create an entity via repository and read its raw JSON. Update status via SDK `mutateIn`, then read the entity back. List everything the framework did on the repository path that the SDK skipped.

### Exercise 2 — `@Field` and Raw JSON Names

Create property `trackingCode` with `@Field("tracking_code")`. Test SDK `replace` with the exact JSON path vs. `upsert` with camelCase. Compare raw JSON and entity readback to spot the stray field.

### Exercise 3 — Audit Timestamps and Actors

Enable `@EnableCouchbaseAuditing` with `@Version` and `AuditorAware`. Create an entity via repository and inspect auditing fields. Patch a business field via raw SDK and observe timestamps/actors remain stale. Then write a single `mutateIn` updating both business and audit fields.

### Exercise 4 — Epoch vs. ISO Conversion

Model `modified_at_ms` as epoch milliseconds and verify Spring Data `Long`. On another fixture, store an ISO string; observe which reader/converter fails and compare timezones. Never migrate legacy data without versioning.

### Exercise 5 — CAS Interoperability

Repository reads entity at CAS `C1`; raw SDK patch produces `C2`. Attempt saving the stale entity and verify optimistic locking. Implement a load–validate–save retry instead of manually incrementing CAS.

### Exercise 6 — Derived Field Callbacks

Design `display_name` and normalized `search_name` maintained by a service/callback. Edit via repository and then via SDK; check whether the derived field drifts. Update the adapter to bundle both fields in one mutation.

### Exercise 7 — `_class` and `@TypeAlias`

Create a subtype/alias recognized by Spring Data mapping and inspect raw `_class`. On an isolated test fixture, delete or alter the alias and observe the impact on entity materialization. Explain why metadata paths must be blocked from clients.

### Exercise 8 — TTL and `@Document(expiry)`

Create a document with an expiry defined by Spring Data. Patch with raw SDK `preserveExpiry(true)`, then test `expiry(Duration)` separately. Inspect metadata and retention.

### Exercise 9 — Durability and Policy

Write the same data via Template with durability configured and via raw SDK with `MutateInOptions.durability(...)`. Distinguish framework defaults from bucket minimums; never lower policies just because a cluster hits an outage.

### Exercise 10 — XATTRs

Write a user XATTR in a test collection, read it with `LookupInSpec.get(...).xattr()`, and confirm the raw body lacks that field. Distinguish XATTRs from `_class`, `schema_version`, and CAS.

### Exercise 11 — SQL++ Audit Drift

Create an index covering status and modified timestamp. Patch only status via raw SDK; query by the new status and observe the stale timestamp. Fix the adapter to write auditing in the same mutation and check query consistency.

### Exercise 12 — Reactive Auditing

Compare reactive repository `save` using `ReactiveAuditorAware` against raw `orders.reactive().mutateIn`. Use `StepVerifier` to inspect completion, errors, and audit field readback.

### Exercise 13 — Timeout and Idempotency

Combine status, audit, counter, and event append in one CAS-guarded mutation. Simulate a lost response after commit. Build reconciliation by operation ID to prevent double increments/appends and stale/wrong audit actors on retries.

### Exercise 14 — V1/V2 Mapping Migration

V1 stores `modifiedAt` as ISO and `trackingCode` at root; V2 stores numeric `modified_at_ms` and `shipping.tracking_code`. Design a migration using `schema_version`, CAS, multi-spec mutations, and three-way readback across SDK, repository, and SQL++.

### Self-Check Questions

1. Why does raw SDK `mutateIn` not automatically trigger Spring Data auditing?
2. How does Spring Data `@Field` differ from raw SDK JSON paths?
3. Can `trackingCode` and `tracking_code` coexist in the same JSON document?
4. Why is `upsert` with a misspelled field name more dangerous than `replace` with a misspelled name?
5. Is `MappingCouchbaseConverter` automatically invoked by `Collection.mutateIn`?
6. Is a Java `Instant` always stored as an ISO string?
7. Why do `BigDecimal`/money custom converters require representation tests?
8. What risk arises if the SDK writes plaintext into a field encrypted by a Spring Data converter?
9. What distinct purposes do `@CreatedDate` and `@LastModifiedDate` serve?
10. Where do `@CreatedBy` and `@LastModifiedBy` obtain actors when Spring auditing is enabled?
11. Why do raw SDK updates not automatically enforce `@NotBlank` or Bean Validation?
12. Do normalizing entity callbacks run during raw SDK patches?
13. When must derived fields be updated in the same mutation?
14. How does server CAS differ from `schema_version`?
15. Is `@Version` stored as a body field named `version` by default?
16. After a raw SDK mutation, does an already-loaded Java entity refresh its version automatically?
17. Why can a full repository `save` fail with optimistic locking after an SDK patch?
18. Is a CAS mismatch a signal to immediately `upsert` again?
19. How do you update status, modified timestamp, and modified actor atomically?
20. Why should `created_at_ms` not be overwritten whenever status changes?
21. Is `_class` a body field or an XATTR in standard Spring Data mapping?
22. Are XATTRs the default store for business audit logs?
23. How do virtual XATTRs differ from user XATTRs?
24. Why does writing a JSON field `expires_at` not set Couchbase TTL?
25. Does `@Document(expiry=...)` automatically affect raw SDK mutations?
26. Which policy does `preserveExpiry(true)` maintain?
27. Does Template durability configuration apply automatically to raw SDK `MutateInOptions`?
28. Why might a SQL++ query immediately after a mutation omit the row?
29. When raw JSON shows the new status yet a stale audit timestamp, should you blame GSI alone?
30. Does a raw SDK `Mono` inside Spring WebFlux automatically invoke `ReactiveAuditorAware`?
31. Why is chaining `then` between a business mutation and an audit mutation not atomic?
32. What risk arises when retrying `arrayAppend`/`increment` after a timeout?
33. When a transaction must span multiple documents, is a single `mutateIn` enough?
34. Which fields must HTTP clients never be allowed to select via raw JSON paths?
35. When should you prefer repository `save` over an SDK patch?
36. What must an integration contract test across SDK, Repository, and SQL++ verify?
37. How does injecting `Clock` make auditing tests deterministic?
38. Why are client-supplied actor strings untrustworthy for auditing?
39. How can a converter error surface after a successful SDK mutation?
40. Should `modified_at_ms` be treated as immutable historical proof?

## 41. References

- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Document`, `@Field`, `@Version`, auditing, expiry, durability, and custom converters.
- [Spring Data Couchbase — Template & Direct Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): `mutateInById`, path mutations, CAS, fluent API, and SDK access.
- [Spring Data Commons — Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html): `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, `@LastModifiedBy`, and `AuditorAware`.
- [Spring Data Commons — Entity Callbacks](https://docs.spring.io/spring-data/commons/reference/entity-callbacks.html): lifecycle callbacks and execution boundaries on persistence operations.
- [Spring Data Commons — Custom Conversions](https://docs.spring.io/spring-data/commons/reference/custom-conversions.html): data types and custom converters.
- [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): `lookupIn`, `mutateIn`, atomic multi-spec, XATTRs, and CAS.
- [Couchbase Java SDK — XATTR and Virtual XATTR](https://docs.couchbase.com/java-sdk/current/concept-docs/xattr.html): metadata namespaces, `.xattr()`, and virtual macros.
- [Couchbase Java SDK — MutateInOptions](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/MutateInOptions.html): CAS, TTL, durability, and preserve expiry.
- [Couchbase Java SDK — Concurrent Document Mutations](https://docs.couchbase.com/java-sdk/current/howtos/concurrent-document-mutations.html): optimistic concurrency and CAS.
- [Couchbase Java SDK — Durability](https://docs.couchbase.com/java-sdk/current/concept-docs/data-durability-acid-transactions.html): Durable Writes and durability levels.
- [Couchbase Server — CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html): GSI and indexing by paths.
- [Couchbase Server — SQL++ UPDATE](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/update.html): contrasting query updates with KV Sub-document.

> **Conclusion:** Raw `Collection.mutateIn` is a powerful tool for modifying JSON slices, yet it **does not automatically run Spring Data mapping, custom conversions, auditing, Bean Validation, or entity lifecycle callbacks**. To keep data trustworthy, establish a **JSON storage contract**, write business and audit fields inside **the same atomic mutation** when needed, manage `@Version`/CAS, TTL, durability, and `_class`/XATTRs, and test across **SDK, repository, and SQL++**. A server-acknowledged mutation guarantees only that the server accepted the sent JSON paths; business correctness and auditing remain the application design's responsibility.
