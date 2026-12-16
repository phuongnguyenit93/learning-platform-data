# Cross-Field Constraints and Overall Data Relationships

A single data field may be completely valid when checked in isolation, yet the record as a whole can still be invalid because its fields are inconsistent with one another. For instance, the end date precedes the start date, quantity is negative while total amount remains positive, payment method is bank transfer yet beneficiary account details are missing, or the shipping address belongs to one country while the postal code follows another country's format. Such defects cannot be caught reliably by single-field checks alone.

**Cross-field constraints** govern relationships among two or more fields within the same record or across related objects. **Overall data relationships** describe how multiple records, entities, and collections must link together to form a consistent business state. Test design must verify individual field values, cross-field constraints, and data integrity across the entire transaction.

Within **VALIDATION_TESTING_TEST_DESIGN**, this topic helps turn data rules into test cases with explicit preconditions, inputs, expected results, and traceability. Designers must recognize mandatory constraints, conditional dependencies, parent-child relationships, uniqueness, cardinality, aggregation rules, timing, and state. A strong test case covers valid data, contradictory data, and side effects when the system rejects input.

## 1. Why Single-Field Validation Is Not Enough

Single-field checks verify data types, formats, lengths, value ranges, or requiredness. These checks are necessary, yet they do not prove that fields combine into valid overall data.

Consider a booking form with two fields:

- `startDate`: start date.
- `endDate`: end date.

Both fields may hold valid calendar dates. However, if `endDate` precedes `startDate`, the interval is invalid. This is a constraint between two fields.

Further examples:

| Field or Object | Individual Check | Overall Constraint to Test |
|---|---|---|
| `startDate`, `endDate` | Each value is a valid date | `endDate` is not earlier than `startDate` |
| `quantity`, `unitPrice`, `total` | Each value has valid numeric type | `total` matches `quantity × unitPrice` per rounding rules |
| `paymentMethod`, `bankAccount` | Each field matches format | `bankAccount` is required when `paymentMethod` is bank transfer |
| `country`, `postalCode` | Each field is non-empty | `postalCode` matches the rules of `country` |
| `order`, `orderItems` | Each record exists | Order has minimum line items and every line belongs to that order |
| `customerId`, `addressId` | Both identifiers exist | Address belongs to the customer placing the order |
| `startTime`, `endTime`, `timeZone` | Each value parses cleanly | Time interval is valid when interpreted in the specified time zone |
| `status`, `approvedBy` | Each field is in allowed domain | Order in `APPROVED` status has valid approver information |

A test sending two format-valid dates in reversed order catches defects that single-field validation misses.

### 1.1. Three Levels of Data Verification

Data verification can be organized into three levels to prevent gaps:

1. **Field-level:** Type, format, length, value domain, nullability, and requiredness.
2. **Record-level:** Relationships among fields within the same object, such as start/end dates or total amount and components.
3. **Relationship and transaction-level:** Relationships across multiple records, cardinality, uniqueness, ownership, referential integrity, and atomic updates.

These levels may be enforced across different system layers. The API may check input conditions, the domain service may enforce business rules, and the database may guard integrity constraints. Tests must pinpoint the responsible layer and appropriate verification sources.

### 1.2. Distinguishing Syntax Errors and Semantic Errors

- **Syntax error:** A value cannot be parsed under the required format or structure, e.g., a date string in an invalid format.
- **Semantic error:** Individual values parse cleanly yet contradict a rule or related data, e.g., end date before start date.
- **Relationship error:** Records exist yet are linked improperly, e.g., an existing address belonging to another customer.
- **Integrity error:** An operation violates dataset or transactional constraints, e.g., creating two records with the same unique business key.

Distinguishing these error types yields accurate test data and expected results. Do not use a single generic error message across all failures if the contract requires pinpointing the offending field or relationship.

## 2. Classifying Cross-Field Constraints

Constraints can be expressed as logical comparisons, calculations, conditional dependencies, or state-based rules.

### 2.1. Comparison Constraints

Comparison constraints define ordering or magnitude relationships among values:

- `endDate` must be greater than or equal to `startDate`.
- `minQuantity` must not exceed `maxQuantity`.
- `discountAmount` must not exceed `eligibleAmount`.
- Estimated delivery date must not precede order date.
- Session end time must not precede session start time.

Examples:

| Condition | Valid | Invalid |
|---|---|---|
| `startDate ≤ endDate` | May 10 to May 12 | May 12 to May 10 |
| `min ≤ max` | 1 and 10 | 10 and 1 |
| `paidAmount ≤ orderTotal` | 700,000 and 700,000 | 750,000 and 700,000 |
| `discount ≤ discountCap` | 50,000 and 100,000 | 120,000 and 100,000 |

Clarify whether equality is allowed. "Not earlier than" includes equality; "later than" does not.

### 2.2. Conditional Dependency Constraints

A field is required or permitted only when another field takes a particular value.

Examples:

- If `paymentMethod = BANK_TRANSFER`, `bankAccount` or `bankReference` must be present.
- If `customerType = BUSINESS`, `taxCode` is required.
- If `deliveryMethod = PICKUP`, `shippingAddress` is not required.
- If `invoiceRequired = true`, `invoiceName` and `invoiceAddress` must be valid.
- If `accountType = COMPANY`, `companyName` cannot be blank.

Example table:

| Condition | Dependent Field | Rule |
|---|---|---|
| `paymentMethod = BANK_TRANSFER` | `bankReference` | Required |
| `paymentMethod = CASH` | `bankReference` | Not needed; handle per field policy |
| `customerType = BUSINESS` | `taxCode` | Required and properly formatted |
| `customerType = PERSONAL` | `taxCode` | Optional |
| `deliveryMethod = PICKUP` | `shippingAddress` | Delivery address not required |
| `deliveryMethod = DELIVERY` | `shippingAddress` | Required and owned by customer |

Do not assume an inapplicable field must be `null` if the contract allows omitting the field or storing an empty value. Clarify the distinction among missing field, `null`, empty string, and default value.

### 2.3. Mutual Exclusion Constraints

Certain fields cannot appear together, or only one option may be active.

Examples:

- Choosing pickup forbids simultaneously choosing delivery.
- Only one of email or phone number can be set as primary login identifier if policy requires exactly one.
- A request cannot simultaneously have status `APPROVED` and `REJECTED`.
- A record cannot specify both `discountType = PERCENT` and `discountType = FIXED_AMOUNT` if the model allows only one type.

These can be described as:

- **Exactly one:** Exactly one option is enabled.
- **At most one:** Zero or one option is enabled.
- **At least one:** One or more options are enabled.
- **Mutually exclusive:** Options cannot coexist.
- **Required together:** Fields must all be present or all absent.

Such rules typically require combinatorial tests rather than isolated field tests.

### 2.4. Co-Occurrence Constraints

A group of fields must be provided together or omitted together. For example, providing a phone country code requires providing the phone number; providing an alternate recipient requires both name and contact number.

| Field Group | Co-Occurrence Rule |
|---|---|
| `recipientName`, `recipientPhone` | Both present when using an alternate recipient |
| `bankName`, `bankAccountNumber` | Both present when paying via bank account |
| `latitude`, `longitude` | Must appear together or be absent together |
| `startDate`, `endDate` | Both required when defining a date range |
| `taxCode`, `companyName` | Both required for corporate invoicing |

Test every combination: both present, both missing, first only, second only. This forms a mini decision table.

### 2.5. Calculation and Aggregation Constraints

Fields can relate through formulas:

- `lineTotal = quantity × unitPrice − lineDiscount`.
- `orderTotal = sum(lineTotal) + shippingFee + tax − orderDiscount`.
- `remainingAmount = invoiceAmount − paidAmount`.
- `availableQuantity = onHandQuantity − reservedQuantity`.
- `allocatedBudget = sum(allocations)` must not exceed `budgetLimit`.

When testing, determine the authoritative source of values. If `total` is calculated by the server, tests must verify the server does not trust a client-supplied `total`. If `total` is persisted as a denormalized field for query performance, verify it stays synchronized with line items.

### 2.6. State-Dependent Constraints

Which fields can be updated may depend on the current state:

- Shipping address can only be edited while the order is in `PENDING_PAYMENT` or another permitted state.
- `approvedBy` is populated only when transitioning to `APPROVED`.
- `shippedAt` has a value only once handed over to the carrier.
- `cancelledAt` must be present when the order is `CANCELLED` per data model.
- `paymentCompletedAt` must be present when `paymentStatus = SUCCEEDED`.

Distinguish fields required in the current state from fields legitimately unpopulated in earlier states. An in-progress record may be valid even with certain fields still blank.

## 3. Classifying Relationships Among Records and Entities

Cross-field constraints typically reside within one record; overall relationships extend across multiple records. Relationships to test include references, cardinality, uniqueness, ownership, and consistency across entities.

### 3.1. One-to-One, One-to-Many, and Many-to-Many Relationships

| Relationship Type | Meaning | Example |
|---|---|---|
| One-to-one (1:1) | One record links to at most or exactly one other record | An account has one extended profile |
| One-to-many (1:N) | One parent record owns multiple child records | An order has multiple order items |
| Many-to-many (N:M) | Multiple records on either side can link with each other | Users belong to many groups and each group has many users |

Relationships must be understood from a business perspective, not just table schemas. For example, an order has many line items, yet each line item belongs to only one order. A product can appear across many line items belonging to different orders.

### 3.2. Primary Keys and Foreign Keys

- **Primary key:** Uniquely identifies a record.
- **Foreign key:** References a related record.
- **Unique constraint:** Prevents duplicate values or value combinations within a defined scope.

Tests must verify:

- References to existing records are accepted.
- References to non-existent records are rejected or handled per rules.
- Deleting a parent record behaves properly: cascade, restrict, set null, or soft delete per policy.
- No duplicate business keys are created.
- Child-to-parent links cannot be reassigned across entities without authorization.

### 3.3. Ownership and Tenant Scope

A record may exist yet not belong to the user or organization executing the operation. This is a critical relational constraint.

For example, customer `CUS-A` submits an `orderId` belonging to customer `CUS-B`. Both IDs exist, yet ownership is invalid. The system must reject per access policy and must not leak `CUS-B`'s data.

Tests must distinguish:

- Non-existent ID.
- Existing ID belonging to another user.
- ID in the same tenant outside permission scope.
- ID belonging to another tenant.
- ID belonging to the right user and scope.

These cases may yield different status codes per contract, yet all must verify that unauthorized reads or writes do not occur.

### 3.4. Cardinality and Element Counts

Collection relationships often carry count limits:

- An order must have at least one line item.
- A cart has at most `N` line items.
- An account has at most one active profile.
- An approval form requires at least one approver.
- A group must have at least one administrator.

Test these bounds in three zones: below minimum, at minimum, and above minimum; and similarly for maximum bounds. If limits depend on configuration or roles, record the effective configuration in the test.

### 3.5. Many-to-Many Relationships and Join Records

Many-to-many relationships usually involve a join table or link entity, such as user-group:

- A user can belong to multiple groups.
- A group can have multiple users.
- The `(userId, groupId)` pair cannot repeat if membership is recorded at most once.
- Users can be added to a group only with authorization.
- Removing a membership must not delete the underlying user or group.

Tests must check both the join record and both sides of the relationship. An API might return success yet create duplicate join records or fail to update member counts.

## 4. Modeling Data Dependencies

Before writing test cases, map out related fields and entities. A dependency graph reveals what must be tested and the order in which test data must be prepared.

### 4.1. Cross-Field Dependency Graph

Invoice creation example:

~~~mermaid
flowchart TD
    TYPE["customerType"] --> TAX["taxCode required?"]
    TYPE --> NAME["companyName required?"]
    METHOD["paymentMethod"] --> BANK["bankReference required?"]
    INVOICE["invoiceRequired"] --> INAME["invoiceName required?"]
    INVOICE --> IADDR["invoiceAddress required?"]
    START["startDate"] --> END["endDate >= startDate"]
    QTY["quantity"] --> TOTAL["lineTotal calculation"]
    PRICE["unitPrice"] --> TOTAL
    DISC["discount"] --> TOTAL
~~~

Arrows indicate logical dependencies, not necessarily one-way data flow. For instance, changing `paymentMethod` changes whether `bankReference` is required. Changing `quantity`, `unitPrice`, or `discount` changes `lineTotal`.

### 4.2. Entity Relationship Diagram

Order example:

~~~mermaid
erDiagram
    CUSTOMER ||--o{ ADDRESS : owns
    CUSTOMER ||--o{ ORDER : places
    ORDER ||--|{ ORDER_ITEM : contains
    PRODUCT ||--o{ ORDER_ITEM : referenced_by
    ORDER ||--o{ PAYMENT : has
    ORDER ||--o{ SHIPMENT : has
    WAREHOUSE ||--o{ INVENTORY : stores
    PRODUCT ||--o{ INVENTORY : stocked_as
~~~

The diagram highlights basic relationships to verify. Actual cardinalities may vary: an order might have multiple payment attempts, multiple shipments, or multiple fulfillment warehouses. Always follow the system's confirmed data model.

### 4.3. Determining Data Creation Order

With parent-child relationships, setup typically requires creating records in sequence:

1. Create tenant or organization.
2. Create customer under the tenant.
3. Create address belonging to the customer.
4. Create product and warehouse.
5. Create inventory for the product at the warehouse.
6. Create order for the customer.
7. Create order items referencing products.
8. Create payment transaction or shipment if needed by the test.

During teardown, reverse the order according to referential constraints. If soft deletes or transaction histories are used, perform cleanup through APIs or a fixture manager instead of directly deleting data the system must retain.

## 5. Building a Data Constraint Table

A constraint table translates natural-language rules into traceable verification conditions.

| Constraint ID | Scope | Condition | Outcome on Violation |
|---|---|---|---|
| CON-01 | Date range | `endDate >= startDate` | Reject and specify invalid date range |
| CON-02 | Payment | `BANK_TRANSFER` requires `bankReference` | Reject if reference is missing |
| CON-03 | Invoice | `invoiceRequired = true` requires `invoiceName` and `invoiceAddress` | Reject if any required field is missing |
| CON-04 | Order | An order has at least one `orderItem` | Do not create an empty order |
| CON-05 | Ownership | `address.customerId = order.customerId` | Reject address belonging to another customer |
| CON-06 | Amount | `orderTotal` matches billing components | Server recalculates or rejects per contract |
| CON-07 | Uniqueness | A `transactionReference` is recorded at most once | Reject or return idempotent result |
| CON-08 | Inventory | `reservedQuantity` does not exceed `onHandQuantity` | Do not create over-inventory reservation |
| CON-09 | State | `shippedAt` exists only when order is `SHIPPED` or eligible state | Reject contradictory update |
| CON-10 | Cardinality | Each profile has at most one active record | Reject duplicate active record creation |

In project documentation, add rule sources, owners, risk levels, and verifying test cases. If a rule is ambiguous, mark it as needing confirmation instead of guessing an outcome.

## 6. Designing Tests for Conditional Dependencies

Dependent fields create multiple combinations. Decision tables are an effective tool to identify required test combinations.

Suppose a payment form supports two methods:

- `BANK_TRANSFER`: requires `bankReference`.
- `CASH`: does not require `bankReference`.

### 6.1. Decision Table

| Condition / Action | R1 | R2 | R3 | R4 |
|---|---|---|---|---|
| `paymentMethod` | `BANK_TRANSFER` | `BANK_TRANSFER` | `CASH` | `CASH` |
| `bankReference` present? | Yes | No | Yes | No |
| **Accept request** | X |  | X | X |
| **Reject for missing `bankReference`** |  | X |  |  |

R1 tests bank transfer with a reference. R2 tests the missing required field. R3 and R4 verify the field is optional for cash; if provided under `CASH`, the system must handle it per contract (e.g., ignore or reject inapplicable field).

### 6.2. Illustrative Test Cases

| Test ID | `paymentMethod` | `bankReference` | Result |
|---|---|---|---|
| TC-PAY-01 | `BANK_TRANSFER` | Valid value present | Accept |
| TC-PAY-02 | `BANK_TRANSFER` | Missing | Reject and specify required field |
| TC-PAY-03 | `CASH` | Missing | Accept |
| TC-PAY-04 | `CASH` | Value present | Per confirmed inapplicable-field policy |
| TC-PAY-05 | Unsupported | Value present | Reject invalid payment method |

Test `null`, omitted field, and empty string separately if the API distinguishes them. Do not assume they share the same meaning.

## 7. Designing Tests for Calculation and Aggregation Constraints

Cross-field calculations frequently suffer from rounding bugs, discount ordering issues, numeric type errors, precision loss, or trusting client-supplied values.

### 7.1. Identifying the Authoritative Formula

Suppose a line item is calculated as:

\[
\text{lineTotal} =
(\text{quantity} \times \text{unitPrice}) - \text{lineDiscount}
\]

And the order as:

\[
\text{orderTotal} =
\sum \text{lineTotal} + \text{shippingFee} + \text{tax} - \text{orderDiscount}
\]

Clarify:

- Must `quantity` be a positive integer?
- Is `unitPrice` taken from the client or the catalog?
- Can `lineDiscount` exceed pre-discount amount?
- Is rounding applied per line or only on the order total?
- Is tax calculated before or after discounts?
- Is shipping fee included in the taxable base?
- What is the smallest currency unit stored?
- Does the server compute `orderTotal`, or is a client-supplied value purely informational?

No single calculation order fits every business. The test oracle must reflect the approved formula.

### 7.2. Data and Result Example

Suppose:

- `quantity` = 2.
- `unitPrice` = 100,000 VND.
- `lineDiscount` = 10,000 VND.
- `shippingFee` = 20,000 VND.
- `tax` = 0.
- `orderDiscount` = 5,000 VND.

Then:

- Pre-discount line amount is 200,000 VND.
- `lineTotal` is 190,000 VND.
- `orderTotal` is 205,000 VND.

Tests must verify both computed values and invariants:

- `lineDiscount` is non-negative and does not exceed allowed discountable amount.
- `orderDiscount` does not make the order total negative.
- Order total matches its components.
- The client cannot submit a lower `orderTotal` and trick the server into recording the wrong amount.
- Changing `quantity` or price recalculates the total.
- Rejecting invalid input leaves no partial order or transaction.

### 7.3. Testing Boundaries and Rounding Errors

For multi-term formulas, check:

- Zero values if permitted by rules.
- Minimum and maximum `quantity` values.
- Discount equal to zero, equal to maximum, and exceeding maximum.
- Order total right at tax or free-shipping thresholds.
- Multiplications producing fractional parts.
- Multiple line items accumulating rounding discrepancies.

If money is stored in integer smallest units, compute expected results using the confirmed rounding rules. Do not compare floats with exact equality if the system uses floating-point types; for monetary values, prefer smallest-unit integers or exact decimal types.

### 7.4. Testing Client-Supplied Derived Data

If the server is authoritative for totals, send tampered derived fields to verify the server does not trust them:

- Valid `quantity`, yet client sends a lower `lineTotal`.
- `unitPrice` altered below catalog price.
- `orderTotal` does not equal the sum of line items.
- `discountAmount` exceeds limit.
- `shippingFee` replaced with 0 even though the address does not qualify for free shipping.

The expected result may be that the server ignores client-derived values and recalculates, or rejects the request per contract. Verify persisted data and the actual payment amount, not merely the API response.

## 8. Designing Tests for Parent-Child Relationships and Referential Integrity

Parent-child relationships require testing existence, ownership, element counts, and update/delete behavior.

### 8.1. Order and Line Item Example

Suppose an order must have at least one line item, and each line item references an active product.

| Scenario | Data | Expected Result |
|---|---|---|
| No line items | `orderItems = []` | Reject order creation |
| Single valid line | One `ACTIVE` product, valid quantity | Accept |
| Multiple valid lines | Multiple `ACTIVE` products | Accept within limits |
| Line references non-existent `productId` | ID absent from catalog | Reject |
| Product exists yet is discontinued | Product `status = INACTIVE` | Reject or handle per policy |
| Duplicate product lines | Two lines with same `productId` | Merge or keep separate per confirmed rule |
| Line belongs to another order | `orderItem.orderId` mismatch | Reject invalid association |

### 8.2. Deleting Parent Records

When deleting or deactivating a parent record, clarify child behavior:

- **Cascade delete:** Deleting parent deletes children.
- **Restrict:** Forbids deleting parent while children exist.
- **Set null:** Retains children while clearing reference if nullable.
- **Soft delete:** Marks inactive while preserving history.
- **Archive:** Moves data to archival storage per policy.

Tests must check both child records and API behavior. Do not check only that the parent disappeared from a list. For financial or audit data, cascade deletion is often prohibited.

### 8.3. Updating Relationships

A child record might be reassigned to another parent. Verify:

- Does the actor have permission to change the link?
- Does the new parent exist and remain active?
- Does the move violate cardinality limits?
- Are aggregates on both old and new parents updated?
- Do history and audit logs capture the change?

For instance, reassigning a shipping address from customer A to customer B's order is disallowed even though both records exist.

## 9. Uniqueness and Multi-Record Consistency Constraints

A field may not be unique alone, yet a combination of fields must be unique. For instance, invoice numbers may be unique per tenant, or product codes unique per store.

### 9.1. Single-Field and Composite Uniqueness

| Rule | Example |
|---|---|
| Single-field unique | `email` cannot duplicate within account scope |
| Composite unique | `tenantId + invoiceNumber` must be unique |
| Conditional unique | At most one `ACTIVE` profile per `customerId` |
| Time-scoped unique | One active reservation per `orderId` and `productId` |
| Idempotency | Same `idempotencyKey` within scope creates no new transaction |

Tests must verify uniqueness scope. Two different tenants may legitimately use the same `invoiceNumber` if uniqueness is tenant-scoped. Testing only global uniqueness would enforce a wrong rule.

### 9.2. Testing Uniqueness Under Concurrency

Two requests may both check "does not exist yet" and both insert a record. Sequential tests cannot catch race conditions.

A concurrency test can:

1. Prepare two requests creating the same unique business key.
2. Synchronize dispatch so both execute nearly simultaneously.
3. Verify that at most one record is created.
4. Verify the other request receives a conflict or idempotent response per contract.
5. Read back records to confirm no duplicates exist.
6. Verify no duplicate side effects occur, such as sending two invoices or double-reserving inventory.

A database unique constraint serves as the final safeguard, yet the API must still map errors properly and keep transactions consistent.

## 10. Temporal Constraints and Point-in-Time Validity

Temporal relationships often span multiple fields and states:

- `startAt` is not after `endAt`.
- `createdAt` is not after `updatedAt`.
- `approvedAt` exists only when an approval decision exists.
- `validFrom` is not after `validUntil`.
- `reservationExpiresAt` must be after `reservedAt`.
- `shippedAt` is not earlier than `confirmedAt` per workflow rules.

Clarify time zones, precision, reference clocks, and instant interpretation. A properly formatted date string can denote a different instant if time zone is missing.

### 10.1. Equality at Time Boundaries

Suppose a validity period runs from `validFrom` to `validUntil`, inclusive of both endpoints:

| Case | Timestamp | Result |
|---|---|---|
| Before `validFrom` | `validFrom` minus one time unit | Not yet valid |
| At `validFrom` | Equal to `validFrom` | Valid |
| Inside interval | Between endpoints | Valid |
| At `validUntil` | Equal to `validUntil` | Valid |
| After `validUntil` | `validUntil` plus one time unit | Expired |

If the contract defines a half-open interval `[validFrom, validUntil)`, a value equal to `validUntil` must be treated as expired. Document closed vs. half-open rules before finalizing expected results.

### 10.2. Time Across Distributed Systems

When services run on different clocks, tests may observe timestamp skew. Clarify:

- Authoritative time source.
- Acceptable clock skew tolerance.
- Whether timestamps are generated on client or server.
- Whether UTC is stored and converted to local zone on display.
- Synchronization deadlines across services.
- Behavior when events arrive late or carry timestamps older than current state.

Do not compare timestamps with exact equality if the contract allows clock tolerance. Use approved tolerance windows and verify business ordering.

## 11. Workflow for Designing Cross-Field Constraint Tests

A systematic process prevents missing critical relationships.

### Step 1: Collect Rules from Requirements and Data Models

Read acceptance criteria, business rules, API schemas, entity models, and database constraints in scope. List all fields, entities, and conditions that influence one another.

### Step 2: Classify Constraints

Label each rule: comparison, conditional dependency, mutual exclusion, co-occurrence, calculation, state-based, referential, cardinality, uniqueness, or temporal.

### Step 3: Map Dependencies and Relationships

Use tables or diagrams to visualize which fields depend on which, which entities reference others, and what cardinalities apply.

### Step 4: Determine Partitions and Combinations to Test

For each constraint, select valid/invalid partitions, boundary values, and condition combinations. Use decision tables when multiple conditions jointly determine an outcome.

### Step 5: Define Expected Results Across All Layers

Record response, error fields, state, saved data, unchanged data, and side effects. If multiple interpretations exist, log open questions for confirmation.

### Step 6: Prepare Data and Dependencies

Create parent data before child data, establish baseline relationships and states, configure dependent services, permissions, and verification data sources.

### Step 7: Execute and Verify Integrity

Verify response, re-query stored data, verify relationships, and check invariants. For multi-step transactions, verify rollback or compensation upon constraint violation.

### Step 8: Link and Store Evidence

Attach Constraint ID, Requirement ID, Test Case ID, data used, and execution results. Retain high-value tests for regression whenever rules evolve.

## 12. Techniques for Selecting Combinations Across Constraints

With many fields and domains, combinations grow rapidly. Testing everything is rarely feasible, yet selection must be driven by relationships and risk.

### 12.1. Individual Condition Coverage

Ensure every condition is tested in both satisfied and unsatisfied states while holding remaining conditions at valid representative values. Useful for verifying each constraint independently.

### 12.2. Pairwise Coverage

Pairwise coverage selects test sets so every pair of values across any two conditions appears at least once. It reduces combinations when many fields exist, though it does not guarantee three-way or higher interactions are covered.

Use pairwise when fields are relatively independent. For strongly coupled constraints—such as `paymentMethod` determining whether `bankReference` is required—preserve critical logical combinations explicitly since pairwise generators do not inherently understand semantics.

### 12.3. Decision Tables

When multiple conditions determine an action jointly, build a decision table to enumerate rules. Tables expose missing combinations, contradictory actions, and irrelevant conditions.

### 12.4. Boundary Value Analysis

For numeric or temporal thresholds, apply two- or three-value BVA around boundaries. When a cross-field condition depends on a threshold, hold other fields constant and test just below, at, and just above.

### 12.5. Property-Based Testing

Property-based testing generates diverse datasets and asserts invariants that must always hold, such as:

- `orderTotal` is non-negative.
- `reservedQuantity` never exceeds `onHandQuantity`.
- `endDate` is never before `startDate`.
- Sum of allocated portions equals total allocated amount.
- Each `transactionReference` has at most one successful record within its uniqueness scope.

When a test fails, the framework should save the seed and shrink the input to a minimal reproducible case. Property-based tests complement example-based tests without replacing explicit business expected results.

## 13. End-to-End Example: Creating a Multi-Line Order with Shipping Address

Assume an order creation system with these illustrative rules:

- Order belongs to an active customer.
- Shipping address must belong to that exact customer.
- Order must have at least one line item.
- Each line references an active product with positive integer quantity.
- Server calculates totals from authoritative prices.
- Shipping fee depends on region and service conditions.
- Order and line items are created together in a consistent business transaction.

### 13.1. Data Model

~~~mermaid
erDiagram
    CUSTOMER ||--o{ ADDRESS : owns
    CUSTOMER ||--o{ ORDER : places
    ORDER ||--|{ ORDER_ITEM : contains
    PRODUCT ||--o{ ORDER_ITEM : priced_as
    ADDRESS ||--o{ ORDER : ships_to
    ORDER ||--o{ PAYMENT : paid_by
~~~

### 13.2. Constraint Table

| Constraint ID | Rule | Related Fields / Entities |
|---|---|---|
| ORD-C01 | `customer` must exist and be `ACTIVE` | `order.customerId`, `customer.status` |
| ORD-C02 | `address` belongs to the order's `customer` | `order.addressId`, `order.customerId`, `address.customerId` |
| ORD-C03 | Order has at least one line item | `order`, `orderItems` |
| ORD-C04 | Product on each line must be `ACTIVE` | `orderItem.productId`, `product.status` |
| ORD-C05 | `quantity` is a positive integer | `orderItem.quantity` |
| ORD-C06 | Pricing comes from authoritative source | `product.price`, `orderItem.unitPrice` |
| ORD-C07 | Order total matches lines and fees | `lineTotal`, `shippingFee`, `orderTotal` |
| ORD-C08 | Cannot reserve more than available stock | `quantity`, `inventory.available` |

### 13.3. Representative Test Cases

| Test ID | Data Variation | Expected Result |
|---|---|---|
| TC-ORD-D01 | Existing `ACTIVE` customer, matching address | Accept if other conditions are valid |
| TC-ORD-D02 | Address belongs to another customer | Reject; create no order |
| TC-ORD-D03 | Empty `orderItems` | Reject for missing line items |
| TC-ORD-D04 | Non-existent `productId` | Reject; save no partial order |
| TC-ORD-D05 | Existing product with `INACTIVE` status | Reject line item |
| TC-ORD-D06 | `quantity = 0` or negative | Reject line item |
| TC-ORD-D07 | Client sends `unitPrice` below catalog price | Server recalculates or rejects per contract |
| TC-ORD-D08 | Client-supplied `orderTotal` mismatches | Server does not record wrong total |
| TC-ORD-D09 | Quantity exceeds inventory | Reject or return out-of-stock result |
| TC-ORD-D10 | Two requests concurrently reserve last unit | At most one reservation succeeds |

### 13.4. Inconsistent Data Scenario

**Objective:** Ensure the system does not create an order when the address does not belong to the customer.

Preconditions:

- `CUSTOMER-A` and `CUSTOMER-B` both exist and are `ACTIVE`.
- `ADDRESS-B` belongs to `CUSTOMER-B`.
- `CUSTOMER-A` has permission to place orders.
- Product and inventory are valid.

Steps:

1. `CUSTOMER-A` sends an order creation request.
2. Request references `addressId` of `ADDRESS-B`.
3. Server verifies ownership relationship.

Expected result:

- Request is rejected per contract.
- No order record is created.
- No order items are created.
- No inventory is reserved.
- No `OrderCreated` event is emitted.
- `CUSTOMER-B`'s data is not leaked in the error response.

Checking all side effects is essential. If the API returns an error yet already reserved stock before checking address ownership, the system still violates data integrity.

### 13.5. Tampered Calculation Scenario

**Objective:** Ensure the server does not trust client-supplied totals.

Preconditions:

- Active product has an authoritative price of 100,000 VND.
- Quantity is 2.
- No discounts or extra fees in this example.
- Account and address are valid.

Steps:

1. Client sends `quantity = 2`.
2. Client sends `unitPrice = 1,000` VND and `orderTotal = 2,000` VND.
3. Server looks up price from authoritative source.

Expected result depends on contract:

- Server ignores client price and calculates total from authoritative price, or
- Server rejects due to mismatched price data.

In either case, no payment transaction for 2,000 VND may be created if the authoritative price yields a different total. Tests must inspect the order record, payment intent, and emitted events.

## 14. Testing Atomicity and Side Effects

When a constraint is violated mid-way through a multi-step transaction, the system must ensure no partial data remains outside policy.

### 14.1. Atomicity

Atomicity means a group of changes is treated as one unit: all succeed together, or rollback/compensation runs as designed.

For example, order creation involves:

1. Create order.
2. Create order items.
3. Reserve inventory.
4. Create payment intent.
5. Emit `OrderCreated`.

If step 2 fails, verify whether the order rolls back. If step 3 succeeds yet step 4 fails, does the system release the reservation or retain a pending state? These are business and architectural rules that must be confirmed.

### 14.2. What to Check Upon Rejection

When data is invalid, verify:

- No parent record is created if policy requires full rejection.
- No orphaned child records are created.
- Inventory quantities remain unchanged.
- No unintended transactions or reservations are created.
- No success events are published.
- Aggregates or caches are not updated to wrong values.
- Audit logs record per policy without storing sensitive data.

### 14.3. Rollback and Compensation

Within a single database transaction, rollback reverts uncommitted changes. Across distributed systems, actions already executed in external services may not roll back directly; the system requires compensation.

Tests must verify the final outcome, operation history, and idempotency of compensating actions. Do not verify only that the final record is gone; confirm reservations were released, transactions canceled or refunded per policy, and no duplicate side effects occurred.

## 15. Writing Test Cases and Expected Results for Cross-Field Constraints

A test case must state clearly which constraint is under test and how input data triggers it.

### 15.1. Required Fields

| Field | Content |
|---|---|
| Test Case ID | Unique identifier |
| Requirement / Constraint ID | Source requirement and constraint |
| Relationship scope | Involved fields or entities |
| Preconditions | State and baseline data |
| Input data | Concrete values and relationships among them |
| Action | Operation performed |
| Expected response | API or UI outcome |
| Expected data state | Data created, updated, or left unchanged |
| Expected side effects | Events, reservations, notifications, or audit |
| Verification source | API, database, event log, or authoritative service |
| Cleanup | How to restore and clean up data |

### 15.2. Given–When–Then

Date constraint example:

~~~gherkin
Scenario: Reject date range where end date precedes start date
  Given user has permission to create schedules
  And startDate is 2026-12-12
  And endDate is 2026-12-10
  When user submits schedule creation request
  Then system rejects request due to invalid date range
  And no schedule record is created
  And no ScheduleCreated event is emitted
~~~

Ownership constraint example:

~~~gherkin
Scenario: Prevent customer from using another customer's address
  Given CUSTOMER-A is active
  And ADDRESS-B belongs to CUSTOMER-B
  When CUSTOMER-A creates an order with ADDRESS-B
  Then system rejects per ownership policy
  And no order or line items are created
  And no inventory is reserved
~~~

Examples assume rules are confirmed. If error messages, status codes, or persistence behaviors are undefined, clarify them before finalizing detailed expected results.

## 16. Constraint Traceability and Change Management

Cross-field constraints frequently appear across multiple documents: business requirements, API schemas, data models, and code. Stable IDs are required so teams know which tests are impacted when a rule changes.

Example matrix:

| Requirement ID | Constraint ID | Test Case ID | Evidence |
|---|---|---|---|
| BR-ORD-01 | ORD-C02 | TC-ORD-D02 | API response, no order record |
| BR-ORD-02 | ORD-C03 | TC-ORD-D03 | Validation response, no order item |
| BR-ORD-03 | ORD-C07 | TC-ORD-D08 | Order total and payment intent |
| BR-INV-01 | ORD-C08 | TC-ORD-D10 | Reservation and inventory ledger |
| BR-PAY-02 | PAY-C04 | TC-PAY-02 | Payment record and idempotency key |

When a rule changes, evaluate:

- Did field domains change?
- Did conditional dependencies change?
- Did relationships or cardinalities change?
- Is legacy data still valid?
- Do API schemas or database constraints need migration?
- Which test cases need updates or regression runs?
- Must existing data be transformed or historical records handled?

A change such as allowing multiple billing addresses can affect relational models, APIs, test fixtures, permissions, and invoicing tests. Updating only one input test may be insufficient.

## 17. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Testing only individual fields | Misses contradictory values across fields | Build a cross-field constraint list |
| Merging null, missing, and empty string | Misses API contract distinctions | Test each representation separately when meaningful |
| Ignoring ownership checks | May link another user's records | Verify tenant, owner, and access scope |
| Not identifying authoritative data sources | Client can submit spoofed prices or totals | Verify server recalculates or checks authoritative source |
| Skipping cardinality | Creates empty orders or exceeds item limits | Test below, at, and above bounds |
| Checking parent records only | Child records may become orphaned or mislinked | Verify bidirectional relationships and cleanup |
| Skipping concurrency uniqueness tests | Creates duplicates due to race conditions | Run race tests and re-read records |
| Verifying response only | Invalid side effects may still persist | Check database, events, reservations, and ledger |
| Leaving rounding undefined | Unstable expected results | Lock numeric types, units, and calculation order |
| Ignoring time and time zones | Hard-to-reproduce timing boundary bugs | Record clock, time zone, and precision |
| Skipping rollback or compensation checks | Partial state remains after rejection | Verify final state and all side effects |
| Reducing combinations too aggressively | Misses interactions among conditions | Combine decision tables, pairwise, and risk-based testing |

## 18. Review Checklist Before Finalizing Test Design

**Cross-field constraints**
- Are comparison, conditional dependency, mutual exclusion, and co-occurrence fields identified?
- Do requiredness conditions depend on type, state, or method?
- Are formulas and rounding rules clear?
- Do temporal constraints specify time zones and endpoint inclusivity?
- Are null, missing fields, and empty strings distinguished?

**Entity relationships**
- Are 1:1, 1:N, and N:M relationships modeled accurately?
- Are foreign keys, ownership, and tenant scopes tested?
- Do minimum/maximum cardinalities have boundary tests?
- Are single-field, composite, and conditional unique rules clear?
- Do delete, deactivate, and relationship-update operations have defined behaviors?

**Integrity and side effects**
- Can parent-child records be created partially?
- Upon rejection, do rollback or compensation run properly?
- Are events, reservations, payment intents, and audit logs checked?
- Do concurrency tests confirm no duplicate records or side effects?
- Is the authoritative data source for each outcome clear?

**Tests and traceability**
- Does every constraint have a Constraint ID and requirement link?
- Are valid, invalid, and boundary tests included?
- Are both single conditions and high-risk combinations tested?
- Do expected results state response, state, data, and side effects?
- Is test data reproducible, isolated, and cleanly torn down?
- Is evidence sufficient to pinpoint the exact violated constraint?

## 19. Conclusion

Cross-field constraints and overall data relationships ensure that data is not only valid field by field, yet also remains consistent when combined into records, collections, and business workflows. Identify comparison, conditional dependency, mutual exclusion, co-occurrence, calculation, state, referential, cardinality, uniqueness, and temporal rules.

Start test design from dependency and relationship models, then pick representative inputs, boundary values, and risk-driven combinations. Every test must verify the response alongside persisted data, entity links, and side effects. When constraints carry stable IDs linked to requirements, test cases, and evidence, teams can assess meaningful coverage, catch contradictory data, and maintain integrity as the system evolves.
