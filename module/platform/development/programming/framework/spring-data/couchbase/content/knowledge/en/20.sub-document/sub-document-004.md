# Version-Dependent Scope of the Template Sub-document API

## 1. The Right Question Is Not “Does Couchbase Have Sub-document?”

In the **SPRING_DATA_COUCHBASE** module, the data layer is built with Spring Data using document mapping, repositories, `CouchbaseTemplate`, SQL++, bucket/scope/collection design, indexes, TTL, CAS, transactions, and reactive APIs. Couchbase Server and the Java SDK support Sub-document, yet that **does not mean** every version of `CouchbaseTemplate` exposes the SDK's entire `lookupIn`/`mutateIn` API.

This point must be verified against **the actual version in use**:

- The Couchbase **Java SDK** provides the KV methods `Collection.lookupIn(...)` and `Collection.mutateIn(...)` with a rich set of read/write specs.
- Spring Data Couchbase **5.1 and newer**, per available documentation/Javadoc, provides the fluent `mutateInById(Class<T>)` API on `CouchbaseTemplate` and `ReactiveCouchbaseTemplate`.
- Spring Data Couchbase 5.5 and 6.2 documentation describes Template support for **four Sub-document mutation types**: `insert`, `upsert`, `replace`, `remove`.
- Do not assume Template has fluent methods like `lookupInById(...)`, `withArrayAppendPaths(...)`, or `withIncrementPaths(...)` merely because the SDK has equivalent capabilities.
- For lookups, counters, arrays, XATTRs, or specialized options not exposed by your Spring Data version, you can invoke the **Java SDK Collection** in a controlled manner.

This lesson explains how to choose between Template and SDK **based on locked-in dependencies**, avoiding two opposite mistakes: “Template has no Sub-document API at all” and “Template exposes every SDK Sub-document operation.”

### Learning Outcomes

After this lesson, you will be able to:

1. Identify the **exact running versions** of Spring Data Couchbase and Java SDK rather than relying on generic online answers.
2. Read version-matched documentation/Javadoc to identify `mutateInById`, fluent methods, `one(entity)` termination, and reactive `Mono<T>`.
3. Use `withInsertPaths`, `withUpsertPaths`, `withReplacePaths`, and `withRemovePaths` in the right context.
4. Understand Template limitations compared to `LookupInSpec`/`MutateInSpec` in the Java SDK.
5. Choose the right API for entity mapping, `@Field`, `@Version`, custom conversions, CAS, TTL, and collection routing.
6. Design an adapter combining Template and SDK without breaking business invariants, transactions, or reactive flows.
7. Write tests and an upgrade checklist to catch signature/behavior changes across versions.

## 2. Distinguishing Three API Layers

```mermaid
flowchart TD
    A["Service / Domain"] --> B["Repository"]
    A --> C["CouchbaseTemplate / ReactiveCouchbaseTemplate"]
    A --> D["Java SDK Collection"]
    B --> E["Spring Data mapping"]
    C --> E
    E --> F["Couchbase KV / SQL++"]
    D --> F
    C --> G["mutateInById (Template-supported paths)"]
    D --> H["lookupIn / mutateIn (full SDK specs)"]
```

| Layer | Typical Inputs | Strengths | Limits to Verify |
| --- | --- | --- | --- |
| `CouchbaseRepository` | Entity, ID, query methods | Aggregate mapping and repository conventions | Do not treat repositories as a general Sub-document interface. |
| `CouchbaseTemplate` | Entity type, entity value, fluent options | Entity mapping and flexible KV/query operations | Only mutation paths published by that API version; do not assume `lookupIn` exists. |
| `ReactiveCouchbaseTemplate` | Entity type, entity value, Reactor publishers | Non-blocking composition in a reactive stack | Fluent mutation scope still needs verification; publishers must be subscribed. |
| Java SDK `Collection` | Document key, JSON path/spec, options | Full access to KV Sub-document operations | Does not run Spring Data mapping, callbacks, validation, or custom converters. |
| SQL++ via template/SDK | Query predicate and JSON fields | Conditional find/modify across many documents | Different from KV path model; has its own query planning, GSI, and consistency. |

In particular, `CouchbaseTemplate` is not just another name for `com.couchbase.client.java.Collection`. The two abstractions serve different purposes and can coexist in the same application.

## 3. Checking Versions Before Writing Code

### 3.1. Three Distinct Version Components

Verify each separately:

1. **Spring Data Couchbase**: determines the classes, interfaces, and fluent methods on `CouchbaseTemplate`.
2. **Couchbase Java SDK**: determines `Collection.lookupIn`/`mutateIn`, spec types, options, exceptions, and async/reactive interfaces.
3. **Couchbase Server**: determines whether the cluster supports a feature (for instance, certain replica sub-document lookup variants require a newer server version).

An example using Java SDK 3.x does not prove a Spring Data 4.x application has fluent `mutateInById`. Conversely, upgrading Spring Data does not upgrade Couchbase Server on the cluster.

### 3.2. Spring Boot May Manage Versions Instead of Direct Declarations

When a project uses Spring Boot dependency management or a BOM, the resolved version may **differ** from what an author expects because no version number appears in the dependency declaration. Example declaration:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-couchbase</artifactId>
</dependency>
```

This XML snippet does not directly tell you the Spring Data Couchbase version. You must inspect resolved dependencies or lockfiles.

With Maven, run in your **learning project or development environment**:

```bash
mvn dependency:tree -Dincludes=org.springframework.data:spring-data-couchbase
mvn dependency:tree -Dincludes=com.couchbase.client:java-client
```

With Gradle (configuration names depend on the project):

```bash
./gradlew dependencyInsight --dependency spring-data-couchbase --configuration runtimeClasspath
./gradlew dependencyInsight --dependency java-client --configuration runtimeClasspath
```

These are **commands for learners to run**, not a requirement for this lesson to execute builds. Compare the output against the Javadoc of the **resolved** version, rather than a "current" doc page that may reflect a newer release.

### 3.3. API Matrix According to Documentation

| Version / Verification Source | `mutateInById` on Template | Direct `lookupIn` on Template | Recommended Practice |
| --- | --- | --- | --- |
| Spring Data Couchbase prior to 5.1 | Do not rely on `mutateInById` signature introduced in 5.1 | Do not assume | Check version-specific Javadoc; use the SDK for Sub-document. |
| Spring Data Couchbase 5.1+ | `ExecutableMutateInByIdOperation` and its reactive counterpart marked `Since: 5.1` | Not part of the currently documented Template Sub-document API | Use fluent mutation paths when they cover your needs. |
| Spring Data Couchbase 5.5 docs | Shows `mutateInById` and four operations `insert/upsert/replace/remove` | No Template `lookupInById` example | Use SDK for `lookupIn` and array/counter specs. |
| Spring Data Couchbase 6.2 docs | Continues describing `mutateInById` / four mutation paths | Does not advertise fluent lookup on Template | Check interfaces/Javadoc before using out-of-scope APIs. |
| Compatible Couchbase Java SDK 3.x | `Collection.mutateIn(...)` is an **SDK API**, independent of Template naming | `Collection.lookupIn(...)` is an SDK API | Call directly when full KV capabilities are needed. |

**Scope disclaimer:** This module does not specify a pinned resolved version in the prompt. Therefore, this lesson does not claim a specific project runs 5.5, 6.1, or 6.2. On real systems, obtain the active version from dependency resolution/Javadoc rather than inferring from module names.

## 4. What Does the Template API Provide Starting in Spring Data Couchbase 5.1?

The Javadoc for `ExecutableMutateInByIdOperation` states `Since: 5.1`. The entry method:

```java
couchbaseTemplate.mutateInById(UserDocument.class)
```

returns a fluent operation where you add paths, scope/collection, and options, ending with `one(entity)` or `all(entities)`.

Fluent methods to know:

| Method | Contract Meaning |
| --- | --- |
| `mutateInById(Class<T>)` | Starts a KV mutation for entity type `T`. |
| `withInsertPaths(String...)` | Adds property paths to insert. |
| `withUpsertPaths(String...)` | Adds property paths to upsert. |
| `withReplacePaths(String...)` | Adds property paths to replace. |
| `withRemovePaths(String...)` | Adds property paths to remove. |
| `withCasProvided()` | Requests passing CAS from entity/`@Version` during mutation. |
| `inScope(String)` | Selects scope when permitted by API/version. |
| `inCollection(String)` | Selects target collection via fluent routing. |
| `withDurability(...)` | Selects durability policy per supported overload. |
| `withExpiry(Duration)` | Selects expiry policy per available method. |
| `withOptions(MutateInOptions)` | Passes SDK mutate options per verified API. |
| `one(T)` | Executes against a single entity with an ID. |
| `all(Collection<? extends T>)` | Processes a collection of entities per API contract; not a multi-document transaction. |

This is the **method surface** described in the corresponding Javadoc, not a guarantee that every overload or chaining order stays identical across versions. Some methods return intermediate fluent types, so check actual signatures when changing call order.

### 4.1. Four Operations Described in Template Documentation

- **Insert path**: adds only when the path does not yet exist.
- **Upsert path**: creates or overwrites the value at the path under a valid JSON tree.
- **Replace path**: modifies only a path that already exists.
- **Remove path**: deletes the specified path.

Do not confuse `withUpsertPaths("address.city")` with `upsertById(UserDocument.class).one(user)`:

- The first intends to modify **a sub-path**.
- The second intends to upsert **the entire document** via entity mapping.

## 5. Practical Example: Updating an Address via `CouchbaseTemplate`

A minimal entity:

```java
package com.example.users;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class UserDocument {

    @Id
    private String id;

    @Field("address")
    private Address address;

    @Version
    private Long version;

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public Address getAddress() { return address; }
    public void setAddress(Address address) {
        this.address = address;
    }

    public Long getVersion() { return version; }
    public void setVersion(Long version) {
        this.version = version;
    }
}
```

`Address` is a plain Java bean:

```java
package com.example.users;

public class Address {
    private String city;
    private String street;

    public String getCity() { return city; }
    public void setCity(String city) {
        this.city = city;
    }

    public String getStreet() { return street; }
    public void setStreet(String street) {
        this.street = street;
    }
}
```

Corresponding JSON document (illustrative):

```json
{
  "_class": "com.example.users.UserDocument",
  "address": {
    "city": "Da Nang",
    "street": "Hai Chau"
  },
  "preferences": {
    "locale": "vi-VN"
  }
}
```

Document key `user::42` lives outside the JSON body.

### 5.1. Upserting a Path Without Sending the Entire Body

```java
UserDocument patch = new UserDocument();
patch.setId("user::42");

Address newAddress = new Address();
newAddress.setCity("Ha Noi");
patch.setAddress(newAddress);

// couchbaseTemplate: injected Spring Data bean.
couchbaseTemplate.mutateInById(UserDocument.class)
    .withUpsertPaths("address.city")
    .one(patch);
```

Expected outcome: only `address.city` changes to `"Ha Noi"`; `address.street` and `preferences.locale` stay unchanged because they are not listed in the mutation paths. **Verify the raw JSON in an integration test** before relying on this with custom converters or complex nested mappings.

This example does not use SDK `MutateInSpec.upsert(...)`. The value is extracted from the `patch` entity and processed along Spring Data's Template path for the running version.

### 5.2. Using `withReplacePaths` When the Field Must Exist

```java
couchbaseTemplate.mutateInById(UserDocument.class)
    .withReplacePaths("address.city")
    .one(patch);
```

`replace` differs from `upsert`: if the path is absent, the operation does not silently create a new field. This is a good choice when the application wants to catch schema-invalid documents.

### 5.3. Inserting a New Path and Removing an Old Path

Separate examples:

```java
couchbaseTemplate.mutateInById(UserDocument.class)
    .withInsertPaths("address.street")
    .one(patch);
```

To remove:

```java
couchbaseTemplate.mutateInById(UserDocument.class)
    .withRemovePaths("address.street")
    .one(patch);
```

Precondition for `insert`: the path does not yet exist and the entity carries the value to insert. Precondition for `remove`: the matching path exists in the document. Do not pass a `patch` missing properties/values expecting the server to fill in defaults.

## 6. Multiple Mutation Paths in a Single Template Call

Javadoc and the reference guide allow chaining multiple path types:

```java
couchbaseTemplate.mutateInById(UserDocument.class)
    .withUpsertPaths("address.city")
    .withReplacePaths("address.street")
    .one(patch);
```

Note that in this snippet, `patch.address.street` needs a value if `withReplacePaths("address.street")` is applied; the example in Section 5 only set `city`. Populate `street` before executing:

```java
patch.getAddress().setStreet("Ba Dinh");

couchbaseTemplate.mutateInById(UserDocument.class)
    .withReplacePaths("address.city", "address.street")
    .one(patch);
```

When specs are sent in **one** KV `mutateIn`, Couchbase performs an atomic mutation at the **single-document** level. If one spec is invalid and the request fails, none of the other paths commit individually.

**Do not confuse** `all(List.of(user1,user2))` with an atomic transaction across multiple documents. It is an API for processing multiple entities per contract; if business rules require "two documents succeed together or fail together," design a transaction or dedicated reconciliation.

### 6.1. Avoid Conflicting Operations on the Same Path

Chaining both `withRemovePaths("address.city")` and `withReplacePaths("address.city")` invites errors or confusing ordering behavior. In migrations, separate schemas and operation steps cleanly; combine specs only when non-conflicting and tested on your actual SDK/server version.

## 7. Reactive Template Has a Matching API

The Javadoc for `ReactiveMutateInByIdOperation` also notes `Since: 5.1`. `ReactiveCouchbaseTemplate.mutateInById(Class<T>)` returns a reactive-style operation.

Example:

```java
import reactor.core.publisher.Mono;

UserDocument patch = new UserDocument();
patch.setId("user::42");

Address address = new Address();
address.setCity("Ha Noi");
patch.setAddress(address);

Mono<UserDocument> changed =
    reactiveCouchbaseTemplate.mutateInById(UserDocument.class)
        .withUpsertPaths("address.city")
        .one(patch);
```

The terminating `one(T)` method on the reactive fluent operation returns `Mono<T>` per Javadoc. The publisher emits an object once the mutation completes; **do not assume this performs a full re-read of the document from the server**. If you need to inspect other fields after the mutation, run a separate read operation.

### 7.1. Testing a Reactive Mutation

With `reactor-test`:

```java
import reactor.test.StepVerifier;

StepVerifier.create(changed)
    .expectNextCount(1)
    .verifyComplete();
```

This only checks completion. Add a raw JSON readback or repository find to confirm the target field updated accurately and unrelated fields remained untouched.

### 7.2. Do Not Turn Reactive into Blocking

Never call `changed.block()` on a production WebFlux event loop to extract a result. Compose the `Mono`, handle error signals and timeouts, and avoid calling blocking `couchbaseTemplate` from reactive controllers when `reactiveCouchbaseTemplate` or the reactive SDK fits the job.

However, `ReactiveCouchbaseTemplate` does not expose extra SDK specs omitted from the fluent API. **Reactive** describes the I/O execution model; it does not mean **expanding the operation set**.

## 8. Does Template Have `lookupInById`?

Answer this by checking **version-matched Javadoc**. In the 5.5 and 6.2 documentation referenced here, Template Sub-document support is limited to **mutations**; no matching fluent `lookupInById(Class<T>)` appears in the documented method surface.

Therefore, when you only want to fetch a few JSON fields by key, the clear path is the Java SDK:

```java
import java.util.List;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.LookupInResult;
import com.couchbase.client.java.kv.LookupInSpec;

// users is the shop.app.users SDK Collection, not java.util.Collection.
LookupInResult result = users.lookupIn(
    "user::42",
    List.of(
        LookupInSpec.get("address.city"),
        LookupInSpec.exists("address.postal_code")
    )
);

String city = result.contentAs(0, String.class);
boolean hasPostalCode = result.exists(1);
```

When you actually want a full valid entity, use Template:

```java
UserDocument user = couchbaseTemplate
    .findById(UserDocument.class)
    .one("user::42");
```

However, Template's `findById` is not Sub-document `lookupIn`. It intends to materialize the entity, which may fetch a body with many fields. **Never claim that a projection or `findByQuery` equals a KV subdoc lookup**: Query service, indexes, and mapping results have different semantics.

### 8.1. Why Not Invent Method Names from the SDK?

Do not write code like:

```java
// Illustration of an UNVERIFIED API in Spring Data Template:
// couchbaseTemplate.lookupInById(UserDocument.class)
//     .withGetPaths("address.city")
//     .one("user::42");
```

That is merely guessing by analogy with `mutateInById`, not proof the API exists. If code fails to compile, check the actual dependency tree and matching Javadoc rather than adding random dependencies to patch around a nonexistent method.

## 9. The Rest of the Sub-document API Lives in the SDK

The Java SDK covers a broader surface than Template's four mutation paths:

| Need | Template Documented API (5.5/6.2) | Java SDK |
| --- | --- | --- |
| Insert JSON path | `withInsertPaths(...)` | `MutateInSpec.insert(...)` |
| Upsert JSON path | `withUpsertPaths(...)` | `MutateInSpec.upsert(...)` |
| Replace JSON path | `withReplacePaths(...)` | `MutateInSpec.replace(...)` |
| Remove JSON path | `withRemovePaths(...)` | `MutateInSpec.remove(...)` |
| Partial JSON read | No fluent lookup in documented Template section | `LookupInSpec.get(...)` |
| Check path existence | No fluent subdoc exists documented | `LookupInSpec.exists(...)` |
| Count array/object elements | No fluent subdoc count documented | `LookupInSpec.count(...)` |
| Increment/decrement counter in body | Not listed as a Template path operation | `MutateInSpec.increment/decrement(...)` |
| Append/prepend/insert into array | Not listed as a Template path operation | `MutateInSpec.arrayAppend/arrayPrepend/arrayInsert(...)` |
| Add unique primitive element | Not listed | `MutateInSpec.arrayAddUnique(...)` |
| XATTR flags and specialized SDK ops | Do not assume fluent equivalents | SDK specs with supported options/xattr |
| CAS on mutation | `withCasProvided()` | `MutateInOptions.cas(cas)` |
| Custom expiry/durability | Fluent `withExpiry/withDurability/withOptions` per version | SDK `MutateInOptions` |

Do not read this matrix as a claim that "Template will never gain other operations." It is **a snapshot of verified versions**. When upgrading, the documentation matching your exact dependency remains the source of truth.

## 10. Java SDK Examples for Operations Template Does Not Directly Support

### 10.1. Reading a Few Paths

```java
import java.util.List;
import com.couchbase.client.java.kv.LookupInResult;
import com.couchbase.client.java.kv.LookupInSpec;

LookupInResult result = users.lookupIn(
    "user::42",
    List.of(
        LookupInSpec.get("address.city"),
        LookupInSpec.count("tags")
    )
);

String city = result.contentAs(0, String.class);
int tagCount = result.contentAs(1, Integer.class);
```

This is a KV operation by document ID, requiring no SQL++ or GSI index.

### 10.2. Incrementing a Counter Inside a Document

```java
import com.couchbase.client.java.kv.MutateInResult;
import com.couchbase.client.java.kv.MutateInSpec;

MutateInResult changed = users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.increment("stats.views", 1)
    )
);

long currentViews = changed.contentAs(0, Long.class);
long updatedCas = changed.cas();
```

The counter increments on the server instead of reading in Java, adding one, and writing back the body. Incrementing does not automatically protect invariants like "monetary balance must stay non-negative," open a multi-document transaction, or emit business audit events.

### 10.3. Appending an Element to an Array

```java
users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.arrayAppend(
            "tags", List.of("vip"))
    )
);
```

In Couchbase Java SDK 3.x, array append/prepend/insert methods take `List<?>` values. Notice `List.of("vip")` rather than assuming an overload taking a scalar string. For array duplicates, decide separately between `arrayAddUnique` and domain validation.

### 10.4. Reactive SDK Lookup

```java
import reactor.core.publisher.Mono;

Mono<String> cityMono = users.reactive()
    .lookupIn(
        "user::42",
        List.of(
            LookupInSpec.get("address.city")
        )
    )
    .map(r -> r.contentAs(0, String.class));
```

`Collection.reactive().lookupIn` differs from `ReactiveCouchbaseTemplate.mutateInById`: both may use Reactor, yet **their inputs, mapping, and capabilities** are different.

## 11. Obtaining the Java SDK Collection from Spring Configuration

Spring Data Template is built on top of the Couchbase SDK. Spring Data documentation explains how to drop down to the SDK directly through beans exposed by `AbstractCouchbaseConfiguration` or the client factory.

Illustrative pattern when the application manages a `Cluster` bean:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;

public final class UserSubdocGateway {
    private final Collection users;

    public UserSubdocGateway(Cluster cluster) {
        this.users = cluster.bucket("shop")
            .scope("app")
            .collection("users");
    }
}
```

Never open or close a `Cluster` connection inside every service method. In real projects, inject `CouchbaseClientFactory` or a pre-configured SDK `Collection` bean rather than opening a separate path. Bean retrieval must match your **Spring configuration version** and the application's routing policy.

### 11.1. Never Mix Up Scopes or Collections

If the `UserDocument` repository is configured for `shop.app.users` while the SDK `Collection` points to `shop._default.users`, the two paths will read/modify **two different datasets** even with identical keys.

When mixing Template and SDK, verify:

- Are bucket, scope, and collection identical?
- Which key does the document ID map to?
- Is the actual JSON field `address.city` or `address.city_name`?
- Is there any environment/stage/tenant mismatch?
- Does RBAC grant the required permissions on that collection?

An adapter should obtain routing configuration from the same managed source to avoid inconsistencies across services.

## 12. Template Property Paths vs. Raw SDK Paths

The Javadoc for `withUpsertPaths(String...)` describes the arguments as **property paths**. Spring Data uses entity type metadata to execute the mutation. Meanwhile, Java SDK `MutateInSpec` uses **stored JSON paths**.

Suppose a Java entity declares:

```java
public class Address {
    @org.springframework.data.couchbase.core.mapping.Field("city_name")
    private String city;

    // Application accessors...
}
```

The server JSON may look like:

```json
{
  "address": {
    "city_name": "Ha Noi"
  }
}
```

When writing code:

- With **Template**, use property paths per contract and verify how your version maps them (never guess which path is accepted when complex annotations/converters are involved).
- With **raw SDK**, the path must be `address.city_name` if that is the actual JSON field name.
- With **SQL++**, predicates and indexes must also target `address.city_name` in the actual JSON.

Important practice: write an integration test that sends a Template mutation, reads **the raw body via the SDK**, and verifies field names and value types. Do not test only with `repository.findById`, because using the same read/write converter can hide a storage-contract mismatch.

### 12.1. Custom Conversions Can Change the Entire Storage Structure

If a converter serializes `Money` as string `"1999|USD"`, then `order.total.amountMinor` is no longer a valid nested JSON path. Calling `withReplacePaths("total.amountMinor")` or `MutateInSpec.replace("total.amountMinor",...)` will fail.

That is a schema/representation conflict, not a Sub-document API bug. Solution: lock down the JSON contract, use explicit DTOs/mappers, and ensure Template, SDK, and SQL++ agree on that representation.

## 13. How Does CAS on Template Differ from Direct CAS on the SDK?

### 13.1. `withCasProvided()` on Template

Per the reference guide, Template mutations **do not send CAS by default**. To protect a previously read version:

```java
UserDocument patch = new UserDocument();
patch.setId("user::42");
patch.setVersion(previousCas); // @Version field holding the previously read CAS
patch.setAddress(newAddress);

couchbaseTemplate.mutateInById(UserDocument.class)
    .withUpsertPaths("address.city")
    .withCasProvided()
    .one(patch);
```

`previousCas` must come from an actual read of the same document. Never hard-code `0L` or pass `schema_version` as CAS. When another writer modifies the document between read and mutate, a CAS conflict occurs.

### 13.2. `MutateInOptions.cas(cas)` on the SDK

```java
import com.couchbase.client.java.kv.MutateInOptions;

users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.replace("address.city", "Ha Noi")
    ),
    MutateInOptions.mutateInOptions()
        .cas(previousCas)
);
```

The SDK path accepts CAS directly in options. It has no awareness of `@Version` on Java entities; the application must supply the CAS value.

### 13.3. Why Is CAS Needed in a Mixed System?

Suppose:

1. Request A reads a `UserDocument` into an entity with `@Version`.
2. Request B uses SDK `mutateIn` to update `stats.views`.
3. Request A calls `save` on the stale entity.

If optimistic locking is configured properly, step 3 is rejected because the document's CAS changed. If the app performs a full-body write without CAS, Request A can overwrite Request B's change.

CAS belongs to **the document**, not an individual path. A change to another field also causes a CAS mismatch; retries must re-read and re-evaluate domain intent. For independent counter increments, server-side mutations typically reduce read-modify-write risk without needing CAS on every increment.

## 14. TTL/Expiry and Durability Cannot Be Inferred from API Layer

Template provides fluent `withExpiry(Duration)` and `withDurability(...)` in the documented versions; the SDK provides matching `MutateInOptions`.

Example setting expiry via Template:

```java
import java.time.Duration;

couchbaseTemplate.mutateInById(UserDocument.class)
    .withUpsertPaths("address.city")
    .withExpiry(Duration.ofMinutes(30))
    .one(patch);
```

**Use only when business logic genuinely intends to change expiry.** If the goal is preserving existing expiry, verify the appropriate API/`MutateInOptions` in your running version (such as the SDK's preserve-expiry option) and test it directly. Never assume `mutateIn` always preserves or always resets TTL across every configuration.

Durability specifies how strongly writes are persisted/replicated, which differs from:

- **Atomicity:** specs in a single `mutateIn` succeed or fail together on one document.
- **CAS:** prevents stale-snapshot writes when the document has changed.
- **SQL++ query consistency:** when GSI/index queries observe the mutation.
- **Transactions:** coordinating multiple documents when strong cross-document invariants are required.

Do not design a "patch" abstraction and claim it automatically solves all four concerns.

## 15. The Java SDK May Have Sub-document Features Template Does Not Expose

Common differences:

### 15.1. Partial-Only `lookupIn`

The SDK supports `get`, `exists`, and `count` across multiple paths in one KV request. If you only need certain fields without fetching the full body, call the SDK or wrap it in a read-only SDK adapter. Do not call Template `findById` and claim you optimized path-level payload size.

### 15.2. Counters

SDK `increment` executes directly on the server. Using Template `findById` → `entity.setViews(entity.getViews()+1)` → `save` is **a different strategy**: you must manage CAS to avoid lost updates. Never invent `withIncrementPaths` just because Template has `withUpsertPaths`.

### 15.3. Array Operations

SDK `arrayAppend/arrayPrepend/arrayInsert/arrayAddUnique` have dedicated semantics for arrays, paths, and indexes. Template `withReplacePaths("tags")` can rewrite **the entire array field**, which is not equivalent to an atomic server-side append without sending the full array.

### 15.4. XATTRs and Specialized Flags

SDK specs can support `xattr()` and XATTR-specific options. Never assume a Template path method switches to XATTRs just because a path starts with a name like `metadata`. XATTRs occupy a separate region from the JSON body and carry distinct security and version-compatibility requirements.

### 15.5. Replica Lookups

The Couchbase Java SDK supports Sub-document replica reads on certain server versions (for example, Couchbase Server 7.6+). This is a **server-conditional SDK capability**; having `ReactiveCouchbaseTemplate` does not imply fluent `lookupInAnyReplica` exists on Template.

## 16. An Adapter Pattern to Avoid Depending on the Wrong API

One clean structure:

```text
UserService
  |
  +-- UserRepository / CouchbaseTemplate
  |     -> read/write full entity or Template mutateInById
  |
  +-- UserSubdocumentGateway
        -> SDK Collection.lookupIn/mutateIn
        -> JSON path whitelist, CAS, error translation
```

The domain interface should not leak raw Java SDK details:

```java
public interface UserPatchPort {
    String readDisplayName(String userId);

    void replaceCity(String userId, String newCity);

    long incrementViews(String userId);
}
```

An adapter can choose:

- `readDisplayName` → SDK `lookupIn` since Template does not document a fluent path lookup in the covered versions.
- `replaceCity` → Template `mutateInById` if entity mapping and converters align; or SDK when raw paths/options are needed.
- `incrementViews` → SDK `MutateInSpec.increment`.
- If the operation spans the whole aggregate or requires domain validation: repository/template full entity with concurrency control.

From the service's viewpoint, everything is **typed operations** rather than letting controllers pass arbitrary paths. An adapter lets you swap implementations after version upgrades without altering business logic.

## 17. Example Adapter: SDK Reads, Template Writes

Illustrative example in a Spring application with injected beans:

```java
import java.util.List;
import java.util.Objects;
import org.springframework.data.couchbase.core.CouchbaseTemplate;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.LookupInSpec;

public final class UserPartialStore {

    private final CouchbaseTemplate template;
    private final Collection users;

    public UserPartialStore(
            CouchbaseTemplate template, Collection users) {
        this.template = Objects.requireNonNull(template);
        this.users = Objects.requireNonNull(users);
    }

    public String displayName(String id) {
        return users.lookupIn(
            id,
            List.of(LookupInSpec.get("profile.display_name"))
        ).contentAs(0, String.class);
    }

    public void changeAddressCity(
            String id, String newCity) {

        if (newCity == null || newCity.isBlank()) {
            throw new IllegalArgumentException("City is required");
        }

        UserDocument patch = new UserDocument();
        patch.setId(id);
        Address address = new Address();
        address.setCity(newCity);
        patch.setAddress(address);

        template.mutateInById(UserDocument.class)
            .withReplacePaths("address.city")
            .one(patch);
    }
}
```

Limitations of this example:

- `users` and Template must access the exact same bucket/scope/collection.
- `UserDocument` and `Address` follow Section 5.
- `profile.display_name` is valid only if the actual body contains that path, even though it was omitted from the minimal `UserDocument` class; use the complete model or matching fixture.
- `changeAddressCity` lacks CAS, authorization, and auditing; it fits only when business rules allow direct single-field mutation.
- If CAS is needed, read the current version and add `withCasProvided()` as shown in Section 13.
- In a reactive deployment, use a non-blocking adapter.

For applications with complex business invariants, build a dedicated persistence adapter that validates before mutating rather than letting every use case pick arbitrary paths and options.

## 18. At Minimum, Test Version-Specific API Variants

An API appearing in Javadoc does not guarantee every snippet online compiles in your project. Verify **two layers**:

1. **Compile-time:** method names, parameter types, return types, and fluent chain order exist in your resolved dependencies.
2. **Runtime:** JSON paths, converters, CAS, TTL, collection routing, and SDK/server behavior match the contract.

### 18.1. Compile-Time Smoke Test

For verified 5.1+ versions:

```java
void compileTemplateMutation(
        CouchbaseTemplate template,
        UserDocument patch) {

    template.mutateInById(UserDocument.class)
        .withUpsertPaths("address.city")
        .one(patch);
}
```

Reactive counterpart:

```java
Mono<UserDocument> compileReactiveMutation(
        ReactiveCouchbaseTemplate template,
        UserDocument patch) {

    return template.mutateInById(UserDocument.class)
        .withUpsertPaths("address.city")
        .one(patch);
}
```

These show method bodies only; test classes need proper imports and bean setup. If a method fails to compile, inspect the actual dependency tree and matching Javadoc first instead of introducing reflection or vague wrappers hiding incompatible APIs.

### 18.2. Do Not Use Runtime Reflection to Guess Business Behavior

You can inspect method signatures via IDE/Javadoc/bytecode, yet never design production code like “if `mutateInById` exists, call via reflection; otherwise silently full-save” without verifying schema behavior. The two write paths differ in CAS semantics, callbacks, and payloads; a fallback must never alter business correctness.

### 18.3. Contract Tests Against Raw JSON

Tests should confirm:

- Only `address.city` changes under Template `withUpsertPaths` or `withReplacePaths`.
- `address.street` and non-patched fields stay intact.
- JSON field names/shapes match `@Field` and custom conversions.
- `_class`/type alias, schema version, and required fields are not lost.
- SDK `lookupIn` reads back the updated field accurately.
- Entity repositories can still load the document after raw SDK mutations.

## 19. Handling Invalid Data and Runtime Errors

| Scenario | Layer Most Likely to Surface It | How to Handle |
| --- | --- | --- |
| `patch` entity missing `@Id` | Template | Validate ID before calling `one(entity)`. |
| Document key does not exist | Template / SDK KV | Distinguish not found from intentional document creation. |
| `replace` path missing | KV subdoc | Fail fast; audit V1/V2 schema. |
| `insert` path already exists | KV subdoc | Do not fall back to upsert if uniqueness matters. |
| Parent has wrong JSON type | KV subdoc | Migration/validation; never overwrite arbitrarily to force an object. |
| `@Field` renamed while SDK path stays old | Raw SDK / SQL++ | Enforce JSON contract; test both read/write paths. |
| Template converter writes string; SDK expects object | Both | Standardize representation or use an explicit mapper. |
| Stale `@Version` | Template with CAS | Re-read/re-evaluate rules; bounded retry. |
| Unintended TTL change | Both | Configure expiry/`preserveExpiry` policy and test metadata. |
| GSI query misses KV mutation | SQL++ | Check query consistency before blaming mapping. |
| `lookupIn` path MISSING/NULL | SDK | Separate existence, nullability, and JSON type. |
| Reactive publisher not subscribed | Reactive API | Subscribe and verify completion/error signals. |
| Timeout after array append | SDK KV | Verify outcome/idempotency before retrying. |

Spring Data Couchbase translates exceptions into the `DataAccessException` hierarchy across many paths; raw SDK calls have their own exception classes and error contexts. Never catch all errors as `RuntimeException` and fall back to `upsert`: that hides CAS conflicts, authorization failures, and data corruption.

## 20. Optimizing Performance and Avoiding Misconceptions About "Partial" Operations

The main reason to use sub-document is reducing payload when reading or editing a small slice. Yet there is no guarantee every Template `mutateInById` beats every SDK `replace` or repository `save` on every workload.

Measure:

- Document size and fraction of fields edited.
- Number of Sub-document specs/paths; Java SDK Sub-document enforces protocol/version limits (e.g., max 16 per request).
- Number of KV round trips; one `lookupIn` followed by one `mutateIn` is two requests.
- Java mapping, JSON serialization, callback, and validation costs.
- CAS conflicts/retries on hot documents.
- Durability and TTL policies.
- GSI maintenance if modified fields are indexed.
- Query consistency when verifying results via SQL++.
- p50/p95/p99 latency and bandwidth under concurrent load.

If business logic must inspect 90% of a document, run complex domain methods, and validate numerous invariants, full entity mapping may be simpler and safer. If you only increment a counter by key, an SDK server-side increment is usually better than get → increment in Java → save.

## 21. Practical Testing: Template, SDK, and Reactive

### 21.1. Shared JSON Fixture

In an isolated test collection, create:

```json
{
  "_class": "com.example.users.UserDocument",
  "address": {
    "city": "Da Nang",
    "street": "Hai Chau"
  },
  "stats": {
    "views": 7
  },
  "tags": ["member"],
  "schema_version": 2
}
```

Key: `user::test::004`. Never run this test against a production collection.

### 21.2. Template Mutation of Exactly One Path

Create entity `patch` with ID `user::test::004`, `address.city = "Ha Noi"`; call:

```java
couchbaseTemplate.mutateInById(UserDocument.class)
    .withReplacePaths("address.city")
    .one(patch);
```

Read raw body via the SDK:

```java
var body = users.get("user::test::004")
    .contentAsObject();

assert "Ha Noi".equals(
    body.getObject("address").getString("city"));

assert "Hai Chau".equals(
    body.getObject("address").getString("street"));
```

This is an example inside a test method; add collection setup, cleanup, and imports. If custom converters are used, add exact type/nesting assertions.

### 21.3. SDK Lookup and Counter

```java
var before = users.lookupIn(
    "user::test::004",
    List.of(
        LookupInSpec.get("stats.views")
    )
);

long oldViews = before.contentAs(0, Long.class);

var changed = users.mutateIn(
    "user::test::004",
    List.of(
        MutateInSpec.increment("stats.views", 1)
    )
);

long newViews = changed.contentAs(0, Long.class);
assert newViews == oldViews + 1;
```

### 21.4. Reactive Template Mutation

```java
Mono<UserDocument> mutation =
    reactiveCouchbaseTemplate.mutateInById(
            UserDocument.class)
        .withUpsertPaths("address.city")
        .one(patch);

StepVerifier.create(mutation)
    .expectNextCount(1)
    .verifyComplete();
```

After the publisher completes, read the raw JSON to confirm the mutation updated the path without losing other data.

### 21.5. Negative Test Cases

- `withReplacePaths("address.postal_code")` when field is absent: expect failure.
- `withInsertPaths("address.city")` when field already exists: expect failure.
- `withCasProvided()` with stale CAS: expect conflict.
- Wrong scope/collection: distinguish missing document from misrouted target.
- `@Field("city_name")` while SDK uses `address.city`: catch contract mismatch.
- Raw SDK array append followed by entity read: confirm array types and required fields remain valid.
- Reactive `Mono` with path error: verify `onError`/`StepVerifier`.
- SQL++ immediately after KV mutation: verify scan consistency before blaming converters.

## 22. Version Upgrade Workflow Without Breaking APIs

A plan for upgrading Spring Boot / Spring Data Couchbase:

1. **Freeze the data contract:** JSON paths, IDs, collections, CAS, TTL, type hints, and formats.
2. **Confirm resolved versions:** Spring Data Couchbase, Java SDK, and server.
3. **Check version-matched Javadoc:** `ExecutableMutateInByIdOperation`, `ReactiveMutateInByIdOperation`, fluent paths, options, return types.
4. **Check unsupported APIs:** do not write Template `lookupInById`/array/counter calls if absent from the Javadoc.
5. **Compile smoke tests:** Template, Reactive Template, and SDK adapters.
6. **Integration tests against server:** actual JSON paths, CAS, TTL, durability, exception mapping, scope/collection routing.
7. **Check read-after-write:** KV and SQL++ GSI with appropriate consistency.
8. **Run canary/benchmark:** latency and error rates before/after upgrade.
9. **Prepare rollback:** verify old code can read new documents and whether schemas changed.
10. **Clean up compatibility code** once all producers/consumers have migrated and been verified.

**Do not** treat a framework upgrade as a reason to force all operations into Template. Keep the SDK wherever it provides required capabilities and the adapter already guards mapping/validation.

## 23. Misconceptions to Avoid

| Misconception | Reality |
| --- | --- |
| "Spring Data Couchbase does not support sub-document." | Versions from 5.1+ document `mutateInById` for four mutation paths, though not the full SDK subdoc API. |
| "If `mutateInById` exists, `lookupInById` must exist too." | Never guess API names; check version-matched Javadoc. |
| "Template always supports increment and array append." | Those capabilities belong to the Java SDK; use them on Template only if your version publishes corresponding APIs. |
| "Template `withUpsertPaths` is the same as `upsertById`." | One modifies paths; the other upserts the full document. |
| "Template methods take a document key + raw JSON value like the SDK." | Fluent Template takes entity type/`one(entity)`; the SDK takes key/spec/value. |
| "Java property names and JSON paths are always identical." | `@Field` and custom converters can alter names and shapes. |
| "Spring Data runs auditing callbacks for every SDK `mutateIn`." | Raw SDK calls bypass the Spring Data entity pipeline. |
| "Template sends `@Version` CAS by default on patches." | Documentation specifies `withCasProvided()` to send CAS; it is not provided by default. |
| "`all(entities)` is a transaction across all entities." | It does not guarantee multi-document atomicity. |
| "Reading via SQL++ is identical to KV `lookupIn`." | Query service/GSI differs from KV Sub-document lookup. |
| "Reactive Template includes every SDK feature." | Reactive changes the execution model, not the available method surface. |
| "Running an example on a newer dependency proves code compiles on an older one." | Application version and documentation version must match. |

## 24. Hands-on Exercises

### Exercise 1 — Verify Dependencies and Javadoc

In a sample project, find the actual resolved `spring-data-couchbase`/`java-client` versions and open the matching Javadoc. Build a table showing presence/absence of `mutateInById`, `withInsertPaths`, `withUpsertPaths`, `withCasProvided`, and `lookupIn` on the SDK `Collection`. Do not infer answers from the "current" doc link.

### Exercise 2 — Template Single-Field Update

Create a `UserDocument` entity with `address.city` and `address.street`. Save the full document via repository, then use `couchbaseTemplate.mutateInById` to update only `city`. Read raw JSON and confirm `street` remained untouched.

### Exercise 3 — Insert/Replace/Remove and Expected Errors

Use `withInsertPaths` to add a new field, call it again when the field already exists, then test `withReplacePaths` and `withRemovePaths`. Record the error types on your running version and explain when to choose insert vs. upsert.

### Exercise 4 — Template CAS

Read an entity with `@Version`, let another client update the document, then run `withCasProvided()` on the stale entity. Observe the conflict, re-read, and re-evaluate business preconditions. Compare with SDK `MutateInOptions.cas(...)`.

### Exercise 5 — SDK Lookup/Counter/Array

Write an SDK adapter that reads `address.city`, increments `stats.views`, and appends to `tags`. Explain why those specs cannot be replaced by an imagined fluent Template method.

### Exercise 6 — Reactive and Collection Routing

Create two test paths: one using `ReactiveCouchbaseTemplate.mutateInById` and one using `Collection.reactive().lookupIn`. Use `StepVerifier` and test both completion and errors. Intentionally misconfigure the collection on one adapter to observe the difference during key reads.

### Exercise 7 — Upgrade/Rollback

Assume an application uses a Spring Data version whose Javadoc lacks `mutateInById`. Build an SDK-based adapter so Sub-document still works, then test upgrading to 5.1+ and decide whether some mutations should move to Template. Keep the JSON contract and CAS/TTL tests identical before and after.

### Self-Check Questions

1. Why can you not infer `CouchbaseTemplate`'s API from the Couchbase Java SDK's API?
2. Which version is `ExecutableMutateInByIdOperation` marked `Since` in Javadoc?
3. What are the four Sub-document mutation types described in the Template reference guide?
4. Does `mutateInById(Class<T>)` accept a Java entity class or a JSON key?
5. Why must `one(patch)` carry an entity ID?
6. How does `withUpsertPaths` differ from `upsertById` in scope of change?
7. How do `withInsertPaths` and `withReplacePaths` differ when a field exists?
8. Is `withRemovePaths` equivalent to setting the field to JSON null?
9. Is a chain of multiple mutation paths on the same document atomic?
10. Does `all(List.of(user1,user2))` automatically create a multi-document transaction?
11. Why is `withCasProvided()` important when an update depends on a snapshot?
12. Does CAS live in `@Version` or `schema_version`?
13. Why does SDK `MutateInOptions.cas(cas)` not automatically read CAS from a Spring entity?
14. Does Template document a fluent `lookupInById` in the 5.5/6.2 documentation?
15. When should you use `LookupInSpec.exists/count` instead of reading the whole entity?
16. Why can `MutateInSpec.increment` and `arrayAppend` not be arbitrarily replaced by field `replace`?
17. Which mechanisms can cause Java property names and JSON field names to differ?
18. Why does raw SDK `mutateIn` not automatically trigger Spring Data auditing callbacks?
19. How should a `Mono<T>` from Reactive Template be verified?
20. Why must you never block on a WebFlux event-loop thread?
21. How do TTL, durability, CAS, and SQL++ query consistency differ?
22. If SQL++ does not see a document immediately after an SDK mutation, what should you check?
23. How can a Spring Boot BOM affect the actual resolved version?
24. Which tests should run before changing the Spring Data version?
25. When should you keep an SDK adapter instead of switching to Template?

## 25. References and Self-Verification Guide

- [Spring Data Couchbase — Template & direct operations (current)](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): fluent Template, `mutateInById`, four mutation path operations, CAS, and exception translation.
- [Spring Data Couchbase — Template & direct operations (5.5)](https://docs.spring.io/spring-data/couchbase/reference/5.5/couchbase/template.html): checking APIs for a specific release line.
- [Spring Data Couchbase — CouchbaseTemplate Javadoc](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/CouchbaseTemplate.html): `mutateInById` methods, API mappings, and operations.
- [Spring Data Couchbase — ExecutableMutateInByIdOperation](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/ExecutableMutateInByIdOperation.html): `Since: 5.1`, fluent operation.
- [Spring Data Couchbase — MutateInByIdWithPaths](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/ExecutableMutateInByIdOperation.MutateInByIdWithPaths.html): `withInsertPaths`, `withUpsertPaths`, `withReplacePaths`, `withRemovePaths`, `withCasProvided`.
- [Spring Data Couchbase — ReactiveCouchbaseTemplate](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/ReactiveCouchbaseTemplate.html): reactive `mutateInById`.
- [Spring Data Couchbase — ReactiveMutateInByIdOperation](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/ReactiveMutateInByIdOperation.html): reactive fluent API and return type.
- [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): `lookupIn`, `mutateIn`, arrays/counters, replicas, XATTRs, CAS, and error behavior.
- [Couchbase Java SDK — Collection API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/Collection.html): SDK `lookupIn/mutateIn` signatures.
- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Document`, `@Id`, `@Field`, `@Version`, and mapping metadata.
- [Couchbase Server — SQL++ CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html): indexes on JSON paths.

> **Conclusion:** **Template supports a version-dependent subset of Sub-document.** Starting in Spring Data Couchbase 5.1, `mutateInById` is documented for `insert/upsert/replace/remove` and optional CAS; for `lookupIn`, counters, arrays, or other SDK specs, use `Collection` when your Template version does not expose the needed API. Every decision should rest on **resolved dependencies + version-matched Javadoc + integration tests against raw JSON**, while protecting routing, CAS, TTL, and business correctness.
