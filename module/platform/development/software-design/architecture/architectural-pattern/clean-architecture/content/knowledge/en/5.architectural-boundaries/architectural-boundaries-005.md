# Defining Input Conditions, Outcomes, Errors, and Guarantees of a Boundary

An **architectural boundary** is more than an interface or a function call. It is a **contract** between the consuming component and the providing component: which calls are valid, what the outcomes mean, which failure scenarios can occur, and what is guaranteed to hold true after the operation finishes.

In **Clean Architecture**, defining clear contracts keeps entities, use cases, and business policies independent of HTTP controllers, databases, or frameworks. Adapters can change technologies, yet they must still honor the terms published by the inner rings. This is how the **Dependency Rule** is applied to communication design between layers.

This lesson belongs to the **Architectural Boundaries** chapter. After studying it, you will be able to:

- Describe a boundary in four parts: **input conditions, outcomes, errors, and guarantees**.
- Distinguish format rules, business rules, authorization rules, and each layer's validation responsibilities.
- Design input/output DTOs, stable error codes, and ports reflecting use case needs.
- State guarantees regarding invariants, side effects, transactions, concurrency, and retryability without promising beyond what the system can enforce.
- Write contract tests and detect boundaries that leak framework, ORM, or service provider types.

## 1. A Boundary Is Where Two Components Agree on Behavior

Suppose the system lets customers change their shipping address before an order ships. An interface with only this signature:

~~~ts
interface OrderService {
  updateAddress(orderId: string, address: string): Promise<boolean>;
}
~~~

This signature leaves many critical questions unanswered:

- Who is permitted to edit the address? How is an empty `orderId` handled?
- Can the address be changed after the order has been handed to the carrier?
- Does `true` mean the address was durably saved or merely enqueued?
- Does `false` mean order not found, insufficient permission, invalid address, or a conflict?
- Can two nearly simultaneous requests overwrite each other?
- If the request times out, does retrying modify data a second time?

A useful boundary must clarify those questions. The **contract** concept is close to *design by contract*: stating *preconditions*, *postconditions*, and *invariants*. However, in systems with I/O and failures, a contract must also describe **outcome types, error representations, and the scope of guarantees during failures**.

### 1.1. Four Mandatory Questions

| Contract component | Question answered | Change-address example |
| --- | --- | --- |
| **Input conditions** | Who may call, in what shape, and what validity conditions must be met? | Existing order, authenticated caller, complete address fields, expected order version. |
| **Outcomes** | What does success return, and what does each field mean? | Order ID and the new version after the change has been persisted. |
| **Errors** | What failure outcomes exist, and how do clients distinguish and handle them? | `INVALID_INPUT`, `NOT_FOUND`, `ADDRESS_LOCKED`, `VERSION_CONFLICT`. |
| **Guarantees** | Upon return or failure, which states are permitted to occur? | Never update another user's order; never overwrite a changed version; a successful save increments the version by exactly one. |

**Not every guarantee can be enforced by an interface alone.** Some guarantees require domain policies, transactions/locking in adapters, retry policies, and integration tests against real systems.

### 1.2. Distinguishing Boundaries from Adapters

- **Input boundary** is the contract used by controllers, UIs, or message consumers to invoke a use case. Application defines the contract; the interactor implements it.
- **Output port/boundary** is the contract used by application to request data persistence, time, notifications, or external services. Outer adapters implement the contract.
- **DTOs** describe data crossing the boundary, not ORM entities or framework request objects.
- **Adapters** map HTTP/CLI/SQL/SDKs to those contracts and back.
- **Composition root** instantiates components and wires concrete adapters into ports.

~~~mermaid
flowchart TD
  subgraph EXT["Outer: protocols, infrastructure, frameworks"]
    H["HTTP controller"]
    DB["SQL adapter"]
    BOOT["Composition root"]
  end
  subgraph APP["Application"]
    IN["UpdateAddressInputBoundary"]
    USE["UpdateAddressInteractor"]
    OUT["OrderStore output port"]
  end
  subgraph DOM["Domain"]
    ORD["Order / Address policy"]
  end
  H --> IN
  USE -. "implements" .-> IN
  USE --> ORD
  USE --> OUT
  DB -. "implements" .-> OUT
  BOOT --> H
  BOOT --> USE
  BOOT --> DB
~~~

Arrows represent **source-code dependencies**, not necessarily runtime call direction. The use case calls `OrderStore` at runtime, yet the `OrderStore` interface is owned by application; the SQL adapter imports and implements that contract. Domain and use cases do not import SQL libraries or `HttpRequest` types.

## 2. Define Input Conditions Precisely

Input conditions must be explicit enough that callers know what to supply and implementers know what to enforce. Never write vaguely "data must be valid," because that is an unverifiable promise.

### 2.1. Group Input Conditions into Four Categories

| Category | Contents | Primary responsible location |
| --- | --- | --- |
| **Shape / syntax** | Required fields, number/string types, length, date format, payload size. | Input adapter checks first; application can guard key input contracts. |
| **Identity and trust** | Caller is authenticated; identity comes from a trusted source. | Authentication adapter produces trusted actor; use case never trusts self-declared body IDs. |
| **Business conditions** | Order belongs to owner, status still permits edits, limits and invariants. | Domain or use case depending on policy scope. |
| **Consistency / version conditions** | Caller acts on the current version; data was not modified concurrently. | Use case specifies; output port and adapter enforce atomic checks. |

For example, a request might contain:

~~~json
{
  "expectedVersion": 5,
  "address": {
    "line1": "12 Nguyen Van A",
    "city": "Da Nang",
    "postalCode": "550000"
  }
}
~~~

`orderId` can come from the route path; `actor.userId` **must come from the verified authentication context**, never from an arbitrary JSON field. The payload above is illustrative; real address structures depend on country, carriers, and business rules.

### 2.2. "Precondition" Does Not Mean Blindly Trusting External Data

In design by contract, preconditions are often treated as obligations the caller satisfies. Across a **trust boundary** such as HTTP or an event consumer, external data can still be malformed or malicious. Therefore:

1. The adapter validates and normalizes data according to the protocol.
2. The use case checks required application conditions so other entry channels cannot bypass them.
3. Entities/value objects uphold domain-meaningful invariants.
4. Where needed, the database enforces constraints to protect integrity against bugs or alternate write paths.

This is not necessarily harmful duplication: layers have **different protective purposes**, yet must rely on the same rule semantics. Never let an adapter declare data "valid" in a way that leaves domain unable to protect invariants.

### 2.3. Specify Validation Order When It Affects Outcomes

If an order belongs to someone else, the API should not reveal that order's real status. The contract can specify:

- When the order is missing **or** the caller does not own it, return the same `NOT_FOUND` error.
- Only after ownership is confirmed, return `ADDRESS_LOCKED` or `VERSION_CONFLICT`.
- Missing authentication is returned by the adapter as `401` before invoking the use case.

This is a meaningful information-protection decision; it must be written into the contract and tested rather than left to each controller to pick an ordering arbitrarily.

## 3. Define Outcomes Instead of Returning Ambiguous Values

A good outcome has a **framework-independent data type** that can be explained without knowing HTTP statuses or SQL table structures.

| Representation | Limitation | Better approach |
| --- | --- | --- |
| `boolean` | Does not distinguish failure reasons; `true` leaves persistence level unclear. | Success outcome with explicit data and status. |
| `null` | Could mean not found, not computed, or data source failure. | Errors with codes distinguishable per client needs. |
| Returning an ORM model directly | Exposes schema, query mechanisms, and sensitive fields. | Output DTO containing only data the client needs. |
| Returning `HttpResponse` from use case | Application couples to a specific protocol. | Use case returns neutral outcome; HTTP adapter maps to protocol. |

Example success outcome:

~~~ts
export type UpdateAddressSuccess = Readonly<{
  ok: true;
  orderId: string;
  version: number; // Version after update has been recorded
}>;
~~~

The contract must state clearly: `version` is the new version **after saving succeeds**, not the version the client sent. An output DTO need not contain the entire entity; minimizing exposed fields keeps results stable when persistence models evolve.

### 3.1. Synchronous Outcomes, Asynchronous Outcomes, and Pending States

Not every operation completes immediately. For a background job, an `ACCEPTED` result should mean "accepted responsibility for processing" only when backed by durable job storage—never that the business action is already done.

Example:

| Processing model | Permitted promise for outcome |
| --- | --- |
| Synchronous update, transaction committed | "Successfully updated and persisted per storage guarantees." |
| Command written to durable queue | "Request accepted; final status must be queried by job ID." |
| Command kept only in volatile memory | Cannot promise the request survives process termination. |

Success in application must reflect **a concrete completion milestone**, not equate "called an API" with "achieved business effect."

## 4. Build an Actionable Error Taxonomy

A boundary should publish errors that **clients have a sensible action to take**. Avoid exposing individual SQL, HTTP client, or SDK error codes to the application.

| Use case error code | Meaning | Action client can take | Example HTTP mapping |
| --- | --- | --- | --- |
| `INVALID_INPUT` | Data violates input contract, e.g., missing address or invalid version. | Fix input; do not retry verbatim. | `400 Bad Request` |
| `NOT_FOUND` | Order does not exist or caller is not permitted to see it. | Stop operation; show generic message. | `404 Not Found` |
| `ADDRESS_LOCKED` | Business state forbids address updates. | Display rule; offer alternative support flow. | `409 Conflict` |
| `VERSION_CONFLICT` | Client's version is stale or changed concurrently. | Reload latest state, reconfirm intent, then conditionally retry. | `409 Conflict` |
| `DEPENDENCY_UNAVAILABLE` | Data store or dependent service temporarily unavailable. | Bounded retry / report temporary outage. | `503 Service Unavailable` |

HTTP status codes are merely **mappings in the HTTP adapter**, not part of the domain contract. A CLI may print a different message; a message consumer may retry or route to a dead-letter queue per its own policy.

### 4.1. Expected Errors vs. Programming Bugs

Two kinds of errors require different handling:

- **Expected errors** are normal parts of business logic or I/O dependencies: order not found, locked status, stale version, temporary storage failure. They can be modeled via `Result` types, error codes, or clearly named exceptions.
- **Programming errors / unexpected anomalies** such as null-reference bugs, corrupt data mapping, or internal invariant violations must be logged and handled at the operational boundary. Never catch every exception and return `INVALID_INPUT`, as that hides system bugs.

A boundary can use a discriminated union for business errors alongside clearly defined exceptions for dependency failures. What matters is that the contract is **consistent, documented, and tested**.

### 4.2. Error Payloads Must Disclose Only Appropriate Information

Do not return SQL queries, connection strings, stack traces, tokens, or private order details in error payloads. For technical troubleshooting, include a *correlation ID* to look up internal logs.

An API should favor machine-readable codes like `VERSION_CONFLICT`, leaving display messages to presenters or UIs. Message copy can then change without modifying use cases.

## 5. Boundary Guarantees Must Be Concrete and Scoped

A **guarantee** is a testable statement about what remains true after a call. Never write "data is always safe" or "never fails," because such statements fail to state conditions and scope.

### 5.1. Common Types of Guarantees

| Category | Design question | Verifiable example |
| --- | --- | --- |
| **Safety / invariant** | What must never happen? | Never edit another user's order; `SHIPPED` orders never change address. |
| **Success postcondition** | When returning success, what has been done? | Address persisted; version incremented from `v` to `v + 1`. |
| **Failure atomicity** | If the operation fails, can partial changes occur? | Never save half an address; order record updates atomically. |
| **Concurrency / isolation** | Under two simultaneous requests, what can happen? | At most one request using the same `expectedVersion` succeeds. |
| **Durability** | Once success is reported, how durable is the data? | Update is committed per database durability settings. |
| **Retry / idempotency** | Does repeating the same request cause unintended side effects? | With the old version, repeated requests return conflict; if idempotency is needed, define an additional contract. |
| **Timing / availability** | Is any deadline or SLA promised? | State latency thresholds only if backed by concrete targets and measurement/enforcement. |

Guarantees do not come automatically from adding an interface. For instance, using a `saveIfVersion` port whose adapter runs an unsynchronized `SELECT` followed by `UPDATE` can still suffer lost updates.

### 5.2. Do Not Claim Atomicity Beyond a Single Transaction

For updating a single row in a transactional database, atomicity is straightforward to state. Yet if a use case updates SQL, sends an email, and calls a shipping service simultaneously, one SQL transaction **does not cover** those network operations.

To promise "if the order updates successfully, the notification event will not be lost," you may need a transactional outbox, durable queue, retries, and deduplication. Having a `Notifier` output port alone does not guarantee this.

### 5.3. Guarantees Under Timeouts May Have Indeterminate Outcomes

If the database commits yet the connection drops before returning, the caller may observe a timeout even though the update succeeded. The boundary must describe **indeterminate outcomes**: the client must re-read state or use an idempotency key if the workflow requires safe retries.

**At-most-once**, **at-least-once**, and **exactly-once** are distinct processing semantics; never promise "exactly once" merely because retries exist. When an effect must occur only once, design appropriate idempotency/transaction mechanisms where state is stored.

## 6. Walkthrough Example: Shipping Address Update Contract

Assume a commerce system with these rules (lesson assumptions, not universal rules):

1. Customers may only change the address of **orders they own**.
2. `CREATED` or `CONFIRMED` orders may change address; `SHIPPED` or `CANCELED` may not.
3. Addresses require non-empty `line1`, `city`, and `postalCode`; real-world address rules can be more complex.
4. Each successful update increments the order's `version` by exactly one.
5. **Every write operation** on status or address must check and increment the same version; two commands with the same prior version must not both succeed.
6. No emails or external services are called during this operation; atomicity scope covers only the order record change.

### 6.1. Input Contract Specification

| Field | Type | Condition | Source |
| --- | --- | --- | --- |
| `orderId` | `string` | Non-empty; identifier of the order to update. | Route/controller or another channel. |
| `actor.userId` | `string` | Non-empty; authenticated identity. | Trusted auth adapter, never from body. |
| `expectedVersion` | `number` | Non-negative safe integer; represents version previously read by client. | Sent by client on request; checked by application. |
| `address` | `ShippingAddress` | `line1`, `city`, and `postalCode` are non-empty strings after trimming. | Validated input DTO. |

**Business preconditions:** the order exists, belongs to the caller, has a matching version, and is in an editable status. Failing these conditions produces **defined error outcomes**, not an undefined application state.

### 6.2. Outcome, Error, and Guarantee Specification

| Scenario | Outcome | Guaranteed effect |
| --- | --- | --- |
| Missing or malformed data. | `INVALID_INPUT` | Persistence write is not called. |
| Order missing or caller lacks visibility. | `NOT_FOUND` | Order is unchanged. |
| Input version is stale. | `VERSION_CONFLICT` | Newer changes are not overwritten. |
| Order status forbids editing. | `ADDRESS_LOCKED` | Address is unchanged. |
| Concurrent update after read. | `VERSION_CONFLICT` | Adapter does not overwrite another version. |
| Write succeeds. | `ok: true` with `orderId` and new `version`. | New address committed atomically, version incremented by one. |
| Dependency fails before or during update. | Named dependency error, no raw exception leaked. | Never reports success; on timeout, state may need re-reading to confirm. |

The contract **does not promise** that re-calling with an old version returns success. After one update, an identical retry can receive `VERSION_CONFLICT`; this matches optimistic concurrency, which **differs** from idempotency in the sense of replaying the original success outcome.

### 6.3. Domain Enforces Status Rules

~~~ts
// domain/order.ts
export type OrderStatus = "CREATED" | "CONFIRMED" | "SHIPPED" | "CANCELED";

export type ShippingAddress = Readonly<{
  line1: string;
  city: string;
  postalCode: string;
}>;

export class AddressLocked extends Error {}

export class Order {
  constructor(
    public readonly id: string,
    public readonly customerId: string,
    public readonly status: OrderStatus,
    public readonly address: ShippingAddress,
    public readonly version: number,
  ) {}

  withAddress(next: ShippingAddress): Order {
    if (this.status !== "CREATED" && this.status !== "CONFIRMED") {
      throw new AddressLocked("Cannot modify address in current status");
    }

    return new Order(
      this.id,
      this.customerId,
      this.status,
      next,
      this.version, // Version only increments after persistence commit
    );
  }
}
~~~

`Order.withAddress` imports neither HTTP nor ORM. It expresses a domain invariant about status. To keep the example focused on the boundary contract, `ShippingAddress` is shown as an immutable data type; in a real system, a value object with a constructor validating formatting and country rules can be used.

### 6.4. Application-Owned Input Boundary and Output Port

~~~ts
// application/update-address.ts
import { AddressLocked, Order, ShippingAddress } from "../domain/order";

export type AuthenticatedActor = Readonly<{ userId: string }>;

export type UpdateAddressInput = Readonly<{
  orderId: string;
  actor: AuthenticatedActor;
  expectedVersion: number;
  address: ShippingAddress;
}>;

export type UpdateAddressResult =
  | Readonly<{ ok: true; orderId: string; version: number }>
  | Readonly<{
      ok: false;
      code: "INVALID_INPUT" | "NOT_FOUND" | "ADDRESS_LOCKED" | "VERSION_CONFLICT";
    }>;

export interface UpdateAddressInputBoundary {
  execute(input: UpdateAddressInput): Promise<UpdateAddressResult>;
}

export type SaveOutcome = "SAVED" | "VERSION_CONFLICT";

export interface OrderStore {
  findById(id: string): Promise<Order | null>;
  // Atomically compares the current version before updating.
  // Every order write must increment version for this guarantee to hold.
  saveIfVersion(next: Order, expectedVersion: number): Promise<SaveOutcome>;
}

// Adapter translates temporary storage failures into this error.
export class OrderStoreUnavailable extends Error {}
~~~

Here application defines two distinct boundaries: `UpdateAddressInputBoundary` for inbound channels to call the use case, and `OrderStore` for the use case to talk to storage. The SQL adapter must satisfy the **atomic semantics** of `saveIfVersion`, not merely implement its method signature.

### 6.5. Use Case Validates Inputs and Returns Structured Outcomes

~~~ts
// application/update-address-interactor.ts
import { AddressLocked } from "../domain/order";
import type {
  OrderStore, UpdateAddressInput, UpdateAddressInputBoundary,
  UpdateAddressResult,
} from "./update-address";

function validAddress(value: unknown): boolean {
  if (value === null || typeof value !== "object") return false;
  const address = value as Record<string, unknown>;
  return ["line1", "city", "postalCode"].every((key) =>
    typeof address[key] === "string" &&
    (address[key] as string).trim().length > 0,
  );
}

export class UpdateAddressInteractor implements UpdateAddressInputBoundary {
  constructor(private readonly store: OrderStore) {}

  async execute(input: UpdateAddressInput): Promise<UpdateAddressResult> {
    if (
      !input.orderId?.trim() ||
      !input.actor?.userId?.trim() ||
      !Number.isSafeInteger(input.expectedVersion) ||
      input.expectedVersion < 0 ||
      !validAddress(input.address)
    ) {
      return { ok: false, code: "INVALID_INPUT" };
    }

    const current = await this.store.findById(input.orderId);
    // Return same code to avoid leaking existence of other users' orders.
    if (current === null || current.customerId !== input.actor.userId) {
      return { ok: false, code: "NOT_FOUND" };
    }

    if (current.version !== input.expectedVersion) {
      return { ok: false, code: "VERSION_CONFLICT" };
    }

    let next;
    try {
      next = current.withAddress(input.address);
    } catch (error) {
      if (error instanceof AddressLocked) {
        return { ok: false, code: "ADDRESS_LOCKED" };
      }
      throw error;
    }

    const outcome = await this.store.saveIfVersion(next, current.version);
    if (outcome === "VERSION_CONFLICT") {
      return { ok: false, code: "VERSION_CONFLICT" };
    }

    return { ok: true, orderId: current.id, version: current.version + 1 };
  }
}
~~~

The use case owns the validation sequence: **format → identity/visibility → version → domain invariant → persistence write**. Success is returned only when the adapter reports `SAVED`. If the adapter throws `OrderStoreUnavailable`, the call never reports false success; the outer HTTP adapter can map that error to `503`.

This snippet is illustrative: length limits/address normalization, change history logging, support-staff permissions, and country-specific address rules should be added according to real requirements.

### 6.6. SQL Adapter Fulfills the Atomic Guarantee

Suppose the `orders` table stores address columns and a `version`. The adapter's write can use a conditional update in **one atomic statement**:

~~~sql
UPDATE orders
SET address_line1 = :line1,
    address_city = :city,
    address_postal_code = :postalCode,
    version = version + 1
WHERE id = :orderId
  AND version = :expectedVersion;
~~~

In a database guaranteeing atomic single-row updates, the adapter checks the **affected row count**:

- **1 row**: commit succeeded, return `SAVED`.
- **0 rows**: return `VERSION_CONFLICT`, covering both deleted records and version mismatches since the read.
- **Connection or storage errors**: translate into a meaningful dependency error, preventing raw SQL/ORM strings from entering application or responses.

A crucial precondition: **every write modifying an order must also increment version**. If a shipping flow updates status to `SHIPPED` without incrementing `version`, this use case could still overwrite the address after the order shipped. When a system cannot uphold that convention, the adapter must enforce stronger checks/locks (e.g., conditional update also checking status, or a transaction with appropriate isolation).

Because one SQL statement alone cannot express full business policy, the status rule remains in domain. Extra guards in the database reinforce invariants rather than replacing model rules.

### 6.7. HTTP Adapter Maps Outcomes per Contract

~~~ts
// infrastructure/http/update-address-route.ts (illustrative code)
router.patch("/orders/:id/address", async (req, res, next) => {
  try {
    // req.auth is produced by auth middleware; never read userId from body.
    const result = await updateAddress.execute({
      orderId: req.params.id,
      actor: { userId: req.auth.userId },
      expectedVersion: req.body.expectedVersion,
      address: req.body.address,
    });

    if (result.ok) {
      res.status(200).json({
        orderId: result.orderId,
        version: result.version,
      });
      return;
    }

    const statuses = {
      INVALID_INPUT: 400,
      NOT_FOUND: 404,
      ADDRESS_LOCKED: 409,
      VERSION_CONFLICT: 409,
    } as const;
    res.status(statuses[result.code]).json({ code: result.code });
  } catch (error) {
    if (error instanceof OrderStoreUnavailable) {
      res.status(503).json({ code: "DEPENDENCY_UNAVAILABLE" });
      return;
    }
    next(error);
  }
});
~~~

The example assumes middleware already handled authentication and request size limits, `OrderStoreUnavailable` is imported, and the storage adapter maps technical errors appropriately. Internal error details are logged via outer logging/tracing. The controller handles protocol concerns; it does not decide which order statuses allow address edits.

The composition root simply wires the `OrderStore` adapter into `UpdateAddressInteractor`, then attaches the interactor to the router. Switching from HTTP to CLI or swapping SQL for another store keeps the input boundary and output port semantics intact when business requirements stay unchanged.

## 7. Writing Tests Directly from Contract Clauses

A well-defined contract translates straight into a test matrix without guessing behavior.

| Clause | Test | Layer |
| --- | --- | --- |
| Empty input or negative version returns `INVALID_INPUT`. | Neither `findById` nor `saveIfVersion` is called. | Use case unit test. |
| Missing order and another user's order both return `NOT_FOUND`. | Both cases produce the same code with no writes. | Use case unit test. |
| `SHIPPED` cannot change address. | Domain throws `AddressLocked`; use case returns `ADDRESS_LOCKED`. | Domain + use case test. |
| Stale client version is rejected. | Even with a valid address, nothing is saved. | Use case unit test. |
| Version changes after read. | Fake store returns `VERSION_CONFLICT`; use case does not report success. | Use case unit test. |
| Successful write increments version by 1. | Output reflects the new version. | Unit + integration test. |
| Two concurrent writes cannot both succeed. | Run two updates with the same expected version on a real database; only one succeeds. | SQL adapter integration test. |
| Storage exception does not leak SQL. | API returns public temporary error code; logs hold safe internal info. | Adapter/controller test. |
| Inner rings stay independent of HTTP and ORM. | Verify module import/dependency rules. | Architecture test. |

Abbreviated TypeScript test example:

~~~ts
// Assumes assert, Order, UpdateAddressInteractor, and types are imported.
const oldAddress = {
  line1: "1 Old St", city: "Da Nang", postalCode: "550000",
};
const nextAddress = {
  line1: "2 New St", city: "Da Nang", postalCode: "550000",
};
const current = new Order(
  "order-42", "user-1", "CONFIRMED", oldAddress, 5,
);

const saves: Array<{ version: number }> = [];
const fakeStore: OrderStore = {
  async findById() {
    return current;
  },
  async saveIfVersion(_next, expectedVersion) {
    saves.push({ version: expectedVersion });
    return "SAVED";
  },
};

const interactor = new UpdateAddressInteractor(fakeStore);
const base = {
  orderId: "order-42",
  actor: { userId: "user-1" },
  address: nextAddress,
};

const success = await interactor.execute({
  ...base, expectedVersion: 5,
});
assert.deepEqual(success, {
  ok: true, orderId: "order-42", version: 6,
});
assert.deepEqual(saves, [{ version: 5 }]);

const stale = await interactor.execute({
  ...base, expectedVersion: 4,
});
assert.deepEqual(stale, { ok: false, code: "VERSION_CONFLICT" });
assert.equal(saves.length, 1); // No second save call

const foreign = await interactor.execute({
  ...base, actor: { userId: "another-user" }, expectedVersion: 5,
});
assert.deepEqual(foreign, { ok: false, code: "NOT_FOUND" });
assert.equal(saves.length, 1);
~~~

**Limitations of fakes:** the fake returns `SAVED` without running a transaction, so it only confirms the use case handles the contract properly. Integration tests against a real database are required to prove conditional updates, commits, mapping, and concurrency work. A fake is never proof that the real adapter upholds atomic guarantees.

## 8. Checklist for Designing a New Boundary

When reviewing an input boundary or output port, verify:

- [ ] Are **caller**, **callee**, and contract owner (the inside) clearly identified?
- [ ] Does every input have a defined type, requiredness, bounds, and trust source?
- [ ] Are syntax rules, access permissions, and business invariants clearly separated?
- [ ] Is validation order explicit where it affects security or error codes?
- [ ] Does a success outcome accurately reflect completion timing vs. mere acceptance?
- [ ] Are error codes stable, actionable for clients, and free of infrastructure leakage?
- [ ] Are expected errors and programming bugs handled via distinct mechanisms?
- [ ] Are postconditions, failure states, and side effects stated explicitly?
- [ ] Do transaction, version, idempotency, retry, and timeout guarantees match adapter capabilities?
- [ ] Are boundary data types independent of `HttpRequest`, ORM entities, and SDKs?
- [ ] Does the adapter implement the **semantics** of the port, not merely its method signatures?
- [ ] Does every key guarantee have appropriate unit/contract/integration tests?

If you cannot answer "when this method returns success, what has definitely happened?", the boundary is missing a vital clause.

## 9. Common Mistakes When Writing Boundary Contracts

### 9.1. Writing "Validate Input" Without Defining What Valid Means

A vague requirement cannot be tested. Specify fields, value domains, business conditions, and which layer enforces each rule.

### 9.2. Returning All Failures as Untyped Exceptions

Clients cannot tell whether to fix input, reload data, or retry. Meanwhile, controllers may accidentally expose raw database errors. Classify failures by **client recovery action**, keeping internal details on the outside.

### 9.3. Reporting Success Simply Because a Dependency Call Returned

`await notifier.send()` might only mean the provider accepted the request; `queue.publish()` might not be durable yet; `db.execute()` might still be inside an uncommitted transaction. The contract must define the exact milestone considered successful.

### 9.4. Depending Directly on HTTP/ORM Types in Ports

For example, `save(order: PrismaOrder): Promise<PrismaOrder>` binds application to the persistence model. Output ports should express the data and capability the application needs, leaving ORM mapping to the adapter.

### 9.5. Promising Guarantees Without an Enforcing Mechanism

"Never overwrite concurrent updates" cannot be satisfied by reading version and calling an ordinary `save()`. It requires an atomic conditional write, proper transaction/locking, and integration tests verifying concurrency.

### 9.6. Failing to Specify Timeout and Retry Outcomes

When a connection drops after commit, the caller may not know whether the operation took effect. For systems vulnerable to repeated side effects (charging money, sending notifications), define idempotency keys, deduplication, or state-lookup procedures.

### 9.7. Bundling Unrelated Responsibilities into One Boundary

A port that saves orders, exports PDFs, and sends emails forces use cases to depend on operations they do not use. Apply **Interface Segregation** by client needs, while avoiding fragmented interfaces when capabilities genuinely belong to one cohesive contract.

## 10. Practice Exercises

### Exercise A — Designing a Boundary for Meeting Room Booking

Requirement: an employee books a meeting room for a time slot; the same room cannot have two overlapping bookings. Fill in input conditions, outcomes, errors, and guarantees.

**Suggested solution:**

| Item | Example |
| --- | --- |
| Input | `roomId`, authenticated `requesterId`, `startAt`, `endAt`; `startAt < endAt`. |
| Outcome | Booking ID and confirmed status. |
| Errors | `INVALID_INTERVAL`, `ROOM_NOT_FOUND`, `ROOM_BUSY`, `DEPENDENCY_UNAVAILABLE`. |
| Guarantees | No two confirmed bookings overlap on the same room; availability check and booking creation must be atomic. |

Checking "is room free" and then saving in two separate calls introduces a race condition. The persistence adapter needs a proper atomicity mechanism such as an exclusion constraint, transaction lock, or equivalent concurrency control.

### Exercise B — Distinguishing Business Errors from Infrastructure Errors

A payment gateway times out while creating a transaction. May we immediately return `PAYMENT_FAILED` to the customer?

**Suggested solution:** You cannot conclude the payment failed solely from a timeout. The provider may have processed the transaction without returning a response. The boundary needs an **indeterminate** state, status lookup or idempotency key, and a reconciliation policy. If guaranteeing "at most one charge," the port and adapter must enforce matching mechanisms.

### Exercise C — Checking the Dependency Rule

A use case defines:

~~~ts
interface CancelOrder {
  execute(request: Express.Request): Promise<Express.Response>;
}
~~~

**Suggested solution:** The input boundary exposes framework types. Replace it with `CancelOrderInput` containing normalized business data and a neutral `CancelOrderResult`; let the Express controller convert from the request and map the outcome to a response.

### Exercise D — Unverified Guarantees

A repository has `saveIfVersion(order, version)` implemented as: read version from database, compare in application memory, then run `UPDATE orders SET ... WHERE id = ...`. Can it guarantee preventing lost updates?

**Suggested solution:** No. Two processes can read the same version concurrently and both write. Version checking must happen **inside the atomic update**, or inside a transaction with suitable isolation/locking; verify under real concurrent requests.

## Conclusion

Defining a boundary means designing a **verifiable promise** between components: which inputs are accepted, what outcomes mean, which errors clients can handle, and which invariants/side effects are guaranteed. Good contracts describe both success and failure cases, especially when databases, network calls, concurrency, or retries are involved.

In Clean Architecture, **the inside owns needs and policies**, while **the outside implements mechanisms**. Aligning input/output boundaries, DTOs, and ports with that dependency direction enables swapping UIs, databases, or frameworks while preserving business semantics and contract tests.
