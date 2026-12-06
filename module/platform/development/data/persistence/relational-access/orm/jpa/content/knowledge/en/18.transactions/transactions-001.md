# Transaction Boundaries and Business Operation Correctness

A business operation often needs to modify **multiple related records**. For example, transferring 30,000 VND from wallet A to wallet B is not just running two `UPDATE` statements: the system must also check the balance, record a transaction ID to prevent duplicate processing, and ensure **there is no state where "A is debited but B is not credited"** after a failure.

In JPA, the **transaction boundary** defines which read/write operations belong together in a single unit of commit or rollback. This boundary directly affects business correctness: validation rules, concurrency control against simultaneous updates, SQL emission timing, exceptions, retry capability, and interactions with external systems.

This lesson belongs to the **Transactions** chapter of the *Data Persistence Relational Access ORM JPA* topic and explains how to choose transaction boundaries by **use case**, not per repository statement; distinguish flush from commit; implement transactions in Java SE and Spring; handle update contention, idempotency, and scenarios where events must be published after persisting data.

## 1. A Business Operation May Consist of Multiple Changes

Suppose there are two internal accounts:

| Wallet | Balance Before | Operation | Balance After |
|---|---:|---|---:|
| A | 100,000 | Debit 30,000 | 70,000 |
| B | 50,000 | Credit 30,000 | 80,000 |
| Total | 150,000 | No money created or lost | 150,000 |

If the business logic also requires a transfer journal, we have an additional `transfer_journal` record with a unique request ID.

The correctness conditions (*invariants*) include:

1. **No money created or lost:** for a successful internal transfer, the total balance A + B remains unchanged.
2. **No negative balance** if the product does not allow overdrafts.
3. **Never process the same request twice:** one `requestId` only creates one effective transaction.
4. **Report success only after commit:** success cannot be concluded simply because `persist` or `flush` returned.
5. **Concurrent updates do not lose changes:** two requests debiting the same balance must be controlled.

Service code that splits three operations into three independent transactions is a dangerous design:

```java
// Example of an INCORRECT design if each call commits independently.
walletRepository.debitAndCommit(fromId, amount);
walletRepository.creditAndCommit(toId, amount);
journalRepository.saveAndCommit(requestId, fromId, toId, amount);
```

If the second or third call fails, the first call has already committed and the whole operation cannot simply be rolled back by a new JPA transaction.

**The right boundary typically encompasses a complete execution of the transfer use case**, provided those changes belong to the same database/resource transaction supporting the corresponding atomicity mechanism.

```mermaid
flowchart TD
    R["Receive transfer command"] --> V["Validate request and permissions"]
    V --> B["Begin DB transaction"]
    B --> I["Check if requestId was already processed"]
    I --> L["Load wallets A and B"]
    L --> C["Check balance / rules"]
    C --> U["Debit A, credit B"]
    U --> J["Add transaction journal entry"]
    J --> F["Flush / check constraints"]
    F --> K{"Commit succeeded?"}
    K -->|"Yes"| S["Return success result"]
    K -->|"No"| X["Rollback; return error or controlled retry"]
```

On the Java side, many steps may appear as setters or domain methods; the actual SQL is typically emitted by JPA on flush/commit. The core point is that the related steps **reside together in the same transaction** and invariants must be protected under concurrency.

## 2. Transaction and Persistence Context Are Not the Same Concept

In a JPA unit of work, there are two scopes that are often confused:

- **Transaction:** the commit/rollback boundary for changes; related to atomicity and isolation from other transactions.
- **Persistence context:** the set of entity instances managed by an `EntityManager`, serving identity map, dirty checking, and synchronizing entity state to the DB.

Example inside a transaction:

```java
WalletAccount from = em.find(WalletAccount.class, "A");
from.debit(amount);
// from is managed; the provider tracks changes.

em.flush();
// SQL may have already executed, but the transaction is not committed yet.

tx.commit();
// Only if this succeeds are the changes committed.
```

Meaning table:

| Operation | Primary Effect | Guarantees Business Operation Committed? |
|---|---|---|
| `new WalletAccount(...)` | Creates a Java object | No |
| `em.persist(entity)` | Puts a new entity into managed state | No |
| Modifying a field of a managed entity | Marks or updates state for dirty checking | No |
| `em.flush()` | Synchronizes pending SQL within the transaction | **No** |
| `tx.commit()` | Ends the transaction with a commit | Only when commit actually succeeds |
| `tx.rollback()` | Discards the transaction's changes | No successful business operation |
| `em.clear()` | Detaches entities in the persistence context | **Does not** commit/rollback |
| `em.close()` | Closes an application-managed EntityManager | **Does not** replace commit |

An application-created `EntityManager` in Java SE can span multiple transactions depending on design. Conversely, in many Spring/Jakarta EE applications, the persistence context is bound to a transaction or container environment. **Do not infer transaction boundaries from the lifecycle of a Java object.**

## 3. How Does ACID Help Business Correctness?

ACID is usually explained through four properties:

### Atomicity

Changes within a transaction are committed as a single unit or rolled back. With a transfer, if both updates and the journal use the **same transaction of a single DB**, a failure before commit must not leave "only A debited".

Atomicity does not automatically cover emails, HTTP APIs, message brokers, or another DB unless they participate in the same distributed transaction mechanism.

### Consistency

Database constraints and business logic must transition data from one valid state to another valid state. **A DB transaction does not write business rules on behalf of the application**: if code allows debiting into negative values or crediting the wrong wallet, a completely atomic transaction can still commit a business-invalid result.

Validation, business invariants, PK/FK/UNIQUE/CHECK constraints, and concurrent update policies must work together.

### Isolation

Two concurrent transactions can interact through read/written data. The DB's isolation level determines which phenomena are prevented or can still occur. **Atomicity does not mean no lost updates or no race conditions.**

### Durability

Once commit succeeds, the storage system must ensure data durability according to the DB's guarantees and durability configuration. In practice, one must also consider replication, backups, failover, and the DBMS's commit acknowledgment boundary.

**In summary:** ACID is the foundation, but business correctness requires **appropriate boundaries, proper constraints, concurrency handling, and coordination with external systems**.

## 4. Choose Boundaries by Use Case, Not by Repository

An order creation service might need to:

- Check the customer and permissions.
- Determine the applicable pricing.
- Create the order and order lines.
- Reserve inventory.
- Write an outbox record to publish an event after commit.

If all internal changes reside in the same database, the transaction boundary usually wraps **the entire state-changing portion that must be atomic**.

```text
HTTP POST /orders
    |
    v
Validate syntax and authenticate caller
    |
    v
CheckoutService.placeOrder(command)   <--- Begin transaction
    |-- Load product/inventory
    |-- Check rules and quantities
    |-- Create order/order lines
    |-- Decrement or reserve inventory
    |-- Save outbox event
    +-- Commit transaction            <--- End transaction
    |
    v
Return 201/response containing orderId
```

Do not create a transaction for **each individual repository call** if those repositories together form an indivisible business operation. On the other hand, do not keep a transaction open **throughout several minutes of a user editing a form** or while calling slow external services. It is usually necessary to separate:

1. **Preparation outside the transaction:** parse input, basic validation, DB-independent calculations, calling external services only when needed per dedicated policy.
2. **Short DB transaction:** read/check state that needs consistency, write changes, and commit.
3. **Post-commit actions:** notifications, search index updates, or publishing messages via a reliable mechanism.

One HTTP request can contain multiple use cases, and there is no mechanical rule that "one HTTP request equals one DB transaction". A sensible boundary is **the unit of change that must preserve shared invariants**.

## 5. Java SE: RESOURCE_LOCAL Transactions in JPA

With an application-managed `EntityManager` using `RESOURCE_LOCAL`, the application controls the transaction via `EntityTransaction`:

```java
EntityManager em = emf.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        // Load and modify managed entities.
        // Persist additional new entities if needed.

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
} finally {
    em.close();
}
```

Important rules:

- Do not assume `persist` has committed the data.
- `commit` can throw an exception due to constraint violations, locks, optimistic conflicts, or DB failures.
- On error, roll back the active transaction and close the EntityManager after handling; normally do not continue business operations as if the transaction were unaffected.
- Do not manually call `tx.begin()/commit()` inside a transaction managed by Spring/JTA/container; let the transaction manager coordinate.
- A successful transaction does not mean every task outside the DB has succeeded.

In the next sections, we will build a complete money transfer example to clearly see the relationship between transactions, dirty checking, and business constraints.

## 6. Complete Java SE Example: Transferring Money Between Two Wallets

We choose three entities/tables:

- `WalletAccount` with a string key `id`, balance, and `@Version`.
- `TransferJournal` with `requestId` as primary key, recording processed transaction info.
- `TransactionService` demonstrating an atomic transfer using EntityManager.

For simplicity, the example assumes the wallets use the **same currency**, have no fees, and involve no interbank transfers. When developing a real product, you must add currency, a ledger, reconciliation, transfer permissions, limits, and appropriate regulatory requirements.

### 6.1. Project Structure

```text
transaction-boundary-demo/
├── pom.xml
└── src/main/
    ├── java/demo/
    │   ├── WalletAccount.java
    │   ├── TransferJournal.java
    │   └── Main.java
    └── resources/
        └── META-INF/
            └── persistence.xml
```

The example uses Java 17, Jakarta Persistence 3.1, Hibernate ORM 6.x, and H2. The versions in `pom.xml` represent an illustrative set for the same API generation, not a claim of the latest versions.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo</groupId>
    <artifactId>transaction-boundary-demo</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>jakarta.persistence</groupId>
            <artifactId>jakarta.persistence-api</artifactId>
            <version>3.1.0</version>
        </dependency>
        <dependency>
            <groupId>org.hibernate.orm</groupId>
            <artifactId>hibernate-core</artifactId>
            <version>6.6.4.Final</version>
        </dependency>
        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <version>2.3.232</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.4.1</version>
                <configuration>
                    <mainClass>demo.Main</mainClass>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

### 6.2. The WalletAccount Entity

File `src/main/java/demo/WalletAccount.java`:

```java
package demo;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

@Entity
@Table(name = "wallet_account")
public class WalletAccount {

    @Id
    @Column(name = "id", length = 64, updatable = false)
    private String id;

    @Column(name = "balance", nullable = false, precision = 19, scale = 2)
    private BigDecimal balance;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    protected WalletAccount() {
        // No-arg constructor for JPA.
    }

    public WalletAccount(String id, BigDecimal initialBalance) {
        this.id = Objects.requireNonNull(id, "id");
        this.balance = normalize(initialBalance);
        if (balance.signum() < 0) {
            throw new IllegalArgumentException("Negative initial balance");
        }
    }

    public String getId() {
        return id;
    }

    public BigDecimal getBalance() {
        return balance;
    }

    public Long getVersion() {
        return version;
    }

    public void debit(BigDecimal amount) {
        BigDecimal value = positive(amount);
        if (balance.compareTo(value) < 0) {
            throw new IllegalStateException("Insufficient funds");
        }
        balance = balance.subtract(value);
    }

    public void credit(BigDecimal amount) {
        BigDecimal value = positive(amount);
        balance = balance.add(value);
    }

    private static BigDecimal positive(BigDecimal amount) {
        BigDecimal value = normalize(amount);
        if (value.signum() <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
        return value;
    }

    static BigDecimal normalize(BigDecimal amount) {
        Objects.requireNonNull(amount, "amount");
        return amount.setScale(2, RoundingMode.UNNECESSARY);
    }
}
```

Key characteristics:

- The wallet key is assigned by the application before persisting; the example fixes IDs `"A"` and `"B"`.
- Monetary amounts use `BigDecimal`, not `double`, for financial representation.
- `normalize` requires amounts to be representable with exactly two decimal places without rounding; real rounding rules must follow business policy.
- `debit` checks the current balance and disallows negative values.
- `@Version` helps the provider detect conflicts when two transactions update the same wallet row concurrently.
- Business constructors/setters only enforce rules in Java; a real database should still have `CHECK(balance >= 0)`, constraints, and concurrency control.

### 6.3. The TransferJournal Entity — Request ID for Duplicate Prevention

File `src/main/java/demo/TransferJournal.java`:

```java
package demo;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "transfer_journal")
public class TransferJournal {

    @Id
    @Column(name = "request_id", length = 80, updatable = false)
    private String requestId;

    @Column(name = "from_wallet", length = 64, nullable = false,
            updatable = false)
    private String fromWallet;

    @Column(name = "to_wallet", length = 64, nullable = false,
            updatable = false)
    private String toWallet;

    @Column(name = "amount", precision = 19, scale = 2,
            nullable = false, updatable = false)
    private BigDecimal amount;

    protected TransferJournal() {
        // Constructor for JPA.
    }

    public TransferJournal(
            String requestId,
            String fromWallet,
            String toWallet,
            BigDecimal amount) {

        this.requestId = Objects.requireNonNull(requestId);
        this.fromWallet = Objects.requireNonNull(fromWallet);
        this.toWallet = Objects.requireNonNull(toWallet);
        this.amount = WalletAccount.normalize(amount);
    }

    public boolean matches(
            String from, String to, BigDecimal requestedAmount) {

        return fromWallet.equals(from)
            && toWallet.equals(to)
            && amount.compareTo(
                    WalletAccount.normalize(requestedAmount)) == 0;
    }
}
```

`request_id` is the primary key, so the database rejects two journal records with the same request ID. We need **both a business check on replay** and **a DB constraint**: checking `find` alone before inserting will not eliminate a race condition between two concurrent requests.

In a real project, a journal usually also needs a timestamp, status, actor, currency, and foreign keys or accounting references. The example intentionally focuses on the transaction boundary.

### 6.4. persistence.xml

File `src/main/resources/META-INF/persistence.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
             xsi:schemaLocation="
                 https://jakarta.ee/xml/ns/persistence
                 https://jakarta.ee/xml/ns/persistence/persistence_3_1.xsd"
             version="3.1">

    <persistence-unit name="walletPU" transaction-type="RESOURCE_LOCAL">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>

        <class>demo.WalletAccount</class>
        <class>demo.TransferJournal</class>
        <exclude-unlisted-classes>true</exclude-unlisted-classes>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:walletdb;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user" value="sa"/>
            <property name="jakarta.persistence.jdbc.password" value=""/>

            <property name="jakarta.persistence.schema-generation.database.action"
                      value="drop-and-create"/>
        </properties>
    </persistence-unit>
</persistence>
```

`drop-and-create` drops and recreates the schema when initializing the persistence unit, **only for demos/tests**. In production, use managed migrations/schemas and appropriate DB constraints.

### 6.5. Main — One Transaction for the Entire Transfer

File `src/main/java/demo/Main.java`:

```java
package demo;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;

import java.math.BigDecimal;
import java.util.Objects;
import java.util.UUID;

public class Main {

    public static void main(String[] args) {
        EntityManagerFactory emf =
                Persistence.createEntityManagerFactory("walletPU");

        try {
            seed(emf);

            String requestId = UUID.randomUUID().toString();

            boolean first = transfer(
                emf, requestId, "A", "B", new BigDecimal("30.00")
            );

            // Re-sending the exact same requestId: does not transfer again.
            boolean replay = transfer(
                emf, requestId, "A", "B", new BigDecimal("30.00")
            );

            System.out.println("First transfer applied: " + first);
            System.out.println("Replay applied: " + replay);

            printBalances(emf);
        } finally {
            emf.close();
        }
    }

    private static void seed(EntityManagerFactory emf) {
        EntityManager em = emf.createEntityManager();
        try {
            EntityTransaction tx = em.getTransaction();
            try {
                tx.begin();
                em.persist(new WalletAccount(
                    "A", new BigDecimal("100.00")));
                em.persist(new WalletAccount(
                    "B", new BigDecimal("50.00")));
                tx.commit();
            } catch (RuntimeException ex) {
                if (tx.isActive()) tx.rollback();
                throw ex;
            }
        } finally {
            em.close();
        }
    }

    private static boolean transfer(
            EntityManagerFactory emf,
            String requestId,
            String fromId,
            String toId,
            BigDecimal amount) {

        Objects.requireNonNull(requestId, "requestId");
        Objects.requireNonNull(fromId, "fromId");
        Objects.requireNonNull(toId, "toId");

        if (fromId.equals(toId)) {
            throw new IllegalArgumentException(
                "Sender and receiver must differ");
        }

        BigDecimal normalized = WalletAccount.normalize(amount);
        if (normalized.signum() <= 0) {
            throw new IllegalArgumentException(
                "Transfer amount must be positive");
        }

        EntityManager em = emf.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();
            try {
                tx.begin();

                TransferJournal previous =
                    em.find(TransferJournal.class, requestId);

                if (previous != null) {
                    if (!previous.matches(fromId, toId, normalized)) {
                        throw new IllegalArgumentException(
                            "Same requestId with different payload");
                    }

                    tx.commit();
                    return false;
                }

                WalletAccount from =
                    em.find(WalletAccount.class, fromId);
                WalletAccount to =
                    em.find(WalletAccount.class, toId);

                if (from == null || to == null) {
                    throw new IllegalArgumentException(
                        "Unknown wallet");
                }

                // Both objects are managed in the same transaction.
                from.debit(normalized);
                to.credit(normalized);

                // Record requestId in the same transaction as both balances.
                em.persist(new TransferJournal(
                    requestId, fromId, toId, normalized));

                // Manual flush() is not required:
                // commit will synchronize pending changes.
                tx.commit();
                return true;

            } catch (RuntimeException ex) {
                if (tx.isActive()) tx.rollback();
                throw ex;
            }
        } finally {
            em.close();
        }
    }

    private static void printBalances(EntityManagerFactory emf) {
        EntityManager em = emf.createEntityManager();
        try {
            WalletAccount a = em.find(WalletAccount.class, "A");
            WalletAccount b = em.find(WalletAccount.class, "B");

            System.out.println("Wallet A: " + a.getBalance());
            System.out.println("Wallet B: " + b.getBalance());
        } finally {
            em.close();
        }
    }
}
```

Run from the project directory:

```bash
mvn compile exec:java
```

Expected main output on a successful run:

```text
First transfer applied: true
Replay applied: false
Wallet A: 70.00
Wallet B: 80.00
```

Provider logs may appear additionally. The `requestId` is randomly generated on each run. The example is designed for **a single internal DB transaction** and does not replace a production ledger system.

### What Is Correct Thanks to the Boundary

1. Both wallets and the journal are updated in **one transaction**.
2. If `from.debit` throws an insufficient-funds error, no commit happens and wallet B receives no money.
3. If inserting the journal hits a duplicate PK or updating the wallet version conflicts at flush/commit, the transaction rolls back and no partial update can remain.
4. If the same requestId is sent again after the first one committed, the code recognizes it as a replay and does not debit/credit again.
5. If the same requestId is sent with a different payload, the code rejects it instead of assuming it is the same transaction.

**Concurrency limitation:** two requests with the same requestId running concurrently can both read `previous == null` before either transaction commits. The primary key constraint prevents a final duplicate result, but one request may receive an exception due to a uniqueness violation or optimistic lock. To provide a friendly idempotent API, one must **roll back the failed transaction and re-read the result in a new transaction** (or use a DB-appropriate insert/claim idempotency key mechanism). Do not catch the error and continue using a broken transaction.

## 7. Transactions Protect Atomicity, but Balances Still Need Concurrency Control

Suppose two different requests both try to transfer 80.00 from wallet A (balance 100.00):

```text
T1 reads A = 100
T2 reads A = 100

T1 checks >= 80 -> true
T2 checks >= 80 -> true

T1 intends A = 20
T2 intends A = 20
```

If neither transaction has a mechanism against lost updates, an invalid state can occur: both receiving wallets get credited while the source wallet is only debited once, or one transaction overwrites the other's result. **Each individual atomic transaction does not automatically guarantee correctness when running concurrently.**

The `WalletAccount` example uses `@Version`:

```java
@Version
private Long version;
```

A provider may use conceptual SQL like:

```sql
UPDATE wallet_account
SET balance = ?, version = ?
WHERE id = ? AND version = ?;
```

If transaction T1 already updated A from version 0 to 1, T2 cannot write from the version 0 snapshot as if nobody else just modified it. It will encounter an optimistic locking error at a provider-appropriate time (flush or commit).

**Correct handling:** roll back all of T2, and if business rules allow a retry, open a new transaction, read the new balance/version, and **re-check the sufficient-funds condition** before trying again. Do not just repeat the `UPDATE` on the stale snapshot.

```mermaid
sequenceDiagram
    participant T1 as Transaction 1
    participant DB as Database
    participant T2 as Transaction 2
    T1->>DB: Read A (balance=100, version=0)
    T2->>DB: Read A (balance=100, version=0)
    T1->>DB: UPDATE A ... WHERE version=0
    DB-->>T1: 1 row updated
    T1->>DB: COMMIT (A version=1)
    T2->>DB: UPDATE A ... WHERE version=0
    DB-->>T2: No row left with version=0
    T2-->>T2: Optimistic lock conflict, ROLLBACK
```

The diagram illustrates the version-checking logic; actual execution timing and lock waits depend on the database/provider. In the two-wallet transfer example, the code may also update the receiving wallet and the journal; on an optimistic lock error, **the entire transaction** must roll back, including other changes already flushed in that transaction.

## 8. Optimistic Locking, Pessimistic Locking, and Conditional Updates

Three common approaches to handling concurrency:

### 8.1. Optimistic Locking with @Version

Used when conflicts are relatively rare, transactions are short, and failures/retries can be handled.

```java
@Entity
public class InventoryItem {
    @Id
    private Long id;

    @Version
    private Long version;

    @Column(nullable = false)
    private long availableQuantity;

    // ...
}
```

When a transaction updates `availableQuantity` on a managed entity, the provider checks the version. The in-stock condition must be evaluated on the appropriate state and **re-checked during a retry**.

### 8.2. Pessimistic Locking for Rows Needing Protection

```java
WalletAccount account = em.find(
    WalletAccount.class, walletId,
    LockModeType.PESSIMISTIC_WRITE
);
```

Pessimistic write locking requires the database to support the corresponding row-locking mechanism. Depending on the DB and isolation, it can make other transactions wait or fail due to timeout/deadlock. This option is useful when contention is frequent, though it increases lock contention.

For a transfer between two wallets, if locking both A and B, use a **consistent lock ordering** (e.g., by ID) to reduce deadlock risk:

```java
String firstId = fromId.compareTo(toId) < 0 ? fromId : toId;
String secondId = fromId.compareTo(toId) < 0 ? toId : fromId;

// Conceptual example: lock firstId first, then secondId.
WalletAccount first = em.find(
    WalletAccount.class, firstId, LockModeType.PESSIMISTIC_WRITE);
WalletAccount second = em.find(
    WalletAccount.class, secondId, LockModeType.PESSIMISTIC_WRITE);
```

A stable ordering **reduces** rather than completely eliminates deadlocks, because transactions may hold other locks, indexes, or related FKs. Code still needs a deadlock/timeout handling policy and safe retries.

### 8.3. Direct Conditional UPDATE

For inventory hot paths, SQL can express the "deduct only if sufficient" rule atomically on a single row:

```sql
UPDATE inventory
SET available_quantity = available_quantity - :requested
WHERE id = :item_id
  AND available_quantity >= :requested;
```

Check the **number of updated rows**: 1 means the condition was satisfied at the statement's execution point, 0 means no matching row was found or quantity was insufficient. Inside a transaction, this operation can coordinate with other changes.

Notes when using **bulk JPQL/native SQL** from JPA:

- It can bypass normal dirty checking and version handling of managed entities.
- The persistence context that already loaded entities can become stale.
- If `@Version` is still needed, explicit version conditions/increments must be designed, or the managed update path should be used.
- Do not mix bulk SQL with unflushed managed changes without proper `flush`/`clear`/refresh rules.

No single locking strategy is always best; choose based on contention level, data distribution, DB isolation, retry cost, and latency requirements.

## 9. How Do Isolation Levels Affect Correctness?

A transaction can read and write multiple rows. Protecting against lost updates with a version on a single row alone does not necessarily protect all **multi-row invariants**.

Conceptual table:

| Isolation Level | General Meaning | What to Watch Out For |
|---|---|---|
| `READ_UNCOMMITTED` | Allows very low isolation per SQL specification | Dirty reads in some DBs; many real DBs behave differently |
| `READ_COMMITTED` | Avoids reading uncommitted data | Non-repeatable reads, phantoms, and check-then-act races |
| `REPEATABLE_READ` | Maintains certain repeatable read guarantees per DB | Phantom/write skew behavior varies by DB |
| `SERIALIZABLE` | Aims for results equivalent to serial execution of transactions | Can produce serialization failures requiring retries |

These are general descriptions; **isolation implementations differ across PostgreSQL, MySQL/InnoDB, SQL Server, Oracle...**. Do not infer exact behavior solely from the isolation level name. JPA itself does not define a standard API to adjust all isolation levels; this is usually configured via DataSource, transaction manager, or DB/JDBC.

### Write Skew Example

An on-call schedule requires **at least one doctor on duty**. Two transactions both read the data and see both doctors A and B on duty:

```text
T1 sees A=true, B=true -> lets A go off duty -> A=false
T2 sees A=true, B=true -> lets B go off duty -> B=false
```

The two transactions update **two different rows**, so `@Version` on each row does not necessarily detect a conflict. After commit, nobody may be on duty, violating the "at least one" invariant.

Solutions may include `SERIALIZABLE` with retries when the DB reports conflicts, a shared summary/lock row, constraints, or a data design that lets the DB enforce the invariant. **Do not blindly raise isolation** without identifying the anomaly to prevent and the DB's limitations.

### Phantoms in Count Checks

If business rules limit a user to at most 3 bookings:

```java
long count = ...; // COUNT bookings of user
if (count < 3) {
    // Create new booking.
}
```

Two transactions can both count 2 and both insert, ending up with 4 bookings. Simply having a transaction around count + insert **is not necessarily enough** if isolation allows phantoms; appropriate unique/constraints, locking a representative entity, serializable isolation, or a conditional slot-allocation mechanism are needed.

## 10. Database Constraints Are the Last Line of Defense

Java validation and transactions must work alongside **DB constraints**:

| Invariant | Common Protection Mechanism |
|---|---|
| One `requestId` has only one transaction | Primary key / unique constraint |
| Source and destination wallets must exist | Foreign key (if the model stores relations) or service rules with appropriate constraints |
| Non-negative balance | `CHECK(balance >= 0)` if supported by DB and data is valid |
| Unique order code per tenant | Unique constraint `(tenant_id, order_code)` |
| Valid child–parent relationship | Foreign key and nullability |
| Entity updates do not lose concurrent changes | `@Version` or locking/conditional statements |
| Multi-row aggregate limits | Appropriate DB/transaction/lock mechanism, not just single-row constraints |

Example enhanced schema for wallets in a DB supporting CHECK:

```sql
CREATE TABLE wallet_account (
    id VARCHAR(64) PRIMARY KEY,
    balance DECIMAL(19, 2) NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT ck_wallet_nonnegative CHECK (balance >= 0)
);
```

`@Column(nullable=false)` and `@Table(uniqueConstraints=...)` express metadata, but in production enforce schemas through **migrations** rather than relying on the provider to auto-generate constraints at runtime.

Constraints may raise errors **at flush/commit**, not necessarily at the setter or `persist` line. When the DB rejects a statement inside a transaction, do not try to "fix the error" and continue committing with the same persistence context without understanding the transaction state; usually roll back and start a new unit of work.

## 11. Spring @Transactional Boundaries

In Spring Data JPA, the common approach is placing `@Transactional` on **service/use-case methods**:

```java
@Service
public class TransferService {

    private final WalletRepository wallets;
    private final TransferJournalRepository journals;

    public TransferService(
            WalletRepository wallets,
            TransferJournalRepository journals) {
        this.wallets = wallets;
        this.journals = journals;
    }

    @Transactional
    public void transfer(
            String requestId,
            String fromId,
            String toId,
            BigDecimal amount) {

        // Check request idempotency per business policy.
        // The example below only illustrates transaction scope;
        // it must be combined with unique constraints and replay handling.

        WalletAccount from = wallets.findById(fromId)
            .orElseThrow(() -> new IllegalArgumentException("From missing"));

        WalletAccount to = wallets.findById(toId)
            .orElseThrow(() -> new IllegalArgumentException("To missing"));

        from.debit(amount);
        to.credit(amount);

        // Save journal in the same transaction via the appropriate repository.
        journals.save(
            new TransferJournal(requestId, fromId, toId, amount));

        // Entities from/to are managed; no need to call save on each wallet
        // just to trigger dirty checking.
    }
}
```

This snippet is for Spring and requires the imports for `@Service`, `@Transactional`, `BigDecimal`, and the corresponding repositories. The Java SE example in section 6 demonstrates full replay checking; this Spring snippet only emphasizes **service boundaries** and is not sufficient for production API idempotency.

**Why not put separate transactions on `WalletRepository.debit` and `WalletRepository.credit`?** Because if the two calls commit independently, a transfer is no longer atomic. Placing the transaction at the service layer allows repository calls to participate in the same transaction under Spring's default configuration when propagation is appropriate.

### @Transactional Works via Proxy/Interceptor

In common Spring proxy-based AOP:

- Only external calls through the Spring proxy to a method configured as transactional have the interceptor applied.
- **Self-invocation** (a method in the class calling another `@Transactional` method via `this`) can **bypass the proxy**, causing the annotation on the internally called method not to open a transaction as expected.
- An object created manually with `new TransferService(...)` does not receive Spring transaction management.
- Traditional transaction contexts are bound to the executing thread; async/new-thread calls do not automatically share the current transaction.
- The annotated method is part of the convention; actual effectiveness depends on how proxying/weaving and the transaction manager are configured.

Common pitfall example:

```java
@Service
public class CheckoutService {

    public void checkout() {
        reserveInventory(); // Internal call via this.
    }

    @Transactional
    public void reserveInventory() {
        // Does not automatically get a transaction just from the annotation
        // when the method is called internally via self-invocation.
    }
}
```

The clear direction is to put `@Transactional` on the **entry method called through the Spring bean proxy**, or move the transactional business logic into a dedicated, properly injected bean.

## 12. Rollback in Spring: How Exceptions Affect Outcomes

Under Spring's common default declarative transaction configuration, a `@Transactional` method rolls back when a **`RuntimeException` or `Error`** escapes, while **checked exceptions** do not automatically trigger rollback unless configured otherwise.

Example:

```java
@Transactional
public void createOrder() throws IOException {
    orderRepository.save(new Order(...));
    throw new IOException("External document unavailable");
}
```

If a checked `IOException` escapes, by default the transaction may still **commit** DB changes (depending on the active rollback rules) even though the method exited with an exception. If business rules require rollback on a checked exception, you can configure:

```java
@Transactional(rollbackFor = IOException.class)
public void createOrder() throws IOException {
    // ...
}
```

Check your actual Spring configuration and organizational rollback rules; do not treat the example above as an invariant description across all versions/platforms.

### Catching Exceptions Inside a Transaction Can Cause It to Commit

```java
@Transactional
public void incorrectTransfer() {
    from.debit(amount);

    try {
        riskyOperation();
    } catch (RuntimeException ex) {
        log.warn("Ignored", ex);
    }

    // Method exits normally -> interceptor may attempt to commit.
}
```

If an error means the business operation must fail, you need to **rethrow the exception** or mark rollback-only using the appropriate transaction manager API. However, if a JPA/DB exception has already occurred, the transaction may already be marked rollback-only; **you cannot "just catch to rescue the transaction"**.

In Spring systems, you may encounter `UnexpectedRollbackException` when an inner operation has marked rollback-only yet the outer method still attempts to commit.

### Do Not Hide Errors During Rollback

If using `EntityTransaction` manually, roll back appropriately in catch/finally and preserve the original exception or record any exception thrown during rollback. Never return "success" when commit has not been confirmed.

## 13. Propagation: REQUIRED, REQUIRES_NEW, and Unexpected Boundaries

Spring supports multiple **transaction propagation** levels. Two types that easily impact business correctness:

### REQUIRED — Join the Existing Transaction

`@Transactional` defaults to `Propagation.REQUIRED`: if a compatible transaction already exists, the method joins it; otherwise, it creates a new one.

```java
@Transactional
public void placeOrder(Command cmd) {
    inventoryService.reserve(cmd); // REQUIRED: joins the current transaction.
    orderService.create(cmd);       // REQUIRED: joins the current transaction.
}
```

Calls executed through appropriate proxies/transaction managers can share the same transaction; if one step fails and causes a rollback, other DB changes in the transaction are also rolled back.

### REQUIRES_NEW — Separate Transaction

`Propagation.REQUIRES_NEW` requests a new transaction, suspending the active transaction within the capabilities of the transaction manager:

```java
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void recordAuditIndependently(AuditEvent event) {
    auditRepository.save(event);
}
```

This can be useful when an audit **must be saved even if the outer operation rolls back**, but it **breaks atomicity with the outer transaction**. If the inner transaction commits and then the outer one rolls back, the audit remains; whether that is desired semantics or a design bug depends on the business logic.

Do not use `REQUIRES_NEW` to "fix" a transaction marked rollback-only when all changes actually need to commit/rollback together. It can also require an additional connection and cause deadlocks or connection pool pressure if overused.

### readOnly Is Not an Invariant Protection Mechanism

`@Transactional(readOnly = true)` is usually a hint to the transaction/provider that may optimize flushing or configure the connection depending on Spring/DB. It **is not an authorization barrier** and does not guarantee all DML statements are forbidden in every environment.

### Isolation and Timeout

`@Transactional(isolation = Isolation.SERIALIZABLE, timeout = 5)` expresses intent at the Spring layer; actual effect depends on the DataSource, transaction manager, and DB. For an already joined transaction (REQUIRED), isolation/timeout attributes on an inner call do not necessarily start a new transaction or alter the established isolation.

**No annotation replaces understanding how the DB actually handles locks, isolation, and commits.**

## 14. Do Not Keep DB Transactions Open While Waiting on External Systems

Example of a checkout flow:

1. Record the internal order.
2. Call the HTTP payment gateway.
3. Send a confirmation email.

If both the HTTP call and email are placed inside one long DB transaction:

- DB connections/row locks can be held during slow network calls.
- HTTP/email will not automatically roll back if the DB transaction rolls back.
- If the email is sent but the DB commit fails, the user receives a notification for a nonexistent order.
- If the DB commits but the program crashes before sending the email, the notification can be lost.

A DB transaction **does not distribute atomicity** to an HTTP API or message broker merely by placing calls inside `@Transactional`.

### Transactional Outbox: Save Data and Events in the Same Transaction

Instead of sending a message directly mid-transaction, write an **outbox record** in the same database as the order:

```text
BEGIN DB TRANSACTION
  INSERT order
  UPDATE inventory
  INSERT outbox_event(status='PENDING', payload=...)
COMMIT

After commit:
  Outbox publisher reads PENDING
  Sends message
  Marks as sent / retries on error
```

Advantage: when the transaction rolls back, neither the order nor the outbox event exists; on commit, the pending event **is durably stored** alongside the order. However, the publisher may send duplicates if it crashes after sending but before marking as sent. Therefore, consumers must be **idempotent** or have appropriate deduplication.

```mermaid
flowchart LR
    S["OrderService"] -->|"same DB transaction"| O["Orders"]
    S -->|"same DB transaction"| B["Outbox"]
    B -->|"after commit, retry"| P["Publisher"]
    P --> Q["Message broker"]
    Q --> C["Idempotent consumer"]
```

**Outbox is not an ACID transaction across two systems.** It turns the risk of losing events into retryable event publishing, with clear consistency boundaries.

### Saga for Multi-Service Workflows

When payment, inventory, and shipping are separate services/DBs, a use case may require multiple **local transactions** and **compensation** steps if a later step fails. That is the Saga/workflow approach, not a single JPA transaction.

For example: reserve inventory → confirm payment → create shipment; if payment fails, perform a business operation to release inventory. Compensation behavior does not necessarily undo every side effect perfectly; states and deadlines must be defined per business logic.

## 15. Idempotency and Commit Outcome Uncertainty

An API may have committed to the DB, yet the response is lost due to a network error. The client does not know whether the previous call succeeded and retries.

```text
Client sends requestId=X
      |
      v
Server commits successfully
      |
      v
Network drops before response
      |
      v
Client retries requestId=X
```

If each retry creates a new transaction, the user could be charged twice. An **idempotency key** solves this by identifying a business request and recording the processed result inside the appropriate transaction.

Basic design:

1. Client generates a stable `requestId` for the same intent.
2. Server validates the requestId along with the corresponding payload/actor/scope.
3. When executing the operation, write a record with a unique constraint on requestId **within the same transaction**.
4. Replay requests read back the previous result; duplicate requestId with a different payload is rejected.
5. If there is a race on the same requestId, the constraint decides a single winner; the failed request rolls back and re-reads in a new transaction.
6. Design retention periods for idempotency records, retry policies, and security against key reuse across tenants.

Observing "no record found" in one transaction **is not proof** that another transaction is not currently processing the same request. Therefore, `SELECT then INSERT` needs a unique constraint or an atomic claim mechanism.

### Retry Only When You Understand the Cause

You can retry after an optimistic locking conflict, deadlock, or serialization failure, **but** only when business rules allow it and the retry runs in a **new transaction** re-reading fresh state. Do not retry infinitely or resend external side effects without idempotency.

When commit outcome is uncertain (e.g., connection lost during commit), avoid asserting the transaction definitely rolled back. Query status by `requestId` or use a reconciliation mechanism to determine the outcome before deciding to create a new transaction.

## 16. Operation Order and Flush Timing

JPA can defer INSERT/UPDATE/DELETE statements until flush time. Thus:

```java
tx.begin();

em.persist(new TransferJournal(...));
from.debit(amount);
to.credit(amount);

// SQL is not necessarily sent in the Java order above.
tx.commit();
```

The provider can organize SQL ordering based on dependencies, batching, and ID strategies. If the application needs the DB to check constraints before proceeding to a step, it can call `em.flush()` at an appropriate point in the transaction.

```java
em.persist(entity);
em.flush(); // Constraint errors may surface here.
```

**But flush does not complete the business operation.** After flush, deadlocks, optimistic conflicts, commit failures, or rollbacks can still happen. Do not return success or emit external events just because `flush` returned normally.

Some DBs support deferred constraints checked at commit. Even if an explicit flush does not throw an error, commit must still be treated as the final confirmation boundary.

## 17. Common Boundary Design Mistakes

### Mistake 1: Placing @Transactional Too Low

```java
// Incorrect example for the use case:
debitService.debitInOwnTransaction(...);
creditService.creditInOwnTransaction(...);
```

Each step committing independently breaks transfer atomicity. Place the transaction on the service coordinating the business operation.

### Mistake 2: Placing @Transactional Too Broadly

Keeping a transaction open while downloading multi-GB files, calling slow HTTP services, or waiting for user confirmation holds long locks and ties up connections. Shorten the transaction to the data portion requiring atomicity, using multi-stage workflows if needed.

### Mistake 3: Calling em.flush() and Assuming Committed

Flush only synchronizes SQL within the transaction; commit is still required. A success response must follow a successful commit or another guaranteed durable state per contract.

### Mistake 4: Catching Every Exception and Returning Success

Swallowed business or constraint exceptions allow the outer transaction to commit partial state, or cause an error at the end if an inner transaction already marked rollback-only. Have an explicit rollback policy.

### Mistake 5: @Transactional Ineffective Due to Self-Invocation

`this.innerTransactional()` within the same bean does not go through the proxy as expected. Place the boundary on the entry method or structure beans appropriately.

### Mistake 6: Using REQUIRES_NEW and Accidentally Breaking Atomicity

A journal write committing independently of a transfer can persist even if the transfer rolls back. Only use a separate transaction when that semantics is genuinely intended.

### Mistake 7: Thinking READ_COMMITTED Prevents All Races

Two transactions can read the same valid state and then race to insert/update. You need unique constraints, versions, locks, or isolation matching the invariant.

### Mistake 8: Ignoring Updated Row Count

A conditional `UPDATE` affecting 0 rows can mean insufficient stock or a version conflict. Never return "reserved" when no row was actually updated.

### Mistake 9: Retrying on a Stale Snapshot

After an optimistic lock conflict, catching the exception and re-updating old values without reloading can break lost-update protection. Roll back and read fresh state.

### Mistake 10: Confusing DB Rollback with Email/HTTP Rollback

An already sent email cannot be rolled back by JPA. Use outbox, idempotency, or Saga/compensation depending on the system.

### Mistake 11: Ignoring Database Constraints

`if (!exists) insert` is unsafe under concurrency if the DB lacks a unique constraint. Validation and database protection must coexist.

### Mistake 12: Assuming Transactions Automatically Propagate to Other Threads

`CompletableFuture`, `@Async`, or tasks running in another thread do not use the same transaction context by default. Design separate transaction boundaries for each task.

### Mistake 13: Bulk Update Followed by Reading Stale Managed Entities

JPQL bulk DML bypasses synchronization of individual managed instances. After a bulk operation, loaded objects can be stale; apply appropriate flush/clear/refresh and version controls.

### Mistake 14: Using a Detached Entity to Determine Current State

A detached object can hold a stale snapshot. When business invariants depend on the latest data, load managed state inside a transaction or use locks/conditional operations.

## 18. Process for Designing Transactions for a Use Case

When designing an operation such as "place order", "reserve stock", "transfer money", or "register slot", go through these questions:

| Question | Decision to Clarify |
|---|---|
| When does the use case succeed? | Define commit and accepted side effects |
| Which rows must change together? | Place in one atomic transaction if on the same resource |
| Which invariants must always hold? | Validation, CHECK, UNIQUE, FK, version/locking |
| Can concurrent requests touch the same data? | Choose a concurrent update mechanism |
| Must data be read to decide writes? | Consider isolation, locking, and check-then-act races |
| Are external services or brokers involved? | Outbox/Saga instead of assuming DB transaction covers them |
| Can requests be retried/repeated? | Idempotency key, unique constraint, and retries |
| Which steps can be very slow? | Put outside the transaction or split workflow |
| How should flush/commit failures be handled? | Rollback, response, controlled retries |
| Do multiple users/tenants share data? | Authorization, tenant scope, never trust client-sent IDs |
| Is bulk SQL mixed with JPA entities? | Flush/clear/refresh mechanism to avoid stale state |
| What must be observable on production errors? | RequestId/correlation ID, commit outcome logs, metrics, and audit |

A good design tries to keep the **transaction short yet broad enough to cover** all DB steps that must be atomic. "Short" does not mean slicing one business operation into fragmented commits. "Broad enough" does not mean wrapping HTTP, emails, and long tasks into one DB transaction.

## 19. Observing and Diagnosing Transactions

When a business operation is wrong or slow, looking at SQL count alone is insufficient. Combine:

- **Correlation ID/requestId:** link logs of the same request across service, repository, and outbox.
- **Transaction outcome:** distinguish start, flush, successful commit, rollback, exception, and indeterminate outcome.
- **Lock wait/deadlock:** inspect DB stats, deadlock reports, and lock ordering.
- **Optimistic conflicts:** count `OptimisticLockException` or framework-translated equivalents.
- **Constraint violations:** know which UNIQUE/FK/CHECK caused rollback.
- **Transaction duration:** p95/p99 latency and number of held connections.
- **Retries:** retry count, causes, and success rate.
- **Correctness:** reconcile total balances/inventory, detect duplicate requestIds or incomplete operations.

When enabling SQL bind logging, avoid exposing personal data, tokens, passwords, or payment info. With real money, correctness and audit trails matter more than optimizing a single query.

## 20. Hands-on Exercises

### Exercise 1 — Full Rollback of a Transfer

Use the Java SE example. Inside the transaction transferring 30.00 from A to B, intentionally throw a `RuntimeException` right after `from.debit` and before `to.credit`. After rollback, use a new `EntityManager` to verify both wallet balances remain unchanged.

### Exercise 2 — Distinguish Flush and Commit

In a transaction, change a balance, call `em.flush()`, and then explicitly call `tx.rollback()`. Read back in a new transaction to prove flush does not equal commit. Explain why you must not send a confirmation email after flush.

### Exercise 3 — Retrying the Same requestId

Send a successful transfer, then call again with the same requestId and payload. Observe `transfer` returning `false` on replay with unchanged balances. Then resend the same requestId with a different amount; explain why it is rejected.

### Exercise 4 — Two Concurrent Debit Requests

Open two `EntityManager` instances and two transactions reading the same wallet A balance, then try executing two large transfers. Observe `@Version` behavior and the rolled-back transaction. Write a retry policy by reading fresh state in a new transaction.

### Exercise 5 — Testing an Inventory Race

Create a product with `availableQuantity = 1`. Two transactions both read and try to place an order. Compare checking only in Java against version/lock mechanisms or conditional updates affecting exactly one row.

### Exercise 6 — Transaction Boundaries in Spring

Write `CheckoutService.placeOrder` using `@Transactional` calling two repositories to reserve stock and save the order. Try throwing an unchecked exception between the two steps and verify both roll back. Then try a `REQUIRES_NEW` helper and analyze why the semantics change.

### Exercise 7 — Checked Exceptions and Rollback Rules

Write a `@Transactional` method that saves data and throws a checked exception. Observe the rollback policy of your current Spring configuration. Add `rollbackFor` or equivalent rule and compare results.

### Exercise 8 — Designing a Transactional Outbox

When creating an order succeeds, save an `OutboxEvent` in the same transaction. Simulate the publisher crashing after commit but before sending; prove the event remains pending. Simulate crashing after sending but before marking sent, then describe how the consumer prevents duplicate messages.

### Exercise 9 — Write Skew

Design the "at least one staff member on duty" rule with two rows. Simulate two transactions turning off two different people's duty status, explain why row-level `@Version` is insufficient, and propose appropriate transactions/locks/constraints.

### Exercise 10 — Measuring Transaction Duration

Create two service versions: one making a simulated slow HTTP call **inside** the transaction and one organizing the workflow so waiting occurs outside the transaction. Compare lock waits, connection usage, timeouts, and consistency risks.

## 21. Self-Check Questions

1. **Should transaction boundaries follow one SQL statement or one business operation?** Usually the unit of business change that must commit/rollback together.
2. **Does an atomic transaction automatically prevent lost updates?** No. Concurrency mechanisms such as `@Version`, locks, isolation, or conditional updates are needed.
3. **How does `em.flush()` differ from `commit`?** Flush synchronizes SQL within the transaction; commit finishes the transaction successfully.
4. **If debiting A already committed and crediting B has not run, can rolling back a new transaction undo debiting A?** No. That is a boundary-splitting bug.
5. **Why are CHECK/UNIQUE constraints still needed when Java already validates?** Because data can be written concurrently or from sources outside JPA.
6. **Does `@Transactional` on a method called via `this` always open a new transaction?** No; in common proxy-based setups, self-invocation risks bypassing the interceptor.
7. **Can `REQUIRES_NEW` break use-case atomicity?** Yes, because the inner transaction can commit independently of the outer one.
8. **Should you call a payment API inside a long DB transaction?** Usually no; a DB transaction does not automatically roll back HTTP side effects.
9. **What does an outbox solve?** Stores DB changes and message-publishing intent in the same DB transaction; the publisher can retry after commit.
10. **Does an outbox guarantee consumers never see duplicate messages?** No; idempotency/deduplication at the consumer is still required.
11. **After an optimistic conflict, should you retry on the old entity without reloading?** No; roll back, read fresh state, and re-check business rules.
12. **Why can checking `count < limit` and then inserting fail?** Because concurrent transactions can read the same snapshot and both insert without suitable isolation/constraints.
13. **Why must you wait for commit before returning "transfer succeeded"?** Because flush, constraints, and commit can still fail.
14. **If a response is lost after commit, how do you avoid duplicate transfers?** Attach a requestId/idempotency key, persist a constraint in the same transaction, and query the outcome on retry.
15. **Do Spring transactions automatically propagate to `@Async`/other threads?** Not by default; each task needs its own boundary.
16. **When is a single short transaction still not enough?** When requirements span multiple resources, external systems, or multi-row invariants requiring special locking/isolation.

**Remember:** The correctness of a business operation does not come merely from having `@Transactional` or `EntityTransaction`. You must set **a boundary broad enough to cover all DB changes that must be atomic**, identify **data invariants**, control **update contention and isolation**, treat **commit** as the confirmation boundary, and design **idempotency/outbox or compensating workflows** for actions extending beyond a single DB transaction. JPA manages entities and dirty checking; transactions, DB constraints, and use-case design together determine whether the business outcome is truly correct.
