# Configuring Expiry on @Document Across Versions

## 1. Lesson Objectives

In **Spring Data Couchbase**, a document can expire automatically according to the expiration metadata stored by Couchbase Server. A convenient way to describe a default lifetime is the `@Document(expiry = ...)` annotation directly on the Java entity. For example, a 15-minute login session can be expressed with `@Document(expiry = 900)`.

The tricky part is that **annotation configuration is not the entire expiry contract**. Annotation syntax and capabilities depend on the Spring Data Couchbase version; write paths may go through a repository, `CouchbaseTemplate`, the SDK, or SQL++; buckets/collections may enforce `maxTTL`; and updates may preserve or reset the expiration time. Without checking those layers, a value of `900` in source code does not guarantee every document actually lives for 900 seconds.

This lesson is part of the **Expiration** chapter of the **SPRING_DATA_COUCHBASE** module. Concepts such as document mapping, repositories, `CouchbaseTemplate`, SQL++, bucket/scope/collection design, indexes, TTL, CAS, transactions, and reactive APIs all relate to determining **who sets expiry and when**.

After this lesson, you will be able to:

1. Identify the exact Spring Boot, Spring Data Couchbase, Couchbase Java SDK, and server versions before choosing an expiry API.
2. Declare static TTL with `@Document(expiry = ...)` and explain the time unit.
3. Distinguish static TTL from dynamic expiry, absolute deadlines, and `maxTTL`.
4. Recognize the difference between `repository.save(...)` and SDK mutations that bypass the mapper.
5. Verify actual expiry through Couchbase Java SDK metadata.
6. Design tests that protect TTL across dependency upgrades, collection changes, or write-API migrations.

The examples follow the **Spring Boot 3.x / Spring Data Couchbase 5.x / Couchbase Java SDK 3.x** style. For a specific minor/patch release, check the API in the resolved dependencies; do not assume all versions support the exact same expiry extensions.

## 2. Flow from Annotation to Server Data

~~~mermaid
flowchart TD
    A["Java entity: @Document(expiry)"] --> B["Spring Data Mapping Context"]
    B --> C["Repository or CouchbaseTemplate"]
    C --> D["SDK KV mutation"]
    D --> E["Couchbase Server"]
    F["Bucket/collection maxTTL"] --> E
    E --> G["Effective expiry metadata"]
    G --> H["KV get / SQL++ reads document"]
~~~

Setting expiry on an entity matters only when **the write pipeline actually passes through the Spring Data mapper**. A raw SDK call or SQL++ statement does not automatically read Java annotations.

| Layer | Responsibility | What It Does Not Do Automatically |
| --- | --- | --- |
| `@Document(expiry = ...)` | Declares static TTL on entity metadata | Does not create buckets/collections |
| Mapping Context | Reads class metadata per Spring Data version | Does not define server retention policies |
| `CouchbaseRepository` | Entity CRUD via Spring Data infrastructure | Does not apply annotations to standalone SDK mutations |
| `CouchbaseTemplate` | Entity operations with mapping and options | Does not override server limits |
| SDK `Collection` | Sends KV requests using operation options | Does not know Spring Data annotations unless converted by the caller |
| Bucket/collection `maxTTL` | Enforces expiry bounds on the server | Does not modify annotation values in source code |
| Query service/index | Finds documents via SQL++ | Does not automatically create TTL from JSON field names |

**Example:** a repository may write a `LoginSessionDocument` with a 15-minute TTL, while the collection has a 10-minute `maxTTL`. The final effective lifetime must be verified against the server configuration, not just by reading the annotation line.

## 3. Checking the Versions in Use

### 3.1. Four Versions That Affect Behavior

- **Spring Boot:** manages dependencies and auto-configuration when using starters.
- **Spring Data Couchbase:** defines `org.springframework.data.couchbase.core.mapping.Document`, the mapper, repositories, templates, and dynamic expiry capabilities.
- **Couchbase Java SDK:** defines `UpsertOptions`, `GetOptions`, `preserveExpiry`, `Duration`, and `Instant`.
- **Couchbase Server:** enforces expiration, `maxTTL` policies, expired document handling, and collection capabilities.

The Boot/Spring Data/SDK trio can be **overridden** by direct dependencies. Therefore, do not infer the Spring Data version solely from the Boot starter name.

### 3.2. Orientation Table

| Common Version Family | What to Verify |
| --- | --- |
| Boot 2.x and Spring Data Couchbase 4.x | `@Document.expiry` contract, dynamic expiry support, actual Java SDK |
| Boot 3.x and Spring Data Couchbase 5.x | `@Document` API, mapping changes, create/update behavior |
| Projects overriding Spring Data or SDK | Binary compatibility and real API in the dependency graph |
| Server differs from local version | `maxTTL`, collection policies, and metadata inspection |

This table only describes common version families, **not an exact mapping for every patch release**. Each project must inspect its dependency graph.

Gradle example:

~~~bash
./gradlew dependencyInsight --dependency spring-data-couchbase --configuration runtimeClasspath
./gradlew dependencyInsight --dependency java-client --configuration runtimeClasspath
~~~

Maven example:

~~~bash
mvn dependency:tree -Dincludes=org.springframework.data:spring-data-couchbase
mvn dependency:tree -Dincludes=com.couchbase.client:java-client
~~~

These are **commands for you to run in your project when needed**, not executed test results inside this lesson.

### 3.3. Inspecting the Exact Artifact API

Open `org.springframework.data.couchbase.core.mapping.Document` in your IDE or check the Javadoc matching the resolved artifact. Verify:

1. Whether the `expiry` attribute exists, its data type, and its default value.
2. What unit the Javadoc specifies: seconds or another unit.
3. Whether mechanisms like an expiry expression or `@Expiry` exist in that release.
4. How the mapper handles expiry when creating vs. updating a document.
5. Whether there are changes in option preservation or precedence with dynamic expiry.

One way to inspect the annotation attributes present on the classpath:

~~~java
import java.lang.reflect.Method;
import java.util.Arrays;
import org.springframework.data.couchbase.core.mapping.Document;

Arrays.stream(Document.class.getDeclaredMethods())
        .map(Method::getName)
        .sorted()
        .forEach(System.out::println);
~~~

Reflection only helps discover **which attribute names exist**; it cannot replace Javadoc and integration tests for semantics.

## 4. `@Document(expiry = ...)` for Static TTL

Example of a login session in bucket `commerce`, scope `checkout`, collection `sessions`:

~~~java
package com.example.checkout.domain;

import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document(expiry = 900) // 900 seconds = 15 minutes
@Scope("checkout")
@Collection("sessions")
public class LoginSessionDocument {

    @Id
    private String id;

    private String userId;
    private String deviceId;

    protected LoginSessionDocument() {
    }

    public LoginSessionDocument(
            String id, String userId, String deviceId) {
        this.id = id;
        this.userId = userId;
        this.deviceId = deviceId;
    }

    public String getId() { return id; }
    public String getUserId() { return userId; }
    public String getDeviceId() { return deviceId; }
}
~~~

Explanation:

- `@Document(expiry = 900)` describes the default TTL in Spring Data mapping per the confirmed version contract.
- `@Id` identifies the document key; it does not set expiry.
- `@Scope` and `@Collection` identify the sub-keyspace inside the default bucket.
- `expiry = 900` is **not 900 milliseconds**; typically this annotation value represents seconds.

When TTL is applied properly on document creation at 10:00, the expected expiration time is around 10:15. However, if another `save` happens at 10:10, the new expiration time depends on the mapper's update behavior and the server. Do not draw conclusions from the annotation alone.

### 4.1. Compile-Time Constants for Expiry

You can avoid magic numbers by using Java constants:

~~~java
public final class ExpiryPolicy {
    public static final int LOGIN_SESSION_SECONDS = 15 * 60;
    public static final int OTP_SECONDS = 5 * 60;

    private ExpiryPolicy() {
    }
}
~~~

~~~java
@Document(expiry = ExpiryPolicy.LOGIN_SESSION_SECONDS)
public class LoginSessionDocument {
    // @Id and other fields
}
~~~

Annotation arguments must be **compile-time constants** matching the attribute type. You cannot pass a method call result directly as a numeric annotation value:

~~~java
// Does not compile if the expiry attribute requires an integer constant:
@Document(expiry = java.time.Duration.ofMinutes(15))
public class InvalidSession {
}
~~~

If the policy requires a `Duration` computed at runtime per entity, you must choose a dynamic expiry mechanism supported by your release or a different mutation API.

## 5. Correct Import Is the First Prerequisite

Spring projects with multiple data stores make it easy to import the wrong `@Document`.

Correct:

~~~java
import org.springframework.data.couchbase.core.mapping.Document;
~~~

Do not use an annotation from another data store and expect Spring Data Couchbase to understand that metadata:

~~~text
org.springframework.data.mongodb.core.mapping.Document
~~~

Spring Data Couchbase requires proper entity scanning and mapping context setup. A class with the right annotation located outside the entity scan package or an unregistered repository will also prevent code from issuing the expected mutations.

`@Document` is class metadata, not a Spring `@Component`; an entity does not become an injectable singleton bean simply by being annotated.

## 6. End-to-End Example with Spring Boot and Repository

Common dependency:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-couchbase</artifactId>
</dependency>
~~~

`application.yml`:

~~~yaml
spring:
  couchbase:
    connection-string: "${CB_CONNECTION_STRING:couchbase://127.0.0.1}"
    username: "${CB_USERNAME}"
    password: "${CB_PASSWORD}"
  data:
    couchbase:
      bucket-name: "${CB_BUCKET:commerce}"
~~~

Repository:

~~~java
package com.example.checkout.repository;

import com.example.checkout.domain.LoginSessionDocument;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface LoginSessionRepository
        extends CouchbaseRepository<LoginSessionDocument, String> {
}
~~~

Service:

~~~java
package com.example.checkout.service;

import com.example.checkout.domain.LoginSessionDocument;
import com.example.checkout.repository.LoginSessionRepository;
import org.springframework.stereotype.Service;

@Service
public class LoginSessionService {

    private final LoginSessionRepository repository;

    public LoginSessionService(LoginSessionRepository repository) {
        this.repository = repository;
    }

    public LoginSessionDocument create(
            String id, String userId, String deviceId) {
        return repository.save(
                new LoginSessionDocument(id, userId, deviceId)
        );
    }
}
~~~

**Deployment prerequisites:** bucket `commerce`, scope `checkout`, and collection `sessions` already exist; the user has KV permissions; starter/beans/scanning work; and the connection string and TLS match the environment. Annotations do not create resources on Couchbase Server.

When repository `save` succeeds, you still need to **read the actual expiry metadata** to prove the mapping annotation took effect. A test that only checks whether the repository bean exists is insufficient.

## 7. Static TTL Does Not Mean an Absolute Deadline

Suppose an OTP code is valid for exactly 5 minutes from issuance:

~~~text
10:00 Issue code, deadline = 10:05
10:03 Record a failed verification attempt
10:05 Code must expire
~~~

If recording the failed attempt uses a mutation that applies a new 5-minute TTL at 10:03, the deadline may shift to 10:08. That violates the policy.

Three models:

| Model | Meaning | Example |
| --- | --- | --- |
| Static TTL on creation | Document lives N seconds from write time | Simple shopping cart |
| Preserve expiry | Keep existing deadline when updating | Non-extending OTP |
| Absolute deadline | Expires at an exact fixed timestamp | Verification code/campaign with hard cutoff |

`@Document(expiry = 300)` only expresses the entity type's default duration. If you need **exactly 10:05 even after updates**, you must know whether the mutation preserves expiry, and you may need to actively use metadata preservation or a fixed `Instant` timestamp.

## 8. `expiry = 0`, Omitting Expiry, and maxTTL

A product entity typically does not need a static TTL:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class ProductDocument {

    @Id
    private String id;
    private String sku;
    private String name;

    protected ProductDocument() {
    }

    public ProductDocument(String id, String sku, String name) {
        this.id = id;
        this.sku = sku;
        this.name = name;
    }

    public String getId() { return id; }
    public String getSku() { return sku; }
    public String getName() { return name; }
}
~~~

In many versions, the default `expiry` value on the annotation is 0. It typically means no lifetime is declared at the **entity/document level**. However, keep in mind:

- **Bucket/collection maxTTL:** the server may enforce an expiry cap even if the application declares none.
- **Intentional deletion:** data can still be deleted manually or through business workflows.
- **Existing mutations:** rewriting a document that previously had an expiry may keep or reset expiry depending on the operation.
- **Retention and backups:** expiry does not guarantee data is physically erased immediately from all replicas/backups.

Do not treat `@Document(expiry = 0)`, an SDK mutation **without passing expiry**, and SDK `preserveExpiry(true)` as the same operation. **Not setting a new expiry** is different from **preserving an existing expiry**.

### 8.1. maxTTL Can Change the Outcome

Suppose:

~~~text
Bucket: commerce
└── Scope: checkout
    ├── sessions      (maxTTL 1 hour)
    ├── otp_codes     (maxTTL 5 minutes)
    └── audit_records (long-term retention policy)
~~~

If an entity declares `expiry = 3600` but the server sets a lower `maxTTL`, the effective TTL may be capped. If an entity declares no TTL but the collection still has a `maxTTL`, the document can still expire.

The precedence and inheritance behavior of `maxTTL` between buckets and collections must be verified on your **actual Couchbase Server version**. This is a server configuration, not an arbitrary Spring Data YAML property.

## 9. Dynamic Expiry Across Versions

Many business cases require per-instance TTLs or fixed deadlines:

- Cart: 30 minutes from the latest edit.
- OTP: 5 minutes from issuance, not reset on update.
- Session: 20-minute idle timeout and 8-hour absolute lifetime.
- Campaign: expires at a specific UTC date and time.

`@Document(expiry = 900)` has a fixed value for the entire class. Some Spring Data Couchbase versions offer features related to **expiry expression** or `@Expiry` to describe values computed from the entity; however, syntax, data types, annotation placement, precedence, and update behavior must be verified in your exact version.

**Selection workflow:**

1. Open `Document` and related expiry annotations in your dependency's Javadoc.
2. Check whether an expression attribute or dynamic expiry annotation is genuinely supported by the release.
3. Check SpEL syntax, allowed temporal/value types, units, and precedence relative to static TTL.
4. Create two entity instances with different lifetimes and inspect expiry metadata after saving.
5. Test both create **and** update; do not verify only the initial insert.
6. If the mapping API cannot express the exact policy, use SDK `Duration`/`Instant` or an appropriate `CouchbaseTemplate` extension point.

Do not copy an `expiryExpression` or `@Expiry` snippet from a different release into production without verifying the API. Having a similarly named method or annotation is not enough to guarantee metadata takes effect.

### 9.1. Do Not Confuse JSON Properties with Expiry Metadata

A Java/JSON field named `expiresAt` is just business data. Couchbase does not automatically treat it as the document's expiration time. If an application stores `expiresAt` in JSON while also setting expiry metadata, it must keep them consistent or define which one is the source of truth.

## 10. Setting Expiry Directly with the Couchbase Java SDK

If the mapper API does not support the required policy, Couchbase Java SDK 3.x generally lets you specify the lifetime on the mutation.

Relative TTL:

~~~java
import java.time.Duration;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.UpsertOptions;

// carts: Collection handle for commerce.checkout.carts.
carts.upsert(
        "cart::u-42",
        JsonObject.create().put("itemCount", 2),
        UpsertOptions.upsertOptions()
                .expiry(Duration.ofMinutes(30))
);
~~~

Absolute deadline:

~~~java
import java.time.Instant;

Instant deadline = Instant.parse("2026-12-01T00:00:00Z");

campaigns.upsert(
        "campaign::WINTER",
        JsonObject.create().put("name", "Winter"),
        UpsertOptions.upsertOptions().expiry(deadline)
);
~~~

`Duration` expresses "how much longer to live," while `Instant` expresses "when to expire." These types avoid manually encoding a raw number of seconds where it is ambiguous whether it means relative duration or Unix epoch.

**Important:** SDK `upsert` does not automatically read `@Document(expiry = ...)` from a Java class, nor does it implicitly run Spring Data converters or optimistic locking. When mixing repositories and the SDK, synchronize TTL policy, JSON schema, CAS, and idempotency.

### 10.1. Raw Numeric Expiry Rules and the 30-Day Boundary

Some historical Couchbase protocols and APIs have a rule for numeric expiry values: short durations are interpreted relatively, while large values may be interpreted as an absolute Unix timestamp, often cited around the 30-day boundary.

Because this rule can differ across server versions and APIs, avoid passing raw integers without verifying semantics. In the Java SDK, prefer `Duration.ofDays(45)` for a relative duration, and `Instant` for a specific end time.

## 11. Updates: Reset or Keep the Existing Deadline?

A document is created at 10:00 with a 15-minute TTL. At 10:10 the application modifies a field. The result can follow one of these patterns:

~~~mermaid
sequenceDiagram
    participant App as Application
    participant DB as Couchbase
    App->>DB: 10:00 create document TTL 15 min
    Note over DB: Expected deadline 10:15
    alt Set new TTL
      App->>DB: 10:10 mutation TTL 15 min
      Note over DB: Expected deadline shifts to 10:25
    else Preserve expiry
      App->>DB: 10:10 mutation preserve expiry
      Note over DB: Keeps deadline 10:15
    end
~~~

For SDK mutations that support it, you can preserve expiry:

~~~java
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.ReplaceOptions;

products.replace(
        "product::SKU-001",
        JsonObject.create().put("name", "Updated"),
        ReplaceOptions.replaceOptions().preserveExpiry(true)
);
~~~

**Warning about the code above:** `replace` overwrites the entire document content. If the original document has multiple fields, JSON containing only `name` will drop the other fields; this snippet only illustrates the preserve option. In production, read/merge all data, use sub-document operations, or apply an appropriate update approach.

Preserving expiry **is not CAS**. If two requests modify the same document concurrently, add CAS/`@Version` when business logic requires optimistic concurrency.

### 11.1. Intentional Extension with `touch`

~~~java
import java.time.Duration;

carts.touch("cart::u-42", Duration.ofMinutes(30));
~~~

`touch` updates expiry metadata without modifying JSON content. Use it for sessions/carts only when the interaction is permitted to extend the lifetime. Do not call `touch` unconditionally on every read if an absolute lifetime limit applies.

### 11.2. Session Hard Deadline

Suppose:

~~~text
issuedAt:            09:00
absoluteDeadline:    17:00
lastActivity:        16:50
idleDeadline:        17:10
effectiveDeadline:   17:00
~~~

If you only use `@Document(expiry = 1200)` and update the session at 16:50, the deadline can be pushed to 17:10, violating the hard deadline. The correct policy must take the **earlier** of the idle and absolute deadlines, using dynamic expiry or the `Instant` API and consistent update handling.

## 12. Verifying Expiry Metadata Instead of Guessing

After `repository.save(...)`, read the expiry using the SDK on the **exact collection**:

~~~java
import com.couchbase.client.java.kv.GetOptions;

var result = sessions.get(
        "session::u-42",
        GetOptions.getOptions().withExpiry(true)
);

result.expiryTime().ifPresent(expiry ->
        System.out.println("Expiry: " + expiry)
);
~~~

`withExpiry(true)` requests expiry metadata per supported APIs; `expiryTime()` typically returns an optional value. If no expiry is present, verify the semantics for your SDK version rather than assuming an arbitrary timestamp.

This is a **better source of verification** than merely reading `@Document`, because it reflects the actual mutation combined with server policy.

### 12.1. Verification Procedure

1. Write a test document with a unique key via the repository.
2. Immediately read it using SDK `get` with expiry metadata.
3. Compare the returned expiry timestamp against the write time and expected TTL, allowing reasonable tolerance.
4. Update the same entity via the repository and read metadata again.
5. Update via the SDK with preserve expiry; compare.
6. Test in a collection with a known `maxTTL` policy.
7. Verify reactive pipelines with an actual subscription rather than only constructing a `Mono`.

Do not simply sleep for 3 seconds and assert the document disappears at the exact final millisecond: timer resolution, scheduling, and server reclamation can make the test flaky.

### 12.2. Logical Expiry Differs from Physical Reclamation

Once expired, a document is generally no longer considered valid for KV operations. However, physical storage may be reclaimed on different background schedules and compaction/purge cycles. TTL does not prove all replicas, snapshots, or backups have been physically erased at a given moment.

## 13. Unit Testing to Guard Annotation Policy

A tiny unit test can catch accidental edits to constants:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.data.couchbase.core.mapping.Document;

import static org.assertj.core.api.Assertions.assertThat;

class SessionAnnotationTest {

    @Test
    void sessionExpiryIsFifteenMinutes() {
        Document meta =
                LoginSessionDocument.class.getAnnotation(Document.class);

        assertThat(meta).isNotNull();
        assertThat(meta.expiry()).isEqualTo(900);
    }
}
~~~

This test **only checks annotation metadata**; it does not prove the mapper applies TTL or that the server preserves lifetimes on update. That is why an integration test is needed alongside it.

## 14. Integration Tests to Prove Real TTL Behavior

An integration test outline using a repository and the SDK:

~~~java
import java.time.Instant;
import java.util.UUID;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetOptions;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class LoginSessionExpiryIT {

    private final LoginSessionRepository repository;
    private final Collection sessions;

    LoginSessionExpiryIT(
            LoginSessionRepository repository,
            Collection sessions) {
        this.repository = repository;
        this.sessions = sessions;
    }

    @Test
    void saveAppliesExpiry() {
        String id = "session::test::" + UUID.randomUUID();
        Instant before = Instant.now();

        repository.save(new LoginSessionDocument(
                id, "test-user", "test-device"
        ));

        var read = sessions.get(
                id, GetOptions.getOptions().withExpiry(true)
        );

        Instant deadline = read.expiryTime().orElseThrow();
        assertThat(deadline).isAfter(before);
        // Additional assertion near 15 minutes with clock/server tolerance.
    }
}
~~~

**This is a skeleton, not a standalone runnable test.** It assumes the test fixture injects the proper repository/`Collection` and the Couchbase test server has the corresponding bucket/scope/collection. You must add Spring test context, setup, and cleanup to run it for real. A `Collection` for the right scope is typically obtained from `CouchbaseClientFactory` or a test fixture; do not assume Boot automatically registers a `Collection` bean for your specific keyspace.

A regression test suite should cover:

| Test | What It Verifies |
| --- | --- |
| Insert with annotation | Static TTL is applied |
| Re-save entity | Deadline resets or preserves per policy |
| SDK update after repository | SDK path includes appropriate options |
| `maxTTL` lower than annotation | Server enforces the cap properly |
| Entity `expiry = 0` | No TTL when collection does not enforce `maxTTL` |
| Dynamic expiry if supported | Each instance receives its own deadline |
| Reactive save | Mutation occurs on subscribe, TTL takes effect |
| Retry / ambiguous write | Does not extend OTP or corrupt the deadline |

## 15. Reactive Does Not Change Expiry Fundamentals

With `ReactiveCouchbaseRepository`, mapping annotations remain at the entity layer, while saving the document happens inside a reactive publisher:

~~~java
import reactor.core.publisher.Mono;

public Mono<LoginSessionDocument> create(
        ReactiveLoginSessionRepository repository,
        LoginSessionDocument entity) {
    return repository.save(entity);
}
~~~

- Simply constructing a `Mono` **does not mean the document has been written**.
- `Mono.timeout(Duration.ofSeconds(2))` is a pipeline timeout, **not** a document TTL.
- Retries/resubscriptions can repeat the mutation; if each mutation applies a relative TTL, the deadline can shift.
- Cancellation does not guarantee an operation already sent to Couchbase is rolled back.
- WebFlux applications should not call `block()` on an event-loop thread just to wait for expiry.

If a reactive API uses the SDK directly, it also does not read Spring Data annotations automatically; expiry must flow through the proper mapping pipeline or operation options.

## 16. Interactions with CAS, Transactions, and SQL++

### 16.1. CAS / `@Version`

TTL is when a document expires; CAS is the mechanism controlling **update conflicts**. A document can expire while two requests are competing to update it. Distinguish:

- Document not found due to expiration or deletion.
- CAS mismatch due to a changed version.
- Operation timeout when the client does not receive a response within its budget.

`@Document(expiry)` does not prevent lost updates on its own. When using `@Version` or CAS, keep the expiry policy intact across mutations.

### 16.2. Transactions

Document lifetime is distinct from transaction timeouts and commit/rollback conditions. Do not use `@Document(expiry = 900)` as a "timer" to automatically commit or abort a transaction at minute 15.

### 16.3. SQL++ and Indexes

SQL++ via the Query service does not automatically read entity annotations when executing `UPDATE` or `UPSERT` statements. If code switches from a repository to a SQL++ mutation, verify the expiration semantics of that statement in the server version being used.

Querying by attributes such as `findBySku(...)` may require a secondary index; `findById(...)` typically uses KV. Not seeing a document via SQL++ is insufficient to conclude its TTL has expired; check the keyspace and KV by ID first.

## 17. Version Upgrades and Write-Path Changes

When upgrading Spring Boot or Spring Data Couchbase:

1. Capture the dependency graph before and after.
2. Read the Javadoc of `@Document` along with advanced expiry annotations.
3. Compare insert/update behavior using the same test fixture.
4. Verify defaults/precedence between the mapper and operation options.
5. Check bucket/collection `maxTTL` policies in staging and production.
6. Check reactive and transaction paths if the project uses them.
7. Monitor expired document counts, p95/p99 latency, and document-not-found errors by keyspace after rollout.

Example of a refactor that changes policy:

~~~java
// Before: Spring Data entity mapping reads @Document.
sessionRepository.save(session);
~~~

~~~java
// After: raw SDK does not read Java annotations.
sessions.upsert(
        session.getId(),
        JsonObject.create().put("userId", session.getUserId())
);
~~~

Without configuring `UpsertOptions.expiry(...)`, the latter write path can produce a different expiry than before. This is a **data behavior change**, not just a performance optimization.

## 18. Common Mistakes

| Symptom | Cause to Check | Remediation |
| --- | --- | --- |
| `@Document(expiry = ...)` does not compile | Wrong import or API version | Check resolved dependency/annotation |
| `900` interpreted as 900 ms | Misunderstanding annotation unit | Check Javadoc and tests |
| Document disappears early | Server `maxTTL` or wrong deadline | Check collection/bucket and metadata |
| Document lives longer than expected | Save/replace/touch resets TTL | Verify update semantics |
| SDK update does not preserve TTL | SDK does not read annotations | Add operation options / preserve expiry |
| OTP extended on retry | Relative TTL applied on every mutation | Keep absolute deadline or preserve |
| `expiry = 0` yet still expires | Non-zero `maxTTL` or another deletion | Check server policy |
| Entity not mapped properly | Wrong keyspace, entity scan, repository scan | Check Spring Data configuration |
| Query misses document while KV still has it | Query service / index / consistency | Diagnose SQL++ separately |
| Test fails intermittently | Assertion too close to boundary | Poll with deadline, use isolated keys |
| Upgrade changes TTL | API/mapper/server config differences | Run metadata regression tests |
| Reactive save does not write | Publisher never subscribed | Check subscription and signals |
| Document content differs after replace | Replace overwrites full content | Merge or use sub-document operations |

### 18.1. Inspection Tree

~~~mermaid
flowchart TD
    A["Actual TTL differs from expectation"] --> B{"Correct Couchbase @Document imported?"}
    B -- "No" --> C["Fix import/mapping"]
    B -- "Yes" --> D{"Does mutation go through Spring Data?"}
    D -- "No" --> E["Check SDK/SQL++ expiry options"]
    D -- "Yes" --> F["Check version, mapper, update path"]
    E --> G["Check bucket/collection maxTTL"]
    F --> G
    G --> H["Read expiry metadata"]
    H --> I["Verify reset/preserve/touch"]
    I --> J["Add integration regression test"]
~~~

## 19. Scenario Exercise

A `checkout-service` manages four types of data:

~~~text
Bucket: commerce
Scope: checkout
├── sessions
├── otp_codes
├── carts
└── orders
~~~

Business requirements:

- Session: 15-minute idle TTL, 8-hour maximum hard deadline.
- OTP: 5 minutes from issuance, not extended after wrong attempts.
- Cart: 30 minutes from the latest cart edit.
- Order: does not auto-expire under login session policies.

After a Spring Boot upgrade, the team replaced part of repository saves with SDK upserts. Sessions now have inconsistent lifetimes; OTPs sometimes live longer than 5 minutes; and a new collection holding orders has a 24-hour `maxTTL`.

**Practice Tasks:**

1. Verify the running Boot, Spring Data, SDK, and server versions.
2. Analyze what `@Document(expiry = 900)` can and cannot do.
3. Explain why an 8-hour hard deadline should not rely solely on a 15-minute TTL on every update.
4. Show how to preserve the OTP deadline when recording failed verification attempt counts.
5. Describe setting `UpsertOptions.expiry(...)` or preserving expiry for the SDK path.
6. Check and fix `maxTTL` if orders must live long-term.
7. Design an integration test comparing repository save, SDK update, and reactive save.
8. State how CAS/`@Version` prevents update conflicts without altering TTL.

**Guided Answers:** Static annotations suit default durations; other deadlines and write paths require dynamic expiry mechanisms or explicit operation options. The SDK does not read the mapper automatically; server `maxTTL` must always be factored in. Reading metadata and writing behavioral tests is how you prove the outcome.

## 20. Adoption Checklist

- [ ] Verified actual versions of Boot, Spring Data, SDK, and Couchbase Server.
- [ ] Imported `org.springframework.data.couchbase.core.mapping.Document` correctly.
- [ ] Checked unit, default value, and type of `expiry` in the release Javadoc.
- [ ] Confirmed static TTL truly fits every entity instance of the class.
- [ ] Checked `expiryExpression`/`@Expiry` support before using dynamic expiry.
- [ ] Defined policy for create/update: reset, preserve, or use an absolute deadline.
- [ ] Verified bucket/collection `maxTTL` in target environments.
- [ ] Ensured SDK/SQL++ paths do not accidentally bypass mapper TTL.
- [ ] Read expiry metadata after writes in integration tests.
- [ ] Tests use unique keys, clock tolerance, and reasonable polling deadlines.
- [ ] Added regression tests when upgrading versions or changing keyspaces.
- [ ] Mutation retries account for idempotency and ambiguous timeouts.
- [ ] Reactive subscriptions are actually executed in tests.
- [ ] Did not confuse TTL with KV timeouts, Query timeouts, CAS, or transaction deadlines.
- [ ] Did not treat TTL as an immediate physical erasure guarantee across all replicas/backups.

## 21. Summary

`@Document(expiry = ...)` is a concise way to express a **default static TTL** in Spring Data Couchbase. A value such as `@Document(expiry = 900)` typically denotes 900 seconds under the corresponding annotation contract. However, the outcome on the server still depends on the mapper version, mutation path, `maxTTL` policy, update behavior, and business deadlines.

To use it safely, **check versions first and verify metadata afterward**, clearly distinguish static vs. dynamic TTL and preserve vs. reset behavior, and prove behavior with integration tests. That way, repositories, `CouchbaseTemplate`, SQL++ indexes, CAS, transactions, and reactive APIs can work together without unintentionally altering document lifetimes.
