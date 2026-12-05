# Testing Transaction Commit, Rollback, and Retries in Spring Data Couchbase

## Learning Objectives

After this lesson, you will be able to:

1. Design three independent integration test groups for **successful commit**, **rollback on failure**, and **retry on transient conflicts** against a real Couchbase Server.
2. Understand Couchbase distributed ACID transaction mechanics: **transaction attempts**, staged mutations, Active Transaction Record (ATR), atomic commit point, unstaging, and asynchronous cleanup.
3. Use Java SDK `cluster.transactions().run(ctx -> {...})` to read, replace, insert, or remove **multiple documents within a single transaction**.
4. Distinguish `TransactionFailedException`, `TransactionExpiredException`, and **`TransactionCommitAmbiguousException`**; never equate “did not receive success” with “rolled back”.
5. Write rollback tests with a **controlled failure point** after staging one mutation, then verify **all involved documents** keep their pre-transaction state.
6. Test automatic retries without triggering external side effects or misusing barriers that deadlock when the SDK re-executes the lambda.
7. Verify interactions of `@Transactional`, `CouchbaseTransactionManager`, repositories, `CouchbaseTemplate`, and `CouchbaseTransactionalOperator` in Spring Data Couchbase according to your project's actual configuration.
8. Organize Testcontainers, bucket durability, isolated fixtures, cleanup, reactive testing, CI, and performance observability so results remain non-flaky.

This lesson belongs to the **Testing** chapter of the **SPRING_DATA_COUCHBASE** module, building a Couchbase data access layer with Spring Data document mapping, repositories, `CouchbaseTemplate`, and SQL++, alongside buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs. This topic focuses strictly on **transaction contracts and test evidence**: never treat a single repository `save` succeeding as proof of multi-document atomicity.

> **Core principle:** A proper transaction test must verify **the entire set of documents**, honor **transaction boundaries**, and distinguish **commit**, **confirmed rollback**, and **ambiguous commit**. A check that only observes an exception or checks a single updated document is insufficient.

## 1. Context: Transferring Funds Between Two Wallets Using Two Documents

Suppose Wallet A has 1,000 units and Wallet B has 200 units, transferring 250 from A to B.

~~~text
Before transaction:
  wallet::A  balance = 1000
  wallet::B  balance = 200
  Total = 1200

After successful commit:
  wallet::A  balance = 750
  wallet::B  balance = 450
  Total = 1200

After rollback:
  wallet::A  balance = 1000
  wallet::B  balance = 200
  Total = 1200
~~~

If you execute two independent `upsert`/`save` operations:

~~~java
// NOT a transaction merely because both sit in the same Java method.
wallets.upsert(fromKey, debitBody);
wallets.upsert(toKey, creditBody);
~~~

then after the first command a timeout, crash, validation error, or network drop can occur. The second command never runs, leaving money debited without being credited; **there is no automatic rollback** just from residing in the same Java method.

In a Couchbase transaction, both changes execute through a **transaction attempt context** with an atomic commit point:

~~~mermaid
flowchart TD
    A["Begin transaction"] --> B["ctx.get wallet A and B"]
    B --> C{"Does A have enough funds?"}
    C -->|No| D["Business exception -> rollback"]
    C -->|Yes| E["ctx.replace A: subtract 250"]
    E --> F["ctx.replace B: add 250"]
    F --> G{"Commit attempt"}
    G -->|Committed| H["Transaction success"]
    G -->|Retryable transient error| I["Rollback attempt and retry lambda"]
    I --> B
    G -->|Unrecoverable failure| J["TransactionFailed/Expired"]
    G -->|Uncertain at commit point| K["CommitAmbiguous: must reconcile"]
~~~

### 1.1. Defining “Correct” Requires Multiple Invariants

| Test Case | Wallet A | Wallet B | Total | What Needs to Be Proven |
| --- | ---: | ---: | ---: | --- |
| Setup | 1000 | 200 | 1200 | Fixture is accurate and isolated |
| Commit 250 | 750 | 450 | 1200 | Both mutations committed |
| Business reject | 1000 | 200 | 1200 | Zero mutations applied |
| Failure after staging A | 1000 | 200 | 1200 | Entire transaction rolled back |
| Two valid competing transactions | Depends on both transfers | Depends on both transfers | Invariant | No lost updates, no double-apply |
| Commit ambiguous | Cannot conclude immediately | Cannot conclude immediately | Reconcile | No blind retry since commit may have happened |

Pitfall to avoid: asserting only that Wallet A decreased by 250 without checking Wallet B increased by 250. Two bugs could cancel out or preserve the total while routing funds wrongly; verify **every wallet's balance**, the sum, and the **request/operation ID** if the app enforces idempotency.

## 2. How Couchbase Transactions Operate

Couchbase distributed transactions use **staging** and **commit metadata** to coordinate documents across multiple collections.

### 2.1. Transaction, Attempt, and Transaction Lambda

~~~java
cluster.transactions().run(ctx -> {
    // Reads and mutations go through ctx.
    // The SDK may re-run the entire lambda on transient errors.
});
~~~

A single `run` call represents **one logical transaction**. The SDK may execute **multiple attempts**. Upon write-write conflicts or recoverable transient errors, the SDK can roll back an attempt and rerun the lambda; not every error is retried.

Therefore:

- Every attempt must **re-read current state**.
- The lambda must not send emails, invoke external payments, publish to Kafka, or write files as uncontrolled side effects.
- Do not increment an external counter inside the lambda and conclude exactly one commit occurred.
- Do not bind a transaction attempt ID to a business request ID; one request can span multiple attempts.

### 2.2. Staged Mutations and the ATR

Couchbase maintains **Active Transaction Records (ATRs)** storing attempt state, while holding staged document mutations in metadata/XATTRs before commit. This is an internal protocol mechanism; applications must never manually edit ATRs or transaction XATTRs.

~~~mermaid
sequenceDiagram
    participant App as Test / Application
    participant Txn as Transactions SDK
    participant DB as Couchbase
    App->>Txn: run(ctx -> ...)
    Txn->>DB: ctx.get(A), ctx.get(B)
    Txn->>DB: stage replace(A), replace(B)
    Txn->>DB: update ATR to committed
    DB-->>Txn: Commit point reached
    Txn->>DB: Unstage documents A/B
    Txn-->>App: TransactionResult (success)
~~~

The **commit point** is determined by transaction metadata. Removing staging from individual documents (**unstaging**) may finish after the transaction has already committed. Transaction-aware actors observe committed state immediately, whereas **plain non-transactional KV reads** may take until documents are unstaged.

### 2.3. Never Mix Transaction-Aware and Plain Operations Inside the Lambda

Wrong:

~~~java
cluster.transactions().run(ctx -> {
    // Wrong: this operation does NOT participate in the transaction.
    walletCollection.upsert(walletAKey, newBodyA);
    ctx.replace(ctx.get(walletCollection, walletBKey), newBodyB);
});
~~~

Right:

~~~java
cluster.transactions().run(ctx -> {
    var a = ctx.get(walletCollection, walletAKey);
    var b = ctx.get(walletCollection, walletBKey);
    ctx.replace(a, modifiedA);
    ctx.replace(b, modifiedB);
});
~~~

When code uses **Spring Data repositories/templates** inside a transaction, verify Spring's transaction integration actually **enlists operations into the transaction context** rather than relying on a misplaced `@Transactional`.

### 2.4. Isolation and Scope Limits

| Capability | What a Couchbase Transaction Test Can Prove |
| --- | --- |
| Two-document atomicity | All-or-nothing commit or rollback per protocol |
| Consistent snapshot/visibility | Per SDK/framework transaction isolation semantics |
| Conflict resolution | Transient errors can trigger attempt/lambda retries |
| Durability | Depends on bucket replicas/quorum, cluster topology, options |
| External HTTP/Kafka | **Not** automatically part of Couchbase transactions |
| DDL `CREATE INDEX` inside lambda | **No**: DDL must be provisioned beforehand |
| TTL and CAS | Metadata/expiry have specific interactions; test separately |
| Read committed on Spring Data | Verify semantics for your version/framework |

**Never equate a single-node Couchbase container with multi-node production.** It is a good environment for verifying functional transaction flows, not failover/quorum durability.

## 3. Selecting Versions and Test Resources

Examples use **Java 17+, Spring Boot 3.5.x, Testcontainers 1.x, and Couchbase Java SDK 3.x**. Projects using Boot 4.x/Testcontainers 2.x must update dependencies/imports per version.

| Component | Boot 3.x / Testcontainers 1.x | Boot 4.x / Testcontainers 2.x |
| --- | --- | --- |
| Couchbase data starter | `spring-boot-starter-data-couchbase` | Corresponding starter |
| Test dependency | `spring-boot-starter-test` | `spring-boot-starter-data-couchbase-test` or matching test module |
| Boot Testcontainers | `spring-boot-testcontainers` | `spring-boot-testcontainers` |
| Couchbase Testcontainers | `org.testcontainers:couchbase` | `org.testcontainers:testcontainers-couchbase` |
| JUnit 5 Testcontainers | `org.testcontainers:junit-jupiter` | `org.testcontainers:testcontainers-junit-jupiter` |
| `@DataCouchbaseTest` | `org.springframework.boot.test.autoconfigure.data.couchbase.DataCouchbaseTest` | `org.springframework.boot.data.couchbase.test.autoconfigure.DataCouchbaseTest` |

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:couchbase'
    testImplementation 'org.testcontainers:junit-jupiter'

    // Can use Awaitility to wait for unstaging/readiness.
    testImplementation 'org.awaitility:awaitility'

    // Testing reactive publishers.
    testImplementation 'io.projectreactor:reactor-test'
}
~~~

Align versions with a compatible BOM; never mix Testcontainers 1.x and 2.x. Java SDK 3.3+ integrates the transactions API directly into the SDK, so **do not add the legacy `couchbase-transactions` library** on modern SDKs unless required by your BOM.

### 3.1. Choosing Server Image and Services

~~~java
import org.testcontainers.couchbase.BucketDefinition;
import org.testcontainers.couchbase.CouchbaseContainer;
import org.testcontainers.couchbase.CouchbaseService;
import org.testcontainers.utility.DockerImageName;

CouchbaseContainer couchbase = new CouchbaseContainer(
    DockerImageName.parse("couchbase/server:community-7.2.5"))
    .withEnabledServices(
        CouchbaseService.KV,
        CouchbaseService.QUERY,
        CouchbaseService.INDEX)
    .withBucket(new BucketDefinition("shop_it"));
~~~

Tag `community-7.2.5` is a **pinned illustrative version**, not a recommendation for every project. Pick an image within the SDK/Server compatibility matrix close to your production target. For transactions using only KV `ctx.get/insert/replace/remove`, Query/Index Services are not strictly needed; they are enabled here to allow additional SQL++ testing.

### 3.2. Special Warning: Replica Count on a Single-Node Cluster

**This is a critical precondition deciding whether transaction tests can run at all.** Couchbase transactions use durable writes. In a self-managed cluster with only one Data node, if a bucket is configured with **1 replica**, quorum durability cannot be satisfied and `DurabilityImpossibleException` is raised.

| Test Topology | Bucket Replica Count | Durable Write Outcome |
| --- | ---: | --- |
| One Data node | 1 | Cannot achieve majority; transactions fail |
| One Data node | 0 | Majority feasible on one node (does not prove replica durability) |
| Multiple nodes with quorum | Per topology | Can test durability across replicas |

**Before evaluating transaction tests**, verify bucket `shop_it` has `numReplicas=0` when Testcontainers runs one node with appropriate default durability. Create the bucket with the right replica count during provisioning; modifying replica settings on an existing bucket may require a rebalance to take effect. `BucketDefinition` APIs vary across Testcontainers versions; never copy Testcontainers Go builder options into Java.

Add a configuration check to the fixture:

~~~java
int configuredReplicas =
    cluster.buckets().getBucket("shop_it").numReplicas();

org.junit.jupiter.api.Assertions.assertEquals(
    0, configuredReplicas,
    "Single-node transaction fixture requires 0 bucket replicas");
~~~

This check **fails fast** when infrastructure is misconfigured rather than silently letting transaction tests fail misleadingly. When production runs 1+ replicas, maintain a separate multi-node test suite for durability.

### 3.3. Resources and Keyspace Used in This Lesson

~~~text
Bucket:       shop_it
Scope:        billing
Collection:   wallets
Collection:   transfer_requests (for idempotency case)
Wallet keys:  it::<runId>::wallet::A
              it::<runId>::wallet::B
Transfer key: it::<runId>::transfer::req-123
~~~

Resource setup creates the **scope and collections** before tests run; `withBucket` only creates the bucket. Never create collections/indexes via SQL++ DDL inside a transaction lambda.

## 4. Setting Up the Couchbase Testcontainers Fixture

Example test slice using `@ServiceConnection`, replaceable with `@DynamicPropertySource` if your project does not use Boot Testcontainers support.

~~~java
import java.time.Duration;

import com.couchbase.client.java.Cluster;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.TestInstance;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.couchbase.DataCouchbaseTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;

import org.testcontainers.couchbase.BucketDefinition;
import org.testcontainers.couchbase.CouchbaseContainer;
import org.testcontainers.couchbase.CouchbaseService;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@DataCouchbaseTest(properties =
    "spring.data.couchbase.bucket-name=shop_it")
@Testcontainers
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class WalletTransactionIT {

    @Container
    @ServiceConnection
    static final CouchbaseContainer COUCHBASE =
        new CouchbaseContainer(
            DockerImageName.parse("couchbase/server:community-7.2.5"))
            .withEnabledServices(
                CouchbaseService.KV,
                CouchbaseService.QUERY,
                CouchbaseService.INDEX)
            .withBucket(new BucketDefinition("shop_it"));

    @Autowired Cluster cluster;

    @BeforeAll
    void prepare() {
        cluster.waitUntilReady(Duration.ofSeconds(60));
        cluster.bucket("shop_it")
            .waitUntilReady(Duration.ofSeconds(60));

        // Fixture must ensure billing.wallets exists and KV is usable.
        // Create billing.transfer_requests when testing idempotency.
        // Check configuredReplicas == 0 in single-node environments.
    }
}
~~~

On Spring Boot 4.x, import `@DataCouchbaseTest` from the new package. `@DataCouchbaseTest` loads only the data-layer slice and does not auto-scan services/business components. Tests using only the SDK cluster can use plain JUnit + Testcontainers without a Spring context, though we keep the slice here as a bridge to Spring Data later in the lesson.

### 4.1. Idempotent Scope and Collection Provisioning

~~~java
import com.couchbase.client.core.error.ScopeExistsException;
import com.couchbase.client.core.error.CollectionExistsException;
import com.couchbase.client.java.manager.collection.CollectionSpec;

var manager = cluster.bucket("shop_it").collections();

try {
    manager.createScope("billing");
} catch (ScopeExistsException alreadyExists) {
    // Expected if fixture is re-invoked.
}

for (String name : java.util.List.of(
        "wallets", "transfer_requests")) {
    try {
        manager.createCollection(
            CollectionSpec.create(name, "billing"));
    } catch (CollectionExistsException alreadyExists) {
        // Never drop another test's data.
    }
}
~~~

After creation, collection manifest propagation can take time; use a deadline-bounded KV probe/Awaitility to check the collection is **usable**, never `Thread.sleep(3000)`. **Catch only `AlreadyExists`**, never swallowing permission, bucket-not-found, or network failures.

### 4.2. Separating Shared Resources from Per-Test Data

Resource setup runs once per class/container. **Each `@Test` creates its own `runId`** and seeds/cleans up two wallets:

~~~java
String prefix = "it::" + java.util.UUID.randomUUID() + "::";
String walletAKey = prefix + "wallet::A";
String walletBKey = prefix + "wallet::B";

var walletCollection = cluster.bucket("shop_it")
    .scope("billing").collection("wallets");

walletCollection.insert(
    walletAKey,
    com.couchbase.client.java.json.JsonObject.create()
        .put("balance", 1000L)
        .put("currency", "VND")
        .put("label", "A"));

walletCollection.insert(
    walletBKey,
    com.couchbase.client.java.json.JsonObject.create()
        .put("balance", 200L)
        .put("currency", "VND")
        .put("label", "B"));
~~~

Values **1000/200** stay fixed so assertions are reproducible; physical keys carry UUIDs so parallel tests never collide. Use `insert` for new fixtures to catch duplicate keys rather than `upsert`ing a fixed key and accidentally resetting concurrent test data.

### 4.3. Read and Cleanup Helpers

~~~java
static long balance(
        com.couchbase.client.java.Collection c, String key) {
    return c.get(key).contentAsObject().getLong("balance");
}

static void deleteIfPresent(
        com.couchbase.client.java.Collection c, String key) {
    if (c.exists(key).exists()) {
        c.remove(key);
    }
}
~~~


## 5. Testing Successful Commit: Both Documents Update Together

A thorough test checks not only that Wallet A was debited, but also that Wallet B received the funds and the pre/post total is conserved.

### 5.1. Transaction Helper Using the Couchbase Java SDK

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.transactions.TransactionResult;

static final class InsufficientFunds extends RuntimeException {}

static TransactionResult transfer(
        Cluster cluster, Collection wallets,
        String fromKey, String toKey, long amount) {

    if (amount <= 0 || fromKey.equals(toKey)) {
        throw new IllegalArgumentException("Invalid transfer");
    }

    return cluster.transactions().run(ctx -> {
        // Re-read inside EVERY transaction attempt.
        var from = ctx.get(wallets, fromKey);
        var to = ctx.get(wallets, toKey);

        JsonObject debitBody = from.contentAs(JsonObject.class);
        JsonObject creditBody = to.contentAs(JsonObject.class);

        long beforeFrom = debitBody.getLong("balance");
        long beforeTo = creditBody.getLong("balance");

        if (beforeFrom < amount) {
            throw new InsufficientFunds();
        }

        debitBody.put("balance",
            Math.subtractExact(beforeFrom, amount));
        creditBody.put("balance",
            Math.addExact(beforeTo, amount));

        // BOTH mutations belong to the same ctx.
        ctx.replace(from, debitBody);
        ctx.replace(to, creditBody);
    });
}
~~~

`cluster.transactions().run` may re-run the lambda on transient conflicts; therefore each attempt must re-read state. Never capture a `JsonObject` before the transaction and reuse it across attempts. Balances use integer `long` units for clarity; real monetary systems require currency rules, rounding, auditing, and idempotency.

### 5.2. Commit Test with Independent Assertions

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;

@Test
void commitsBothWalletMutations() {
    String prefix = "it::" + UUID.randomUUID() + "::";
    String a = prefix + "wallet::A";
    String b = prefix + "wallet::B";

    var wallets = cluster.bucket("shop_it")
        .scope("billing").collection("wallets");

    wallets.insert(a, JsonObject.create().put("balance", 1000L));
    wallets.insert(b, JsonObject.create().put("balance", 200L));

    try {
        TransactionResult result =
            transfer(cluster, wallets, a, b, 250L);

        assertNotNull(result.transactionId());

        // After commit, unstaging may continue in the background.
        // Poll KV reads when observing state outside the transaction.
        await().atMost(Duration.ofSeconds(30))
            .pollInterval(Duration.ofMillis(200))
            .untilAsserted(() -> {
                assertEquals(750L, balance(wallets, a));
                assertEquals(450L, balance(wallets, b));
            });

        assertEquals(1200L,
            balance(wallets, a) + balance(wallets, b));
    } finally {
        deleteIfPresent(wallets, a);
        deleteIfPresent(wallets, b);
    }
}
~~~

`TransactionResult.unstagingComplete()` indicates whether all documents finished unstaging by return time; `false` **does not mean rollback**. Transaction-aware actors know the commit point, whereas non-transactional KV readers may have to wait for asynchronous unstaging. Bounded polling prevents flakiness; it is not proof of atomic visibility for an application intentionally mixing non-transactional reads during that window.

### 5.3. Why Checking the Total Balance Alone Is Insufficient

Two offsetting bugs can leave the total at 1,200 while sending funds to the wrong wallet. Assert all three:

~~~java
assertEquals(750L, balance(wallets, a));
assertEquals(450L, balance(wallets, b));
assertEquals(1200L, balance(wallets, a) + balance(wallets, b));
~~~

When a transfer request document exists, also verify `requestId`, amount, currency, and operation state—not just balance deltas.

## 6. Testing Rollback After Staging One Change

A test throwing an exception before any mutation only tests input validation. To prove **rollback of a staged change**, fail **after `ctx.replace(A)` and before crediting B**.

### 6.1. Controlled Fault, Not Dropping the Network

~~~java
static final class ForcedRollback extends RuntimeException {
    ForcedRollback() {
        super("Simulated error after debit was staged");
    }
}

static void transferThenFail(
        Cluster cluster, Collection wallets,
        String fromKey, String toKey, long amount) {

    cluster.transactions().run(ctx -> {
        var from = ctx.get(wallets, fromKey);
        var to = ctx.get(wallets, toKey);

        JsonObject body = from.contentAs(JsonObject.class);
        body.put("balance", body.getLong("balance") - amount);

        ctx.replace(from, body); // Staged, NOT YET committed.

        // Inject failure after debit was staged.
        throw new ForcedRollback();
    });
}
~~~

`to` is read to confirm access to both wallets without being mutated; the fault is injected deterministically mid-workflow. Throwing the exception fails the transaction attempt; **never catch it inside the lambda and continue** since a failed attempt may no longer commit.

### 6.2. Assert the Exception and the State of BOTH Wallets

~~~java
import com.couchbase.client.java.transactions.error.TransactionFailedException;
import com.couchbase.client.java.transactions.error.TransactionCommitAmbiguousException;

@Test
void rollsBackStagedDebitWhenSecondStepFails() {
    String prefix = "it::" + UUID.randomUUID() + "::";
    String a = prefix + "wallet::A";
    String b = prefix + "wallet::B";

    var wallets = cluster.bucket("shop_it")
        .scope("billing").collection("wallets");

    wallets.insert(a, JsonObject.create().put("balance", 1000L));
    wallets.insert(b, JsonObject.create().put("balance", 200L));

    try {
        TransactionFailedException failure = assertThrows(
            TransactionFailedException.class,
            () -> transferThenFail(cluster, wallets, a, b, 250L));

        assertFalse(
            failure instanceof TransactionCommitAmbiguousException,
            "Commit ambiguous is NOT a confirmed rollback");

        assertTrue(failure.getCause() instanceof ForcedRollback);

        assertEquals(1000L, balance(wallets, a));
        assertEquals(200L, balance(wallets, b));
        assertEquals(1200L, balance(wallets, a) + balance(wallets, b));
    } finally {
        deleteIfPresent(wallets, a);
        deleteIfPresent(wallets, b);
    }
}
~~~

This test uses the SDK transactions API and checks state after a **pre-commit failure**. A `TransactionFailedException` usually wraps a cause distinguishing an intentional business failure from connectivity/index/durability errors. When upgrading the SDK, verify exception translation and cause chains for that version.

### 6.3. Rollback on Insufficient Funds Is a Separate Test

~~~java
@Test
void rejectsInsufficientFundsWithoutPartialCommit() {
    String prefix = "it::" + UUID.randomUUID() + "::";
    String a = prefix + "wallet::A";
    String b = prefix + "wallet::B";
    var wallets = cluster.bucket("shop_it")
        .scope("billing").collection("wallets");

    wallets.insert(a, JsonObject.create().put("balance", 100L));
    wallets.insert(b, JsonObject.create().put("balance", 200L));

    try {
        TransactionFailedException failure = assertThrows(
            TransactionFailedException.class,
            () -> transfer(cluster, wallets, a, b, 250L));

        assertTrue(failure.getCause() instanceof InsufficientFunds);
        assertEquals(100L, balance(wallets, a));
        assertEquals(200L, balance(wallets, b));
    } finally {
        deleteIfPresent(wallets, a);
        deleteIfPresent(wallets, b);
    }
}
~~~

Difference: the insufficient-funds test checks a **domain guard before staged writes**. The `ForcedRollback` test verifies **staged-but-uncommitted rollback**. Both are needed so a “rollback” test doesn't just throw at the top of a method and claim atomicity.

### 6.4. Detailed Rollback Matrix

| Scenario | Phase | Expectation |
| --- | --- | --- |
| Invalid amount | Before transaction | Validation error, no mutations |
| Insufficient funds | Inside lambda before staging | `TransactionFailed` + unchanged state |
| Error between debit and credit | After `ctx.replace(A)` | `TransactionFailed` + A/B unchanged |
| `ctx.insert` duplicate key | During insert staging | Failed, no partial commit |
| `ctx.get` missing key | During read | Failed or explicit domain policy |
| Temporary conflict between two transactions | While attempt runs | SDK may retry |
| Timeout before commit | After multiple attempts | `TransactionExpired`, commit not reached |
| Uncertain outcome at commit | Commit point / network | **Never assert rollback** |

### 6.5. Rollback Does Not Mean Immediate ATR/XATTR Deletion

Couchbase runs **asynchronous cleanup** for staged transaction metadata. On pre-commit failures, changes are never visible as committed, though internal metadata may linger briefly until cleanup completes. Never manually delete `_txn:atr-*` or transaction XATTRs to “clean up tests”; let the protocol handle them.

## 7. Distinguishing Failure, Expiration, and Ambiguous Commit

The Couchbase Java SDK defines:

~~~java
import com.couchbase.client.java.transactions.error.TransactionFailedException;
import com.couchbase.client.java.transactions.error.TransactionExpiredException;
import com.couchbase.client.java.transactions.error.TransactionCommitAmbiguousException;
~~~

| Type | What the SDK Confirms | What Tests/Apps Must Do |
| --- | --- | --- |
| `TransactionFailedException` | Commit point was not reached | Inspect cause/logs, test rollback |
| `TransactionExpiredException` | Timed out before reaching commit | Classify as non-commit, review retry budget |
| `TransactionCommitAmbiguousException` | Unknown whether transaction committed | Reconcile via operation ID; never blindly retry |
| `DurabilityImpossibleException` (cause) | Durability quorum impossible | Fix replicas/topology; do not treat as business rollback |
| Domain exception | Business rule intentionally rejected | Assert unchanged state and exact domain error |
| Permission error | Principal lacks privileges | Fail fast; never retry like transient conflict |

**Important:** `TransactionCommitAmbiguousException` can extend `TransactionFailedException`. Always catch ambiguous **before** failed:

~~~java
try {
    TransactionResult result =
        transfer(cluster, wallets, a, b, 250L);
    // Commit reached; inspect result.unstagingComplete().
} catch (TransactionCommitAmbiguousException ambiguous) {
    // Outcome UNKNOWN. Never conclude rollback.
    // Use business requestId/operation document to reconcile.
    throw ambiguous;
} catch (TransactionFailedException failed) {
    // Commit point not reached. Inspect cause/logs.
    throw failed;
}
~~~

### 7.1. Blind Retry After Ambiguous Commit Is an Anti-Pattern

~~~java
catch (TransactionCommitAmbiguousException e) {
    // WRONG: if the first attempt committed, funds may be transferred twice.
    transfer(cluster, wallets, a, b, 250L);
}
~~~

If the response was lost after the commit point, the client cannot tell whether the transfer succeeded. **Never treat ambiguous as failed.** Design idempotency using a key like `transfer_request::<requestId>`, writing the operation marker inside the transaction and reconciling before deciding to retry.

### 7.2. Distinguishing Commit from Unstaging

~~~java
TransactionResult result = cluster.transactions().run(ctx -> {
    // Transactional operations...
});

if (!result.unstagingComplete()) {
    // Committed, though KV documents may still be finishing unstaging.
    // Wait for committed KV state if tests use plain KV reads.
}
~~~

`TransactionResult` exposes `transactionId()` and `logs()` for diagnostics; never use them as a business request ID. Plain non-transactional KV reads immediately while unstaging is pending might not yet see every change; tests need bounded polling or transaction-aware reads.

### 7.3. Ambiguous Fault Injection Is Unsuitable for Default CI Regressions


## 8. Testing SDK Automatic Retries When Two Transactions Compete

Couchbase Transactions can **automatically retry attempts or specific operations** upon transient conflicts. A trustworthy test must:

- Run two transactions concurrently against **a shared document**.
- Never use `Thread.sleep` hoping the scheduler creates a race.
- Never assume writer A or B always wins.
- Never assert an exact lambda invocation count, since the SDK can retry at multiple layers.
- Assert the **final business state** once both transactions complete.

### 8.1. Two Transactions Transferring from A to B and C

~~~text
Before:
  Wallet A = 1000
  Wallet B = 200
  Wallet C = 400
  Total = 1600

Transfer X: A -> B, amount 100
Transfer Y: A -> C, amount 100

After both transactions commit:
  Wallet A = 800
  Wallet B = 300
  Wallet C = 500
  Total = 1600
~~~

If both read A=1000 without conflict handling/retries, one transaction might fail or suffer a lost update. The Transactions SDK ensures protocol safety, while **the test may assert both succeed** only if both futures actually complete without error.

### 8.2. Synchronize Only the **First Read**, Never Block Retries

An unconditional barrier inside a transaction lambda will deadlock when the SDK retries the lambda: the new attempt waits for a peer that already finished. Use an `AtomicInteger` so only **the first attempt** awaits the barrier.

~~~java
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import static com.couchbase.client.java.transactions.config.TransactionOptions.transactionOptions;

static TransactionResult competingTransfer(
        Cluster cluster,
        Collection wallets,
        String fromKey,
        String toKey,
        long amount,
        CountDownLatch bothRead,
        CountDownLatch release,
        AtomicInteger attempts) {

    return cluster.transactions().run(ctx -> {
        var from = ctx.get(wallets, fromKey);
        var to = ctx.get(wallets, toKey);

        JsonObject fromBody = from.contentAs(JsonObject.class);
        JsonObject toBody = to.contentAs(JsonObject.class);

        // Each transaction blocks only on the first lambda invocation.
        if (attempts.incrementAndGet() == 1) {
            bothRead.countDown();

            try {
                if (!release.await(12, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Barrier timeout");
                }
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(
                    "Transaction attempt interrupted", interrupted);
            }
        }

        long available = fromBody.getLong("balance");
        if (available < amount) {
            throw new InsufficientFunds();
        }

        fromBody.put("balance", available - amount);
        toBody.put("balance",
            Math.addExact(toBody.getLong("balance"), amount));

        ctx.replace(from, fromBody);
        ctx.replace(to, toBody);
    }, transactionOptions().timeout(Duration.ofSeconds(30)));
}
~~~

`ctx.get` executes before `bothRead.countDown()`. Thus the barrier enforces that **both initial attempts read source A before staging writes**. If an attempt retries, it **does not wait** at the barrier again.

`attempts` counting is for diagnostics, not a mandatory `attempts >= 2` assertion across every SDK minor version. The primary goal is **final state and successful completion of both transactions**.

### 8.3. Two Futures with Timeouts

~~~java
import java.util.UUID;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

@Test
void concurrentTransfersBothCommitWithoutLostUpdate()
        throws Exception {

    String prefix = "it::" + UUID.randomUUID() + "::";
    String a = prefix + "wallet::A";
    String b = prefix + "wallet::B";
    String c = prefix + "wallet::C";

    var wallets = cluster.bucket("shop_it")
        .scope("billing").collection("wallets");

    wallets.insert(a, JsonObject.create().put("balance", 1000L));
    wallets.insert(b, JsonObject.create().put("balance", 200L));
    wallets.insert(c, JsonObject.create().put("balance", 400L));

    CountDownLatch bothRead = new CountDownLatch(2);
    CountDownLatch release = new CountDownLatch(1);
    ExecutorService executor = Executors.newFixedThreadPool(2);

    AtomicInteger xAttempts = new AtomicInteger();
    AtomicInteger yAttempts = new AtomicInteger();

    try {
        Future<TransactionResult> x = executor.submit(() ->
            competingTransfer(cluster, wallets, a, b, 100L,
                bothRead, release, xAttempts));

        Future<TransactionResult> y = executor.submit(() ->
            competingTransfer(cluster, wallets, a, c, 100L,
                bothRead, release, yAttempts));

        assertTrue(bothRead.await(15, TimeUnit.SECONDS),
            "Both transactions have not read initial state yet");
        release.countDown();

        TransactionResult rx = x.get(40, TimeUnit.SECONDS);
        TransactionResult ry = y.get(40, TimeUnit.SECONDS);

        assertNotNull(rx.transactionId());
        assertNotNull(ry.transactionId());

        await().atMost(Duration.ofSeconds(30))
            .untilAsserted(() -> {
                assertEquals(800L, balance(wallets, a));
                assertEquals(300L, balance(wallets, b));
                assertEquals(500L, balance(wallets, c));
            });

        assertEquals(1600L,
            balance(wallets, a)
            + balance(wallets, b)
            + balance(wallets, c));
    } finally {
        release.countDown();
        executor.shutdownNow();
        boolean stopped = executor.awaitTermination(
            15, TimeUnit.SECONDS);

        // Clean up only once workers have stopped; otherwise fail the
        // fixture rather than deleting keys still used by a transaction.
        if (stopped) {
            deleteIfPresent(wallets, a);
            deleteIfPresent(wallets, b);
            deleteIfPresent(wallets, c);
        } else {
            throw new AssertionError(
                "Transaction workers did not stop; skipping mid-flight cleanup");
        }
    }
}
~~~

This test **may require timeout/resource tuning in CI**; never conclude a transaction bug solely from CPU starvation or missing replica quorum. Still, **do not fix every failure by raising sleep times**; inspect the root cause and Transactions SDK logs first.

### 8.4. Do Not Assert That the SDK Runs the Lambda Exactly Twice

The SDK may retry the whole attempt or individual KV operations depending on the error type. Therefore:

- Assert both futures complete **successfully**.
- Assert final state A=800, B=300, C=500.
- Log `xAttempts/yAttempts` as diagnostics.
- Never write `assertEquals(2, xAttempts.get())`.
- Never execute external side effects inside the lambda to “count commits”.
- When timeouts happen, inspect conflict/expiration/infrastructure causes specifically.

For use cases where **only one transaction should succeed**, assert on the domain invariant itself rather than forcing both to succeed.

## 9. Side Effects and At-Least-Once Lambda Execution

Because the lambda can execute multiple attempts, this code is unsafe:

~~~java
cluster.transactions().run(ctx -> {
    // Wrong: email/HTTP does not roll back with Couchbase transactions.
    paymentGateway.charge(customerId, amount);

    var wallet = ctx.get(wallets, walletKey);
    ctx.replace(wallet, adjustedBody);
});
~~~

When conflicts trigger retries, the payment gateway can be called **multiple times**, or succeed even when the transaction eventually rolls back. Sending emails, publishing to Kafka, or writing external audit logs can likewise duplicate.

### 9.1. What Is Allowed Inside a Transaction Lambda

| Action | Recommendation |
| --- | --- |
| `ctx.get` / `ctx.insert` / `ctx.replace` / `ctx.remove` | Proper transactional API |
| Pure, deterministic JSON reads and calculations | Appropriate |
| Validating business invariants | Appropriate; throw domain error |
| Reading immutable config sources | Appropriate if unchanged across attempts |
| Firing an HTTP payment charge | No, external side effect outside transaction |
| Sending Kafka events directly | No, risks duplicates |
| Generating a fresh UUID per attempt for a business request | No, use a stable request ID |
| Recording `AtomicInteger` for test barriers | Test-only instrumentation, not a production side effect |
| DDL `CREATE INDEX` | Must never execute inside a transaction |

### 9.2. Outbox/Operation Documents Instead of Direct Side Effects

You can stage an **outbox document** alongside transactional mutations and let an async worker emit events post-commit. Event delivery itself can still retry, so consumers need event-ID idempotency.

~~~java
cluster.transactions().run(ctx -> {
    var from = ctx.get(wallets, a);
    var to = ctx.get(wallets, b);

    // ctx.replace(from, newFromBody);
    // ctx.replace(to, newToBody);

    // Stage operation event: never publish to Kafka inside the lambda.
    ctx.insert(outboxCollection,
        "outbox::" + requestId,
        JsonObject.create()
            .put("type", "TransferCommitted")
            .put("request_id", requestId)
            .put("amount", amount));
});
~~~

`requestId` must be generated **outside the transaction lambda** and bound to one business operation, independent of which attempt wins. Never let an outbox turn into an unbounded array inside a wallet document.

## 10. Idempotency on Replayed Requests or Ambiguous Commits

Couchbase transactions guarantee atomicity across participating database mutations; **they do not automatically guarantee a `requestId` is processed at most once**.

Example: an API receives `POST /transfers`, the client times out, and resends the same body:

~~~text
request_id = req-123
from A, to B, amount 250

Attempt 1 may have COMMITTED while the response was lost.
Attempt 2 must NOT transfer another 250.
~~~

### 10.1. Transactional Request Marker

One approach uses collection `billing.transfer_requests` and key:

~~~text
it::<tenantId>::transfer::<requestId>
~~~

Inside the transaction:

~~~java
var transferRequests = cluster.bucket("shop_it")
    .scope("billing")
    .collection("transfer_requests");

cluster.transactions().run(ctx -> {
    // Attempt to create the request marker in the same transaction.
    ctx.insert(transferRequests, requestKey,
        JsonObject.create()
            .put("from", fromKey)
            .put("to", toKey)
            .put("amount", amount)
            .put("state", "APPLIED"));

    var from = ctx.get(wallets, fromKey);
    var to = ctx.get(wallets, toKey);

    JsonObject f = from.contentAs(JsonObject.class);
    JsonObject t = to.contentAs(JsonObject.class);

    if (f.getLong("balance") < amount) {
        throw new InsufficientFunds();
    }

    f.put("balance", f.getLong("balance") - amount);
    t.put("balance", t.getLong("balance") + amount);

    ctx.replace(from, f);
    ctx.replace(to, t);
});
~~~

**The marker and both balances share the same transaction.** If an attempt rolls back, the marker does not commit independently. If `requestId` is reused, transactional `insert` fails on duplicate. The adapter must distinguish:

- Marker exists with **identical** payload → return prior operation result (per policy).
- Marker exists with **different** payload → reject reused request ID.
- Marker absent → execute new operation.
- Commit ambiguous → reconcile via marker, **never blindly re-transfer**.

This is a protocol skeleton; production requires handling **concurrent duplicate requests**, state transitions, timeouts, cleanup, and bounded retries.

### 10.2. Testing Replays of the Same requestId

~~~text
Given: A=1000, B=200, transfer marker req-123 does not exist
When:  Run transfer(req-123, A, B, 250)
Then:  A=750, B=450, marker APPLIED
When:  Call transfer(req-123, identical payload) again
Then:  No extra debit; A=750, B=450
When:  Call req-123 with different amount
Then:  Policy reports conflict, balances unchanged
~~~

Assert not only that the marker exists, but also that **balances remain unchanged on replay**. If a client received `TransactionCommitAmbiguousException`, let a reconciliation job/adapter verify whether the marker committed and inspect final balances instead of immediately asserting rollback.

## 11. Spring Data Couchbase: Test @Transactional Along Real Boundaries

Spring Data Couchbase supports transactions via `@Transactional`, `CouchbaseTransactionManager`, and `CouchbaseTransactionalOperator` when properly configured. Repository/template operations can enlist in the transaction context.

**However:** a test passing SDK `cluster.transactions().run` **does not prove a `@Transactional` service is proxied by Spring**. Test the real Spring Data path directly.

### 11.1. Entity @Version Long and Keyspace

Spring Data Couchbase transaction docs require `@Version Long` on entities to preserve CAS.

~~~java
package com.example.shop.billing;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
@Scope("billing")
@Collection("wallets")
public class WalletDocument {
    @Id private String id;
    @Version private Long cas;

    @Field private String owner;
    @Field private long balance;

    protected WalletDocument() {}

    public WalletDocument(String id, String owner, long balance) {
        if (id == null || id.isBlank()
                || owner == null || owner.isBlank()
                || balance < 0) {
            throw new IllegalArgumentException("Invalid wallet");
        }
        this.id = id;
        this.owner = owner;
        this.balance = balance;
    }

    public String getId() { return id; }
    public Long getCas() { return cas; }
    public String getOwner() { return owner; }
    public long getBalance() { return balance; }

    public void debit(long amount) {
        if (amount <= 0 || balance < amount) {
            throw new InsufficientFunds();
        }
        balance -= amount;
    }

    public void credit(long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount");
        }
        balance = Math.addExact(balance, amount);
    }
}
~~~

Repository:

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface WalletRepository
        extends CouchbaseRepository<WalletDocument, String> {
}
~~~

With `@Version Long`, Spring Data entity mapping and CAS metadata tests must run against a real server. Never simulate CAS with a JSON `version` field. For SDK raw JSON fixtures, Spring Data may require `_class`/alias type metadata; seeding via repository and **reading back** before transaction tests is often cleanest.

### 11.2. Real Service with @Transactional

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class WalletTransferService {
    private final WalletRepository wallets;

    public WalletTransferService(WalletRepository wallets) {
        this.wallets = wallets;
    }

    @Transactional
    public void move(String aKey, String bKey,
                     long amount, boolean failAfterDebit) {

        WalletDocument from =
            wallets.findById(aKey).orElseThrow();
        WalletDocument to =
            wallets.findById(bKey).orElseThrow();

        from.debit(amount);
        wallets.save(from);

        if (failAfterDebit) {
            throw new IllegalStateException(
                "Simulated business failure after debit");
        }

        to.credit(amount);
        wallets.save(to);
    }
}
~~~

Tests must verify the **right `CouchbaseTransactionManager`** is active, especially if the application also defines a JPA/JDBC transaction manager. Enable `@EnableTransactionManagement` in a transaction-supporting configuration, ensure the service is a Spring bean, and invoke the method through the **Spring proxy from outside**.

### 11.3. Never Self-Invoke Within the Same Class Expecting AOP Interception

Wrong:

~~~java
@Service
class Example {
    void outer() {
        move(...); // Self-invocation: bypasses Spring proxy.
    }

    @Transactional
    void move(...) { ... }
}
~~~

Properly inject `@Autowired WalletTransferService` and invoke the public transactional method from outside. Constructing `new WalletTransferService(repository)` directly in Java means `@Transactional` is **never intercepted by Spring**.

### 11.4. Test Slices and Transaction Configuration

`@DataCouchbaseTest` normally loads only the data layer; it does not auto-scan business services. For service tests:

- Use `@SpringBootTest` when full application/transaction-manager configuration is required.
- Or use `@DataCouchbaseTest` + `@Import(WalletTransferService.class)` along with test configuration supplying transaction beans/proxies.
- Verify the `CouchbaseTransactionManager` bean exists and is selected by `@Transactional`.
- When multiple managers exist, specify the transaction manager name/config verified by your project.
- Keep container/collection/schema provisioning ahead of method calls.
- Never invoke transactional methods via `this` or static helpers bypassing the proxy.

### 11.5. Testing @Transactional Commit and Rollback

~~~java
@Autowired WalletTransferService service;
@Autowired WalletRepository walletRepository;

@Test
void springTransactionalServiceCommitsBoth() {
    // Seed two WalletDocuments into billing.wallets with unique keys.
    // Call service.move(a, b, 250, false) via injected proxy.
    // Verify A=750, B=450 on the real database.
}

@Test
void springTransactionalServiceRollsBackOnRuntimeError() {
    // Seed A=1000, B=200 via the real repository.
    assertThrows(IllegalStateException.class,
        () -> service.move(a, b, 250, true));
    // Verify A=1000, B=200; never assert only the exception.
}
~~~

This is a **skeleton**; exact exception wrapping/translation may vary by Spring Data release. Most critically: if the transaction manager or proxy is misconfigured, the service can persist the debit and throw an exception **without rolling back**. Checking final server state catches this immediately, whereas `assertThrows` alone produces a false PASS.

### 11.6. Do Not Assume rollbackFor/noRollbackFor Behave Like JPA

Spring Data Couchbase documentation notes that in documented releases, certain `@Transactional` attributes such as **rollback attributes** are not supported identically to JDBC/JPA transaction integration; isolation is documented as **read-committed**. Therefore never copy a `@Transactional(rollbackFor=...)` test from JPA and assume Couchbase shares those exact semantics.


## 12. Reactive Transactions and CouchbaseTransactionalOperator

Spring Data Couchbase provides `CouchbaseTransactionalOperator` for building transactions in reactive pipelines; the Java SDK also offers `cluster.reactive().transactions().run(...)`. Both must be tested with **subscribed publishers**, rather than merely creating a `Mono` and ending the test.

### 12.1. Reactive SDK Transaction

~~~java
import com.couchbase.client.java.json.JsonObject;
import reactor.test.StepVerifier;

var walletsReactive = cluster.bucket("shop_it")
    .scope("billing")
    .collection("wallets")
    .reactive();

var result = cluster.reactive().transactions().run(ctx ->
    ctx.get(walletsReactive, fromKey)
        .flatMap(from -> ctx.get(walletsReactive, toKey)
            .flatMap(to -> {
                JsonObject f = from.contentAs(JsonObject.class);
                JsonObject t = to.contentAs(JsonObject.class);

                if (f.getLong("balance") < 250L) {
                    return reactor.core.publisher.Mono.error(
                        new InsufficientFunds());
                }

                f.put("balance", f.getLong("balance") - 250L);
                t.put("balance", t.getLong("balance") + 250L);

                return ctx.replace(from, f)
                    .then(ctx.replace(to, t));
            }))
);

StepVerifier.create(result)
    .assertNext(tx ->
        org.junit.jupiter.api.Assertions.assertNotNull(
            tx.transactionId()))
    .verifyComplete();
~~~

Afterward verify the state of **both wallets on the server**, accounting for the unstaging window. Reactive rollback tests can use `expectError` matching actual exception translation; never treat an arbitrary `Mono.error` as a valid transaction rollback if the error occurred before touching the database.

### 12.2. Notes on Spring's Reactive Operator

Per Spring Data Couchbase documentation, when creating the operator manually, use Spring Data Couchbase's `CouchbaseTransactionalOperator.create(manager)` factory rather than assuming generic Spring `TransactionalOperator.create(manager)` has identical semantics across all releases.

~~~java
// Skeleton: run only when the transaction manager
// and Spring Data Couchbase version support the exact API.
@Autowired CouchbaseTransactionalOperator operator;
@Autowired ReactiveCouchbaseTemplate reactiveTemplate;

// Use operator to wrap reactive Couchbase operations.
// Results must be subscribed with StepVerifier.
~~~

Never call `block()` on a production reactive event loop. `StepVerifier.withVirtualTime` does not fast-forward Couchbase server transaction cleanup, network timeouts, or TTL either.

## 13. SQL++ Inside Transactions and DDL Limits

Couchbase transactions support KV and many SQL++ DML statements like SELECT/INSERT/UPDATE/DELETE/MERGE. However, **DDL `CREATE INDEX` cannot run inside a transaction lambda**.

~~~text
Right:
  Provision scope/collection/index in fixture before test
  Wait for index ONLINE
  Inside lambda use ctx.get/ctx.replace/ctx.query

Wrong:
  Inside lambda run CREATE INDEX then SELECT
~~~

Transferring funds via key-based `ctx.get(collection, key)` needs no secondary index. When an app uses `ctx.query` filtering on JSON fields, Query/Index Services and matching indexes are required, and query consistency must be verified per SDK and Spring Data version.

**Read-your-own-writes inside a transaction** is distinct from external SQL++ queries immediately seeing index updates. `REQUEST_PLUS` helps an external query needing read-after-write, but does not replace transaction commits or index creation.

## 14. Retry Strategy by Error Type

| Scenario | How to Handle |
| --- | --- |
| Transient write-write conflict | Let the SDK retry within transaction budget |
| Rebalance or recoverable transient error | Rely on SDK/configured timeout; monitor attempts |
| Insufficient funds/stock | Domain reject; never retry |
| Duplicate request ID | Reconcile marker/payload; never debit twice |
| Bad JSON/converter or RBAC error | Fail fast and fix configuration |
| `DurabilityImpossible` on single-node bucket | Fix replica count / topology |
| `TransactionExpired` before commit | Not committed; re-decide per operation policy |
| `TransactionCommitAmbiguous` | Commit status unknown; reconciliation required |
| HTTP/Kafka side effects inside lambda | Redesign; never treat retries as safe |

Transaction timeouts can be configured via `TransactionOptions.timeout`:

~~~java
import java.time.Duration;
import static com.couchbase.client.java.transactions.config.TransactionOptions.transactionOptions;

TransactionResult result = cluster.transactions().run(
    ctx -> {
        // Transactional operations.
    },
    transactionOptions().timeout(Duration.ofSeconds(30))
);
~~~

30 seconds is merely an **illustrative value**, not a mandatory SLO or default. Increasing timeouts excessively lets staged mutations hold conflicts against other transactions longer; size budgets to your workload and monitor latency.

## 15. Cleanup, Test Isolation, and CI

### 15.1. Maintain Data Ownership

- Each `@Test` uses an isolated `it::<runId>::` prefix for wallet keys and transfer request keys.
- Cleanup in `finally` deletes only owned keys—never `deleteAll` on shared collections.
- Never drop scopes/collections used by other tests.
- When futures time out, release latches and **wait for worker threads to stop before cleanup**.
- On ambiguous commits, never delete markers/balances before reconciliation determines actual state.
- When a transaction committed while unstaging is pending, wait for committed KV state when tests use plain KV reads.

### 15.2. Context Cache and Lifecycles

Spring TestContext caches `ApplicationContext` instances, while JUnit's Testcontainers extension stops `static @Container` per test class. If a cached context is reused with mapped ports from a stopped container, the subsequent class fails to connect. Align context–container lifecycles or isolate contexts per resource. Never enable Testcontainers reuse by default in CI to mask this issue.

### 15.3. Metrics and Logs

| Suggested Metric | Meaning |
| --- | --- |
| `cb_tx_commit_total` | Successful commits |
| `cb_tx_rollback_total` | Pre-commit failures |
| `cb_tx_attempt_total` | Attempt counts, including retries |
| `cb_tx_conflict_retry_total` | Retries due to contention |
| `cb_tx_expired_total` | Pre-commit timeouts |
| `cb_tx_ambiguous_total` | Uncertain commit outcomes |
| `cb_tx_unstaging_pending_total` | Committed while unstaging still pending |
| `cb_tx_latency_seconds` | Latency p50/p95/p99 |
| `transfer_duplicate_request_total` | Replayed request IDs |

These names are **application-defined metrics**, not metrics automatically emitted by Couchbase. `TransactionResult.logs()` / `TransactionFailedException.logs()` aid debugging; log transaction IDs and exception taxonomy while never logging passwords, PII, or raw production JSON.

### 15.4. Environment Error Matrix

| Symptom | Likely Cause |
| --- | --- |
| Docker fails to start | Runtime/permissions/CI setup |
| Container running, transaction fails immediately | KV service, replica durability, RBAC |
| `DurabilityImpossibleException` | Single node with incompatible bucket replicas |
| Collection not found | Fixture didn't provision or manifest not usable yet |
| `TransactionExpired` | Contention/retry timeout or insufficient resources |
| `TransactionCommitAmbiguous` | Commit point uncertain; must reconcile |
| Plain KV right after success sees stale document | Unstaging not yet finished |
| Rollback test still loses money | Mutation outside `ctx` or wrong Spring proxy/manager |
| Two-transaction test deadlocks | Barrier blocking retry attempts too |
| Passes alone, fails in suite | Key collisions / context cache / cleanup |
| Reactive test does not run | Publisher unsubscribed |

**CI skipping integration tests due to missing Docker is NOT a PASS.** Distinguish green builds/unit tests from actual persistence transaction execution evidence.

## 16. Practice Exercise: Atomic Order Placement and Stock Deduction

An application has:

~~~text
Bucket: shop_it
Scope: commerce
Collection: stocks
Collection: orders
Collection: order_requests (idempotency)
Stock key: it::<runId>::stock::coffee250
Order key: it::<runId>::order::<orderId>
Request key: it::<runId>::request::<requestId>
~~~

Initial stock:

~~~json
{"sku": "coffee250", "available_units": 5}
~~~

Order:

~~~json
{"sku": "coffee250", "quantity": 2, "status": "CONFIRMED"}
~~~

### 16.1. Test Requirements

1. Start a single-node test cluster with compatible bucket durability and provisioned collections.
2. **Commit success:** create Order `quantity=2` and decrement Stock from 5 to 3.
3. **Rollback:** stage Stock decrement then throw before `ctx.insert(Order)`; Stock stays 5, Order does not exist.
4. **Business reject:** Order `quantity=6` rejected; Stock/Order unchanged.
5. **Concurrent operations:** two requests of `quantity=2` with `Stock=5`; both can commit after retry, leaving `Stock=1`.
6. **Insufficient after retry:** `Stock=3`, two requests of `quantity=2`; only one accepted, `Stock=1`, never negative.
7. **Replay:** identical `requestId` does not create two orders or deduct stock twice.
8. **Ambiguous:** adapter reconciles marker without blindly debiting again.
9. **Raw JSON/CAS:** inspect fields and `@Version` if using Spring Data.
10. Clean up by `runId` after transaction tasks have genuinely stopped.

### 16.2. Transaction Skeleton

~~~java
var stocks = cluster.bucket("shop_it")
    .scope("commerce").collection("stocks");
var orders = cluster.bucket("shop_it")
    .scope("commerce").collection("orders");

TransactionResult tx = cluster.transactions().run(ctx -> {
    var stock = ctx.get(stocks, stockKey);
    JsonObject body = stock.contentAs(JsonObject.class);

    int available = body.getInt("available_units");
    if (available < quantity) {
        throw new InsufficientStock();
    }

    body.put("available_units", available - quantity);
    ctx.replace(stock, body);
    ctx.insert(orders, orderKey,
        JsonObject.create()
            .put("sku", sku)
            .put("quantity", quantity)
            .put("status", "CONFIRMED"));
});
~~~

`stockKey`, `orderKey`, `sku`, and `quantity` must be determined **before the lambda**. Never generate a random `orderKey` inside each retry attempt. This skeleton lacks a request marker, so safe replay support requires adding `order_requests` into the same transaction.

### 16.3. Self-Check

1. **Are two consecutive `repository.save` calls atomic by default?** No.
2. **Can a transaction lambda execute multiple times?** Yes, on eligible transient errors.
3. **What does the ATR store?** Attempt/commit-state metadata.
4. **Is a staged mutation committed yet?** No.
5. **Does `unstagingComplete=false` mean rollback?** No.
6. **What does `TransactionFailed` tell us?** The commit point was not reached.
7. **How does Expired differ from Ambiguous?** Expired did not reach commit; Ambiguous is unknown.
8. **Why do single-node tests need attention to replicas?** Transactions perform durable writes.
9. **Can you call `collection.upsert` directly inside a transaction lambda?** No, if the operation must participate in the transaction.
10. **Can `CREATE INDEX` run inside a lambda?** No.
11. **Is an HTTP payment charge inside a lambda retry-safe?** No.
12. **Which attempt should a test barrier hold?** Only the first attempt, never all retries.
13. **Is asserting an exception enough for a rollback test?** No; inspect all involved state.
14. **Is asserting the total balance enough for a commit test?** No; check each wallet/operation too.
15. **Does `@Transactional` require a Spring proxy?** Yes, under proxy-based Spring AOP.
16. **Does self-invocation go through the proxy?** No.
17. **Do reactive transactions require subscribing?** Yes.
18. **Can an ambiguous commit automatically re-transfer funds?** No; reconcile first.
19. **Does single-document CAS replace multi-document transactions?** No.
20. **Does CI skipping tests without Docker count as an integration PASS?** No.

## 17. Pre-Completion Checklist

- [ ] Real test Couchbase Server with compatible image/SDK/Testcontainers/Spring versions.
- [ ] Bucket durability/quorum matches node count.
- [ ] Scopes/collections exist and readiness uses timeouts.
- [ ] Zero production resources or secrets used.
- [ ] All KV mutations inside SDK transactions go through `ctx`.
- [ ] Zero HTTP/Kafka side effects inside the lambda.
- [ ] Commit tests verify both wallets and the conservation invariant.
- [ ] Rollback tests fail after a staged mutation and verify all states remain unchanged.
- [ ] Never confuse `TransactionFailed`/`Expired` with `CommitAmbiguous`.
- [ ] Distinguish commit point from unstaging completion.
- [ ] Retry tests create real contention without asserting exact attempt counts.
- [ ] Barriers never block retry attempts indefinitely.
- [ ] Idempotency/reconciliation uses an operation marker when requests replay.
- [ ] Spring `@Transactional` tests verify both the proxy and the right transaction manager.
- [ ] Never assume JPA-identical `rollbackFor` semantics without verifying your Spring Data version.
- [ ] Reactive tests and cleanup are subscribed.
- [ ] Owned keys are cleaned up only after all workers stop.
- [ ] CI classifies infrastructure, conflict, business failure, and ambiguous outcomes separately.
- [ ] Never treat single-node tests as proof of production failover/quorum.
- [ ] Never manually tamper with internal ATRs or transaction XATTRs.

## Official References

- [Couchbase Java SDK — Using Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): `ctx` methods, retries, and the transactions API.
- [Couchbase Java SDK — Transaction Concepts](https://docs.couchbase.com/java-sdk/current/concept-docs/transactions.html): ATR, staging, commit/rollback, cleanup.
- [Couchbase Java SDK — Error Handling](https://docs.couchbase.com/java-sdk/current/concept-docs/transactions-error-handling.html): failed/expired/ambiguous and unstaging.
- [Couchbase Java SDK — Transactions API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/transactions/Transactions.html): `run` lambdas/options.
- [Couchbase Server — Transactions](https://docs.couchbase.com/server/current/learn/data/transactions.html): topology and replica prerequisites.
- [Couchbase Server — Durability](https://docs.couchbase.com/server/current/learn/data/durability.html): durable writes, quorum/replicas.
- [Spring Data Couchbase — Transactions](https://docs.spring.io/spring-data/couchbase/reference/couchbase/transactions.html): `@Transactional`, managers/operators.
- [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Version Long`, mapping.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): repository operations.
- [Testcontainers Java — Couchbase Module](https://java.testcontainers.org/modules/databases/couchbase/): `CouchbaseContainer` and `BucketDefinition`.
- [Testcontainers Java — JUnit Jupiter](https://java.testcontainers.org/test_framework_integration/junit_5/): `@Container` lifecycle.
- [Spring Boot — Testcontainers Support](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection`.
- [Project Reactor — StepVerifier](https://projectreactor.io/docs/test/release/reference/): testing reactive publishers.
