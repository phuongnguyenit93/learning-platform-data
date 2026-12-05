# Keeping Encoding, TTL, CAS, and Mapping Consistent Across Combined APIs

In a **Spring Data Couchbase** application, the same document might be created by `CouchbaseRepository`, read via `CouchbaseTemplate`, updated on one field with **Couchbase Java SDK KV**, filtered by SQL++, or processed by a reactive job. Every API may target the **same bucket/scope/collection**, yet that does not mean they share all data conversion rules, lifetimes, concurrency controls, and Spring callbacks.

A seemingly simple change—switching from `repository.save(session)` to `collection.upsert(id, json)` for optimization—can introduce four subtle bugs:

- **Wrong encoding/serialization:** JSON field `user_id` gets written as `userId`, or JSON is stored under a **non-JSON common flag** so SQL++ queries no longer see it as expected.
- **Wrong TTL:** a session document expiring in 30 minutes loses its expiration after `replace`/`upsert` and lives far longer than intended.
- **Lost optimistic locking:** raw SDK code overwrites a document without passing CAS while the Spring entity relies on `@Version`.
- **Wrong mapping:** custom converters, type discriminators, auditing, or field-level encryption run only on the Spring Data path, never automatically inside raw SDK calls.

This lesson belongs to the **Extending with the SDK** chapter of the **SPRING_DATA_COUCHBASE** module: building a Couchbase access layer with document mapping, Repository, `CouchbaseTemplate`, and SQL++; and designing buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs for performance, consistency, and operability.

> **Foundational Principle:** Combining APIs in the persistence layer must preserve **a single document contract**: *keyspace + document key + schema/encoding + TTL policy + CAS policy + security + lifecycle*. Direct SDK calls give low-level control, **not automatic inheritance of Spring Data's metadata, converters, annotations, and callbacks**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the boundaries between `CouchbaseRepository`, `CouchbaseTemplate`, Java SDK KV, SQL++, and reactive APIs.
2. Distinguish **encoding/serialization/transcoding** from **encryption**; understand Couchbase **JSON common flags**.
3. Verify compatibility between SDK `JsonSerializer`/`Transcoder` and Spring Data `CouchbaseConverter`, `@Field`, type keys, custom conversions, and auditing.
4. Explain where **document key, CAS, and expiry** live: KV metadata rather than JSON properties auto-populated by the SDK.
5. Use `GetResult.cas()` and `replaceOptions().cas(...)` so optimistic locking is preserved when using the SDK.
6. Use `getOptions().withExpiry(true)` and `replaceOptions().preserveExpiry(true)` to control TTL intentionally.
7. Understand `@Expiry`/`@Document(expiry=...)`, bucket/collection `maxExpiry`, and how direct SDK calls can bypass Spring rules.
8. Avoid overwrites from partial SQL++ projections or raw SDK upserts missing metadata/JSON fields.
9. Analyze pitfalls in SQL++ DML, sub-document updates, Search/Analytics read paths, and transaction contexts.
10. Design a schema contract, compatibility adapter, migration, and **bidirectional Spring ↔ SDK** integration tests.
11. Define security encryption boundaries, key rotation, and fields that must stay out of Search indexes and logs.
12. Build a code review and observability checklist for mixed-API persistence.

## 2. One Document, Multiple Paths

~~~text
Application service
    |
    +-- Repository.save / findById
    |       |
    |   Spring converter + entity lifecycle
    |       |
    +-- CouchbaseTemplate operations
    |       |
    |   Spring mapping/converters per operation
    |       |
    +-- SDK Collection.get / replace / mutateIn
    |       |
    |   SDK serializer/transcoder + KV options
    |       |
    +-- SDK Cluster.query (SQL++)
    |       |
    |   Query Service + GSI, SQL++ result shape
    |       |
    +-- SDK reactive().get / replace
            |
        Publisher orchestration
            |
            v
       Bucket / Scope / Collection
            |
            +-- JSON body / common flags
            +-- document key / CAS / expiry metadata
~~~

The diagram highlights **different execution paths**, not separate copies of data per API. In practice, SQL++ goes through the Query Service and indexes and can lag behind GSI updates; KV GET by key reads the active document. Reactive is a non-blocking client execution model—it **does not change mutation consistency**.

Formatting and lifecycle rules must be documented as an explicit contract so every path behaves equivalently where required.

## 3. Running Problem: Session with TTL and CAS

Suppose the system stores login sessions in:

~~~text
Bucket:       shop
Scope:        auth
Collection:   sessions
Document ID:  session::tenant-01::s-123
~~~

This is sensitive data: a session must expire per policy, belong strictly to one tenant, and never allow concurrent edits to overwrite each other blindly.

Illustrative Spring Data entity:

~~~java
import java.time.Instant;
import java.util.concurrent.TimeUnit;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Expiry;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("auth")
@Collection("sessions")
@Expiry(expiry = 30, expiryUnit = TimeUnit.MINUTES)
public class SessionEntity {

    @Id
    private String id;

    @Version
    private Long version;

    private String tenantId;

    @Field("user_id")
    private String userId;

    @Field("last_seen_at")
    private Instant lastSeenAt;

    private boolean revoked;

    // Constructor and getters/setters matching Spring Data.
}
~~~

Example JSON fields (shape illustration only; actual `Instant` representation depends on your active converter/serializer):

~~~json
{
  "_class": "com.example.auth.SessionEntity",
  "tenantId": "tenant-01",
  "user_id": "user::42",
  "last_seen_at": "2026-11-25T03:00:00Z",
  "revoked": false
}
~~~

Notes:

- `@Id` sets the KV storage key; an `id` field need not appear inside the JSON body.
- `@Version` uses server-managed CAS, not an independently incremented `version` JSON field.
- `@Field("user_id")` renames the stored field; raw SDK code must use the actual JSON name.
- Spring Data by default may store a type discriminator `_class`; check exact key/value against converter configuration.
- `@Expiry` configures expiry on the Spring Data path; it does not apply automatically to raw SDK mutations.
- CAS and expiration time live in **metadata outside the JSON body**.
- The Java class and package shown in `_class` are illustrative only, not universal defaults.

## 4. Risk Matrix When Mixing APIs

| Property | Spring Repository/Template | Direct SDK KV | Risk When Mixed |
| --- | --- | --- | --- |
| Field mapping | `@Field`, custom conversions | Configured JSON keys/serializer | Writing wrong field names or types |
| Type metadata | Converter / type key | Does not auto-add discriminator | Repository queries or mapping break |
| Auditing | Configured callbacks/auditors | Does not auto-run Spring callbacks | Missing created/modified audit fields |
| TTL | `@Expiry`/`@Document` and operation policies | `expiry`/`preserveExpiry`/default behavior | Document lives too long or expires prematurely |
| CAS | `@Version` via converter | `GetResult.cas()` and KV options | Lost updates if raw upsert is used |
| Document ID | `@Id` / ID generation | Explicitly passed key | Reading/writing wrong key or keyspace |
| Binary/JSON | Spring entity mapping | `Transcoder` + common flags | SQL++/Search fail to see JSON |
| Encryption | Can integrate custom converters/crypto | Must be configured separately | Writing plaintext or failing to decrypt |
| Security | Service validation + data access | Also needs service validation | Tenant/cross-keyspace leaks |
| Reactive | Spring reactive repository/template | `ReactiveCollection` | Differing mappings despite both being non-blocking |

Never pick an API solely because it can execute `get`/`save`. Compatibility requires **bidirectional read-write interoperability** while preserving invariants regardless of which path mutates data.

## 5. Two Meanings of "Encoding/Encryption" to Keep Distinct

In this lesson:

1. **Encoding/serialization/transcoding**: converting Java objects to JSON/bytes and back, covering UTF-8, field naming, Jackson, and SDK common flags.
2. **Encryption (cryptographic security)**: transforming data into ciphertext using cryptographic algorithms and keys for confidentiality, including client-side field encryption, TLS, and encryption at rest.

These operations are completely different:

~~~text
Java entity
    |
    | Spring mapping / SDK serializer
    v
JSON logical fields
    |
    | Optional field-level encryption
    v
JSON with encrypted field(s)
    |
    | SDK transcoder
    v
bytes + common flags
    |
    | TLS over network; server encryption-at-rest if configured
    v
Couchbase stored document
~~~

**JSON encoding is not encryption**; a Base64-encoded field is still unprotected. Conversely, TLS and encryption at rest do not make JSON fields automatically align with Spring's `@Field`/converters.

Each rule needs its own owner and tests.

## 6. JSON Common Flags: Why Bytes Alone Are Not Enough

Couchbase stores document bodies alongside metadata such as CAS, expiry, and **common flags**. In the Java SDK:

- `JsonTranscoder` defaults to `DefaultJsonSerializer`, serializing Java objects into JSON bytes and tagging the **JSON common flag**.
- `RawJsonTranscoder` passes raw JSON `String`/`byte[]` through while **still tagging JSON**.
- `RawStringTranscoder` stores strings as non-JSON strings.
- `RawBinaryTranscoder` stores raw bytes as binary.
- Depending on flags, SQL++/indexes may not treat a document as a JSON object.

Dangerous example:

~~~java
// This is a JSON-looking String at the application level.
String jsonText = "{\"tenantId\":\"tenant-01\"}";

// Never choose RawStringTranscoder when intending to store a JSON document
// that SQL++ needs to query on the tenantId field.
collection.upsert(
        id,
        jsonText,
        upsertOptions().transcoder(
                RawStringTranscoder.INSTANCE));
~~~

A raw string is **non-JSON data** in terms of flags, even if the bytes contain curly braces. A JSON body tagged with wrong flags breaks reads, queries, and mappings.

Rule: define **valid document types** (JSON object, JSON array, scalar, or binary) and enforce the same convention across every API.

## 7. Using `JsonTranscoder` and `RawJsonTranscoder` Properly

Default SDK behavior fits when passing `JsonObject` or POJOs:

~~~java
JsonObject body = JsonObject.create()
        .put("tenantId", "tenant-01")
        .put("user_id", "user::42")
        .put("revoked", false);

collection.upsert(id, body);
~~~

When you already have valid JSON text from a dedicated serializer:

~~~java
import com.couchbase.client.java.codec.RawJsonTranscoder;
import static com.couchbase.client.java.kv.UpsertOptions.upsertOptions;

String rawJson = """
    {
      "tenantId": "tenant-01",
      "user_id": "user::42",
      "revoked": false
    }
    """;

collection.upsert(
        id,
        rawJson,
        upsertOptions()
                .transcoder(RawJsonTranscoder.INSTANCE));
~~~

With `RawJsonTranscoder`, the SDK **does not parse or validate JSON against domain schemas**; the caller is responsible for valid JSON and schema conformance. If you pass a Java `String` to the default `JsonTranscoder`, the serializer may store it as a **JSON string scalar** instead of the intended JSON object.

**Never take an untrusted payload and pass it straight through merely because the class name contains "Json."** Validate schema, length, and security before writing.

## 8. Custom Jackson in the SDK Does Not Replace Spring Data Converters

The Couchbase SDK allows replacing `JsonSerializer`, for example to support Java Time or naming strategies. Yet Spring Data Couchbase maintains its **own entity mapping layer**:

| Concern | Primary Owner |
| --- | --- |
| Java POJO ↔ JSON bytes via raw SDK | SDK `JsonSerializer` |
| JSON/string/binary flag selection | SDK `Transcoder` |
| `@Field`, type hints, `@Version` | Spring Data `CouchbaseConverter` |
| `@CreatedDate`/`@LastModifiedDate` | Enabled Spring auditing/callbacks |
| ID tokenization / tenant prefixes | Application / key generator |
| Domain invariant checks | Application / domain service |
| Cryptographic field conversion | Project-defined crypto pipeline |

If a Spring entity uses `@Field("user_id")` while raw SDK serializes a POJO with property `userId`, the stored payload becomes:

~~~json
{
  "tenantId": "tenant-01",
  "userId": "user::42",
  "revoked": false
}
~~~

Whereas Repository expects:

~~~json
{
  "tenantId": "tenant-01",
  "user_id": "user::42",
  "revoked": false
}
~~~

Both JSON objects are valid, yet **not equivalent**. SQL++ predicates on `user_id` will miss documents written via raw SDK.

## 9. Type Discriminator `_class` and Schema Version

Spring Data Couchbase may default to using `_class` as a type key. That field name can be customized; never hard-code it across microservices without checking mapping configuration.

Document written by Repository:

~~~json
{
  "_class": "com.example.auth.SessionEntity",
  "tenantId": "tenant-01",
  "user_id": "user::42",
  "revoked": false
}
~~~

A raw SDK insert writing only:

~~~json
{
  "tenantId": "tenant-01",
  "user_id": "user::42",
  "revoked": false
}
~~~

can break Spring Repository generated queries that rely on the discriminator, or prevent converters from instantiating polymorphic subtypes. Do not assume raw JSON is always rejected without `_class`: behavior depends on repository/query mapping, polymorphism, and version.

### Contracts Should Separate Two Concepts

- **Spring type hint** (e.g., `_class`): serves converter/object mapping.
- **Domain `schemaVersion`** (e.g., `schemaVersion: 2`): serves business schema migrations and compatibility.

The two fields do not replace each other. Renaming a Java package or class can require migrating type hints. Evolving document fields uses `schemaVersion` for V1/V2 handling without coupling to class FQNs.

Never invent a fake `_class` string if your project's converter does not use that value.

## 10. Auditing and Callbacks Do Not Auto-Run on Raw SDK Calls

If an entity defines:

~~~java
@CreatedDate
private Instant createdAt;

@LastModifiedDate
private Instant updatedAt;
~~~

and Spring auditing is enabled, Repository/Template operations trigger the configured callbacks. Raw SDK:

~~~java
collection.upsert(id, rawJson);
~~~

**does not run** Spring auditing or validation listeners. Risks include:

- `createdAt` disappears during a full-body replace missing that field.
- `updatedAt` stays stale when `mutateIn` updates a single field.
- `createdBy`/`lastModifiedBy` remain unpopulated.
- `schemaVersion` is never upgraded when migration logic lives in a callback.
- Business audit trails execute only on the legacy service path.

Solution: assign a clear **auditing owner**. If both Spring and raw SDK mutate the same documents, route mutations through a shared application service/audit port or a dedicated domain-event/CDC pipeline with explicit consistency—never sprinkle `put("updatedAt", now)` at a few callsites and assume all write paths are aligned.

## 11. Document Keys and Keyspaces Are Also Part of the Contract

A key like `session::tenant-01::s-123` has meaning **within a specific collection**.

~~~text
shop.auth.sessions:
    session::tenant-01::s-123

shop.archive.sessions:
    session::tenant-01::s-123
~~~

These are two distinct documents despite identical key strings.

Align across all paths:

1. Bucket/scope/collection across entity annotations, Template, and SDK collection handles.
2. Key-generation rules (tenant prefix, immutable identifier).
3. Whether `tenantId` in the JSON body must match the key prefix.
4. Type hints and schema versions for that collection.
5. RBAC and business authorization per keyspace.
6. How bucket/collection TTL/`maxExpiry` are configured.
7. Whether Query/Search indexes target the exact same collection.

Never let clients supply un-allowlisted bucket/scope/collection query parameters. If multi-tenancy isolates by scope/collection, route from the trusted tenant context.

## 12. TTL Lives Outside the JSON Body

**TTL / document expiry** is KV item metadata, not a JSON field named `expiresAt` automatically enforced by the SDK.

~~~text
Document key: session::tenant-01::s-123
JSON body:    { "user_id": "...", "revoked": false }
Metadata:     CAS = opaque 64-bit token
              expiry = expiration time / no expiration
              common flags = JSON
~~~

Keep these distinct:

- `@Expiry`/`@Document(expiry=...)` configures policy on Spring entities for supporting operations.
- `InsertOptions.expiry(...)` and `UpsertOptions.expiry(...)` set expiry on SDK writes.
- `replaceOptions().preserveExpiry(true)` preserves existing expiry when updating the body.
- Buckets/collections enforce Server-level `maxExpiry`/expiration rules.
- `touch`/`getAndTouch` explicitly modify expiry.
- Document deletion/expiration may appear in GSI/Search/Analytics after index/ingestion lag.

**Having an `expiresAt` JSON field does not make Couchbase Server expire the document.** Verify TTL via KV metadata and Server policies, not just JSON fields.

## 13. Spring `@Expiry` Does Not Propagate to Raw SDK Calls

In our illustrative model:

~~~java
@Expiry(expiry = 30, expiryUnit = TimeUnit.MINUTES)
public class SessionEntity { /* ... */ }
~~~

Repository writes apply expiry per mapping/config. However:

~~~java
JsonObject body = JsonObject.create()
        .put("tenantId", "tenant-01")
        .put("user_id", "user::42")
        .put("revoked", false);

collection.insert(id, body);
~~~

is a raw SDK call; **it does not inspect `@Expiry`**.

If business rules dictate new sessions live 30 minutes, the SDK adapter must set the policy explicitly:

~~~java
import java.time.Duration;
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;

collection.insert(
        id,
        body,
        insertOptions().expiry(Duration.ofMinutes(30)));
~~~

This applies expiration relative to **mutation time** under SDK/Server semantics (and `maxExpiry`), without deciding whether future edits should *extend* the session or enforce an absolute cutoff.

Keep TTL policies in shared **application configuration / domain ports** rather than scattering magic numbers like `1800` everywhere.

## 14. Major Pitfall: `replace`/`upsert` Can Wipe Out Existing Expiry

A session currently has 10 minutes of TTL remaining:

~~~text
T0: session is created, 30-minute TTL
T1: after 20 minutes, roughly 10 minutes remain
T2: raw SDK job replaces session body
T3: without preserving expiry, mutation semantics can reset expiry
    (often to "no expiration" unless overridden by maxExpiry)
~~~

Couchbase Java SDK docs instruct using **`preserveExpiry(true)`** when updating a document that must keep its original expiration:

~~~java
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

GetResult result = sessions.get(id);
JsonObject body = result.contentAsObject();
body.put("revoked", true);

sessions.replace(
        id,
        body,
        replaceOptions()
                .cas(result.cas())
                .preserveExpiry(true));
~~~

Two separate guarantees:

- `cas(...)`: mutates only if the document still holds the read CAS.
- `preserveExpiry(true)`: retains the existing expiry instead of accidentally resetting it on replace, per SDK/Server semantics.

One does not imply the other. **CAS does not preserve TTL; `preserveExpiry` does not prevent lost updates.**

### Never Mix New `expiry` and `preserveExpiry` Arbitrarily

These express opposing intents: *keep existing expiry* vs. *set a new expiration*. Certain option APIs disallow combining them or enforce specific precedence; pick one explicit policy and test it.

## 15. "Sliding TTL" Differs from "Absolute Expiry"

Two session policies:

| Policy | Example | Meaning |
| --- | --- | --- |
| Absolute expiry | Session must expire at 11:00 regardless of activity | Body updates **must preserve expiry** |
| Sliding TTL | Each valid activity extends lifetime by 30 minutes | Explicit expiry-extension operations |
| Fixed retention | Audit record lives 90 days from creation | Every update must keep the original cutoff |
| Cache TTL | Cache may refresh expiry on recomputation | Expiry chosen per cache policy |

Never silently convert absolute expiry into sliding TTL by calling `upsert(..., expiry(Duration.ofMinutes(30)))` on every save.

When business logic needs sliding TTL, use KV `touch` or `getAndTouch`/mutation expiry options deliberately—and specify which actions are allowed to extend a session. Reading a session should not blindly extend it.

When security requires "immediate logout/revocation," **never rely solely on TTL**; perform an explicit revoke mutation and enforce consistent reads.

## 16. Reading and Verifying Expiry Properly

The SDK does not return expiry by default on every `get`. When verification is needed:

~~~java
import java.time.Instant;
import java.util.Optional;
import com.couchbase.client.java.kv.GetResult;
import static com.couchbase.client.java.kv.GetOptions.getOptions;

GetResult current = sessions.get(
        id,
        getOptions().withExpiry(true));

long cas = current.cas();
Optional<Instant> expiry = current.expiryTime();

System.out.println("CAS=" +
        Long.toUnsignedString(cas));
System.out.println("Expiry=" + expiry);
~~~

Environment checks:

- `Optional.empty()` indicates expiry was absent/unset in the SDK response—**never fabricate a dummy timestamp**.
- TTL uses Server-side resolution and storage mechanics; never assert expiry timestamps to the exact nanosecond.
- Values may be capped by bucket/collection `maxExpiry`.
- If the document expires between checks, expect `DocumentNotFoundException`.
- To set an absolute expiration instant, inspect the `expiry(Instant)` overload and Server/SDK compatibility.
- Never use Java's `System.currentTimeMillis()` alone to declare Server expiration when client/server clocks can skew; test with tolerance.

## 17. Bucket/Collection `maxExpiry` Is Part of the Policy

Even when SDK code specifies:

~~~java
insertOptions().expiry(Duration.ofHours(4));
~~~

the effective expiry is governed by **bucket/collection `maxExpiry` rules**. Newer Server versions support bucket-to-collection inheritance and no-expiry collection overrides; exact behavior varies by version.

Ask:

1. What is the bucket's `maxExpiry`?
2. Does the collection override or inherit it?
3. Does the write specify an explicit expiry?
4. Does the mutation enable `preserveExpiry`?
5. Do Repository/Template saves recalculate TTL?
6. Does another service call `touch`/`getAndTouch`?
7. Do backup/restore/replay workflows alter lifetimes?

Never assume `expiry(Duration.ZERO)` means "never expire" when the bucket or collection enforces `maxExpiry`. Verify the actual policy.

## 18. CAS: A Per-Document Optimistic Concurrency Token

CAS (**Compare And Swap**) changes whenever a document mutates (including certain metadata updates). In Spring Data:

~~~java
@Version
private Long version;
~~~

maps to CAS in Repository/Template—it is not a manually incremented JSON counter maintained by the application.

In raw SDK:

~~~java
GetResult existing = sessions.get(id);
long expectedCas = existing.cas();

JsonObject updated = existing.contentAsObject();
updated.put("revoked", true);

MutationResult mutation = sessions.replace(
        id,
        updated,
        replaceOptions().cas(expectedCas));
~~~

If another writer modified the document, `replace` throws `CasMismatchException`. **Never "fix" that by falling back to an unconditional `upsert`** without CAS, which bypasses optimistic locking.

CAS is not:

- A comparable timestamp across documents.
- An absolute modification counter.
- A predictable business ID/version.
- A token for multi-document query snapshots.
- Proof that TTL was preserved or encryption succeeded.

Treat CAS strictly as an **opaque concurrency token**.

## 19. CAS and `@Version` When Two Writers Use Different APIs

Timeline:

~~~text
T0  Repository.findById(id) -> entity.version = CAS-A
T1  Raw SDK get(id)         -> cas() = CAS-A
T2  SDK replace CAS-A       -> succeeds, CAS-B
T3  Repository.save(old entity with CAS-A)
    -> optimistic-lock conflict
~~~

This is the **intended** behavior: Spring Data refuses to overwrite newer state without re-reading.

Wrong scenario:

~~~text
T0  Repository.findById(id) -> CAS-A
T1  Raw SDK upsert(id, new body) without CAS -> succeeds, CAS-B
T2  Repository.save(entity with CAS-A)       -> conflict
~~~

Spring detects a conflict at T2, yet raw SDK already performed an **unconditional overwrite at T1**, potentially wiping out prior edits. Every **writer** touching the same document must obey the policy, not just Repository callers.

## 20. Combining CAS and TTL in a Read–Modify–Write

SDK pattern when updating one field while preserving body and expiry:

~~~java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.MutationResult;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public MutationResult revokeSession(
        Collection sessions,
        String id,
        String authenticatedTenant) {

    GetResult current = sessions.get(id);
    JsonObject body = current.contentAsObject();

    if (!authenticatedTenant.equals(
            body.getString("tenantId"))) {
        throw new SecurityException("Tenant mismatch");
    }

    body.put("revoked", true);

    return sessions.replace(
            id,
            body,
            replaceOptions()
                    .cas(current.cas())
                    .preserveExpiry(true));
}
~~~

Properties:

1. Targets **the exact collection**.
2. Reads full body and CAS in one GET.
3. Verifies tenant against the authenticated principal.
4. Modifies only the intended field inside the full JSON.
5. Preserves unrecognized fields (as long as `JsonObject` retains them intact).
6. Passes CAS to block concurrent overwrites.
7. Preserves existing expiry instead of turning the session non-expiring.

**Limitation:** raw SDK skips Spring auditing, custom encryption, and converters. If the entity uses client-side field encryption or mandatory callbacks, **do not use this raw full-body replace as-is**—route through an adapter enforcing those rules or use Repository/Template.

## 21. Why Full-Body Replace Must Preserve Type Keys and Unknown Fields

A document saved by Spring Data:

~~~json
{
  "_class": "com.example.auth.SessionEntity",
  "tenantId": "tenant-01",
  "user_id": "user::42",
  "last_seen_at": "2026-11-25T03:00:00Z",
  "revoked": false,
  "schemaVersion": 2,
  "internalFlags": {
    "legacyVerified": true
  }
}
~~~

An SDK DTO with only:

~~~java
public record SessionCard(
        String userId,
        boolean revoked) {}
~~~

Never write:

~~~java
sessions.replace(id, sessionCard);
~~~

because the serializer writes a **two-field** body, wiping out `_class`, `tenantId`, `last_seen_at`, `schemaVersion`, and `internalFlags`. That DTO is a **partial projection**, not a valid full document.

Better options:

- Load the full entity via Repository, mutate, and save with `@Version` when converters/auditing are needed.
- Or use SDK `mutateIn` to update just the JSON path with CAS/expiry policies.
- Or read the **full raw `JsonObject`** and CAS-replace, only when mapping/crypto/lifecycle rules allow.

**A projection is a read model**, not a safe payload for full-document replacement.

## 22. Sub-Document `mutateIn`: Good for Field Updates, Still Needs Rules

SDK sub-document operations update one JSON path without sending the entire body:

~~~java
import com.couchbase.client.java.kv.MutateInSpec;
import java.util.List;

sessions.mutateIn(
        id,
        List.of(MutateInSpec.replace(
                "revoked", true)));
~~~

One `mutateIn` atomically applies specs within **a single document** per subdoc semantics. It avoids full-body deserialization/serialization for small edits, yet check:

- Actual stored JSON path (e.g., `"last_seen_at"`, not Java property `lastSeenAt`).
- Whether the path already exists; `replace` differs from `upsert`/`insert`.
- CAS per concurrency and lost-update rules.
- TTL: does this mutation alter expiry or require preserving it in your SDK/Server version? **Verify** rather than inferring from KV `replace`.
- Whether Spring auditing/callbacks must run.
- Encrypted subdoc fields may store ciphertext; editing a plaintext path will not automatically encrypt it.
- This is not a multi-document transaction.

When raw subdoc mutations and Repository edit related fields, write integration tests covering CAS, JSON paths, auditing, and TTL.

## 23. SQL++ Reads JSON Without Running Spring Entity Converters

An SDK query:

~~~java
QueryResult result = cluster.query(
        """
        SELECT META(s).id AS id,
               s.user_id AS userId,
               s.revoked AS revoked
        FROM `shop`.`auth`.`sessions` AS s
        WHERE s.tenantId = $tenantId
          AND s.revoked = FALSE
        LIMIT 20
        """,
        queryOptions().parameters(
                JsonObject.create()
                        .put("tenantId", tenantId)));
~~~

returns **SQL++ rows**, not Spring Data `SessionEntity` instances:

~~~json
{
  "id": "session::tenant-01::s-123",
  "userId": "user::42",
  "revoked": false
}
~~~

A matching DTO:

~~~java
public record SessionCard(
        String id,
        String userId,
        boolean revoked) {}
~~~

Understand:

- Alias `userId` is defined by SQL++, **not** `@Field` running automatically on the SDK result.
- Rows omit `_class`, `last_seen_at`, and other source fields.
- Rows carry no CAS unless explicitly projected.
- `QueryResult.rowsAs(SessionCard.class)` can deserialize into a dedicated DTO if serializer/schema match, without running Spring callbacks.
- Query Service index consistency differs from KV GET; responses may lag behind the latest mutation.
- A query returning the right shape does not prove SDK writes obey TTL/CAS policies.

**Never convert `SessionCard` into `SessionEntity` and call `repository.save(...)`**. Partial entities strip fields, alter TTL, or break optimistic locking.

## 24. Repository Queries Can Depend on Type Metadata

A repository query method:

~~~java
List<SessionEntity> findByRevokedFalse();
~~~

may be executed by Spring Data using entity mapping, type discriminators, and version-specific query/index strategies.

If raw SDK writes omitted `_class` or wrote `userId` instead of `user_id`:

- KV `get(id)` may still read the body successfully.
- Custom SQL++ without discriminator filters may still see the document.
- Derived Repository queries may **fail to return** the document because type or field predicates no longer match.
- Converters reading polymorphic/subtype entities may lack the type hint needed to instantiate the right class.
- A custom `SELECT RAW` omitting metadata needed by Spring can also break entity mapping.

Never conclude "SDK write succeeded, therefore it is compatible" from a mutation ack alone. Tests must verify **Repository, Template, KV, and SQL++** interoperate across all paths.

## 25. SQL++ `UPDATE` and TTL/CAS: Do Not Infer from KV Options

A SQL++ DML statement:

~~~sql
UPDATE `shop`.`auth`.`sessions` AS s
SET s.revoked = TRUE
WHERE s.tenantId = $tenantId
  AND s.revoked = FALSE;
~~~

executes on the Query Service, not as multiple `repository.save(...)` calls.

Verify:

1. Does DML preserve expiry under your **running Server's** syntax and options?
2. How does it update CAS on modified documents?
3. Are version/owner predicates needed to prevent unintended overwrites?
4. Could it touch encrypted fields or mix plaintext and ciphertext?
5. Does it bypass Spring auditing, converters, and type hints?
6. Are tenant and collection restrictions airtight?
7. How can timeouts create ambiguous outcomes?
8. Is a transaction required if multiple documents share an invariant?

Never copy `preserveExpiry(true)` from KV options into an imaginary `QueryOptions` method. Read **SQL++ `UPDATE`** docs and test DML expiration behavior on a real deployment.

When updating a single session by key, `replace`/`mutateIn` with explicit CAS and TTL policies is usually much easier to reason about than broad DML.

## 26. Index Consistency and KV CAS Are Two Orthogonal Axes

~~~text
T0  KV replace CAS-A -> CAS-B; Data Service confirms success
T1  KV get on active document -> sees new body
T2  SQL++ Query Service has not caught up on GSI -> may not see it yet
T3  Search index has not ingested mutation -> FTS hit may be stale
T4  Index pipelines converge -> Query/Search catch up
~~~

`QueryScanConsistency.REQUEST_PLUS` makes the Query Service wait for appropriate index freshness before querying; Search uses its own consistency mechanism such as `MutationState`; Analytics has its own ingestion and scan consistency. Never use one service's option expecting it to configure another.

CAS guards **a single KV conditional mutation** against stale versions; it **does not** create a snapshot across SQL++, Search, or Analytics.

When debugging cross-API tests, separate:

- **Mapping bug:** wrong field name or discriminator.
- **TTL bug:** document actually expired early or late.
- **CAS conflict:** writer supplied a stale expected version.
- **Index lag:** raw KV body is right while indexed queries lag behind.
- **Authorization bug:** reading from the wrong tenant or keyspace.

Each has a different fix.

## 27. Encryption at Rest, TLS, and Field-Level Encryption

| Protection | Scope | Changes JSON Mapping? | Responsibility |
| --- | --- | --- | --- |
| TLS in transit | Wire bytes in flight | No | Certificates, endpoints, TLS policy |
| Server encryption at rest | Stored data when supported by deployment | No | Keys, backups, edition, config |
| Client-side field-level encryption | Selected JSON fields before sending | **Can change stored shape** | Crypto library, key IDs, serializer, queries |

The Java SDK offers an optional **Field-Level Encryption library** for JSON fields in supported editions/deployments. It does not turn on automatically just because a Spring entity has `@Field` or the app calls `Cluster.connect`.

If the Repository path encrypts `contact_email` while raw SDK writes plaintext to the same field, consequences include:

- Loss of confidentiality.
- Readers failing to decrypt.
- Search/indexes accidentally ingesting plaintext.
- Inconsistent key rotation and migration.
- Audit and compliance misclassifications.

**Base64 is encoding, not encryption.** Never roll your own cryptographic algorithm, and never embed keys in source code or alongside ciphertext in the same document.

## 28. A Shared Field-Level Encryption Contract

Logical data:

~~~json
{
  "tenantId": "tenant-01",
  "user_id": "user::42",
  "contact_email": "user@example.com"
}
~~~

Stored encrypted representation can be an **encrypted field envelope** per library/config:

~~~text
Logical plaintext:     user@example.com
Crypto component:      encrypt(keyId, associatedData, plaintext)
Stored document:       ciphertext + library metadata
Crypto component:      decrypt(stored representation)
Domain read model:     user@example.com
~~~

This is an architectural description, **not homemade crypto code**.

Policies:

1. Specify which fields are encrypted, when they are decrypted, and who is authorized.
2. Both Spring paths and SDK paths must use the same crypto adapter when permitted to write encrypted fields.
3. Raw SDK updates to non-sensitive fields must never rewrite a POJO missing encrypted fields.
4. Updating encrypted fields must pass through a component holding valid keys and key IDs.
5. Manage rotation and migration—never fall back to writing plaintext.
6. Never log keys, ciphertext, or plaintext unnecessarily.
7. Restrict Search indexes, Analytics datasets, and logs for encrypted fields.
8. Never expect equality, FTS, or range queries over ciphertext to match plaintext semantics.
9. Test mixed key versions and missing/invalid keys.
10. Never let decryption failures turn silently into `null` or valid empty DTOs.

## 29. Schema Version, Crypto Key ID, and Type Hint Are Distinct

A document might carry:

~~~json
{
  "_class": "com.example.auth.SessionEntity",
  "schemaVersion": 3,
  "encryptionKeyVersion": "k2026-11",
  "tenantId": "tenant-01"
}
~~~

- `_class`: Spring Data type hint if used by the converter.
- `schemaVersion`: application structure and domain rule version.
- `encryptionKeyVersion`: **illustrative application field** if the crypto design needs key-lookup metadata.

Do not add `encryptionKeyVersion` assuming the Couchbase SDK mandates it. Many FLE libraries manage their own envelope and key metadata.

Never treat CAS as a schema version or `_class` as a complete migration strategy: each represents something different.

## 30. Encryption and Idempotency: Do Not Compare Raw Bytes Blindly

A replay job asks: "Was this logical command already applied?" Hashing serialized JSON naively breaks easily:

- JSON object field ordering can change.
- `Instant` formatting may vary.
- Ciphertext changes on every encryption due to random nonces/IVs even for identical plaintext.
- Auditing timestamps change per mutation.
- Type hints change on class renames.
- CAS changes after mutations.

When idempotency is needed, use an **event ID/domain version** or a verified canonical logical representation. Fingerprints should cover only meaningful fields with strict canonicalization; if PII is involved, use keyed hashes/HMAC with retention policies.

Never replay an entire batch just because ciphertext bytes differ when only encryption nonces or metadata changed.

## 31. Document Contract for All Writers

| Attribute | Recommended Application Rule |
| --- | --- |
| Keyspace | `shop.auth.sessions` |
| Key | `session::{tenantId}::{sessionId}`, immutable |
| Body | JSON object, JSON common flag |
| Type hint | Per Spring converter configuration |
| Schema | `schemaVersion=3`, V2/V3 migration |
| Fields | `user_id`, `last_seen_at`, `tenantId`, `revoked` |
| Required | `tenantId`, `user_id`, `revoked` |
| Encryption | Sensitive fields via crypto policy, never raw plaintext |
| Creation TTL | 30 minutes, bounded by `maxExpiry` |
| Update TTL | Preserve absolute expiry unless explicitly extended |
| Concurrency | CAS or appropriate transaction/domain invariant |
| Auditing | Enforced via shared audit policy |
| Authorization | Tenant from principal, verified on mutation |
| Error handling | CAS conflict ≠ not-found/timeout/permission |
| Retry | Never blindly retry non-idempotent writes |
| Cross-API | Compatible across Repository/Template/SDK/SQL++ |
| Observability | Track CAS conflicts, TTL violations, schema/crypto errors |

**A contract is not just annotations.** Spring `@Expiry` serves the Spring path; raw SDK writers must implement the equivalent in an adapter.

## 32. Put Policy in Ports/Adapters Instead of Controllers

A port:

~~~java
public interface SessionStore {
    SessionView findCurrent(
            String sessionId, String authenticatedTenant);

    SessionView revoke(
            String sessionId, String authenticatedTenant);

    SessionView extendExpiryIfAuthorized(
            String sessionId, String authenticatedTenant);
}
~~~

SDK adapter:

~~~java
public final class SdkSessionStore implements SessionStore {

    private final Collection sessions;
    private final SessionDocumentPolicy policy;

    public SdkSessionStore(
            Collection sessions,
            SessionDocumentPolicy policy) {
        this.sessions = sessions;
        this.policy = policy;
    }

    // Every operation goes through policy:
    // keyspace, tenant, JSON, TTL, CAS, crypto, auditing.
}
~~~

`SessionDocumentPolicy` and `SessionView` are **illustrative application components**, not SDK types. The policy can encapsulate TTL durations, field names, schema versions, renewal rules, and validation.

Benefits: one owner for all rules, clean bidirectional testing, controllers never toggle `preserveExpiry` or skip CAS ad hoc, and raw `JsonObject` never leaks to APIs.

## 33. When to Stay on Repository/Template Instead of Switching to SDK

Drop down to the SDK only for a clear need:

- `mutateIn` or KV options not conveniently exposed by your current abstraction.
- Bounded concurrency across many independent keys.
- Replica reads, Search/Analytics, or low-level metadata.
- Benchmarks proving a bottleneck in a specific mapping or operation path.

If the task is simply load–modify–save of a full entity with custom conversions, auditing, `@Version`, and `@Expiry`, **Repository/Template is often safer and simpler**.

Never assume direct SDK calls are always faster: reimplementing mapping, crypto, validation, auditing, and CAS retries adds substantial complexity and bug risk.

## 34. Reactive SDK Does Not Automatically Inherit Spring Mapping

~~~java
public Mono<MutationResult> revokeReactive(
        Collection sessions,
        String id,
        String tenantId) {

    return sessions.reactive().get(id)
            .flatMap(current -> {
                JsonObject body = current.contentAsObject();

                if (!tenantId.equals(
                        body.getString("tenantId"))) {
                    return Mono.error(
                            new SecurityException("Tenant mismatch"));
                }

                body.put("revoked", true);

                return sessions.reactive().replace(
                        id,
                        body,
                        replaceOptions()
                                .cas(current.cas())
                                .preserveExpiry(true));
            });
}
~~~

This is structural code; add Reactor/SDK imports and bean lifecycle wiring per project.

Even with `Mono`:

- Field names and JSON still follow raw SDK rules.
- Spring `@Version`/`@Expiry` do not run automatically on raw SDK calls.
- CAS and `preserveExpiry` must still be explicit.
- Subscriptions can cancel or time out, leaving ambiguous write outcomes.
- Conflict retries must re-read, merge, and re-verify invariants.
- Never call `block()` on the WebFlux event loop.
- Never secretly call `subscribe()` inside a service and report premature success.

**Reactive changes client orchestration, not document semantics.**

## 35. Retries Must Preserve CAS and TTL Invariants

Anti-pattern:

~~~java
try {
    sessions.replace(id, body,
            replaceOptions().cas(oldCas));
} catch (Exception ignored) {
    sessions.upsert(id, body);
}
~~~

This turns a CAS conflict into an unconditional write, potentially wiping TTL and overwriting another writer's work.

Right approach:

1. Distinguish `CasMismatchException`, not-found, timeout, and RBAC errors.
2. On conflict, re-read the current document and CAS.
3. Re-verify tenant/authorization and invariants.
4. Re-apply the **domain change**, never replay an entire stale body.
5. Issue a new CAS replace preserving TTL, crypto, and audit policies.
6. Bound retries with backoff where appropriate.
7. Ambiguous timeouts require reconciliation/idempotency rather than assuming no write occurred.
8. Never retry a whole batch because a single item conflicted.

Merely grabbing a fresh CAS without re-checking business invariants can still write invalid state.

## 36. Transaction Contexts Do Not Automatically Flow Into Raw SDK Calls

When a use case requires **all-or-nothing** across multiple documents, use the transaction API and Spring integration supported by your version.

Never assume:

~~~java
@Transactional
public void updateSeveral() {
    repository.save(a);
    collection.upsert(idB, bodyB); // May run outside transaction context
}
~~~

executes both operations inside one atomic transaction. A raw `Collection.upsert(...)` does not automatically enlist in a Spring-managed transaction **merely by sharing a `Cluster`**. Transaction participation depends on explicit context, API integration, and invocation path.

Choose cleanly:

- Route every participating operation through the supported transaction context.
- Or split invariants with CAS, idempotency, or sagas where appropriate.
- Never slip an out-of-context raw SDK call into a transaction just for method convenience.

CAS protects **a single document** against lost updates. Durability confirms mutations per policy—**it does not create multi-document atomicity**.

## 37. CAS, Expiry, and Durability Are Independent Dimensions

SDK example:

~~~java
MutationResult result = sessions.replace(
        id,
        fullBody,
        replaceOptions()
                .cas(expectedCas)
                .preserveExpiry(true)
                .durability(DurabilityLevel.MAJORITY));
~~~

| Option | Solves | Does Not Solve |
| --- | --- | --- |
| `cas(expectedCas)` | Blocks conditional writes against stale versions | Does not preserve TTL or encryption |
| `preserveExpiry(true)` | Keeps existing expiry on update | Does not prevent lost updates |
| `durability(MAJORITY)` | Mutation acknowledgment policy | Does not guarantee schema or transactions |
| `timeout(...)` | Client wait bound | Does not prove mutation did not occur on timeout |
| `expiry(Duration)` | Sets new expiration | Does not create locks or CAS |

Combine options where supported by your SDK/Server versions and required by contracts; benchmark because higher durability can raise latency. Never assume Spring Repository and raw SDK share identical default mutation options merely because they share a `Cluster`.

## 38. Controlled Migration Process from Repository to SDK

**Phase 1 — Discovery**

1. Create fixtures via Repository on a test cluster.
2. Inspect raw JSON, CAS, expiry, and common flags via the SDK.
3. Document `@Field`, type keys, custom conversions, and auditing.
4. Check encryption and bucket/collection `maxExpiry`.
5. Confirm key generators, tenants, and authorization.
6. Write the Document Contract.

**Phase 2 — Small Adapter**

1. Target one small operation, such as revoking a session.
2. Start with full GET + CAS replace + `preserveExpiry`.
3. Optimize to `mutateIn` later only after verifying semantics.
4. Never touch encrypted fields unless the adapter holds the proper crypto policy.
5. Write unit tests for mappers and bidirectional Spring ↔ SDK integration tests.
6. Measure CAS conflicts and TTL behavior.

**Phase 3 — Canary**

1. Roll out behind a feature flag for a small cohort.
2. Monitor missing fields, query hits, expirations, and error rates.
3. Compare Spring-only vs. SDK-path behavior.
4. Keep a controlled write-path rollback; avoid arbitrary schema rollbacks.
5. Keep clear ownership when two writers contend on the same keys.

**Phase 4 — Scale-Out**

1. Version schemas and key rotation.
2. Backfill legacy data with checkpointed pipelines.
3. Retire V1 fallbacks once legacy records are confirmed gone.
4. Re-verify index/consumer compatibility, auditing, and SLOs.

## 39. Bidirectional Integration Test: Repository → SDK → Repository

Scenario:

~~~text
Given  Repository.save(SessionEntity)
       writes body using @Field/type key plus CAS and TTL per policy.

When   SDK get + replace(CAS, preserveExpiry)
       updates only the revoked field.

Then   Repository.findById still maps SessionEntity cleanly.
And    user_id, _class, schemaVersion, and other fields remain intact.
And    @Version reflects the new CAS.
And    expiry was not accidentally reset or extended.
And    tenant and authorization remain intact.
~~~

On subsequent saves:

- Repository must load the current entity/version before updating.
- An older entity carrying pre-SDK-mutation CAS must trigger a conflict.
- Never manually stuff the new CAS into a partial entity just to pass saving checks.

This test catches "SDK write succeeded yet Spring can no longer read/write properly."

## 40. Reverse Integration Test: SDK → Repository → SDK

~~~text
Given  SDK creates a document following the shared contract.
When   Repository.findById(id) runs.
Then   the converter constructs the entity with matching type and fields.

When   Repository.save(modifiedEntity) runs.
Then   SDK get observes valid raw JSON, new CAS, and policy-compliant TTL.
And    the JSON common flag remains compatible with SQL++/indexes.
And    encrypted fields and auditing remain accurate.
~~~

When the SDK creates a document, **never** guess `_class` with an imaginary package string. Pull real type aliases from project/test fixtures; if derived Repository queries depend on a discriminator, test those queries explicitly too.

Create the same ID in two collections to verify routing. Also test missing fields, V1/V2 schemas, and custom converters.

## 41. TTL Tests: Measuring Metadata with Tolerance

Scenarios:

1. Create a short-TTL document via Repository in an isolated environment.
2. Read via SDK GET with `withExpiry(true)` and record expiry.
3. Run raw replace without `preserveExpiry` in a **negative test**; observe actual semantics.
4. Run raw replace with `preserveExpiry(true)` in a **positive test**.
5. Compare before/after expiry within tolerance for Server resolution.
6. Test bucket/collection `maxExpiry` and inheritance.
7. Test `touch`/`getAndTouch` separately for sliding expiry.
8. Test Repository save after an SDK mutation: does annotation TTL reset or extend?
9. Test actual expiration returning not-found past deadline.
10. Test the reactive path under the same contract.

Never just `Thread.sleep(500)` and assert the document vanished: TTL resolution, pager scheduling, index lag, and cluster load cause flaky tests. Use realistic windows, bounded polling, and metadata reads when appropriate.

## 42. CAS Tests for Two Concurrent Writers

**A — SDK wins first:**

~~~text
Repo read CAS-A
SDK read CAS-A
SDK replace(CAS-A) -> CAS-B
Repo save(entity CAS-A) -> OptimisticLockingFailureException
~~~

**B — Spring wins first:**

~~~text
Repo read CAS-A
SDK read CAS-A
Repo save(entity CAS-A) -> CAS-B
SDK replace(CAS-A) -> CasMismatchException
~~~

**C — Anti-pattern:**

~~~text
Repo read CAS-A
SDK upsert without CAS -> CAS-B
Repo save CAS-A -> conflict
~~~

Scenario C demonstrates how raw SDK overwrote data before Repository even noticed its entity was stale.

Notes:

- Never compare CAS values using `<` or `>` or assume wall-clock ordering.
- Never pass CAS from one key to another.
- Never pass raw 64-bit CAS through JavaScript `Number` where precision can be lost.
- Map Spring/SDK exceptions into a unified domain conflict if desired, while preserving diagnostic details in infrastructure logs.

## 43. Testing Encoding and Schema Evolution

| Case | What to Verify |
| --- | --- |
| Java `userId` vs. JSON `user_id` | Repo and SDK read the exact same field |
| Default/custom `_class` | Derived queries and converters work |
| Schema V1 missing `revoked` | Explicit default/migration policy |
| Schema V2 renamed fields | Both paths handle compatibly |
| Unknown fields | SDK updates do not accidentally strip them |
| JSON common flag | SQL++ can query the document |
| Raw string/binary document | Not decoded as a JSON object |
| `Instant`/timezone | Serializer and converter agree on instants |
| PII field encryption | SDK path never writes plaintext |
| Key rotation | Readers handle old and new key versions |
| Missing decryption key | Fails closed rather than returning fake null |
| Wrong number/enum types | Coercion never corrupts business logic |
| Tenant mismatch | Never cross-reads/writes despite valid key format |
| Search index | No unintended plaintext/ciphertext indexed |
| Auditing | Audit trail updated across all write paths |

Never test only POJO ↔ JSON round-trips; test **KV flags, Spring mappings, SQL++ predicates, and access controls** together.

## 44. Observing Cross-API Errors in Production

| Signal | Hypothesis to Verify |
| --- | --- |
| Rising CAS conflicts | Writer contention or stale entities |
| Sessions expiring early/late | TTL reset, `maxExpiry`, or policy drift |
| Repository query gets 0 hits while KV finds doc | Type key, field name, or index lag |
| JSON decode errors | Common flag, schema, or serializer mismatch |
| Missing `_class`/`schemaVersion` | Raw writer bypassed mapping |
| Missing audit fields | SDK path skipped callbacks |
| Stale Search/Analytics | Index or ingestion lag |
| Crypto decryption failures | Invalid key ID, rotation, or ciphertext |
| Tenant authorization violations | Routing, IDOR, or multi-tenancy bug |
| Ambiguous write timeouts | Needs reconciliation, not blind retries |
| Growing latency and `resultSize` | Payload, serialization, or I/O bottleneck |

Never log plaintext secrets, raw JWTs, keys, or full PII documents for diagnostics. Log operation names, allowlisted keyspaces, error categories, `schemaVersion`, and correlation IDs. Avoid using document keys as high-cardinality metric labels.

A Query Service returning fewer hits right after a write may simply reflect index lag rather than schema drift; verify raw KV body and metadata before jumping to conclusions.

## 45. Common Mistakes

| Anti-Pattern | Consequence | Replacement |
| --- | --- | --- |
| SDK upserts POJO using Java property names | Breaks `@Field`/converter mapping | Shared document schema contract |
| Storing JSON-looking text with `RawStringTranscoder` | Non-JSON common flag | `JsonTranscoder`/`RawJsonTranscoder` |
| Calling Base64 "encryption" | Zero confidentiality | Standard cryptography library |
| SDK writes plaintext into encrypted field | Data leak / decryption failure | Unified crypto adapter |
| Raw replace drops `_class` | Derived queries/mappings break | Full JSON contract |
| Mapping `@Version` to a manual JSON counter | Loses CAS protection | KV/Spring CAS |
| On CAS conflict, fall back to `upsert` | Lost updates | Read–merge–replace with CAS |
| Replace forgets `preserveExpiry` | Session stays alive unintentionally | Explicit TTL policy |
| SDK insert relies on `@Expiry` | No TTL configured | Explicit SDK expiry options |
| Extending TTL on every read | Unintended sliding policy | Explicit `touch` only when permitted |
| Reading expiry without `withExpiry` | Missing metadata | Request expiry explicitly |
| Saving partial projection as entity | Strips fields | Read DTO ≠ write entity |
| Assuming DML triggers Spring callbacks | Broken auditing, TTL, encryption | Dedicated DML tests |
| Using `REQUEST_PLUS` as a CAS lock | Does not stop lost updates | CAS or transactions |
| Raw SDK call inside `@Transactional` | May execute outside transaction | Proper transaction context |
| Blindly retrying timeouts | Double application or overwrites | Idempotency and reconciliation |
| Search without tenant filter | Data leak | Tenant filter + KV auth |
| Unit-testing only a single mapper | Misses TTL/CAS/flag drift | Bidirectional integration tests |

## 46. Technique Selection Matrix

| Need | Preferred Path | Conditions |
| --- | --- | --- |
| Entity CRUD with converters/auditing | Repository / Template | `@Version`/`@Expiry` per config |
| Updating a single session field | SDK `mutateIn` or Template | Exact path, CAS/TTL/audit handled |
| Versioned full replace | SDK `replace` | CAS, `preserveExpiry`, full JSON |
| Creating a 30-minute session | Repository or SDK `insert(expiry)` | Correct TTL and security |
| Conditionally extending a session | `touch` / `getAndTouch` / mutation | Explicit sliding TTL policy |
| Reading current version for edits | KV GET / Repository | CAS and current authorization |
| Filtering many documents | SQL++ Query / GSI | Indexes, consistency, DTOs |
| Text search | Search Service | Index lag, auth, hydration |
| Historical aggregations | Analytics | Ingestion lag and aggregate DTOs |
| Multi-document atomic commit | Transaction | Compatible transaction context |
| Data copy/migration | Versioned mapper/pipeline | Schema, crypto, TTL preserved |
| Raw non-JSON binary | `RawBinaryTranscoder` | Not queried as JSON entities |
| Sensitive fields | Crypto library + policy | Key rotation, zero plaintext |

## 47. Code Review Checklist

### Encoding and Mapping

- [ ] Correct bucket, scope, collection, and key generator.
- [ ] Correct JSON common flag; never mix `RawStringTranscoder` with JSON objects.
- [ ] Field names match `@Field`, nested paths, and converters.
- [ ] Type hint (`_class`/alias) aligns with Spring config.
- [ ] Schema version stays separate from CAS/type hints with an explicit migration policy.
- [ ] SDK serializers are never assumed identical to Spring `CouchbaseConverter`.
- [ ] Clear auditing/callback ownership when raw SDK mutations occur.
- [ ] Partial projections are never used for full replaces.
- [ ] Sensitive fields are encrypted properly with zero plaintext/keys in logs.

### TTL, CAS, and Transactions

- [ ] Absolute vs. sliding TTL is documented explicitly.
- [ ] Raw inserts/replaces/upserts enforce explicit expiry/preserve policies.
- [ ] Bucket/collection `maxExpiry` is accounted for.
- [ ] Expiry metadata inspection uses `withExpiry(true)` when needed.
- [ ] Conditional writes pass CAS properly.
- [ ] Conflicts are never resolved via unconditional upsert.
- [ ] Retries follow idempotency and ambiguity policies.
- [ ] DML/subdoc TTL and auditing semantics have dedicated tests.
- [ ] Multi-document invariants use transactions or sagas appropriately.

### Security, Operations, and QA

- [ ] Tenant comes from authentication context and every key is authorized.
- [ ] Search, Analytics, and Query never leak sensitive fields.
- [ ] Index lag is never misdiagnosed as a CAS/TTL bug.
- [ ] Spring-managed `Cluster` is reused centrally.
- [ ] Reactive paths never block the event loop.
- [ ] Bidirectional Spring ↔ SDK integration tests exist.
- [ ] Metrics track CAS, expiry, decode, and crypto errors.
- [ ] Canary and rollback plan exist before changing write paths.
- [ ] Server, SDK, and Spring versions are verified prior to deployment.

## 48. Hands-On Exercise

**Part A — Inspecting the Real Schema**

1. Create `SessionEntity` with `@Field`, `@Version`, and `@Expiry`.
2. Save an instance via Repository.
3. Read via SDK GET and inspect JSON shape, type key, and field names.
4. Read expiry with `getOptions().withExpiry(true)` and record CAS.
5. Compare the raw body against the Java entity and KV metadata.
6. Run a SQL++ query filtering by `user_id` and tenant.

**Part B — Writing via SDK Without Breaking Sessions**

1. Implement `revokeSession` using full GET + CAS replace + `preserveExpiry`.
2. Read back via Repository and verify mapped fields and `@Version`.
3. Omit `preserveExpiry` in a dedicated negative test.
4. Test writing a partial body and observe missing fields in a fixture.
5. Fix using a full-body contract or sub-document mutation.
6. Trigger a CAS conflict between Repository and SDK.

**Part C — Encoding and Encryption**

1. Compare a Java POJO from the SDK serializer against an entity from Spring's converter.
2. Use `RawJsonTranscoder` to persist validated JSON.
3. Test `RawStringTranscoder` to observe flag and query differences.
4. In a supporting environment, verify field-level encryption across both paths.
5. Test key rotation and verify no plaintext appears in logs or Search indexes.
6. Implement a `schemaVersion` V1/V2 mapper.

**Part D — Architecture**

1. Draft a complete Document Contract.
2. Build a compatibility matrix for Spring write / SDK read and SDK write / Spring read.
3. Test absolute vs. sliding TTL.
4. Compare KV GET vs. SQL++ immediately after mutation and explain index lag.
5. Simulate an ambiguous timeout and design reconciliation.
6. Write an ADR choosing Repository/Template vs. SDK for an operation.
7. List technical QA tests required before production release.

### Self-Check Questions

1. Is encoding the same as cryptographic encryption?
2. What role does the JSON common flag play?
3. How can `RawStringTranscoder` make a JSON-looking string hard to query?
4. Does the SDK `JsonSerializer` automatically honor `@Field`?
5. How do `_class` and `schemaVersion` differ?
6. Do CAS, expiry, and keys live in the JSON body or KV metadata?
7. Why does Spring's `@Expiry` not automatically affect SDK inserts?
8. What distinct problems do `preserveExpiry(true)` and `cas(...)` solve?
9. How do absolute TTL and sliding TTL differ?
10. How can bucket/collection `maxExpiry` affect explicit TTLs?
11. Why is `@Version` not a manually incremented Java counter?
12. Is an SDK upsert without CAS protected by Spring's version check?
13. Why must a partial SQL++ projection never be used for full replacement?
14. Does `mutateIn` automatically trigger Spring auditing or encryption?
15. Does SQL++ DML inherit `@Expiry`?
16. Does `REQUEST_PLUS` create a CAS lock?
17. Does a Spring transaction automatically enlist arbitrary raw SDK writes?
18. What is the risk of re-serializing an encrypted field?
19. Why is hashing ciphertext unstable for idempotency?
20. What must bidirectional Spring ↔ SDK tests cover?
21. Session expired unexpectedly: how do you distinguish a TTL reset from index lag?
22. Can durability replace CAS or transactions?
23. Where should tenant authorization and auditing live across multiple write paths?
24. When should you keep Repository instead of "optimizing" with direct SDK calls?

## 49. Official Documentation and Version Cross-Check

- [Couchbase Java SDK — Transcoders and Non-JSON Documents](https://docs.couchbase.com/java-sdk/current/howtos/transcoders-nonjson.html): `JsonTranscoder`, `JsonSerializer`, common flags, RawJson/String/Binary.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): CAS, expiry, `withExpiry`, `preserveExpiry`, and mutation options.
- [Couchbase Java SDK — Data Durability and Expiration](https://docs.couchbase.com/java-sdk/current/concept-docs/data-durability-acid-transactions.html): `maxExpiry`, durability, and transaction boundaries.
- [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): `lookupIn`/`mutateIn`.
- [Couchbase Java SDK — Field-Level Encryption](https://docs.couchbase.com/java-sdk/current/howtos/encrypting-using-sdk.html): optional library and encryption key management.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): Query Service and consistency.
- [Couchbase Java SDK — Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): multi-document transactions.
- [Couchbase Java SDK — Async/Reactive APIs](https://docs.couchbase.com/java-sdk/current/howtos/concurrent-async-apis.html): reactive KV and concurrency.
- [Spring Data Couchbase — Entity Modeling](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Field`, `@Version`, type hints, auditing, and expiry.
- [Spring Data Couchbase — @Expiry API](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/mapping/Expiry.html): expiry units and expressions.
- [Spring Data Couchbase — Repository](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): CRUD/entity mapping and optimistic locking.
- [Spring Data Couchbase — Template](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): lower-level entity operations.
- [Couchbase Server — SQL++ UPDATE](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/update.html): DML and version-dependent expiry behavior.

**Version notes:** Code snippets illustrate **Couchbase Java SDK 3.x** and compatible Spring Data Couchbase versions. `@Expiry`/`@Document` signatures, `maxExpiry`, `preserveExpiry`, common flags, SDK transcoders, custom conversions, transaction integration, and field-level encryption depend on your **Server/SDK/Spring Data/edition**. Before production use, pin dependencies, compile, run integration tests, and validate TTL/CAS/crypto behavior on a real deployment. Authoring at STEP 4 does not replace technical/editorial Content QA at STEP 6.

> **Key Takeaway:** Accessing the same key does not make Repository, Template, and direct SDK calls **automatically compatible**. Maintain a single Document Contract covering encoding/common flags, field names/type hints/schema, encryption, TTL, and CAS. `cas(...)` prevents overwriting stale versions, `preserveExpiry(...)` retains expiration timestamps, converters preserve mappings, and crypto protects fields—**no mechanism performs another's job automatically**.
