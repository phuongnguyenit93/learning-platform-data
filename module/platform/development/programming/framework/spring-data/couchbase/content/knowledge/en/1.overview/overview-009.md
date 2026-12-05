# Scope of Knowledge, Prerequisites, and Learning Order for Spring Data Couchbase

## 1. What Does This Lesson Help You Orient Around?

**Spring Data Couchbase** is part of the Spring Data ecosystem, helping Java/Spring applications access Couchbase through **document mapping**, **Repositories**, **`CouchbaseTemplate`**, and **SQL++** queries. To use it effectively, learners need more than calling `save()` or `findById()`—they also must understand **buckets, scopes, collections, document IDs, indexes, TTL, CAS, transactions, reactive APIs, consistency, and operations**.

This lesson belongs to the **Overview** chapter and answers three orienting questions:

1. **What scope should you learn?** Which capabilities and limits of Spring Data Couchbase fall within this module's goals?
2. **What should you know before starting?** Which Java, Spring, JSON, NoSQL, networking, and runtime foundations are prerequisites?
3. **In what order should you learn?** Why learn document keys before Repositories, indexes before SQL++ tuning, and consistency before handling transactions?

The intended outcome is a **verifiable learning roadmap**. You can use it to self-assess readiness, pick the next lesson, and judge whether you are ready to implement a production-grade Couchbase data access layer.

> **Guiding principle:** Learn around *data paths and business requirements*, not merely API names. The more convenient an API looks, the more important it is to understand what still happens inside Couchbase Server.

## 2. End-of-Module Competency Goals

After completing the learning path, learners should be able to do the following in a Spring Boot project:

| Competency | Verifiable Evidence |
| --- | --- |
| **Document modeling** | Explain why an order embeds line items, whereas order history is stored across separate documents |
| **Data addressing** | Pick appropriate bucket/scope/collection and design stable document IDs |
| **Java ↔ JSON mapping** | Use `@Document`, `@Id`, `@Field`, and verify stored JSON matches expectations |
| **Repository CRUD** | Create, read, update, and delete documents by key with clear error handling |
| **SQL++ querying** | Write parameterized filter/sort queries and design matching secondary indexes |
| **Using Template/SDK** | Articulate when `CouchbaseTemplate` or the Couchbase Java SDK should replace or supplement Repository |
| **Protecting concurrent updates** | Explain CAS/`@Version`, reproduce and handle optimistic-locking conflicts |
| **Managing data lifecycles** | Apply TTL to sessions without accidentally expiring long-lived business data |
| **Consistency and transactions** | Distinguish KV reads, SQL++ index freshness, durability, and multi-document transactions |
| **Sync vs. reactive selection** | Keep WebFlux pipelines non-blocking when needed without overusing reactive everywhere |
| **Safe operations** | Configure authentication, authorization, timeouts, latency observability, retries, and integration tests |

**Meeting these goals** means more than getting a CRUD demo running. You must explain **why** you chose a particular API or index and anticipate what breaks under higher load or concurrent writes to the same document.

## 3. Learning Scope: From Data Modeling to Operations

The curriculum can be grouped into six interdependent knowledge areas.

~~~mermaid
flowchart TD
    A["Foundations: Java, Spring, JSON, Couchbase"] --> B["Document model: bucket/scope/collection/ID"]
    B --> C["Mapping & CRUD: Repository/Template"]
    C --> D["SQL++ + secondary indexes"]
    C --> E["CAS + TTL + transactions"]
    D --> F["Consistency + performance measurement"]
    E --> F
    F --> G["Reactive, testing, and operations"]
~~~

### 3.1. Area A — Couchbase and JSON Documents

Understand:

- Couchbase stores and accesses documents by **document ID** inside a **collection** under a **scope** and **bucket**.
- **Document ID is metadata**, not necessarily an `id` field inside the JSON body.
- JSON supports nested objects and arrays; modeling requires choosing between **embedding** and **referencing by ID**.
- Documents have distinct lifecycles: create, replace, delete, or expire via expiry.
- Key-based lookup differs fundamentally from field-based querying and full-text search.

This area is mandatory before Repositories; otherwise, you might call `findById` yet still pick unstable IDs, target the wrong collection, or build an unbounded giant document.

### 3.2. Area B — Spring Data Couchbase Mapping and APIs

Core topics:

- Spring Boot configuration, connections, buckets, scopes/collections, and required beans.
- `@Document`, `@Id`, `@Field`, `@Version`; custom conversions and schema evolution as needed.
- `CouchbaseRepository` for entity CRUD and query methods.
- `CouchbaseTemplate` for flexible programmatic operations and queries.
- Couchbase Java SDK for KV/SQL++/Search and lower-level options.
- Translating database exceptions into clean business/HTTP errors.

**Key limitation to remember:** Spring Data Couchbase performs object–document mapping; **it has no JPA-style persistence context or dirty checking**. Mutating a loaded Java object does not write back to Couchbase unless you invoke an explicit save/update operation.

### 3.3. Area C — Queries and Indexes

Learners must distinguish:

| Access Path | Question Answered | Precondition |
| --- | --- | --- |
| **KV** | "Read the document with this ID" | Exact key and collection known |
| **SQL++** | "Filter/sort/aggregate documents by JSON fields" | Matching query and secondary index |
| **Search/FTS** | "Approximate text search, relevance ranking" | Matching Search index and analyzer |

The module centers on **KV and SQL++ through Spring Data**, including secondary index design, inspecting `EXPLAIN`, pagination, and query consistency. Search/FTS is covered as a related capability so you recognize when **SQL++ is not the right tool for natural-language search**; you do not need to build a full search engine during foundational stages.

### 3.4. Area D — Data Correctness

- **CAS/optimistic locking:** prevent one request from overwriting newer changes on the same document.
- **TTL/expiry:** manage session/token/cache lifetimes without confusing them with arbitrary JSON fields.
- **Durability:** request appropriate write persistence guarantees.
- **Transactions:** support multi-document workflows that must succeed or fail together per your API/version stack.
- **Consistency:** distinguish key-based KV reads from queries against recently updated indexes.

This area matters just as much as CRUD; without it, an app may look fine for a single tester yet corrupt data when two users act concurrently.

### 3.5. Area E — Choosing Synchronous vs. Reactive

- Synchronous APIs: `CouchbaseRepository`, `CouchbaseTemplate`, sync SDK.
- Reactive APIs: `ReactiveCouchbaseRepository`, `ReactiveCouchbaseTemplate`, reactive/async SDK.
- `Mono`, `Flux`, `map`, `flatMap`, `zip`, backpressure, and concurrency bounds.
- Never call `block()` inside a non-blocking pipeline or fake reactive with `Mono.just(blockingCall())`.

**Reactive does not make missing indexes disappear.** Its primary purpose is coordinating I/O and thread resources under concurrent load.

### 3.6. Area F — Testing and Operations

- Test real mapping, not just mocked Repositories.
- Test generated SQL++ and indexes against representative data.
- Test CAS conflicts, expiry, timeouts, connection failures, and query consistency differences.
- Monitor p95/p99 latency, errors, retries, hot keys, document sizes, and Couchbase Data/Query/Index Service resources.
- Protect credentials, enforce application/tenant authorization, and keep sensitive data out of logs.

## 4. Related Topics Outside the Initial Core Focus

An effective roadmap also clarifies what **does not need deep study immediately**.

| Topic | Depth Needed in This Module | When to Go Deeper? |
| --- | --- | --- |
| Multi-region cluster administration, complex topology | Know how services, networking, scaling, and failover affect clients | When owning platform/SRE responsibilities |
| Advanced full-text search engineering | Know how to distinguish SQL++ from FTS | When building search products with complex ranking/analyzers |
| Eventing/Analytics/Vector Search | Know these are distinct Couchbase ecosystem features where supported | When a specific use case requires them |
| Cross-region routing, XDCR | Recognize operational/disaster-recovery implications | When deploying multi-region |
| Building a custom repository framework | Not needed | Only if existing abstractions cannot handle recurring requirements |
| Very low-level JVM tuning | Just monitor GC, heap, threads, and pools | When profiling pinpoints a JVM bottleneck |
| Distributed transactions across payment providers | Understand idempotency and database transaction limits | When designing multi-service production workflows |

Out-of-scope does **not mean unimportant**. It keeps learning ordered: master common operations and data correctness first, then invest in specialized tracks as needed.

## 5. Java and Spring Prerequisites

### 5.1. Required Java Skills

Learners should be comfortable with:

1. Classes, interfaces, constructors, getters/setters, and access modifiers.
2. Generics such as `Optional<Customer>`, `List<Order>`, and `CouchbaseRepository<Customer, String>`.
3. Annotations and how frameworks inspect annotation metadata.
4. Exceptions, `try/catch`, validation, and error flows.
5. `java.time`, UTC timestamps, immutable objects, and numeric types for money.
6. `Maven` or `Gradle` for dependency and build management.
7. Basic concepts of threads, blocking, timeouts, and race conditions.

You **do not need deep JVM internals** beforehand, but you must understand why two threads modifying the same value can cause a lost update.

### 5.2. Required Spring and Spring Boot Skills

Understand:

- Constructor-based dependency injection.
- `@Component`, `@Service`, `@Repository`, and bean management.
- How Spring Boot binds datasource or client configuration via properties/environment variables.
- Controller/service/repository layering and responsibilities.
- HTTP status codes, request validation, and exception handling.
- Basic testing with JUnit and Spring Boot Test.
- Conceptual differences between Spring MVC and Spring WebFlux.

If you already know Spring Data JPA, you will recognize Repository interfaces and `@Id`, but **do not assume Couchbase has JPA dirty checking or an `EntityManager`**.

### 5.3. Java/Spring Self-Check Checklist

| Question | If You Cannot Answer Yet |
| --- | --- |
| How do you constructor-inject a Repository into a service? | Review Spring DI |
| Why shouldn't you create a new connection/client per HTTP request? | Review bean lifecycles and network resources |
| How does `Optional.empty()` differ from a connection exception? | Review result types and error handling |
| How does `@Transactional` relate to transaction scope? | Review transaction fundamentals without assuming JPA semantics |
| When should you use `long`/decimal instead of `double` for money? | Review numeric representation |
| If two requests both read and then write, what can go wrong? | Review race conditions and optimistic locking |

If you are shaky on 2–3 items, you can still learn in parallel, though it helps to practice small exercises first before writing concurrent mutations.

## 6. Data and Couchbase Prerequisites

Useful foundational concepts:

| Topic | Level Needed |
| --- | --- |
| **JSON** | Understand objects, arrays, strings/numbers/booleans/null; distinguish missing fields from `null` fields |
| **Key–value** | Understand an exact key locating one value, vs. searching by fields |
| **Basic SQL** | `SELECT`, `WHERE`, `ORDER BY`, `LIMIT`, `JOIN`, and parameter binding |
| **Indexes** | Understand indexes speed filtered searches at the cost of write/storage overhead |
| **Transactions** | Conceptual grasp of atomicity, lost updates, retries, and isolation |
| **Networking & security** | Host, port, TLS, timeouts, username/password, least privilege |
| **Document databases** | Understand embed vs. reference and why relational tables aren't copied 1:1 into JSON |

SQL++ has SQL-like syntax tailored for JSON; you do not need full mastery on day one. Simply be ready to query by fields, create indexes, and inspect `EXPLAIN` output in later steps.

**Common distinction confused by beginners:**

~~~text
Document metadata:
  bucket: shop
  scope: crm
  collection: customers
  document ID: customer::c-1001

JSON body:
  {
    "fullName": "Nguyen An",
    "email": "an@example.com",
    "status": "ACTIVE"
  }
~~~

Here `customer::c-1001` is not a JSON field named `id`. `findById("customer::c-1001")` has the key to go via KV; `findByEmail("an@example.com")` searches by field and therefore typically uses SQL++/index.

## 7. Environment Prerequisites Before Running Code

Set up a learning environment **isolated from production**:

- **JDK** matching your chosen Spring Boot and Spring Data Couchbase versions.
- **Maven or Gradle**; an IDE with Java support and log/test viewers.
- **Couchbase Server or compatible Couchbase environment** running Data/Query/Index Services for exercises; Search Service only if practicing full-text search.
- **Bucket, scope, and collections** for exercises, plus an account with least-privilege permissions sufficient for the tasks.
- **Network/TLS connectivity** and credentials provided via environment variables/secrets—never commit real passwords.
- Tooling to run SQL++ queries and inspect query plans, such as the admin UI/Query Workbench or an equivalent API.
- Reproducible sample data that can be wiped safely; keep dev/test data separate from real business data.

### 7.1. Checking Version Compatibility

Never copy dependencies blindly from an old tutorial and assume they work together. Verify the **version matrix**:

~~~text
Java Runtime
   -> Spring Boot
      -> Spring Data Couchbase
         -> Couchbase Java SDK
            -> Couchbase Server
~~~

Use Spring Boot's dependency management/BOM to avoid manual version conflicts. Check corresponding documentation for collection-mapping annotations, transaction integration, reactive support, SSL/TLS, and expiry/CAS options. Many snippets in study materials **illustrate principles**; exact APIs must match your running stack.

### 7.2. Example Spring Boot Configuration

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
}
~~~

~~~yaml
spring:
  couchbase:
    connection-string: couchbase://localhost
    username: YOUR_COUCHBASE_USERNAME
    password: YOUR_COUCHBASE_PASSWORD
  data:
    couchbase:
      bucket-name: shop
~~~

Replace placeholders with an appropriate secret/environment mechanism. Configure scope/collection via the annotations/settings supported by your version; `bucket-name` does not automatically pick every target collection.

**Environment-readiness criterion:** the app starts, authenticates cleanly, performs at least one KV get/insert in a test collection, and executes a simple SQL++ query. Until those checks pass, do not blame Java logic when a Repository query fails.

## 8. Recommended Learning Order: From KV to Operations

The sequence below prioritizes **knowledge dependencies**, not fixed day counts. Spend more or less time per stage depending on your background.

| Stage | Topics | Why Learn Here? | Practical Output |
| --- | --- | --- | --- |
| **0** | Environment, JSON, Couchbase services | Without connectivity, no code can be verified | Working dev cluster + test collection |
| **1** | Bucket, scope, collection, document ID; embed/reference | Must know where documents live and their shape | Customer–order data diagram |
| **2** | Mapping, Repository, KV CRUD | Simplest bridge from Java to JSON | CRUD by ID; read back the document |
| **3** | SQL++, secondary indexes, pagination | Key-based CRUD does not solve list filtering | Order history query + `EXPLAIN` |
| **4** | `CouchbaseTemplate` and SDK | Compare abstractions once KV/query paths are clear | One operation via Repository and one via Template/SDK |
| **5** | CAS, TTL, durability, consistency | Ensure correctness under concurrent/changing data | Lost-update test; session expiry; read-after-write test |
| **6** | Transactions and idempotency | Scale from single documents to multi-document workflows | Order creation + inventory deduction + safe retries |
| **7** | Sync vs. reactive | Meaningful only once I/O composition needs are clear | Simple reactive read/write pipeline |
| **8** | Integration testing and operations | Verify both correctness and real performance | Test suite, metrics, common failure runbook |

### 8.1. Why Not Start with Reactive?

If you cannot yet distinguish KV from SQL++, it is hard to tell whether a `Flux<Order>` runs an index query or a KV lookup. Reactive is an **I/O coordination model**, not a replacement for Couchbase access semantics. Learning synchronous reads/writes first keeps document IDs, indexes, CAS, and errors transparent; afterward, translating those flows to `Mono`/`Flux` is straightforward.

Reasonable exception: if you already maintain a WebFlux service, you can learn both API styles side by side, while still mastering the fundamentals in Stages 1–5.

### 8.2. Why Learn CAS Before Transactions?

CAS handles **single-document write conflicts** and builds intuition for concurrent mutations. Transactions handle invariants spanning **multiple documents**. Without first seeing two requests read stale state and overwrite each other, learners often mistakenly think a sequence of `save` calls is safe merely because it runs in a Spring service.

## 9. Skill Dependency Graph

~~~mermaid
flowchart TD
    J["Java + Spring DI"] --> MAP["Document mapping"]
    JSON["JSON + Couchbase keyspace"] --> MAP
    JSON --> KV["KV by ID"]
    MAP --> REPO["Repository CRUD"]
    KV --> REPO
    SQL["Basic SQL"] --> SQLPP["SQL++ + indexes"]
    REPO --> SQLPP
    REPO --> CAS["CAS / optimistic locking"]
    REPO --> TTL["TTL / expiry"]
    SQLPP --> CONS["Query consistency"]
    CAS --> TX["Transactions and idempotency"]
    CONS --> TX
    REPO --> R["Reactive Repository/Template"]
    R --> OPS["Load testing / observability"]
    TX --> OPS
    TTL --> OPS
~~~

This is a recommended learning order, not a strict technical dependency between every API. For instance, the Couchbase Java SDK can be used from day one, yet studying it **after** grasping KV helps separate data-modeling issues from abstraction issues.

## 10. Practice Milestone 1 — Document Design and CRUD

### 10.1. Sample Problem

Build a small application managing customers and orders:

- `Customer`: ID, name, email, status.
- `Order`: ID, customer ID, status, creation timestamp, list of `OrderLine` items.
- Customer data lives in `shop.crm.customers`; orders live in `shop.sales.orders`.
- ID conventions: `customer::c-001` and `order::o-001`.

Answer before writing code:

1. Why does `Order` store `customerId` instead of embedding all order history inside `Customer`?
2. Why should `Order` store a snapshot of `unitPrice` at purchase time?
3. Which IDs enable direct KV reads without a secondary index?

### 10.2. Minimal Mapping

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class Customer {
    @Id
    private String id;

    @Field
    private String fullName;

    @Field
    private String email;

    @Version
    private Long version;

    public Customer() {}

    // Add constructors, getters/setters in a real project.
}
~~~

This snippet shows only the core annotations. For custom scopes/collections, add mappings supported by your Spring Data version. Spring Data may store type/discriminator metadata in JSON; **inspect the actual stored document** instead of assuming every body matches simplified examples.

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {
}
~~~

Self-check:

- `save(customer)` creates/updates the document in the intended collection.
- `findById("customer::c-001")` reads back the exact ID.
- `deleteById` and `existsById` behave as expected; distinguish not-found from network errors.
- Mutating the Java object after `findById` **does not auto-save** without calling `save`/an update operation.
- `@Version` is used and tested properly under concurrent updates.

**Milestone achieved:** can explain and demonstrate the mapping among key ↔ Java entity ↔ JSON body.

## 11. Practice Milestone 2 — SQL++ and Indexes

Suppose a history view lists a customer's 20 most recent orders. Each order contains:

~~~json
{
  "customerId": "c-001",
  "createdAt": "2026-11-25T03:00:00Z",
  "status": "PAID",
  "totalVnd": 320000
}
~~~

Example metadata document ID: `order::o-001`.

Illustrative SQL++ query:

~~~sql
SELECT META(o).id AS documentId, o.customerId,
       o.createdAt, o.status, o.totalVnd
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

A starter index:

~~~sql
CREATE INDEX ix_orders_customer_date
ON `shop`.`sales`.`orders`(customerId, createdAt DESC);
~~~

Requirements to **truly pass this milestone**:

- Pass `$customerId` as a query parameter; never concatenate user input into SQL++.
- `EXPLAIN` shows an appropriate execution plan with no unnecessary broad scans.
- Do not load all orders into Java to filter/paginate in memory.
- Recognize that indexes add write and storage overhead.
- Distinguish Spring Data derived queries (which may include type metadata) from illustrative SQL++.
- Distinguish ID-based KV reads from field-based queries via Query/Index Services.

**Milestone achieved:** can explain which index serves which query and why `findById` needs no secondary index.

## 12. Practice Milestone 3 — CAS, TTL, and Consistency

### 12.1. Testing Lost Updates

Create an Order in `CREATED` status and read the same document in two concurrent requests:

~~~text
A reads Order, CAS = C1
B reads Order, CAS = C1
A edits status, save succeeds -> CAS = C2
B saves stale object with C1 -> conflict under optimistic locking
~~~

Learners should recognize that **an intentional write failure is a good thing**: CAS prevented overwriting A's change. Then decide how the application handles the conflict:

- Return 409 Conflict so the user refreshes.
- Or re-read, reapply the operation, and run a bounded retry if safe for business logic.

Never retry the same stale object/CAS infinitely. Never repeat emails or payment charges inside retry loops.

### 12.2. Testing Session Expiry

Create a session document with a short TTL in a dedicated session collection. Verify the document expires per policy and distinguish:

~~~json
{ "expiresAt": "2026-11-25T04:00:00Z" }
~~~

from real **expiry metadata**. An application-written `expiresAt` field in the JSON body **does not cause Couchbase to delete the document**. After updating a session, verify whether your API/version preserves or resets expiry.

### 12.3. Testing Read-After-Write

Write a new Order and compare:

1. `findById(orderKey)` — KV by key.
2. `findByCustomerId(customerId)` — SQL++ via index.

Query indexes may not yet reflect the mutation under default consistency. Experiment with appropriate scan consistency (such as `request_plus` or mutation-token consistency if supported) and measure the added wait time. **CAS, TTL, query consistency, and durability answer distinct questions** and do not substitute for one another.

**Milestone achieved:** can describe at least three failure modes across concurrency/lifecycle/data freshness and how to catch them with tests.

## 13. Practice Milestone 4 — Template, SDK, and Reactive

### 13.1. Repository vs. Template

Repositories cleanly declare `findById`, `save`, and derived queries. `CouchbaseTemplate` helps compose flexible programmatic entity operations/queries while keeping Spring Data's mappers/converters. The Couchbase Java SDK fits when you need deep KV APIs, Search, specialized options, or raw JSON.

**Exercise:** Write one function fetching a Customer by key with Repository and an equivalent one with Template. Compare:

- The keyspace each uses.
- How JSON maps into `Customer`.
- Errors or return values when the document is missing.
- Measured latency when both access KV (do not assume either is faster upfront).

### 13.2. Converting a Flow to Reactive

~~~java
import reactor.core.publisher.Mono;
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveCustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {
}

public class CustomerReadService {
    private final ReactiveCustomerRepository repository;

    public CustomerReadService(ReactiveCustomerRepository repository) {
        this.repository = repository;
    }

    public Mono<Customer> find(String id) {
        return repository.findById("customer::" + id);
    }
}
~~~

`Mono<Customer>` represents 0–1 customer asynchronously. In WebFlux, return the Publisher to the handler; avoid `block()` and never call `subscribe()` while ignoring errors. For two independent queries, compose with `Mono.zip`; to chain a subsequent save, use `flatMap`.

**Milestone achieved:** can explain why `Mono.just(syncRepository.findById(id))` **still blocks**, and provide a genuinely reactive alternative when the stack supports it.

## 14. Practice Milestone 5 — Transactions, Idempotency, and Production Failures

Suppose order placement expands to:

~~~text
1. Verify Customer is ACTIVE
2. Check inventory
3. Deduct inventory in Inventory document
4. Create Order document
5. Call external payment provider
~~~

You cannot assume a series of `repository.save(...)` calls automatically provides **multi-document atomicity**. Use Couchbase transactions supported by your stack or a compensating workflow where required. Calling an external payment provider sits **outside** a standard Couchbase data transaction: you need idempotency, state tracking, and safe retry handling.

Essential questions to answer:

- If step 4 fails after step 3 succeeds, is inventory still accurate?
- If a network timeout happens after the write commits without the client knowing, will retrying create a duplicate order?
- If a customer clicks "Place Order" twice, does the request carry an idempotency key?
- If the Order is already `CONFIRMED`, what should a repeated confirmation request return?
- If SQL++ does not show the new order immediately, is it safe to assume the order was never created?

**Milestone achieved:** can present an order state diagram, commit boundaries, timeout reconciliation checks, and duplicate-prevention strategies.

## 15. Tailored Paths by Learner Background

### 15.1. New to Spring Data

**Recommended order:** Review Java/Spring DI → JSON/keyspace → CRUD Repository → SQL++/indexes → Template/SDK → CAS/TTL/consistency → transactions → reactive → operations.

Do not start by copying a complex reactive service before knowing which collection `save` writes to.

### 15.2. Experienced with Spring Data JPA

**You can move faster** through DI, Repositories, and validation, but spend dedicated time on:

- **Document IDs** instead of primary-key columns.
- **Embed vs. reference** instead of defaulting to `@OneToMany` / foreign keys.
- **No JPA persistence context or dirty checking** on loaded documents.
- **`@Version`/CAS** and Couchbase write semantics.
- **KV vs. SQL++/indexes**, without extrapolating from JPQL/Hibernate.
- **Transactions** and query consistency differing from typical JPA assumptions.

Practice converting a small domain (customer/order) rather than translating every relational table and association straight into one giant JSON document.

### 15.3. Currently Operating a Spring WebFlux Application

You can study reactive Repositories alongside CRUD, provided you:

1. Keep every pipeline component non-blocking wherever possible.
2. Understand Publisher subscriptions/lifecycles and I/O composition operators.
3. Measure concurrency, backpressure, timeouts, and memory.
4. Never skip indexes, CAS, or transactions just because you use Reactor.

### 15.4. Systems / DevOps Engineers

Focus early on credentials/RBAC, cluster services, sizing, networking/TLS, index builds, observability, timeouts/retries, and backup/restore requirements. Still understand IDs and query plans so you can explain why an API overloads the Data Service or Query Service.

## 16. Misconceptions to Clear Up Before Advanced Topics

| Misconception | Correction |
| --- | --- |
| "Couchbase is just a JSON database, so no schema design is needed" | JSON is flexible, yet data contracts, identifiers, and schema evolution are still required |
| "`@Id` is an ordinary JSON field" | Spring Data Couchbase's `@Id` typically maps to document key metadata |
| "Every Repository method queries via SQL++" | `findById` typically uses KV; field-based derived queries typically use SQL++ |
| "Having a secondary index makes every query fast" | Indexes must match predicates, sorting, projections, and data; verify with `EXPLAIN` |
| "Right after `save`, list queries definitely see the record" | KV and secondary indexes have different update/consistency mechanisms |
| "`@Version` or CAS makes multi-document writes transactional" | CAS primarily protects concurrent updates on a single document |
| "`@Transactional` auto-flushes modified POJOs like JPA" | Spring Data Couchbase has no JPA dirty checking |
| "TTL is an `expiresAt` field inside JSON" | TTL is document expiry metadata/configuration |
| "Reactive is always faster than synchronous" | Benefits depend on concurrent I/O load; indexes, server, and logic can still bottleneck |
| "Any timeout on order creation can be retried blindly" | The write may have committed; use idempotency and state checks |

You should be able to explain every row in this table **with concrete examples**, not just memorized definitions.

## 17. Self-Assessment Rubric

Rate each competency on a 0–3 scale:

- **0 — Unfamiliar:** cannot yet explain the concept accurately.
- **1 — Aware:** can explain it, but have not implemented it independently.
- **2 — Practicing:** have implemented and tested it in a learning environment.
- **3 — Applied:** can explain trade-offs and handle realistic errors/load.

| Competency | Self-Rating |
| --- | --- |
| JSON documents, embed/reference | 0 / 1 / 2 / 3 |
| Bucket/scope/collection/document ID | 0 / 1 / 2 / 3 |
| Java ↔ Couchbase mapping | 0 / 1 / 2 / 3 |
| Repository CRUD, not-found errors | 0 / 1 / 2 / 3 |
| SQL++/secondary indexes/`EXPLAIN` | 0 / 1 / 2 / 3 |
| Template/SDK selection | 0 / 1 / 2 / 3 |
| CAS/optimistic locking | 0 / 1 / 2 / 3 |
| TTL/durability/consistency | 0 / 1 / 2 / 3 |
| Transactions/idempotency | 0 / 1 / 2 / 3 |
| Sync vs. reactive | 0 / 1 / 2 / 3 |
| Integration testing/observability | 0 / 1 / 2 / 3 |

**Suggested target:** On the core competencies—*document IDs, Repository CRUD, SQL++/indexes, CAS*—aim for at least **level 2** before considering foundations complete. Reactive competency can stay at level 1 if your current project only uses Spring MVC, as long as you know when to choose it.

This rubric is a **suggested self-study framework**, not a formal certification or grading standard.

## 18. End-of-Module Mini Capstone Plan

A practice project can be called **Customer & Order API**, using two collections `customers` and `orders`:

~~~mermaid
flowchart TD
    UI["REST API"] --> S["Application Services"]
    S --> CR["CustomerRepository"]
    S --> OR["OrderRepository"]
    S --> Q["OrderQueryDao: Template when needed"]
    S --> GW["KV Gateway: SDK when needed"]
    CR --> CB[("Couchbase cluster")]
    OR --> CB
    Q --> CB
    GW --> CB
~~~

### 18.1. Minimum Features

1. Create a customer, fetch a customer by ID, update email.
2. Place an order with item snapshots and server-calculated total.
3. View an order by ID.
4. List a customer's orders with `LIMIT`/pagination and an appropriate index.
5. Transition order status using optimistic locking.
6. Create temporary sessions with TTL in a separate collection.
7. Write integration tests for mapping, queries, CAS, errors, and expiry.
8. Write a one-page "architecture decisions" note explaining API/index/consistency choices.

### 18.2. Acceptance Criteria

| Criterion | How to Verify |
| --- | --- |
| CRUD hits the right keyspace | Documents appear in expected collections with clear IDs |
| Accurate mapping | Round-tripped JSON/entities match fields and types |
| Bounded order history | Queries enforce `LIMIT`/pagination; no full-list filtering in Java |
| Effective indexes | `EXPLAIN` and observations confirm queries use appropriate indexes |
| Lost-update protection | Two-request test confirms one hits and handles a conflict |
| Working TTL | Sessions expire per policy; Orders do not carry arbitrary short TTLs |
| Idempotency | Repeated order requests do not unintentionally create duplicate orders |
| Read-after-write | Explicit policy when indexes lag behind mutations |
| Security | No secrets in repo; access controls enforced on documents |
| Observability | Logs/metrics capture latency, timeouts, conflicts, and query errors |

**You do not need to build a full e-commerce platform.** The capstone's value lies in proving sound technical choices, data consistency, and testability.

## 19. Readiness Quiz Before Diving Deeper

**Question 1.** What is the difference between a document ID and an `email` field in JSON?

*Document ID is the metadata key for KV lookup; `email` is a business field requiring a query/index when only the email is known.*

**Question 2.** If `findById` works while `findByEmail` is slow or fails, what should you check?

*Verify collection targeting, generated SQL++, secondary indexes, query plans, and Query/Index Service permissions.*

**Question 3.** Why should you avoid stuffing all Order history inside a Customer document?

*History grows unboundedly, bloating the document and increasing update cost and contention; Orders have independent lifecycles.*

**Question 4.** What does `@Version` help with, and what does it not do?

*It enables CAS-based optimistic locking when modifying a single document; it does not turn multiple documents or external APIs into an atomic transaction.*

**Question 5.** Is adding `expiresAt` in JSON enough for a document to expire automatically?

*No; you must configure expiry/TTL metadata via the appropriate API.*

**Question 6.** Does `Mono<Customer>` automatically speed up an unindexed query?

*No. Reactive primarily changes I/O scheduling; query plans and indexes still need optimization.*

**Question 7.** When two order-creation requests hit timeouts, how do you prevent duplicate orders?

*Use idempotency keys, conditional creation/naming rules, and final status checks before retrying.*

**Question 8.** Why must you verify the Spring Boot–Spring Data Couchbase–SDK–Server version matrix?

*Annotations, config properties, transaction/reactive APIs, and KV/consistency options change across versions; a compatible stack is essential.*

## 20. Conclusion: Learn Around Correctness and Access Paths

A **Spring Data Couchbase** learning path should begin with Java/Spring and JSON, move to **bucket/scope/collection, document IDs, and access patterns**, then cover **mapping, Repositories, SQL++/indexes, Template/SDK**, followed by **CAS, TTL, consistency, transactions, and reactive**, and conclude with **integration testing and operations**.

The goal is not memorizing dozens of annotations, but designing **correct data flows**: knowing which documents to read/write, whether to use KV or SQL++, when indexes are required, whether data faces concurrent edits or expiration, which errors are safe to retry, and when transactions apply. Once you prove those decisions in a focused application, you have a solid foundation to scale Spring Data Couchbase into an efficient, consistent, and operable production data layer.
