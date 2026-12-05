# JSON Document Model and Key-Based Access in Spring Data Couchbase

## 1. Learning Objectives

This lesson is part of the **Overview** chapter of **Spring Data Couchbase**. Its focus is how Couchbase organizes JSON documents, how applications locate the exact document by **document key**, and how Spring Data translates operations on Java objects into data access operations.

After this lesson, you will be able to:

- Explain the relationships among bucket, scope, collection, document ID, JSON body, and document metadata.
- Choose how to structure JSON fields, nested data, and document references to match business read/write patterns.
- Design stable document IDs and distinguish key–value (KV) access from SQL++ queries via indexes.
- Perform ID-based CRUD using Spring Data Couchbase Repository and recognize when `CouchbaseTemplate` or the SDK is needed.
- Recognize the impact of CAS, TTL, single-document atomicity, and when to choose reactive APIs for applications with high concurrent I/O.

## 2. What Does Couchbase Store? JSON Documents and Access Keys

In the document model, a business object is typically stored as a JSON document with a potentially nested structure. For example, a user profile:

~~~json
{
  "name": "Nguyen An",
  "email": "an@example.com",
  "settings": {
    "locale": "vi-VN",
    "receiveEmail": true
  },
  "addresses": [
    {
      "label": "home",
      "city": "Da Nang"
    }
  ]
}
~~~

Couchbase stores this document under a **document ID**, such as `profile::u-1001`. That ID belongs to **document metadata**; the JSON above does not need to repeat an `id` field. Spring Data maps the Java field annotated with `@Id` to the document ID, while ordinary business fields are serialized into the JSON body.

Picture a document in two parts:

~~~text
Logical address: bucket = app, scope = identity, collection = profiles
Key (metadata ID): profile::u-1001

Value (JSON body):
{
  "name": "Nguyen An",
  "email": "an@example.com",
  "settings": { "locale": "vi-VN", "receiveEmail": true },
  "addresses": [{ "label": "home", "city": "Da Nang" }]
}

Metadata managed by Couchbase:
  CAS: changes after every document modification
  Expiry/TTL: can be set so the document expires
~~~

**Important distinction:** Placing an `id` property inside JSON only creates a regular JSON field if the application explicitly saves it. It does not automatically become the access key. Conversely, `@Id` on a Java entity represents the document metadata key managed by Spring Data.

Couchbase can store other value types at the KV layer; in **Spring Data Couchbase applications with document mapping**, we focus on JSON documents mapped to Java classes.

## 3. A Document's Address: bucket → scope → collection → key

~~~mermaid
flowchart TB
    B["Bucket: app"]
    B --> S1["Scope: identity"]
    B --> S2["Scope: commerce"]
    S1 --> C1["Collection: profiles"]
    S1 --> C2["Collection: sessions"]
    S2 --> C3["Collection: carts"]
    C1 --> D1["ID: profile::u-1001"]
    C1 --> D2["ID: profile::u-1002"]
    C3 --> D3["ID: cart::u-1001"]
~~~

| Level | Role | Question to Answer |
| --- | --- | --- |
| **Bucket** | High-level storage namespace; tied to data policies and resources | Which bucket does the application use? |
| **Scope** | Group of collections for a logical domain | Is this identity data or commerce data? |
| **Collection** | Set of documents with similar purpose and access patterns | Does it store profiles, sessions, or carts? |
| **Document ID** | Unique key **within a collection** used to locate a document | Which ID retrieves the exact object? |
| **JSON body** | Value containing business fields | Which data needs to be read and changed together? |

A `(collection, document ID)` pair identifies a document within the chosen bucket/scope context. Two different collections can hold the same ID string without referring to the same document. Therefore, never ignore collection scope when reasoning about key uniqueness.

Couchbase provides a default scope/collection named `_default`. In production environments, separating collections usually depends on access patterns, permissions, data lifecycle, and indexing needs. **One Java class does not necessarily map to its own collection**, nor should every document type be dumped into a single collection merely because the application uses one bucket.

## 4. Why Is Nested JSON Useful?

An order can contain summary details alongside its line items:

~~~json
{
  "customerId": "u-1001",
  "placedAt": "2026-11-25T02:00:00Z",
  "status": "CREATED",
  "currency": "VND",
  "items": [
    { "sku": "SKU-A1", "quantity": 2, "unitPrice": 120000 },
    { "sku": "SKU-B7", "quantity": 1, "unitPrice": 95000 }
  ],
  "shippingAddress": {
    "city": "Ho Chi Minh City",
    "district": "District 1"
  }
}
~~~

If the order detail screen always needs line items and the shipping address, storing those parts **nested inside the same document** lets you retrieve them in a single ID-based read. This model supports atomic operations on a **single document** (depending on the operation type), while also requiring sensible size limits and update patterns.

### 4.1. Choosing Embed vs. ID Reference

| Scenario | Suggested Model | Rationale |
| --- | --- | --- |
| Line items in a finalized order | Embed inside the order document | Typically read with the order; relatively bounded count |
| Shipping address at checkout time | Embed a snapshot of the info | Order history does not change when the user edits their personal address |
| All customer orders over many years | Each order as its own document containing `customerId` | Continuously growing list, independent lifecycle, needs queries/pagination |
| A user's current shopping cart | One document with a bounded items array | Read and updated per user |
| All reviews of a popular product | Separate review documents | Data can grow very large with heavy concurrent writes |

**Rule of thumb:** Embed parts with closely coupled lifecycles and read paths; reference by ID when data can grow unboundedly, is shared, or must mutate independently. Avoid turning one document into a hotspot where thousands of requests contend on the same key.

### 4.2. Flexible JSON Does Not Mean No Data Contract

Two documents in the same collection can have different sets of fields:

~~~json
{ "name": "Mai", "phone": null }
~~~

~~~json
{ "name": "Nam", "preferences": { "language": "vi" } }
~~~

Having a `phone` field set to `null` differs from the field being **absent**; query and mapping behavior can differ depending on predicates and converters. When evolving schemas, define conventions for required vs. optional fields, defaults, and backward compatibility with older documents. JSON does not automatically enforce foreign keys, email uniqueness, or business rules; the application and storage design must enforce those invariants.

## 5. Designing Document IDs for Key-Based Access

The document ID determines whether an application can access a document directly via KV or must search for it first.

Suggested ID examples:

| Data Type | Illustrative ID | How It Is Determined |
| --- | --- | --- |
| User profile | `profile::u-1001` | From an immutable user ID |
| Active shopping cart | `cart::u-1001` | From the user ID if each user has at most one cart |
| Order | `order::ord-09f4` | Unique order ID assigned at creation |
| Session | `session::7f28c...` | Unpredictable random token/ID with appropriate security policies |

The `::` delimiter is merely a **naming convention** for human readability; Couchbase neither requires that prefix nor classifies documents automatically by it. Never place emails, phone numbers, passwords, raw tokens, or private data into IDs; keys routinely appear in logs, traces, and error messages. If a business rule guarantees one cart per user, a deterministic ID like `cart::u-1001` lets you fetch the cart directly without querying by `customerId`.

**Rules for choosing IDs:**

1. Use a value that stays stable across the document's lifecycle. Do not use email as a profile ID when emails can change.
2. Be explicit about identifier scope: bucket/scope/collection and tenant context.
3. Prevent two creation flows for distinct objects from accidentally issuing the same ID.
4. Use suitable random identifiers for objects without a stable natural key.
5. Include tenant in the ID only when it is an agreed naming strategy; still enforce tenant access control at the service/database layer.
6. Never assume ID-prefix search is KV access. KV requires **knowing the exact full key**; finding keys sharing a prefix is a query or separate enumeration problem.

### From Business Key to ID

~~~mermaid
flowchart LR
    R["GET /customers/u-1001"] --> ID["Build ID: profile::u-1001"]
    ID --> KV["KV get: collection + ID"]
    KV --> D{"Document exists?"}
    D -->|Yes| OK["Map JSON → Java"]
    D -->|No| NF["Return 404 per API convention"]
~~~

If an application receives an email instead of an ID, it cannot deterministically derive `profile::u-1001` without a lookup table or dedicated mapping design. In that case, you can search via SQL++ with an index or maintain a secondary lookup document, carefully weighing consistency and synchronized updates.

## 6. How Does KV Read/Write Differ from SQL++?

Couchbase supports two common access paths:

| Criterion | KV by Document ID | SQL++ by JSON Fields |
| --- | --- | --- |
| Input | Collection and **exact ID** | Filter predicates, sorting, joins, projections… |
| Example | Read `cart::u-1001` | Find carts updated after a timestamp |
| Mechanism | Data/KV Service locates the document | Query Service executes SQL++, typically backed by indexes |
| Secondary index | Not needed to fetch an exact ID | Usually requires an index matching the query |
| Result | One document or not found | Zero, one, or multiple rows |
| Immediate post-write consistency | KV is typically used to fetch the latest document state by key under configured semantics | Must consider index update lag and scan consistency |
| Best suited for | Detail lookups, sessions, carts, updates by ID | Search screens, filtered lists, criteria-based reports |

**KV cannot on its own fulfill** a request like "give me 20 users whose email belongs to domain X". Knowing a JSON field value does not mean knowing the document ID.

Example SQL++ query searching by email in keyspace `app.identity.profiles`:

~~~sql
SELECT META(p).id AS documentId, p.name, p.email
FROM `app`.`identity`.`profiles` AS p
WHERE p.email = "an@example.com";
~~~

An illustrative index:

~~~sql
CREATE INDEX ix_profiles_email
ON `app`.`identity`.`profiles`(email);
~~~

These two SQL++ statements clarify the access model and are **not** necessarily the exact SQL++ generated by every Spring Data Repository method. Spring Data derived queries may include entity-type discriminator conditions; inspect actual generated queries and `EXPLAIN` output when designing indexes. Adding extra indexes carries storage and write costs; never create an index just to optimize `findById`.

### 6.1. Common KV Operations and Semantics

| Operation | Meaning | When Used |
| --- | --- | --- |
| `get` | Read document by ID | View profile, fetch cart |
| `insert` | Create only if ID does not exist; fail if duplicate ID | Create objects where overwrites must be prevented |
| `upsert` | Create or replace value at ID | Cases where overwriting is explicitly intended |
| `replace` | Replace an existing document; can include CAS | Controlled updates |
| `remove` | Delete by ID | Delete an object on request |
| `exists` | Check whether ID exists | Existence check (still must handle race conditions) |

The table above describes semantics **at the KV/SDK level**. Spring Data's `save` method is an entity-level API whose exact behavior is also influenced by metadata/versioning; do not mechanically equate `save` with every operation in the table.

Classic race condition bug: calling `exists` followed by `insert` **does not** guarantee no contention occurs. Two requests can both read "does not exist" before either writes. Let conditional creation (such as `insert`) or a business constraint mechanism determine the final outcome.

## 7. Accessing JSON with Spring Data Couchbase

Spring Data Couchbase aims to map between Java objects and JSON documents, supporting Repository, `CouchbaseTemplate`, and Reactive APIs without requiring services to manually convert JSON in typical cases.

### 7.1. Entities and Mapping

The following example illustrates a Java type for a profile document. Assume the application has configured the Couchbase connection, bucket, and collection mapping compatible with the Spring Boot/Spring Data version in use.

~~~java
import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class CustomerProfile {

    @Id
    private String id;

    @Field
    private String name;

    @Field
    private String email;

    @Field
    private Preferences preferences;

    @Version
    private Long version;

    public CustomerProfile() {}

    public CustomerProfile(String id, String name,
                           String email, Preferences preferences) {
        this.id = id;
        this.name = name;
        this.email = email;
        this.preferences = preferences;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getName() { return name; }
    public void setName(String name) { this.name = name; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }

    public Preferences getPreferences() { return preferences; }
    public void setPreferences(Preferences preferences) {
        this.preferences = preferences;
    }

    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }

    public static class Preferences {
        private String locale;
        private boolean receiveEmail;

        public Preferences() {}

        public Preferences(String locale, boolean receiveEmail) {
            this.locale = locale;
            this.receiveEmail = receiveEmail;
        }

        public String getLocale() { return locale; }
        public void setLocale(String locale) { this.locale = locale; }

        public boolean isReceiveEmail() { return receiveEmail; }
        public void setReceiveEmail(boolean receiveEmail) {
            this.receiveEmail = receiveEmail;
        }
    }
}
~~~

In this example:

- `@Document`: marks the entity as mapped to Couchbase.
- `@Id`: identifies the document in Couchbase, **without requiring it to be stored in the JSON body**.
- `@Field`: includes properties in JSON, including nested objects such as `preferences`.
- `@Version`: Spring Data uses version/CAS metadata to support optimistic locking. CAS is server-managed metadata, not a sequential counter written into JSON by the application.
- Actual stored data may contain an entity-type discriminator field added by Spring Data, such as `_class`, depending on mapper configuration. Verify actual JSON and generated queries in a real environment.

This example is meant to clarify mapping; Java types, collection annotations, and Java/Boot compatibility must match your project's specific dependencies.

### 7.2. Repository and Key-Based Access

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerProfileRepository
        extends CouchbaseRepository<CustomerProfile, String> {
}
~~~

~~~java
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public class CustomerProfileService {
    private final CustomerProfileRepository repository;

    public CustomerProfileService(CustomerProfileRepository repository) {
        this.repository = repository;
    }

    public Optional<CustomerProfile> findByCustomerId(String customerId) {
        String documentId = "profile::" + customerId;
        return repository.findById(documentId);
    }

    public CustomerProfile create(String customerId, String name,
                                  String email) {
        String documentId = "profile::" + customerId;
        CustomerProfile.Preferences preferences =
                new CustomerProfile.Preferences("vi-VN", true);
        CustomerProfile profile =
                new CustomerProfile(documentId, name, email, preferences);
        return repository.save(profile);
    }

    public void deleteByCustomerId(String customerId) {
        repository.deleteById("profile::" + customerId);
    }
}
~~~

The primary path of `findById(documentId)` is key-based lookup, not scanning a set of documents for an `id` field in JSON. `save(profile)` operates on the entity; when `@Version` is present, the entity version influences how Spring Data controls insert/update and write conflicts. Delete APIs should be guarded by authorization and business rules in the service; never accept arbitrary keys directly from a client and trust them blindly.

To search by `email`, you can add a derived method `findByEmail`; at that point the API is no longer a pure key lookup and requires examining the SQL++ query and index. These are two distinct access paths that should be measured and designed separately.

### 7.3. When to Choose Template or SDK?

- **Repository:** Entity CRUD by ID and common search methods, suited for most application-layer operations.
- **`CouchbaseTemplate`:** When you need tighter control over query/mapping configuration or entity operations within the Spring Data ecosystem.
- **Couchbase Java SDK:** Deep operations, specialized KV tuning, sub-document operations, or features not conveniently exposed by the current abstraction.
- **Reactive Repository/Template:** For applications already using Reactor/WebFlux that want a non-blocking I/O pipeline; reactive APIs do not make an unindexed query fast.

No single API is optimal for every workload. Choose based on access paths, concurrency needs, and operational observability.

## 8. Updating Documents and Handling Concurrent Writes

Imagine two requests concurrently reading the same profile:

~~~text
T0: Request A reads profile::u-1001, CAS = C1
T1: Request B reads profile::u-1001, CAS = C1
T2: A updates locale and writes -> succeeds, CAS = C2
T3: B updates receiveEmail on stale copy, writes with CAS = C1
T4: With optimistic locking -> conflict instead of overwriting A's change
~~~

Adding `@Version` to an entity typically enables conflict detection on save. When a conflict is caught, the service can ask the user to refresh or **re-read the latest version, reapply the business change, and perform a bounded retry**. Retries must follow strict rules to avoid re-triggering side effects like charging payments or sending emails.

### 8.1. Write the Whole Document or Update Partially?

There are two mental models:

- **Read–modify–write entity**: fetch the document into a Java object, mutate properties, and save it back. This is clean in domain code; under concurrency, account for CAS.
- **Sub-document KV operation**: the SDK offers operations to update a single JSON path or part of a document without transferring the whole body between client and server. This can optimize certain mutations, though you still must control paths, data types, update conditions, and conflicts.

A change within one document can be handled atomically at the document level, but do not assume two separate documents are updated atomically together. Moving inventory from warehouse A to warehouse B, or creating an order while deducting stock in separate documents, requires multi-document transactions or a compensating workflow matching consistency requirements.

### 8.2. How CAS Differs from TTL and Durability

| Mechanism | Question Answered | Example |
| --- | --- | --- |
| **CAS** | Has anyone changed the document since I read it? | Avoid losing changes between two tabs |
| **TTL/expiry** | When should the document automatically expire? | Temporary session expires after a timeout |
| **Durability** | Has the write reached the required acknowledgment/persistence level? | Choose guarantees when writing critical data |
| **Transaction** | Must multiple related operations succeed or fail together? | Create order and update accompanying data |

These four concerns serve independent purposes. TTL resides in metadata, not in an ordinary `expiresAt` JSON field understood automatically by Couchbase. How expiry is set or updated across entities, templates, and the SDK should be checked against version-specific docs; never assume every `save` preserves existing expiry in every configuration.

## 9. Querying Immediately After Writing: Data Visibility

Suppose an application creates a profile and executes in sequence:

1. `repository.save(profile)` writes the document.
2. `repository.findById("profile::u-1001")` accesses by key.
3. `repository.findByEmail("an@example.com")` queries by attribute and index.

Steps 2 and 3 follow different execution paths. For queries using a secondary index, index updates may lag behind the write; default query results may **temporarily omit** the newly written document. When a system requires read-your-writes in queries, specify an appropriate scan consistency—such as `request_plus` or mutation-token consistency where exposed by the API—and measure the added latency.

Direct KV reads by ID avoid depending on secondary indexes when the key is known. Still, avoid collapsing consistency, availability, and write durability into a single simplistic guarantee: timeouts, failover, durability, and query consistency all need evaluation against your cluster and API.

## 10. Performance: When Do Document Keys Deliver the Clearest Benefits?

### Case A — Viewing a User's Shopping Cart

An API receives `userId = u-1001`. If the cart ID is defined as `cart::u-1001` in collection `carts`, the service immediately knows both collection and key. A single `findById` fetches both the item list and subtotal without searching by a `userId` field.

Risk: if two requests modify the cart simultaneously, use optimistic locking/CAS or conditional operations; an oversized or heavily contended document creates contention.

### Case B — Viewing an Order from a URL

`GET /orders/ord-09f4` maps to `order::ord-09f4`. Reading by key fits the detail screen. By contrast, "list a user's orders this month" needs queries by `customerId` and `placedAt` (or a dedicated index/aggregation mechanism); a single KV get cannot do this.

### Case C — Expiring Sessions

The application stores session documents under random session keys with an appropriate expiry. Accessing a session by exact key fits KV; TTL manages lifecycle. Note that expiration cleanup runs via system background mechanics, not a millisecond-accurate timer that triggers downstream business workflows.

### Case D — Finding a Profile by Email

If an API receives only an email, `findById` cannot resolve it because the user ID is unknown. Use a SQL++ query with an email index or a dedicated email-to-ID lookup design. If emails must be unique, do not assume a regular secondary index enforces email uniqueness; design explicit constraints and creation/update operations.

## 11. Common Design Mistakes

| Symptom | Cause | Improvement |
| --- | --- | --- |
| Lookup by ID is slow because it filters all documents | Key stored only inside JSON, metadata key unknown | Design a stable ID convention and use `findById` |
| Changing a profile's email forces changing its ID | Using email as the primary key | Use an immutable ID; keep email as a mutable attribute |
| Cart loses changes from another tab | Overwriting document without checking stale version | Use `@Version`/CAS and resolve conflicts |
| Product reviews embedded indefinitely inside product | Unbounded array, high write contention | Split reviews into separate documents |
| Newly saved email not found in search | Index-backed query, consistency not strict enough | Verify index and scan consistency |
| `findById` works, `findByEmail` fails | Missing index or wrong collection/query condition | Create proper index, inspect generated SQL++ and `EXPLAIN` |
| JSON deserializes incorrectly into Java | Field name, data type, or schema drift across versions | Standardize mappers, defaults, migrations, and compatibility tests |
| Same ID in two collections treated as the same document | Misunderstanding key uniqueness scope | Always identify documents together with bucket/scope/collection |

For stable operations, also configure timeouts, bounded retries, authentication/authorization, monitoring for KV and SQL++ latency, CAS error rates, document sizes, index overhead, and load tests with realistic key distributions. For reactive workloads, keep the pipeline non-blocking and monitor both connection usage and server resources.

## 12. Design Thinking Exercise

**Exercise:** An online learning platform manages student profiles, courses, per-student progress, and lesson-viewing history. Common APIs:

- View a profile by student ID.
- View a student's progress in a course.
- List all courses a student is enrolled in.
- Record an event each time a user watches a lesson.
- Expire temporary access codes after 15 minutes.

**Suggested approach:**

| Data | Suggested Key | Access Strategy |
| --- | --- | --- |
| Student profile | `student::s-123` | KV get by ID |
| Student–course progress | `progress::s-123::course-456` | KV get when ID pair is known; CAS for concurrent updates |
| Enrolled course list | Separate enrollment documents or a bounded summary model | Query/index by student or controlled cache/summary updates |
| Lesson viewing history | Unique event ID per view | Independent writes, query by student/time when needed |
| Temporary access code | Random ID with sufficient entropy | KV get and configured expiry |

There is no reason to cram all lesson-viewing history into one student document; history grows continuously. For progress, a composite ID enables direct access, though you still must decide how to handle multiple concurrent devices and monotonic progress rules.

**Self-check:**

1. If two collections both have key `student::s-123`, are they the same document? **No** — a key only has meaning within its collection.
2. When the exact ID is already known, do you need a secondary index for `findById` to work? **No**.
3. Does saving `"id": "student::s-123"` in JSON automatically make it the document key? **No** — you must set the metadata key through the appropriate API/mapping.
4. What does `@Version` solve? **Detecting update conflicts**, not replacing multi-document transactions.
5. Why might an email query miss a newly created document? **Index/query consistency** can differ from the KV read path.

## 13. Conclusion

Couchbase's JSON document model lets you store a business unit as a potentially nested structure; the **document ID is the direct access address** to that unit within a collection. Designing durable keys, choosing embed/reference boundaries, and understanding KV are the foundation for a performant Spring Data Couchbase data access layer.

`CouchbaseRepository` maps Java objects and handles key-based CRUD; `CouchbaseTemplate` and the SDK open up options for specialized operations, while reactive APIs fit non-blocking I/O pipelines. For correctness and operability, combine document modeling with **SQL++ indexes, CAS, TTL, durability, and transactions** tailored to real requirements.
