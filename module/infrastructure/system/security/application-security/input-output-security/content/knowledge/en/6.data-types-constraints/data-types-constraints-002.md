# Minimum, Maximum, and Cardinality Limits

## Objectives

A data field can have the right type and still be invalid if its value falls outside allowed bounds or contains too few or too many elements. Input validation must explicitly define minimum (`min`), maximum (`max`), and cardinality—the number of elements or relationships allowed to exist. These constraints protect business rules, data structures, and application resources against untrusted input.

After this lesson, you will be able to:

- Define lower and upper bounds for values with the right units and inclusive/exclusive rules.
- Set element-count limits for arrays, lists, property sets, and nested data.
- Distinguish collection cardinality from relationship multiplicity between entities.
- Choose how to combine API validation with database constraints.
- Prevent out-of-bounds failures caused by forged data, batch requests, or concurrent operations.

## 1. What are min, max, and cardinality?

These three concepts are related but govern different aspects:

- **Min:** the smallest acceptable value or count.
- **Max:** the largest acceptable value or count.
- **Cardinality:** the number of elements in a set/collection or the number of entities that may participate in a data relationship.

For example, an order may require the product quantity per line item to be from 1 to 20. An order creation request may contain from 1 to 50 line items. A customer can have many orders, while each order belongs to exactly one customer. These are three distinct constraints: quantity range, array cardinality, and relationship cardinality.

| Target | Example constraint | Meaning |
| --- | --- | --- |
| Numeric value `quantity` | Min 1, max 20 | Each order line has a valid quantity |
| Array `items` | Min 1, max 50 items | A request must have at least one line and no more than 50 lines |
| Customer–order relationship | One customer has 0 to many orders | One-to-many relationship |
| Order–customer relationship | Each order belongs to exactly one customer | Many-to-one relationship with a mandatory order side |

Do not confuse cardinality with byte size. A 10-element array can still hold 10 huge strings; element-count limits do not replace per-element size limits or total payload limits. Likewise, limiting the number of items in a single request does not replace request-count limits, rate limits, or total per-user resource consumption limits.

## 2. Defining min and max for values

### 2.1. Choosing bounds aligned with business rules

For each field, determine:

1. The smallest and largest values that make business sense.
2. Whether equality with the min/max bounds themselves is allowed.
3. The unit of measurement and data type used for comparison.
4. Any conditions involving other fields or the current system state.

Example:

| Field | Illustrative rule | What to specify |
| --- | --- | --- |
| `quantity` | From 1 to 20 | Integer; does not accept 0 or fractional values |
| `discountPercent` | From 0 to 30 | Whether both endpoints are inclusive |
| `pageSize` | From 1 to 100 | Default value and server-side ceiling |
| `bookingDate` | From today to 180 days ahead | Time zone and how the current date is determined |
| `uploadSize` | At most 10 MiB | Actual byte size measured on the server |

The values in the table are examples only. Do not pick limits merely because a UI component displays them that way. Cross-check product rules, processing capacity, database limits, integrated systems, and security goals.

### 2.2. Specifying inclusive vs. exclusive bounds

`minimum` and `maximum` in many schemas are inclusive: values equal to min or max remain valid. If business logic requires greater than 0, express the condition as `value > 0`, not `value >= 0`. For time ranges, explicitly state whether both endpoints are inclusive.

For example, a service allowing bookings over the next 30 days might specify:

```text
bookingTime >= now
bookingTime < now + 30 days
```

Here, the current instant is accepted, whereas the exact instant 30 days later is rejected. Stating this explicitly avoids discrepancies across components during boundary checks.

### 2.3. Checking after parsing and normalization

Parse input into its declared type before comparing min/max. Never compare numeric strings lexicographically, perform partial coercion, or let overflowed numbers wrap into different values before validation. If data requires normalization per business rules, perform that step deliberately and validate against the canonical value.

For dates and times, establish format and time zone before comparing. For file sizes, use the actual byte count measured by the server instead of trusting a client-supplied `fileSize` field. For currency, use a decimal type or fixed-point representation with appropriate precision.

## 3. Collection cardinality and request structure

### 3.1. Limiting element counts

Collection cardinality is the number of elements present in an array, list, or set. Contracts commonly use these patterns:

| Cardinality range | Meaning | Example |
| --- | --- | --- |
| `0..1` | Zero or exactly one element | Optional profile avatar |
| `1..1` | Exactly one required element | Primary shipping address |
| `0..N` | Optional, up to N elements | Optional tag list |
| `1..N` | At least one, up to N elements | Order line items |

For JSON APIs, schemas can express array bounds with `minItems` and `maxItems`, and object property counts with `minProperties` and `maxProperties`. Below is an example order creation request:

```json
{
  "type": "object",
  "required": ["items"],
  "properties": {
    "items": {
      "type": "array",
      "minItems": 1,
      "maxItems": 50,
      "items": {
        "type": "object",
        "required": ["productId", "quantity"],
        "properties": {
          "productId": { "type": "string", "minLength": 1, "maxLength": 64 },
          "quantity": { "type": "integer", "minimum": 1, "maximum": 20 }
        }
      }
    }
  }
}
```

Schemas help document the contract and catch malformed requests. The server must still enforce validation; do not rely on whether the client uses the same schema.

### 3.2. Distinguishing absent, null, and empty collections

These three states can carry different meanings:

- **Absent field:** the client omitted the property. For update operations, this may mean keeping the existing value.
- **`null`:** the client explicitly sent null. The API may interpret this as clearing an optional value.
- **Empty collection `[]`:** the field is present with zero elements. For list-replacement operations, this may mean removing all items.

Do not automatically convert all three cases to a default value. Explicitly define semantics for `POST`, `PUT`, and `PATCH`, and apply the corresponding min cardinality. For example, `items` must have at least one element when creating an order, whereas an optional `tags` field may accept an empty array.

### 3.3. Duplicate elements and unique cardinality

If a collection represents a set, specify whether duplicate elements are allowed. `maxItems: 10` only caps the number of slots in the array; it does not guarantee 10 distinct items. Where supported by the schema, `uniqueItems: true` can check uniqueness according to schema equality rules. At the application layer, define a stable comparison key, such as a normalized `productId`.

For example, a request containing 5 lines where the same `productId` appears 5 times might be treated as 5 separate lines or as one item with summed quantity. That decision affects limits, pricing, inventory, and abuse prevention. If uniqueness is required, check for duplicates after normalizing IDs and before executing business logic.

## 4. Cardinality in relational data models

Cardinality also describes how many entities can link to one another. Common patterns:

| Relationship | Example multiplicity | Interpretation |
| --- | --- | --- |
| One-to-one (1:1) | Account `1` — profile `0..1` | One account has at most one extended profile |
| One-to-many (1:N) | Customer `1` — order `0..N` | One customer can have many orders; each order belongs to one customer |
| Many-to-many (N:M) | User `0..N` — group `0..N` | A user can belong to many groups; a group can have many users |

Cardinality must be defined on both sides. Saying “a customer has many orders” does not mean an order may belong to multiple customers. Each side can have distinct mandatory or optional constraints.

In a relational model:

- `NOT NULL` requires a column to have a value.
- `FOREIGN KEY` ensures the referenced value points to an existing parent record per foreign-key rules.
- `UNIQUE` prevents duplicate keys or chosen values.
- A join table with a composite primary key or `UNIQUE` constraint on the key pair prevents creating two identical links in an N:M relationship.

For example, an extended profile can use `account_id NOT NULL UNIQUE` as a foreign key to accounts so each profile belongs to exactly one account and each account has at most one profile. The foreign key ensures the referenced account exists; `UNIQUE` enforces at most one profile per account.

A single-row constraint usually cannot by itself enforce “every customer must have at least one order” or “every group has at least three members”, because that condition depends on other rows. Minimum or maximum cardinality requirements spanning multiple records require transaction design, DBMS-appropriate triggers/advanced constraints, or a different data model. Never assume `FOREIGN KEY` limits the number of child records.

## 5. Combining API validation and database constraints

API validation produces clear errors before work is executed. Database constraints protect integrity when multiple write paths exist, such as other APIs, background jobs, imports, or administrative operations.

Example for an order line quantity:

```sql
CREATE TABLE order_items (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT ck_order_items_quantity
        CHECK (quantity BETWEEN 1 AND 20),
    CONSTRAINT fk_order_items_order
        FOREIGN KEY (order_id) REFERENCES orders(id)
);
```

The `CHECK` constraint protects the value range of each row; `NOT NULL` prevents missing values; the foreign key ensures the referenced order exists. Constraint syntax and capabilities depend on the DBMS.

For collections within a request, the API must verify min/max cardinality before writing. If the total number of child rows on an order must stay within a limit across multiple requests, the logic must be safe under concurrent inserts. A `COUNT(*)` query followed by a separate `INSERT` is vulnerable to a race condition: two requests both see remaining capacity and both insert past the limit.

Mitigations include locking the parent row inside a transaction before counting and inserting, updating a counter via an atomic conditional statement, or using appropriate database constraint/trigger mechanisms. Verify behavior against the actual DBMS and transaction isolation level; a single application-layer check does not resolve concurrent contention.

For maximum cardinality in an N:M relationship, place `UNIQUE` on the key pair to prevent duplicate links. For per-group membership caps, check member count and insert members under proper synchronization. For minimum cardinality, define when an object must satisfy its link count and ensure related records are created/updated atomically within a transaction.

## 6. Cardinality limits for resource protection

Element-count limits are part of denial-of-service and API-abuse prevention. A request containing tens of thousands of items can trigger massive numbers of queries, permission checks, external calls, or log writes. Nested structures amplify cost: 50 sub-orders, each with 50 lines, produce 2,500 items to process.

Set budgets at multiple levels:

- **Request:** limit total bytes, top-level item counts, and property counts.
- **Collection:** set min/max bounds for each array and unique-element counts where needed.
- **Element:** limit field sizes, property counts, and item data types.
- **Nested structures:** limit depth, total node count, and total elements across the entire data tree.
- **Operations:** limit database operations, external service calls, processing time, and files processed per request.
- **User/tenant:** apply quotas, rate limits, and caps on total records created over a given period.

Do not rely on a single `maxItems` limit to protect all resources. Limits must be enforced before expensive loops, file reads, decompression, external calls, or bulk writes. For pagination, the server must enforce a ceiling on `pageSize` even when the client requests a larger value.

## 7. Authorization and per-element validity checks

A collection with a valid element count can still contain IDs that do not belong to the caller. For example, a request updating 10 documents may have exactly 10 items while several IDs belong to another tenant. Cardinality does not replace authorization.

For each element:

1. Parse and validate the ID format.
2. Load the record using a parameterized query.
3. Verify access permission and tenant scope for that specific record.
4. Check current state and business preconditions.
5. Only then execute the operation.

Do not merely count client-supplied IDs and assume all IDs exist or are permitted. If an API requires 5 resources, verify there are 5 distinct, valid resources that the caller is authorized to act upon. When invalid IDs are detected, choose a consistent response policy that avoids leaking the existence of another user's resources.

## 8. Example: API to add members to a group

Suppose each group allows at most 100 members, a request can add from 1 to 20 members at a time, and duplicate additions are disallowed. The server must:

```text
memberIds = parseRequestMemberIds(request)

if memberIds.count < 1 or memberIds.count > 20:
    reject("member_count_out_of_range")

normalizedIds = normalizeIds(memberIds)
if containsDuplicates(normalizedIds):
    reject("duplicate_member_ids")

members = loadMembers(normalizedIds)
if members.count != normalizedIds.count:
    rejectWithGenericInvalidSelection()

authorize(currentUser, group, members)

begin transaction
  lock group row so all membership changes for this group are serialized
  currentCount = countActiveMembers(group.id)
  existingIds = findActiveMemberships(group.id, normalizedIds)
  newMembers = members excluding existingIds
  if currentCount + newMembers.count > 100:
      rollback and reject("group_capacity_exceeded")
  insert newMembers using bound parameters
commit
```

This pseudocode illustrates the order of checks. Exact locking and transaction mechanisms must match the database, especially when concurrent requests add members. All membership add or remove paths must follow the same locking rules so counts and updates remain consistent. If a member already exists, business rules must specify whether that is an error, an idempotent no-op, or skipped; in this example, only new members count toward capacity and are inserted into the group.

This example enforces three separate limits: at most 20 IDs per request, no duplicate IDs in the list, and at most 100 active members in the group. Checking one of the three does not substitute for the other two.

## 9. Error responses and boundary testing

Validation messages should identify the field and violated constraint type, such as `items_too_few`, `items_too_many`, `duplicate_item`, or `group_capacity_exceeded`. Never return stack traces, SQL queries, other tenants' data, or internal details in error responses.

For each constraint, test:

| Constraint | Cases to test | Expected outcome |
| --- | --- | --- |
| Min | Just below min, equal to min | Reject below min; accept exact min if inclusive |
| Max | Equal to max, just above max | Accept exact max if inclusive; reject above max |
| Collection | Missing field, null, `[]`, 1 item, max items, max + 1 | Matches defined semantics and cardinality bounds |
| Duplicates | Identical IDs after normalization, duplicate elements | Handled per uniqueness policy |
| Nested data | Oversized child arrays, excessive depth, total nodes over cap | Rejected before expensive processing |
| Relationships | Missing parent record, more child records than max | Constraints and transaction logic preserve cardinality |
| Concurrency | Multiple requests concurrently adding items near max cap | Cap is never exceeded after transactions commit |
| Authorization | Syntactically valid ID belonging to another tenant | Unauthorized operation is denied |

Test both APIs and alternative write paths such as imports, background jobs, or admin tools. Verify that database constraints actually reject violating data. For limits that depend on row counts, include concurrency tests to catch race conditions.

## 10. Implementation review checklist

- Have min/max values been defined according to business rules, units, and inclusive/exclusive bounds?
- Does every collection have appropriate min/max cardinality and total payload limits?
- Is handling of absent fields, `null`, and empty collections explicitly defined?
- When a collection requires uniqueness, are duplicates checked after normalization?
- Are relationship multiplicities defined on both sides?
- Does the database enforce `NOT NULL`, `CHECK`, `UNIQUE`, and `FOREIGN KEY` constraints as appropriate?
- Are multi-record limits enforced safely under concurrent operations?
- Is every element checked for authorization and tenant scope?
- Are nesting depth, total element count, and processing cost bounded?
- Does the test suite cover boundary values, duplicates, empty inputs, large requests, and concurrency?

Min, max, and cardinality constraints form a clear contract for the data an application accepts and stores. When enforced across API validation, authorization checks, and the database, the application reduces business bugs, data inconsistencies, and resource-abuse risks.
