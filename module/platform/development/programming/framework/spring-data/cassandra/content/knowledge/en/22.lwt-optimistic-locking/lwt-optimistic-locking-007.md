# OptimisticLockingFailureException When Writing from a Stale Version

## 1. Opening Scenario: Two Requests Editing the Same Record

Suppose a Spring Boot application uses **Spring Data Cassandra** to manage customer preferences. Two browser tabs load the preferences for `customer_id = K`:

- **Request A** reads preferences with `version = 7` and changes the display theme to `dark`.
- **Request B** also read `version = 7`, but wants to change it to `light`.
- A saves first and succeeds. B saves later, still holding the read version **7**.

If only unconditional `UPDATE` statements are used, both changes can be accepted by Cassandra; the final value is reconciled by **write timestamp**, not necessarily according to user intent. The application risks a **lost update**: one person silently overwrites another person's change.

**Optimistic locking** solves a specific requirement: *allow a write based on a previously read version only if the version stored in Cassandra still matches*. If the version has changed, the application receives a conflict instead of silently overwriting.

In Spring Data Cassandra, an entity with `@Version` can use optimistic locking on supported persistence paths. When updating from a **stale version**, Spring Data can throw:

```java
org.springframework.dao.OptimisticLockingFailureException
```

This exception is not a claim that "the database is broken"; during write contention, it is usually a **valid signal** for the business layer to handle the conflict.

### After This Lesson, You Will Be Able To

1. Explain why `@Version` and **lightweight transactions (LWT)** are connected in Cassandra.
2. Create versioned entities/repositories and understand the difference between new and persisted entities.
3. Recognize a **stale entity**: an object still holding an old version after the row was updated.
4. Catch and handle `OptimisticLockingFailureException` without accidentally losing updates.
5. Distinguish **CAS conflicts** from write timeouts, unavailable errors, connection errors, and schema errors.
6. Write integration tests with two copies of the same entity and verify that one update is rejected.
7. Evaluate LWT cost, consistency levels, retries, partition keys, and write paths that can bypass versioning.

This lesson belongs to the **LWT and Optimistic Locking** chapter of the `SPRING_DATA_CASSANDRA` module, focusing on accessing Apache Cassandra via entity mapping, repositories, `CassandraTemplate`, and CQL in alignment with the distributed data model.

> Code snippets assume modern Spring Data Cassandra (e.g., 4.x), Java Driver 4.x, and Java 17. How the framework initializes/increments versions, the exact generated CQL statements, and specific exceptions must be verified via integration tests on your project's version. We focus on **behavioral contracts**, without claiming identical generated CQL strings across every release.

## 2. How Optimistic Locking Looks from the Application

The core of optimistic locking is **read first, check at write time**. The system does not hold a long-lived pessimistic lock while the user edits a form.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant App as Spring Data Cassandra
    participant DB as Cassandra

    A->>App: findById(K)
    B->>App: findById(K)
    App->>DB: SELECT K
    DB-->>App: version = 7
    App-->>A: Entity version = 7
    App-->>B: Entity version = 7
    A->>App: save(entity version 7)
    App->>DB: UPDATE ... IF version = 7
    DB-->>App: [applied] = true
    App-->>A: Success, new version
    B->>App: save(entity version 7)
    App->>DB: UPDATE ... IF version = 7
    DB-->>App: [applied] = false
    App-->>B: OptimisticLockingFailureException
```

`UPDATE ... IF version = 7` in the diagram is an **illustrative CQL model** of the version guard condition, not an exact trace of every Spring Data Cassandra release.

We separate three concepts:

| Concept | Meaning | Not Equivalent To |
| --- | --- | --- |
| `@Version` | Java property managed by Spring Data to track versions and support optimistic locking. | A timestamp column `updated_at`, or a multi-table transaction. |
| **LWT / CAS** | Cassandra evaluates the `IF ...` condition through an appropriate consensus protocol. | JVM locks, `synchronized`, or unconditional CQL writes. |
| `OptimisticLockingFailureException` | Spring signals that a versioned write operation could not complete per contract. | Every network error, every write timeout, or proof that another writer was definitely the sole cause. |

**Not every Cassandra update uses LWT.** Normal writes have **upsert** semantics and may not check whether the row exists or its current version. Only **conditional** write paths provide version-based conflict checking.

## 3. Preparing a Table with Primary Key and Version Column

Business example: storing display preferences per customer. The primary access path is **read/update by ID**, so a single partition key suffices.

### 3.1. Creating a Keyspace for the Lab Environment

```sql
-- Intended only for a single node in DC dc1 while learning.
CREATE KEYSPACE IF NOT EXISTS learning
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 1
};
```

**RF=1 cannot simulate quorum fault tolerance of RF=3.** When measuring LWT latency/failure behavior, use a multi-node test cluster with properly configured RF and local DC.

### 3.2. Creating a Table with Version as a Regular Column

```sql
CREATE TABLE IF NOT EXISTS learning.preferences_by_customer_id (
    customer_id uuid PRIMARY KEY,
    theme text,
    language_code text,
    version bigint
);
```

Here:

- `customer_id` is the **primary key** and **partition key**; LWT for a row operates on this exact key.
- `theme` and `language_code` are mutable attributes.
- `version bigint` is the column used to verify version; **do not put version into the primary key**. Putting version into the key turns each version into **a different row**, breaking single-row versioned update checks.

**Do not use `@Version` as a substitute for key design.** When a table has a composite primary key, every update/insert condition must still identify the exact row via its corresponding key components. Version serves concurrency control, not partition distribution or paging.

### 3.3. Why Does the Example Table Have No TTL?

If the version column expires via TTL while business columns remain alive, Spring Data may misdetect the entity as new or fail to verify version conditions as designed. To stay focused on optimistic locking, the sample table **has no `default_time_to_live`**.

If an application must apply a TTL to the whole row, analyze how version and other columns expire together, test migrations, and avoid write paths that refresh only a subset of columns. Never attach a shorter separate TTL to `version` when the data needs to live longer.

## 4. Spring Data Cassandra Entity with @Version

### 4.1. Minimal Mapping

```java
package com.example.preferences.domain;

import java.util.UUID;

import org.springframework.data.annotation.Version;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("preferences_by_customer_id")
public class CustomerPreferences {

    @PrimaryKey("customer_id")
    private UUID customerId;

    @Column("theme")
    private String theme;

    @Column("language_code")
    private String languageCode;

    @Version
    private Long version;

    protected CustomerPreferences() {
    }

    public CustomerPreferences(
            UUID customerId, String theme, String languageCode) {
        this.customerId = customerId;
        this.theme = theme;
        this.languageCode = languageCode;
        // Intentionally leave version = null when creating a new entity.
    }

    public UUID getCustomerId() {
        return customerId;
    }

    public String getTheme() {
        return theme;
    }

    public String getLanguageCode() {
        return languageCode;
    }

    public Long getVersion() {
        return version;
    }

    public void changeTheme(String theme) {
        this.theme = theme;
    }

    public void changeLanguageCode(String languageCode) {
        this.languageCode = languageCode;
    }
}
```

Key points:

1. `@Version` must be imported from **`org.springframework.data.annotation.Version`**.
2. Wrapper `Long` allows `null` to express **unversioned/unsaved** state. This is clearer than primitive `long` when initializing new entities.
3. The application **should not manually increment/modify the version field** once version management is delegated to Spring Data.
4. Spring Data can read/write private fields via its mapping infrastructure; the protected constructor supports materialization.
5. `customerId` is assigned prior to saving, yet `version == null` remains the new-entity signal under the version-based detection strategy.
6. The entity above represents one row; do not make `languageCode` a clustering key simply because the UI edits it.

### 4.2. Why Not Use Instant as @Version?

`@Version` is a **concurrency-control counter/value**, not the business modification timestamp. If you need to display last-updated time, add a separate `updated_at timestamp` with explicit timezone/clock conventions.

A request that reads `version=7` and saves with version 7 confirms the exact prior state. Comparing `updated_at` using application host clocks does not provide the same semantics, especially when multiple writers experience clock skew.

### 4.3. @Version and Persistable Are Separate Concerns

Spring Data has strategies to detect new entities: ID-based, `@Version`-based, or `Persistable.isNew()` when the entity implements `Persistable`. When `Persistable` is present, newness can be governed by `isNew()` instead of version alone.

Do not mix `Persistable`, `@Version`, and `isNew` flags haphazardly. If you combine them, test **first insert**, **load from Cassandra**, **re-save**, and **stale update** to observe the real persistence path.

## 5. Repository Saving with Optimistic Locking

### 5.1. Declaring CassandraRepository

```java
package com.example.preferences.repository;

import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import com.example.preferences.domain.CustomerPreferences;

public interface CustomerPreferencesRepository
        extends CassandraRepository<CustomerPreferences, UUID> {
}
```

For the entity in Section 4, a CRUD repository suffices for the example. You do not need to write a custom `updateIfVersionMatches(...)` method just to enable optimistic locking on framework-supported `save` paths; `@Version` drives the entity's version check.

### 5.2. Creating a New Entity with ID Set and Null Version

```java
UUID customerId = UUID.randomUUID();

CustomerPreferences fresh = new CustomerPreferences(
    customerId, "system", "en"
);

CustomerPreferences saved = repository.save(fresh);

// Use the returned instance to read the managed version.
Long storedVersion = saved.getVersion();
```

Keep in mind:

- A non-`null` `customerId` **does not prove the row already exists**.
- With `@Version Long`, `version=null` signals a new entity for the matching entity lifecycle.
- On Spring Data paths supporting optimistic locking, creation can use a **condition equivalent to `IF NOT EXISTS`** to avoid overwriting an existing row at the same key.
- Read the initial version and exact increment behavior **from the returned object or a readback**, rather than hardcoding that the first version is always 0 or 1 across every release.
- If a new entity uses a UUID that collides with an existing row, the conditional create path can be rejected; never treat that operation as a safe upsert.

### 5.3. Updating a Persisted Entity

```java
CustomerPreferences current = repository.findById(customerId)
    .orElseThrow();

Long expectedVersion = current.getVersion();

current.changeTheme("dark");

CustomerPreferences updated = repository.save(current);

Long newVersion = updated.getVersion();
```

Conceptually, Spring Data guards the update with a condition like:

```sql
-- SIMULATED CQL example checking version:
UPDATE learning.preferences_by_customer_id
SET theme = 'dark', version = 8
WHERE customer_id = 11111111-1111-1111-1111-111111111111
IF version = 7;
```

If the condition no longer holds, Cassandra reports **mutation not applied**, and Spring Data can translate the version failure into `OptimisticLockingFailureException`.

> The CQL above only illustrates the principle when old version is 7 and new version is 8. Do not take it as a claim that Spring Data always generates that exact column list or statement structure. Specifically, `repository.save` may write other entity attributes depending on mapping/save path.

## 6. When Does OptimisticLockingFailureException Occur?

Typical scenario:

1. Two distinct Java objects read **the same row** and receive **the same version**.
2. Object A saves successfully and changes the version in Cassandra.
3. Object B still holds the old version and invokes an optimistic-locking update path.
4. B's CAS condition no longer matches.
5. The framework throws `OptimisticLockingFailureException` (or a related subclass/classification in the version-exception hierarchy).

### Sequential Example That Reproduces Contention Deterministically

```java
UUID id = UUID.randomUUID();

CustomerPreferences created = repository.save(
    new CustomerPreferences(id, "system", "en")
);

// Two reads produce two separate Java snapshots.
CustomerPreferences editorA =
    repository.findById(id).orElseThrow();

CustomerPreferences editorB =
    repository.findById(id).orElseThrow();

Long versionBefore = editorA.getVersion();
// editorB.getVersion() must also equal versionBefore.

editorA.changeTheme("dark");
CustomerPreferences savedA = repository.save(editorA);

editorB.changeTheme("light");
repository.save(editorB); // Expect version conflict.
```

**This is a two-snapshot test**; you do not need two threads racing simultaneously to make a version stale. Controlled sequential execution makes the mechanism clear and yields less flaky tests.

### When Is the Exception Not a Routine "Stale Writer"?

Distinguish several cases:

| Scenario | What May Have Happened? | Diagnosis |
| --- | --- | --- |
| B saves stale object after A bumped version | CAS update failed condition; optimistic locking conflict. | This is the primary scenario of the lesson. |
| Row was deleted between B's read and B's save | Version condition no longer matches / row gone. | Distinguish whether to report "already deleted" vs. "already modified." |
| Entity created with `version=null` yet ID already exists | Conditional insert failed condition. | Newness/ID collision, not necessarily two concurrent edits. |
| Legacy row has `version = null` | Spring Data may treat entity as new or misroute update. | Requires data/version migration. |
| A job uses direct CQL without checking version | Write succeeds and breaks the version rule. | Audit all write paths, not only repositories. |
| Cassandra returns timeout/unavailable | Mutation outcome may be uncertain. | Do not conclude conflict without evidence that the LWT condition failed. |
| Mapping/column/version type mismatch | Repository may fail to initialize or execute properly. | Inspect schema, Java types, and actual CQL. |

**Exception class name alone is not enough to identify the full root cause.** Check statements/metadata, re-read state, and inspect all writers touching the table before deciding on recovery.

## 7. Why Does Cassandra Need LWT for Version Checking?

### 7.1. Unconditional Writes Do Not Prevent Lost Updates

Two statements like these can both be accepted by Cassandra:

```sql
UPDATE learning.preferences_by_customer_id
SET theme = 'dark'
WHERE customer_id = 11111111-1111-1111-1111-111111111111;

UPDATE learning.preferences_by_customer_id
SET theme = 'light'
WHERE customer_id = 11111111-1111-1111-1111-111111111111;
```

These are normal primary-key writes. Even if the app read `version` earlier, the `UPDATE` lacks `IF version = ...` so **there is no CAS**.

Running `SELECT` followed by `UPDATE` as two separate statements is also insufficient:

```text
A: SELECT version=7
B: SELECT version=7
A: UPDATE theme=dark (no IF)
B: UPDATE theme=light (no IF)
```

The gap between `SELECT` and `UPDATE` creates a **time-of-check/time-of-use race**. Adding `synchronized` inside one JVM does not solve it either when the application runs across multiple instances/pods.

### 7.2. CQL Conditional Update

CQL supports placing the condition directly on the mutation:

```sql
UPDATE learning.preferences_by_customer_id
SET theme = 'dark',
    version = 8
WHERE customer_id = 11111111-1111-1111-1111-111111111111
IF version = 7;
```

Idea:

- If the row's current version satisfies `= 7`, the update is **applied** and version moves to the new value.
- If the version does not match, the update is **not applied**, and the client receives the conditional result.
- Cassandra coordinates condition evaluation using **LWT/Paxos** within the supported data scope, without turning `UPDATE` into a cross-table/cross-partition transaction.

### 7.3. Conditional Insert for Absent Rows

```sql
INSERT INTO learning.preferences_by_customer_id
(customer_id, theme, language_code, version)
VALUES (
    11111111-1111-1111-1111-111111111111,
    'system', 'en', 1
) IF NOT EXISTS;
```

This expresses **create-if-absent** in Cassandra. It differs from regular `INSERT`, which carries upsert semantics by primary key.

Spring Data can execute an equivalent condition when saving an `@Version` entity detected as new. However, never treat calling `save` on an entity **without `@Version`** as a uniqueness guarantee.

## 8. Distinguishing Spring Exceptions from Java Driver [applied] Results

### 8.1. The Driver Does Not Turn CAS Failures into OptimisticLockingFailureException

When running CQL directly via the Java Driver, a conditional operation typically returns a result `Row` with an `[applied]` field.

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

PreparedStatement update = session.prepare(
    "UPDATE learning.preferences_by_customer_id " +
    "SET theme = ?, version = ? " +
    "WHERE customer_id = ? IF version = ?"
);

long expectedVersion = 7L;
long nextVersion = Math.addExact(expectedVersion, 1L);

Row result = session.execute(
    update.bind("dark", nextVersion, customerId, expectedVersion)
).one();

if (result == null) {
    throw new IllegalStateException(
        "LWT did not return expected status row"
    );
}

boolean applied = result.getBoolean("[applied]");

if (!applied) {
    // Version changed, row no longer exists, or condition failed.
    // Application layer must map this to a domain/API error.
}
```

**The Java Driver knows whether the condition applied**; the driver itself knows nothing about Java entity names, `@Version` fields, or business rules. If the service wants conflict behavior consistent with Spring Data repositories, it must **translate unapplied results** into an appropriate exception or domain outcome.

### 8.2. When Should You Throw the Spring Exception Yourself?

You can use the Spring exception inside a Spring-specific adapter:

```java
import org.springframework.dao.OptimisticLockingFailureException;

if (!applied) {
    throw new OptimisticLockingFailureException(
        "Preferences changed or no longer match requested version"
    );
}
```

However, if driver code lives in a framework-agnostic shared library, a **domain exception** such as `StaleVersionConflict` may fit the architecture better. The Spring adapter layer can then translate domain conflicts to HTTP 409 or Spring exceptions as needed.

### 8.3. Do Not Interpret Timeouts as [applied] = false

Three distinct states:

| Result | Can We Conclude the Mutation Applied? | Handling |
| --- | --- | --- |
| LWT returns `[applied] = true` | Yes: the condition was accepted in a successful operation. | Return new data/version, continue business flow. |
| LWT returns `[applied] = false` | No: the condition did not hold at evaluation time. | Report conflict, re-read, or perform controlled merge. |
| LWT hits timeout/connection error | **Uncertain** what was applied. | Check/readback/reconcile, bounded retry per statement semantics. |

Similarly, Spring's `OptimisticLockingFailureException` must not be swallowed in a broad `catch (Exception)` returning HTTP 500 alongside network failures. Classifying errors tells callers whether to reload or wait and retry after recovery.

## 9. Proper Service Handling: Preserving the Version the Client Read

### 9.1. Mistake: Loading the Latest Copy and Overwriting with a Stale Request

Suppose a client sends a request based on version 7, but the service runs:

```java
// WRONG when a client edited an old copy without sending expectedVersion.
CustomerPreferences latest = repository.findById(customerId)
    .orElseThrow();

latest.changeTheme(requestedTheme);
repository.save(latest);
```

This code can **save successfully** using the fresh version the service just loaded. Yet it has no idea which version the user edited from. A user who read version 7 can overwrite version 8 just changed by someone else — no optimistic conflict is detected for **the client's update intent**.

Therefore, APIs modifying previously read data should carry an **`expectedVersion`** or equivalent condition (e.g., HTTP `If-Match` with a properly designed ETag).

### 9.2. Requiring expectedVersion in the API

Illustrative DTOs:

```java
package com.example.preferences.api;

public record ChangeThemeRequest(
    String theme,
    Long expectedVersion
) {
}

public record PreferencesView(
    String theme,
    String languageCode,
    Long version
) {
}
```

In real Java code, place the two `public record` types in separate files or adjust visibility; combining them here only shows the contract.

Service validating the client-supplied version:

```java
package com.example.preferences.service;

import java.util.Objects;
import java.util.UUID;

import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.stereotype.Service;

import com.example.preferences.domain.CustomerPreferences;
import com.example.preferences.repository.CustomerPreferencesRepository;

@Service
public class PreferencesService {

    private final CustomerPreferencesRepository repository;

    public PreferencesService(CustomerPreferencesRepository repository) {
        this.repository = repository;
    }

    public CustomerPreferences changeTheme(
            UUID customerId,
            String newTheme,
            Long expectedVersion) {

        if (customerId == null || expectedVersion == null) {
            throw new IllegalArgumentException(
                "customerId and expectedVersion are required"
            );
        }

        if (newTheme == null || newTheme.isBlank()) {
            throw new IllegalArgumentException(
                "theme must not be blank"
            );
        }

        CustomerPreferences current = repository.findById(customerId)
            .orElseThrow(() -> new IllegalArgumentException(
                "Preferences not found"
            ));

        if (!Objects.equals(
                current.getVersion(), expectedVersion)) {
            throw new OptimisticLockingFailureException(
                "Preferences were already updated by another request"
            );
        }

        current.changeTheme(newTheme);

        // CAS at the Spring Data layer is still required:
        // another writer could update after the comparison above.
        return repository.save(current);
    }
}
```

There are **two complementary checks**:

1. Compare the client's `expectedVersion` against the newly loaded copy's version to prevent **silently updating from a stale form**.
2. Call `repository.save(current)` through the `@Version` path to catch **writers intervening between SELECT and UPDATE**.

Checking step 1 alone **is not enough**, because concurrent writes can happen between the comparison and `save`. Conversely, doing step 2 alone without the client's version avoids technical conflicts yet still causes **lost intent** for users editing stale forms.

**Security:** The service must verify the caller has permission for `customerId` at the authorization layer. A valid ID or expectedVersion **does not grant permission** to modify that customer's data.

### 9.3. Do Not Overwrite the Freshly Loaded Entity's Version with Client Version

Doing `current.version = expectedVersion` to "force" a CAS check should not be used as a general pattern. It violates the framework-managed version lifecycle and can cause unexpected inserts/updates or mapping issues.

Compare `expectedVersion` in the service as shown above, then let Spring Data use the freshly loaded entity's actual version for the final write check.

## 10. Mapping Optimistic Conflicts to Appropriate HTTP Responses

In REST APIs, conflicts caused by changed data should be communicated clearly to the client rather than returning a generic system error.

### 10.1. HTTP 409 Conflict

Example handler:

```java
package com.example.preferences.api;

import java.time.Instant;

import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class OptimisticConflictHandler {

    @ExceptionHandler(OptimisticLockingFailureException.class)
    public ResponseEntity<ConflictResponse> handleConflict(
            OptimisticLockingFailureException ex) {

        ConflictResponse body = new ConflictResponse(
            "PREFERENCES_VERSION_CONFLICT",
            "Data has changed. Please reload before saving.",
            Instant.now()
        );

        return ResponseEntity.status(HttpStatus.CONFLICT).body(body);
    }

    public record ConflictResponse(
        String code,
        String message,
        Instant occurredAt
    ) {
    }
}
```

`409 Conflict` fits a contract carrying **version in the request body**. If the API implements standard HTTP conditional requests using `If-Match`, **`412 Precondition Failed`** is typically the matching choice when the HTTP precondition fails. Pick one consistent contract and test from controller to client.

Never return `200 OK` for an unapplied write, as the UI may claim the save succeeded even though the mutation failed.

### 10.2. Conflict-Handling UX

An application flow might look like:

1. Client submits changes with `expectedVersion`.
2. Server returns `409` if the version is stale.
3. Client displays "Data was modified elsewhere."
4. Client fetches the latest version, showing **the prior value, stored value, and unsaved edits** if helpful.
5. User chooses to keep, adjust, or discard their edit.
6. Client sends a new request based on the **new version** once the content to write is decided.

**Never silently refresh the version and resend the exact old values.** Doing so passes CAS technically while reintroducing a lost update at the business layer.

### 10.3. Do Not Leak Sensitive Data in Error Messages

Client responses should use generic error codes and avoid echoing raw customer preference values. For diagnostics, log request ID, query fingerprint, conflict type, and before/after versions **per security policy**, avoiding personal data exposure.

## 11. Retry Policy: When Should You Retry?

### 11.1. Retrying an Optimistic Conflict Differs from Retrying a Network Error

If B holds version 7 and Cassandra has moved to version 8, retrying verbatim:

```text
save(entity version=7)
save(entity version=7)
save(entity version=7)
```

will never make `IF version = 7` true again. Infinite retries only amplify LWT load and latency.

**Rule:** For user-initiated edits, typically **return a conflict** and require reviewing/merging fresh data before re-saving.

### 11.2. When Can You Auto-Retry with Limits?

Some operations have safe semantics for recomputing from the latest state, for example:

- "Ensure a configuration flag is `true`" when business rules tolerate other writers and the assignment commutes.
- "Mark as processed if not yet processed," with explicit idempotency and conditions.
- A state transition **that can be re-evaluated** from fresh state without losing other requests' intent.

Processing pattern:

```text
for attempt = 1..MAX_ATTEMPTS:
    current = read(K)
    candidate = recompute_from(current, command)
    try:
        save_with_version(candidate)
        return success
    catch optimistic_conflict:
        if attempt == MAX_ATTEMPTS:
            return conflict
        retry_with_new_read
```

This is **pseudocode**. Do not enable automatic retries for every operation and do not keep raising retry counts when a hot row is under heavy contention; that can cause a CAS storm.

During retries, you must:

- Cap attempt count and total duration.
- Re-read fresh state on every attempt.
- Recompute changes according to **operation semantics**, never reusing the stale object.
- Check request cancellation/timeout.
- Consider backoff/jitter to reduce collisions.
- Monitor conflict rates and p95/p99 latency.

### 11.3. LWT Timeouts Are Potentially Uncertain States

If a request sends CAS and times out, the client may not know whether the mutation applied. Do not assume timeout means optimistic conflict; nor assume the operation definitely did not run.

Proper handling steps include:

1. Preserve the business command's ID/idempotency key.
2. Re-read version and relevant values using an appropriate policy.
3. Reconcile actual state against business intent.
4. Choose retry/fail/reconcile based on the check and time budget.
5. Never turn all `WriteTimeoutException`/`UnavailableException` errors into HTTP 409.

Especially if a request writes partial data across **multiple tables/partitions**, optimistic locking on one entity does not make the whole workflow a cross-table ACID transaction.

## 12. CassandraTemplate and Write Paths That Can Bypass @Version

A Spring Data Cassandra application can write data through several paths:

```text
Controller / Service
   |
   +--- CassandraRepository.save(entity @Version)
   |
   +--- CassandraTemplate (insert/update/save with mapping)
   |
   +--- CqlTemplate / CqlSession (direct CQL)
   |
   +--- @Query UPDATE on repository
   |
   +--- Batch/import/backfill job
   |
   v
Cassandra partition + replicas
```

**You must know exactly which write paths check version.** Annotating an entity with `@Version` does not automatically force **every CQL UPDATE against the same table** to use LWT.

### 12.1. CassandraTemplate

`CassandraTemplate` provides object operations using Spring Data metadata. On save paths supporting optimistic locking, the framework can use the `@Version` field and handle CAS.

When picking a specific API like `template.update(entity)`, `template.insert(entity)`, or `template.save(entity)`, **verify the method/version contract**:

- Is version-aware writing enabled?
- Does creating inserts apply `IF NOT EXISTS`?
- Does it manage/increment version automatically?
- Which exception is thrown when CAS is not applied?
- Does it write all columns or only a specified subset?

Do not use a single `repository.save` test to assume every template overload behaves identically.

### 12.2. CqlSession and @Query UPDATE

Example of a write **bypassing version**:

```java
session.execute(
    "UPDATE learning.preferences_by_customer_id " +
    "SET theme = 'light' " +
    "WHERE customer_id = " +
    "11111111-1111-1111-1111-111111111111"
);
```

This snippet merely illustrates **a write path without `IF`**; in real applications always use prepared statements instead of concatenating user input.

Similarly, a repository method with `@Query("UPDATE ...")` lacking a version condition **does not become an LWT** simply because the entity class has `@Version`.

Dangerous consequence: Writer A uses repository/version-aware CAS, while Writer B uses unconditional CQL and changes `theme` **without incrementing version**. A can subsequently save based on the old version and wipe out B's data. All writers on the same table need a **shared concurrency contract**.

### 12.3. Designing a Consistent Policy Across Write Paths

| Write Path | Version Protected by Default? | Action Required |
| --- | --- | --- |
| Repository `save` on `@Version` entity via supported path | Has appropriate optimistic locking mechanism. | Test stale updates and exceptions. |
| Supported version-aware template API | Depends on API/version and options. | Verify CQL/exceptions via integration tests. |
| Prepared CQL `UPDATE ... IF version = ?` | Conditional logic written by developer. | Check `[applied]`, manage version, and map errors. |
| Regular CQL `UPDATE` | **No** version check. | Avoid for CAS-protected data or design controlled exceptions. |
| Repository `@Query` with `UPDATE` without `IF` | Do not assume optimistic locking. | Add condition or switch to version-aware path. |
| Backfill/maintenance job | Depends on job logic. | Plan version/migration and prevent accidental overwrites. |

## 13. Consistency Level and Serial Consistency When Using LWT

### 13.1. Normal CL Is Not Serial CL

Cassandra has consistency levels such as `LOCAL_ONE`, `LOCAL_QUORUM`, `QUORUM`, and `ALL` for regular read/write operations. For **LWT**, there is also **serial consistency** governing the consensus phase, such as `SERIAL` and `LOCAL_SERIAL`.

| Option | Role | Common Misinterpretation to Avoid |
| --- | --- | --- |
| Normal CL `LOCAL_QUORUM` | Response requirement across replicas in the local DC. | Does not turn regular `UPDATE` into CAS. |
| Serial CL `LOCAL_SERIAL` | LWT consensus phase scoped to local DC when appropriate. | Not an option to "read latest" on every `SELECT`. |
| `IF version = ?` | CAS condition content of the mutation. | Cannot be inferred merely from using quorum CL. |
| `@Version` | Spring Data metadata controlling version-aware persistence. | Not a data partitioning directive or RF config. |

A conditional CQL update can be configured in Java Driver 4.x:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;

var statement = update.bind(
        "dark", nextVersion, customerId, expectedVersion)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

Row row = session.execute(statement).one();
```

This snippet complements `PreparedStatement update` from Section 8. Choosing `LOCAL_SERIAL` must match your **topology, DC, and business guarantee scope**, especially with multiple datacenters.

**Do not apply the same setting to every system.** Lab LWT with RF=1 can verify functional behavior, but cannot simulate fault tolerance or latency of a multi-replica cluster.

### 13.2. LWT Carries Significant Cost

Compared to regular writes, LWT requires extra coordination rounds among replicas to reach consensus on the condition. Consequently:

- Latency is typically higher than unconditional mutations.
- Hot partitions/hot rows can cause many requests to contend, fail CAS, and retry.
- Timeouts and unapplied conditions must be factored into SLOs.
- Conflict frequency is an **important business/technical metric** indicating whether the update model fits.
- Changing read-query `pageSize` does not make LWT writes cheaper.

When requirements only call for writing immutable events by unique ID with idempotent upserts, you do not necessarily need `@Version` on every row. Use LWT where **contention protection is genuinely needed**.

### 13.3. One Partition Is Not a System-Wide Transaction

LWT protects conditions within the supported Cassandra operation, not atomicity across a workflow:

```text
1. UPDATE preferences_by_customer_id
2. INSERT preferences_audit_by_customer
3. UPDATE customer_summary_by_region
```

Any of the three steps can fail after an earlier step completes. For workflow consistency, consider **outbox/events/reconciliation**, idempotency, and state handling; never treat `@Version` as a multi-table ACID transaction.

## 14. Designing Reliable Stale-Version Tests

### 14.1. Integration Test with Two Snapshots

JUnit 5 example (assuming the test app runs real Cassandra with the schema from Section 3):

```java
package com.example.preferences;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.OptimisticLockingFailureException;

import com.example.preferences.domain.CustomerPreferences;
import com.example.preferences.repository.CustomerPreferencesRepository;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class PreferencesOptimisticLockingIT {

    @Autowired
    CustomerPreferencesRepository repository;

    @Test
    void staleSnapshotMustNotOverwriteNewerVersion() {
        UUID id = UUID.randomUUID();

        CustomerPreferences inserted = repository.save(
            new CustomerPreferences(id, "system", "en")
        );

        CustomerPreferences snapshotA =
            repository.findById(id).orElseThrow();

        CustomerPreferences snapshotB =
            repository.findById(id).orElseThrow();

        assertEquals(
            snapshotA.getVersion(),
            snapshotB.getVersion()
        );

        snapshotA.changeTheme("dark");
        CustomerPreferences afterA = repository.save(snapshotA);

        snapshotB.changeTheme("light");

        assertThrows(
            OptimisticLockingFailureException.class,
            () -> repository.save(snapshotB)
        );

        CustomerPreferences finalState =
            repository.findById(id).orElseThrow();

        assertEquals("dark", finalState.getTheme());
        assertEquals(afterA.getVersion(), finalState.getVersion());
        assertNotEquals(
            inserted.getVersion(),
            finalState.getVersion()
        );
    }
}
```

This is an integration test using **two independently loaded objects**. It avoids two variables pointing to the same Java instance; if `snapshotA == snapshotB`, the test would not prove stale-version handling.

Items to verify:

1. The test actually connects to Cassandra with the created schema, not a mocked repository.
2. The first save is read back to inspect the real version.
3. Snapshots A and B share the same version before updating.
4. A saves successfully and the version increments/changes.
5. B is rejected with the expected exception type.
6. Final stored data reflects A's change, **not overwritten by B**.

**Never run tests like this against production tables.** Use a dedicated test keyspace/container or integration environment and random IDs to avoid colliding with other tests.

### 14.2. Testing When a New Entity Has a Duplicate ID

Initialize and save an entity with a fixed ID. Then construct **another new instance** with the same ID and `version=null`, and call `save`:

```java
UUID id = UUID.randomUUID();

repository.save(
    new CustomerPreferences(id, "system", "en")
);

CustomerPreferences anotherNewObject =
    new CustomerPreferences(id, "light", "en");

// Verify the conditional insert path and outcome when ID already exists.
// With supported version-aware insert, this is a collision, not an upsert.
assertThrows(
    OptimisticLockingFailureException.class,
    () -> repository.save(anotherNewObject)
);
```

The exact exception class for **conditional insert** can depend on version; if it differs, record the framework's behavior and align test expectations with the real API contract rather than ignoring duplicate key creation.

### 14.3. Testing Delete After Read

1. Create and save an entity.
2. Read a versioned snapshot.
3. Delete the row via a controlled path.
4. Attempt to save the stale snapshot.
5. Verify the operation does not silently recreate the row if **update-only** is the application contract.

Understand the difference between **delete** and **re-insert** in Spring Data/CQL, especially when `save` uses upsert semantics on non-versioned paths.

### 14.4. Testing That Timeouts Are Not Optimistic Conflicts

Simulate network timeouts or quorum loss in an **authorized environment**; verify:

- Timeout/unavailable exceptions are not misclassified by the `409` handler.
- The application does not generate a new UUID for the same business command on retry.
- Readback/reconciliation exists for uncertain states.
- Logs do not expose sensitive data.
- Clear retry/backoff bounds are enforced.

### 14.5. Testing Many Concurrent Requests

After the sequential two-snapshot test, extend with a barrier-synchronized concurrent integration test:

```text
Thread A -> read version N ---- barrier ---- save A
Thread B -> read version N ---- barrier ---- save B
```

The goal is not to force A to always win; the goal is to verify that **two updates at the same version N cannot both apply** when using proper conditional writes and no path bypasses versioning.

Concurrency tests can vary with thread scheduling, so synchronize read and save timing or prepare two snapshots beforehand before running concurrently.

## 15. Common Architectural Traps

### 15.1. Keeping Version in the Entity While the API Ignores Version

A form opened by a user yesterday does not know the current version. If the service always calls `findById` fresh and then `save`, it can overwrite successfully even though the user's intent is stale.

**Solution:** include `version` in read responses, and include `expectedVersion` (or a valid HTTP `If-Match` header) in update requests. Never omit version from DTOs if the API must prevent user-layer lost updates.

### 15.2. Catching Conflict, Auto-Updating Version, and Re-Saving

```text
catch OptimisticLockingFailureException:
    latest = repository.findById(id)
    latest.theme = requestedOldTheme
    repository.save(latest)
```

Technically, the new save can succeed; functionally, it **overwrites another writer's change**. This is a dangerous pattern unless an explicit merge policy exists.

### 15.3. Writing Raw CQL Without Updating Version

A sync job might run:

```sql
UPDATE learning.preferences_by_customer_id
SET language_code = 'en'
WHERE customer_id = 11111111-1111-1111-1111-111111111111;
```

If the job skips version, an old snapshot can still hold the matching version and overwrite the job's data on save. Audit **every writer**, not just UI paths.

### 15.4. Ignoring Version During Table Migration or Backfill

Adding `@Version` to a table that already has rows with `version=null` easily triggers unintended newness/migration behavior. A rollout plan must account for:

- Historical rows lacking version.
- Old and new writers running concurrently.
- Safe batched version backfill.
- Monitoring conflicts and exceptions at each stage.
- Rollback if mapping/version semantics are wrong.

Do not simply add the annotation and assume all legacy records are immediately protected.

### 15.5. Storing Version Under a Mismatched TTL

If `version` hits TTL before other columns, a read can return an entity with null version even though business data remains. This alters newness/CAS behavior. Enforce a **consistent retention policy** across version and protected data, or split tables by lifecycle.

### 15.6. Putting @Version in a Composite Primary Key

Do not use version as a clustering column to "keep multi-version history" when the goal is single-row optimistic locking. Immutable history belongs in **a separate event/audit table**, while the current-state table keeps `version` as a regular column for CAS.

### 15.7. Multi-Column Writes and Partial Updates

A successful CAS update guards the version-aware operation per contract, yet **writing all columns** from an object with stale fields behaves differently from patching a single field. Know which columns `save` writes and avoid mixing unplanned unconditional patches with full-entity CAS.

### 15.8. Wrong Partition Key or Local DC

If the app points to the wrong keyspace or computes the wrong bucket, a version conflict can look like not-found or an insert collision. Cassandra LWT/CL will not fix routing when queries use the wrong key.

## 16. Performance, Load Distribution, and LWT Operations

### 16.1. Measure p95/p99, Not Just One Successful Request

Useful metrics:

| Category | Metric | Explanation |
| --- | --- | --- |
| **Conflicts** | `OptimisticLockingFailureException` rate per update | May indicate hot rows, competing jobs, or clients sending stale versions. |
| **LWT** | p50/p95/p99 CAS latency | Tracks coordination, network, and contention overhead. |
| **Infrastructure** | Timeouts/unavailable by local DC/RF/CL | Keep separate from conflicts to avoid misdiagnosis. |
| **Application** | User reload/merge/retry counts | Indicates whether conflict UX works well. |
| **Partitioning** | Hot partitions / hot customers | One key edited by many writers signals a need to adjust the data model. |
| **Data** | Writers bypassing version | Ensures batches/drivers/manual CQL do not break CAS. |

A row updated at extreme frequency (e.g., view counts per request) is poorly suited to LWT version bumps on every hit. Consider **append-only events**, async aggregation, or sharding per query pattern instead of infinite retries.

### 16.2. Pick Consistency Levels Matching Topology

In an RF=3 single-DC keyspace, `LOCAL_QUORUM` typically requires two local-DC replicas; LWT adds a consensus phase per serial consistency. In multi-DC setups, `LOCAL_SERIAL` and `SERIAL` have different scopes — align policy with cross-region requirements.

Changing CL alone does not prevent lost updates when `UPDATE` **lacks a version condition**. Conversely, version-aware LWT does not create a consistent snapshot across queries spanning different partitions.

### 16.3. When to Consider Other Solutions

- **User preferences:** infrequent updates, conflict detection needed → `@Version` usually fits.
- **Critical records:** need CAS and audit → choose LWT policy + controlled history logging.
- **High-frequency event counters:** avoid per-request CAS on one row; use appropriate counter/event models and understand retry semantics.
- **Append-only data:** each event has a stable ID and is immutable after write; per-event versions may be unnecessary.
- **Multiple related tables:** need orchestration/idempotency/outbox/reconciliation rather than relying on single-entity optimistic locking.

## 17. Diagnostic Workflow for OptimisticLockingFailureException

```mermaid
flowchart TD
    A["save(entity @Version) throws conflict"] --> B{"Was version read before save?"}
    B -->|"No"| C["Check entity mapping/newness"]
    B -->|"Yes"| D{"Did another writer update?"}
    D -->|"Yes"| E["Valid conflict: return 409/412<br/>or controlled merge"]
    D -->|"Unclear"| F["Check delete, ID collision,<br/>legacy row, and other CQL writers"]
    C --> F
    F --> G{"Schema/version/TTL valid?"}
    G -->|"No"| H["Migration/mapping/retention"]
    G -->|"Yes"| I["Check statement/CAS,<br/>CL, and exception chain"]
    E --> J["Monitor conflict rate and UX"]
    H --> J
    I --> J
```

An operational checklist:

1. **Identify the exact operation:** create, update, delete, repository save, or direct CQL.
2. **Inspect entity state:** `customerId`, pre-write `version`, and `isNew` state if using `Persistable`.
3. **Read the current copy** by primary key using a designed query and proper CL; do not log full sensitive payloads.
4. **Compare versions** between the request snapshot and current row; check for concurrent updates, deletes, TTLs, or migrations.
5. **Inventory write paths** on the table: repositories, templates, `@Query UPDATE`, `CqlSession`, and jobs.
6. **Inspect the actual error:** `[applied]=false` differs from timeout/unavailable. In Spring, inspect exception cause/statement tracing per policy.
7. **Evaluate retry rules:** user edits usually return conflict; auto-mergeable operations may do bounded retries.
8. **Check performance:** hot rows, LWT contention, p95/p99, RF/CL/local DC.
9. **Verify with tests** using two Java snapshots rather than only unit mocks or a single thread.
10. **Update API contracts** so clients pass `expectedVersion` and handle responses consistently.

### Quick Troubleshooting Table

| Symptom | Likely Cause | What to Check |
| --- | --- | --- |
| Saving B throws `OptimisticLockingFailureException` after A saved | B held a stale version. | Normal when optimistic locking is working. |
| No conflict even though client used an old form | Service loaded fresh entity and ignored client's `expectedVersion`. | API/client version contract. |
| No conflict despite two different writers | One writer bypassed version/LWT condition. | Generated CQL and direct updates. |
| Creating with same UUID fails | Conditional version-aware insert detected existing row. | ID collision and newness; do not assume network error. |
| Conflict after delete | Row no longer satisfies expected version. | Deleted/not-found vs. conflict contract. |
| Exceptions after `@Version` rollout | Legacy rows with null version or old writers. | Migration/backfill, phased rollout. |
| Stale update succeeds after retry | Code reloaded and overwrote without merge policy. | Fix retry algorithm to avoid lost updates. |
| `WriteTimeout` surfaced as conflict | Handler caught wrong error type; write state uncertain. | Separate timeouts/unavailable from CAS not-applied. |
| API very slow when many writers edit one ID | LWT contention / hot partition. | SLOs, data model, reduce CAS frequency. |
| Different version read across two DCs | Different replication/CL/topology. | RF, local DC, serial/normal consistency, sync lag. |
| Row lost its version field | Mismatched TTL/mapping/partial write. | Version column, schema, and all write paths. |

## 18. Ordered Practice Exercises

### Exercise 1 — Distinguish Upsert and CAS

Create `preferences_by_customer_id`. Run two unconditional `UPDATE`s changing `theme` on the same `customer_id`; observe they do not throw a duplicate-key exception like an RDBMS.

Then set `version=1` on a lab row and try:

```sql
UPDATE learning.preferences_by_customer_id
SET theme = 'dark', version = 2
WHERE customer_id = 11111111-1111-1111-1111-111111111111
IF version = 1;
```

Resend **that exact conditional UPDATE**. Expect the first to apply (if version was actually 1), and the second to return `[applied]=false` because version is now 2. Use fresh IDs and explicit initial state for each run.

### Exercise 2 — Test Two Snapshots via Repository

1. Save a new entity with null version and a fresh ID.
2. Read A and B from the same ID.
3. A changes theme and saves; record the new version.
4. B changes theme and saves with the old version.
5. Check the exception and final value in Cassandra.
6. When B conflicts, do not "fix" the test by setting `B.version` to the new version; that rejection is the exact behavior being verified.

### Exercise 3 — API with expectedVersion

Build an endpoint accepting `ChangeThemeRequest(theme, expectedVersion)`. Verify:

- Valid version: update succeeds; response carries the new version.
- Stale version: returns `409 Conflict` (or `412` if using `If-Match`).
- Missing version: returns validation error; never saves unconditionally.
- Two nearly simultaneous requests with the same version: only one versioned update is accepted.
- Unauthorized user for that customer: blocked by authorization before reading/writing unauthorized data.

### Exercise 4 — Comparing Driver and Spring Failures

For the same CQL condition:

- Using the Java Driver, inspect `Row.getBoolean("[applied]")`.
- Using a repository with an `@Version` entity, observe Spring's exception on stale writes.
- Explain where **mapping** from LWT not-applied to the exception takes place.
- Simulate a timeout separately and verify it is **not** routed into the conflict branch.

### Exercise 5 — Checking Writers That Bypass Version

Create a snapshot via repository, then use regular CQL to update `language_code` **without incrementing version**. Try saving the old snapshot. Observe why version checks fail to detect changes made by direct CQL writers. Propose a unified policy across all writers.

### Exercise 6 — Designing for High Load

Suppose an `account_statistics` row is updated 5,000 times/second. Analyze why version-based LWT on the same row causes contention, latency, and frequent conflicts. Propose an event/aggregate/bucketing model matching Cassandra query patterns, along with idempotency and consistency controls.

### Expectation Matrix

| Scenario | Correct Outcome to Verify |
| --- | --- |
| New entity with ID, null version | Create path applies per Spring Data policy. |
| New entity colliding with existing ID | Does not silently overwrite under version-aware create-if-absent. |
| Persisted entity with matching version | Save succeeds; version is managed and updated. |
| Two snapshots at same version | After A, B is detected as stale when no writer bypasses. |
| Row deleted after loading | Saving stale snapshot must not silently recreate if update-only is contracted. |
| Unconditional CQL writer | Can bypass version; must be caught/tested and fixed. |
| LWT `[applied] = false` | Rejected because condition failed; not treated as success. |
| LWT timeout | Outcome may be uncertain; requires readback/reconciliation. |
| Retrying stale entity verbatim | Does not resolve conflict; must not loop infinitely. |
| Retrying after intentional merge | Permitted only when domain-defined and bounded. |
| RF=1 lab | Tests mapping/CAS functionality; does not prove RF=3 quorum. |
| Multi-DC | CL/serial CL must match topology; do not assume system-wide linearizability. |

## 19. Pre-Deployment Code Review Checklist

- [ ] Entity uses `@Version` from the right Spring Data package, with field type matching the CQL column.
- [ ] `version` is a regular data column, **not** part of the primary key.
- [ ] New and loaded entities classify newness properly, especially if using `Persistable`.
- [ ] Version values are managed by Spring Data; no unintended setters/manual increments.
- [ ] Optimistic-locking repository/template paths have integration tests for CQL and exceptions.
- [ ] No other CQL `UPDATE`/`INSERT`/batch job accidentally bypasses version, or exceptions are explicitly designed.
- [ ] Update APIs require `expectedVersion` or `If-Match`; never silently reload and overwrite stale requests.
- [ ] `OptimisticLockingFailureException`, `[applied]=false`, and timeouts/unavailable errors are clearly separated.
- [ ] Conflicts return appropriate status codes and messages without misleading clients into thinking writes succeeded.
- [ ] Conflict retries are bounded; never overwrite after reload without a domain merge policy.
- [ ] LWT is used only where CAS is required, with p95/p99 latency and hot-row contention measured.
- [ ] RF, normal CL, serial CL, and local DC match real topology and fault-tolerance needs.
- [ ] TTL/default TTL cannot expire `version` before the protected data.
- [ ] Legacy null-version data migration and dual-writer rollout are planned.
- [ ] Schema/ID collision errors, update-after-delete, and concurrent writes have tests.
- [ ] Single-row optimistic locking is never treated as a multi-table/multi-partition ACID transaction.
- [ ] Logging/tracing and authorization policies are in place without leaking sensitive record data.
- [ ] Integration-tested against real Cassandra with two snapshots rather than only mocked repositories.

## 20. Further Reading

To cross-check against your running version, prioritize these official documentation areas:

- **Spring Data Cassandra Reference — Optimistic Locking**: how `@Version` maps, differences between version-aware inserts/updates, and stale-write exceptions.
- **Spring Data Cassandra Reference — Mapping and Repositories**: entity state detection, repository `save`, `CassandraTemplate`, and CQL write paths.
- **Apache Cassandra CQL DML**: `INSERT IF NOT EXISTS`, `UPDATE ... IF`, `[applied]` results, primary keys, and conditional statement limits.
- **Apache Cassandra Architecture — Lightweight Transactions**: LWT/Paxos, normal and serial consistency, and latency/availability trade-offs.
- **Java Driver 4.x — Prepared/Bound Statements**: LWT results, consistency levels, serial consistency, timeouts, and idempotency.

Official documentation portals:

- [Spring Data Cassandra Reference](https://docs.spring.io/spring-data/cassandra/reference/)
- [Apache Cassandra CQL DML](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html)
- [Java Driver 4.x](https://apache.github.io/cassandra-java-driver/)

**Conclusion:** `OptimisticLockingFailureException` on a stale-version write is a **data-protection signal**, not a bug to hide with infinite retries. In Spring Data Cassandra, `@Version` combines version-aware persistence paths with LWT conditions to reject writes based on changed state. To protect the full business flow, the application must still carry **the client's `expectedVersion`**, handle conflicts deliberately, separate timeouts from CAS failures, align all write paths, and manage RF/CL, contention, and distributed Cassandra performance.
