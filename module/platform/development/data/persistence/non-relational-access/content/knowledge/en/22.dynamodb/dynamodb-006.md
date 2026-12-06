# Conditional Writes and Update Expressions

## 1. Problem: Read-Then-Write Is Not an Atomic Condition

In Java systems using Amazon DynamoDB, requirements like "create order only if it does not exist yet", "change status only while still PENDING", "deduct inventory only if enough stock remains", or "never overwrite a newer version" come up constantly. An error-prone pattern is **reading data, checking in Java, then writing unconditionally**:

```text
Current stock = 1

Request A: GetItem -> quantity=1
Request B: GetItem -> quantity=1

Request A: PutItem/UpdateItem -> quantity=0
Request B: PutItem/UpdateItem -> quantity=0

Both requests report order placement success,
yet only one unit was in stock.
```

Even when `GetItem` uses a strongly consistent read, a window still exists between the read and write during which another request can modify the item. Adding `synchronized` in one JVM solves nothing when the application runs across multiple instances, threads, Lambdas, or Regions.

DynamoDB provides **conditional writes**: the condition is evaluated and the mutation is applied **atomically on the target item** within the operation's guarantee boundary. Combined with **update expressions**, Java can express:

```text
If item still has version=7 and quantity >= 1:
    quantity = quantity - 1
    version  = version + 1
Otherwise:
    do not apply mutation
```

This is the topic **"Conditional Writes and Update Expressions"** in the **DynamoDB** chapter, part of module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. The module explores Java accessing NoSQL document, key–value, wide-column, and graph models via MongoDB, Redis, Cassandra, and Neo4j while evaluating consistency, transactions, indexes, scaling, and error handling. DynamoDB adds the perspective of a **managed key–value/document NoSQL store**, where access is key-driven and conditions are expressed through API expressions rather than default SQL transactions.

After this lesson, you will be able to:

1. Distinguish `ConditionExpression` and `UpdateExpression` at the API level.
2. Perform conditional creation using `PutItem` + `attribute_not_exists`.
3. Use `SET`, `REMOVE`, `ADD`, and `DELETE` in update expressions.
4. Use `#name` and `:value` placeholders, `if_not_exists`, and `list_append` with accurate semantics.
5. Design CAS/versioning, inventory deduction, and state transitions preventing lost updates.
6. Use AWS SDK for Java 2.x, handling `ConditionalCheckFailedException` and timeouts with unknown outcomes.
7. Choose `TransactWriteItems` when invariants span multiple items.
8. Test races, idempotency, capacity, IAM, TTL, and real failure scenarios.

## 2. A DynamoDB Item and the Atomicity Boundary

Suppose table `Inventory` has partition key `sku` (String) and attributes:

```json
{
  "sku": "SKU-101",
  "quantity": 12,
  "version": 7,
  "status": "ACTIVE",
  "updatedAt": "2026-11-29T08:00:00Z",
  "tags": ["sale", "warehouse-a"]
}
```

DynamoDB organizes items by primary key. A table can have a single partition key or a composite key (**partition key + sort key**). Operations `PutItem`, `UpdateItem`, and `DeleteItem` target **one item identified by its full primary key**.

A conditional write guarantees that evaluating the condition and mutating that item form one atomic operation: if the condition fails, the mutation is not applied to the item.

However, it **does not** automatically update an order item in another table at the same time. Conditions inspect only the attributes of the targeted item (plus supported transactional semantics), and `UpdateItem`'s `ConditionExpression` cannot arbitrarily inspect other items across the table.

### 2.1. Three Distinct Logic Layers

| Layer | Question | Example |
| --- | --- | --- |
| **Key** | Which item is targeted? | `sku = SKU-101` |
| **ConditionExpression** | Is the write allowed? | `quantity >= :requested` |
| **UpdateExpression** | If allowed, what changes? | `SET quantity = quantity - :requested` |

All three must be designed together. If the key is wrong, a valid condition evaluated on the **wrong item** is still a bug—especially in shared multi-tenant tables.

### 2.2. Do Not Confuse Query Filters with Write Conditions

- `KeyConditionExpression` in `Query` filters by partition/sort key during reads.
- `FilterExpression` in `Query/Scan` filters results post-read, **not an atomic write condition**.
- `ConditionExpression` in `PutItem/UpdateItem/DeleteItem` is evaluated alongside the write to accept or reject the mutation.
- `UpdateExpression` specifies field mutations for `UpdateItem`.

Never run a `Query` returning a matching item and treat a subsequent unconditional `UpdateItem` as protected by that filter.

## 3. Conditional Writes: Three Write APIs and Condition Behavior

| API | Without Condition | With Condition |
| --- | --- | --- |
| `PutItem` | Writes entire item; same key can replace old item | Replaces/creates only if condition holds |
| `UpdateItem` | Updates attributes; can **upsert** a non-existent item | Updates only if condition holds |
| `DeleteItem` | Deletes item by key; absent item is not automatically an error | Deletes only if condition holds |
| `ConditionCheck` inside transaction | Not a standalone mutation API | Checks an item inside `TransactWriteItems` |

A common mistake is assuming `PutItem` equals SQL create-only `INSERT`. In reality, **an unconditional PutItem can replace the entire item at that key**, dropping old attributes omitted from the request. Likewise, an unconditional `UpdateItem` can create a brand-new item containing only the updated attributes.

### 3.1. Create Only When Key Does Not Exist

```text
PutItem:
  Key = SKU-101
  ConditionExpression = attribute_not_exists(#pk)
```

When an item with that key already exists, the condition fails and DynamoDB rejects the PutItem.

With a composite primary key, `PutItem` still targets one item by both partition and sort key. `attribute_not_exists(pk)` evaluates on that specific item; supply the **full key** and understand the real uniqueness scope.

### 3.2. Update Only When Item Already Exists

```text
UpdateItem:
  Key = SKU-101
  ConditionExpression = attribute_exists(#pk)
  UpdateExpression = SET #name = :name
```

This condition protects "update-existing" use cases, preventing accidental creation of partial items when the key is missing.

### 3.3. Delete Only in an Expected State

```text
DeleteItem:
  Key = ORDER#701
  ConditionExpression =
    attribute_exists(#pk) AND #status = :cancelled
```

Deletion succeeds only while the item exists and holds the expected status. If two requests race to change status, the condition is evaluated as the write applies, not against a stale `GetItem`.

## 4. What Can `ConditionExpression` Express?

DynamoDB supports attribute checks and logical predicates via expression syntax.

Common building blocks:

| Expression | Meaning |
| --- | --- |
| `attribute_exists(#a)` | Does the attribute exist on the item? |
| `attribute_not_exists(#a)` | Does the attribute not exist? |
| `#a = :v`, `#a <> :v` | Equal / not equal |
| `#a < :v`, `#a <= :v`, `#a > :v`, `#a >= :v` | Comparisons for supported types |
| `#a BETWEEN :low AND :high` | Within inclusive range |
| `#a IN (:v1, :v2)` | Member of enumerated values |
| `begins_with(#a, :prefix)` | String/binary starts with prefix |
| `contains(#a, :member)` | Checks containment per supported type |
| `attribute_type(#a, :type)` | Checks DynamoDB attribute type |
| `size(#a)` | Size per supported type |
| `AND`, `OR`, `NOT`, `(...)` | Logical combinations |

Example:

```text
attribute_exists(#pk)
AND #status = :pending
AND #version = :expected
AND #quantity >= :requested
```

### 4.1. Conditions Are Not an Arbitrary Query Language

A write's `ConditionExpression` inspects only the targeted item. You cannot write an `UpdateItem` condition asserting "no order across any partition shares this email" via an implicit scan.

For cross-item uniqueness, design a dedicated guard/index item with conditional puts, or use a transaction when multiple items must update atomically.

### 4.2. Understand Missing Attributes

`#quantity >= :requested` evaluates false if quantity does not exist yet or has an incompatible type. To require a fully initialized item, explicitly add:

```text
attribute_exists(#pk)
AND attribute_exists(#quantity)
AND #quantity >= :requested
```

Type/schema constraints should be validated and enforced independently rather than relying on a comparison operator as a full schema validator.

### 4.3. `attribute_exists` Differs from `attribute_type(..., NULL)`

In DynamoDB, an attribute can hold type `NULL`. In that state:

- The attribute **exists** in the item document.
- Its value has DynamoDB type `NULL`.
- `attribute_not_exists(attribute)` does not mean "value equals NULL".

Do not carry Cassandra CQL `null` semantics (which often write cell tombstones/deletes) into DynamoDB. To drop an attribute completely, use `REMOVE` in an update expression.

## 5. Expression Attribute Names and Values: Avoiding Syntax Pitfalls

DynamoDB expressions use two placeholder forms:

- `#alias` maps to an **attribute name** in `ExpressionAttributeNames`.
- `:placeholder` maps to an **`AttributeValue`** in `ExpressionAttributeValues`.

Example:

```text
Expression:
  #status = :pending AND #v = :version

ExpressionAttributeNames:
  "#status" -> "status"
  "#v"      -> "version"

ExpressionAttributeValues:
  ":pending" -> {"S":"PENDING"}
  ":version" -> {"N":"7"}
```

### 5.1. Why Use `#name` Aliases?

- Many common words clash with **reserved words** in the expression grammar.
- Attribute names containing special characters, dots, or hyphens require aliasing.
- Nested attribute paths have specific syntax; aliases prevent ambiguity.
- Keeps conventions uniform for code generation and query review.

For example, `status` is a reserved keyword in expression contexts; always aliasing to `#status` avoids errors and eases refactoring.

### 5.2. Never Concatenate Values Directly from Input

Never build expressions like:

```java
String condition =
    "sku = '" + request.sku() + "' AND status = 'PENDING'";
```

DynamoDB expressions do not use SQL string literals anyway, and concatenating user input still causes syntax failures, ambiguity, and loss of control. Always use typed key maps and `ExpressionAttributeValues`.

### 5.3. Dynamic Attribute Names Must Be Whitelisted

Attribute name placeholders pass names into expressions, **they do not authorize editing those fields**. If an HTTP body passes `"field":"version"`, clients must never be allowed to overwrite version merely because the code aliases `#field`.

Maintain a **mutable-field allowlist**, enforcing tenant/role authorization and validation before building update expressions.

## 6. AWS SDK for Java 2.x: Creating `DynamoDbClient`

Example using SDK v2 package `software.amazon.awssdk.services.dynamodb`:

```java
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;

public final class DynamoClients {
    public static DynamoDbClient create() {
        return DynamoDbClient.builder()
            .region(Region.AP_SOUTHEAST_1)
            .build();
    }
}
```

This snippet uses an example Region; production configures Region from environment settings. The SDK uses the **default credentials provider chain** when no explicit provider is passed; prefer IAM roles/workload identity or secure credential sources, never hardcoded access keys.

Manage `DynamoDbClient` for the application lifecycle, sharing across requests as appropriate and closing on shutdown:

```java
try (DynamoDbClient client = DynamoClients.create()) {
    // Run PutItem/UpdateItem examples.
}
```

In Spring Boot applications, register the client as a singleton bean rather than creating one per HTTP request.

### 6.1. Building `AttributeValue`

```java
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;

AttributeValue sku = AttributeValue.builder()
    .s("SKU-101")
    .build();

AttributeValue quantity = AttributeValue.builder()
    .n("12")
    .build();

AttributeValue active = AttributeValue.builder()
    .bool(true)
    .build();
```

DynamoDB represents Numbers in the SDK using **decimal strings**, not raw Java `double`. For money/decimals needing exact precision, use `BigDecimal` with fixed currency/scale rules or store integer minor units.

## 7. Conditional Item Creation with `PutItem`

When true create-only semantics are needed, add `ConditionExpression`.

```java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.PutItemRequest;
import software.amazon.awssdk.services.dynamodb.model.ConditionalCheckFailedException;

public final class InventoryCreate {
    private static AttributeValue s(String x) {
        return AttributeValue.builder().s(x).build();
    }

    private static AttributeValue n(long x) {
        return AttributeValue.builder()
            .n(Long.toString(x))
            .build();
    }

    public static boolean createIfMissing(
        DynamoDbClient db,
        String sku,
        long initialQuantity
    ) {
        if (sku == null || sku.isBlank() || initialQuantity < 0) {
            throw new IllegalArgumentException("Invalid inventory input");
        }

        PutItemRequest request = PutItemRequest.builder()
            .tableName("Inventory")
            .item(Map.of(
                "sku", s(sku),
                "quantity", n(initialQuantity),
                "version", n(1),
                "status", s("ACTIVE")
            ))
            .conditionExpression(
                "attribute_not_exists(#pk)"
            )
            .expressionAttributeNames(
                Map.of("#pk", "sku")
            )
            .build();

        try {
            db.putItem(request);
            return true;
        } catch (ConditionalCheckFailedException e) {
            return false; // Item at this key already exists.
        }
    }
}
```

### 7.1. Why Not `GetItem` Then `PutItem`?

```java
// Anti-pattern:
if (!exists(sku)) {
    db.putItem(unconditionalCreate);
}
```

Two concurrent requests can both observe absence and both issue puts. With the same primary key, the second request silently overwrites the first without raising a duplicate-key error.

`attribute_not_exists(#pk)` is checked on the write path alongside the mutation, eliminating that single-key race.

### 7.2. What Does Returning `false` Mean?

Catching **specifically** `ConditionalCheckFailedException` and returning false fits create-only semantics. Yet if `db.putItem` throws a network timeout/5xx without a decisive answer, **never return false as though the key definitely already existed**. Classify unknown outcomes and reconcile.

### 7.3. Existing Item Does Not Prove Same Business Intent

If a create-only retry runs after the first attempt committed while its response was lost, the retry gets condition failed. That could stem either from the initial attempt or from another client claiming the same key. When business rules require once-only intent tracking, persist an `operationId`/payload fingerprint instead of assuming key existence means your intent succeeded.

## 8. `UpdateExpression`: Four Action Clauses

`UpdateItem` uses `UpdateExpression` to modify a subset of attributes on an item:

| Clause | Behavior | Example |
| --- | --- | --- |
| **SET** | Assign/compute attribute values | `SET #price = :price` |
| **REMOVE** | Delete attributes or list elements | `REMOVE #legacy` |
| **ADD** | Increment numbers or insert into a set | `ADD #views :one` |
| **DELETE** | Remove elements from a **set** | `DELETE #tags :removeTags` |

One expression can combine multiple clause types, each clause type appearing at most once per expression; within a clause, comma-separate multiple actions. Avoid overlapping document paths that conflict.

Example:

```text
SET #status = :active, #updatedAt = :now
REMOVE #legacyFlag
ADD #views :one
DELETE #tags :oldTags
```

These are four distinct mutation actions. **DELETE inside UpdateExpression does not delete the item**; it removes members from a set. To delete an item, use `DeleteItem`; to delete an attribute, use `REMOVE`.

### 8.1. `UpdateItem` Can Upsert

```text
Key = sku=SKU-404
UpdateExpression = SET #name = :name
No ConditionExpression
```

If the item does not exist yet, DynamoDB creates a new item containing only the key and the set attribute. This produces a **partial item** if the domain expects quantity/version when only name was patched.

When business rules require modifying only existing records, add `attribute_exists(#pk)`.

### 8.2. `UpdateItem` Is Not Full Entity Replacement

Unlike `PutItem` which replaces the whole item, `UpdateItem` touches only paths named in the expression. That makes it ideal for PATCH semantics in Java applications so unrelated attributes are preserved.

Even so, partial updates **do not automatically prevent lost updates on the same field**, so version/expected-state conditions remain necessary under concurrency.

## 9. `SET`: Assignment, Arithmetic, and Conditional Initialization

Common valid examples:

```text
SET #name = :name

SET #quantity = #quantity - :qty

SET #viewCount = if_not_exists(#viewCount, :zero) + :one

SET #profile.#city = :city

SET #tags = list_append(if_not_exists(#tags, :emptyList), :newTags)
```

### 9.1. `if_not_exists` Only Computes a Value During Update

`if_not_exists(path, value)` evaluates to the existing value if the attribute path exists, otherwise the fallback. It **is not a ConditionExpression** and never rejects writes.

```text
SET #count = if_not_exists(#count, :zero) + :one
```

If count is absent, it starts from 0 and increments to 1. If count already exists, it adds 1 to the current value.

Verify types: if `count` holds a String, arithmetic does not become valid just because a fallback was supplied.

### 9.2. Arithmetic on the Same Item Is Atomic

```text
SET #quantity = #quantity - :qty
```

This is a **single server-side mutation** rather than Java running `GetItem` then writing a computed number. Paired with condition `#quantity >= :qty`, it prevents negative inventory across competing requests.

### 9.3. `list_append` Differs from Set Addition

`list_append(list1, list2)` concatenates **Lists** in order. Duplicate elements remain duplicated in a List. A DynamoDB String Set disallows duplicates by set semantics, and adding to a set uses `ADD` with a set value.

If a list grows without bound, account for the item size limit and consider another query model; appending to a list is not an unbounded durable message queue.

### 9.4. Nested Map Updates

```text
SET #profile.#city = :city
```

Parent map structures must exist in the path; do not assume DynamoDB creates arbitrary missing intermediate maps automatically. When parent maps might be absent, create the parent map first or structure update expressions appropriately to avoid validation errors.

## 10. `ADD`: Counters and DynamoDB Sets

`ADD` increments Number values or adds elements to sets per supported semantics. Example:

```text
ADD #viewCount :one
```

If count does not exist yet, Number ADD treats the initial value as 0. If the item itself does not exist, the command can **create the item** unless a condition prevents upserts.

Adding tags to a string set:

```text
ADD #labels :newLabels
```

Where `:newLabels` is a DynamoDB String Set:

```java
AttributeValue labels = AttributeValue.builder()
    .ss("hot", "featured")
    .build();
```

Never use `ADD` to append elements to a DynamoDB List; Lists use `SET` with indexes or `list_append`.

### 10.1. Limitations of `ADD`

`ADD` applies only to Number and set types within DynamoDB constraints, and supports **top-level attributes only**. Do not write `ADD #profile.#visits :one` on a nested map path; for nested numeric counters, use `SET` with arithmetic on a valid path.

Do not use `ADD` when the item exceeds size limits or with empty sets; DynamoDB disallows storing empty sets.

### 10.2. Atomic Counters Do Not Solve Timeout Retries

`ADD #views :one` prevents lost increments between two concurrent clients, yet if the write succeeds, its ACK is lost, and Java retries, the counter increments **twice for a single business intent**.

Command atomicity and **business-operation idempotency** are separate concerns.

## 11. `REMOVE`, `DELETE`, and the `NULL` Type

### 11.1. Deleting Attributes with `REMOVE`

```text
REMOVE #legacyFlag
```

After the mutation, the attribute is gone from the item. `attribute_not_exists(#legacyFlag)` can subsequently assert its absence in another write.

### 11.2. Removing Set Elements with `DELETE`

```text
DELETE #labels :oldLabels
```

`:oldLabels` must have a compatible set type (e.g., String Set). This is not `DeleteItem`, and cannot delete a String, Map, or List attribute.

### 11.3. Removing List Elements by Index Can Shift Indexes

```text
REMOVE #items[2]
```

Removing a List element by index shifts remaining element positions. If clients A and B delete by previously read indexes concurrently, one risks deleting **the wrong logical entry**. For collections of entities with IDs, modeling one item per entry or a map keyed by ID is usually safer than arbitrary list indexes.

### 11.4. `NULL` Differs from an Absent Attribute

DynamoDB supports `AttributeValue` of type `NULL`:

```java
AttributeValue explicitNull = AttributeValue.builder()
    .nul(true)
    .build();
```

In DynamoDB, storing `NULL` **is not** deleting an attribute. Distinguish:

| Intent | Representation |
| --- | --- |
| Field omitted in PATCH | Emit no update for the field |
| Field deleted | `REMOVE #field` |
| Field present with NULL type | `SET #field = :typedNull` |
| Item deleted | `DeleteItem` |

This distinction matters when coming from MongoDB (BSON Null vs `$unset`), Cassandra (null mutations creating tombstones), and Redis (key expiry/deletion).

## 12. Combining Conditions and Updates for Safe Stock Deduction

Here is the core use case:

> Deduct `requested` units of SKU-101 only when the item exists, status is ACTIVE, stock is sufficient, and version matches; increment version simultaneously to guard against concurrent updates.

Pseudo-expression style:

```text
Key:
  sku = SKU-101

ConditionExpression:
  attribute_exists(#pk)
  AND #status = :active
  AND #quantity >= :qty
  AND #version = :expected

UpdateExpression:
  SET #quantity = #quantity - :qty,
      #version = #version + :one,
      #updatedAt = :now
```

Evaluating the condition and mutating attributes on **the same item** is atomic. Two requests both sending expectedVersion=7 cannot both succeed if they contend on that item and the winner bumps version.

Note however:

- If initial quantity=10 and two requests both send `expectedVersion=7`, only one succeeds. That is optimistic concurrency, not a natural cap on distinct buyers.
- If the system allows concurrent deductions without reading version first, condition `quantity >= :qty` with atomic decrement plus order-ID idempotency may suffice.
- The condition does not inspect a **separate Order item** unless wrapped in a transaction. Independent stock updates and order creation can diverge without a workflow.

### 12.1. SDK v2: Complete `UpdateItem` Request

```java
import java.time.Instant;
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.ReturnValue;
import software.amazon.awssdk.services.dynamodb.model.UpdateItemRequest;
import software.amazon.awssdk.services.dynamodb.model.UpdateItemResponse;

public final class StockUpdates {
    static AttributeValue s(String value) {
        return AttributeValue.builder().s(value).build();
    }

    static AttributeValue n(long value) {
        return AttributeValue.builder()
            .n(Long.toString(value)).build();
    }

    public static UpdateItemResponse reserve(
        DynamoDbClient db,
        String sku,
        long quantity,
        long expectedVersion
    ) {
        if (sku == null || sku.isBlank()
                || quantity <= 0 || expectedVersion < 0) {
            throw new IllegalArgumentException("Invalid request");
        }

        UpdateItemRequest request = UpdateItemRequest.builder()
            .tableName("Inventory")
            .key(Map.of("sku", s(sku)))
            .conditionExpression(
                "attribute_exists(#pk) " +
                "AND #status = :active " +
                "AND #quantity >= :qty " +
                "AND #version = :expected"
            )
            .updateExpression(
                "SET #quantity = #quantity - :qty, " +
                "#version = #version + :one, " +
                "#updatedAt = :now"
            )
            .expressionAttributeNames(Map.of(
                "#pk", "sku",
                "#status", "status",
                "#quantity", "quantity",
                "#version", "version",
                "#updatedAt", "updatedAt"
            ))
            .expressionAttributeValues(Map.of(
                ":active", s("ACTIVE"),
                ":qty", n(quantity),
                ":expected", n(expectedVersion),
                ":one", n(1),
                ":now", s(Instant.now().toString())
            ))
            .returnValues(ReturnValue.ALL_NEW)
            .build();

        return db.updateItem(request);
    }
}
```

Here the client-generated timestamp only populates metadata `updatedAt`; never use Java system clocks in place of optimistic versions/conditions. If multiple clients need authoritative deadlines/sequences, define an authoritative clock and versioning scheme.

### 12.2. Reading Back Updated Values from the Response

```java
UpdateItemResponse response = StockUpdates.reserve(
    db, "SKU-101", 2, 7
);

long quantityAfter = Long.parseLong(
    response.attributes().get("quantity").n()
);

long versionAfter = Long.parseLong(
    response.attributes().get("version").n()
);
```

`ReturnValue.ALL_NEW` requests the full item post-update. To shrink returned data, use `UPDATED_NEW` for modified attributes only, or `NONE` when readback is unnecessary; never assume response attributes exist without setting returnValues.

Never follow up with an eventually consistent `GetItem` and treat its result as stronger evidence than the mutation response.

## 13. Properly Understanding `ConditionalCheckFailedException`

When the condition fails, DynamoDB leaves the item unchanged and raises a conditional failure:

```java
import software.amazon.awssdk.services.dynamodb.model
    .ConditionalCheckFailedException;

try {
    db.updateItem(request);
} catch (ConditionalCheckFailedException failed) {
    // Mutation condition did not hold.
    // Not a connection loss or timeout error.
}
```

Business-wise, an expression:

```text
attribute_exists(#pk)
AND #status = :active
AND #quantity >= :qty
AND #version = :expected
```

can fail for **several reasons**:

- The item does not exist.
- Status is not ACTIVE.
- Quantity is insufficient.
- Version was already updated by another request.
- Item schema differs from assumptions.
- An attribute was removed or holds an unexpected type.

`ConditionalCheckFailedException` proves only that **the entire condition evaluated false**, without identifying which clause failed.

### 13.1. Do Not Guess the Reason from `AND` Clause Order

```text
attribute_exists(#pk) AND #quantity >= :qty
```

DynamoDB does not promise short-circuit evaluation producing a "first failing clause error code" for Java. Never map failures to `NOT_FOUND` just because `attribute_exists` appears first, or `OUT_OF_STOCK` because quantity came first.

Choose among:

1. Returning a generic **409 Conflict** if the domain permits.
2. Performing a follow-up read for UX details, noting state may have moved again immediately afterward.
3. Separating business outcomes via data model/protocol design.
4. Inspecting old item attributes when API-supported and security-permitted.

### 13.2. Re-Reading After a Condition Failure Still Has Races

Flow:

```text
T1: UpdateItem fails due to version mismatch
T2: Another writer deletes the item
T3: Java GetItem observes item absent
```

At T1 the failure may have been version mismatch, while at T3 the item is gone. Follow-up GetItem shows **current state under its read consistency**, not guaranteed proof of what caused the failure at T1.

### 13.3. Condition Failure Differs from Post-Send Timeout

Receiving `ConditionalCheckFailedException` for the target item confirms the condition failed and that specific mutation did not apply. On a client network timeout, however, you cannot be sure the server did not execute it. Map these two failure modes to distinct states.

## 14. Returning the Old Item on Condition Failure

DynamoDB supports `ReturnValuesOnConditionCheckFailure` on applicable APIs to request the existing item when a condition fails:

```java
import software.amazon.awssdk.services.dynamodb.model
    .ReturnValuesOnConditionCheckFailure;

UpdateItemRequest request = UpdateItemRequest.builder()
    .tableName("Inventory")
    .key(Map.of(
        "sku", AttributeValue.builder().s("SKU-101").build()
    ))
    .updateExpression("SET #name = :newName")
    .conditionExpression("#version = :expected")
    .expressionAttributeNames(Map.of(
        "#name", "name",
        "#version", "version"
    ))
    .expressionAttributeValues(Map.of(
        ":newName", AttributeValue.builder().s("Navy shirt").build(),
        ":expected", AttributeValue.builder().n("7").build()
    ))
    .returnValuesOnConditionCheckFailure(
        ReturnValuesOnConditionCheckFailure.ALL_OLD
    )
    .build();
```

When the condition fails, the exception response can carry the item at evaluation time per API/capability rules. This avoids an extra GetItem round-trip just to inspect stale values on conflict.

### 14.1. An Item Is Not Always Returned

- The option must be explicitly enabled on the request.
- Returned data depends on item presence and API/SDK support.
- IAM permissions and read authorization policies must permit seeing that data.
- Items holding PII, credential metadata, or sensitive attributes must never be leaked raw in HTTP responses.
- Never treat item data inside the exception as proof that a prior command **with the same operation ID** was the one that committed.

### 14.2. Failure `ALL_OLD` vs Success `ALL_NEW`

| Parameter | When Used | Purpose |
| --- | --- | --- |
| `ReturnValues.ALL_NEW` | Update succeeds | Get full item state after mutation |
| `ReturnValues.UPDATED_NEW` | Update succeeds | Get only modified attributes |
| `ReturnValues.ALL_OLD` | Supported APIs, on success | Return pre-mutation item per operation |
| `ReturnValuesOnConditionCheckFailure.ALL_OLD` | Condition fails | Inspect old item where API supports |

Do not expect `ReturnValues.ALL_NEW` to return "post-write" data on a failed condition, because no write occurred.

## 15. Version CAS: Preventing Lost Updates on an Item

An order state:

```json
{
  "PK": "ORDER#701",
  "SK": "META",
  "status": "PENDING",
  "version": 7,
  "totalMinor": 199500,
  "currency": "VND"
}
```

Two requests both read version=7. Request A wants `PAID`, request B wants `CANCELLED`. If the update only runs:

```text
SET #status = :status
```

then the later write overwrites the earlier status.

A CAS update:

```text
ConditionExpression:
  attribute_exists(#pk)
  AND #version = :expected
  AND #status = :pending

UpdateExpression:
  SET #status = :paid,
      #version = #version + :one
```

Only one request can win version 7. The losing request receives a conflict and must re-read and decide its next business step.

### 15.1. Never Let Clients Pick Arbitrary New Versions

Versions should be controlled by the application source, incremented conditionally:

```text
expectedVersion = 7
newVersion = 8
```

Never let HTTP requests send `SET version=999999` directly; allowing arbitrary version jumps breaks optimistic locking.

Prefer:

```text
SET #version = #version + :one
```

guarded by `#version = :expected`, instead of clients passing raw next values. Define Number bounds and a migration policy when legacy items lack a version attribute.

### 15.2. ABA Problem When Deleting and Recreating the Same Key

```text
ORDER#701 status=PENDING, version=7
-> status=PAID, version=8
-> DELETE ORDER#701
-> CREATE ORDER#701 status=PENDING, version=7
```

A stale client carrying expectedVersion=7 can confuse two distinct lifecycles unless a creation/generation identity exists or key reuse is prohibited.

If business IDs can be recreated, add an immutable `generationId` per lifecycle and check both generation+version, or use tombstones/ledgers to guard recreation.

### 15.3. Version CAS and Idempotency Answer Different Questions

- Version: "Did anyone modify this item since I read it?"
- Operation ID: "Has **this specific intent** already been applied?"

After a timeout, retrying CAS version 7 can fail condition checks because **the first attempt itself** already bumped version to 8. Never return a definitive conflict until verifying which operation won.

## 16. Conditional State Transitions (State Machine)

An order has valid transitions:

```mermaid
flowchart LR
    P["PENDING"] -->|Confirm| C["CONFIRMED"]
    P -->|Cancel| X["CANCELLED"]
    C -->|Ship| S["SHIPPED"]
    S -->|Deliver| D["DELIVERED"]
```

Never let clients mutate status arbitrarily:

```text
SET #status = :delivered
```

For a `deliver` command, the condition must state the **valid precondition**:

```text
ConditionExpression:
  attribute_exists(#pk)
  AND #status = :shipped
  AND #version = :expected

UpdateExpression:
  SET #status = :delivered,
      #version = #version + :one,
      #deliveredAt = :now
```

If the user already cancelled, the transition is rejected. If another worker already delivered, a retry must determine whether it carries the same operation ID.

### 16.1. Why Conditions Should Tie to Domain Semantics

Different business commands require different preconditions. `attribute_exists` only blocks creating missing items—**it does not block SHIPPED from reverting to PENDING**.

- Confirm: PENDING → CONFIRMED.
- Cancel: PENDING → CANCELLED, or another policy once CONFIRMED.
- Ship: CONFIRMED → SHIPPED.
- Deliver: SHIPPED → DELIVERED.

Enforce preconditions directly on the **write request** to avoid command races.

### 16.2. Mutating Multiple Fields on One Item Is Atomic

A single `UpdateItem` can run:

```text
SET #status = :shipped,
    #shippedAt = :now,
    #version = #version + :one
REMOVE #temporaryHold
```

When the condition passes, all mutations belong to the same item write. You do not need three separate requests that risk intermediate states (status SHIPPED without shippedAt).

This is a major advantage of update expressions when an aggregate fits **inside one item**.

## 17. Designing Idempotency for Retryable Writes

Two concepts often get mixed up:

- **Atomicity:** a single write checks conditions and mutates the item without concurrent writes interleaving.
- **Idempotency:** resending the same intent applies no extra side effects, even after timeouts or failovers.

Example:

```text
Request op-701: reserve 2 units
DynamoDB UpdateItem succeeds
HTTP/TCP response lost
Gateway retries same request
```

If the update is only:

```text
SET #quantity = #quantity - :two
Condition: #quantity >= :two
```

then the retry will deduct 2 more units whenever stock remains sufficient.

### 17.1. Limitations of a Single `lastOperationId` Marker

You could store on the item:

```text
Condition:
  attribute_not_exists(#lastOp)
  OR #lastOp <> :operationId

Update:
  SET #quantity = #quantity - :two,
      #lastOp = :operationId
```

This checks only the **most recent operation**, failing when another operation interleaves:

```text
op-701 applied
op-702 applied, overwrites lastOp
op-701 retried
-> lastOp is now op-702, so check lets op-701 run again
```

Use a single last-operation marker only when the domain strictly guarantees no concurrent operations within the retry window and that invariant is proven. Most APIs need stronger tracking.

### 17.2. Ledger Keyed by Operation ID

A pattern:

```text
Inventory:
  sku          = SKU-101
  quantity     = 10
  version      = 8

OperationLog:
  operationId  = op-701
  requestHash  = sha256(canonical request)
  outcome      = APPLIED
  sku          = SKU-101
  quantity     = 2
  stockVersion = 8
  createdAt    = ...
```

On retry:

1. Reuse the **same operationId**.
2. If the ledger entry exists, verify the request hash and return the prior result instead of re-applying.
3. If absent, execute reserve + ledger insert **atomically** via an appropriate transaction.
4. On timeout, query the ledger with appropriate consistency, returning `UNKNOWN` if still unverified.
5. Set ledger retention longer than the retry/reconciliation window.

Crucial point: executing reserve **first** and writing the ledger afterward as two separate writes leaves a gap where crashes lose proof. Use a transaction or a proven single-item model.

### 17.3. Never Replace Operation ID with Request Hash

Two legitimate intents can have identical payloads (ordering 1 unit of SKU-101 twice). Hashing only the payload as the idempotency key erroneously merges two distinct orders. Operation ID identifies **one unique intent**, while payload hash detects reusing the same ID with altered parameters.

## 18. `TransactWriteItems`: When Conditions and Updates Span Multiple Items

DynamoDB supports transactional write actions in `TransactWriteItems`: `Put`, `Update`, `Delete`, and `ConditionCheck`. A transaction can span multiple items/tables within **the same account and Region** per API limits.

Suppose you must simultaneously:

- Deduct stock on `Inventory/SKU-101` if sufficient.
- Create `OperationLog/op-701` if absent.

```mermaid
flowchart TD
    REQ["Reserve op-701"] --> TX["TransactWriteItems"]
    TX --> C1["Update Inventory, condition quantity>=2"]
    TX --> C2["Put OperationLog, condition missing"]
    C1 --> DEC{"All conditions valid?"}
    C2 --> DEC
    DEC -->|Yes| ALL["Commit both changes"]
    DEC -->|No| NONE["Transaction canceled, no partial commit"]
```

### 18.1. AWS SDK for Java 2.x Example

```java
import java.util.List;
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.Put;
import software.amazon.awssdk.services.dynamodb.model.Update;
import software.amazon.awssdk.services.dynamodb.model.TransactWriteItem;
import software.amazon.awssdk.services.dynamodb.model.TransactWriteItemsRequest;

static AttributeValue s(String value) {
    return AttributeValue.builder().s(value).build();
}

static AttributeValue n(long value) {
    return AttributeValue.builder().n(Long.toString(value)).build();
}

public static void reserveWithLedger(
    DynamoDbClient db,
    String operationId,
    String sku,
    long qty,
    String requestHash,
    String nowIsoUtc
) {
    if (qty <= 0) {
        throw new IllegalArgumentException("qty must be positive");
    }

    Update stock = Update.builder()
        .tableName("Inventory")
        .key(Map.of("sku", s(sku)))
        .conditionExpression(
            "attribute_exists(#pk) " +
            "AND #quantity >= :qty"
        )
        .updateExpression(
            "SET #quantity = #quantity - :qty, " +
            "#version = if_not_exists(#version, :zero) + :one"
        )
        .expressionAttributeNames(Map.of(
            "#pk", "sku",
            "#quantity", "quantity",
            "#version", "version"
        ))
        .expressionAttributeValues(Map.of(
            ":qty", n(qty),
            ":zero", n(0),
            ":one", n(1)
        ))
        .build();

    Put ledger = Put.builder()
        .tableName("OperationLog")
        .item(Map.of(
            "operationId", s(operationId),
            "sku", s(sku),
            "requestHash", s(requestHash),
            "quantity", n(qty),
            "outcome", s("APPLIED"),
            "createdAt", s(nowIsoUtc)
        ))
        .conditionExpression(
            "attribute_not_exists(#op)"
        )
        .expressionAttributeNames(Map.of(
            "#op", "operationId"
        ))
        .build();

    TransactWriteItemsRequest transaction =
        TransactWriteItemsRequest.builder()
            .transactItems(
                TransactWriteItem.builder()
                    .update(stock).build(),
                TransactWriteItem.builder()
                    .put(ledger).build()
            )
            .clientRequestToken(operationId)
            .build();

    db.transactWriteItems(transaction);
}
```

**Assumptions:** tables `Inventory` (key `sku`) and `OperationLog` (key `operationId`) exist, and operationId meets `ClientRequestToken` constraints. `nowIsoUtc` and `requestHash` must remain **stable across retries** of one intent; never generate a fresh timestamp on retry and resend an old token with a changed payload.

This snippet illustrates design only, omitting exception mapping, exhaustive validation, quota/region setup, retry/reconciliation, and schema migrations.

### 18.2. What If the Transaction Succeeded and the ACK Was Lost?

Within `ClientRequestToken`'s idempotency window, retrying **with the same token and identical parameters** uses TransactWriteItems' built-in deduplication. Reusing a token with changed parameters inside the window can return `IdempotentParameterMismatch`.

Outside the supported window, the token provides no permanent guarantee. The `OperationLog` item remains the durable proof for reconciliation, with proper retention and `attribute_not_exists` guarding.

### 18.3. Two Actions Cannot Target the Same Item in One Transaction

`TransactWriteItems` restricts targeting **the same item** with two separate actions (e.g., `ConditionCheck` and `Update`) in one transaction. To check and update the inventory item, place `ConditionExpression` directly inside that `Update` action as shown.

Actions on **distinct items** can belong to the same transaction within API limits.

### 18.4. Never Mistake a Transaction for the Entire World

`TransactWriteItems` does not cover Redis, MongoDB, Cassandra, Neo4j, or an HTTP email provider. Nor does it make cross-Region global-table replication a single global ACID transaction. Always evaluate failure modes beyond one Region/account.

## 19. Transaction Limits, Contention, and Cancellations

DynamoDB transactions impose API limits on action/item count, total request/data size, and cross-account/cross-Region boundaries. Currently, `TransactWriteItems` supports up to **100 actions** per transaction with total item sizes not exceeding **4 MB**, while each item remains bound by per-item limits (typically 400 KB). Always verify current service limits when designing close to quotas.

### 19.1. Transactions Do Not Fix Poor Partitioning

A 100-action transaction hitting the same hot SKU will suffer contention, throttling, or transaction conflicts. Splitting actions across multiple tables does not raise throughput if every request contends on **one item**.

### 19.2. `TransactionCanceledException` Is Not Always a Version Conflict

Transactions can cancel due to:

- An action's condition failing.
- Transaction conflicts with concurrent operations.
- Capacity/throttling.
- Validation/type/schema/size violations.
- Service errors or unmet deployment prerequisites.

The SDK can return **cancellation reasons** depending on API/Region/version. Never parse free-form exception text and map everything to "out of stock"; classify with evidence, especially when a ledger action is involved.

### 19.3. Condition Failure Produces No Partial Commit

Transactions guarantee changes **apply together or not at all** per contract. Still, a client timing out after sending cannot immediately tell whether the server committed. Server-side atomicity and client knowledge are two separate things.

### 19.4. Do Not Bundle Thousands of Independent Events into One Transaction

When business rules do not require cross-event atomicity, grouping everything into transactions increases contention, cost, and group-failure blast radius. Properly partitioned writes with application-level checkpoints and idempotency usually fit better.

## 20. When to Use `ConditionCheck` in a Transaction

To assert a precondition on an item **different** from the mutated items:

```text
Order#701 must have status=PENDING
Inventory#SKU-101 needs quantity deducted by 2
OperationLog#op-701 does not exist yet
```

A transaction can combine:

1. `ConditionCheck` on Order#701.
2. `Update` on Inventory#SKU-101 with sufficient-stock condition.
3. `Put` OperationLog#op-701 with absent condition.

Yet if you also need to **update Order#701's status** in the same transaction, do not put a separate `ConditionCheck` and `Update` on the same item. Fold the order condition directly into the Order `Update`.

### 20.1. A Single-Item Condition Does Not Enforce Global Index Uniqueness

For example, enforcing unique emails across all Users: you cannot update User#U-701 with `attribute_not_exists(email)` assuming no other user holds that email. Conditions inspect only the targeted item.

Design a guard item:

```text
PK=EMAIL#normalized@example.com
ownerUserId=U-701
```

and conditionally put the guard inside a transaction creating the User item if table/region-wide uniqueness is required. Manage the full lifecycle: email updates, user deletion, normalization, and retries/restores—not just creation.

### 20.2. Transactions Do Not Provide Table-Wide Query Constraints

DynamoDB transaction APIs cannot scan every user in a transaction to atomically verify email uniqueness. Model uniqueness through **explicit keys** or use a store with appropriate uniqueness constraints.

## 21. Read Consistency Choices and Post-Write Responses

Safe conditional writes do not rely on Java having read the latest version beforehand, because DynamoDB checks the condition at write time.

Still, applications often need to read back afterward:

```java
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;

var result = db.getItem(
    GetItemRequest.builder()
        .tableName("Inventory")
        .key(Map.of(
            "sku", AttributeValue.builder()
                .s("SKU-101").build()
        ))
        .consistentRead(true)
        .build()
);
```

`consistentRead(true)` enables strongly consistent reads on base tables and Local Secondary Indexes within service scope; **it is unsupported on Global Secondary Indexes (GSIs)**. GSI queries use eventual consistency.

### 21.1. Strong Reads Do Not Replace Conditions

Even with:

```text
GetItem consistentRead=true -> quantity=10
Java checks quantity>=2
UpdateItem quantity=8 (unconditional)
```

a race remains because another client can write between Get and Update. Put `ConditionExpression` inside `UpdateItem` itself.

### 21.2. `ReturnValues` After Update Eliminates a Round Trip

To return the item post-update, `ReturnValue.ALL_NEW` returns it in the write response, avoiding a redundant GetItem. With API returned values, DynamoDB returns data consistent with that write; never let an eventual GSI read immediately afterward contradict a write ACK.

### 21.3. Never Base Business Invariants on Immediate GSI Visibility

Suppose an Order table has an email GSI. Right after PutItem creates an Order, querying the email GSI might not show it due to async index propagation. Never treat an empty GSI query as a precondition "email has no order" before writing, due to race/index lag.

When conditional uniqueness is required, use conditional guard items/keys or transactions instead of a pre-Put GSI `Query`.

## 22. `BatchWriteItem` Does Not Support Conditional Updates

DynamoDB `BatchWriteItem` supports basic batch puts/deletes across items, yet **does not** support `ConditionExpression` or `UpdateExpression` like `UpdateItem`. Batch Puts overwrite existing items at the same key; never use them for conditional create-only flows.

Comparison table:

| API | Conditional write? | UpdateExpression? | Multi-item atomic? |
| --- | --- | --- | --- |
| `PutItem` | Yes | No | No, single item |
| `UpdateItem` | Yes | Yes | No, single item |
| `DeleteItem` | Yes | No | No, single item |
| `BatchWriteItem` | No | No | No, may return unprocessed items |
| `TransactWriteItems` | Yes per action | Yes on Update | Yes within transaction scope |

### 22.1. `UnprocessedItems` Does Not Mean Whole-Batch Success

`BatchWriteItem` can return `UnprocessedItems` when part of the batch is not executed. Retry **only unprocessed items** with exponential backoff/jitter within budget; never blindly resend the entire batch because other Puts/Deletes may already have applied.

### 22.2. Why Not Use `BatchWriteItem` to Update Stock?

Deducting stock if sufficient requires an atomic check and numeric update; BatchWriteItem offers neither. Use conditional `UpdateItem` or a transaction with a ledger.

### 22.3. Batch Limits Differ from Transactions

BatchWriteItem limits request counts per batch per API (typically up to 25 Put/Delete requests) and payload size; transactions have separate action limits, guarantees, and quotas. Never swap APIs merely to "bundle items into one HTTP request" while dropping business conditions.

## 23. Post-Send Timeout: The `UNKNOWN` State

Flow:

```mermaid
sequenceDiagram
    participant J as Java client
    participant D as DynamoDB
    J->>D: UpdateItem reserve op-701
    D->>D: Condition valid; deducts stock
    D--xJ: Response lost
    Note over J,D: Client sees timeout
    J->>D: Retry mutation without idempotency
    D->>D: May deduct a second time
```

Never infer from `SdkClientException` or service timeout that the request was **not** executed. Distinguish outcomes:

| Outcome | Evidence | Action |
| --- | --- | --- |
| **APPLIED** | Write ACK received per API | Return result, store operation ID if needed |
| **NOT_APPLIED** | Condition failure response | Mutation did not apply |
| **REJECTED** | Clear validation/permission failure | Fix request/permissions, do not retry blindly |
| **UNKNOWN** | Request may have been sent without decisive result | Check ledger/reconcile, do not issue new intent |
| **UNAVAILABLE** | Cannot reach required service level | Fail-safe, bounded retry when safe |

### 23.1. Java SDK Has Retries, Applications May Also Retry

AWS SDK v2 has a configurable retry strategy for retryable errors. If a service adds Spring Retry, Resilience4j, API Gateway/Lambda retries, and queue redeliveries, one business intent can undergo multiplied attempts.

Every layer must know:

- Is there a **fixed operationId**?
- Is the command business-idempotent?
- What are the total deadline and retry budget?
- Are backoff and jitter enabled?
- Which ledger verifies the outcome?
- On condition failure, should it retry? Usually **never retry immediately like a network error**.

### 23.2. Normal Writes Have No Client Token Idempotency

`ClientRequestToken` is a feature of supported transactional APIs, **not a universal parameter for every `UpdateItem`/`PutItem`**. Never assume SDK retries keep `ADD count :one` executing once across all failure modes.

### 23.3. Retrying CAS After a Lost ACK Can Return Condition Failed

If the first attempt bumped version 7→8 while the ACK dropped, the second attempt with expectedVersion=7 receives ConditionalCheckFailed. That is a conflict on the second attempt, **not proof the first attempt failed**.

When an API must answer "did reservation op-701 execute?", use an operation ledger/generation or proper idempotency protocol rather than reading `version=8` and guessing.

## 24. Data Access Layer: Returning Clear Outcomes to the Domain

A Java adapter can define:

```java
public enum WriteOutcome {
    APPLIED,
    ALREADY_APPLIED,
    CONDITION_FAILED,
    VALIDATION_FAILED,
    UNKNOWN,
    UNAVAILABLE
}

public record ConditionalWriteResult(
    String operationId,
    WriteOutcome outcome,
    Long resultingVersion
) {}
```

Separate domain reasons:

- Database `CONDITION_FAILED` becomes `OUT_OF_STOCK`, `STALE_VERSION`, `NOT_FOUND`, or `INVALID_TRANSITION` **only with sufficient evidence**.
- `UNKNOWN` never automatically maps to out-of-stock.
- `UNAVAILABLE` never automatically maps to item not found.
- `ALREADY_APPLIED` verifies matching operation ID and payload, not merely that an item with the same ID exists.

An HTTP API can:

- Return 201 for successful conditional create.
- Return 409/412 for conflicts per contract.
- Return 400/422 for clear validation failures.
- Return 503 when storage is temporarily unavailable.
- Expose an endpoint to query operation status/idempotency results when commit outcome was unknown.

Status mapping is an API domain decision; no single HTTP code fits every conditional failure.

## 25. DynamoDB Enhanced Client: Convenient Mapping, Mind Nulls and Versions

AWS SDK for Java 2.x also provides **DynamoDB Enhanced Client** in package `software.amazon.awssdk.enhanced.dynamodb`. It supports entity mapping, table schemas, and typed get/put/update for JavaBeans or immutable classes.

Bean example with versioning:

```java
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations
    .DynamoDbBean;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations
    .DynamoDbPartitionKey;
import software.amazon.awssdk.enhanced.dynamodb.extensions.annotations
    .DynamoDbVersionAttribute;

@DynamoDbBean
public class InventoryItem {
    private String sku;
    private Long quantity;
    private Long version;

    @DynamoDbPartitionKey
    public String getSku() {
        return sku;
    }

    public void setSku(String sku) {
        this.sku = sku;
    }

    public Long getQuantity() {
        return quantity;
    }

    public void setQuantity(Long quantity) {
        this.quantity = quantity;
    }

    @DynamoDbVersionAttribute
    public Long getVersion() {
        return version;
    }

    public void setVersion(Long version) {
        this.version = version;
    }
}
```

`@DynamoDbVersionAttribute` works with Enhanced Client's **VersionedRecordExtension** to support optimistic locking on corresponding operations. Ensure the extension is active and your SDK/client version supports the expected behavior.

### 25.1. Never Update with a Partially Populated Bean Without Checking Null Policy

Suppose a payload only edits `quantity`, and the mapper builds:

```text
sku      = SKU-101
quantity = 10
version  = 7
status   = null (not read or not sent)
```

An Enhanced Client `updateItem` call can apply a null-handling policy that removes unpopulated attributes unless you explicitly pick the right mode. The API provides **ignore nulls** options (such as `IgnoreNullsMode` in modern versions), with differences between scalar and map updates.

Do not assume "null in bean" always means **preserve** the attribute. When HTTP PATCH distinguishes absent/null/value:

- Track field presence explicitly.
- Choose a clear request/update strategy.
- Verify the resulting item on real DynamoDB.
- If explicit `REMOVE` or conditional arithmetic is needed, low-level `UpdateItem` with expressions is often easier to control.

### 25.2. Optimistic Locking via Annotations Has Limits

Do not assume every operation is automatically CAS just because a class has `version`:

- The annotation must be recognized by the active Enhanced Client mapping/extension.
- When configuring custom extensions, verify whether the default VersionedRecordExtension stays included.
- Other business rules like `quantity >= :requested` or `status=PENDING` still must be added explicitly.
- Global tables multi-Region eventual conflict resolution has separate constraints; single-Region versioning does not guard all cross-Region conflicts.
- Low-level `DynamoDbClient.updateItem` calls do not inspect JavaBean annotations.

**Inspect the actual wire/HTTP requests** just as in CassandraTemplate: abstractions tidy up code without changing storage semantics.

### 25.3. Enhanced Client Still Needs ReturnValues and Error Mapping

When `table.updateItem(...)` succeeds, understand which object/response Enhanced Client returns and which attributes are hydrated. On condition failure, the SDK still throws conditional exceptions; on timeout, never convert failures into null or Optional.empty.

## 26. DynamoDB TTL: Expiration Is Not a Write Precondition

DynamoDB provides Time to Live (TTL) based on a **Number attribute holding Unix epoch seconds** (per service requirements). TTL lets the service clean up expired items asynchronously.

Example item:

```json
{
  "PK": "IDEMPOTENCY#op-701",
  "status": "APPLIED",
  "expireAtEpochSeconds": 1796000000
}
```

If TTL is enabled on the table with `expireAtEpochSeconds` as the TTL attribute, DynamoDB can delete the item after expiration. However:

- Expiration does not promise **deletion at that exact second**.
- Expired items can still appear in `GetItem`/`Query` for some time before DynamoDB deletes them.
- Conditional writes can still observe TTL-expired items **not yet physically deleted**.
- TTL does not prevent an old operation ID from reappearing after its marker is purged.
- TTL does not replace backup, data-retention, or compliance policies.

### 26.1. To Block Processing Past a Deadline, Check in Business Logic

Suppose a token expires at 12:00. Do not rely on background TTL deletion alone to decide whether a request is valid at 12:01. Readers/apps must check `expiresAt` against the clock/domain contract, and critical writes must enforce a corresponding guard in their condition.

Example write token:

```text
ConditionExpression:
  attribute_exists(#pk)
  AND #expiresAt > :nowEpochSeconds
```

`:nowEpochSeconds` is supplied by the application, accounting for clock skew and time sources. The condition evaluates at write time; if stricter guarantees than "deadline per client clock" are needed, design an authoritative time policy.

### 26.2. Idempotency Ledger TTL Is a Correctness Decision

If ledger `op-701` has a 24-hour TTL while the gateway can retry after 48 hours, a stale retry can deduct stock again once the record is purged. Systems need rules for **expired idempotency keys** or retention exceeding every allowed retry/recovery window.

### 26.3. DynamoDB TTL Differs from Redis EXPIRE and Cassandra TTL

| System | General Mechanism | Caution |
| --- | --- | --- |
| DynamoDB | Background deletion by epoch-seconds attribute | Deletion is not instant; expired items remain readable |
| Redis | Key expiration via active/lazy TTL checks | TTL can be reset by SET; affected by keyspace policies |
| Cassandra | Per-value/cell TTL, tombstones, and compaction | Expiration differs from physical SSTable removal |
| MongoDB TTL index | Background TTL monitor/index policy | Lagged deletion, not an exact precondition |

Never transplant a "60-second TTL" from one system to another assuming identical deletion and read behavior.

## 27. Global Tables and Cross-Region Write Conditions

DynamoDB Global Tables replicates data across AWS Regions, though consistency and conflict semantics depend on the **global tables deployment mode/configuration**.

In **multi-Region eventual consistency (MREC)** setups:

- Replication between Regions is asynchronous.
- Concurrent updates to the same item in two Regions can conflict and resolve per service policy such as last-writer-wins.
- A conditional update succeeding in Region A does not guarantee a concurrent conditional update in Region B immediately sees that new version.
- Therefore, version-based CAS in one Region **is not automatically a global CAS/unique commit** across all Regions.

Newer global table modes with different consistency capabilities must be evaluated **against service documentation, topology, and version constraints**. Never assume all global tables are eventual or all setups are globally serializable.

### 27.1. Multi-Region Oversell Example

```text
Region A: quantity=1, version=7
Region B: quantity=1, version=7 (not synced yet)

Request A in Region A: reserve 1, condition succeeds
Request B in Region B: reserve 1, condition succeeds

Replication resolves conflict afterward,
yet two orders already received ACKs.
```

If inventory **must not oversell** across Regions, a multi-Region architecture needs an **authoritative writer/coordination model** or a verified cross-Region consistency mode—not merely enabling global tables and trusting local conditional writes to protect cross-Region invariants in every mode.

### 27.2. Separate DR from Active-Active Correctness

Global tables can improve DR, latency, and availability, while active-active writes mutating the same business invariant pose a **distributed concurrency** problem that must be solved architecturally, not only in a Java expression.

### 27.3. Transaction Scope and Global Replication

`TransactWriteItems` executes within the API's Region/account scope. Never assume multi-item updates replicate and become visible atomically as a multi-item transaction across all Regions immediately under eventual global replication.

## 28. WCU, RCU, Throttling, and Hot Partitions

Conditional expressions improve correctness, not for free.

Factors affecting cost and throughput:

- Item size **before/after update** and capacity units per DynamoDB rules.
- Provisioned/on-demand capacity modes and burst/throttling behavior.
- Transactional writes carry different unit costs and coordination overhead from standard writes.
- Conditional failures can still consume read/evaluation resources; they are not automatically free.
- GSI updates generate write/capacity/index-propagation work per schema.
- Hot partition/item contention can bottleneck despite large table-level capacity.
- Retry/conditional failure storms inflate request volume and latency.

### 28.1. Never Hammer One Hot Item with `UpdateItem` Unmeasured

Suppose item `CAMPAIGN#BLACKFRIDAY` gets 50,000 clients/second incrementing views via `ADD views :one`. Each update is item-atomic, yet it creates a hot key/partition and throttling.

If business logic tolerates eventual aggregation, shard counters across multiple keys and sum them in a read model. If strong per-request uniqueness is required, sharded counters complicate deduplication across operation IDs.

### 28.2. Distinguish `ThrottlingException` from Business Conflicts

Throttling is a capacity/load issue, usually retryable with backoff when **mutations are idempotent or backed by a recovery protocol**. ConditionalCheckFailed means data conditions failed, so infinite retries won't fix it even with extra capacity.

Validation, permission, oversized item, and schema errors are likewise unfixable by retries.

### 28.3. Never Copy the Entire Item Just to Edit One Attribute

`PutItem` overwrites the whole item at that key and can drop fields just added by another service. Use `UpdateItem` for partial updates plus conditions to prevent lost updates.

Still, item size drives WCU billing in DynamoDB; partial expressions **do not mean write charges scale strictly by modified field bytes**, so measure actual costs on your model.

### 28.4. Item Size Limit

A DynamoDB item is typically capped at **400 KB**. Never use `list_append` to accumulate unbounded order events inside one item; once exceeded, writes fail. For millions of events, model one item per event using partition/sort keys aligned with query patterns, or store large blobs in S3 with pointers/metadata.

## 29. Security: A Valid Condition Can Still Write to the Wrong Tenant

A request:

```text
Key: sku = SKU-101
Condition: quantity >= 2
Update: quantity -= 2
```

can be concurrency-safe yet **authorization-broken** if SKU-101 belongs to another tenant or the caller lacks permission to reserve it. Applications must construct keys from authenticated context, not unchecked request bodies.

### 29.1. Tenant-Aware Key Design

In a multi-tenant table, a key can look like:

```text
PK = TENANT#t-101
SK = SKU#SKU-101
```

or a compound key `TENANT#t-101#SKU#SKU-101` depending on access patterns. Pick the model by Query patterns, partition distribution, and IAM policies; avoid squeezing an entire huge tenant onto one hot partition unplanned.

### 29.2. IAM Does Not Understand Business Conditions

IAM can restrict actions, tables, indexes, attributes, and leading keys via policies and conditions. However, permission `dynamodb:UpdateItem` does not enforce "deduct at most 1 stock" or "modify only the logged-in user's order".

You must:

- Verify identity/tenant/role at the application layer.
- Restrict service account permissions via least privilege.
- Block arbitrary PATCH mutations to sensitive fields like `version`, `ownerId`, and `tenantId`.
- Use proper SDK credential providers (IAM roles) and avoid logging secrets.
- Keep AWS SDK TLS enabled and guard endpoint overrides against connecting to wrong environments.
- Protect audit/operation ledgers, ledger deletion permissions, and backup/restore paths.

### 29.3. `ReturnValuesOnConditionCheckFailure.ALL_OLD` Is a Data Read Path

An endpoint permitted to attempt conditional writes with old-item return enabled can receive attributes the caller is unauthorized to see. Never dump raw `ConditionalCheckFailedException` containing sensitive items/attributes into HTTP responses. Enforce IAM policies and DTO redaction.

### 29.4. SDK Input Validation Is Not Business Authorization

The SDK validates AttributeValue serialization, not whether a customer is permitted to set `status=PAID`. State machines, valid transitions, owner binding, and request fingerprints belong to the domain/application layer.

## 30. Logging and Observing Conditional Writes

Measure these signal groups:

| Group | Signal | Why It Matters |
| --- | --- | --- |
| Conditional failures | Rate of `ConditionalCheckFailedException` by operation | Contention races, validation, or invalid state transitions |
| Transaction cancellations | Cancellation reasons when provided | Separate contention, capacity, and condition failures |
| Latency | P50/P95/P99 for `PutItem`/`UpdateItem`/transactions | SLAs and hot partitions |
| Capacity | ConsumedCapacity/WCU/RCU, throttles | Cost and overload |
| Idempotency | Duplicate operation IDs, ledger hits | Retry behavior |
| Unknown outcomes | Post-send timeouts, requests awaiting reconciliation | Avoid false success/failure reporting |
| Business integrity | Negative stock, duplicate reservations, version gaps | Detect invariant violations |
| Index freshness | GSI propagation lag per workload | Avoid relying on stale GSIs for preconditions |
| Security | AccessDenied, cross-tenant attempts, suspicious updates | Prevent unauthorized writes |
| Global tables | Replication lag/conflicts per Region | Multi-Region correctness/DR |

### 30.1. Request `ConsumedCapacity` When Measuring

APIs accept `ReturnConsumedCapacity` options like `TOTAL` or `INDEXES` to report capacity consumed on eligible requests.

```java
import software.amazon.awssdk.services.dynamodb.model
    .ReturnConsumedCapacity;

UpdateItemRequest request = UpdateItemRequest.builder()
    .tableName("Inventory")
    .key(Map.of("sku", AttributeValue.builder()
        .s("SKU-101").build()))
    .updateExpression("SET #name = :name")
    .expressionAttributeNames(Map.of("#name", "name"))
    .expressionAttributeValues(Map.of(
        ":name", AttributeValue.builder()
            .s("Navy shirt").build()
    ))
    .returnConsumedCapacity(
        ReturnConsumedCapacity.TOTAL
    )
    .build();
```

This sample demonstrates capacity observation, **not a safe update-existing call**: lacking a condition, it can upsert. Production business code must add proper conditions.

### 30.2. Never Put `operationId` in Metric Labels

Operation IDs, SKU IDs, and customer IDs have high cardinality and may expose sensitive info. Aggregate metrics by operation type, tenant tier, error category, table, and Region. Put specific operationIds inside protected structured logs/traces rather than unbounded metric labels.

### 30.3. Alert on Business Consequences

A few `ConditionalCheckFailedException` errors can be **normal** during concurrent create-only or stock depletion. Yet a spike in `VERSION_CONFLICT` after a deployment can signal a bug.

Conversely, a high API success rate does not prove correctness if the adapter lacks idempotency and stock gets deducted twice for one operation.

## 31. Testing Strategy: Races, Semantics, Timeouts, and Transactions

Unit tests verify builders and validation, without replacing integration tests on DynamoDB with real semantics.

| Test | Outcome to Prove |
| --- | --- |
| Put absent item with `attribute_not_exists` | Succeeds |
| Second Put same key | Conditional failure, old item untouched |
| Unconditional Update on missing key | Can create partial item |
| Update with `attribute_exists` on missing key | Conditional failure, no item created |
| `SET` one field | Other fields remain intact |
| `REMOVE` attribute | Attribute disappears |
| `SET field = NULL` | Field exists with DynamoDB NULL type |
| `ADD` Number | Atomic addition across concurrent writes |
| `ADD` String Set | No duplicate members added |
| `DELETE` Set | Removes only specified set members |
| `list_append` | Appends in order within item size limit |
| Nested update missing parent map | Error handled per contract |
| Sufficient stock and matching version | Deducts stock and bumps version in one write |
| Insufficient stock | Condition fails, stock unchanged |
| Stale version | Condition fails, no lost update |
| Two writers same expectedVersion | Only one CAS succeeds |
| N requests reserving stock=10 | At most 10 deduct-1 requests succeed |
| Conditional response false | Conflict classified with evidence |
| Post-commit timeout | Returns UNKNOWN/checks ledger, no double effect |
| Transaction stock+operation ledger | Both items commit together or neither |
| Retry `TransactWriteItems` same token/payload | No double apply within supported window |
| Retry same token with different payload | Mismatch rejected per contract |
| Retry past token expiration | Ledger guard still stops duplicates |
| Global tables active-active | Local CAS not assumed to protect global invariants |
| TTL expired item | App enforces deadline itself without assuming instant deletion |
| Query GSI post-write | Does not assume consistentRead on GSI |
| IAM / cross-tenant | Cannot mutate another tenant's item |
| Throttling/5xx | Bounded retry, no duplicated business effect |
| Enhanced SDK partial DTO update | Null/ignoreNulls policy behaves correctly |

### 31.1. Concurrently Deducting 1 from Stock=10

Test design:

```text
Initial item:
  sku = SKU-TEST
  quantity = 10

20 threads concurrently call:
  UpdateExpression:
    SET #quantity = #quantity - :one
  ConditionExpression:
    attribute_exists(#pk) AND #quantity >= :one

Expected:
  exactly 10 APPLIED
  exactly 10 CONDITIONAL_FAILURE
  final quantity = 0
  no negative stock
```

In this test **do not assign the same expectedVersion to all 20 threads**, because the goal is testing atomic sufficient-stock deduction where 10 requests should succeed. In a separate CAS version test, two threads sharing expectedVersion have **one** winner.

Use a concurrency barrier against integration DynamoDB. DynamoDB Local helps verify basic expressions, yet does not fully simulate production IAM, throttling, global tables, managed scaling, or real network errors.

### 31.2. Post-Commit Timeout Test

An important fault-injection test:

```text
1. Request op-701 is sent
2. DynamoDB commits stock+ledger (transaction)
3. Response is dropped, client observes timeout
4. Client retries with same operationId/payload
5. System does not deduct stock a second time
6. Result is recovered from ledger
```

Do not just mock throwing an exception **before calling storage**, because that fails to test post-commit ACK loss. Use a controlled proxy/test harness dropping responses in an authorized test environment.

### 31.3. Testing Conflicts Separately from Connection Errors

```text
ConditionalCheckFailedException
  -> condition did not hold

SdkClientException/network uncertainty
  -> may or may not have been sent

TransactionCanceledException
  -> classify cancellation reasons, never treat all as out-of-stock
```

Adapters must return distinct outcomes—especially never mapping all errors to 404 or 409.

### 31.4. Budgeted Testing Against Real AWS

DynamoDB Local supports fast functional tests; quotas, throughput, IAM, global tables, and failover require a controlled AWS sandbox with test-data cleanup. Never run unbudgeted production traffic or millions of synthetic writes without a test plan and budget.

## 32. Common Design Mistakes

| Anti-pattern | Why It Is Wrong | Fix |
| --- | --- | --- |
| `GetItem` then `PutItem` create-only | Race; Put can overwrite | `attribute_not_exists` inside Put |
| `GetItem`, subtract, then `PutItem` | Lost updates, overwrites other fields | Atomic `UpdateItem` + condition |
| Update on missing key without check | Can upsert a partial item | `attribute_exists(pk)` |
| All conditional failures = out-of-stock | Could be stale version, missing item, or wrong status | Condition protocol and evidence-based classification |
| Retrying `ADD views 1` after timeout | Double count | Operation ID/ledger |
| CAS version retry fails after timeout | Unknown whether earlier attempt committed | Reconcile by operation ID |
| Single `lastOperationId` field | Older retry slips past interleaved operation | Multi-operation ledger |
| Using BatchWrite for create-only | No per-item conditions | Conditional PutItem / transaction |
| Using `DELETE` clause expecting item deletion | Wrong action type | `REMOVE` or `DeleteItem` |
| Setting NULL expecting attribute deletion | NULL is still a stored value type | `REMOVE` |
| Missing PATCH DTO field becomes null | Unintentionally wipes/overwrites fields | Field presence + allowlist |
| Using GSI read to check uniqueness | Eventual index, race | Guard item + transaction |
| Eventual global table + local CAS | Two Regions can both accept | Writer coordination/appropriate consistency |
| Using TTL as deadline guard | TTL deletion is asynchronous | Check expiresAt in business/write logic |
| Retrying all 5xx without idempotency | Duplicate side effects | Clear retry owner + ledger |
| Not logging condition failures | Hides contention/business conflicts | Metrics by operation/outcome |
| Accepting arbitrary field names from HTTP | Could overwrite owner/version | Field allowlist + IAM/authorization |

## 33. Hands-on Exercises

### Exercise A: Create SKU Only When Absent

Given table `Inventory` keyed by `sku`. Write `PutItem` to create SKU-101 with quantity=10, version=1, status=ACTIVE. Two requests race to create it concurrently.

**Requirement:** only one request creates the item. The other receives condition not met without overwriting the winner's quantity/version.

**Hint:** `ConditionExpression = attribute_not_exists(#pk)`; catch `ConditionalCheckFailedException` separately from timeouts.

### Exercise B: Update Name Without Creating a New Item

API PATCH `/inventory/SKU-404` updates `name`, while SKU-404 does not exist.

**Requirement:** return a not-found error per policy, never creating a name-only item.

**Hint:** `UpdateItem` with `attribute_exists(#pk)`, never unconditional update; note condition failure can have multiple causes if other clauses are added.

### Exercise C: Non-Negative Stock Deduction

SKU-101 has quantity=3. Five requests concurrently attempt to deduct 1.

**Requirement:** only three succeed; final stock is 0; no request reports success when out of stock.

**Hint:** `SET quantity = quantity - :one` and `ConditionExpression quantity >= :one` atomically on the same item. Classify errors/timeouts cleanly.

### Exercise D: Distinguishing Missing vs Null Patch Fields

An item has `profile.city = "HCM"`. API payloads:

```json
{}
```

```json
{"city": null}
```

```json
{"city": "Hanoi"}
```

**Requirement:** case 1 preserves city; case 2 removes attribute; case 3 sets value.

**Hint:** emit no update when absent, `REMOVE #profile.#city` to clear, `SET #profile.#city = :city` to set. Ensure parent map exists or handle missing parent map cleanly.

### Exercise E: Stale Version and ABA

An item has version=7. A updates to version 8; B still holds expectedVersion=7. Later the item is deleted and recreated at version=7.

**Requirement:** design so B cannot confuse the two lifecycles.

**Hint:** version condition, generation ID or no key reuse, plus ledger/tombstone per domain.

### Exercise F: Timeout After Stock Deduction

Request op-701 reserves 2 units; server commits while response drops. Client retries.

**Requirement:** no double reservation.

**Hint:** transaction updating stock and inserting OperationLog by operationId, stable token, ledger readback. Explain handling when token window expires or same ID arrives with a different requestHash.

### Exercise G: Using TTL on the Idempotency Key

OperationLog item has TTL=24 hours, yet the queue can redeliver messages after 72 hours.

**Question:** what is the risk?

**Hint:** once the key is purged, the old request is accepted as new, risking double deduction. Choose retention and rejection/reconciliation matching the retry window.

### Exercise H: Global Tables and Cross-Region Double Reserve

Regions A and B both hold quantity=1. Two clients concurrently deduct 1 with condition quantity>=1.

**Question:** do local conditions guarantee globally only one succeeds under MREC?

**Hint:** no; eventual replication/conflict resolution can let both Regions ACK. Requires writer ownership or an appropriate consistency mode rather than local CAS alone.

### Exercise I: Users May Edit Title, Never Owner

An API accepts `fieldName` from the request and feeds it straight into `ExpressionAttributeNames`.

**Requirement:** stop users from modifying `ownerId`, `version`, or `tenantId` by supplying those fieldNames.

**Hint:** command/role field allowlists, authenticated tenant keys, least-privilege IAM; attribute aliases do not enforce authorization.

### Exercise J: Transaction Cancellation Error

A transaction updating Inventory and OperationLog throws TransactionCanceledException.

**Requirement:** classify at least three possible causes; never return out-of-stock for every failure.

**Hint:** insufficient stock condition, ledger already exists, transaction conflict, throttling, validation. Inspect cancellation reasons and query request/ledger safely; timeouts map to UNKNOWN.

## 34. Pre-Deployment Checklist

1. Is the full primary key of the target item known?
2. Is **`PutItem`** meant to be create-only? If so, did you use `attribute_not_exists`?
3. Should **`UpdateItem`** allow upserts? If not, did you use `attribute_exists`?
4. Are all business preconditions inside **`ConditionExpression`** on the same write?
5. Have you avoided confusing `FilterExpression` in Query/Scan with write conditions?
6. Does `UpdateExpression` touch only genuinely requested attributes?
7. Did you pick `SET`, `REMOVE`, `ADD`, or `DELETE` matching the attribute types?
8. Are expression attribute names used for reserved words and nested paths?
9. Do attribute values match DynamoDB types (S, N, BOOL, NULL, SS, L, M)?
10. Do numbers/prices avoid inaccurate doubles and standardize units?
11. Do nested map paths already exist or get created properly?
12. Are unbounded `list_append` calls and unguarded list-index mutations avoided?
13. Is non-negative quantity protected by a condition **inside `UpdateItem` itself**?
14. If guarding against lost updates, are version/status/generation conditions present?
15. Are conditional failures separated from timeouts/`UNKNOWN`?
16. Are stable operation IDs/payload hashes stored for retryable requests?
17. Is the operation ledger updated **atomically** alongside critical mutations?
18. Do transactions respect action/size limits without targeting one item twice?
19. Is `ClientRequestToken` used on supported transactional APIs with identical payloads across retries?
20. Are expired token/ledger retention cases handled?
21. Are `ReturnValues.ALL_NEW` or `UPDATED_NEW` used when post-write state is needed?
22. Is sensitive data protected in `ReturnValuesOnConditionCheckFailure`?
23. Is table read consistency used properly without requesting strong reads on GSIs?
24. Is it understood GSIs cannot act as instant uniqueness constraints?
25. Is TTL treated as background cleanup rather than an exact deadline guard?
26. For global tables, is cross-Region correctness verified under the chosen consistency mode?
27. Are conditional failures, throttling, consumed capacity, and hot partitions measured?
28. Are retries, deadlines, backoff, and single retry ownership bounded?
29. Are IAM, tenant isolation, and mutable-field allowlists enforced?
30. Do integration/concurrency tests prove conditions, updates, transactions, and lost ACKs?
31. Is it clear DynamoDB transactions do not span MongoDB, Redis, Cassandra, or Neo4j?
32. Is there a runbook to reconcile `UNKNOWN` mutations and detect duplicate side effects?

## 35. Key Takeaways

- **`ConditionExpression` answers "may this write proceed?"**, while **`UpdateExpression` answers "if yes, what changes?"**.
- **Unconditional `PutItem` and `UpdateItem` can overwrite/upsert**; use `attribute_not_exists` or `attribute_exists` to enforce create-only or update-existing semantics on writes.
- **`SET` assigns/computes; `REMOVE` deletes attributes; `ADD` increments Numbers/adds to sets; `DELETE` removes members from sets.** `DELETE` does not delete items.
- **Single-item atomic updates eliminate read-modify-write races**, yet preventing overwrites needs version/CAS and safe retries need operation IDs.
- **`ConditionalCheckFailedException` proves the overall condition failed**, without pinpointing which clause failed when multiple clauses exist.
- **Post-send timeouts can be `UNKNOWN`**; never blindly retry deductions/counters or assume network errors mean uncommitted.
- **`TransactWriteItems`** atomically updates multiple items within supported bounds, such as stock + operation ledger; `ClientRequestToken` has a limited idempotency window.
- **DynamoDB Enhanced Client** helps with mapping/versioning, yet requires understanding null handling and extensions to avoid wiping fields.
- **GSIs have eventual consistency** and cannot serve as atomic uniqueness guards. TTL deletes asynchronously and cannot serve as the sole security/business deadline.
- **Global tables offer different consistency modes**; never assume local conditional writes protect cross-Region invariants automatically.
- **Cost, IAM, and operations matter as much as code correctness**: measure WCU/RCU, throttling, hot items, tenant authorization, and fault-injection tests.

## 36. Official References to Consult at Implementation Time

APIs, quotas, and Regional support evolve over time; before shipping code to production, cross-check official documentation matching **AWS SDK for Java 2.x** and your current DynamoDB setup:

- [Amazon DynamoDB — Using expressions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Expressions.html)
- [Amazon DynamoDB — Condition expressions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Expressions.ConditionExpressions.html)
- [Amazon DynamoDB — Update expressions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Expressions.UpdateExpressions.html)
- [Amazon DynamoDB — Expression attribute names](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Expressions.ExpressionAttributeNames.html)
- [Amazon DynamoDB — Expression attribute values](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Expressions.ExpressionAttributeValues.html)
- [Amazon DynamoDB — Optimistic locking with version number](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DynamoDBMapper.OptimisticLocking.html)
- [Amazon DynamoDB — Transactions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html)
- [Amazon DynamoDB — TTL](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TTL.html)
- [Amazon DynamoDB — Global Tables](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/GlobalTables.html)
- [AWS SDK for Java 2.x — DynamoDB Enhanced Client](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/ddb-en-client-use.html)

This document covers Knowledge on conditional write/update expression semantics and Java design. SDK version verification, concurrency testing, IAM checks, fault injection, transaction capacity validation, and deep technical QA occur in subsequent testing and Content QA stages of the pipeline.
