# Check constraint

## 1. Where does CHECK protect business rules?

`CHECK` is a constraint declaring a condition that data written to the database must satisfy according to the DBMS's semantics. It fits rules decidable from a single record's values, such as a quantity having to be positive, a discount not exceeding the original price, or two timestamps having a valid ordering.

In business logic security, `CHECK` adds another enforcement point at the data store. An attacker might bypass the UI, call an API directly, or exploit an import path that lacks validation. If the constraint is actively enforced in the database, those write paths still cannot persist a record that violates the declared condition.

For example, the application requires purchase quantity to be greater than 0, yet a legacy endpoint accepts `quantity = -3`. If inventory deduction uses the negative value, stock could increase or the order total could be miscalculated. A `CHECK (quantity > 0)` constraint blocks negative values at the storage layer even when the endpoint forgets to check.

However, `CHECK` does not know who is allowed to edit prices, whether an approval is genuinely valid, or whether an operation has already occurred. Design must use it within its proper scope, combined with object-level authorization, transactions, state machines, and operation identifiers.

## 2. Distinguish CHECK from other mechanisms

| Mechanism | Question protected | Example |
|---|---|---|
| Data type | Can the value be represented in the chosen type and precision? | Integer quantity, decimal currency amount with bounded scale |
| `NOT NULL` | Does a required field have a value? | Every order line must have a quantity |
| `CHECK` | Do the record's values satisfy the expression? | Positive quantity, discount not exceeding gross price |
| `UNIQUE` | Does a defined key duplicate another? | One operation identifier within a business scope |
| `FOREIGN KEY` | Does the reference match a declared relationship? | Order line belongs to an existing order |
| Authorization and app logic | Is the caller allowed to perform this action? | Staff may only edit products in their assigned scope |
| Transactions and coordination | Do concurrent changes preserve shared invariants? | Stock reservation and reservation record succeed together |

Do not replace `UNIQUE` with an application check that "no similar row was seen". Likewise, do not replace authorization checks with `CHECK (tenant_id > 0)`: a positive tenant ID can still be a tenant the caller is not permitted to access.

The mechanisms complement one another. A quantity field typically needs an integer type, `NOT NULL`, `CHECK`, and business validation logic at execution time.

## 3. Crucial semantics: FALSE differs from UNKNOWN

### 3.1. CHECK does not replace NOT NULL

In standard SQL semantics used in the examples below, a `CHECK` expression is violated when it evaluates to `FALSE`. Results of `TRUE` or `UNKNOWN` are not rejected by that constraint itself. `UNKNOWN` typically occurs when a comparison involves a `NULL` operand.

Consider the declaration:

```sql
quantity INTEGER CHECK (quantity > 0)
```

| `quantity` value | `quantity > 0` result | Rejected by this CHECK? |
|---|---|---|
| `3` | `TRUE` | No |
| `0` | `FALSE` | Yes |
| `-3` | `FALSE` | Yes |
| `NULL` | `UNKNOWN` | No |

If quantity is a required field, declare separately:

```sql
quantity INTEGER NOT NULL,
CONSTRAINT ck_order_line_quantity_positive CHECK (quantity > 0)
```

Do not use `quantity <> NULL` to test for presence. SQL uses `IS NULL` or `IS NOT NULL` for that purpose.

### 3.2. Status lists also have a NULL trap

```sql
status VARCHAR(24) CHECK (status IN ('DRAFT', 'APPROVED', 'CANCELLED'))
```

This declaration restricts non-null strings, but does not require `status` to have a value. If the business does not accept missing status, `NOT NULL` is needed alongside the list constraint.

`DEFAULT` also does not replace `NOT NULL`: a write path can explicitly supply `NULL` instead of omitting the column to trigger the default.

### 3.3. NULL may be an allowed business state

For instance, a validity window must have a start time but may omit an end time:

```sql
starts_at TIMESTAMP NOT NULL,
ends_at TIMESTAMP,
CONSTRAINT ck_validity_time_order
    CHECK (ends_at IS NULL OR ends_at > starts_at)
```

Here `NULL` for `ends_at` is defined to mean open-ended. If the business requires an end time, use `NOT NULL`; do not accidentally let `NULL` comparisons decide policy.

Temporal types, time zones, and point-in-time storage conventions must be chosen consistently with the DBMS. The expression only validates the ordering of stored values; it does not fix how clients interpret time.

## 4. Designing an order line with clear invariants

SQL examples in this article illustrate principles and are not tied to a specific DBMS version. During implementation, verify syntax, data types, and constraint enforcement modes of the system in use.

Suppose the example's policy is:

- Each line has between 1 and 10,000 units; this is an illustrative limit for this business case.
- `gross_amount` is the line's pre-discount total, not unit price.
- `discount_amount` is non-negative and does not exceed `gross_amount`.
- `net_amount` equals `gross_amount` minus `discount_amount`.
- Monetary fields in the example share the same currency unit and defined rounding rules.

```sql
CREATE TABLE order_line (
    tenant_id BIGINT NOT NULL,
    line_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    gross_amount DECIMAL(18, 2) NOT NULL,
    discount_amount DECIMAL(18, 2) NOT NULL,
    net_amount DECIMAL(18, 2) NOT NULL,

    CONSTRAINT pk_order_line
        PRIMARY KEY (tenant_id, line_id),
    CONSTRAINT ck_order_line_quantity
        CHECK (quantity > 0 AND quantity <= 10000),
    CONSTRAINT ck_order_line_gross_nonnegative
        CHECK (gross_amount >= 0),
    CONSTRAINT ck_order_line_discount_nonnegative
        CHECK (discount_amount >= 0),
    CONSTRAINT ck_order_line_discount_within_gross
        CHECK (discount_amount <= gross_amount),
    CONSTRAINT ck_order_line_net_consistent
        CHECK (net_amount = gross_amount - discount_amount)
);
```

These constraints ensure consistency among stored values. They do not prove that `gross_amount` is a valid price from the price list, that the caller is permitted to apply the discount, or that the user accepted the amount.

A request sending all three monetary values as 0 can satisfy the monetary conditions in this example. If free items are permitted only under a separate policy, that policy must be checked at pricing and approval time. Do not assume a valid formula implies authoritative pricing.

If `net_amount` can always be derived from the other two fields, consider not storing it redundantly or using generated columns if supported by the DBMS. If stored to meet specific requirements, the constraint prevents the three fields from drifting out of sync.

## 5. Numeric types, precision, and data before CHECK runs

### 5.1. CHECK evaluates values under the storage model

Input parsing, type conversion, magnitude clamping, or rounding can occur before or during writes depending on the DBMS and driver. Therefore, distinguish what the user submits from what the constraint expression actually evaluates.

Do not use `CHECK` to replace input precision rules. If the business accepts only two decimal places, the application must decide whether to reject or round inputs with extra digits and communicate per contract. Do not let an implicit cast quietly decide a price the user never confirmed.

### 5.2. Avoid monetary formulas based on binary floating-point

For money and quantities requiring exact decimal arithmetic, use an appropriate decimal type or an integer representing the defined minor unit. In Java, `BigDecimal` represents and computes decimals under explicit rules; scale, rounding mode, and value bounds must still be chosen.

With binary floating-point, equality checks between computed results may not match business intent. Adding an arbitrary tolerance to `CHECK` can permit unwanted values; resolve the numeric model and rounding rules first.

### 5.3. Bound domains and avoid overflow

Addition, subtraction, or multiplication expressions can overflow the data type range under DBMS rules. Choose precision for both columns and expressions, bound inputs, and test boundary values.

Do not assume that if individual values fit their columns, multiplying them is always representable. With very large quantities and unit prices, the total can overflow even when each operand is individually valid.

## 6. Checking state shape and approval evidence

A price change request may require rules on data completeness:

- Status belongs to the allowed list.
- Approver and approval timestamp are either both present or both absent.
- `APPROVED` status must include approver information.
- Under the illustrative policy, the requesting account cannot be the approving account.

```sql
CREATE TABLE price_change_request (
    tenant_id BIGINT NOT NULL,
    request_id BIGINT NOT NULL,
    requested_by BIGINT NOT NULL,
    status VARCHAR(24) NOT NULL,
    approved_by BIGINT,
    approved_at TIMESTAMP,
    revision BIGINT NOT NULL,

    CONSTRAINT pk_price_change_request
        PRIMARY KEY (tenant_id, request_id),
    CONSTRAINT ck_price_change_status
        CHECK (status IN ('DRAFT', 'PENDING_APPROVAL', 'APPROVED', 'CANCELLED')),
    CONSTRAINT ck_price_change_approval_pair
        CHECK (
            (approved_by IS NULL AND approved_at IS NULL)
            OR
            (approved_by IS NOT NULL AND approved_at IS NOT NULL)
        ),
    CONSTRAINT ck_price_change_approved_evidence
        CHECK (status <> 'APPROVED' OR approved_by IS NOT NULL),
    CONSTRAINT ck_price_change_separate_accounts
        CHECK (approved_by IS NULL OR approved_by <> requested_by),
    CONSTRAINT ck_price_change_revision
        CHECK (revision >= 0)
);
```

This model permits retaining approval details in some other states for history per policy. It does not mandate clearing approval details in every non-`APPROVED` state. If the business has different requirements, express them explicitly rather than leaving unconsidered combinations possible.

These constraints verify only the shape and relationships of stored values. They do not prove:

- `approved_by` is the user performing the current operation.
- That account holds the appropriate role or approval limit.
- Two distinct accounts belong to two independent individuals as required by control policies.
- The approved content matches the current price version, product, and beneficiary.
- The user is permitted to transition from the prior state to `APPROVED`.

Values such as `requested_by`, `approved_by`, and timestamps must be set by the server from authoritative sources. Do not take them verbatim from the request and treat passing `CHECK` as completed approval.

## 7. CHECK does not enforce a state machine by itself

### 7.1. Valid state differs from valid state transition

`CHECK (status IN (...))` prevents an undefined status string. It does not compare the old state against the new state to decide whether a transition is allowed.

A `CANCELLED` record updated to `APPROVED` can still satisfy the allowed status list and evidence fields, even though business rules forbid reopening cancelled requests.

The source state must be checked at the update boundary. Illustrative SQL example:

```sql
UPDATE price_change_request
SET status = 'APPROVED',
    approved_by = :trusted_actor_id,
    approved_at = :trusted_now,
    revision = revision + 1
WHERE tenant_id = :trusted_tenant
  AND request_id = :request_id
  AND status = 'PENDING_APPROVAL'
  AND revision = :expected_revision
  AND requested_by <> :trusted_actor_id;
```

Parameters prefixed with `:` illustrate data-access bind parameters. Before applying, the server must still verify approval authority, object scope, and approved content. Zero updated rows is not success: the state or revision may have changed, conditions may not be met, or the object may lie outside the permitted scope.

### 7.2. Passing time does not re-run CHECK automatically

A tempting mistake is declaring a condition like "expiration must be greater than current time" to prove a voucher remains valid.

Even where such expressions are allowed, the clock crossing the expiration timestamp does not trigger an update statement to re-evaluate every row. Whether temporal functions are permitted in constraints also depends on the DBMS.

Separate the two goals:

- Structural validation, such as `expires_at > issued_at`, suits a condition over stored values.
- Point-in-use validity checks, such as comparing `expires_at` against an authoritative clock, belong to execution-time logic.

Do not substitute a point-in-use rule with the fact that the data was once valid when written.

## 8. Limits with multiple rows, multiple tables, and access control

### 8.1. Do not use CHECK as a system-wide aggregate query

The following rules do not depend on a single record alone:

| Invariant | Why is a single-row CHECK insufficient? |
|---|---|
| Total vouchers issued from one approval do not exceed quota | Must consider multiple issuances or a protected counter |
| Promo code used only once within a scope | Requires uniqueness arbitration across rows |
| Total reserved quantity does not exceed inventory | Requires coordinating stock levels and concurrent reservations |
| At least one authorized approver always remains | Two transactions can modify two different users |
| Related objects must belong to the same tenant | Requires appropriate relationships or scope queries/constraints |

Not all DBMSs permit arbitrary queries or functions inside `CHECK`. Even when calling a function that reads other data is possible, do not infer that changes to the read data will trigger re-validation or be properly arbitrated under concurrency.

For cross-row invariants, choose `UNIQUE`, suitable foreign keys, an atomically updated aggregate, or an appropriate transaction/locking protocol. Triggers can assist with some rules in a given DBMS, but they must also be designed and concurrency-tested; the label "trigger" does not create guarantees by itself.

### 8.2. Type-valid tenant does not prove object-level authorization

`CHECK (tenant_id > 0)` only restricts the numeric domain. It does not prove the caller belongs to that tenant. Likewise, `owner_id IS NOT NULL` does not prove the caller may act for the owner.

Obtain the tenant from the authenticated context, apply scope conditions in queries, and verify authorization for the action. Complementary database mechanisms such as composite key relationships or access policies may be added if the system uses them; `CHECK` does not replace those layers.

### 8.3. An existing approval does not validate arbitrary content

A non-null `approval_id`, or even a foreign key to an existing approval, does not prove that approval applies to the current data row. Content, version, target object, and scope must be bound per policy.

Do not turn `CHECK (approval_id IS NOT NULL)` into proof that any discount amount has been approved.

## 9. CHECK and concurrent writes: preventing negatives does not prevent overselling

Suppose the inventory table has `available INTEGER NOT NULL` and `CHECK (available >= 0)`. Two workers both read `available = 10`, each sells 6, and each computes the new value 4.

If both write `available = 4`, each final record is non-negative. `CHECK` does not detect that the system has confirmed selling 12 units total. This is a lost-update bug and a failure of the business execution boundary.

An appropriate approach is a conditional update of the available quantity at the authoritative write source:

```sql
UPDATE stock
SET available = available - :quantity
WHERE tenant_id = :trusted_tenant
  AND sku = :sku
  AND :quantity > 0
  AND available >= :quantity;
```

In a database with suitable transaction guarantees, this statement combines the guard and decrement at the write boundary rather than writing back a value computed from a stale snapshot. Handle affected row counts, contention, or transaction errors per DBMS behavior. Do not confirm the sale unless the decrement succeeds and commits.

`CHECK (available >= 0)` remains useful as an extra guardrail against other write paths. However, it does not prevent increasing inventory: if the decrement parameter is negative, subtraction can increase stock while the constraint still holds. Thus, **command** domain and **state** domain must be validated separately.

Consumption/reservation records, intent identifiers, and quantity updates must be coordinated within a transaction when they form an atomic effect. If two write regions are independent, each may stay non-negative locally while total commitments exceed shared inventory. Local `CHECK` provides no distributed consistency guarantee.

## 10. Transactions, constraint errors, and Java write paths

### 10.1. Do not let a single-row error turn into unintended partial success

An import may write many rows. If a middle row violates `CHECK`, the effect on the statement and transaction depends on the DBMS, driver, and transaction boundary. Do not assume catching the exception and continuing is always safe.

If the contract is all-or-nothing for the entire import, wrap the proper scope in a transaction and roll back on error. If partial success is allowed, define the atomic unit, committed row counts, and failure handling clearly. A `FAILED` job status does not undo chunks already committed earlier.

Some errors are only observed by the application at flush or commit depending on the data-access layer. Completing a loop does not prove the import succeeded.

### 10.2. Update dependent fields within an appropriate boundary

With `net_amount = gross_amount - discount_amount`, updating individual fields in separate statements can create intermediate states that violate the constraint. Send a consistent change for dependent fields rather than disabling `CHECK` to let invalid states pass.

Evaluation timing and whether a constraint can be deferred depend on the DBMS. Do not assume a later fixing statement will rescue an earlier statement that was already rejected.

### 10.3. Validate in Java for good feedback, in the database to block bad data

The application should validate required fields, domains, and numeric rules early to return clear errors. Database constraints remain necessary because of concurrency and alternate write paths.

The following Java snippet only illustrates accepting a non-negative monetary amount with exactly two decimal places:

```java
BigDecimal amount = new BigDecimal(input);
if (amount.signum() < 0) {
    throw new IllegalArgumentException("Amount must not be negative");
}
amount = amount.setScale(2, RoundingMode.UNNECESSARY);
```

This is a partial snippet and omits missing/malformed `input` checks, upper bounds, authorization, and pricing rules. `UNNECESSARY` reflects a choice in this example not to accept lossy rounding; another business case may choose another rounding rule and must apply it consistently.

With JDBC, bind decimals using an appropriate method such as `setBigDecimal`, use prepared statements, and define explicit transaction boundaries. With an ORM, input validation annotations do not prove the live schema actually has `CHECK`; manage migrations and verify schema state.

## 11. Adding CHECK to a system with existing data

### 11.1. Inspect legacy data before enforcing policy

A new constraint may uncover existing invalid rows. Do not just edit the table creation script for new environments and assume running environments are protected.

The migration process should consider:

1. Stating the invariant precisely, including the meaning of `NULL`, zero values, and business exceptions.
2. Measuring and classifying potentially violating existing data using queries within permitted scope.
3. Determining how to remediate each data category with appropriate evidence and business decisions.
4. Coordinating application write-path deployments so bad data stops being created.
5. Creating/activating the constraint and verifying enforcement state and legacy data validation state per the DBMS.
6. Monitoring errors and any write paths still violating after rollout.

Some DBMSs separate enforcement for new data from validation of existing data. If using such a feature, clearly distinguish "blocking bad new writes" from "all legacy data verified". Do not infer both merely because the constraint name appears in the schema.

### 11.2. Do not fix data with convenient but business-wrong rules

For example, do not turn every negative amount into 0 just to make a migration pass. Negative numbers may be corrupt data, an adjustment type modeled in the same table, or evidence of a vulnerability requiring investigation.

If the business has credit/debit entries, establish the right sign model and entry types before banning negative values. If cancelled orders retain historical lines, do not apply a new rule in a way that breaks representing valid history.

Data cleanup must preserve links and audit trails, avoiding a state that looks arithmetically clean while erasing real-world effects that already occurred.

### 11.3. Avoid a gap between inspection and activation

A query checking legacy data reflects only a point in time. While the migration prepares the constraint, other writers may insert more invalid data.

A rollout strategy aligned with the DBMS is needed: coordinate application versions, manage write paths, and choose a constraint addition/validation approach with the desired guarantees. Evaluate lock impact, validation duration, and migration recovery plans before applying on large datasets.

Do not grant the application account privileges to disable constraints to retry requests. Import tools, batch jobs, and admin scripts must also be inside the control model; a privileged write path can undermine guarantees the API relies on.

## 12. Error handling without leaking data or hiding incidents

### 12.1. Map errors by known constraints

Clear constraint names help operations tell which invariant was violated. The data-access layer can map recognized errors to business error codes, such as out-of-range quantity or inconsistent monetary amounts.

Do not assume every data integrity error is a `CHECK`. `NOT NULL`, `UNIQUE`, foreign key, or type-conversion errors must be distinguished using driver and DBMS capabilities. In Java, information from `SQLException` or framework-wrapped exceptions should pass through a proper mapper; do not rely solely on a free-form message string.

Do not return raw database error messages, SQL, internal table names, or sensitive values to clients. The response may indicate the violated field or rule within what the caller is permitted to know.

### 12.2. Do not turn constraint errors into infinite retries

Resending the same negative quantity will not make it valid. This is usually an error requiring data or command correction, not a transient error for automatic retry.

Distinguish:

- Values definitively outside the domain: reject and require correcting the content.
- Conflicts because underlying data changed: re-evaluate the command under authorization and invariants; never drop the constraint.
- Unknown commit outcome due to connection failure: look up the operation identifier before re-executing.
- System errors or unrecognized mappings: preserve evidence and handle under the corresponding error policy.

Do not catch a `CHECK` error, replace the amount or status with another value, and report success unless doing so is part of a user-accepted business contract.

### 12.3. Monitor errors to uncover weak write paths

Violations can stem from application bugs, inconsistent rounding settings, legacy imports, or abuse probing. Monitor by constraint name/rule code, write path, deployment version, and appropriate scope.

There is no need to log full request payloads or personal data. A sudden spike in error rate requires investigation, though blocks by a constraint do not by themselves prove bad data was committed.

## 13. Abuse scenarios and protection boundaries

| Scenario | What can CHECK block? | What other mechanisms are still needed? |
|---|---|---|
| Sending negative quantity | Blocks rows with `quantity <= 0` per example schema | Command domain validation on paths that do not store that row |
| Sending `NULL` to evade comparison | Standalone CHECK may not block | `NOT NULL` or explicitly expressed NULL rules |
| Discount exceeding total | Blocks `discount_amount > gross_amount` | Authoritative base price and discount approval |
| Setting all monetary values to 0 | May still satisfy arithmetic formulas | Free-item policy, pricing, and price-change authorization |
| Submitting an approver ID different from creator | May satisfy the two-different-IDs rule | Trusted principal identification, approval authority, and approved content |
| Transitioning directly from cancelled to approved | Target state may still be in the allowed list | State machine, source state, and revision |
| Two sales both reading stock 10 and writing 4 | Both final values remain non-negative | Atomic updates and business confirmation boundary |
| Reusing an approval across multiple requests | Each individual row may be valid | Uniqueness per intent/approval and idempotency |
| Modifying another tenant's object | Tenant ID may still be domain-valid | Object-level authorization and server-side scope filters |
| Using a voucher after expiration | Stored timestamps may still be ordered | Point-in-use validity checks |
| Import bypassing UI validation | Blocks bad values covered by enforced constraints | Transactions, import authorization, and all remaining rule checks |
| Disabling constraints to load data | Constraint no longer protects that path | DDL privilege management, migration controls, and re-verification |

A good guardrail makes accurate promises: `CHECK` protects the declared expressions that are actively enforced. It should not be described as proof that every row was authorized, approved, and processed with valid business history.

## 14. Testing CHECK and related boundaries

Tests must run against the target DBMS and real schema in the test environment when verifying constraint behavior. A unit test calling only a Java validation function does not prove the database rejects other write paths.

| Test case | Expected verification |
|---|---|
| `quantity = 1` and `quantity = 10000` in example schema | Valid boundary values are persisted if other conditions hold |
| `quantity = 0`, `-1`, `10001` | Rejected by the quantity constraint |
| `quantity = NULL` | Rejected by `NOT NULL`, not relying on comparison with NULL |
| `discount_amount = 0` | Permitted under the example schema policy |
| `discount_amount = gross_amount` | Permitted arithmetically; free-item policy checked separately |
| Negative discount or discount greater than gross price | Rejected by the corresponding constraints |
| `net_amount` differs from difference of the other two fields | Rejected; not silently fixed after error |
| A required monetary field is NULL | Blocked by `NOT NULL` |
| NULL end time in a model permitting open-ended windows | Permitted under declared temporal policy |
| End time equal to or before start time | Rejected in a model requiring strict greater-than |
| `status = NULL` or a string not in the list | Blocked by `NOT NULL` or status CHECK respectively |
| Only approver or only approval timestamp present | Blocked by the paired-fields constraint |
| APPROVED status missing approval info | Blocked by the data-shape constraint |
| Creator and approver have the same ID | Blocked under the example's account-separation policy |
| Request spoofing a different approver ID | API does not use spoofed input as evidence; do not expect CHECK to identify real users |
| Updating a valid row to an invalid value | UPDATE is also blocked by active constraints |
| Writing directly via JDBC or import path | Same database invariants still hold |
| Input with extra decimal digits or near numeric limits | Rejection/rounding matches policy, not unintended type coercion |
| Two workers consuming the same stock concurrently | Duplicate effect not confirmed merely because stored values are non-negative |
| Error mid-way through an atomic import | No changes from rolled-back transaction remain; success reported only after commit |
| Legacy violating data when adding constraint | Migration detects and handles via process; validation state accurately recorded |
| Clock passing voucher expiration time | Usage step rejects by time; do not rely on CHECK re-running itself |

Separate schema domain tests from authorization and state-machine tests so it is clear which layer protects what. When testing data rejection, verify both final persisted state and transaction outcome, not just exception text.

Valid cases must also be tested. An overly strict constraint can block valid states such as an approved full discount or an open-ended validity interval if the business permits them. In that case, fix the model to match policy rather than letting a special write path bypass the constraint.

## 15. Questions to finalize during design

- Can the condition truly be decided from a single record, or does it depend on external data/history?
- What do NULL, zero, negative values, and equal boundaries mean in the business domain?
- Do required fields have `NOT NULL` rather than relying only on comparison expressions?
- Are numeric types, precision, units, and rounding consistent from Java to the database?
- Does the constraint check only approval shape, or are separate authorization and content bindings needed?
- Do state transitions verify source state, revision, and actor on the server?
- Do concurrent writes, imports, and batch paths all preserve the invariant?
- Are constraints actively enforced, and to what extent has legacy data been validated?
- Are errors mapped clearly without exposing SQL or sensitive data?
- Are there privileged paths allowed to disable or skip constraints that the application hasn't accounted for?

An effective `CHECK` expresses a concrete invariant with a clear condition, combined with proper data types and NULL rules. Paired with object-level authorization, a state machine, and appropriate transactions, it gives the system a durable barrier against write paths that lack validation or intentionally submit bad data.
