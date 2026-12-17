# Malicious Input Used as Business Data

An application can be free of syntax errors or injection flaws and still be exploited if it assumes that client-supplied data accurately reflects the user's intent or permissions. An attacker can modify price, quantity, owner ID, order status, role, expiration time, or any field the application uses to make business decisions. When the system accepts that value as valid data and performs an action, the vulnerability lies in how the application trusts and uses the data.

Within the scope of `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, this lesson places input control into the application's threat model. The content in the **Threat Modeling** chapter focuses on the questions: which business decisions can untrusted data affect, who is permitted to make those decisions, and what must the system verify on the server side? The goal is to prevent fraud, privilege escalation, data corruption, workflow manipulation, and information leakage caused by input being interpreted as trusted business data.

## 1. Why Is Business Data an Attack Surface?

Malicious input does not necessarily contain executable code. A few simple examples:

- A buyer modifies `unitPrice` in a request to place an order at a lower price than the catalog price.
- A user changes `accountId` or `ownerId` to access another person's resources.
- A client sends `role: "admin"`, `approved: true`, or `status: "paid"` even though the UI does not expose those fields.
- A user alters quantity, discount rate, limit, timestamp, or currency unit to skew calculation results.
- A bulk import CSV file contains tampered customer IDs, balances, or statuses.
- An old webhook is replayed to duplicate a transaction or trigger state transitions multiple times.

In these cases, the input string may be valid JSON syntax, the correct string or number type, and may even pass UI validation. The issue is that the value must not be allowed to drive business logic the way the application is using it.

**Trust boundaries must be defined by the source and control over the data.** Requests from browsers, mobile apps, partners, imported files, message queues, and webhooks can all contain untrusted data. Data already stored in a database may also originate from these sources, have been imported from legacy systems, or have been modified by another flow. The fact that a value already exists in the system does not automatically prove that it is accurate or that the requester is authorized to use it.

## 2. Modeling Data Flows and Business Decisions

When threat modeling, do not merely mark a request as an entry point. Trace each data field to the point where it influences a decision, calculation, or high-value action. A typical flow:

```mermaid
flowchart TD
    A["User / partner / imported file"] --> B["Ingestion boundary"]
    B --> C["Parsing and canonicalization"]
    C --> D["Structural and domain validation"]
    D --> E["Identity authentication and object-level authorization"]
    E --> F["Business rules and state checks"]
    F --> G["Calculation using authoritative data"]
    G --> H["Controlled write of changes"]
    H --> I["Events, APIs, reports, and logs"]
    I --> J["Per-sink output controls"]
```

At each step, answer three questions:

1. **Who controls the value?** The current user, an external service, an administrator, a background job, or the system itself?
2. **Where does the authoritative value come from?** The client should only send intent or necessary user-supplied data; prices, permissions, payment status, and critical outcomes should generally be retrieved or computed on the server side.
3. **What can the value cause?** Changing monetary amounts, ownership, workflow state, approval decisions, reporting data, notifications, or actions on other systems?

An input field becomes critical when it can affect assets, access rights, money, record integrity, availability, or audit evidence. Those are the points to prioritize in data flow diagrams and threat lists.

## 3. Identifying Assets, Actors, and Ingestion Surfaces

### 3.1. Assets and Decisions to Protect

Assets are not just database records. List the decisions and outcomes the application must protect:

| Asset or decision | Examples of influencing data | Consequences if manipulated |
|---|---|---|
| Money and transaction value | Price, quantity, fees, taxes, coupons, balance | Financial loss, incorrect payments, fraud. |
| Identity and permissions | User ID, tenant ID, role, owner ID, selected permissions | Cross-account access, privilege escalation, data exposure. |
| Workflow state | `pending`, `approved`, `paid`, `shipped`, `closed` | Bypassing approval steps, recording fake transactions, out-of-order processing. |
| Limits and resources | Quantity, quota, storage capacity, retry count | Limit bypass, resource exhaustion, denial of service. |
| Records and reports | Catalogs, scores, balances, history, imported data | Skewed reports, wrong decisions, data poisoning. |
| Evidence and traceability | Actor, timestamp, event source, transaction ID | Difficult investigations, untrustworthy audit trails. |

### 3.2. Actors and Their Capabilities

Describe actors by their realistic capabilities rather than merely labeling them "malicious users." For example, an authenticated user can modify their own requests, call APIs directly, replay requests, swap identifiers, change the sequence of operations, or upload files. A partner can send webhooks, retry on timeouts, or send malformed data. An internal employee may hold legitimate privileges but make data entry errors or abuse granted permissions.

Also define assumptions about authentication, devices, networks, tenants, service account permissions, and background job permissions. A useful threat model must consider legitimate users operating outside their intended business scope, not only unauthenticated requests.

### 3.3. Finding All Entry Points

Do not inspect only UI forms. Inventory all channels capable of introducing data:

- API body, query string, path parameters, and headers.
- Hidden fields, read-only fields, parameters sent by mobile apps, and directly crafted requests.
- Cookies, tokens, claims, or metadata used to infer identity and permissions.
- CSV, Excel, XML, JSON files, images, documents, and bulk import data.
- Webhooks, callbacks, message queues, sync jobs, and partner integrations.
- Data copied from legacy systems, caches, configurations, or administrative tools.

For each entry point, document who can submit data, where authentication occurs, which schema applies, what size/rate limits are enforced, and which components consume the data downstream.

## 4. Threat Types When Input Becomes Business Data

| Threat type | How data is abused | Impact examples |
|---|---|---|
| Parameter tampering | Modifying client-sent values to alter outcomes. | Price, shipping fee, or quantity is altered. |
| Mass assignment | A binder maps fields the client is not allowed to modify directly into an internal object. | Request adds `isAdmin`, `creditLimit`, or `approvedBy`. |
| IDOR / BOLA | Changing an object ID when the server fails to verify authorization on that object. | Reading or modifying an order belonging to another account. |
| Type confusion | A value has a type or representation different from what the application assumes. | Empty string, negative number, oversized number, or boolean alters logic branches. |
| State transition abuse | Submitting a target state not allowed by the workflow. | An order jumps directly from `pending` to `paid`. |
| Replay and duplicate | Resending an already processed event or request. | A transaction, reward points, or task is executed multiple times. |
| Race condition | Multiple concurrent requests pass checks based on the same stale state. | Exceeding balance or remaining inventory. |
| Import/data poisoning | Files or integrations introduce corrupted or misleading data into the system. | Reports, catalogs, or records are modified in bulk. |
| Resource exhaustion | Syntactically valid input that exceeds resource limits. | Oversized files, overly long lists, or expensive computations. |
| Audit manipulation | Client-asserted actor, timestamp, or reason values are trusted. | Change history does not reflect the actual actor. |

These types can combine. For example, mass assignment may change a record's owner; IDOR may allow modifying that record; and logs may record a client-supplied actor, misleading the investigation as well.

## 5. Controlling Input by Business Semantics

### 5.1. Consistent Parsing and Canonicalization

Before evaluating data, the application must clearly understand its representation. Choose a parser matching the format, and define encoding, units, time zones, and numeric representations. If multiple representations exist for the same value, canonicalize according to a defined policy before performing validation.

Examples that must be explicitly specified:

- Whether monetary amounts use the smallest currency unit (e.g., dong or cents) or a fixed-scale decimal type; do not use binary floating-point numbers for financial calculations requiring precision.
- Whether timestamps are sent in UTC with an explicit offset or as dates in a business time zone.
- Whether identifiers are case-sensitive, which Unicode normalization form is allowed, and whether leading/trailing whitespace is accepted.
- Whether a numeric field accepts JSON numbers or numeric strings; whether `NaN`, infinity, scientific notation, or disallowed decimal places are rejected.

Canonicalization does not mean arbitrarily stripping unusual characters or automatically lowercasing every string. Transformations can collapse two distinct identifiers into one, or cause the application and downstream systems to interpret values differently. Normalization rules must remain consistent with the database, libraries, protocols, and business domain. Avoid decoding multiple times or letting one layer validate one form while another layer interprets a different form.

### 5.2. Structural and Domain Validation

Validate the schema before executing business logic:

- Exact data types, required fields, optional fields, and disallowed fields.
- Minimum/maximum length, allowed value sets, formats, and numeric bounds.
- Cross-field relationships, such as end date not preceding start date, quantity being positive, and currency belonging to a supported list.
- Limits on request size, array element count, nesting depth, import row count, and processing time.

Prefer allowlists and explicit data types. Do not only check for "absence of dangerous characters," because a string can contain no special characters and still be an unauthorized business value. Client-side validation improves user convenience; the server must repeat security and business checks because the client can be replaced entirely.

### 5.3. Per-Object and Per-Action Authorization Checks

Authentication tells you who the caller is. Authorization decides whether that caller is allowed to perform the action on a specific object within a specific tenant or scope. Do not infer permissions from the client knowing an ID, sending `ownerId`, selecting a role, or providing a hard-to-guess URL.

The server should obtain the actor from a verified session or token, load the object within the scope the actor is allowed to access, and then verify action permissions. For example, instead of looking up an order solely by `orderId`, the query must constrain by the permitted tenant or owner; for administrative actions, still check specific permissions and record the real actor.

Do not use `userId`, `tenantId`, `role`, or `isAdmin` values in the request body as the source for determining the current identity. If an administrative operation needs to designate a different beneficiary, treat that as a separate business field, authorize that specific action, and record the source of the decision.

### 5.4. State and Transition Rule Validation

State is the outcome of a workflow and is generally not a field the client is permitted to set arbitrarily. Define a state machine with valid transitions and conditions for each transition.

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Submitted
    Submitted --> Approved
    Submitted --> Rejected
    Approved --> Paid
    Paid --> Fulfilled
    Rejected --> [*]
    Fulfilled --> [*]
```

The diagram only illustrates a workflow. In a real application, each edge needs permitted actors, data preconditions, existence checks, and side effects. For example, transitioning from `Approved` to `Paid` must rely on trusted payment confirmation from a provider or internal ledger; the client cannot simply set `status = "Paid"`.

Perform state transitions within a transaction or conditional update operation so the state is checked and updated atomically. If multiple services update state, define the source of truth, versioning, and how late-arriving events are resolved.

### 5.5. Recomputing Authoritative Values Server-Side

The client should send the intended action and the data genuinely chosen by the user. The server retrieves prices, taxes, fees, discounts, limits, permissions, and states from authoritative sources, then recomputes the result. Never trust totals or computed results sent from the UI.

The example below illustrates accepting only allowed fields, deriving the actor from a verified session, and computing the total from the server-side catalog:

```ts
type CreateOrderInput = {
  productId: string;
  quantity: number;
};

async function createOrder(session: VerifiedSession, body: unknown) {
  const input = parseCreateOrderInput(body) as CreateOrderInput;

  if (!Number.isSafeInteger(input.quantity) || input.quantity < 1 || input.quantity > 20) {
    throw new ValidationError("Invalid quantity");
  }

  const product = await catalog.findPurchasable(input.productId);
  if (!product) {
    throw new ValidationError("Product unavailable");
  }

  const unitPrice = product.currentPriceMinorUnits;
  const total = calculateTotal(unitPrice, input.quantity);

  return database.transaction(async (tx) => {
    await inventory.reserve(tx, product.id, input.quantity);
    return tx.orders.insert({
      customerId: session.userId,
      productId: product.id,
      quantity: input.quantity,
      unitPriceMinorUnits: unitPrice,
      totalMinorUnits: total,
      status: "pending"
    });
  });
}
```

`parseCreateOrderInput` must reject out-of-contract fields and validate types and formats. The example assumes `VerifiedSession` is only created after session verification; `catalog.findPurchasable` verifies the product is eligible for purchase; `reserve` performs a controlled inventory update. These functions are part of an illustrative design, not a built-in library. The key point is that `customerId`, price, total amount, and initial status are determined by the server. In systems with coupons, taxes, or per-tenant pricing, those factors must also be validated and computed server-side.

## 6. Scenarios to Include in the Threat Model

### 6.1. Price and Quantity Tampering

**Scenario:** The client sends `productId`, `quantity`, `unitPrice`, and `total`. The user alters the price or total before submitting the request.

**Threat questions:** Does the server use the client-sent price to generate an invoice? Can the price change between viewing the product and placing the order? Is quantity checked against inventory within the same transaction? Can calculations overflow or round inaccurately?

**Controls:** Accept only ID and quantity per contract; fetch the current price from the authoritative catalog; recompute the total on the server using integer minor units or exact decimal arithmetic; validate coupons, taxes, fees, and inventory against business rules; store a snapshot of the price and applied policy to explain the transaction later.

### 6.2. Identifier and Ownership Tampering

**Scenario:** An API accepts `recordId` or `accountId` from the client. A user substitutes another ID and the server queries the object without authorization constraints.

**Threat questions:** Are permissions checked per record or only at the endpoint level? Does the tenant ID come from the verified session or the request? Are there secondary paths such as export, download, bulk update, or background jobs that bypass checks?

**Controls:** Constrain queries to the actor's permitted scope; check permissions per action; apply the same policy across APIs, background jobs, and bulk operations; never treat hard-to-guess IDs as an authorization mechanism. Return errors that do not disclose the existence of out-of-scope objects if required by policy.

### 6.3. Mass Assignment and Partial Updates

**Scenario:** An endpoint accepts an entire object from the client and binds it directly into a database model. Internal fields such as `role`, `balance`, `approvedAt`, `tenantId`, or `createdBy` are unintentionally updated.

**Controls:** Use a dedicated DTO or schema for each operation; map only allowed fields; reject unrecognized fields instead of silently ignoring them when doing so helps detect out-of-contract clients. Separate persistence models from request models. System fields should be set in server-side services and modified only through explicitly authorized actions.

### 6.4. Request Replay, Webhooks, and Late Events

**Scenario:** A client retries after a lost response; a provider redelivers a webhook; an old event arrives after a newer event. If each delivery triggers side effects, transactions or reward points may be duplicated.

**Controls:** Use an idempotency key or unique event ID within a defined scope; persist processed results atomically; verify webhook signatures over the raw payload according to the provider's instructions and validate timestamps/replay windows when supported by the protocol. Do not rely solely on IP addresses or self-asserted `eventType` fields. Check current state and event version before applying changes; design retries to be repeatable without creating additional side effects.

### 6.5. Race Conditions and Concurrent Updates

**Scenario:** Two requests concurrently read sufficient balance or inventory, both pass validation, and both write transactions. The final result exceeds the limit even though each individual request appeared valid.

**Controls:** Use transactions, appropriate locks, optimistic concurrency with versions, or conditional database update statements. Enforce integrity constraints in the database for critical invariants. Never split check and write into two unprotected operations when data can be modified concurrently.

### 6.6. File Imports and Data Integrations

**Scenario:** An imported file contains out-of-domain values, duplicate identifiers, mis-mapped columns, or thousands of records outside the uploader's scope. An import flow can bypass the UI and affect many accounts at once.

**Controls:** Verify actual file format and enforce size limits; use an appropriate parser; define explicit schemas and column mappings; validate each row along with cross-row rules; verify the importer's permissions on each target object or scope; generate previews and per-row error reports; limit row counts and processing time. For critical bulk operations, use staging, approval, and controlled commit modes. Record source hash or version, importer identity, and processing results to support auditing.

## 7. Additional Controls by Data Type

| Data type | Checks to consider | Risk if omitted |
|---|---|---|
| Monetary amounts and quantities | Units, scale, bounds, negative signs, safe integers, multiplication/addition, and rounding. | Financial discrepancies, overflow, limit bypass. |
| Dates and times | Format, timezone, time ranges, deadlines, event ordering, and clock source. | Incorrect expiration, deadline bypass, out-of-order event processing. |
| Identifiers | Type, namespace, tenant, uniqueness, and object permissions. | IDOR, object confusion, cross-tenant writes. |
| Enums and states | Allowlist, valid state transitions, actor, and transition conditions. | Workflow bypass, unexplainable state. |
| Business text | Length, Unicode, naming rules, duplicate content, and character policy. | Identity confusion, search issues, content abuse. |
| Files and metadata | Size, actual format, parser, storage name, permissions, and upload source. | Dangerous files, path traversal, resource exhaustion. |
| Integration data | Signatures, source, schema, version, timestamp, replay, and idempotency. | Spoofing, replay, stale data overwriting newer data. |

Specifically for Unicode and identifiers, rendering rules can make two strings look nearly identical while having different character codes. If usernames, domain names, product SKUs, or organization names carry security significance, define consistent normalization, comparison, and display policies; warn on or reject ambiguous cases as required by business needs. Never automatically merge two identifiers just because they look alike.

## 8. Sanitization and Output Encoding Still Have Their Place

Business validation answers the question "is this value permitted and valid in this workflow?" Sanitization and output encoding solve different problems:

- If a field permits rich text or HTML, use an allowlist-based sanitizer that restricts permitted tags and attributes. If only plain names, descriptions, or text notes are needed, store and handle them as plain text instead of turning them into HTML.
- When displaying business data in HTML, JavaScript, URLs, or JSON, use context-appropriate APIs and encoding at the output point. Business-valid data can still contain characters that break output syntax.
- When passing data to SQL, use parameterized queries; when invoking OS programs, separate the executable from arguments; when logging, use structured loggers and mask sensitive data.

A value passing business validation does not thereby become trustworthy for every sink. Conversely, proper output encoding does not prove that a user is authorized to set a price, change ownership, or transition state. The threat model must document both business correctness controls and safety controls at each data usage point.

## 9. Turning the Threat Model into Requirements and Tests

For each critical data flow, write a brief record covering source, fields, actor, object, decision, impact, controls, and verification method. A template suitable for reviews:

| Item | Content to record |
|---|---|
| Flow / entry point | Order creation API, payment webhook, account import, etc. |
| Who controls the data | Client, partner, employee, background job, or internal system. |
| Affected assets | Money, permissions, state, records, limits, or audit trail. |
| Decision made | Total calculation, ownership change, approval, privilege grant, event recording. |
| Trust boundary | Where data crosses from an untrusted source to a service or another system. |
| Threats | Tampering, mass assignment, IDOR, replay, race, import poisoning, etc. |
| Controls | Parsing, validation, authorization, state machine, transactions, idempotency. |
| Test evidence | Negative/positive tests, cross-tenant authorization, duplicate requests, concurrency, boundary data. |

### 9.1. Minimum Test Matrix

| Test group | Test cases | Expected outcome |
|---|---|---|
| Out-of-contract fields | Add `role`, `ownerId`, `status`, or internal fields to request. | Rejected or protected fields remain unchanged; behavior logged appropriately. |
| Value domain | Negative numbers, zero, oversized numbers, strings instead of numbers, missing values, unknown enums. | Server-side validation explicitly rejects; no partial state changes. |
| Authorization | Swap ID to an object belonging to another user or tenant. | Cannot read or modify out-of-scope objects. |
| Workflow | Request a state transition skipping steps or using wrong actor. | Transition rejected and state unchanged. |
| Calculation | Tamper with price/total, change unit, exploit rounding, or send ineligible coupon. | Server recomputes and enforces correct policy. |
| Replay | Send the same request or webhook multiple times. | Only one business side effect per idempotency contract. |
| Concurrency | Two requests concurrently consume the last unit of quota or inventory. | Invariants hold; one request may be rejected or safely retried. |
| Import | Duplicate rows, wrong columns, wrong tenant, oversized file, or boundary values. | No unauthorized data written; errors traceable and handled per transaction policy. |
| Output | Business-valid data containing special characters rendered or logged. | No injection, log forging, or secret exposure occurs. |

Tests must verify both return results and side effects: did the database change, were events emitted, were emails or payments triggered, and do logs reflect the true actor? An endpoint returning an error might still have written partial data if the operation was not atomic.

### 9.2. Risk Prioritization

Assign high priority to input flows that can alter money, permissions, ownership, approval state, sensitive data, or shared resources. Assess exploitability based on required privileges, ease of sending requests, number of affected objects, detectability, and reversibility. For bulk imports, webhooks, and background jobs, consider impact scale and detection latency because a single input can fan out across many records or services.

Do not score solely based on whether an endpoint requires authentication. An authenticated endpoint can still be exploited by a legitimate user if object-level authorization or business rules are missing. Conversely, public data may pose lower risk if it does not affect sensitive decisions and has appropriate resource limits.

## 10. Review Checklist

1. Have all input sources—including APIs, clients, files, webhooks, messages, and legacy systems—been inventoried?
2. Have we identified which fields are client-controlled and which must be server-determined?
3. Are parsing and canonicalization consistent with downstream processing layers?
4. Does the schema constrain types, value domains, cross-field relationships, and sizes?
5. Are out-of-contract fields rejected or safely ignored to prevent mass assignment?
6. Is the actor derived from a verified identity and is authorization checked per object, tenant, and action?
7. Are prices, balances, limits, permissions, and states computed or verified from authoritative sources?
8. Are state transitions, concurrent updates, retries, and replays controlled?
9. Do imports and integrations verify source, schema, limits, idempotency, and auditability?
10. Is business-validated data subsequently handled safely for HTML, JavaScript, URL, JSON, SQL, shell, file, and log contexts?
11. Do tests prove that invalid requests cause no unintended modifications or side effects?

Upon completing the threat model, every critical field must have an authoritative source, acceptance rules, permitted actors, decisions it can influence, and test evidence. This approach uncovers flaws that pure syntax checks miss: input that looks valid yet violates authorization, context, state, or business semantics.
