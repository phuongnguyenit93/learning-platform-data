# Multi-Field Relationships and Business Constraints

A record may contain multiple data fields where every individual field appears valid, yet their combination still violates business rules. For example, an end date is properly formatted yet earlier than the start date; a discount code exists yet does not apply to the product category in the order; a booker holds a valid account yet guest count exceeds room capacity; or a transaction shows a refunded status while the refunded amount exceeds the captured amount.

Such defects cannot be detected thoroughly by testing each field in isolation. Testers must understand **relationships among data fields** and the **business constraints** that determine which combinations are accepted, which must be rejected, and how the system maintains data consistency.

This lesson belongs to the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing foundations from distinguishing error, defect, and failure to verification, validation, test levels, and test types. Learners practice designing test cases, preparing data and environments, choosing manual or automated testing, logging defects, and evaluating risk-based coverage. This lesson focuses on identifying, modeling, and testing cross-field constraints so data is created, updated, and exchanged accurately according to business rules.

After this lesson, learners can:

- Distinguish single-field validation from multi-field relationship validation.
- Identify conditional-required, dependency, mutual-exclusion, ordering, range, composite-uniqueness, referential, and aggregate constraints.
- Translate business rules into testable data conditions.
- Design valid datasets, invalid datasets, boundary data, and conflicting combinations.
- Verify consistency across UI, API, services, and databases.
- Design test cases for creation, update, deletion, retry, and concurrent execution.
- Choose risk-based testing strategies to reduce data combinations while preserving critical cases.
- Log defects with complete data, rules, expected results, and evidence.

## 1. Why Test Relationships Across Multiple Fields?

A data field can have the right type, right format, and fall within an allowed range, yet its meaning depends on other fields.

Example with a hotel booking request:

- Check-in date is a valid date.
- Check-out date is a valid date.
- Guest count is a positive integer.
- Room type code exists.

Each field is individually valid. Nevertheless, the data is still invalid if check-out precedes check-in, guest count exceeds the room type's capacity, or the room type is not open for sale during that date range.

Single-field validation answers "is this value valid on its own?". Cross-field validation answers "can these values all hold true together in a single business scenario?".

### 1.1. Examples of Individually Valid Fields Forming Invalid Combinations

| Field A | Field B | Issue in Combination |
| --- | --- | --- |
| Start date: 20/06 | End date: 18/06 | Time span ends before it starts. |
| Country: Vietnam | Postal code: valid format for another country | Postal code does not match selected country. |
| Payment method: bank transfer | Bank card number entered | Irrelevant card data or wrong rule applied. |
| Guest type: child | Date of birth: shows an adult | Guest type conflicts with date of birth. |
| Order status: `CANCELLED` | Captured amount: 500,000; refunded amount: 0 | Policy-required refund processing may be missing. |
| Discount code: valid | Product group: excluded | Code exists yet eligibility condition fails. |
| Quantity: 3 | Inventory: 2 | Ordered quantity exceeds available supply. |

These situations frequently appear in multi-step forms, APIs receiving nested objects, approval workflows, financial transactions, bookings, inventory management, and cross-system data synchronization.

### 1.2. Consequences of Testing Only Individual Fields

If only individual fields are tested, the system may:

- Persist contradictory data and corrupt reports;
- Permit unfulfillable transactions;
- Apply wrong prices, taxes, fees, or promotions;
- Allocate resources beyond limits;
- Bypass permission or state conditions;
- Produce records that cannot be processed in subsequent steps;
- Cause failures when syncing to other systems.

Therefore, test data must represent **value combinations**, not merely isolated values.

## 2. Data Fields and Business Constraints

A **data field** is an attribute of a record or object, such as **startDate**, **endDate**, **quantity**, **unitPrice**, **currency**, **status**, or **customerType**.

A **data constraint** is a rule restricting values or relationships among values. Constraints can be enforced at the UI, API, business logic layer, database, or across multiple layers simultaneously.

A **business constraint** is a rule originating from organizational policy or operations. For instance, an order is confirmed only if stock is available; an approver cannot approve their own request; a discount code applies only to specific customer segments or products.

A business constraint may map to one or more technical constraints. One rule may depend on multiple fields, current state, user role, and processing time to make a decision.

### 2.1. Single-Field Constraints vs. Cross-Field Constraints

| Type | Scope | Example |
| --- | --- | --- |
| Single-field constraint | One field | Quantity must be a positive integer. |
| Cross-field constraint | Two or more fields | End date must be after start date. |
| Record constraint | One record or field group | If payment method is card, payment token must be present. |
| Cross-record constraint | Multiple records | Total confirmed seats must not exceed capacity. |
| Cross-entity constraint | Multiple entities or systems | Order total must equal line items plus tax and fees per rules. |

One constraint can span categories. For instance, customer ID uniqueness is a cross-record constraint; uniqueness of the `(studentId, courseId)` pair is also a cross-record constraint, but relies on a combination of multiple fields.

## 3. Common Cross-Field Relationships and Constraints

Recognizing the right constraint type enables systematic test data design. The following patterns commonly appear in business applications.

### 3.1. Ordering and Interval Relationships

Two or more fields have an ordering relationship or define an interval.

Examples:

- **startDate** must be less than or equal to **endDate**.
- **checkOutDate** must be after **checkInDate**.
- **minimumAge** must not exceed **maximumAge**.
- **validFrom** must precede **validUntil**.
- Completion time must not be earlier than start time.

Cases to test:

- Value before boundary.
- Value exactly at boundary.
- Value after boundary.
- Two equal values if the contract permits or forbids equality.
- Timezones, leap days, and day boundaries when relevant.

Never assume an interval is inclusive or exclusive at its endpoints. For example, the rule may be **startDate <= endDate** or **startDate < endDate**; rely on the requirements.

### 3.2. Conditional Dependencies

A field is required or meaningful only when another field holds a specific value.

Examples:

- If **paymentMethod = CARD**, the payment token field must be present.
- If **deliveryType = HOME**, a shipping address must be provided.
- If **customerType = COMPANY**, tax ID and legal entity name are required.
- If **hasGuardian = true**, guardian details must exist.
- If **discountApplied = true**, a valid promotion code or source must be present.

Test both directions:

- Trigger condition is true and dependent data is present.
- Trigger condition is true but dependent data is missing.
- Trigger condition is false yet dependent data is still sent.
- Trigger condition changes after dependent data has already been entered.

### 3.3. Mutual Exclusion Relationships

Two or more fields cannot be used together in the same scenario.

Examples:

- Selecting in-store pickup removes the need for a home delivery address.
- Selecting one among mutually exclusive payment methods.
- Requesting a full refund cannot simultaneously request a partial refund in the same command.
- A record cannot be both **APPROVED** and **REJECTED**.

Tests should verify:

- Only A selected.
- Only B selected.
- Neither selected if disallowed.
- Both A and B selected.
- Sending `null`, empty, or unsupported values.

### 3.4. Quantity, Unit Price, and Total Relationships

Numeric fields frequently have arithmetic relationships:

- **lineTotal = quantity × unitPrice** after rounding rules.
- **orderTotal = sum(lineTotals) + tax + shippingFee - discount**.
- **refundAmount <= capturedAmount**.
- **paidAmount <= amountDue** if overpayment is disallowed.
- **reservedQuantity <= availableStock**.

Tests must specify units, precision, and rounding order. For currency, avoid uncontrolled binary floating-point arithmetic. Expected results must follow currency rules and how the system stores monetary amounts.

### 3.5. Composite Uniqueness

An individual field may not be unique, yet a combination of fields must be unique.

Examples:

- A student may have only one active enrollment per course.
- A customer may have multiple addresses, yet cannot duplicate address labels within the same profile if policy forbids it.
- A product code may repeat across warehouses, yet the **(warehouseId, productId)** pair must be unique.
- A seat number may be booked only once on the same trip and date.

Tests should create:

- Two records matching across every field in the composite key.
- Two records differing in just one key field.
- Key fields containing `null` or empty values if the schema allows them.
- Two concurrent requests creating the same combination.

Verify both business responses and database constraints. UI duplicate checks alone are insufficient to guarantee uniqueness under concurrent requests.

### 3.6. Referential Relationships and Catalog Dependencies

One field may reference another record or a conditional catalog.

Examples:

- **cityId** must belong to the selected **countryId**.
- **productId** must exist in the catalog and be permitted for sale.
- **courseId** must belong to the specified academic term.
- **managerId** must be a manager within the same organizational unit if rules require.
- Currency code must be compatible with the country or payment method.

Tests must cover non-existent references, existing references outside the valid scope, deactivated items, or items changed between creation and confirmation.

### 3.7. State-Dependent Relationships

A field's meaning and requiredness may depend on entity state.

Examples:

- When an order is **SHIPPED**, a tracking number must exist.
- When a payment is **REFUNDED**, refund amount and refund timestamp must be recorded.
- When a request is **REJECTED**, a rejection reason must exist if policy requires it.
- When a registration is **CONFIRMED**, a reservation ID must exist.
- When a record is **CANCELLED**, resource-release details must be consistent.

This is why test data must specify both the state and all related fields. An object may be valid in **DRAFT** yet invalid in **SUBMITTED**.

### 3.8. Role, Permission, and Data Relationships

A data combination may be structurally valid yet invalid for the actor performing the operation.

Examples:

- The requester cannot be the final approver.
- Staff can process only records within their assigned unit.
- Students can edit only their own profile details.
- Users cannot set the **approvedBy** field to assign an approver themselves.

Tests must combine entity data with identity, role, permission scope, and state. Do not inspect only a **role** field while ignoring the relationship between user and record.

### 3.9. Aggregate and Cross-Record Constraints

Some rules can be evaluated only by inspecting multiple records together.

Examples:

- Total item quantity in an order does not exceed purchase limits.
- Total confirmed seats do not exceed capacity.
- Total budget allocated across line items equals the approved budget.
- Total refunded amount does not exceed total captured amount across multiple payments.
- An employee cannot have two overlapping work shifts.

Tests must set up a set of related records and inspect the overall state after the operation. Checking individual records in isolation will miss group-level violations.

## 4. Translating Business Rules into Test Conditions

Constraints must be stated precisely enough to determine input data and expected results. Avoid keeping rules vague like "information must be reasonable" or "dates must be valid."

### 4.1. Identify Participating Fields

For each rule, list:

- Field names and business meanings.
- Data types, units, and value ranges.
- Which fields are required, optional, or conditionally required.
- Relationships among fields.
- States and roles affecting the rule.
- Reference data sources.

Example hotel booking rules:

| Field | Meaning |
| --- | --- |
| **checkInDate** | Date the guest checks in. |
| **checkOutDate** | Date the guest checks out. |
| **guestCount** | Number of guests in the booking. |
| **roomTypeId** | Selected room type. |
| **maxOccupancy** | Maximum capacity of the room type. |
| **bookingStatus** | Booking status. |

### 4.2. Write Testable Conditions

Examples:

- **checkOutDate > checkInDate**.
- **guestCount >= 1**.
- **guestCount <= maxOccupancy**.
- If **bookingStatus = CONFIRMED**, **roomTypeId** must exist and remain active.
- If the booking is confirmed, the date range must still have availability.

These conditions must be supplemented with rules on date/time, timezones, sales cutoff times, and room inventory handling per actual requirements.

### 4.3. Specify Violation Behavior

For each condition, determine what the system must do:

- Reject the whole request or ignore just one field?
- Return which error code and message?
- Save a draft or not?
- Hold any temporary resources?
- Write an audit log or alert?
- Allow editing and resubmission?

In particular, verify no unintended side effects occur. If a request is rejected for an invalid check-out date, the system must not hold a room or decrement inventory.

### 4.4. Distinguish Validation Across Layers

A rule may be checked across multiple layers, each serving a distinct role:

- UI helps users enter valid inputs and displays early errors.
- API validates requests to shield the system from data coming from any client.
- Business layer validates contextual and dependency-based rules.
- Database protects integrity invariants enforced at the storage level.

Never assume UI validation suffices. Requests can be sent directly via API, or two requests can arrive concurrently. Conversely, database constraints do not replace user-friendly business error messages.

## 5. Building a Test Data Matrix

A data matrix makes it clear which combinations are chosen and which rules are tested. Instead of generating aimless random data, construct a matrix around fields and constraints.

### 5.1. Start Date and End Date Matrix Example

Suppose the rule states end date must be after start date:

| Case | Start Date | End Date | Expectation |
| --- | --- | --- | --- |
| 1 | 10/06 | 12/06 | Accept |
| 2 | 10/06 | 10/06 | Reject if duration must be greater than 0 |
| 3 | 10/06 | 09/06 | Reject |
| 4 | 10/06 | Empty | Reject if end date is required |
| 5 | Empty | 12/06 | Reject if start date is required |
| 6 | 10/06 | 11/06 | Accept, tests near-boundary case |

Adjust the example if the system allows same-day bookings or uses timestamps instead of dates.

### 5.2. Payment Method Matrix Example

Suppose card payment requires a card token, while bank transfer requires beneficiary account details:

| Method | Card Token | Beneficiary Account | Expectation |
| --- | --- | --- | --- |
| CARD | Present | Absent | Accept if token is valid |
| CARD | Missing | Absent | Reject |
| CARD | Present | Present | Handle per rule; do not use unrelated field if disallowed |
| BANK_TRANSFER | Absent | Present | Accept if beneficiary account is valid |
| BANK_TRANSFER | Absent | Missing | Reject |
| BANK_TRANSFER | Present | Present | Verify token field is not misapplied |
| CASH | Absent | Absent | Accept if cash method is supported |

### 5.3. Test One Violation at a Time

When initially building tests, create cases violating only one constraint to verify the system checks the exact condition expected. For example:

- End date before start date, all other fields valid.
- Guest count exceeding capacity, date range valid.
- Card payment missing token, all other data valid.

This strategy isolates root causes and validates error messages. Afterward, add cases violating multiple constraints simultaneously to check error priority, aggregation, and consistency.

### 5.4. Testing Conflicting Combinations

In reality, multiple fields can be wrong simultaneously. For example, an order uses an expired coupon, has a shipping address missing its postal code, and has a quantity exceeding stock.

The team must determine:

- Does the system return the first error or a list of all errors?
- Is error priority ordering defined?
- Is a draft saved or partial data retained?
- Can the user fix individual fields without losing other entered data?
- Are any resources held or mutated even though the request failed?

Do not impose an arbitrary error priority if requirements leave it unspecified. Clarify with the business owner and document the oracle for multi-error cases.

## 6. Techniques for Selecting Data Combinations

Combination counts explode rapidly as fields and values grow. Several techniques help pick valuable datasets while keeping costs under control.

### 6.1. Equivalence Partitioning

Divide value domains into groups expected to behave alike. For example, order quantity:

- Less than 1: invalid.
- 1 through available stock: valid if other conditions pass.
- Greater than available stock: invalid.

Then pick a representative from each partition and supplement with boundaries.

### 6.2. Boundary Value Analysis

Cross-field constraints typically have boundaries:

- **guestCount = maxOccupancy**.
- **guestCount = maxOccupancy + 1**.
- **checkOutDate = checkInDate**.
- **refundAmount = capturedAmount**.
- **discountEnd = currentTime**.

Test immediately before, at, and after boundaries to uncover off-by-one operators (`<` vs. `<=`), rounding bugs, or clock skew.

### 6.3. Decision Tables

When outcomes depend on multiple Boolean conditions, decision tables help pick meaningful combinations.

Example:

| Account Active | Eligible | Resource Available | Action |
| --- | --- | --- | --- |
| Yes | Yes | Yes | Accept |
| Yes | Yes | No | Reject due to out of resource |
| Yes | No | Yes | Reject due to ineligibility |
| No | Yes | Yes | Reject due to inactive account |

If multiple conditions fail at once, supplement with rules specifying how errors are returned.

### 6.4. Pairwise and Combinatorial Testing

Pairwise testing chooses data so every pair of parameter values appears together at least once. This technique is effective when many configuration fields exist and testing all combinations is impractical.

However, pairwise does not guarantee coverage of constraints spanning three or more fields. For instance, payment method, customer type, and country might trigger a rule only in one specific combination. For high-risk constraints, create dedicated tests beyond the pairwise suite.

### 6.5. Risk-Based Testing

Prioritize combinations capable of causing:

- Financial loss or miscalculation;
- Exceeding stock or capacity;
- Data leakage or privilege escalation;
- Data that cannot be corrected or reconciled;
- Regulatory or policy violations;
- Cascading failures across systems.

Rare combinations with severe consequences need dedicated tests even if they do not appear in a standard pairwise set.

## 7. Cross-Field Relationships in Creation and Updates

A data combination may be valid at creation yet become invalid after updating a single field. Thus, tests must cover both creation and mutation.

### 7.1. Creation

During creation, systems typically receive many fields together. Tests must verify the entire combination is validated before saving or performing side effects.

For example, creating a booking with dates, guest count, room type, and confirmed status. If guest count exceeds capacity, the system must neither create a confirmed booking nor hold a room unintentionally.

### 7.2. Updating One Field Alters the Validity of Another

Examples:

- Increasing guest count from 2 to 5 when the room type holds at most 4.
- Changing country while keeping an incompatible postal code.
- Switching payment method from card to bank transfer without supplying a beneficiary account.
- Changing start date so the existing end date falls in the past.
- Changing customer tier so an applied discount code no longer qualifies.

Tests must verify the system re-validates all affected relationships after an update, rather than validating only the changed field.

### 7.3. Partial Updates

A partial-update API may receive only a subset of fields. The system must merge new values with current values and validate constraints across the post-update object.

For example, existing record:

~~~json
{
  "startDate": "2026-06-10",
  "endDate": "2026-06-15"
}
~~~

A request updates only **startDate** to **2026-06-18**. If the system validates only the incoming field without comparing against the existing **endDate**, it may persist an invalid date interval.

Cases to verify:

- Updating only field A violates the A–B relationship.
- Updating only field B violates the A–B relationship.
- Sending `null` to clear an optional or required field.
- Omitting fields absent from the request while retaining existing values.
- Two concurrent requests updating the same group of fields.

### 7.4. Deleting or Deactivating Referenced Data

A record may already be referenced by other entities. When deleting or deactivating catalog items, determine:

- Can it be deleted while dependent records still exist?
- Does it transition to a deprecated/inactive state instead of deletion?
- Does historical data retain the reference?
- May existing records continue using the legacy value?

Tests must verify both the deletion behavior and the ability to read historical records after catalog changes.

## 8. Consistency Across Layers and Systems

Cross-field constraints may be checked across multiple layers, though each serves a distinct purpose.

### 8.1. User Interface

The UI can:

- Show or hide dependent fields based on selections.
- Mark conditionally required fields.
- Display errors promptly when a relationship is invalid.
- Preserve entered data while the user fixes errors.
- Prevent submission when prerequisites clearly fail.

UI tests must verify fields toggle accurately, messages attach to the right fields, and data is not lost when switching choices. However, UI validation must never be treated as the sole safeguard.

### 8.2. API and Business Layer

The API must validate data regardless of whether requests arrive from a browser, mobile app, external integration, or script. The business layer usually has full context to enforce rules depending on catalogs, state, permissions, and resources.

API tests must submit valid and invalid combinations directly—even combinations the UI prevents creating. Verify response codes, error structures, error fields, data states, and side effects.

### 8.3. Database

The database can protect rules such as:

- **NOT NULL** for required fields.
- **CHECK** for value conditions.
- **UNIQUE** for single or composite keys.
- **FOREIGN KEY** for referential integrity.
- Transactions to protect related multi-step changes.

Not every business rule belongs in database constraints. Some depend on external data, roles, time, or workflows. In those cases, the business layer must validate, while the database protects whatever storage invariants can be enforced there.

Note on SQL: **CHECK** expressions evaluate **NULL** using three-valued logic; a check constraint does not replace **NOT NULL** if a field is required. Tests should check `null`, omitted fields, and defaults against the actual schema.

### 8.4. Synchronization Across Systems

A rule can be violated as data travels across systems:

- The sales system accepts an order, yet the warehouse system rejects it for being out of stock.
- The payment system confirms a transaction, yet the order system has not updated.
- Country catalogs in two systems differ in codes or active statuses.
- A catalog change syncs with a delay, causing consumers to read stale data.

Integration tests must identify the authoritative data source, sync order, stale-data handling, retries, and reconciliation. Do not assume two systems update instantaneously if the architecture uses asynchronous sync.

## 9. Verifying Consistency Under Concurrent Operations

Two individual requests may each be valid yet violate a cross-record constraint when executed concurrently.

For example, a course has one seat left. Two students submit enrollment requests at the same time:

- Each request reads that one seat remains.
- Both pass application-level checks.
- Without transaction protection, both might be confirmed.

Tests must create controlled contention and check invariants once all requests settle.

### 9.1. Constraints Vulnerable to Concurrency

- Uniqueness of field combinations.
- Total quantity not exceeding quotas.
- Total money not exceeding balances or limits.
- No two bookings claiming the same resource and overlapping time span.
- No two updates overwriting each other and losing data.
- An operation applied only once in terms of business effect.

### 9.2. Designing Concurrency Tests

A scenario can:

1. Prepare an initial state with exactly one unit of resource.
2. Create two independent authorized actors.
3. Use a barrier or synchronization tool to send both requests nearly simultaneously.
4. Record each request's response and correlation ID.
5. Wait for the system to finish processing per contract.
6. Read consistent state and verify total allocated resources.

Do not inspect only individual request responses. Verify final data, reservations, history, and events. Repeating with varied seeds or timings can improve race-condition detection, provided every run is recorded.

## 10. Building Purposeful Test Datasets

A good dataset should enable testing diverse relationship patterns while remaining reproducible and cleanable.

### 10.1. Core Data Categories

For every rule, consider:

- Typical valid data.
- Boundary valid data.
- Data violating one constraint.
- Data violating multiple constraints.
- Non-existent or out-of-scope reference data.
- Data in varying states.
- Contended data or data changing between requests.

### 10.2. Order Dataset Example

| ID | Payment Method | Customer Type | Discount Code | Shipping Address | Combination & Objective |
| --- | --- | --- | --- | --- | --- |
| D01 | CARD | PERSONAL | Valid | Present | Normal permitted combination. |
| D02 | CARD | PERSONAL | Expired | Present | Expired discount code must be rejected or ignored per policy. |
| D03 | BANK_TRANSFER | COMPANY | Valid | Present | Verify legal entity details and bank transfer account. |
| D04 | CARD | COMPANY | Valid | Missing | Verify address dependency for home delivery. |
| D05 | CASH | PERSONAL | Not applicable | Not needed if store pickup | Verify delivery type and unrelated fields. |
| D06 | CARD | PERSONAL | Valid but excluded for product | Present | Code exists yet product eligibility fails. |
| D07 | CARD | COMPANY | Valid | Present, tax ID missing | Violates conditionally required field. |

Rows merely illustrate dataset structure. Actual values and expectations must align with the product's real policy.

### 10.3. Naming Data by Purpose

Data names should convey the state or rule under test, such as:

- **valid_card_personal_order**.
- **company_order_missing_tax_id**.
- **date_range_end_before_start**.
- **booking_guest_count_over_capacity**.
- **duplicate_student_course_pair**.

Avoid names like **data1**, **testA**, or **invalid2** that fail to explain why the data was created.

### 10.4. Isolation and Cleanup

Each test run should have dedicated data or proper locking. If multiple tests share a customer ID, course, or discount code, one test may mutate state and cause another to fail.

Best practices:

- Use unique IDs per test run where suitable.
- Seed data using versioned fixtures.
- Preserve initial states.
- Clean up in proper dependency order.
- Never delete data before saving failure evidence.
- Protect personal data and secrets.

## 11. Practical Example: Hotel Room Booking

Suppose a system allows guests to book rooms by dates, guest count, and room type. Rules:

- Check-out date must be after check-in date.
- Guest count is at least 1 and must not exceed room-type capacity.
- Room type must be open for sale across the entire date range.
- A booking in **CONFIRMED** state must have a confirmation code.
- Two confirmed bookings cannot occupy the same room over overlapping dates.
- If the payment method requires a deposit, the deposit amount must meet the policy minimum.

### 11.1. Identifying Relationships

| Rule | Participating Fields | Constraint Type |
| --- | --- | --- |
| Check-out after check-in | **checkInDate**, **checkOutDate** | Chronological ordering |
| Guests within capacity | **guestCount**, **roomTypeId**, **maxOccupancy** | Numeric and referential relation |
| Room type open for sale | **roomTypeId**, **checkInDate**, **checkOutDate**, room status | Time and state dependency |
| Confirmed booking has code | **bookingStatus**, **confirmationCode** | Conditionally required |
| No overlapping resource booking | **roomId**, date range, **bookingStatus** | Cross-record constraint |
| Deposit meets minimum | **paymentMethod**, **depositAmount**, **bookingTotal** | Conditional dependency and arithmetic |

### 11.2. Representative Test Cases

| ID | Data | Expected Result |
| --- | --- | --- |
| HT-01 | Check-in 10/08, check-out 12/08, 2 guests, capacity 2 | Accept if room is available. |
| HT-02 | Check-in 10/08, check-out 10/08 | Per policy: reject if at least one night is required. |
| HT-03 | 3 guests, capacity 2 | Reject; do not hold room. |
| HT-04 | Status **CONFIRMED**, missing confirmation code | Must not persist confirmed state lacking required data. |
| HT-05 | Two bookings for same room, overlapping dates | At most one booking confirmed. |
| HT-06 | Deposit payment below minimum amount | Reject confirmation or transition to awaiting-payment state per rule. |
| HT-07 | Change room type so capacity falls below guest count | Update must be rejected or require adjusting guest count. |

### 11.3. Testing Updates

A booking is initially valid with 2 guests and a room of capacity 3. The user switches to a room type of capacity 1. Every individual field holds a valid value, yet the new combination is invalid. The test must verify the system does not save a confirmed booking with 2 guests in a room of capacity 1.

If the system supports draft status, it may allow saving a draft while forbidding confirmation. That state distinction must be reflected in the test oracle.

## 12. Practical Example: Orders, Promotions, and Payments

An order has these fields:

- **quantity**, **unitPrice**, **lineTotal**;
- **subtotal**, **discount**, **tax**, **shippingFee**, **grandTotal**;
- **customerType**, **promotionCode**, **promotionStatus**;
- **paymentMethod**, **paymentStatus**, **capturedAmount**, **refundAmount**.

Constraints may include:

1. Quantity must be positive and not exceed purchase limits.
2. **lineTotal** is calculated from quantity, unit price, and rounding rules.
3. Discount does not exceed the discountable portion.
4. Promotion code must match customer type, product, and validity period.
5. Total amount must be consistent with its components.
6. Refund amount does not exceed captured amount.
7. **REFUNDED** status requires corresponding refund data.

### 12.1. Test Data for Total Calculations

Prepare cases:

- One line item, no discount.
- Multiple line items, percentage discount.
- Fixed discount equal to exact allowed value.
- Fixed discount larger than allowed base.
- Zero and non-zero tax and shipping fee.
- Large quantity near limit.
- Fractional prices and rounding rules.

Verify the final total using an approved formula rather than relying on the product's own summation function as the sole oracle.

### 12.2. Test Data for Promotion Codes

| Condition | Expectation |
| --- | --- |
| Valid code, right customer tier, eligible product | Applied. |
| Expired code | Not applied. |
| Corporate-only code used by individual customer | Not applied. |
| Code for product A on an order with only product B | Not applied. |
| Eligible code yet order below minimum spend | Not applied. |
| Code out of uses | Not applied or handled under contention per policy. |

### 12.3. Test Data for Refunds

Test:

- Full refund when transaction is fully captured.
- Valid partial refund.
- Refund equal to exact remaining refundable amount.
- Refund exceeding captured amount.
- Resending refund request with same transaction ID.
- Two concurrent refund requests.
- Payment status disallowing refund.

After each test, verify captured amount, refunded amount, remaining refundable amount, and transaction history—not just UI notifications.

## 13. Logging Defects Related to Cross-Field Constraints

Cross-field defects must specify the exact failing data combination. A report saying only "validation doesn't work" will make reproduction difficult for the team.

Information to include:

- Business rule ID and description.
- Participating fields and exact values.
- Entity state and actor role.
- Related reference data.
- Whether the action was creation, update, or concurrent submission.
- Expected result and actual result.
- Layer where the defect surfaced: UI, API, service, database, or integration.
- Build, environment, configuration, and initial data.
- Logs, request/response, traces, or database state with sensitive data masked.
- Impact and scope of potentially affected records.

Example clear title: "API allows confirming booking when `guestCount` exceeds `maxOccupancy` after changing `roomType`." This title pinpoints the behavior, field relationship, and timing of change.

### 13.1. Distinguishing Validation Defects from Calculation Defects

If the system accepts an invalid combination, the defect may lie in validation. If it rejects properly yet calculates amounts or quantities wrongly, the defect may lie in calculation logic. If reference data is stale, the issue may lie in synchronization or caching. Use evidence to pinpoint the failing layer.

### 13.2. Verifying Fixes and Regression

After fixing a constraint:

- Re-run the case that exposed the defect.
- Test valid values near boundaries to guard against over-blocking.
- Test other dependent fields.
- Test both creation and partial updates.
- Test the API directly, not just the UI.
- Check existing data if migrations or cleanup apply.
- Test concurrency if cross-record constraints are subject to races.

## 14. Common Mistakes

- **Testing only individual fields:** misses contradictory combinations.
- **Not documenting applicability conditions:** tests reject valid data or accept bad data.
- **Skipping dependent fields:** switching methods or entity types while leaving stale data behind.
- **Testing only the UI:** API still accepts invalid data.
- **Skipping partial updates:** new field is valid alone, yet the post-update object is invalid.
- **Ignoring cross-record constraints:** two concurrent requests both pass isolated checks.
- **Leaving null and omitted rules undefined:** confusion across `null`, empty, omitted, and defaults.
- **Skipping boundary values:** errors with comparison operators, rounding, or clock offsets.
- **Using interdependent data:** tests influenced by state left over from prior cases.
- **Checking only error messages:** failing to verify data or resources remained unaltered.
- **Generating huge combinations without priority:** wastes time without adding evidence in high-risk areas.
- **Ignoring historical data:** catalog changes make legacy records unreadable or distort their meaning.

## 15. Checklist for Designing Cross-Field Constraint Test Data

### Rule Analysis

- [ ] Identified all participating fields and their meanings.
- [ ] Distinguished single-field, cross-field, cross-record, and cross-system constraints.
- [ ] Identified influencing conditions, states, and roles.
- [ ] Clarified `null`, empty, omitted fields, and default values.
- [ ] Defined behavior when one or multiple constraints are violated.

### Data Design

- [ ] Included typical valid and boundary valid combinations.
- [ ] Included data violating each constraint individually.
- [ ] Included combinations violating multiple constraints when testing error priority.
- [ ] Included non-existent, out-of-scope, or deactivated reference data.
- [ ] Included varying states and permissions.
- [ ] Included partial update and condition-change cases.
- [ ] Included concurrent operation data where relevant.

### Execution and Evidence

- [ ] Tested at the appropriate UI, API, business, and storage layers per scope.
- [ ] Verified states, data, and side effects after both success and failure.
- [ ] Data is reproducible, isolated, and safely cleanable.
- [ ] Each case has a clear oracle linked to a rule.
- [ ] Untested scope and residual risks are documented.

## Conclusion

Relationships across multiple data fields determine whether a combination is valid in its business context. A value may be valid on its own yet invalid when combined with dates, states, methods, permissions, reference data, or other records. Testers must translate rules into verifiable constraints, intentionally create valid and invalid datasets, test both creation and updates, and verify consistency across UI, API, business logic, and databases. Equivalence partitioning, boundary values, decision tables, pairwise testing, and risk-based prioritization help choose combinations effectively. Evidence must demonstrate not only responses, but post-processing state and side effects, ensuring cross-field defects can be reliably reproduced and fixed.
