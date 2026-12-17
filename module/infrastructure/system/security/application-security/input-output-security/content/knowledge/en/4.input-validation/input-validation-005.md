# Reject Early at the Boundary while Still Validating in the Business Layer

An application should reject malformed data right at the ingestion boundary, before it travels deep into the system. However, boundary checks cannot replace business rules. A request may be valid JSON with the right types, all required fields, and within size limits, yet still request an invalid action: buying beyond available stock, modifying another tenant's account, transitioning an order into an unpermitted state, or spending an exhausted quota.

Within the scope of SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, this lesson explains how to place checks at the appropriate layers. The boundary is responsible for transforming external data into structured inputs, bounding resources, and rejecting protocol or schema errors early. The business layer is responsible for protecting business invariants, permissions, and rules based on authoritative data at execution time. The two layers complement each other to stop malicious inputs from entering deep processing and prevent syntactically valid data from triggering invalid actions.

## 1. Boundary and business layer answer two kinds of questions

The **boundary** is the border where data enters from an external source into a component controlled by the application. Examples include an HTTP controller, API gateway, webhook handler, import file reader, message queue consumer, or partner integration adapter. The boundary must determine whether the data can be safely parsed and whether it matches that interface's input contract.

The **business layer** is the component that enforces business rules and mutates application state. It must determine whether the action is valid in the current context, whether the actor has permission, whether resources are sufficient, and whether invariants hold after the operation.

| Layer | Primary question | Example checks |
|---|---|---|
| Boundary / adapter | Is the data parseable and compliant with the communication contract? | Valid JSON, required fields, types, formats, lengths, body limits, content type. |
| Application service | Is the actor allowed to invoke this use case and is the target scope valid? | Identity from verified session, permission on the order, current tenant, permission to perform the action. |
| Domain / business layer | Does the action preserve business rules and invariants? | Positive quantity, valid state transition, sufficient quota, active validity period. |
| Persistence / transaction | Is the change applied consistently under concurrency? | Unique constraints, optimistic locking, conditional updates, transactions. |

Actual boundaries may be organized differently depending on architecture. What matters is that each rule is enforced where sufficient information and control exist to uphold it. Neither place all security logic in controllers nor wait until the database layer to detect a malformed request.

## 2. Why reject early?

Rejecting early reduces the amount of invalid data reaching downstream components. This brings several direct benefits:

- **Smaller processing surface:** parsers, libraries, and business services do not have to keep handling malformed or oversized payloads.
- **Lower risk of inconsistent interpretation:** a format is parsed and normalized explicitly at the point of entry, rather than each layer interpreting it in its own way.
- **Lower cost and fewer side effects:** invalid requests stop before expensive queries, background job creation, notifications, or writes.
- **Clearer contracts:** clients and partners know which fields are accepted, which types are valid, and which limits apply.
- **Better observability:** schema errors, oversized payloads, and malformed requests can be tracked without passing through the entire business flow.

However, "reject early" does not mean assuming every input past the boundary is safe. The boundary only knows the interface contract at receipt time. It usually does not know the latest account status, object-level permissions, inventory, balances, pricing policies, or state-transition conditions. Those rules must be checked in the business layer, close to where the action is decided.

## 3. Layered control flow

A secure processing flow can be illustrated as follows:

~~~mermaid
flowchart TD
    A["External source"] --> B["Boundary: limits and parsing"]
    B --> C{"Valid protocol and schema?"}
    C -- "No" --> R["Reject request"]
    C -- "Yes" --> D["Canonicalize per contract"]
    D --> E["Application service: verify actor and permissions"]
    E --> F{"Permitted to execute?"}
    F -- "No" --> R
    F -- "Yes" --> G["Business layer: verify invariants"]
    G --> H{"Business rules satisfied?"}
    H -- "No" --> R
    H -- "Yes" --> I["Transaction / conditional update"]
    I --> J["Result and safe output"]
~~~

These steps are not always separate services. In a small application, a controller may call an application service directly; in a multi-service system, gateways and message consumers may introduce additional boundaries. Regardless of structure, every entry point capable of triggering a use case must be protected.

## 4. What should be checked at the boundary

The boundary should handle checks tied to protocol, structure, and input bounds. These are checks that can run before reading business state.

### 4.1. Protocol and format checks

- Accept only HTTP methods, content types, and payload formats supported by the endpoint.
- Parse JSON, XML, multipart, or file formats with appropriate parsers; reject syntactically invalid data.
- Verify published encoding and decoding rules; reject malformed or unsupported representations.
- Do not guess the format when headers and content conflict.
- For webhooks, verify signatures per the provider's workflow on the exact raw payload before trusting its contents; only then parse and validate the schema.

### 4.2. Schema and data type checks

Define separate schemas for each operation. An order creation endpoint may accept only `productId` and `quantity`; an address update endpoint may accept a different set of fields. Never reuse a raw database model as a request schema, because models typically include internal fields clients are not permitted to modify.

Check:

- Required, optional, nullable, and disallowed fields.
- Exact data types, identifier formats, enums, and nested structures.
- String lengths, array element counts, field counts, and object depth.
- Safe integers, decimal precision, finite numbers, and arithmetic bounds.
- Local relationships checkable without loading business state, such as `startDate` not after `endDate` when both are sent in the same request.

For typed data, do not automatically coerce every input to the desired type without an explicit policy. For example, the string `"12"` may differ from the number `12`; an empty string should not automatically become `0`; `null` does not mean a missing field. This distinction is especially critical in partial-update APIs.

### 4.3. Resource limits before deep processing

Enforce limits on request size, individual field sizes, element counts, JSON depth, import row counts, file counts, file sizes, parse time, and request rate. Enforce limits at both proxy/gateway and application where appropriate, because each layer may observe a different representation of the request. Never decompress or parse a large file completely into memory before applying appropriate limits.

Limits must reflect the actual needs of the use case. Reject payloads exceeding thresholds with appropriate responses and log necessary events; avoid returning stack traces, internal paths, or parser details to clients.

### 4.4. Canonicalization before evaluation

If the same value has multiple representations, the boundary must apply the normalization rules designed for the contract. Examples: normalizing Unicode per identifier policies, parsing dates/times with explicit time zones, canonicalizing URLs or paths before comparison, and standardizing monetary units.

Do not normalize arbitrarily to "make input clean." Stripping characters, changing case, or decoding multiple times can alter meaning. Most importantly, the validation layer and the consumption layer must observe the same canonical value. Never let a gateway check one form while a downstream service decodes or reinterprets it into another.

## 5. What must be checked in the business layer

The business layer validates conditions depending on the actor, target object, state, and authoritative policies. These conditions can change over time or vary across customers.

### 5.1. Permissions and object scope

Identity must come from a verified session or token, not from `userId`, `tenantId`, `role`, or `isAdmin` fields in the request body. The application service checks whether the actor has permission to perform the action on the specific object within the tenant scope. Requiring login or using hard-to-guess IDs does not replace object-level authorization.

For example, `orderId` may be a validly formatted identifier, yet the actor does not own that order. The boundary can confirm it is a valid UUID; the business layer must still load the order within the allowed scope and check read, edit, or cancel permissions.

### 5.2. Business invariants and state

Rules such as non-negative balances, quantities not exceeding stock, unexhausted quotas, orders only cancellable before shipment, or accounts needing to be active are business invariants. They must be checked in the business layer because they depend on authoritative data and current state.

State must not be set directly to arbitrary client-supplied values. Instead, the client requests an action such as `cancelOrder`; the business layer evaluates current state, actor permissions, and transition conditions. This keeps workflows auditable and prevents bypassing approval steps.

### 5.3. Values must be computed or read from authoritative sources

Do not trust client-submitted outcomes such as prices, totals, taxes, fees, balances, reward points, or privileges. The boundary can verify that a `quantity` field is an integer within an allowed range, while the business layer reads prices from the catalog, recomputes totals, and checks stock or quotas in the current context.

### 5.4. Data-dependent and time-dependent conditions

Checks such as "object still exists," "coupon is still valid," "quantity is still sufficient," or "state has not changed" can become stale between check time and write time. The business layer must run checks close to the update operation and coordinate with transactions, locks, optimistic concurrency, or conditional updates to protect invariants against concurrent requests.

## 6. Example: boundary checks the contract, business layer protects rules

Suppose an API receives a request to create an order. The request contains only a product ID and quantity. The TypeScript example below uses illustrative function names; parser and repository details depend on the application framework.

~~~ts
type CreateOrderCommand = {
  productId: string;
  quantity: number;
};

// Boundary: parse, allowlist fields, and enforce local bounds.
function parseCreateOrderRequest(raw: unknown): CreateOrderCommand {
  const value = schema.parse(raw); // schema rejects out-of-contract fields

  if (!Number.isSafeInteger(value.quantity) || value.quantity < 1 || value.quantity > 20) {
    throw new RequestValidationError("Invalid quantity");
  }

  return {
    productId: value.productId,
    quantity: value.quantity
  };
}

// Application/business layer: check actor, state, and authoritative data.
async function createOrder(actor: VerifiedActor, command: CreateOrderCommand) {
  return database.transaction(async (tx) => {
    const product = await catalog.findPurchasable(tx, command.productId);
    if (!product) throw new BusinessRuleError("Product is unavailable");

    await authorization.requireCanPurchase(actor, product);

    const reservation = await inventory.reserveIfAvailable(
      tx,
      product.id,
      command.quantity
    );
    if (!reservation) throw new BusinessRuleError("Insufficient inventory");

    const total = calculateTotalMinorUnits(
      product.currentPriceMinorUnits,
      command.quantity
    );

    return tx.orders.insert({
      customerId: actor.userId,
      productId: product.id,
      quantity: command.quantity,
      unitPriceMinorUnits: product.currentPriceMinorUnits,
      totalMinorUnits: total,
      status: "pending"
    });
  });
}
~~~

The boundary rejects schema violations, wrong quantity types, or out-of-range values before invoking the use case. The business layer continues by verifying the product is still for sale, the actor is allowed to purchase, inventory is sufficient, and pricing comes from the catalog. `reserveIfAvailable` must protect stock reservation against concurrency, such as through conditional updates or an appropriate transaction mechanism. `VerifiedActor` must be built from a verified identity. `schema`, `authorization`, `catalog`, and `inventory` illustrate the design contract.

If a client also sends `unitPrice`, `total`, `customerId`, or `status`, the boundary schema rejects those fields or the adapter does not map them into the command. Even if something slipped through, the business layer still relies exclusively on the verified actor, catalog, and authoritative inventory state to create the order.

## 7. Why validating in only one place is insufficient

### 7.1. Checking only at the boundary is not enough

A request can pass the schema yet remain invalid under business rules. For example, `quantity = 3` is a positive integer matching the schema, but inventory only has two items left. `orderId` is properly formatted, but the actor lacks permission on the order. `status` belongs to a valid enum, but transitioning from the current state to that state is prohibited.

Moreover, business logic may be invoked from multiple entry points: HTTP controllers, background jobs, message consumers, admin CLIs, import jobs, or other services. If rules live only in the HTTP boundary, other invocation paths can bypass them. The business layer must independently protect the invariants and permissions under its responsibility.

### 7.2. Checking only in the business layer is also not enough

Waiting until the business layer to discover malformed JSON, oversized files, or deeply nested structures exposes parsers, memory, and CPU to impact first. Out-of-contract payloads can also trigger complex processing branches unnecessarily. Therefore, protocol, schema, and resource limit checks must run early, right at the appropriate boundary.

### 7.3. Avoid unowned duplicate checks

Defense in depth does not mean copying every validation snippet into controllers, services, domains, and repositories. Duplicating the same rule across multiple places leads to policy drift: one endpoint allows a value that another rejects, or one layer updates a limit while another stays outdated.

Assign clear ownership to each rule type:

| Rule type | Primary owner | Where supplemental checks may sit |
|---|---|---|
| Content type, syntax, request schema | Interface boundary | Gateways can enforce global limits; consumers maintain their own schemas. |
| Size and rate limits | Gateway and application boundary | Storage layers or parsers may have format-specific limits. |
| Use-case and object permissions | Application service / authorization policy | Gateways may block coarse access, while services still enforce business permissions. |
| Domain invariants | Domain model / business service | Database constraints guard invariants against races and coding bugs. |
| Integrity and uniqueness | Database and business transaction | Application layer checks early to produce user-friendly error messages. |

Shared schemas or validator functions can prevent contract drift, but the domain should not depend on HTTP request models. The domain should represent business concepts and invariants, while adapters convert external protocols into appropriate commands or value objects.

## 8. Scenarios easily overlooked

### 8.1. Multiple boundaries in the same system

An API may receive a request, emit a message, and have a consumer process it later. The HTTP boundary must check schema and request limits. The message consumer is a new boundary: messages may come from a buggy producer, be modified, be replayed, or outlive the original schema version. The consumer must authenticate the source per the system model, verify schema/version, bound size, and handle idempotency. The business layer still checks permissions and invariants appropriate to the actor or event source.

### 8.2. File imports and batch processing

The file upload boundary must cap size, supported file types, row counts, and parser behavior. Each row must undergo schema validation with specific error reporting. However, a row with a well-formed `accountId` may still fall outside the scope the importer is allowed to manage; a row with a valid decimal balance may still violate update policies. The business layer must verify permissions, rules, and consistency for each record or batch. For large operations, use staging and approval before committing.

### 8.3. Webhooks and retries

A webhook handler must verify signatures per protocol, parse payloads, and validate schemas. The business layer must check whether the event applies to current state, matches the right object, and has not already been processed. Use event IDs or idempotency keys with atomic persistence so retries do not duplicate effects. A valid signature proves the sender holds the configured key; it does not prove every business value in the event fits the current system state.

### 8.4. Data from databases or caches

Stored data may have been created by an older application version, imports, another process, or a past bug. You do not need to re-parse every field on every read, but critical invariants must be protected on creation and update, paired with a strategy to detect stale or malformed records. When reading from external systems or potentially out-of-sync caches, verify version, origin, and state before making sensitive decisions.

### 8.5. Partial updates and missing fields

For `PATCH`, clearly distinguish an omitted field (no change requested), a `null` field (possibly requesting deletion or clearing), and an explicit value. The boundary parses these semantics accurately; the business layer determines whether deletion or modification is permitted and whether it breaks any invariant. Never use a full request object to overwrite an entire model, as doing so can accidentally reset unsent fields.

## 9. Error responses and event logging

Boundary errors are typically protocol or schema errors, such as unparseable payloads, missing required fields, or exceeded limits. Business errors are typically actions disallowed in the current context, such as insufficient stock, unauthorized access, or unsupported states. Clear classification helps clients react properly and helps operations identify failures.

Responses must be consistent and exclude stack traces, SQL statements, internal paths, other users' data, or details aiding enumeration of sensitive resources. Return stable error codes and brief user-facing messages; record investigative details in controlled logs.

Do not log entire unbounded payloads. Log error type, endpoint/use case, correlation ID, verified actor if available, relevant field size or identifier, and processing outcome. Mask tokens, passwords, personal data, and secrets. Input data may contain CR/LF or log-forging content, so use a structured logger and encode for the log format. Rate-limit error logging so a stream of invalid requests cannot exhaust log storage.

## 10. Layered testing

Testing must confirm invalid data is blocked at the appropriate layer and invariants still hold when use cases are invoked via alternate entry points.

| Layer | Test cases | Expected outcome |
|---|---|---|
| Gateway / boundary | Oversized body, wrong content type, malformed JSON, overly deep structure. | Rejected before invoking the business use case; resources are bounded. |
| Schema | Missing fields, wrong types, unknown enums, out-of-contract fields, oversized strings. | Consistent validation errors; no side effects. |
| Canonicalization | Unicode, URLs, dates/times, or units with multiple representations. | Layers apply the same rules; never validate one form and use another. |
| Authorization | Valid actor accessing another object or tenant. | Rejected by the business layer; no unauthorized data leaked or altered. |
| Domain invariants | Schema-valid quantity exceeding inventory; forbidden state transition. | Use case rejects and preserves invariants. |
| Concurrency | Two concurrent requests claiming the last unit of a resource. | Inventory, balance, or quota never exceeded. |
| Alternate entry points | Same command arriving via HTTP, queue, import, or background job. | Business invariants enforced consistently across every entry path. |
| Side effects | Request fails after one check or prior to commit. | No partial order, emitted message, payment, or unintended notification. |
| Error/logging | Input containing secrets, CR/LF, or very long data. | Response leaks no internals; logs are structured, masked, and bounded. |

Include unit tests for schemas and domain rules, integration tests for transactions and authorization, and API tests for boundary contracts. In particular, failure tests must verify database state and side effects rather than checking HTTP status alone. An endpoint returning `400` or `403` can still have persisted partial data if logic is not wrapped in a transaction or errors are mishandled.

## 11. Design and review checklist

1. Are all boundaries identified: HTTP, webhooks, file imports, queues, adapters, and admin tools?
2. Does each boundary enforce appropriate limits on size, time, element counts, and formats?
3. Does each use case have its own request schema allowing only client-editable fields?
4. Do parsing, canonicalization, and validation share the same interpretation across layers?
5. Does actor identity come from verified sources, and is authorization checked per object?
6. Does the business layer independently protect invariants, state, quotas, and calculations?
7. Are conditions depending on mutable data checked close to writes and protected against concurrency?
8. Do messages, webhooks, and imports re-validate at their own boundaries, supporting idempotency and schema versions?
9. Does each rule have a clear single owner, avoiding duplicate logic prone to drift across layers?
10. Are errors classified and returned safely; are logs bounded, structured, and masked for sensitive data?
11. Do tests prove invalid requests produce no unintended mutations or side effects across every entry path?

Good design rejects early everything the boundary can determine with certainty, then lets the business layer decide whether the action is valid for the actor, target object, and current state. Each layer owns the rules it has sufficient information to enforce; as a result, malformed data is stopped before wasting resources, and business invariants stay protected regardless of which boundary triggers the use case.
