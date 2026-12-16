# How Structural Schema Differs from Business Rules

When an application receives configuration, a JSON request, or data from another system, it must determine whether the data is valid. Two concepts frequently appear: **schema** and **business rules**. They are related, yet they answer two different questions.

A schema describes the shape and contract of data: which fields are allowed to appear, which data types are accepted, which fields are required, and whether values fall within structural bounds. Business rules describe the meaning of data within a specific domain: whether an order is allowed to transition state, whether a customer is eligible to buy on installment, or whether total allocation complies with policy.

This boundary is not absolute in terms of tool capabilities. A schema can express certain dependent conditions and conditional choices; a business validator can also check types and value domains. The key distinction is the **purpose of the rule**: structural contract versus meaning and operational validity in the business domain.

## 1. A Schema Answers Whether Data Has the Right Shape

Suppose an API receives a request to create an order:

```json
{
  "customerId": "C1024",
  "currency": "VND",
  "items": [
    { "productId": "P10", "quantity": 2 },
    { "productId": "P21", "quantity": 1 }
  ],
  "shippingAddress": {
    "city": "Da Nang",
    "postalCode": "550000"
  }
}
```

A schema can describe that:

- The request must be an object.
- `customerId` is a non-empty string.
- `currency` belongs to the set of currency codes accepted by the API.
- `items` is an array with at least one element.
- Each element has `productId` as a string and `quantity` as a positive integer.
- `shippingAddress` is an object with required fields per the contract.
- Undefined fields may be rejected.

These conditions define the input structure. They help clients, servers, IDEs, code generators, and test suites understand the same data shape.

### 1.1. Contents Commonly Described in a Schema

| Element | Example | Purpose |
| --- | --- | --- |
| Data type | `object`, `array`, `string`, `integer`, `boolean` | Specifies the kind of value. |
| Required fields | `required: ["customerId", "items"]` | Requires properties to be present. |
| Value range | `minimum`, `maximum`, `minLength`, `maxItems` | Bounds value or size. |
| Value set | `enum`, `const` | Restricts allowed choices. |
| Nested structure | `properties`, `items`, `$ref` | Describes objects and child elements. |
| String pattern | `pattern` | Checks strings against a regular expression. |
| Structural conditions | `if`/`then`/`else`, `dependentRequired` | Expresses certain relationships between field presence or values. |
| Additional fields | `additionalProperties` | Governs how undeclared properties are handled. |

A schema does not have to be only a JSON Schema file. It can be an OpenAPI schema, Protobuf message, GraphQL input type, Avro schema, language data type, or framework-defined contract.

### 1.2. JSON Schema Example

A condensed schema for the order-creation request:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "customerId": {
      "type": "string",
      "minLength": 1
    },
    "currency": {
      "type": "string",
      "enum": ["VND", "USD"]
    },
    "items": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "properties": {
          "productId": { "type": "string", "minLength": 1 },
          "quantity": { "type": "integer", "minimum": 1 }
        },
        "required": ["productId", "quantity"],
        "additionalProperties": false
      }
    },
    "shippingAddress": {
      "type": "object",
      "properties": {
        "city": { "type": "string", "minLength": 1 },
        "postalCode": { "type": "string", "minLength": 1 }
      },
      "required": ["city", "postalCode"],
      "additionalProperties": false
    }
  },
  "required": ["customerId", "currency", "items", "shippingAddress"],
  "additionalProperties": false
}
```

This schema can catch `quantity: "two"`, missing `customerId`, an empty `items` array, or an undeclared property. It does not need to know the product's selling price, inventory status, or whether the customer has permission to place orders.

### 1.3. A Schema Is a Contract Usable by Multiple Tools

When a schema is published, multiple components can share it:

- Clients validate data before sending.
- Servers validate requests before processing.
- IDEs suggest fields and values.
- Tools generate client/server models.
- Contract tests confirm parties follow the same structure.
- CI pipelines detect incompatible schema changes.

Sharing a schema reduces structural mismatch between producer and consumer. Still, client validation only improves experience; the server must still validate because clients can be outdated, modified, or untrusted.

## 2. Business Rules Answer Whether Data Is Valid in This Domain

Business rules arise from policies, workflows, and concepts of the application domain. They often depend on multiple values, current state, timing, the actor, or external data.

For the order-creation request above, business rules might include:

- The customer must be active and not blocked.
- Each product must exist and currently be allowed for sale.
- Order quantity must not exceed the product's purchase limit.
- The warehouse must have sufficient stock, or the order must be accepted under backorder policy.
- The selling price must be the price applicable at order confirmation time.
- The shipping address must be within the service area.
- Total amount and shipping fee must be calculated according to current policy.
- The customer must not exceed their credit limit.

A request can pass schema completely yet violate any of these rules.

### 2.1. Example of Data That Passes Schema but Violates Business Rules

```json
{
  "customerId": "C1024",
  "currency": "VND",
  "items": [
    { "productId": "P10", "quantity": 500 }
  ],
  "shippingAddress": {
    "city": "Da Nang",
    "postalCode": "550000"
  }
}
```

Suppose `quantity` is a positive integer and the schema sets no upper bound. This request can pass the schema. However, if product P10 only has 8 units left and backordering is not allowed, the request to buy 500 units must be rejected.

This is a business rule because validity depends on product, inventory, and sales policy at processing time.

### 2.2. Business Rules Often Depend on Context

A value may be valid in one situation but invalid in another:

- An account is allowed to withdraw money when its status is `ACTIVE`, but not when it is `FROZEN`.
- A user can edit their own profile, but cannot edit someone else's profile without administrative rights.
- A discount code is valid for customer group A, but does not apply to group B.
- An appointment slot is valid if the doctor has availability, but invalid if someone else just booked the same time slot.

These conditions are not merely properties of a single payload. They require domain data, user identity, system state, or concurrency checks.

## 3. The Boundary Between Schema and Business Rules Is Not Absolute

You should not assume that schemas only check types while every complex condition must be written in code. A schema can express many structural conditions and certain logical conditions.

For example, if `paymentMethod` is `CARD`, the request must include `cardToken`; if it is `CASH`, `cardToken` must not appear. JSON Schema can use `if`/`then`/`else`, `oneOf`, or appropriate keywords to describe these choices.

```json
{
  "type": "object",
  "properties": {
    "paymentMethod": {
      "enum": ["CARD", "CASH"]
    },
    "cardToken": {
      "type": "string",
      "minLength": 1
    }
  },
  "required": ["paymentMethod"],
  "if": {
    "properties": {
      "paymentMethod": { "const": "CARD" }
    },
    "required": ["paymentMethod"]
  },
  "then": {
    "required": ["cardToken"]
  },
  "else": {
    "not": {
      "required": ["cardToken"]
    }
  }
}
```

This is a rule about conditional payload structure, and the schema can describe it directly. However, the schema cannot itself verify whether the card token is valid with the payment provider.

### 3.1. Which Conditions Should Be Placed in a Schema?

Put a condition into the schema when it:

- Is a stable part of the data contract.
- Can be determined from the input data alone.
- Has the same meaning for every consumer of the contract.
- Can be expressed clearly in the schema's grammar and is supported by validators.

Examples: required fields, enums, quantity bounds, string formats, or requiring a field conditioned on another choice.

### 3.2. Which Conditions Should Be Placed in a Business Validator?

Put a condition into the business layer when it:

- Depends on stored data or external services.
- Depends on the user, role, permissions, or current state.
- Changes according to policy, time, or market.
- Requires domain operations or queries to determine.
- Needs to produce an error tied to a business action or workflow.

Examples: whether a customer has remaining credit limit, whether a product can be sold in the shipping region, or whether a user has permission to approve this transaction.

### 3.3. Some Cross-Field Conditions Sit in the Overlap

Conditions like `startDate <= endDate`, `minValue <= maxValue`, or percentages summing to 100% can be structural rules of a specific contract or business rules. Deciding where to place them depends on whether the condition belongs to a shared contract or only has meaning within a single domain.

Some schema languages support cross-field conditions at the structural level. However, standard JSON Schema has no general arithmetic keyword to directly compare the values of two arbitrary properties or sum elements in custom ways. Custom keywords, format validators, or business validators may be needed.

## 4. Example of the Same Request Passing Through Two Checking Layers

Suppose a money transfer request:

```json
{
  "sourceAccount": "A100",
  "destinationAccount": "A200",
  "amount": 250000,
  "currency": "VND",
  "reference": "INV-2026-001"
}
```

The schema can check:

- `sourceAccount` and `destinationAccount` are non-empty strings.
- `amount` is a positive number.
- `currency` belongs to the supported code set.
- `reference` has valid length and pattern.
- Required fields are present.

The business validator continues checking:

- Both accounts exist and are active.
- The source account belongs to the sender's authority.
- The two accounts are not identical if policy prohibits self-transfers.
- Available balance covers the amount and fees.
- The transaction does not exceed the daily limit.
- The transaction type is allowed between the two accounts.
- The transfer command is not a duplicate request already processed.

A request is accepted only when it passes both layers and other necessary checks. Do not put balances or access permissions into the schema as if they were static payload data.

## 5. Validation Layers in a System

A workflow can divide validation into stages so each layer is responsible for one class of errors.

```text
Payload / Configuration
          |
          v
     Parse / Decode
          |
          v
    Schema Validation
          |
          v
   Domain Validation
          |
          v
 Authorization / Policy
          |
          v
 State / Concurrency Checks
          |
          v
   Execute / Persist
```

Systems may order or combine some layers differently. For example, identity authentication may occur before reading the body; policy checks may use both schema and domain state. The diagram illustrates separation of responsibilities, not a mandatory sequence for every application.

### 5.1. Parse and Decode

Reading text or bytes into data structures. Common errors: malformed JSON, invalid encoding, unreadable YAML structure, or data types that cannot be decoded into the model.

### 5.2. Schema Validation

Checking structure, fields, types, bounds, and contract conditions expressible in schema. Common errors: missing field, wrong type, invalid enum, or disallowed field.

### 5.3. Domain Validation

Checking invariants and business rules. Common errors: quantity exceeding purchase limit, end date before start date, invalid state transition, or unsupported product combination.

### 5.4. Authorization and Policy

Checking whether the subject has permission to perform the action on the resource and in the current context. A valid payload does not mean the sender is allowed to execute the request.

### 5.5. State and Concurrency Checks

Checking conditions that may change between validation time and write time, such as inventory or balance. If two requests read the same balance and both transfer funds, application-level checks alone may not prevent a race condition. Transactions, locks, optimistic concurrency, or appropriate atomic mechanisms are needed.

## 6. Where Should Business Rules Be Placed?

A rule should be placed in the layer that has sufficient information and can enforce it across all execution paths.

| Location | Suitable Role | Limitations to Remember |
| --- | --- | --- |
| Schema/API contract | Structure and stable conditions of exchanged data | Does not know full domain state or user permissions. |
| DTO/form validation | Input checking and data conversion | Should not hold the entire business workflow or arbitrarily access the database. |
| Domain model/service | Domain invariants and behavior | Must be invoked from every execution path that can mutate the domain. |
| Database constraint | Protecting data integrity at the storage layer | Does not replace rules needing friendly responses or external service checks. |
| Policy engine | Rules depending on organization, role, or environment | Needs version management, data sources, and policy decisions. |
| Client-side validation | Fast feedback and improved user experience | Not a security boundary; server must still validate. |

### 6.1. Do Not Place Rules Only in the UI

A form may disable the Submit button when the quantity exceeds currently displayed stock. However, stock data may change before the request reaches the server. The server must recheck within a transaction or consistency-guaranteeing mechanism.

Client validation helps users fix mistakes early; server/domain validation protects system correctness.

### 6.2. Database Constraints Are the Last Line of Defense for Storage Invariants

Constraints such as `NOT NULL`, `UNIQUE`, `CHECK`, and foreign keys help protect data against multiple write paths. For example, `UNIQUE(email)` prevents two transactions from saving the same email if the database enforces that constraint.

However, database constraints are not the right place for every rule. A rule that must call an external service, check user permissions, or provide business explanations usually belongs in the application/domain layer. Application checks may need to be combined with database constraints to avoid race conditions.

## 7. Do Not Turn Schemas into the Home for All Business Logic

As schemas grow, authors may try to put every rule into one schema file. This carries several risks:

- Schemas become hard to read and hard to reuse.
- Rules depending on databases or services get mocked with fake data.
- A business policy change forces a new schema version even when request structure did not change.
- Different validators may support different custom keywords or formats, leading to inconsistent results.
- Error messages may report structural errors without expressing the business reason.

A schema should describe what consumers need to know to produce well-shaped data. Domain rules should be placed in layers that understand the domain and required state.

## 8. Do Not Let Business Rules Scatter Uncontrolled

The opposite risk is putting the same rule in too many places: frontend, controller, service, batch job, and database trigger. Over time, these versions can diverge.

For example, the maximum purchase quantity is written as 10 on the frontend but 20 on the backend. A user can enter 15, the UI allows it, and the server rejects it; or a batch path skips the limit entirely.

There should be an authoritative source defining business rules, with clarity on whether other layers are early checks or final enforcement. Schemas, code generation, or shared validators can be reused where appropriate, but never let the client become the trusted source of decisions.

## 9. Error Messages: Schema Errors and Business Errors Must Differ

Error messages should help users understand what is wrong and what they can do next.

Example schema error:

```json
{
  "code": "SCHEMA_VALIDATION_FAILED",
  "field": "items[0].quantity",
  "message": "quantity must be an integer greater than or equal to 1"
}
```

Example business error:

```json
{
  "code": "INSUFFICIENT_STOCK",
  "field": "items[0].quantity",
  "message": "The requested quantity is not available for this product"
}
```

Both errors may point to `quantity`, yet their nature is different:

- `"two"` is a data-type error; the schema can catch it before entering business logic.
- `500` is a structurally valid integer that exceeds current stock; only the domain service has enough information to conclude this.

Stable error codes help clients handle errors by category; messages can be localized. Avoid returning internal data, sensitive balances, security information, or details that could assist account enumeration.

## 10. Test Schemas and Business Rules Differently

The two layers need different testing strategies because their sources of truth and stability differ.

### 10.1. Testing Schemas

Prepare payloads:

- Minimal valid: only required fields present.
- Full valid: optional fields included.
- Missing required fields.
- Wrong data types.
- Values below/above bounds.
- Unsupported enum values.
- Unexpected fields or malformed nested structures.
- Conditional `if`/`then`/`else` branches.

Schema tests should be stable and able to run standalone without a database or external services.

### 10.2. Testing Business Rules

Test the domain service under different states and contexts:

- Products with sufficient stock and insufficient stock.
- Active accounts and locked accounts.
- Users with and without permissions.
- Transactions within and beyond limits.
- Current states allowing and disallowing state transitions.
- Two competing requests updating the same resource.

Use test doubles for external services in unit tests; use integration tests for transactions, database constraints, and critical concurrency conditions.

### 10.3. Contract Tests and Cross-Layer Testing

Contract tests confirm producer and consumer understand the same schema. Integration tests confirm data that passes schema yet violates business rules is properly rejected. Cross-layer tests should also confirm that errors occur before irreversible side effects when system requirements demand it.

## 11. Schema Changes and Business Rule Changes

The two kinds of changes may have different lifecycles.

### 11.1. Schema Changes

Examples:

- Adding an optional field.
- Renaming a field.
- Changing a string type to an integer.
- Narrowing an enum.
- Adding a required field.

These changes can affect compatibility between producer and consumer. API versioning, migrations, backward compatibility with old data, and rollout strategies must be considered.

### 11.2. Business Rule Changes

Examples:

- Increasing purchase limit from 10 to 20.
- Changing refund policy.
- Changing delivery zones.
- Adjusting credit limits by customer tier.

The payload may keep the exact same schema, while the validity of an action changes under the new policy. Business rules often require versioning, effective dates, auditing, or configuration per organization/location.

### 11.3. Do Not Use Schema Versions to Mask Semantic Changes

If a field keeps the same type while its meaning changes, consumers may still parse it yet process it wrongly. Semantic changes must be announced as contract changes even if the JSON structure does not change. Conversely, an internal policy can change without changing the schema if the data contract remains unchanged.

## 12. Java Example: DTO Validation and Domain Validation

In Java, Bean Validation is commonly used to check input data via annotations. Domain rules can be checked in services or domain objects.

DTO:

```java
public record CreateOrderRequest(
    @NotBlank String customerId,
    @NotEmpty List<@Valid OrderItemRequest> items,
    @NotBlank String currency
) {}

public record OrderItemRequest(
    @NotBlank String productId,
    @Positive int quantity
) {}
```

Annotations like `@NotBlank`, `@NotEmpty`, `@Valid`, and `@Positive` check input shape/values. Then the service checks business rules:

```java
public Order createOrder(CreateOrderRequest request, User actor) {
    Customer customer = customerRepository.findById(request.customerId())
        .orElseThrow(CustomerNotFoundException::new);

    authorization.requireCanOrder(actor, customer);

    List<ResolvedOrderItem> items = request.items().stream()
        .map(item -> inventory.resolveAndCheck(item.productId(), item.quantity()))
        .toList();

    return orderRepository.save(
        orderFactory.create(customer, items, request.currency())
    );
}
```

This example only illustrates responsibility boundaries. In a real application, you must handle transactions, atomic inventory checks, calculating prices from trusted sources, and ensuring authorization checks are not bypassed along other call paths.

## 13. Decision Process for Where to Place a Rule

For each condition, ask yourself:

1. Does this condition describe the shape/type of data or the meaning of an action in the domain?
2. Can it be determined solely from the payload, or does it need state, user context, or external data?
3. Is the condition a stable part of a shared contract between producer and consumer?
4. Can the schema language express the condition in a standard, portable, and readable way?
5. If checked on the client, server, or database, which layer can enforce it reliably?
6. Can the condition change over time or by policy?
7. When violated, what error type and message are needed for the user to act?
8. Are unit tests, contract tests, or integration tests needed to protect the rule?

A practical classification:

| Example Condition | Typically Appropriate Location |
| --- | --- |
| `quantity` must be a positive integer | Schema/DTO validation |
| `currency` accepts only API-supported codes | Schema if it is a stable contract; domain if the code set depends on dynamic policy |
| `endDate` is not before `startDate` | Cross-field validator or domain, depending on contract scope |
| Product is in stock | Domain/service and atomic check at write time |
| User has permission to approve | Authorization/policy |
| Email is unique across the whole system | Application check for early feedback and unique constraint in database for guarantee |
| Total policy allocation does not exceed remaining budget | Domain/service, potentially needing transaction or reservation |

## 14. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| Schemas only check data types. | Schemas can describe required fields, bounds, enums, nested structures, and certain logical conditions. |
| Schemas can express every business rule. | Rules depending on state, permissions, databases, or external services need the business/policy layer. |
| A request passing schema is an executable request. | It only satisfies the structural contract; business rules and authorization can still reject it. |
| Business rules should only be checked on the frontend. | Server/domain must protect rules; client validation only assists user experience. |
| Every cross-field rule is a business rule. | Some cross-field relationships belong to the structural contract and can be described by schemas. |
| Database constraints replace domain validation. | The database protects storage integrity; the domain still needs permissions, workflows, and business error messages. |
| Schemas and business rules must be versioned together. | They can have different lifecycles; publish the exact kind of change and compatibility impact. |
| Once data is validated, it cannot become invalid. | State can change after validation; transactions, concurrency control, or rechecks at write time are required. |

## Conclusion

A schema describes the structural contract of data: shape, types, required fields, value domains, and conditions expressible in the schema language. Business rules describe whether data or an action fits the meaning, policies, and state of the domain.

The two scopes can overlap, but you should avoid forcing every rule into a schema or scattering the same rule across unsynchronized layers. Place stable, shared, payload-determinable conditions into the contract; place state- and context-dependent conditions into domain, authorization, or policy layers; use database constraints to protect storage invariants. When responsibilities are clearly divided and each layer is tested, the system gains both an understandable data contract and preserved business correctness.
