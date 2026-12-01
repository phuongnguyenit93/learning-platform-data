# Contention When Creating Records with Unique Keys

## 1. The Problem: Two Requests Simultaneously Creating a "Nonexistent" Record

A user management application enforces a rule:

> Within the same organization (tenant), there must never be two active accounts sharing the same normalized email address.

Consider two registration requests arriving at the same time:

~~~text
Request A: tenant=T17, email=an@example.com, userId=U101
Request B: tenant=T17, email=an@example.com, userId=U202
~~~

A reasonable-looking snippet:

~~~java
if (repository.findByTenantAndEmail(tenantId, email) == null) {
    repository.insert(newUser);
    return CREATED;
}
return EMAIL_ALREADY_EXISTS;
~~~

Yet when both requests run concurrently:

~~~text
Time         Request A                         Request B
---------------------------------------------------------------------------
t1           SELECT email -> not found
t2                                             SELECT email -> not found
t3           INSERT user U101
t4                                             INSERT user U202
t5           Return CREATED
t6                                             Return CREATED
~~~

If the database does not enforce the uniqueness constraint at write time, **both records can be created**, violating the rule. That is a **unique-key creation race condition**, a classic form of *time-of-check to time-of-use* (**TOCTOU**).

This lesson belongs to the **Concurrent Updates** chapter of the **NoSQL Database** module, focusing not merely on detecting "email already exists" but on **protecting an invariant when multiple processes, replicas, or Regions write concurrently**.

After this lesson, you will understand:

1. Why reading first and writing later cannot guarantee uniqueness.
2. The differences between **primary keys**, **unique business keys**, **conditional inserts**, **unique indexes**, **transactions**, and **distributed locks**.
3. How MongoDB, DynamoDB, Cassandra/ScyllaDB, Redis, and Elasticsearch/OpenSearch handle related cases.
4. How to enforce uniqueness per tenant, for ACTIVE records only, or across multiple fields.
5. How to distinguish a genuine conflict from a retry of an already-succeeded request.
6. Issues around updating/transferring unique-key ownership, deletions, TTLs, and multiple Regions.
7. How to test two contending writers and observe errors in production.

**Convention:** Examples use email/username for clarity, but the principles apply equally to order codes, booking codes, device serial numbers, externalIds, coupon codes, group names within a tenant, and other business keys. Exact API details must be verified against your target product, version, and deployment topology.

## 2. What Does "Unique Key" Actually Mean?

### 2.1. Primary Key

A **primary key** identifies a record within a system-defined scope:

~~~text
User:
  userId = U101
~~~

If each user gets their own userId, two users with the same email still have distinct primary keys:

~~~text
User U101: email=an@example.com
User U202: email=an@example.com
~~~

Thus **a unique primary key does not automatically make other business fields unique**.

### 2.2. Natural Keys and Business Keys

A **natural/business key** is a field or combination of fields with business meaning:

- Username within a tenant.
- Normalized account email.
- Store order code.
- External customer ID assigned by a partner.
- `(tenantId, courseSlug)` in a learning platform.

A business key can coincide with the primary key, though often it does not. When business keys can change, using a stable surrogate ID as the primary key and maintaining a separate uniqueness mechanism is often more convenient.

### 2.3. System-Wide Unique or Scoped?

Two very different rules:

**System-wide unique:**

~~~text
emailCanonical must be unique across all tenants.
~~~

**Per-tenant unique:**

~~~text
(tenantId, emailCanonical) must be unique.

T17 + an@example.com: valid.
T88 + an@example.com: also valid.
T17 + an@example.com a second time: conflict.
~~~

Scoping the index/key incorrectly can either reject valid records or allow duplicates that should have been forbidden.

### 2.4. State-Scoped Uniqueness

Some domains forbid duplicates only **among active records**:

~~~text
ACTIVE user U101 has username=an.
DELETED user U099 also previously had username=an.
~~~

If policy permits reusing usernames after deletion, the uniqueness condition must reflect live vs. deleted states. In exchange, you must handle stale deletes, late events, and restoring DELETED records.

### 2.5. Uniqueness Is More Than Just the Final Record Count

A stronger invariant usually includes:

- **Safety:** Never two valid entities owning the same key simultaneously.
- **Ownership:** The system accurately knows who owns the key.
- **No lost updates:** A later arrival never silently overwrites an earlier one.
- **Idempotency:** Retrying the same request does not create two entities.
- **Recovery:** A worker crashing mid-way neither loses the key nor locks it forever unreasonably.

Checking only the final COUNT in a single-threaded run does not prove these properties.

## 3. Why Pre-Write Checks Always Have a Race Window

### 3.1. Read–Check–Write Has Multiple Independent Steps

Dangerous pattern:

~~~text
READ key K -> ABSENT
CHECK business rules
WRITE K
~~~

Between READ and WRITE, another client can write K. Both clients hold accurate facts at read time, yet the combined decision is wrong.

This is not a query syntax bug. It is a failure to **protect the "does not exist" condition atomically with creation**.

### 3.2. Contention Sequence Diagram

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant DB as NoSQL
    participant B as Client B
    A->>DB: GET uniqueKey K
    DB-->>A: Not found
    B->>DB: GET uniqueKey K
    DB-->>B: Not found
    A->>DB: INSERT K -> U101
    DB-->>A: Success
    B->>DB: INSERT K -> U202
    DB-->>B: Success if no atomic uniqueness
    Note over DB: Invariant violated
~~~

### 3.3. Strong Reads Are Still Insufficient

Even when both GETs are **strongly consistent reads**, both GETs can occur **before** either INSERT. The "not found" result is accurate at read time, yet is not held frozen until write time.

**Strong reads reduce stale reads; they do not replace atomic compare-and-set or unique constraints at write time.**

### 3.4. A Transaction Without a Uniqueness Constraint?

Do not assume wrapping:

~~~text
IF NOT EXISTS email THEN INSERT user
~~~

in an arbitrary transaction automatically solves it. Outcome depends on isolation level, **non-existence predicate** protection, indexes, and conflict detection.

For instance, two transactions both reading "no user with email K" under an isolation level without phantom/predicate protection can both decide to write **two documents with different IDs**. A storage unique constraint or unique-key reservation mechanism is still required.

Transactions help commit multiple operations together; unique indexes/conditional inserts ensure **only one claimant wins** for the same key. These are two complementary responsibilities.

## 4. The Right Model: Win–Lose Decisions Must Happen at an Authoritative Write Point

### 4.1. Atomic Create-if-Absent

One way to state it:

~~~text
CREATE key K with owner U101
ONLY IF key K DOES NOT EXIST
~~~

The storage engine must evaluate the condition **in the same atomic operation** as creating the record.

If A and B contend for K, the desired outcome is:

~~~text
Client A -> CREATE_IF_ABSENT(K, U101) -> SUCCESS
Client B -> CREATE_IF_ABSENT(K, U202) -> ALREADY_EXISTS
~~~

or vice versa. **Which wins need not be predictable**, but there must be a single winner within the guarantee scope.

### 4.2. Unique Index

A database can maintain an index with a unique constraint:

~~~text
UNIQUE (tenantId, emailCanonical)
~~~

When two inserts carry the same value, storage checks for conflicts on write; one insert is accepted while the other receives a duplicate-key error (assuming all else is normal).

The app can pre-read to show a friendly message, but **never rely on pre-reads as the sole protection layer**.

### 4.3. Compare-and-Set (CAS)

If each key has a version or state:

~~~text
SET K = U101 IF K IS ABSENT
~~~

or:

~~~text
SET K = U202 IF version = 7
~~~

CAS protects update decisions against current conditions within the engine's scope. It fits when only one writer should claim ownership or to prevent updates from stale data.

### 4.4. Do Not Use Unconditional Upserts

Common mistake:

~~~text
UPSERT userByEmail[K] = newUser
~~~

If both writers upsert, the second can **overwrite** the first, erasing ownership or making the system return success to both requests.

**Upsert** means create if missing, update if present; it does not mean "create only if missing."

### 4.5. One Unique Key Needs One Decision Point

If creation operations for the same K go to multiple independent stores/Regions without consensus or shared uniqueness, each can believe it won. To guarantee a single global owner, you need an **appropriate coordination/serialization point** or a model that accepts conflicts and resolves them explicitly.

## 5. Normalize Keys Before Contention

### 5.1. "Equal" Is a Business Rule

Are these two strings:

~~~text
An@Example.com
an@example.com
~~~

considered the same email? A registration system usually expects matching under a consistent canonicalization rule.

Similarly:

~~~text
"alice"
" Alice "
"ALICE"
~~~

If users see them as one username while the DB treats them as three distinct keys, a unique index on the raw string **fails to protect the business rule**.

### 5.2. Canonicalization

A pipeline can:

1. Validate input according to the identifier type.
2. Apply Unicode normalization if appropriate for the contract.
3. Normalize case according to the chosen rule.
4. Handle whitespace per username, slug, or business-code rules.
5. Store both display form and canonical form.
6. Place the unique constraint/conditional key on the **canonical value**.

Example:

~~~json
{
  "emailDisplay": "An@Example.com",
  "emailCanonical": "an@example.com"
}
~~~

### 5.3. Never Blindly Apply One Provider's Email Rules to All

Do not automatically strip dots, drop `+` subaddressing, or apply Gmail-specific rules to every email address. An email address has domain/local-part semantics and product rules; over-normalizing can **wrongly merge two distinct mailboxes**.

The design must state precisely "unique under which rule" and apply it consistently across every create/update path.

### 5.4. Collation, Locale, and Unicode

String comparison can be affected by:

- Case sensitivity.
- Locale.
- Unicode normalization.
- Diacritics/accents.
- Numeric vs. string sorting rules.

If the app normalizes one way while the unique index uses a different collation, unexpected outcomes occur. Align key policies across APIs, storage, and import/backfill jobs.

### 5.5. Never Change Normalization Rules Without Migration

Suppose usernames were originally case-sensitive, and later the product switches to case-insensitive. Two old records `ALICE` and `alice` now collide.

Before creating the new unique index:

- Audit existing collisions.
- Decide a merge/rename policy.
- Migrate data.
- Apply the new constraint.
- Ensure no writers still use the old rule during rollout.

A unique index **can fail to build** if existing data already contains duplicates under the new rule.

## 6. Designing Per-Tenant Unique Keys

### 6.1. Composite Keys

Rule:

~~~text
UNIQUE (tenantId, usernameCanonical)
~~~

The same username may exist across two different tenants.

In databases with compound unique indexes, use a compound index. In key–value stores lacking general unique secondary indexes, encode the pair into a single deterministic key:

~~~text
TENANT#T17#USERNAME#alice
TENANT#T88#USERNAME#alice
~~~

**Note:** If joining strings, use unambiguous encoding. If identifiers can contain delimiters, use escaping/length-prefixing or structured keys to avoid collisions from naive concatenation.

### 6.2. Composite Primary Key

If PK is `(tenantId, emailCanonical)`, a create-if-absent on **that exact key pair** protects uniqueness within the tenant.

If PK is just a random `userId` and `emailCanonical` is a regular attribute, a conditional insert on `userId` **does not stop** another request with a different `userId` and the same email.

### 6.3. "Unique Only While ACTIVE" Rule

Suppose a deleted account releases its username for re-registration. Ownership then has a lifecycle:

~~~text
ABSENT -> CLAIMED -> ACTIVE -> RELEASED
~~~

You must protect CLAIM/RELEASE transitions too. If a stale DELETE event arrives late after the username was reassigned to a new owner, an unconditional delete on the key can erase the new ownership.

### 6.4. Generation or Owner Token

A claim can include:

~~~json
{
  "uniqueKey": "TENANT#T17#USERNAME#alice",
  "ownerUserId": "U101",
  "generation": 12,
  "state": "ACTIVE"
}
~~~

If a new claimant U202 is granted generation 13, U101's cleanup task may release the claim **only when owner=U101 and generation=12**. This is conditional ownership, preventing an old worker from deleting a reallocated key.

## 7. MongoDB: Unique Indexes as Direct Protection

### 7.1. Creating a Compound Unique Index

Suppose the `users` collection:

~~~javascript
db.users.createIndex(
  { tenantId: 1, emailCanonical: 1 },
  {
    unique: true,
    name: "ux_tenant_email_canonical"
  }
);
~~~

The index protects `(tenantId, emailCanonical)` per MongoDB semantics, provided data and index scope are properly defined.

Two documents with different `_id`s but matching tenant/email cannot validly coexist in a collection with this unique index.

### 7.2. Two Competing Inserts

~~~javascript
db.users.insertOne({
  _id: "U101",
  tenantId: "T17",
  emailCanonical: "an@example.com",
  displayName: "An"
});
~~~

At the same time:

~~~javascript
db.users.insertOne({
  _id: "U202",
  tenantId: "T17",
  emailCanonical: "an@example.com",
  displayName: "Another An"
});
~~~

One insert succeeds; the other fails with a duplicate-key error, typically code **11000 (E11000)**.

Do not try to predict that U101 always wins. Execution schedule, contention, and failure modes decide the winner.

### 7.3. Java MongoDB Driver: Catching Duplicate Key

~~~java
import com.mongodb.ErrorCategory;
import com.mongodb.MongoWriteException;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

public void createUser(
        MongoCollection<Document> users,
        String tenantId,
        String userId,
        String emailCanonical
) {
    Document user = new Document("_id", userId)
            .append("tenantId", tenantId)
            .append("emailCanonical", emailCanonical);

    try {
        users.insertOne(user);
    } catch (MongoWriteException exception) {
        if (exception.getError().getCategory() == ErrorCategory.DUPLICATE_KEY) {
            throw new IllegalStateException(
                    "Unique key is already claimed", exception
            );
        }
        throw exception;
    }
}
~~~

This illustrates the error-handling path. Production apps must distinguish **duplicate `_id`** from **duplicate `emailCanonical`**; the same duplicate-key category can originate from different unique indexes. Map the exact conflict type and handle idempotency if requests can retry.

### 7.4. Pre-Reading Only Improves UX

You can check beforehand:

~~~javascript
db.users.findOne({
  tenantId: "T17",
  emailCanonical: "an@example.com"
});
~~~

That lets the UI warn that an email is taken in common cases, yet **the unique index is the decisive gate** when two requests race.

### 7.5. Understanding Upsert Properly

~~~javascript
db.users.updateOne(
  {
    tenantId: "T17",
    emailCanonical: "an@example.com"
  },
  {
    $setOnInsert: {
      _id: "U101",
      displayName: "An"
    }
  },
  { upsert: true }
);
~~~

When filters and indexes are designed properly, upsert can support some create-if-missing scenarios, but:

- Upsert **does not return a conflict by default** when the record already exists.
- Two competing upserts can hit duplicate keys or retry behavior depending on timing.
- Without a unique index guarding the predicate, concurrent upserts can insert multiple documents matching the same business logic.
- An upsert can modify an existing document; never accidentally reassign an owner.

Thus, when the API contract is "create new or report already exists," **`insertOne` under a unique index** is usually clearer than freeform upsert.

### 7.6. Partial Unique Index for ACTIVE Records

Suppose the rule: only documents **without `deletedAt`** are active and must be unique:

~~~javascript
db.users.createIndex(
  { tenantId: 1, emailCanonical: 1 },
  {
    unique: true,
    partialFilterExpression: {
      deletedAt: { $exists: false }
    },
    name: "ux_active_tenant_email"
  }
);
~~~

When soft-deleting a user by adding `deletedAt`, the document leaves the indexed subset, allowing a new ACTIVE user with the same email per policy.

**Risks to consider:**

1. Restoring the old user can hit a unique conflict against the new user.
2. Late delete events can hit the wrong owner if handlers filter only by email.
3. The application must consistently treat missing `deletedAt` differently from `deletedAt=null`.
4. Every write/import path must follow the same ACTIVE condition.

### 7.7. Unique Indexes in Sharded Collections

MongoDB imposes specific restrictions on unique indexes in sharded collections involving the shard key and supported index structures. Never extrapolate from an unsharded collection and assume any arbitrary unique secondary key is enforced cluster-wide.

When sharding, verify:

- Does the unique key include the shard key per MongoDB requirements?
- Are collation and index policies compatible?
- Are keys routed to a shared uniqueness enforcement scope?
- Do migrations/chunk movements affect index behavior?

If a business key cannot be enforced cluster-wide via built-in indexes, change the shard key or introduce a centralized unique-claims authority.

### 7.8. Multi-Document Transactions Do Not Replace Unique Indexes

A transaction can help commit a user and auxiliary profile together. Yet if the invariant is "an email has only one owner," a unique index remains the direct protection. **Transactions and unique constraints are complementary tools**, not mutually exclusive choices.

## 8. DynamoDB: Conditional PutItem on the Primary Key

### 8.1. No Built-In Unique Secondary Indexes

DynamoDB enforces uniqueness on an item's primary key. A GSI enables querying by other fields but **does not provide a general unique constraint** on those fields.

If the `Users` table has:

~~~text
PK = USER#U101
SK = PROFILE
emailCanonical = an@example.com
~~~

then a PutItem requiring `USER#U202` not to exist **does not stop** U202 and U101 from sharing `emailCanonical`.

### 8.2. Conditional PutItem

To express "create only when an item with this exact key does not exist":

~~~text
PutItem(
  Key = (PK, SK),
  ConditionExpression = attribute_not_exists(PK)
)
~~~

In a table with partition key PK and sort key SK, the condition is checked on the item matching the exact primary key of the operation. If that item exists, the condition fails.

**Crucial point:** The primary key being checked must be the key representing the uniqueness you want to enforce.

### 8.3. Designing an IdentityClaims Table

One pattern uses a dedicated table holding email ownership:

~~~text
Table: IdentityClaims
Partition key: PK
Sort key: SK

PK = TENANT#T17#EMAIL#an@example.com
SK = CLAIM
ownerUserId = U101
requestId = REQ-778
generation = 1
~~~

Each `(tenantId, emailCanonical)` maps to one fixed item. Two contending writers hit the exact same PK/SK, enabling conditional writes.

### 8.4. AWS SDK for Java v2: Acquiring a Unique Claim

~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.ConditionalCheckFailedException;
import software.amazon.awssdk.services.dynamodb.model.PutItemRequest;

public final class UniqueEmailClaim {
    private final DynamoDbClient dynamoDb;

    public UniqueEmailClaim(DynamoDbClient dynamoDb) {
        this.dynamoDb = dynamoDb;
    }

    public boolean tryCreate(
            String tenantId,
            String emailCanonical,
            String userId,
            String requestId
    ) {
        String pk = "TENANT#" + tenantId + "#EMAIL#" + emailCanonical;

        Map<String, AttributeValue> item = Map.of(
                "PK", AttributeValue.fromS(pk),
                "SK", AttributeValue.fromS("CLAIM"),
                "ownerUserId", AttributeValue.fromS(userId),
                "requestId", AttributeValue.fromS(requestId)
        );

        PutItemRequest request = PutItemRequest.builder()
                .tableName("IdentityClaims")
                .item(item)
                .conditionExpression("attribute_not_exists(PK)")
                .build();

        try {
            dynamoDb.putItem(request);
            return true;
        } catch (ConditionalCheckFailedException conflict) {
            return false;
        }
    }
}
~~~

This illustrates a single claim. Production requires key normalization, timeout/SDK retry/permission handling, protecting PII in keys, and tracking state once the user is created.

### 8.5. Why Conditional Put Blocks TOCTOU

Two requests do not run:

~~~text
GET claim
IF missing:
    PUT claim
~~~

Instead each directly requests:

~~~text
PUT claim IF not exists
~~~

The database checks and writes in the same item-level conditional operation. Another writer cannot slip between **the check and the write** of that operation.

### 8.6. ConditionalCheckFailed Does Not Always Mean a New Request Was Rejected

If client A created the claim, lost the response, and retried with the same `requestId`, the retry may receive `ConditionalCheckFailed`. That can mean either:

- Another request won the claim; or
- Client A's own first attempt succeeded.

To distinguish them, read the existing claim with appropriate read consistency and compare `ownerUserId`/`requestId`/`payloadHash` per contract. **Never blindly return 409 for a retry of an already-succeeded intent.**

## 9. DynamoDB: Creating User and Claim in One Transaction

### 9.1. The Problem with Two Separate PutItems

Suppose:

~~~text
1. Put claim TENANT#T17#EMAIL#an@example.com -> SUCCESS.
2. Put user USER#U101                     -> FAILED.
~~~

The system has a claim without a user. Subsequent registrations fail even though the account was never created. That is an **orphan claim**.

If you reverse the order:

~~~text
1. Put user U101 -> SUCCESS.
2. Put claim     -> FAILED because someone else won.
~~~

then the system has a user without valid email ownership.

This calls for **atomicity across two items**, provided they fit within supported transaction boundaries.

### 9.2. TransactWriteItems

A transaction can create both:

~~~text
Transaction:
  PUT IdentityClaim K -> owner U101
      IF claim does not exist

  PUT User U101
      IF user does not exist
~~~

If the claim conflicts, the transaction does not leave half a user committed.

Conceptual AWS SDK for Java v2 example:

~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.Put;
import software.amazon.awssdk.services.dynamodb.model.TransactWriteItem;
import software.amazon.awssdk.services.dynamodb.model.TransactWriteItemsRequest;

public void createUserAndClaim(
        DynamoDbClient db,
        String tenantId,
        String userId,
        String emailCanonical,
        String requestId
) {
    String claimPk =
            "TENANT#" + tenantId + "#EMAIL#" + emailCanonical;

    Put claim = Put.builder()
            .tableName("IdentityClaims")
            .item(Map.of(
                    "PK", AttributeValue.fromS(claimPk),
                    "SK", AttributeValue.fromS("CLAIM"),
                    "ownerUserId", AttributeValue.fromS(userId),
                    "requestId", AttributeValue.fromS(requestId)
            ))
            .conditionExpression("attribute_not_exists(PK)")
            .build();

    Put user = Put.builder()
            .tableName("Users")
            .item(Map.of(
                    "PK", AttributeValue.fromS("USER#" + userId),
                    "SK", AttributeValue.fromS("PROFILE"),
                    "tenantId", AttributeValue.fromS(tenantId),
                    "emailCanonical", AttributeValue.fromS(emailCanonical)
            ))
            .conditionExpression("attribute_not_exists(PK)")
            .build();

    db.transactWriteItems(TransactWriteItemsRequest.builder()
            .transactItems(
                    TransactWriteItem.builder().put(claim).build(),
                    TransactWriteItem.builder().put(user).build()
            )
            .clientRequestToken(requestId)
            .build());
}
~~~

This example assumes both tables fall within supported DynamoDB transaction scope, each table's keys are properly configured, and `requestId` obeys `ClientRequestToken` constraints. It illustrates the API call without full exception handling, retries, authorization, or PII protection.

### 9.3. Why a Transaction Beats Two Separate Calls

`TransactWriteItems` groups the **claim** and **user** Puts so they commit or abort together under DynamoDB's guarantees for the supported Region/configuration.

Yet a transaction does not mean:

- GSIs updated instantaneously.
- Redis caches/search immediately hold the new record.
- Verification email was sent.
- A Global Tables replica in another Region immediately shares the exact same snapshot.

### 9.4. Never Arbitrarily Combine Conditions and Updates on the Same Item

DynamoDB `TransactWriteItems` restricts targeting **two actions at the same item** inside one transaction. When designing claim and user records, ensure each action targets distinct keys and respects API constraints.

### 9.5. Mind Transaction Limits

Item counts, payload sizes, Regions, concurrent conflicts, and transaction costs are real limits. Never use a giant transaction to allocate 50,000 usernames. Keep transactions **scoped just enough to protect the invariant** without abusing them.

## 10. Cassandra/ScyllaDB: INSERT IF NOT EXISTS and Lightweight Transactions

### 10.1. Plain INSERT Is Not Enough

In Cassandra, `INSERT` behaves as an **upsert**: writing the same primary key updates/overwrites columns per timestamps and cell semantics, rather than throwing a duplicate-key error like a MongoDB unique index.

Thus:

~~~sql
INSERT INTO usernames_by_tenant (...)
VALUES (...);
~~~

does not mean "create only if absent."

### 10.2. Key Design Around the Unique Field

~~~sql
CREATE TABLE usernames_by_tenant (
    tenant_id text,
    username_canonical text,
    user_id uuid,
    request_id text,
    PRIMARY KEY ((tenant_id, username_canonical))
);
~~~

Each `(tenantId, usernameCanonical)` pair becomes a concrete partition key. This is an **ownership claim** table, not necessarily the full user table keyed by `userId`.

### 10.3. Lightweight Transaction (LWT)

~~~sql
INSERT INTO usernames_by_tenant (
    tenant_id, username_canonical, user_id, request_id
) VALUES (
    'T17',
    'alice',
    550e8400-e29b-41d4-a716-446655440001,
    'REQ-778'
) IF NOT EXISTS;
~~~

LWT uses consensus within Cassandra/ScyllaDB's supported scope to check the condition and decide the write. When the condition fails, CQL returns **[applied] = false** with relevant row details.

Only one claimant for the same key is accepted within LWT's guarantees when configured with proper consistency and topology.

### 10.4. Why LWT Differs from GET Then INSERT

GET first:

~~~text
GET claim K -> absent
INSERT claim K
~~~

leaves a window for another client to write K.

LWT:

~~~text
INSERT claim K IF NOT EXISTS
~~~

combines the condition and mutation into a coordinated protocol with its own guarantees, preventing two concurrent writers from both concluding they won the same claim within LWT's scope.

### 10.5. LWT Cost

LWT is significantly more expensive than regular writes in many workloads because it requires consensus rounds, extra round trips, and contention handling. If thousands of clients race for the same username, contention raises latency.

Do not use LWT for independent logs/events where no uniqueness check is needed; reserve it for **ownership decision points requiring strict correctness**.

### 10.6. SERIAL and LOCAL_SERIAL

Cassandra offers **serial consistency** levels for LWT, such as `SERIAL` and `LOCAL_SERIAL`, with different datacenter coordination scopes.

If uniqueness must hold across multiple datacenters, carefully verify LWT scope and per-DC write strategies. Never assume `LOCAL_SERIAL` in two independent DCs protects a global business key in all failure scenarios.

### 10.7. LWT Does Not Create Multi-Partition Transactions

Suppose after claiming the username successfully:

~~~text
LWT claim (T17, alice) -> SUCCESS
INSERT user_by_id(U101)  -> FAILED
~~~

The claim exists without the user. LWT protects **that specific claim**, not atomic commits across a claim and a document in another partition.

Design options:

1. Use a table keyed by the business key if access patterns allow.
2. Use a workflow with PENDING/ACTIVE states and idempotent retries.
3. Run reconciliation for orphan claims.
4. Use another database/coordinator with cross-entity transactions if invariants demand it.

Never assume a CQL `LOGGED BATCH` provides SQL-like serializable multi-partition transactions.

### 10.8. Claims with a PENDING State

One model:

~~~text
Claim:
  tenantId = T17
  username = alice
  owner = U101
  requestId = REQ-778
  state = PENDING
~~~

The workflow creates user U101, then transitions the claim to ACTIVE if owner and request match.

If the worker dies midway, a reconciliation job can:

- Check whether the user was created.
- Continue activation if the request is valid.
- Compensate/release the claim once failure is confirmed.

**Caution:** Never blindly delete a PENDING claim after a timeout ignoring whether the original request is still running; use generation/fencing or ownership conditions so two claimants cannot both win.

## 11. Redis SET NX: Claiming One Key, Not a System-Wide Durable Unique Index

### 11.1. SET NX

Redis provides:

~~~redis
SET signup:email:T17:an@example.com U101 NX
~~~

`NX` means SET only if the key does not exist on the Redis instance handling the command. If two clients SET the same key concurrently, one succeeds and the other does not create the key.

Compared to GET then SET, this is **atomic create-if-absent within a single Redis key**.

### 11.2. Using Redis as a Temporary Lock

~~~redis
SET lock:signup:T17:an@example.com token-A NX PX 30000
~~~

`NX` acquires the lock if absent; `PX 30000` sets a 30-second expiration.

Conceptual workflow:

~~~text
Acquire lock.
Check/write at authoritative source.
Release lock if still owner.
~~~

However, a Redis lock **does not replace a unique constraint at the source**. If the lock's TTL expires before the writer finishes, another worker can acquire the lock and overwrite unprotected state. Failover/replication in Redis also requires separate analysis of lock guarantees.

### 11.3. Never DEL a Lock Unconditionally

Broken:

~~~text
Worker A acquires lock token-A.
Lock A's TTL expires.
Worker B acquires lock token-B.
Worker A finishes late and DELs the lock.
Worker C acquires lock while B is still working.
~~~

Always verify ownership token before releasing. Lua example on a supported instance/slot:

~~~lua
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

Random tokens prevent deleting someone else's lock, **but do not stop worker A from writing to an external source after its lock expired**.

### 11.4. Fencing Tokens

When tasks might outlive TTL, a **monotonically increasing fencing token** lets the destination reject writes from an expired lock holder:

~~~text
Worker A gets fencing=41, runs slowly.
Worker B gets fencing=42 after A's lease expires.

Source accepts mutation token=42.
Source rejects late mutation token=41.
~~~

Crucially, **the real data source must validate the token**. Issuing tokens at a lock service without checking them at the source does not stop stale writers.

### 11.5. Why Redis Cache Should Not Be the Permanent Uniqueness Source

Failure cases:

- Redis is configured as a cache and evicts keys.
- Redis restarts or recovers from persistence that missed recent mutations.
- Failover and replication lag leave state different from application expectations.
- Claim TTL expires.
- Multiple Redis clusters/Regions lack a single decision point.

When accounts require durable uniqueness, enforce **unique constraints/conditional inserts at the authoritative datastore**, while Redis can assist with contention throttling or short-lived locks with clearly understood scope.

### 11.6. Redis Cluster

If an operation needs multiple keys, Redis Cluster hash slots and routing govern whether scripts/transactions execute atomically. A `SET NX` on **one key** does not automatically guard rules spanning two keys on different shards.

## 12. Elasticsearch/OpenSearch: Create Does Not Overwrite, Yet Scope Is Per Index

### 12.1. The Index API Can Overwrite

A normal index request:

~~~http
PUT /users/_doc/U101
Content-Type: application/json

{"emailCanonical":"an@example.com"}
~~~

When reusing the same `_id`, the index operation replaces/updates the document instead of returning a conflict.

### 12.2. Create-Only

To specify "create document only if `_id` does not exist":

~~~http
PUT /users/_create/U101
Content-Type: application/json

{"emailCanonical":"an@example.com"}
~~~

If that `_id` already exists in the **target concrete index**, create-only returns a conflict (typically HTTP 409).

### 12.3. Does Not Protect Email Uniqueness Across Different `_id`s

~~~text
_id=U101, email=an@example.com
_id=U202, email=an@example.com
~~~

Two create-only requests with **different `_id`s** will both be accepted despite duplicate emails. To use create-only to arbitrate a business key, the business key must map to the shared document ID for all claimants.

Even then, uniqueness **per concrete index** does not extend across per-tenant indexes, rollover aliases, other projections, or the primary database.

### 12.4. Do Not Use Search-Before-Insert as a Lock

A search query returning 0 hits can mean:

- The document does not exist yet.
- The document was indexed but **not yet refreshed**.
- The search queried a different index/alias.
- The event/projection pipeline is lagging.

Thus:

~~~text
SEARCH email -> 0 results
INDEX new user
~~~

is not a uniqueness enforcement algorithm. **Search indexes are projections, not authorities for unique identity**.

### 12.5. Bulk Create Reports Per-Item Errors

The Bulk API sends multiple create actions and returns item-level statuses; one item returning 409 does not roll back the others. Never treat a Bulk request as an atomic transaction for a batch of users.

## 13. General Principle: Never Use Derived Systems to Decide Uniqueness

Suppose a system has:

~~~text
Authoritative user store
       |
       +--> Redis cache
       +--> Search index
       +--> Dashboard read model
       +--> Analytics
~~~

When checking if an email is taken, caches or search indexes can offer **UI hints**, never permission from an eventual projection saying "absent" to create a record.

Final arbitration must happen at **the write point with an appropriate atomic uniqueness mechanism**.

Even if caches invalidate rapidly, a race still occurs:

~~~text
Client A queries cache: absent.
Client B queries cache: absent.
Client A creates at source.
Client B creates at source.
~~~

If the source does not enforce uniqueness, the cache cannot save the invariant.

## 14. Idempotency: Retrying the Same Request Is Not Another Contender

### 14.1. Timeout After Successful Creation

~~~text
Client A sends CREATE userId=U101, requestId=REQ-778.
Database creates successfully.
Response is lost on the network.
Client A retries with the same requestId.
Database returns duplicate key.
~~~

If the API immediately returns 409, the client has no idea whether its own earlier attempt succeeded. The duplicate status may come from **its own already-committed request**.

### 14.2. Stable Request ID

A creation request should include:

~~~json
{
  "requestId": "REQ-778",
  "tenantId": "T17",
  "userId": "U101",
  "emailCanonical": "an@example.com"
}
~~~

On retry, **keep both `requestId` and `userId` identical**. Never generate a fresh `userId` per attempt, which complicates reconciliation and risks duplicate side effects.

### 14.3. Distinguishing Three Outcomes

| Situation | Desired Handling |
|---|---|
| Key absent, CREATE succeeds | CREATED |
| Key exists from same requestId and matching payload/owner | Return previous success result once verified |
| Key belongs to a different request/owner | BUSINESS_CONFLICT |
| Outcome unknown due to timeout | Inspect state, retry per idempotency contract |

Never return success for every duplicate key; doing so can mask a real conflict between two users.

### 14.4. Idempotency Ledger

Metadata example:

~~~text
IdempotencyRecord
  tenantId
  requestId
  operationType = CREATE_USER
  payloadDigest
  createdUserId
  state = PROCESSING | COMMITTED | FAILED
~~~

If the same `requestId` arrives with a different payload, return a conflict error to stop a client from accidentally mutating intent across retries.

A digest only compares payloads by design; never treat an unkeyed hash or plain email hash as fully anonymized PII.

### 14.5. Idempotency Retention Window

The ledger need not live forever, yet purging it too early lets an old request replay if a user or long-lived queue retries later.

Define retry windows, event retention, snapshot recovery, and `userId` reuse rules. Even after the idempotency ledger expires, **unique ownership at the source** must still guard the invariant.

### 14.6. DynamoDB ClientRequestToken

DynamoDB `TransactWriteItems` supports `ClientRequestToken` with a service-defined idempotency window. It helps retries within that window, but does not replace a **business `requestId` persisted alongside results** for long-running workflows.

## 15. Do Not Confuse Unique Business Keys with Random IDs

### 15.1. UUIDs Minimize Collisions but Do Not Enforce Business Uniqueness

If two clients create:

~~~text
U101 = random UUID
U202 = random UUID
emailCanonical = an@example.com for both
~~~

UUID collision probability may be negligible, yet the email still collides **100% across the two requests**.

You cannot fix email uniqueness simply by using UUID/ULID for `userId`.

### 15.2. Client-Generated IDs

Client-generated IDs stabilize retries if kept constant, but require write authorization and preventing clients from spoofing another object's ID. Separate `requestId` from `entityId` when appropriate.

### 15.3. Idempotency Key vs. Unique Business Key

- **Business key:** Ensures at most one valid owner holds an email/username at a time.
- **Idempotency key:** Ensures reprocessing **the same intent** does not duplicate effects.

Two distinct requests sharing a business key must contend; one retried request must receive a consistent result. Mature systems usually need both.

## 16. Updating an Existing Unique Key

Contention isn't limited to CREATE. A user might change email:

~~~text
User U101:
  oldEmail = an@example.com
  newEmail = an2@example.com
~~~

The workflow must:

1. Claim the new email.
2. Update U101's profile.
3. Release the old email claim **only if owner/generation match**.
4. Emit events to update projections.

Without a shared transaction across steps, transient states can arise:

- New email claimed while profile still holds old email.
- Profile changed while new claim isn't active yet.
- Old claim released before profile changed.
- Late cleanup deletes a claim belonging to a brand-new registrant.

### 16.1. When a Transaction Covers the Scope

For example, DynamoDB `TransactWriteItems` can do:

~~~text
PUT newEmailClaim IF not exists
UPDATE User U101 IF profileVersion=7
DELETE oldEmailClaim IF owner=U101 AND generation=12
~~~

If all three items sit inside the transaction scope, partial commits are prevented per supported conditions. Choose items and conditions carefully, avoiding disallowed duplicate actions on the same item.

### 16.2. When No Single Transaction Covers the Scope

Design a stateful workflow:

~~~text
REQUESTED
  -> CLAIM_NEW_EMAIL
  -> UPDATE_PROFILE
  -> ACTIVATE_NEW_CLAIM
  -> RELEASE_OLD_CLAIM
  -> COMPLETED
~~~

You need checkpoints, timeouts, retries, cleanup, and reconciliation. Briefly holding both old and new emails during transition can prevent hijacking mid-flight.

### 16.3. Compare-and-Delete

When releasing:

~~~text
DELETE claim oldEmail
IF ownerUserId=U101 AND generation=12
~~~

Never run an unconditional DELETE solely by email, because the claim might already belong to a new owner.

### 16.4. Restoring Soft-Deleted Records

If a username was reused, "undoing soft delete" on the old user must check the uniqueness constraint. Never assume restoring `status=ACTIVE` succeeds when someone else now owns that username.

This shows **uniqueness is a full-lifecycle invariant**, not just a check on the creation API.

## 17. Deletion, TTL, and Reallocating Unique Keys

### 17.1. Durable Claims vs. Temporary Leases

Keep these two distinct:

**Durable unique claim:**

~~~text
User U101 owns username alice.
The claim exists as long as the user holds ownership.
~~~

**Temporary reservation/lease:**

~~~text
Request REQ-778 holds username alice for 30 seconds
to complete a verification step.
~~~

A TTL lease does not equal durable ownership. If request A still executes after its lease expires, B can win a new lease. Finalize ownership at the source with proper conditions/generations.

### 17.2. TTL Usually Cleans Up Asynchronously

In some NoSQL systems, TTL expiration does not guarantee immediate physical deletion. If you treat claim TTL as the exact release boundary, requests may hit conflicts past expiry, or overdue handling may diverge from engine semantics.

Define lease expiration **using business timestamps and conditional mutations**, not solely physical item disappearance.

### 17.3. Delayed Deletes

~~~text
t0: User U101 owns username alice, generation=12.
t1: U101 is deleted, claim released.
t2: U202 registers alice, generation=13.
t3: Old cleanup event for U101 arrives late.
~~~

If t3 deletes claim `alice` unconditionally, U202 loses ownership. Solve this with conditional deletes on owner and generation, or versioned event models that reject stale actions.

### 17.4. Queues or Backups Can Replay Old Operations

After backup restoration, a released claim can reappear from an older snapshot. Depending on recovery policy, systems may need a process to **replay ownership deletion/change decisions** before serving new requests.

## 18. When Multiple Entities Share One Uniqueness Rule

### 18.1. Seat Booking

Rule:

> For a given `(eventId, seatId)`, at most one CONFIRMED booking may hold the seat.

Business key:

~~~text
(eventId, seatId)
~~~

Unique `bookingId` alone is insufficient because every booking gets its own ID.

A conditional claim:

~~~text
SEAT#EVENT101#S101 -> ownerBookingId=B1001
~~~

blocks two bookings from claiming the same seat when the claim serves as the shared decision point.

### 18.2. Partner External IDs

A partner delivers the same webhook multiple times:

~~~text
partnerId = P77
externalOrderId = X1001
~~~

The unique key should usually be **(partnerId, externalOrderId)**, not `externalOrderId` alone if two partners can generate colliding codes.

Here the business key also deduplicates ingestion; however, webhooks can resend with modified payloads, requiring version rules and payload comparison.

### 18.3. Voucher Codes

Is a voucher unique system-wide or per campaign? May two distinct campaigns both use code `WELCOME10`?

Picking the wrong unique key creates false conflicts or unintended duplicates.

### 18.4. Payment Transaction IDs

A payment provider may issue `transactionId` values unique only per merchant/account. Key your records to match the provider's exact guarantee scope; never assume global uniqueness if the contract only guarantees uniqueness per merchant.

### 18.5. Time-Dependent Uniqueness

Example:

~~~text
Each room may have at most one CONFIRMED booking for overlapping time intervals.
~~~

This is an **exclusion/overlap constraint**, more complex than an equality unique key. A unique index on `(roomId, startTime)` **does not forbid** overlapping intervals `[10:00,11:00]` and `[10:30,11:30]`.

You may need discrete slot allocation, per-resource transactions/locks, scheduling algorithms, or a database supporting overlap checks under appropriate isolation.

**Never use equality uniqueness to represent an interval invariant when it is not strong enough.**

## 19. Multi-Region: Global Uniqueness Is Harder Than Single-Region Uniqueness

### 19.1. Two Regions Both See the Key as Absent

~~~text
Region A: CREATE_IF_ABSENT(email=an@example.com) -> SUCCESS
Region B: CREATE_IF_ABSENT(email=an@example.com) -> SUCCESS
~~~

If each Region checks only local state with asynchronous replication, both can claim the same business key before receiving each other's updates.

You cannot achieve a globally unique decision by asking two independent sites "does email exist?" and letting each write locally.

### 19.2. DynamoDB Global Tables

Global Tables modes have differing replication, consistency, and transaction semantics. In eventually consistent multi-region setups, conditions evaluate at the local writing Region; if two Regions create the same key concurrently, understand how conflicts resolve and whether the app can observe two local "successes" before convergence.

Never treat `ConditionalCheckFailedException` in one Region as **global** uniqueness enforcement across all Global Tables configurations.

### 19.3. One Home Region per Unique Key

One strategy:

~~~text
Hash(tenantId, emailCanonical)
  -> pick one home Region
  -> route all CREATEs for that unique key to the authority.
~~~

If the home Region is unavailable, failover must ensure **two Regions never simultaneously act as independent authorities**. You need consensus/fencing or safe handoff rules, not simply enabling two concurrent writers.

### 19.4. Global Coordination and Latency Trade-Offs

Strong cross-Region uniqueness typically requires cross-replica consensus or a single decision authority, impacting latency, availability during network partitions, and operational cost.

Some systems choose **eventual conflict resolution** over immediate uniqueness, in which case the business must accept:

- Two requests may be tentatively accepted.
- One owner must be revoked/renamed after convergence.
- Clear user notification and compensation are required.

Never label such a mechanism "strict uniqueness guaranteed at creation time."

### 19.5. Checking Fencing on Failover

If a lock or authority belonged to leader A and leader B takes over after failover, requests from old leader A must not commit mutations as current leader. Fencing epochs/terms or consensus mechanisms block **stale leaders**.

A simple TTL lock does not solve multi-region ownership on its own.

## 20. Transactions Do Not Solve Every Registration Concern

### 20.1. One Atomicity Point Is Not Enough When Rules Live Outside the Database

For example, email signup requires:

1. Claim unique email.
2. Create user.
3. Send verification code.
4. Verify code.
5. Activate account.

A database transaction can guard steps 1 and 2 if within scope. **Sending an email is an external side effect** that does not automatically roll back if the database aborts.

### 20.2. Transactional Outbox

A design:

~~~text
BEGIN TRANSACTION
  CREATE unique email claim
  CREATE user state=PENDING_VERIFICATION
  WRITE outbox event SEND_VERIFICATION_EMAIL
COMMIT
~~~

A worker reads the outbox and sends emails. Workers can retry, so emails/messages need an `operationId` and proper deduplication.

### 20.3. No Need for Transactions Spanning Every Projection

Search indexes, analytics, and caches can update asynchronously via CDC/outbox. Do not drag signup transactions into Elasticsearch/Redis just to make profiles searchable instantaneously unless business requirements truly demand it.

### 20.4. Sagas Across Multiple Services

If account creation, quota provisioning, and subscription activation span three services without a shared transaction, use a saga:

~~~text
CLAIMED_USERNAME
  -> USER_CREATED
  -> SUBSCRIPTION_CREATED
  -> ACTIVE
~~~

If a step fails, retry or compensate based on state. Compensation does not un-send an email; design idempotent side effects and accurate user messaging.

## 21. Error Classification at the Creation API

### 21.1. Business Conflict

Example:

~~~text
Unique email key belongs to another user.
~~~

The API may return HTTP 409 Conflict per HTTP design, yet never assume every backend 409 means the same thing. Map clear domain error codes.

### 21.2. Retry of the Same Request

If the unique key was already claimed by **the same `requestId`/payload**, return the prior execution's status once verified. This prevents creating two users after a timeout retry.

### 21.3. Throttling or Contention

LWT/transactions/conditional writes can hit throttling or contention. For transient errors, use bounded retries with backoff and jitter; never turn every conflict into infinite retries.

### 21.4. Unknown Outcomes

If the connection drops after the server received the request, the app must verify state via `requestId` or business key using an appropriately consistent read path.

Never assume timeout means "not created" and generate a brand-new `userId` to retry.

### 21.5. Security: Avoid Over-Disclosure

Returning "this email already exists" can let attackers enumerate accounts. On public endpoints, consider neutral messages, rate limiting, CAPTCHAs/anti-abuse controls, and email verification flows.

Still retain **storage-level unique enforcement**; obscuring error messages never replaces race-condition protection.

## 22. Backoff and Hot Keys Under Heavy Contention

### 22.1. Contention Is Not Randomly Distributed

During a flash sale, thousands of customers may try the same voucher code or seat. Even when the database enforces uniqueness properly, massive contention on one key causes:

- Very high conditional failure rates.
- Lock/transaction contention.
- Increased LWT rounds or transaction retries.
- Spiking p95/p99 latency.
- Throttling or hot partitions.

### 22.2. Do Not Retry Business Conflicts

If another user already owns username `alice`, retrying 100 times will not make `alice` available anytime soon. That is a **non-retryable business conflict**.

Conversely, throttling or network failures are retryable under a clear policy:

~~~text
maxAttempts
exponentialBackoff
jitter
overallDeadline
fallback/queue
~~~

### 22.3. Admission Control

Applications can:

- Limit concurrency per unique key within an instance to shed load.
- Coalesce duplicate `requestId`s.
- Queue/partition requests by business key to serialize workload.
- Rate-limit signup/reservation endpoints.

These optimizations help performance, yet **do not replace atomic conditions at the source** when multiple instances/workers or failovers exist.

### 22.4. Pre-Checks for UX

A GET checking username availability before submission gives fast UI feedback. However, state can change right after the GET. Only the atomic CREATE/CLAIM operation is authoritative.

### 22.5. Sharding and Hot Keys

If a unique claim sits on a specific partition, all contending requests hit that partition. Logically this is unavoidable for single-owner arbitration, though coalescing/rate-limiting upstream can reduce direct storage traffic.

Never split the same unique key across multiple independent shards letting each shard grant ownership independently; that defeats uniqueness itself.

## 23. Measurement and Monitoring

### 23.1. Metrics to Track

| Metric | Meaning |
|---|---|
| Create attempts/s | Rate of creation requests |
| Create successes/s | Entities actually created |
| Unique conflicts/s | Claims failing because an owner already exists |
| Same-request replays/s | Recognized idempotent retries |
| Conditional/LWT latency p50/p95/p99 | Cost of acquiring keys under contention |
| Transaction abort/conflict rate | Level of writer contention |
| Throttling rate | Load exceeding service capacity |
| Unknown outcome count | Timeouts requiring outcome verification |
| Orphan claim count | Claims without a valid owning entity |
| Claim–entity mismatch | Discrepancies between claims and user/profile records |
| Stale cleanup rejection | Stale releases blocked by owner/version checks |
| Replica/Region conflict metrics | Risk of split-authority decisions |

### 23.2. Do Not Just Count HTTP 409s

A rising conflict rate could mean:

- Many users picking the same popular username.
- A bot enumerating emails.
- Buggy client retries.
- Duplicate event delivery.
- A canonicalization change introducing collisions.
- An import job racing with the API.

Classify conflicts by root cause rather than blaming the database for every 409.

### 23.3. Periodic Reconciliation

If the system maintains two structures:

~~~text
IdentityClaim[K] -> U101
User[U101]      -> email K
~~~

a job can verify:

1. Does every ACTIVE claim point to an existing user?
2. Does every ACTIVE user hold the matching claim?
3. Do any two active users claim the same business key?
4. Are `requestId`/generation values aligned?
5. Are expired PENDING claims eligible for repair/compensation?

Reconciliation uncovers workflow bugs and repairs state; it must never be the sole safeguard preventing duplicates during live user transactions.

## 24. Testing Race Conditions Properly

### 24.1. Sequential Tests Are Not Enough

A test:

~~~text
CREATE K -> success
CREATE K -> duplicate
~~~

verifies handling of an **already-existing** record, not protection against **two simultaneous requests**.

### 24.2. Barrier to Start Two Writers Simultaneously

Conceptual Java/JUnit setup:

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

ExecutorService pool = Executors.newFixedThreadPool(2);
CyclicBarrier barrier = new CyclicBarrier(2);

Callable<CreateResult> contenderA = () -> {
    barrier.await();
    return service.createUser("T17", "an@example.com", "U101");
};

Callable<CreateResult> contenderB = () -> {
    barrier.await();
    return service.createUser("T17", "an@example.com", "U202");
};

Future<CreateResult> fa = pool.submit(contenderA);
Future<CreateResult> fb = pool.submit(contenderB);

CreateResult a = fa.get();
CreateResult b = fb.get();

// Assertion ideas:
// - Exactly one request returns CREATED.
// - The other receives BUSINESS_CONFLICT or another
//   contract-defined result.
// - Authoritative source read shows exactly one owner.

pool.shutdown();
~~~

This snippet focuses on creating contention, omitting full `service`/`CreateResult` classes, timeout tests, and error handling.

### 24.3. Verify Invariants at the Source

After both requests finish:

~~~text
Assert owner(K) is singular.
Assert one valid user owns K.
Assert zero orphan users / orphan claims.
~~~

If using DynamoDB, do not immediately query an eventual GSI to draw conclusions; read from the source with appropriate consistency.

### 24.4. Run Multiple Iterations and Escalate Contention

Races may not surface in a single run. Test:

- 2, 10, 100 writers on the same key.
- Many distinct keys to measure uncontended throughput.
- Writers across Regions/instances per supported topology.
- Batch imports running alongside live API traffic.
- Two writers with the same `requestId` vs. different `requestId`s.

### 24.5. Post-Commit Fault Injection

Simulate dropping the response after the database commits the claim. Client retries with the same `requestId`. Verify:

- No second user is created.
- Same owner/result is returned when intent matches.
- Emails/webhooks are not sent twice unintentionally.
- Newly created claim is not deleted by stale cleanup from an earlier attempt.

### 24.6. Testing Updates and Deletions

Scenarios:

~~~text
User A is changing email K1 -> K2.
User B concurrently registers K2.

User A soft-deletes and releases K1.
User B registers K1.
A's cleanup arrives late.
~~~

Results must honor owner/generation regardless of HTTP arrival order.

### 24.7. Multi-Region Testing

In multi-region setups, test two writers hitting two Regions simultaneously, sever replication if your test harness supports it, and check:

- Do both return local success?
- What is the state after convergence?
- Did an owner lose rights or get overwritten?
- Does the API claim stronger guarantees than the system actually provides?

Never assume single-Region tests prove global uniqueness.

## 25. Common Flawed Designs

| Flawed Design | Why It Fails | Right Approach |
|---|---|---|
| SELECT first, INSERT if missing | TOCTOU between read and write | Unique index / conditional create |
| Strong GET followed by plain INSERT | Two GETs can both see absent | Check and write must be atomic |
| Generate UUID `userId` and assume email is unique | UUID only makes user ID unique | Enforce constraint on `emailCanonical` |
| Unique only on email, forgetting tenant | Wrong business key scope | Compound/scoped unique key |
| Unique index on raw email differing from UI rules | `ALICE`/`alice` or Unicode collisions | Unified canonicalization and collation |
| Using DynamoDB GSI as a unique constraint | GSIs do not enforce uniqueness | Claim item with conditional Put/transaction |
| Plain Cassandra INSERT then read-back | INSERT upserts and can overwrite | LWT `IF NOT EXISTS` |
| Redis GET then SET | Races | `SET NX` for lock scope; durable source still enforces |
| Treating Redis lock TTL as permanent exclusivity | Lease can expire while stale writer runs | Fencing and atomic source conditions |
| Search before index | Search has refresh lag | Create-only / authoritative source |
| Elasticsearch `_create` with `_id` != business key | `_id` uniqueness doesn't protect email | Business-key ownership at source |
| Retrying timeout with a new `userId` | Can create a second record | Stable `requestId`/`entityId`, reconciliation |
| Reporting every duplicate as conflict | Might be a retry of the same request | Compare owner/`requestId`/payload |
| Reporting every duplicate as success | Masks conflicts with another user | Return success only when same intent confirmed |
| Claiming first then creating user in another call without recovery | Orphan claims | Same-scope transaction or saga/checkpoint |
| Unconditional delete in late cleanup | Can delete a new owner's claim | Compare-and-delete by owner/generation |
| Allowing two Regions to claim locally uncoordinated | Two successes before convergence | Home Region/consensus or conflict policy |
| Assuming DB transactions cover cache/email | External side effects sit outside scope | Outbox, idempotent workers |
| Running sequential tests and declaring zero races | No real contention | Concurrent barriers / fault injection |
| Treating rising 409s purely as DB errors | Can come from bots, retries, UX | Break down metrics by origin |

## 26. Practice Exercises

### Exercise 1. Trace a Schedule Causing a TOCTOU Bug

Two clients A/B both create `(tenantId=T17, username=alice)` using:

~~~text
if not exists(username):
    insert(user)
~~~

Tasks:

1. Draw an interleaving where both see username absent.
2. Explain why strongly consistent reads do not eliminate this race.
3. Replace the code with an atomic create-if-absent primitive.
4. State the allowed outcomes for A and B.

**Hint:** Condition and write must live inside one system-protected operation.

### Exercise 2. Per-Tenant Uniqueness

A platform receives three requests:

~~~text
R1: tenant=T17, username=alice, user=U1
R2: tenant=T88, username=alice, user=U2
R3: tenant=T17, username=alice, user=U3
~~~

1. Which requests can validly succeed together under per-tenant uniqueness?
2. Propose a MongoDB compound unique index.
3. Propose keys in DynamoDB `IdentityClaims`.
4. State the risk if uniqueness is enforced only on username.

### Exercise 3. MongoDB Duplicate Key

Collection `users` has a unique index on `(tenantId, emailCanonical)`. Two threads simultaneously insert documents with different `_id`s but the same email.

1. Can both commit successfully under the index constraint?
2. Why must error code E11000 be classified by which index triggered it?
3. If both requests share the same `requestId` due to a retry, why shouldn't you blindly return 409?
4. If canonicalization rules change, what must happen to existing data?

### Exercise 4. DynamoDB Conditional Put

Table `Users` uses `PK=userId`; `GSI=emailCanonical`. Two requests carry different `userId`s but the same email.

1. If using `PutItem IF attribute_not_exists(PK)` on `Users`, why can both still succeed?
2. Design `IdentityClaims` keyed by `(tenantId, emailCanonical)`.
3. Write the `ConditionExpression` for the claim `PutItem`.
4. If the claim succeeds but user insertion fails, how do you avoid orphan claims?
5. Propose `TransactWriteItems` and describe its scope limits.

### Exercise 5. Cassandra LWT

Schema:

~~~sql
CREATE TABLE usernames_by_tenant (
    tenant_id text,
    username_canonical text,
    user_id uuid,
    PRIMARY KEY ((tenant_id, username_canonical))
);
~~~

1. Why isn't a plain `INSERT` a create-if-absent?
2. Write `INSERT IF NOT EXISTS`.
3. If `[applied]=false`, does that guarantee another request won, or could this request itself have committed before a timeout?
4. Why doesn't an LWT claim automatically commit `user_by_id` in another partition?
5. In multi-DC setups, how must `SERIAL`/`LOCAL_SERIAL` be evaluated?

### Exercise 6. Expired Redis Lock

~~~text
t0: A SET lock K token-A NX PX 30000 -> success.
t31s: lock expires, B SET lock K token-B -> success.
t32s: A still running, writes to database.
t33s: B also writes to database.
~~~

1. Why doesn't a TTL lock guarantee durable uniqueness?
2. Why must A never unconditionally DEL the lock?
3. How do fencing tokens help if the database supports token comparison?
4. If the database has a unique index, how does that reinforce guarantees?

### Exercise 7. Elasticsearch Create-Only

Two documents:

~~~text
_id=U101, email=alice@example.com
_id=U202, email=alice@example.com
~~~

1. Does `PUT /users/_create/U101` stop `U202` from being created?
2. If you use email as `_id`, what is the uniqueness scope?
3. Why must rollover aliases / multiple concrete indices be considered?
4. Why is search-before-index unsafe?

### Exercise 8. Retry After Timeout

A client creates user U101 with `requestId` `REQ-778`. The database commits, the response is lost, and the client retries and gets duplicate key.

1. List three states that could cause the client to see a duplicate key.
2. Design an idempotency record.
3. When can success be returned?
4. When must conflict be returned?
5. What problem does `PayloadHash` help catch?

### Exercise 9. Changing Username and Late Cleanup

~~~text
U101 owns alice, generation=12.
U101 renames, releasing alice.
U202 claims alice, generation=13.
U101's cleanup worker arrives late.
~~~

1. Why does an unconditional `DELETE` of claim `alice` cause a bug?
2. Design a release condition based on owner/generation.
3. Propose a workflow when no transaction spans claim and profile.
4. Should restoring old user U101 automatically reclaim `alice`?

### Exercise 10. Multi-Region

Regions A and B both hold eventual replicas of the claims table. Two clients simultaneously register the same new email in both Regions before replication syncs.

1. Why are local conditional writes insufficient for global uniqueness?
2. Propose a home Region design with safe failover.
3. If eventual conflict resolution is accepted, what states might users experience?
4. What tests are required before claiming global uniqueness?

### Exercise 11. Non-Equality Uniqueness Invariants

A meeting room has bookings:

~~~text
B1: 10:00-11:00
B2: 10:30-11:30
~~~

1. Does `Unique(roomId, startTime)` stop B1 and B2 from coexisting?
2. Propose a fixed-slot model or an overlap-checking mechanism with appropriate isolation.
3. Why does checking room availability with GET then INSERTing a booking race?
4. With only a temporary distributed lock, what happens when the lease expires?

### Exercise 12. Load Test Design

A username creation endpoint has 100 clients racing for `alice`, plus 10,000 clients creating 10,000 distinct usernames.

Design a benchmark measuring:

- Final number of owners for `alice`.
- Rates of creation success, business conflict, and retries.
- p50/p95/p99 of conditional writes/LWT.
- Hot partitions and throttling.
- Count of orphan claims.
- Behavior on post-commit timeouts.
- Behavior on failover.

Explain why the test must verify both **safety invariants** and **recoverability**; high throughput alone never proves correctness.

## 27. Summary

**Unique-key creation contention** arises when multiple writers simultaneously believe they hold the right to create an as-yet-nonexistent business key. The classic bug is **TOCTOU**: reading to check first, then writing later without atomic protection.

Core design principles:

1. **Identify the exact key and uniqueness scope:** `userId`, `emailCanonical`, `(tenantId, username)`, per-partner `externalId`, or resource/slot.
2. **Place win–lose arbitration inside an atomic write:** MongoDB unique indexes; DynamoDB conditional `PutItem`/`TransactWriteItems`; Cassandra LWT `INSERT IF NOT EXISTS`; or equivalent authoritative primitives.
3. **Never rely on a prior GET as the sole guard:** Even strong reads can observe absent concurrently.
4. **Never confuse upsert with create-if-absent:** An unconditional upsert can overwrite owners.
5. **Distinguish single-item from multi-item:** Claiming a key may be atomic while creating a profile/booking elsewhere still risks partial commits without transactions or workflows.
6. **Handle retries and timeouts:** The same `requestId`/payload may have already succeeded; a duplicate does not always mean someone else won.
7. **Protect UPDATE, DELETE, and reuse too:** Releases must check owner/generation to avoid deleting a new owner's claim.
8. **Clarify Region/replica scope:** Uniqueness in one Region does not automatically mean global uniqueness under asynchronous active-active writes.
9. **Never treat cache/search as the authority:** Redis lock TTLs or search-before-index never substitute for authoritative datastore constraints.
10. **Test real contention:** Concurrent barriers, fault injection, retries, failover, and reconciliation are essential to uncover bugs.

The decisive question is not "Did I check that this key doesn't exist yet?", but **"Who has atomic authority to decide this request won ownership of the key — and how do retries, updates, deletes, and failovers continue honoring that decision?"**
