# Scenario-Based Examples

A Domain-Specific Language (DSL) is created to express a group of problems within a particular domain. Learners may understand individual syntax elements, yet to use a DSL effectively they need to know how to combine types, expressions, rules, queries, workflows, events, and APIs into a complete solution. **Scenario-based examples** connect those concepts to practical needs: starting from business requirements, modeling data, writing the DSL program, determining execution behavior, and verifying results.

A good scenario does not merely present a sample snippet. It explains the context, input data, rules to express, design decisions, expected outcomes, and edge cases. Learners need to see why a DSL construct fits the problem, what happens when data changes, and how to test to avoid unexpected behavior.

The examples in this lesson use illustrative syntax. An actual DSL may use different keywords, data types, or declaration forms. The goal is to learn how to analyze a problem and map it onto DSL components, rather than mechanically memorizing a single syntax.

This lesson presents an approach to reading and building scenarios, then walks through scenarios covering pricing, validation, querying and reporting, approval workflows, event processing, access policies, document generation, and data transformation. Finally, it covers how to test, extend, and create new scenarios yourself.

## 1. How to Approach a DSL Scenario

Before writing DSL code, translate natural-language requirements into a testable model.

### 1.1. Reading Business Requirements

A requirement typically contains:
- Actor: who performs or uses the feature.
- Input: incoming data.
- Rule: condition or formula.
- Action: what the system needs to do.
- Output: result to produce.
- Constraint: limits and validity conditions.
- Exception: rejection or error cases.
- Audit: information that must be recorded.

For example, the requirement "Gold tier customers receive a 10% discount on orders from 500,000 VND, excluding items already on sale" can be analyzed as:

| Component | Content |
| --- | --- |
| Actor | Pricing system |
| Input | Customer tier, total amount, list of items |
| Rule | Gold, total amount reaches threshold, no already-discounted items |
| Action | Calculate discount |
| Output | Discount amount and total after discount |
| Constraint | Discount must not exceed order total |
| Exception | Missing input or negative amount |

### 1.2. Defining the Data Model

Do not start from syntax. Identify the entities, records, enums, and data types needed.

~~~text
enum CustomerTier {
  STANDARD
  SILVER
  GOLD
}

record OrderItem {
  productId: ProductId
  quantity: Integer
  unitPrice: Decimal
  alreadyDiscounted: Boolean
}

record Order {
  id: OrderId
  customerTier: CustomerTier
  items: List<OrderItem>
}
~~~

The data model helps the type checker verify fields and expressions while clarifying which values may be null or fall within specific domains.

### 1.3. Separating Conditions, Computations, and Actions

A scenario may have three groups of logic:
- Conditions deciding whether a rule applies.
- Computations producing values.
- Actions mutating the system or calling services.

If the DSL supports pure expressions, use expressions for conditions and computations. Side effects should go through controlled actions or capabilities.

### 1.4. Defining Expected Results

Examples need concrete inputs and concrete outputs. Writing a DSL snippet without specifying the result makes it hard for learners to know whether the program works correctly.

### 1.5. Listing Edge Cases

At minimum, consider:
- Empty input.
- Null values.
- Values equal to thresholds.
- Values immediately below and above thresholds.
- Duplicates.
- Type mismatches.
- Insufficient permissions.
- Timeouts or dependency failures.

### 1.6. Execution Lifecycle

A scenario typically goes through:

~~~text
Requirement
    |
    v
Domain Model
    |
    v
DSL Source
    |
    v
Parse and Type Check
    |
    v
Validate
    |
    v
Execute
    |
    v
Expected Result
    |
    v
Tests and Diagnostics
~~~

Understanding this pipeline helps distinguish syntax errors, type errors, validation errors, and runtime errors.

## 2. Scenario 1: Order Pricing and Discounts

The pricing scenario is well suited for learning records, enums, expressions, conditionals, functions, and boundary-value testing.

### 2.1. Requirements

A store has the following policy:
- GOLD customers receive a 10% discount.
- SILVER customers receive a 5% discount.
- STANDARD receives no tier discount.
- Orders from 1,000,000 VND receive an additional 3% discount.
- Items already under a promotion are excluded from the tier discount.
- Total discount cannot exceed the order's total value.

### 2.2. Data Model

~~~text
enum CustomerTier {
  STANDARD
  SILVER
  GOLD
}

record Item {
  sku: String
  quantity: Integer
  unitPrice: Decimal
  promotionApplied: Boolean
}

record Order {
  id: String
  tier: CustomerTier
  items: List<Item>
}
~~~

### 2.3. Total Calculation Functions

~~~text
function lineTotal(item: Item): Decimal {
  return item.quantity * item.unitPrice
}

function orderTotal(order: Order): Decimal {
  return order.items.sum(item => lineTotal(item))
}
~~~

If the DSL lacks lambdas or aggregates, another collection operation syntax can be used. What matters is calculating totals from quantity and unitPrice using the Decimal type.

### 2.4. Determining the Tier Discount Rate

~~~text
function tierRate(tier: CustomerTier): Decimal {
  if tier == GOLD {
    return 0.10
  }

  if tier == SILVER {
    return 0.05
  }

  return 0
}
~~~

This function is a pure expression: the same input always returns the same result.

### 2.5. Excluding Already-Promoted Items

~~~text
function eligibleSubtotal(order: Order): Decimal {
  return order.items
    .filter(item => not item.promotionApplied)
    .sum(item => lineTotal(item))
}
~~~

Only the eligible subtotal is used to compute the tier discount. This avoids stacking two promotions on the same item when policy disallows it.

### 2.6. Computing the Result

~~~text
record PriceResult {
  subtotal: Decimal
  tierDiscount: Decimal
  orderDiscount: Decimal
  totalDiscount: Decimal
  finalTotal: Decimal
}

function calculatePrice(order: Order): PriceResult {
  let subtotal = orderTotal(order)
  let eligible = eligibleSubtotal(order)

  let tierDiscount = eligible * tierRate(order.tier)
  let orderRate = if subtotal >= 1000000 then 0.03 else 0
  let orderDiscount = subtotal * orderRate

  let discount = min(subtotal, tierDiscount + orderDiscount)

  return PriceResult {
    subtotal: subtotal,
    tierDiscount: tierDiscount,
    orderDiscount: orderDiscount,
    totalDiscount: discount,
    finalTotal: subtotal - discount
  }
}
~~~

### 2.7. Sample Input

~~~text
Order {
  id: "ORD-1001",
  tier: GOLD,
  items: [
    Item("A", 2, 200000, false),
    Item("B", 1, 500000, true)
  ]
}
~~~

The pre-discount total is 900,000 VND. The eligible subtotal for the tier discount is 400,000 VND. Because the order total has not reached 1,000,000 VND, the tier discount is 40,000 VND and the order-threshold discount is 0.

Result:

~~~text
PriceResult {
  subtotal: 900000,
  tierDiscount: 40000,
  orderDiscount: 0,
  totalDiscount: 40000,
  finalTotal: 860000
}
~~~

### 2.8. Edge Cases

| Case | Expected Result |
| --- | --- |
| Order with no items | Total amount equals 0 |
| Quantity equals 0 | Rejected by validation or line total equals 0 per policy |
| Negative unit price | Invalid input |
| Total equals exactly 1,000,000 | Threshold applies if condition is greater-than-or-equal |
| All items already discounted | Tier discount equals 0 |
| Discount greater than subtotal | Final total is non-negative |

### 2.9. Takeaways

This scenario combines types, records, enums, functions, filters, aggregates, and conditional expressions. It also shows that business policies must be expressed distinctly: eligible subtotal differs from order total, and each discount type may use a different calculation basis.

## 3. Scenario 2: Business Registration Validation

Validation DSLs are commonly used to check data before saving or proceeding to the next step.

### 3.1. Requirements

A business registration record requires:
- A tax code.
- A business name.
- A valid contact email.
- An establishment date not in the future.
- Charter capital greater than 0.
- If the business type is COMPANY, a legal representative is required.

Some errors must block submission; some warnings only require user confirmation.

### 3.2. Data Model

~~~text
enum BusinessType {
  COMPANY
  HOUSEHOLD
}

record Registration {
  taxCode: String?
  legalName: String?
  contactEmail: String?
  establishedDate: Date?
  charterCapital: Decimal?
  businessType: BusinessType
  representativeName: String?
}
~~~

The question mark after a type indicates a nullable field in the illustrative syntax.

### 3.3. Declaring Rules

~~~text
rule TAX_CODE_REQUIRED {
  when registration.taxCode == null
  severity ERROR
  message "Tax code is required"
}

rule LEGAL_NAME_REQUIRED {
  when registration.legalName == null
    or trim(registration.legalName) == ""
  severity ERROR
  message "Business name cannot be blank"
}

rule CAPITAL_POSITIVE {
  when registration.charterCapital == null
    or registration.charterCapital <= 0
  severity ERROR
  message "Charter capital must be greater than 0"
}
~~~

### 3.4. Conditional Rules

~~~text
rule REPRESENTATIVE_REQUIRED {
  when registration.businessType == COMPANY
    and registration.representativeName == null
  severity ERROR
  message "Company registration must declare a representative"
}
~~~

This rule applies only when the type is COMPANY. For HOUSEHOLD, this condition produces no error.

### 3.5. Time-Based Validation

~~~text
rule ESTABLISHED_DATE_NOT_FUTURE {
  when registration.establishedDate > executionContext.today
  severity ERROR
  message "Establishment date cannot be in the future"
}
~~~

Passing the current date via an execution context makes tests reproducible. If rules read the system clock directly, the same input can yield different results at different times.

### 3.6. Collecting Validation Results

~~~text
record ValidationIssue {
  code: String
  severity: Severity
  message: String
  field: String?
}

record ValidationResult {
  valid: Boolean
  issues: List<ValidationIssue>
}
~~~

A validator can execute all rules and return multiple issues instead of stopping at the first error.

### 3.7. Sample Result

For a registration missing taxCode, with a malformed email, and missing representativeName despite businessType being COMPANY, the result may be:

~~~text
ValidationResult {
  valid: false,
  issues: [
    { code: "TAX_CODE_REQUIRED", severity: ERROR },
    { code: "EMAIL_INVALID", severity: ERROR },
    { code: "REPRESENTATIVE_REQUIRED", severity: ERROR }
  ]
}
~~~

### 3.8. Errors and Warnings

Not every rule needs to block saving:
- ERROR: data cannot be accepted.
- WARNING: data may be valid but needs review.
- INFO: supplemental information.

Workflows or form UIs can handle each severity differently.

### 3.9. Takeaways

The validation scenario demonstrates turning requirements into small, independent rules with stable codes, severities, and messages. Rules should be independent, easy to test, and free of side effects.

## 4. Scenario 3: Querying and Generating Revenue Reports

A query DSL is suitable for selecting data, filtering, joining, grouping, and projecting.

### 4.1. Requirements

The report must:
- Include only paid orders.
- Restrict to a time period.
- Group by store.
- Compute order count and revenue.
- Sort by revenue descending.
- Display only the top 10 stores.

### 4.2. Model

~~~text
record Order {
  id: OrderId
  storeId: StoreId
  status: OrderStatus
  total: Decimal
  paidAt: Instant?
}
~~~

### 4.3. Query

~~~text
from Order as order
where order.status == PAID
  and order.paidAt >= periodStart
  and order.paidAt < periodEnd
group by order.storeId
select {
  storeId: group.key,
  orderCount: group.count(),
  revenue: group.sum(order.total)
}
order by revenue desc
limit 10
~~~

The time range uses an inclusive lower bound and an exclusive upper bound. This lets adjacent periods concatenate without double-counting boundary timestamps.

### 4.4. Joining Store Names

~~~text
from Order as order
join Store as store on store.id == order.storeId
where order.status == PAID
  and order.paidAt >= periodStart
  and order.paidAt < periodEnd
group by {
  store.id,
  store.name
}
select {
  storeId: group.key.id,
  storeName: group.key.name,
  orderCount: group.count(),
  revenue: group.sum(order.total)
}
order by revenue desc
limit 10
~~~

### 4.5. Output Type

~~~text
record StoreRevenue {
  storeId: StoreId
  storeName: String
  orderCount: Integer
  revenue: Decimal
}
~~~

### 4.6. Considerations

- If paidAt is null, the record does not satisfy the time condition.
- If a store no longer exists, an inner join excludes that order; a left join keeps it with a nullable storeName.
- If refunds exist, clarify whether revenue is gross or net.
- If currencies differ, do not sum directly before converting.
- Pagination needs a stable sort key, potentially adding storeId as a tie-breaker.
- The query needs appropriate indexes on status, paidAt, and storeId.

### 4.7. Testing

Use small data with hand-calculated results:
- One store with two paid orders.
- One pending order.
- One order outside the time range.
- One order with paidAt null.
- Two stores with equal revenue.

Verify both counts and aggregated totals.

## 5. Scenario 4: Expense Approval Workflow

A workflow DSL describes states, events, guards, and actions in a long-running process.

### 5.1. Requirements

An employee submits an expense reimbursement request. A manager approves or rejects it. If the amount exceeds the manager's approval limit, the request must be escalated to a director. Upon final approval, the system initiates a payment order.

### 5.2. States

~~~text
DRAFT
SUBMITTED
WAITING_FOR_MANAGER
WAITING_FOR_DIRECTOR
APPROVED
REJECTED
PAYMENT_PENDING
PAID
FAILED
~~~

### 5.3. Context

~~~text
context ExpenseRequest {
  requestId: RequestId
  employeeId: UserId
  amount: Decimal
  currency: Currency
  managerId: UserId?
  directorId: UserId?
  decisionReason: String?
  paymentReference: String?
}
~~~

### 5.4. Transitions

~~~text
initial state DRAFT

transition DRAFT -> SUBMITTED
  on submit
  when amount > 0

transition SUBMITTED -> WAITING_FOR_MANAGER
  on submissionAccepted

transition WAITING_FOR_MANAGER -> APPROVED
  on managerApproved
  when amount <= managerApprovalLimit

transition WAITING_FOR_MANAGER -> WAITING_FOR_DIRECTOR
  on managerApproved
  when amount > managerApprovalLimit

transition WAITING_FOR_MANAGER -> REJECTED
  on managerRejected

transition WAITING_FOR_DIRECTOR -> APPROVED
  on directorApproved

transition WAITING_FOR_DIRECTOR -> REJECTED
  on directorRejected

transition APPROVED -> PAYMENT_PENDING
  on paymentRequested

transition PAYMENT_PENDING -> PAID
  on payment.succeeded

transition PAYMENT_PENDING -> FAILED
  on payment.failed
~~~

### 5.5. Guards and Separation of Duties

A guard can require that the approver is not the requester:

~~~text
when currentActor.id != request.employeeId
  and currentActor.hasRole("MANAGER")
~~~

Actor identity must come from the host's trusted security context. Never trust roles self-declared by the client.

### 5.6. Actions

Upon entering PAYMENT_PENDING, the workflow can invoke the payment service with an idempotency key. If the payment.succeeded event is delivered multiple times, the runtime must deduplicate so the payment is not recorded twice.

### 5.7. Timeouts

If the manager does not respond within the deadline, the workflow can:
- Send a reminder.
- Escalate to a higher-level manager.
- Transition to OVERDUE.
- Keep the current state and create an operations task.

A timeout is an explicit independent trigger, not a state that appears automatically simply because time has passed.

### 5.8. Takeaways

The workflow scenario shows that states represent stages, events trigger transitions, guards enforce permissions or business conditions, and actions produce side effects. Durable state persistence, duplicate event handling, and retry policies are required.

## 6. Scenario 5: Reacting to Inventory Events

An event-driven DSL describes how a system reacts to events emitted by other components.

### 6.1. Requirements

When a product's available inventory drops below the safety threshold:
- Send an alert to the stock owner.
- Create a replenishment draft if no open replenishment request exists.
- Do not create duplicate requests when the same event is delivered multiple times.

### 6.2. Event Schema

~~~text
event InventoryLevelChanged {
  eventId: EventId
  productId: ProductId
  warehouseId: WarehouseId
  available: Integer
  occurredAt: Instant
}
~~~

### 6.3. Rule

~~~text
on InventoryLevelChanged as event
when event.available < inventoryPolicy.minimum(event.productId)
do {
  notifyStockOwner(event.productId, event.warehouseId)

  if not replenishment.existsOpen(event.productId, event.warehouseId) {
    replenishment.createDraft(
      event.productId,
      event.warehouseId
    )
  }
}
~~~

### 6.4. Idempotency

Event IDs help detect duplicate deliveries. However, saving the event ID only after side effects finish can introduce race conditions or desynchronization. An inbox record in the same transaction as processing state, or idempotent action APIs, can be used.

### 6.5. Event Ordering

If an older event arrives after a newer event, the rule should not overwrite current inventory state with stale data. Use sequence numbers or read a fresh snapshot from the inventory service.

### 6.6. Failure Handling

If the notification service fails:
- Retry with backoff.
- Do not create multiple replenishment requests.
- Record execution status.
- Move to a dead-letter queue after max attempts.
- Allow controlled operator replay.

### 6.7. Takeaways

The event scenario helps distinguish events from commands, apply correlation and idempotency, and handle duplicates, ordering, and retries. A DSL must not assume messages are delivered only once.

## 7. Scenario 6: Access Control Policy

A policy DSL expresses decisions to allow or deny an action based on subject, resource, action, and context.

### 7.1. Requirements

Employees may only view customer records belonging to their branch. Branch managers may view all records in their branch. Support staff may view a subset of masked fields.

### 7.2. Policy Model

~~~text
record Subject {
  id: UserId
  role: Role
  branchId: BranchId
}

record Resource {
  customerId: CustomerId
  branchId: BranchId
  classification: DataClass
}

record AccessRequest {
  subject: Subject
  resource: Resource
  action: Action
}
~~~

### 7.3. Policy

~~~text
policy customerRead {
  deny if subject.disabled

  allow if action == READ
    and subject.role == BRANCH_MANAGER
    and subject.branchId == resource.branchId

  allow if action == READ
    and subject.role == EMPLOYEE
    and subject.branchId == resource.branchId

  allow if action == READ
    and subject.role == SUPPORT
    and resource.classification == MASKED_VIEW

  default deny
}
~~~

### 7.4. Deny by Default

If no rule allows access, the decision is deny. This prevents accidentally granting access when a new role or resource type is introduced.

### 7.5. Field-Level Policy

It is possible to determine which fields are returned:

~~~text
if subject.role == SUPPORT {
  project {
    customer.id,
    customer.name,
    maskedPhone: maskPhone(customer.phone)
  }
}
~~~

However, masking and authorization must be enforced at an authoritative service. Do not rely solely on UI or client-controlled projections.

### 7.6. Policy Testing

Build a test matrix across subject, resource, action, and expected decision. Test same-branch access, cross-branch denial, disabled subjects, unknown roles, and default deny.

### 7.7. Takeaways

Policy DSLs require clear semantics for precedence, deny/allow rules, default behavior, and trusted identity. A flawed policy can leak data, so versioning, auditing, and matrix testing are essential.

## 8. Scenario 7: Generating Documents from Templates

A template DSL helps generate emails, contracts, reports, or documents from structured data.

### 8.1. Requirements

Generate an order confirmation containing:
- Customer name.
- Order ID.
- List of items.
- Total amount.
- Estimated delivery date.
- Greeting in the customer's language.

### 8.2. Template

~~~text
document OrderConfirmation {
  title: "Order Confirmation"

  section greeting {
    if customer.locale == "vi-VN" {
      text "Xin chào " + customer.displayName
    } else {
      text "Hello " + customer.displayName
    }
  }

  section orderInfo {
    text "Order ID: " + order.id
    table order.items {
      column "Item" = item.name
      column "Quantity" = item.quantity
      column "Amount" = formatMoney(item.total, customer.locale)
    }
  }

  section summary {
    text "Total: " + formatMoney(order.total, customer.locale)
    text "Estimated delivery: " + formatDate(order.estimatedDelivery)
  }
}
~~~

### 8.3. Escaping

User data must be escaped according to output context. HTML text, HTML attributes, URLs, JavaScript, and SQL have different rules. Never concatenate untrusted input into raw markup.

### 8.4. Localization

Date, number, and currency formatting depend on locale and timezone. Pass locale explicitly in context rather than relying on the host machine configuration.

### 8.5. Template Security

Templates should only read provided data. Disallow arbitrary file includes, network access, or unrestricted host function calls.

### 8.6. Output Validation

Limit document size, table row count, and nested section depth. Validate output type and encoding before sending or storing.

### 8.7. Takeaways

The template scenario combines data binding, conditionals, iteration, formatting, and output generation. Security depends on context-aware escaping and capability restrictions.

## 9. Scenario 8: Transforming Data Between Two Schemas

An integration DSL typically maps data from a source system to a target system's contract.

### 9.1. Requirements

A sales system sends orders in a legacy schema. The warehouse system expects a new schema:
- customerCode becomes customerId.
- itemCode becomes sku.
- quantity must be a positive integer.
- currency must be normalized to an ISO code.
- note field may be null.

### 9.2. Source and Target Schemas

~~~text
record LegacyOrder {
  orderNo: String
  customerCode: String
  lines: List<LegacyLine>
  currencyText: String
  note: String?
}

record LegacyLine {
  itemCode: String
  qty: Decimal
}

record WarehouseOrder {
  id: OrderId
  customerId: CustomerId
  items: List<WarehouseItem>
  currency: CurrencyCode
  note: String?
}

record WarehouseItem {
  sku: String
  quantity: Integer
}
~~~

### 9.3. Mapping

~~~text
mapping legacyToWarehouse(source: LegacyOrder): WarehouseOrder {
  return WarehouseOrder {
    id: parseOrderId(source.orderNo),
    customerId: resolveCustomer(source.customerCode),
    items: source.lines.map(line => WarehouseItem {
      sku: normalizeSku(line.itemCode),
      quantity: toIntegerExact(line.qty)
    }),
    currency: parseCurrencyCode(source.currencyText),
    note: source.note
  }
}
~~~

### 9.4. Validation and Error Handling

If qty is 1.5, toIntegerExact must report an error instead of silently rounding. If the currency code is invalid, the mapping must produce a diagnostic including the source field so users know which field failed.

### 9.5. Versioning

Source and target schemas must be versioned. When the warehouse adds a required field, legacy mappings may become invalid. Multiple mapping versions or staged migrations can be maintained.

### 9.6. Idempotency

If an order message is redelivered, the target system must recognize the same order version or event ID to avoid creating duplicate records.

### 9.7. Takeaways

Mapping DSLs require explicit type conversions, validation, error locations, schema versions, and idempotency. Do not hide conversion errors behind arbitrary defaults.

## 10. Scenario 9: Automated Support Ticket Routing

A rule DSL can classify tickets and select the appropriate queue.

### 10.1. Requirements

- Billing tickets are routed to the Billing team.
- Urgent tickets receive priority.
- VIP customers receive priority within the same urgency level.
- Tickets missing required details must go to a queue for collecting additional information.

### 10.2. Model

~~~text
enum TicketCategory {
  BILLING
  TECHNICAL
  GENERAL
}

enum Priority {
  LOW
  NORMAL
  HIGH
  URGENT
}

record Ticket {
  id: TicketId
  category: TicketCategory
  priority: Priority
  customerTier: CustomerTier
  hasRequiredDetails: Boolean
}
~~~

### 10.3. Rules

~~~text
rule routeTicket(ticket: Ticket): QueueName {
  if not ticket.hasRequiredDetails {
    return "NEED_INFO"
  }

  if ticket.category == BILLING {
    return "BILLING"
  }

  if ticket.priority == URGENT {
    return "URGENT_SUPPORT"
  }

  if ticket.customerTier == GOLD {
    return "VIP_SUPPORT"
  }

  return "GENERAL_SUPPORT"
}
~~~

### 10.4. Precedence

Condition ordering is part of the policy. If a ticket is both BILLING and URGENT, the example above routes it to BILLING because that condition is checked first. If business requirements dictate that URGENT takes highest priority, reorder the checks or express priority using a score.

### 10.5. Rule Conflicts

If rules are declared independently and match simultaneously, the DSL needs a conflict resolution rule:
- First match.
- Highest priority.
- Collect all actions.
- Reject ambiguity.

Never let file order or load order accidentally decide routing.

### 10.6. Decision Table Testing

| Category | Priority | Tier | Required details | Queue |
| --- | --- | --- | --- | --- |
| BILLING | NORMAL | STANDARD | Yes | BILLING |
| TECHNICAL | URGENT | STANDARD | Yes | URGENT_SUPPORT |
| GENERAL | LOW | GOLD | Yes | VIP_SUPPORT |
| BILLING | HIGH | GOLD | No | NEED_INFO |

### 10.7. Takeaways

The routing scenario shows that rule precedence, decision tables, and evaluation order change outcomes. Decision tables make testing combinations of conditions clearer.

## 11. Scenario 10: Tiered Pricing with Caps

A formula DSL can describe tiered pricing, such as storage fees or API usage fees.

### 11.1. Requirements

- First 1,000 requests are free.
- Requests 1,001 to 10,000: 20 VND per request.
- Above 10,000: 12 VND per request above the threshold.
- Monthly fee does not exceed 500,000 VND.

### 11.2. Formula

~~~text
function calculateMonthlyFee(requestCount: Integer): Decimal {
  let firstTier = max(0, min(requestCount, 1000))
  let secondTier = max(0, min(requestCount - 1000, 9000))
  let thirdTier = max(0, requestCount - 10000)

  let rawFee = secondTier * 20 + thirdTier * 12
  return min(rawFee, 500000)
}
~~~

### 11.3. Boundary Checks

| Request count | Fee |
| ---: | ---: |
| 0 | 0 |
| 1,000 | 0 |
| 1,001 | 20 |
| 10,000 | 180,000 |
| 10,001 | 180,012 |
| Very large | Capped at 500,000 |

The variable firstTier does not affect rawFee because the first tier is free; it can be omitted if the DSL does not need it. In practice, keep formulas simple and avoid unused variables.

### 11.4. Numeric Types

When computing money, use Decimal or a currency type with clear precision. Avoid binary floating-point if rounding could introduce monetary discrepancies.

### 11.5. Takeaways

Tiered pricing requires defining upper bounds, lower bounds, inclusive/exclusive boundaries, rounding, and caps. Always test right at tier transition points.

## 12. Scenario 11: Classifying Data by Sensitivity Level

A policy DSL can label data and specify how it may be used.

### 12.1. Requirements

- Public data can be displayed broadly.
- Internal data is restricted to employees.
- Confidential data requires specific roles.
- Personal data must be masked when used for support.
- Do not export confidential data to test environments.

### 12.2. Classification

~~~text
enum DataClass {
  PUBLIC
  INTERNAL
  CONFIDENTIAL
  PERSONAL
}
~~~

### 12.3. Policy

~~~text
policy canExport(field: Field, target: Environment): Boolean {
  if field.classification == PUBLIC {
    return true
  }

  if target == PRODUCTION {
    return currentActor.hasRole("DATA_OPERATOR")
  }

  if field.classification == PERSONAL {
    return false
  }

  return field.classification == INTERNAL
}
~~~

### 12.4. Masking

A separate policy can govern presentation:

~~~text
if field.classification == PERSONAL
  and currentActor.hasRole("SUPPORT") {
  return mask(field.value)
}
~~~

Do not treat masking as a substitute for authorization. Some data remains sensitive even when partially obscured.

### 12.5. Auditing

Log who accessed or exported data, its classification, purpose, environment, and policy version. Do not log raw personal values unnecessarily.

### 12.6. Takeaways

The data classification scenario shows that a policy DSL can support data governance, provided enforcement sits at a trusted boundary rather than relying on client-supplied rules.

## 13. Scenario 12: Building a Refund Processing Workflow

Refunds illustrate side effects, state tracking, and compensation.

### 13.1. Requirements

- Receive a refund request.
- Verify the order was paid.
- Verify the requested amount does not exceed the refundable balance.
- Require approval if the amount is large.
- Call the payment provider.
- Record the outcome and notify the customer.

### 13.2. States

~~~text
REQUESTED
VALIDATING
WAITING_FOR_APPROVAL
APPROVED
PROCESSING
REFUNDED
REJECTED
FAILED
~~~

### 13.3. Workflow

~~~text
workflow refundRequest(request: RefundRequest) {
  initial state REQUESTED

  transition REQUESTED -> VALIDATING
    on start

  transition VALIDATING -> WAITING_FOR_APPROVAL
    on validationPassed
    when request.amount > approvalThreshold

  transition VALIDATING -> APPROVED
    on validationPassed
    when request.amount <= approvalThreshold

  transition WAITING_FOR_APPROVAL -> APPROVED
    on managerApproved

  transition WAITING_FOR_APPROVAL -> REJECTED
    on managerRejected

  transition APPROVED -> PROCESSING
    on processRefund
    do paymentProvider.refund(
      request.paymentId,
      request.amount,
      request.idempotencyKey
    )

  transition PROCESSING -> REFUNDED
    on provider.refundSucceeded

  transition PROCESSING -> FAILED
    on provider.refundFailed
}
~~~

### 13.4. Business Validation

Validation must verify:
- Payment exists.
- Payment has been captured.
- Refund amount is positive.
- Current refunds plus new refund do not exceed captured amount.
- Request belongs to the correct tenant.
- Currency is compatible.

### 13.5. Idempotency and Unknown State

If a request times out after the provider processed the refund but before the response arrives, never send a new refund with a different key. Use a stable idempotency key and a reconciliation query to determine the outcome.

### 13.6. Compensation and Manual Review

If the refund succeeded at the provider but internal recording failed, you cannot simply call refund again. Reconcile the provider's state, record the outcome, or route to manual review.

### 13.7. Takeaways

Workflows with side effects require state persistence, idempotency, timeouts, retries, and reconciliation. A network error does not mean the business operation did not happen.

## 14. Scenario 13: Generating Schemas from a DSL Model

A DSL declaring domain models can generate JSON Schema, SQL DDL, or API contracts.

### 14.1. Model

~~~text
entity Customer {
  id: CustomerId primary
  name: String required
  email: Email unique
  createdAt: Instant required
  status: CustomerStatus default ACTIVE
}
~~~

### 14.2. Target JSON Schema

A generator can produce an equivalent schema:
- id is required.
- name is a string.
- email has format email and unique metadata if supported by the target.
- createdAt is date-time.
- status has enum values and default.

### 14.3. Target SQL

A SQL generator can emit:
- Primary key.
- Not null.
- Unique constraint.
- Timestamp column.
- Default value.
- Indexes per policy.

### 14.4. Mapping Semantics

Not every constraint has an equivalent representation in every target. If JSON Schema cannot express a cross-field rule, the generator may need an extension or emit a diagnostic.

### 14.5. Reproducibility

The same model, generator version, and target profile should yield deterministic output. Record generator version and configuration in artifact metadata.

### 14.6. Takeaways

The code generation scenario shows that one logical model can have multiple targets. Define mapping semantics and report constraints that cannot be represented.

## 15. How to Read and Compare Scenarios

Scenarios can share a common analysis workflow despite differing domains.

### 15.1. Identify Problem Type

| Problem Type | Common DSL Components |
| --- | --- |
| Formula | Types, expressions, functions |
| Validation | Rules, predicates, diagnostics |
| Query | Sources, filters, joins, grouping, projection |
| Workflow | States, events, transitions, actions |
| Event processing | Event schemas, handlers, idempotency |
| Authorization | Subjects, resources, policies, decisions |
| Template | Bindings, conditions, iteration, formatters |
| Data mapping | Schemas, conversions, validation |
| Code generation | Models, targets, generators, artifacts |

### 15.2. Distinguish Pure Logic and Side Effects

Mark which parts only compute and which mutate the system. Pure expressions are easy to test and reuse; actions require permissions, timeouts, retries, and auditing.

### 15.3. Identify Execution Context

Some results depend on:
- Current user.
- Tenant.
- Time.
- Locale.
- Environment.
- Policy version.
- External data snapshots.

Pass these values explicitly in context for testing and replay.

### 15.4. Identify Failure Behavior

Do not describe only the happy path. Specify:
- Invalid input.
- Dependency failure.
- Timeouts.
- Permission denied.
- Duplicate events.
- Partial success.
- Retries exhausted.
- Manual intervention.

### 15.5. Identify Observability

An operable scenario requires:
- Execution ID.
- Diagnostic codes.
- State history if applicable.
- Audit events.
- Duration and outcome.
- Links to source or artifacts.

## 16. Designing Test Cases from Scenarios

Each scenario should produce a test suite covering normal outcomes and edge cases.

### 16.1. Example-Based Tests

Supply concrete inputs and expected outputs:

~~~text
test "gold customer receives tier discount" {
  given order = sampleGoldOrder()
  when result = calculatePrice(order)
  then result.tierDiscount == 40000
}
~~~

### 16.2. Boundary-Value Tests

If a rule uses a threshold of 1,000,000, test:
- 999,999.
- 1,000,000.
- 1,000,001.

This catches off-by-one bugs such as using greater-than instead of greater-than-or-equal.

### 16.3. Equivalence Partitioning

Group inputs with similar behavior:
- Valid customer tiers.
- Invalid customer tiers.
- Positive amounts.
- Zero amounts.
- Negative amounts.

Pick a representative from each partition.

### 16.4. Decision Tables

With multiple conditions, a decision table prevents missing combinations:

| Active | Tier | Amount threshold | Expected discount |
| --- | --- | --- | --- |
| Yes | GOLD | Met | Tier + order |
| Yes | GOLD | Not met | Tier |
| Yes | STANDARD | Met | Order |
| No | GOLD | Met | None |

### 16.5. State Transition Tests

For workflows, test each transition:
- Source state.
- Event.
- Guard.
- Target state.
- Action.
- Invalid events.

### 16.6. Property-Based Tests

Check general invariants:
- Final price is non-negative.
- Discount does not exceed subtotal.
- Refund does not exceed captured amount.
- Policy defaults to deny.
- One event ID produces one logical side effect.

### 16.7. Golden Tests for Code Generation

Store expected generated output or semantic representations. Compare after each compiler change. If text output has unstable elements, normalize or compare AST/IR.

### 16.8. Integration Tests

Test host APIs, databases, message brokers, and sandboxes. Mocks speed up unit tests, but do not replace integration tests across critical boundaries.

## 17. Organizing a DSL Example Library

A structured example library helps learners find the right patterns and reuse them safely.

### 17.1. Categorizing by Domain

Can be grouped into:
- Commerce.
- Finance.
- Support.
- Inventory.
- Identity and access.
- Reporting.
- Integration.
- Workflow.
- Document generation.

### 17.2. Categorizing by Technique

Can also be tagged:
- Expression.
- Type.
- Validation.
- Query.
- State machine.
- Event.
- Policy.
- Template.
- Mapping.
- Code generation.

### 17.3. Each Example Should Have Metadata

An example should record:
- Name.
- Domain.
- DSL version.
- Features used.
- Input schema.
- Expected output.
- Required capabilities.
- Security profile.
- Test cases.
- Limitations.

### 17.4. Minimal vs. Complete Examples

A minimal example explains a single feature. A complete example demonstrates how multiple features combine in a realistic situation.

Do not start every lesson with an overly large program. Introduce small concepts first, then expand gradually.

### 17.5. Version Compatibility

Examples must state the DSL version and runtime version. When syntax or APIs change, update examples and retain compatibility history if needed.

### 17.6. Never Put Secrets in Examples

Use placeholders and synthetic fixtures. Do not commit credentials, customer data, or internal endpoints into a learning library.

## 18. Translating Natural Requirements into DSL

A useful technique is building a mapping table before writing code.

| Phrase in Requirement | Analysis Question | DSL Component |
| --- | --- | --- |
| When an order is paid | What event occurred? | Event trigger |
| If total exceeds threshold | What condition? | Guard or predicate |
| Calculate fee by distance | What formula? | Function/expression |
| Only orders within the month | Which dataset? | Query filter |
| Group by store | Group by which key? | Grouping |
| Send confirmation email | What side effect? | Action/capability |
| Wait for manager approval | What state? | Workflow state |
| Disallow other tenants reading | What permission check? | Access policy |

### 18.1. Do Not Translate Word-for-Word into Syntax

Business requirements often pack multiple ideas into one sentence. Analyze conditions and relationships first, then choose DSL constructs.

### 18.2. Clarify Ambiguous Terms

Words like "recent", "large", "eligible", and "priority" need concrete definitions:
- Exact time window.
- Thresholds.
- Priority ordering.
- Data source.
- Null handling.

### 18.3. Choose Appropriate Abstractions

A one-off condition can be an inline expression. A rule reused in multiple places can become a named predicate. A long-running sequence of actions may require a workflow rather than one large function.

### 18.4. Preserve Business Meaning in Names

Names like canApproveExpense or eligibleForDiscount convey purpose better than check1 or flagA.

## 19. Debugging a DSL Scenario

When output differs from expectations, investigate layer by layer.

### 19.1. Inspect Input

Verify real data, nullability, timezone, currency, enums, and defaults. Many DSL bugs actually stem from bad input.

### 19.2. Check Parsing and Types

If the parser or type checker reports errors, inspect the diagnostic code and source range. Do not debug runtime behavior before the program compiles validly.

### 19.3. Inspect Intermediate Values

Temporarily assign computation steps to named variables:

~~~text
let subtotal = calculateSubtotal(order)
let eligible = calculateEligibleSubtotal(order)
let rate = tierRate(order.customerTier)
let discount = eligible * rate
~~~

This reveals which step produces an unexpected value.

### 19.4. Check Branches

Observe which conditions evaluate to true or false. For multi-branch rules, log a decision trace or use a debugger if supported by the runtime.

### 19.5. Check Side Effects

Verify how many times actions were called, with what inputs, and what outcomes. Use idempotency so debugging does not cause duplicate transactions.

### 19.6. Check State and Events

For workflows, inspect state history, event IDs, correlation IDs, and guard results. Events may have been routed to the wrong instance or arrived out of order.

### 19.7. Check Policies

For authorization, record decision codes and policy versions. Avoid logging full sensitive payloads just to find out why access was denied.

## 20. Security in Learning Examples

Short examples often omit security to focus on syntax, yet learners need to know practical boundaries.

### 20.1. Do Not Trust Input

Validate inputs at boundaries. A DSL should not assume data from forms, APIs, or imported files is already valid.

### 20.2. Do Not Trust Program-Declared Identity

User, role, and tenant context must come from the authenticated host. Never let DSL source elevate privileges by assigning roles itself.

### 20.3. Restrict Capabilities

Query examples only need read capabilities. Pricing examples only need input records. Workflow examples only need specific actions.

### 20.4. Resource Limits

Enforce limits on query rows, execution time, recursion, collection sizes, output sizes, and action counts.

### 20.5. Do Not Expose Secrets

Examples should use references or mock providers. Never put real tokens or passwords in source.

### 20.6. Validate Outputs

The host verifies schemas, ranges, and business invariants before persisting or returning results.

## 21. Extending a Scenario in Stages

A learning example can evolve through progressive stages:

1. **Stage 1 — Expression:** compute a single value from input.
2. **Stage 2 — Function:** name and reuse the formula.
3. **Stage 3 — Rule:** add conditions and diagnostics.
4. **Stage 4 — Data access:** read data through queries or capabilities.
5. **Stage 5 — Workflow:** model states and events.
6. **Stage 6 — Integration:** invoke services and handle async results.
7. **Stage 7 — Operations:** add auditing, metrics, retries, and recovery.

### 21.1. Keep Each Step Runnable

After each stage, the program should parse, validate, or pass tests. Avoid adding multiple features at once, which makes it hard to pinpoint where a bug started.

### 21.2. Keep Outputs Stable

When adding features, write regression tests to verify that existing cases still yield the expected results.

### 21.3. Evaluate Abstractions

If an abstraction is used only once and makes the example harder to read, it may not be needed yet. If logic repeats or carries business meaning, an abstraction can clarify the program.

## 22. Practice Exercises

The following exercises can be used for self-practice or workshops.

### Exercise 1: Membership Pricing

Create a function computing prices by membership tier. Add an order-total threshold and a maximum discount cap. Write tests at all boundaries.

### Exercise 2: Order Validation

Validate:
- At least one item.
- Positive quantity.
- Non-negative unit price.
- Complete shipping address fields.
- Supported currency.

Return all diagnostics alongside related fields.

### Exercise 3: Customer Report

Find customers with at least three orders within a time range. Project customer ID, name, order count, and total spend. Sort by total spend.

### Exercise 4: Leave Request Workflow

Model DRAFT, SUBMITTED, APPROVED, REJECTED, and CANCELLED. Enforce that the requester cannot approve their own request. Add a timeout for the manager-approval step.

### Exercise 5: Inventory Alert Event

Receive inventory change events. Send an alert when below threshold. Handle duplicate events and out-of-order events.

### Exercise 6: Access Policy

Build a policy for reading records by role and branch. Default deny. Write a decision table covering subject and resource combinations.

### Exercise 7: Invoice Template

Generate an invoice from an order record. Support locale, currency formatting, and item lists. Escape content and bound output.

### Exercise 8: Schema Mapping

Transform data from schema version 1 to version 2. Test conversion errors, required fields, and compatibility.

### Exercise 9: Usage Fee Query

Calculate tiered fees from usage records. Add caps, rounding, and currency. Test values just below and above each threshold.

### Exercise 10: Payment Integration

Model an asynchronous payment request. Handle accepted, declined, timeout, duplicate callbacks, and reconciliation.

## 23. Criteria for Evaluating a Good DSL Example

A helpful example should teach both the problem and the solution.

### 23.1. Clear Context

Learners know who uses it, for what purpose, and where the data comes from.

### 23.2. Suitable Model

Types and schemas accurately reflect domain concepts. Nullability, enums, and constraints are explicitly declared.

### 23.3. Feature-Focused Syntax

The example highlights the concept being taught. Do not mix unrelated abstractions into one snippet.

### 23.4. Verifiable Output

Includes concrete inputs, expected outputs, or expected state transitions.

### 23.5. Includes Edge Cases

The example does not run only on ideal data. It demonstrates behavior with nulls, boundaries, duplicates, and errors.

### 23.6. States Limits and Assumptions

Clearly marks illustrative syntax, runtime- or provider-dependent features, and underlying assumptions.

### 23.7. Includes Security Context

Do not use examples to teach dangerous patterns like raw SQL, arbitrary network access, or unrestricted permissions without explaining boundaries.

### 23.8. Reproducible

Records DSL version, input fixtures, runtime version, or required dependencies. Does not depend on non-shareable production data.

## 24. Conclusion

Scenario-based examples help learners see how a DSL solves a problem from business requirements through data, rules, queries, workflows, events, policies, and outputs. Scenarios covering pricing, validation, reporting, approvals, inventory events, access control, templates, mapping, and code generation demonstrate that each problem type calls for a fitting set of constructs.

When building an example, start with actors, inputs, rules, actions, outputs, and constraints. Model data before writing syntax, separate pure expressions from side effects, specify expected results, and test edge cases. For workflows and integrations, include state persistence, idempotency, timeouts, retries, and auditing. For policies and data, require trusted identity, least privilege, and enforcement at host boundaries.

A strong example library spans multiple levels, is runnable, specifies versions, and ships with tests. Learners do not just copy code—they understand how to choose abstractions, predict behavior, and verify outcomes. Once scenario analysis becomes second nature, they can translate new requirements into clear, safe, and maintainable DSL programs on their own.
