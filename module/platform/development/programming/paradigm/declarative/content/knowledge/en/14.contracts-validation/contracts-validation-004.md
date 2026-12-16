# Cross-Field Constraints and State-Dependent Conditions

A data field may be valid in isolation yet make the entire object invalid when combined with another field. An end date may be properly formatted yet earlier than the start date. A shipping address may be a valid string yet missing when the fulfillment method is home delivery. An order may contain enough information to be saved in draft state yet lack the requirements to transition to confirmed state.

These are **cross-field constraints** and **state-dependent constraints**. They describe relationships among multiple values or conditions that must hold at a particular state or state-transition point. Declaring these relationships makes business rules explicit, consistent, and testable.

A key distinction is that an invariant describes what must always be true for an object in a valid state; a transition guard describes the conditions under which an action is allowed to move an object from its current state to a new state. The two rule types are related, yet neither can replace the other.

## 1. Single-Field Constraints and Cross-Field Constraints

A single-field constraint checks one value independently:

- Does the email match the format accepted by the system?
- Is the quantity greater than 0?
- Does the order code match the pattern?
- Does the status belong to the allowed value set?

A cross-field constraint checks the relationship between two or more values:

- The end date must be greater than or equal to the start date.
- If the fulfillment mode is `DELIVERY`, a delivery address must be provided.
- If the payment method is `CARD`, a payment token must be provided.
- Discount must not exceed the pre-discount amount.
- If the account is in the `LOCKED` state, login must not be permitted.

For example, both dates may parse into `LocalDate`, yet the pair of dates is still invalid:

~~~java
LocalDate startDate = LocalDate.of(2026, 12, 12);
LocalDate endDate   = LocalDate.of(2026, 12, 10);

boolean startIsValid = startDate != null;
boolean endIsValid = endDate != null;
boolean rangeIsValid = !endDate.isBefore(startDate); // false
~~~

Checking each field individually does not detect the ordering error. The rule needs to receive both values and evaluate the relationship between them.

## 2. Invariants, Conditional Rules, and Transition Guards

Rules can be grouped into three categories for easier design:

| Group | Question | Example |
|---|---|---|
| Field constraint | Does one field have a valid value? | `quantity > 0`. |
| Cross-field invariant | Are the fields consistent with one another? | `endDate >= startDate`; `DELIVERY` requires an address. |
| State/transition constraint | Does the rule hold for the current state and upcoming action? | Only `SUBMITTED` may transition to `APPROVED`. |

### Object Invariants

An invariant must hold whenever the object is considered valid. For example, an already constructed time range must have an end date not earlier than its start date. Invariants do not depend on whether the object was created via UI, API, or batch job.

### Conditional Constraints

A field is only required when another condition holds:

~~~text
fulfillmentMode = DELIVERY
    => deliveryAddress must have content

paymentMethod = CARD
    => paymentToken must exist
~~~

This is an implication: if the left-hand condition is true, the right-hand condition must be true. When the condition is false, the dependent field may be optional or forbidden, depending on the business contract.

### Transition Guards

An object may be valid in the `DRAFT` state even without line items. However, the `SUBMIT` command is only accepted if the order has at least one line item, the customer is identified, and shipping information is complete.

A guard checks the state-transition action based on the current state, existing data, and command context. It is not simply a field check.

## 3. Modeling Relationships Across Multiple Fields

Before writing code or schemas, express rules in clear conditional statements. Example ordering contract:

| Condition | Constraint |
|---|---|
| Every order | `customerId` must be present; item list contains no negative quantities. |
| `fulfillmentMode = DELIVERY` | Non-empty delivery address must be provided. |
| `fulfillmentMode = PICKUP` | Pickup location must be provided; delivery address is not used as pickup location. |
| `paymentMethod = CARD` | Payment token must be present; raw card numbers are not stored. |
| `paymentMethod = CASH_ON_DELIVERY` | No upfront payment token required. |
| `endDate` is provided | `startDate` must be present and `endDate >= startDate`. |
| Transition `DRAFT → SUBMITTED` | Order must have at least one line item and total amount greater than 0. |
| Transition `SUBMITTED → CANCELLED` | Must satisfy cancellation policy and record reason if required by business rules. |

Writing rules in a table helps uncover undefined cases: what if `fulfillmentMode` is missing? Is an order in `DRAFT` state without an address valid? Once an order is paid, are line items still allowed to be edited?

Do not rush into writing a long Boolean expression. First define the value domains, trigger conditions, exceptions, and states to which the rule applies.

## 4. Cross-Field Constraints in JSON Schema

JSON Schema can express some field-dependent conditions using `if`, `then`, and `else`. For example, an address is required only when the fulfillment mode is `DELIVERY`:

~~~json
{
  "type": "object",
  "properties": {
    "fulfillmentMode": {
      "enum": ["PICKUP", "DELIVERY"]
    },
    "deliveryAddress": {
      "type": "string",
      "minLength": 1
    }
  },
  "required": ["fulfillmentMode"],
  "if": {
    "properties": {
      "fulfillmentMode": {
        "const": "DELIVERY"
      }
    },
    "required": ["fulfillmentMode"]
  },
  "then": {
    "required": ["deliveryAddress"]
  }
}
~~~

Meaning:

- `if` checks whether `fulfillmentMode` equals `DELIVERY`.
- `then` requires the `deliveryAddress` field when the condition holds.
- If the condition does not hold, `then` does not apply.

`minLength: 1` rejects empty strings, but does not automatically reject whitespace-only strings. If the contract requires the address to have content after trimming, a normalization step or additional validation is needed. JSON Schema checks data structure; it does not call an address service or verify whether the address exists in the real world.

You can describe the inverse condition with `else`, or combine `allOf`, `anyOf`, `oneOf`, `not`, and `dependentRequired` depending on the relationship. Note that `dependentRequired` only requires certain other properties when a property is present; it is not a general replacement for all logical conditions.

## 5. Cross-Field Constraints in Java Bean Validation

With Jakarta Bean Validation, annotations like `@NotNull`, `@Positive`, and `@Size` suit single-field rules. For relationships among multiple fields, you can use method constraints or class-level custom constraints.

Example using `@AssertTrue` to check a date range:

~~~java
public class BookingRequest {
    @NotNull
    private LocalDate startDate;

    @NotNull
    private LocalDate endDate;

    @AssertTrue(message = "End date must be on or after start date")
    public boolean isDateRangeValid() {
        // NotNull is responsible for reporting an error when either date is missing.
        if (startDate == null || endDate == null) {
            return true;
        }
        return !endDate.isBefore(startDate);
    }
}
~~~

The two `@NotNull` annotations handle missing dates; `@AssertTrue` handles the ordering relationship. Returning `true` when either date is `null` avoids generating noisy secondary ordering errors while the required-field error is already reported separately.

### Conditional Constraints

~~~java
public class OrderRequest {
    @NotNull
    private FulfillmentMode fulfillmentMode;

    private String deliveryAddress;

    @AssertTrue(message = "Delivery orders must have a delivery address")
    public boolean isDeliveryAddressValid() {
        return fulfillmentMode != FulfillmentMode.DELIVERY
            || (deliveryAddress != null
                && !deliveryAddress.isBlank());
    }
}
~~~

When `fulfillmentMode` is `DELIVERY`, the address must be non-null and not blank. For `PICKUP`, this condition does not require a delivery address.

In real APIs, a class-level custom constraint is often better suited when you need to:

- Attach the error to the exact `deliveryAddress` property.
- Return a stable error code to the client.
- Check multiple conditional branches.
- Reuse the same rule across multiple DTOs.
- Customize messages and validation groups.

A method constraint with `@AssertTrue` is concise, though the default error path may attach to the method name rather than a specific field. A custom validator can build a `ConstraintViolation` with a clearer property path.

## 6. Constraints at the Database Layer

Application-layer validation provides early feedback and understandable errors. The database still needs to protect critical invariants so that different write paths cannot store invalid data.

Example date range with two required fields:

~~~sql
CREATE TABLE booking (
    id         BIGINT PRIMARY KEY,
    start_date DATE NOT NULL,
    end_date   DATE NOT NULL,
    CONSTRAINT booking_date_range
        CHECK (end_date >= start_date)
);
~~~

Example address required based on fulfillment mode:

~~~sql
CREATE TABLE orders (
    id               BIGINT PRIMARY KEY,
    fulfillment_mode VARCHAR(20) NOT NULL,
    delivery_address TEXT,
    CONSTRAINT delivery_address_required
        CHECK (
            fulfillment_mode <> 'DELIVERY'
            OR (
                delivery_address IS NOT NULL
                AND length(trim(delivery_address)) > 0
            )
        )
);
~~~

`fulfillment_mode` is `NOT NULL`, so the `CHECK` condition is not bypassed by an unknown value. In SQL, `CHECK` typically accepts expressions evaluating to `TRUE` or `UNKNOWN`; thus, three-valued `NULL` logic must be understood when designing constraints.

If both dates may be absent together, but not only one date present, you can use:

~~~sql
CHECK (
    (start_date IS NULL AND end_date IS NULL)
    OR
    (
        start_date IS NOT NULL
        AND end_date IS NOT NULL
        AND end_date >= start_date
    )
)
~~~

### Limitations of `CHECK`

`CHECK` fits conditions on a single row of data. It is usually not the right tool for checking row counts in another table, total inventory across multiple records, or relationships depending on dynamic query results. DBMSs have their own rules, and you should not assume `CHECK` can guarantee cross-row or cross-table invariants.

For cross-row constraints, consider:

- `UNIQUE`, `PRIMARY KEY`, `FOREIGN KEY`, or exclusion constraints where appropriate.
- Transactions and locking/serialization when multiple transactions can update the same data.
- Triggers or stored procedures when DBMS-level logic is needed.
- Data design so that invariants can be expressed with standard constraints.

For example, checking "no two overlapping bookings for the same room" cannot be safely guaranteed merely by an application-level `SELECT` followed by `INSERT`, because two concurrent transactions can both observe the room as available. An appropriate DBMS constraint or sufficiently strong locking/transaction mechanism is required.

## 7. State-Dependent Constraints and State Machines

Many rules only make sense when you know what state an object is currently in. An order may pass through:

~~~text
DRAFT -> SUBMITTED -> APPROVED -> FULFILLED
   |          |           |
   v          v           v
CANCELLED  REJECTED   CANCELLED (if policy allows)
~~~

Not every edge is valid. For example, `FULFILLED` may be a terminal state; reverting to `DRAFT` is disallowed. `APPROVED` may only transition to `FULFILLED` or `CANCELLED`. These conditions belong to the transition model.

A state-transition table clarifies rules:

| Current State | Command | Target State | Example Guard |
|---|---|---|---|
| DRAFT | SUBMIT | SUBMITTED | Has at least one item, valid customer, appropriate address/pickup point. |
| SUBMITTED | APPROVE | APPROVED | Approver has permission, payment and inventory checks pass. |
| SUBMITTED | REJECT | REJECTED | Has rejection permission and reason per policy. |
| APPROVED | FULFILL | FULFILLED | Goods prepared and shipping data present. |
| DRAFT | CANCEL | CANCELLED | Creator or authorized user is permitted to cancel. |
| FULFILLED | SUBMIT | Invalid | Terminal state does not accept submit command. |

### Guards Differ from Invariants

An invariant might state "a `SUBMITTED` order must have at least one item". The guard of the `SUBMIT` command states "only allow transitioning from `DRAFT` to `SUBMITTED` if there is an item". Once the order is `SUBMITTED`, the invariant must continue to hold across all subsequent update operations.

Guards can also depend on the actor, time, or external data. For example, the approver must have authority within the organization; the cancellation window has not expired; or inventory is still sufficient at confirmation time.

## 8. Example of Checking State Transitions in Java

Transitions can be described by a pure decision function taking the current state and a command:

~~~java
enum OrderStatus {
    DRAFT, SUBMITTED, APPROVED, REJECTED, FULFILLED, CANCELLED
}

enum OrderCommand {
    SUBMIT, APPROVE, REJECT, FULFILL, CANCEL
}

record OrderSnapshot(
    OrderStatus status,
    List<OrderLine> lines,
    String customerId,
    String deliveryAddress
) {}

List<String> validateTransition(
    OrderSnapshot order,
    OrderCommand command
) {
    List<String> errors = new ArrayList<>();

    switch (command) {
        case SUBMIT -> {
            if (order.status() != OrderStatus.DRAFT) {
                errors.add("Only DRAFT orders can be submitted");
            }
            if (order.lines() == null || order.lines().isEmpty()) {
                errors.add("Order must have at least one line item");
            }
            if (order.customerId() == null
                    || order.customerId().isBlank()) {
                errors.add("Customer is missing");
            }
        }
        case APPROVE -> {
            if (order.status() != OrderStatus.SUBMITTED) {
                errors.add("Only SUBMITTED orders can be approved");
            }
        }
        case FULFILL -> {
            if (order.status() != OrderStatus.APPROVED) {
                errors.add("Only APPROVED orders can be fulfilled");
            }
        }
        default -> {
            // Other commands require their own guards per the state machine.
        }
    }

    return errors;
}
~~~

This example illustrates grouping guards; real systems should separate each transition into readable rules or policies while also checking actor permissions and aggregate invariants. This function does not persist state itself and does not call external services.

After the guard succeeds, the command handler performs the state transition and saves the change within a transaction. Do not update the state first and only check critical conditions afterward.

## 9. Partial Updates and Validating the Final State

`PATCH` APIs typically send only changed fields. If only the standalone payload is validated, the system can miss violations arising from combining with existing data.

For example, a booking currently has:

~~~json
{
  "startDate": "2026-12-10",
  "endDate": "2026-12-20"
}
~~~

The client sends a `PATCH` changing only `startDate` to `2026-12-22`. The new payload has just one date, and that date alone is valid. However, when merged with the current state, the result has `endDate` earlier than `startDate`.

Correct workflow:

1. Read the current aggregate.
2. Apply `PATCH` semantics to produce a candidate state.
3. Distinguish omitted fields from fields explicitly sent as `null` to clear a value.
4. Validate invariants across the entire candidate state.
5. If valid, save changes; otherwise, return an error tied to the relevant fields.

Do not assume "field absent" and "field with value `null`" carry the same meaning. JSON Merge Patch, JSON Patch, and custom APIs have different semantics; the contract must state clearly how values are deleted or preserved.

Under concurrent updates, the read state may become stale before saving. Use a version/ETag or optimistic locking to detect conflicts; if the version changes, reload and validate against the new state.

## 10. Conditions Dependent on External Data

Some conditions look like cross-field validation but actually depend on external state:

- Is a coupon code still active and within remaining uses?
- Does the account have sufficient remaining credit limit?
- Does the warehouse still have enough stock at order placement time?
- Does the user have permission to approve resources in this organization?
- Is an address accepted by the shipping provider?

Do not cram all these queries into a pure validator. A pure validator should return the same result for the same input data; it should not send requests, write business logs, reserve inventory, or mutate state.

You can separate into:

1. Structural validation: payload types and structure.
2. Domain validation: invariants on existing data.
3. Policy/authorization check: is the actor permitted to execute the command?
4. Availability check: is the external resource available?
5. Transactional command: lock/reserve, update, and commit under a consistency mechanism.

For example, checking inventory via `SELECT` and deducting it afterward can suffer a race condition if two orders simultaneously buy the last unit. Transactions with proper locks, conditional atomic updates, or reservation mechanisms are needed so the condition remains true under concurrent requests.

## 11. Layered Validation While Preserving One Consistent Contract

An application often checks data at multiple places:

| Layer | Responsibility |
|---|---|
| API/schema | Check valid JSON, types, required fields, and formal conditions. |
| DTO validation | Check input bounds and cross-field relationships within the request. |
| Domain model | Protect object/aggregate invariants along every mutation path. |
| Transition/policy layer | Check current state, command, actor, and state-transition conditions. |
| Database | Protect invariants expressible via constraints and transactional consistency. |

Repeating a rule across multiple layers may be necessary because each layer serves a distinct role, but semantics must remain aligned. For example, if the API allows the end date to equal the start date while the database requires strictly greater than, users will receive confusing errors at save time.

Designate an authoritative enforcement source for each invariant. Outer layers can check early to improve user experience, while domain and database layers protect correctness across multiple write paths.

## 12. NULL, Missing Fields, and Three-Valued Logic

Cross-field conditions frequently fail on `null` or omitted fields.

In SQL, expressions involving `NULL` can evaluate to `UNKNOWN` instead of `TRUE`/`FALSE`. `CHECK` constraints usually accept `UNKNOWN`; therefore a condition like `end_date >= start_date` does not automatically guarantee both dates have values. Combine `NOT NULL` or a `CHECK` explicitly specifying allowed cases.

In JSON, distinguish:

- Field absent.
- Field present with `null`.
- Empty string `""`.
- Whitespace-only string.
- Wrong-type value, such as a number instead of a string.

In Java, a nullable reference can cause a condition to throw `NullPointerException` if unchecked. With `Optional`, specify clearly whether absence is valid. Do not use a fake default value to make missing data look valid.

A clear way to write rules is defining each branch explicitly:

~~~text
IF startDate is absent AND endDate is absent:
    valid if the time range is optional
ELSE IF startDate is present AND endDate is present:
    require endDate >= startDate
ELSE:
    invalid because both must be provided
~~~

Expressing rules with tables or decision tables before converting them into Booleans helps avoid missing branches.

## 13. Returning Actionable Validation Errors

An error like `"request invalid"` does not help the client know what to fix. For cross-field constraints, errors should convey:

- Stable error code.
- Related field or group of fields.
- Violated rule.
- Expected values or conditions at a level safe to display.
- State or action context if the error depends on a transition.

Example:

~~~json
{
  "code": "DELIVERY_ADDRESS_REQUIRED",
  "field": "deliveryAddress",
  "message": "Delivery orders require a delivery address"
}
~~~

For date errors:

~~~json
{
  "code": "DATE_RANGE_INVALID",
  "fields": ["startDate", "endDate"],
  "message": "End date must be on or after start date"
}
~~~

Do not return sensitive information such as tokens, secrets, or internal policy details. If multiple independent errors exist, return a list so the client can display them together; for dependent errors or when fail-fast is needed, specify order and priority clearly.

## 14. Testing Cross-Field Constraints

Testing fields individually is not enough. Condition combinations must be tested.

### Boundary Testing for Date Relationships

| startDate | endDate | Expected Result |
|---|---|---|
| 2026-12-10 | 2026-12-10 | Valid if same-day is permitted. |
| 2026-12-10 | 2026-12-11 | Valid. |
| 2026-12-10 | 2026-12-09 | Invalid. |
| null | null | Per contract: may be valid if both are optional. |
| 2026-12-10 | null | Invalid if both must be provided as a pair. |
| null | 2026-12-11 | Invalid if both must be provided as a pair. |

### Testing Delivery Conditions

- `DELIVERY` with a valid address.
- `DELIVERY` missing an address.
- `DELIVERY` with an empty or whitespace-only string.
- `PICKUP` without a delivery address but with a pickup location.
- Unsupported fulfillment mode value.
- Missing fulfillment mode.

### Testing State Transitions

- Every allowed transition in the state machine.
- Every disallowed transition.
- Guards passing/failing at boundaries, e.g., an order with no items and an order with exactly one item.
- Actors with and without permission.
- Repeated command after the transition already succeeded.
- Two competing commands updating the same aggregate concurrently.

### Property-Based and Decision-Table Testing

For an invariant like `endDate >= startDate`, you can generate many date pairs to test the property: every accepted pair must satisfy the relationship. For multi-branch conditions, decision tables or pairwise testing help cover key combinations without enumerating every possible value.

Concurrency testing must use transactions or integration tests against a real appropriate database; standalone mock validators cannot uncover race conditions between checking and writing.

## 15. Process for Designing a Cross-Field Contract

1. **List fields and types:** determine required, optional, nullable, and value domains.
2. **Write invariants:** state relationships that must always hold among fields.
3. **Write conditional rules:** state trigger conditions and mandatory consequences clearly.
4. **Describe the state machine:** list states, commands, and allowed transitions.
5. **Separate guards from invariants:** distinguish snapshot-checking rules from rules applying only on state transitions.
6. **Identify data sources:** distinguish data in the request, current aggregate, and external state.
7. **Choose enforcement layers:** schema, domain validator, transition policy, transaction, or database constraint.
8. **Define `PATCH` semantics:** distinguish omission, `null`, and clearing values.
9. **Design errors:** attach error codes and property paths so clients can fix issues.
10. **Test combinations and concurrency:** cover conditional branches, transitions, nulls, and concurrent updates.

## Key Takeaways

Cross-field constraints describe relationships among values; conditional rules activate only when a field or expression meets criteria; transition guards decide whether an action is permitted to change state. Distinguish snapshot invariants from state-transition conditions, validate the final state after applying `PATCH`, and use transactions/constraints to protect data against concurrent updates. A strong contract clearly specifies nulls, missing fields, states, actors, errors, and the authoritative enforcement point.
