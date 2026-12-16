# Returning a List of Actions to Perform Instead of Executing Immediately

In many applications, a business decision leads to multiple actions: saving an order, emitting an event, sending an email, writing an audit log, or updating an external system. A direct implementation often mixes **making decisions** and **performing side effects** in the same function. When that happens, finding out what the program *intends to do* requires running I/O calls; testing, reviewing rules, or simulating scenarios becomes harder.

A functional-style design approach is to **return a plan containing the actions to perform as data**, and then let a separate component **interpret and execute** that plan. The planning function can be a *pure function*: given stable input data it yields the same plan, without touching databases or sending notifications itself.

This lesson belongs to the **Functional Design** chapter of the **FUNCTIONAL_PROGRAMMING** module. We will connect pure functions, immutable data, higher-order functions, composition, and reasoning about side effects to understand how to separate a **functional core – imperative shell**. The goal is not to turn every program into a complex command system, but to recognize **when describing actions before executing them creates practical value**.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **business decisions**, **action descriptions (commands)**, **action execution**, and **occurred facts (events)**.
2. Design a pure function taking data, policies, and captured context, and returning **Plan** or **Rejected**.
3. Represent a list of actions using a **discriminated union** in TypeScript and build an **interpreter** to handle each action kind.
4. Test plans without a network, database, real clock, or email service.
5. Reason about side-effect ordering, mid-flight failures, retries, idempotency, and transaction boundaries when executing multiple actions.
6. Know when to use **command-description data**, when to use **thunks/Tasks**, and when direct service calls are simpler.

## 1. The Problem of Deciding and Executing in the Same Function

Consider an order-handling function written imperatively:

~~~ts
type OrderInput = Readonly<{
  id: string;
  email: string;
  subtotalCents: bigint;
}>;

type OrderService = Readonly<{
  save: (order: OrderInput) => Promise<void>;
  sendConfirmation: (email: string, orderId: string) => Promise<void>;
}>;

async function placeOrderDirect(
  order: OrderInput,
  service: OrderService,
): Promise<boolean> {
  if (order.id.trim() === "" || order.subtotalCents < 0n) {
    return false;
  }

  await service.save(order);
  await service.sendConfirmation(order.email, order.id);
  return true;
}
~~~

This example passes `service` as a parameter, so **dependencies are not hidden**. Still, the function does two jobs at once: validating rules and executing I/O. To test a simple rule like "negative total is not saved", you must supply a fake service or spy on calls.

Further questions arise as the system grows:

- How can you preview **which operations will run** without actually sending emails?
- How can you compare two versions of a rule by inspecting their **output plans**?
- If **save succeeds but sending the email fails**, does a boolean return value accurately convey the real state?
- When audit logging, event publishing, and notifications are added, how do you know their **execution order and preconditions**?
- If you want a **dry-run** mode, do you have to mock every service?

Part of these problems can be solved by having the business logic **return action intents as data**, while another layer takes responsibility for execution.

## 2. Two-Stage Thinking: Planning and Execution

~~~mermaid
flowchart TD
    A["Input data + policy + snapshot"] --> B["Pure planner"]
    B --> C{"Decision"}
    C -->|"Rejected"| D["Rejected: reasons"]
    C -->|"Accepted"| E["Plan: list of actions"]
    E --> F["Interpreter / imperative shell"]
    F --> G["Repository / email / I/O"]
    G --> H["Execution outcome or error"]
~~~

### Stage 1: Planning

The planner takes explicit input values, applies business rules, and returns a result such as:

~~~text
planOrder(input, policy, snapshot)
  -> Rejected(reason)
  or
  -> Planned([
       SaveOrder(...),
       SendConfirmation(...)
     ])
~~~

**Planned does not mean the order was saved or the email was sent.** It only states that given the provided facts and policies, these are the actions the system *proposes to execute*.

### Stage 2: Interpretation / Execution

The interpreter receives the plan, finds the right adapters, and executes the actions:

~~~text
SaveOrder(order)          -> repository.save(order)
SendConfirmation(message) -> mailer.send(message)
~~~

This is the **imperative shell**, which can perform I/O, raise errors, require retries, and manage resources. Separating the stages makes decisions easy to inspect, though **it does not make side effects disappear**.

### Distinguishing the Terms

| Concept | Meaning | Example |
| --- | --- | --- |
| **Decision** | Conclusion from rules and inputs | Order valid, or rejected for negative total |
| **Command/Action** | Description of what the system wants to do | SaveOrder |
| **Plan** | One or more commands with ordering/dependencies | [SaveOrder, SendConfirmation] |
| **Interpreter** | Component that understands commands and calls real adapters | repository.save(...) |
| **Event** | Information about something that **has happened** by system definition | OrderSaved after save succeeds |

**A command is not an event.** "Please save the order" is a request; "The order has been saved" is a statement about an occurred fact. Do not emit OrderSaved merely because the planner produced SaveOrder.

## 3. Representing Plans as Typed Data

In TypeScript, a **discriminated union** lists the action types an application allows. Each variant carries exactly the data required for execution.

~~~ts
type PersistedOrder = Readonly<{
  id: string;
  email: string;
  subtotalCents: bigint;
  createdAtMs: number;
}>;

type Action =
  | Readonly<{
      type: "save-order";
      order: PersistedOrder;
    }>
  | Readonly<{
      type: "send-confirmation";
      orderId: string;
      to: string;
    }>;

type Plan = Readonly<{
  actions: readonly Action[];
}>;
~~~

A type-valid plan might look like:

~~~ts
const samplePlan: Plan = {
  actions: [
    {
      type: "save-order",
      order: {
        id: "ORD-101",
        email: "customer@example.test",
        subtotalCents: 125_000n,
        createdAtMs: 1_900_000_000_000,
      },
    },
    {
      type: "send-confirmation",
      orderId: "ORD-101",
      to: "customer@example.test",
    },
  ],
};
~~~

Advantages of data representation:

- Can be **inspected, compared, or tested** before any action happens.
- Allows building a **test interpreter** that merely records commands rather than performing I/O.
- Action variants have explicit names and required payloads.
- Plans can be analyzed to check **ordering**, **required permissions**, or **forbidden actions**.

This does not mean every plan is safe to serialize to JSON. For example, plans containing **bigint** cannot be passed directly to JSON.stringify in JavaScript. Storing or transmitting plans over a network requires a **dedicated schema, versioning, and encoding rules** to avoid losing precision; sensitive data in commands must also be protected.

## 4. Writing a Pure Planner for an Order

Let's build a complete example: if the data is valid, the application needs to **save the order**, then **send a confirmation email**. For invalid orders, no actions are executed.

### 4.1. Input and Policy

~~~ts
type CheckoutInput = Readonly<{
  id: string;
  email: string;
  lines: readonly Readonly<{
    sku: string;
    quantity: number;
    unitPriceCents: bigint;
  }>[];
}>;

type CheckoutPolicy = Readonly<{
  maxLineItems: number;
  maxQuantityPerLine: number;
}>;

type PlanningContext = Readonly<{
  nowMs: number;
}>;

type PlanningResult =
  | Readonly<{
      type: "rejected";
      reasons: readonly string[];
    }>
  | Readonly<{
      type: "planned";
      plan: Plan;
    }>;
~~~

The inputs contain enough values for the planner to decide. **nowMs** has already been read/captured by the shell, so the planner does not call the system clock. **id** has already been supplied; the planner does not invoke a stateful or random ID generator.

In real applications, fields may come from various sources: inventory, policy versions, operation permissions, or payment status. When those facts are needed, the shell must read and pass **snapshots or authenticated data**, rather than letting the planner query the database secretly.

### 4.2. Returning Outcomes and Actions

~~~ts
function planCheckout(
  input: CheckoutInput,
  policy: CheckoutPolicy,
  context: PlanningContext,
): PlanningResult {
  const reasons: string[] = [];

  if (input.id.trim() === "") {
    reasons.push("Order ID must not be empty");
  }
  if (input.email.trim() === "" || !input.email.includes("@")) {
    reasons.push("Invalid email");
  }
  if (input.lines.length === 0) {
    reasons.push("Order must contain at least one line item");
  }
  if (input.lines.length > policy.maxLineItems) {
    reasons.push("Exceeded allowed line items");
  }
  if (
    !Number.isSafeInteger(policy.maxLineItems) ||
    policy.maxLineItems <= 0 ||
    !Number.isSafeInteger(policy.maxQuantityPerLine) ||
    policy.maxQuantityPerLine <= 0
  ) {
    reasons.push("Invalid quantity policy");
  }
  if (!Number.isFinite(context.nowMs)) {
    reasons.push("Invalid order creation timestamp");
  }

  for (const line of input.lines) {
    if (
      line.sku.trim() === "" ||
      !Number.isSafeInteger(line.quantity) ||
      line.quantity <= 0 ||
      line.quantity > policy.maxQuantityPerLine ||
      line.unitPriceCents < 0n
    ) {
      reasons.push("Invalid line item present");
    }
  }

  if (reasons.length > 0) {
    return { type: "rejected", reasons };
  }

  const subtotalCents = input.lines.reduce(
    (sum, line) =>
      sum + BigInt(line.quantity) * line.unitPriceCents,
    0n,
  );

  const order: PersistedOrder = {
    id: input.id,
    email: input.email.trim(),
    subtotalCents,
    createdAtMs: context.nowMs,
  };

  return {
    type: "planned",
    plan: {
      actions: [
        { type: "save-order", order },
        {
          type: "send-confirmation",
          orderId: order.id,
          to: order.email,
        },
      ],
    },
  };
}
~~~

**The planCheckout function does not call a repository, send emails, read the time, or write logs.** Given immutable inputs with identical contents, it produces value-equivalent results. The reasons list is built by mutating a **local** variable, which never escapes before the function returns; the return type exposes the list as read-only. Using local variables does not make a function have observable side effects.

The email check is illustrative only, not a full email validator. A real ordering system also needs to validate currencies, unit prices, products, quantities, user permissions, inventory, ID validity, and anti-fraud rules.

### 4.3. Inspecting Results Without Executing

~~~ts
const input: CheckoutInput = {
  id: "ORD-101",
  email: "customer@example.test",
  lines: [
    { sku: "BOOK", quantity: 2, unitPriceCents: 60_000n },
    { sku: "PEN", quantity: 1, unitPriceCents: 5_000n },
  ],
};

const policy: CheckoutPolicy = {
  maxLineItems: 5,
  maxQuantityPerLine: 10,
};

const context: PlanningContext = {
  nowMs: 1_900_000_000_000,
};

const decision = planCheckout(input, policy, context);

if (decision.type === "planned") {
  console.log(decision.plan.actions.map(a => a.type));
  // ["save-order", "send-confirmation"]
}
~~~

At this point **no order has been saved**, even though the plan contains an action named save-order. The return value is **data describing intent**, not an execution outcome.

### 4.4. The Rejection Branch Produces No Actions

~~~ts
const rejected = planCheckout(
  {
    id: "ORD-BAD",
    email: "wrong-address",
    lines: [],
  },
  policy,
  context,
);

if (rejected.type === "rejected") {
  console.log(rejected.reasons);
  // ["Invalid email", "Order must contain at least one line item"]
}
~~~

Here **rejected** does not contain a Plan. The caller has no reason to run the interpreter. The discriminated sum type makes it clear that **approved for planning** and **rejected** are distinct states.

## 5. Interpreter: Turning Action Data into I/O

The planner's job is to **choose what needs to be done**. The interpreter receives the actions and invokes real adapters.

### 5.1. Defining Required Capabilities

~~~ts
type OrderRepository = Readonly<{
  save: (order: PersistedOrder) => Promise<void>;
}>;

type ConfirmationMailer = Readonly<{
  send: (message: Readonly<{
    orderId: string;
    to: string;
  }>) => Promise<void>;
}>;

type ExecutorDependencies = Readonly<{
  orders: OrderRepository;
  mailer: ConfirmationMailer;
}>;
~~~

These interfaces describe **capabilities**, without specifying SQL, HTTP, or a particular email library. The application startup point (**composition root**) supplies the appropriate adapters. Passing services explicitly makes the interpreter easier to test, though the interpreter itself remains an **effectful function**.

### 5.2. Sequential Execution with Switch

~~~ts
function assertNever(value: never): never {
  throw new Error("Unsupported action type: " + String(value));
}

async function executePlan(
  plan: Plan,
  deps: ExecutorDependencies,
): Promise<void> {
  for (const action of plan.actions) {
    switch (action.type) {
      case "save-order":
        await deps.orders.save(action.order);
        break;

      case "send-confirmation":
        await deps.mailer.send({
          orderId: action.orderId,
          to: action.to,
        });
        break;

      default:
        assertNever(action);
    }
  }
}
~~~

Actions execute **in the exact order they appear** in the list. The **await** keyword means the interpreter waits for each action to finish before moving to the next. If **orders.save** throws an error or returns a rejected Promise, the loop halts and **send-confirmation is not run**.

The assertNever helper helps the type checker catch cases where a new Action variant is added without adding a corresponding branch in switch, assuming exhaustive union checking. It does not replace runtime validation of data from untrusted sources.

### 5.3. Orchestrator Connecting the Two Stages

~~~ts
type HandleResult =
  | Readonly<{
      type: "rejected";
      reasons: readonly string[];
    }>
  | Readonly<{
      type: "executed";
      orderId: string;
    }>;

async function handleCheckout(
  input: CheckoutInput,
  policy: CheckoutPolicy,
  context: PlanningContext,
  deps: ExecutorDependencies,
): Promise<HandleResult> {
  const decision = planCheckout(input, policy, context);

  if (decision.type === "rejected") {
    return decision;
  }

  await executePlan(decision.plan, deps);

  return { type: "executed", orderId: input.id };
}
~~~

In this example, the **executed** branch is returned only after both operations in the plan finish **according to the adapters' contracts**. If I/O fails, the handleCheckout Promise rejects; it **does not report false success**.

In real applications, carefully define what "executed" means: a mailer adapter might only enqueue a request rather than guaranteeing the email reached the recipient's inbox. Name results after **the system's actual guarantees**, rather than inferring from calling a function.

## 6. Testing at Two Different Boundaries

The strength of "returning actions" is being able to **verify rules without running the actions**.

### 6.1. Testing the Planner with Values

~~~ts
function testPlanner(): void {
  const decision = planCheckout(input, policy, context);
  console.assert(decision.type === "planned");

  if (decision.type !== "planned") {
    throw new Error("Expected a plan");
  }

  console.assert(decision.plan.actions.length === 2);
  console.assert(decision.plan.actions[0]?.type === "save-order");
  console.assert(decision.plan.actions[1]?.type === "send-confirmation");

  const first = decision.plan.actions[0];
  if (first?.type === "save-order") {
    console.assert(first.order.subtotalCents === 125_000n);
    console.assert(first.order.createdAtMs === context.nowMs);
  }
}
~~~

With pure tests, we can feed many input datasets: empty orders, invalid quantities, bad emails, boundary orders, varying policies. There is no need to start a server, connect to a database, or send emails.

### 6.2. Testing the Interpreter with Fake Adapters

~~~ts
async function testInterpreter(): Promise<void> {
  const calls: string[] = [];

  const fakeDeps: ExecutorDependencies = {
    orders: {
      save: async order => {
        calls.push("save:" + order.id);
      },
    },
    mailer: {
      send: async message => {
        calls.push("email:" + message.orderId);
      },
    },
  };

  const decision = planCheckout(input, policy, context);
  if (decision.type !== "planned") {
    throw new Error("Test data must be valid");
  }

  await executePlan(decision.plan, fakeDeps);

  console.assert(
    JSON.stringify(calls) ===
    JSON.stringify(["save:ORD-101", "email:ORD-101"]),
  );
}
~~~

Fake adapters record **the calls that would occur at the I/O boundary**, allowing verification of execution order and invocation counts. This tests the **interpreter**, separated from testing **planning**.

### 6.3. Testing Mid-Flight Failures

~~~ts
async function testStopOnSaveFailure(): Promise<void> {
  let emailCalls = 0;

  const failingDeps: ExecutorDependencies = {
    orders: {
      save: async () => {
        throw new Error("Database unavailable");
      },
    },
    mailer: {
      send: async () => {
        emailCalls += 1;
      },
    },
  };

  const decision = planCheckout(input, policy, context);
  if (decision.type !== "planned") {
    throw new Error("Test data must be valid");
  }

  let failed = false;
  try {
    await executePlan(decision.plan, failingDeps);
  } catch {
    failed = true;
  }

  console.assert(failed);
  console.assert(emailCalls === 0);
}
~~~

This test proves **the sequential interpreter stops on a failed save step**, though it does not prove the overall operation is atomic. Keep those two things distinct when analyzing failures.

### 6.4. True Preview (Dry-Run) Mode

Because Plan is data, a UI or CLI can preview **command types** before execution:

~~~ts
function explainPlan(plan: Plan): readonly string[] {
  return plan.actions.map(action => {
    switch (action.type) {
      case "save-order":
        return "Save order " + action.order.id;
      case "send-confirmation":
        return "Send confirmation for order " + action.orderId;
      default:
        return assertNever(action);
    }
  });
}

if (decision.type === "planned") {
  console.log(explainPlan(decision.plan));
  // ["Save order ORD-101", "Send confirmation for order ORD-101"]
}
~~~

The explainPlan function runs no I/O. Note **never to print entire action objects** if they contain emails, tokens, addresses, payment details, or sensitive data. A dry-run mode must have proper data-masking and authorization policies.

## 7. An Ordered List of Actions Is Not a Transaction

An important caveat: a plan containing two actions does not mean both will **succeed together or fail together**.

~~~text
Plan = [SaveOrder, SendConfirmation]

Case A:
  SaveOrder succeeds
  SendConfirmation succeeds
  -> Completed per contract

Case B:
  SaveOrder fails
  -> Stops before SendConfirmation

Case C:
  SaveOrder succeeds
  SendConfirmation fails
  -> Order may be saved, yet email has not been sent
~~~

In Case C, re-running the entire plan might cause **duplicate writes** or **duplicate emails**, depending on the adapters. You cannot conclude "if anything fails, everything rolls back" simply from having an action list.

### 7.1. Retries and Idempotency

**Idempotency** is the property that performing the same action multiple times yields a designed final effect equivalent to performing it once, from the system's observable perspective.

For example:

- SaveOrder with orderId can be a **version-checked upsert**, or reject duplicate ID creation.
- SendConfirmation can use a **deduplication key** to prevent creating two email send requests for the same business event.
- ChargePayment may require an **idempotency key** defined by the payment layer; never assume retrying is safe by default.

Having the same ID on a command does not automatically make an adapter idempotent; that must be **implemented and tested at the I/O boundary**.

### 7.2. When Transaction Boundaries Are Needed

If multiple state changes occur in the same database, they may need to be grouped into **one transaction**. If both a database update and a network call must happen, a single database transaction generally **cannot make an external email atomic**.

A suitable approach in many systems is **transactional outbox**:

~~~text
Inside database transaction:
    Save order
    Insert outbox record "Need to send confirmation"
    COMMIT

After commit:
    Worker reads outbox
    Sends notification
    Marks processed / performs retries
~~~

An outbox reduces the risk of "order saved but outgoing message lost" when implemented properly, yet **it does not by itself guarantee the email is sent strictly once**. Consumers and delivery operations still require idempotency strategies, error handling, and monitoring.

A system using an outbox might have the planner return a **StoreOrderAndOutbox** command instead of two direct SaveOrder and SendConfirmation commands, and then have the interpreter call a transactional adapter. This illustrates how **action semantics should reflect real guarantee boundaries**, not merely look clean as data structures.

### 7.3. Plans Can Become Stale

Suppose the planner computes that enough stock exists at time T1, yet before the interpreter writes to the database at T2, another order buys the remaining stock. A plan computed accurately on snapshot T1 **does not guarantee** the condition still holds at execution time.

Therefore, under concurrency, the interpreter or storage layer needs to:

- Check **versions**, write conditions, or transaction constraints.
- Have a **conflict detection** mechanism and update decisions accordingly.
- Prevent users from tampering with actions to bypass authorization or business limits.

Separating planning and execution makes rules easier to see, **not a substitute for consistency and concurrency control**.

## 8. Commands, Events, State Transitions, and Audit

These concepts often appear together yet play different roles:

~~~text
Prior State + Input
         |
         v
   Pure decision
         |
         +--> Proposed next state
         |
         +--> Commands to execute
         |
         +--> Events that may be emitted after actions succeed
~~~

### 8.1. Commands Are Intents, Events Are Confirmed Facts

For example:

~~~ts
type Commands =
  | Readonly<{ type: "reserve-stock"; sku: string; quantity: number }>
  | Readonly<{ type: "publish-message"; topic: string; payload: string }>;

type DomainEvent =
  | Readonly<{ type: "stock-reserved"; sku: string; quantity: number }>
  | Readonly<{ type: "message-published"; topic: string }>;
~~~

ReserveStock requests reserving inventory. StockReserved should only represent an event confirmed by the system under defined rules. The planner may propose ReserveStock, yet it must not claim inventory was reserved before the adapter succeeds.

### 8.2. Plans Are Auditable Data

If a Plan contains no secrets and has a stable format, the system can persist a record of the **proposed decision** for inspection: given input data version X and policy Y, the application proposed operation Z. However, that record **differs from an execution log** showing which operation started, succeeded, or failed.

A system needing serious auditing typically stores **both decisions and step-by-step execution outcomes**, with request identifiers, rule versions, and proper handling of sensitive data per policy.

### 8.3. Narrower Action Types Make Execution Permissions Easier to Control

A union like SaveOrder | SendConfirmation lets reviewers inspect the exact operations that can occur. Conversely, an action like **run-arbitrary-command** holding an OS command can turn the interpreter into a dangerous command runner if inputs are untrusted.

Accordingly, actions should be **narrowly typed business capabilities**, passing through authorization checks and data validation at the boundary. Never blindly execute a Plan sent from a client just because it appears to match a TypeScript type; TypeScript types do not validate JSON at runtime.

## 9. Are Plans Data or Lists of Functions?

There are two ways to defer work that are easily confused:

### 9.1. Commands as Data

~~~ts
type LogAction = Readonly<{
  type: "write-log";
  message: string;
}>;

const logPlan: readonly LogAction[] = [
  { type: "write-log", message: "Start" },
  { type: "write-log", message: "Finish" },
];
~~~

No log has been written yet. Commands are **plain data** that can be inspected, filtered, counted, and tested without running them.

### 9.2. Thunk/Task as Deferred Work

~~~ts
type Task<A> = () => Promise<A>;

function createLogTask(
  write: (message: string) => Promise<void>,
  message: string,
): Task<void> {
  return () => write(message);
}
~~~

Creating a Task via **createLogTask(write, "Start")** does not call write yet. However, a Task holds a **closure** referencing write, and generally cannot be stored or inspected for operation contents like pure command data. It can still be a good option when you only need to **defer and compose work**.

| Criterion | Command-Data Plan | Function-Based Task |
| --- | --- | --- |
| Inspectability before running | Clear via type field and payload | Through closure behavior |
| Preview checking | Easy to traverse and inspect data | Often requires calling with fake adapters |
| Deferred I/O | Yes, until interpreter runs | Yes, provided function body is uncalled |
| Persistence/versioning | Possible with serializer/schema design | Closures generally cannot be serialized |
| Adding operation types | Must update action union and interpreter | Can pass a new function |
| Abstraction overhead | Requires planner + interpreter | Fewer layers for simple tasks |

**Monad, Functor, or Applicative are not synonymous with "returning a list of commands".** Those structures describe how to transform and compose computations in a context. A command-data Plan can be combined with such structures, yet creating an array of actions **does not by itself make that array a complete effect model**.

## 10. Composing Small Plans

When independent decisions produce lists of actions, they can be combined.

~~~ts
function concatenatePlans(
  left: Plan,
  right: Plan,
): Plan {
  return {
    actions: [...left.actions, ...right.actions],
  };
}

const savePlan: Plan = {
  actions: [
    {
      type: "save-order",
      order: {
        id: "ORD-200",
        email: "customer@example.test",
        subtotalCents: 50_000n,
        createdAtMs: 1_900_000_000_000,
      },
    },
  ],
};

const emailPlan: Plan = {
  actions: [
    {
      type: "send-confirmation",
      orderId: "ORD-200",
      to: "customer@example.test",
    },
  ],
};

const combined = concatenatePlans(savePlan, emailPlan);
~~~

List concatenation has **associativity**:

~~~text
(A ++ B) ++ C = A ++ (B ++ C)
~~~

Therefore, once actions are determined, we can **regroup plan concatenation** without changing the final list's contents or order. With the empty array as identity, list concatenation also forms a Monoid.

However, **associativity is not commutativity**:

~~~text
SaveOrder ++ SendConfirmation
    differs from
SendConfirmation ++ SaveOrder
~~~

Dependent actions must not be reordered. Moreover, an action list containing steps does not mean every step is **independent**; if a workflow must branch based on an intermediate execution result, a **static Plan** may not express everything.

### When Static Plans Are Not Enough

Suppose you need to:

1. Call an API that issues a transaction ID.
2. **Based on that newly received ID**, construct a request for the next API.

If the transaction ID does not exist when the planner runs, the second action cannot be fully generated as concrete data. You can choose to:

- Split the process into **multiple planning rounds**: execute step one, feed its result into a new planner, then execute the next step.
- Use **dependent chaining functions/Task/flatMap** when clearer.
- Use a **workflow/state machine model** if long-running state persistence, retries, and resumption are needed.

Do not force a static list of actions to describe decisions that **can only be made after I/O returns a result**.

## 11. Purity, Immutability, and Limits of Snapshots

A pure planner is often described as:

~~~text
plan : (Input, Policy, Snapshot) -> Decision | Plan
~~~

Yet purity does not come solely from "making no I/O calls" inside the body. Consider whether:

- Inputs can be mutated through references elsewhere.
- The function reads global variables, mutable caches, random generators, or hidden clocks.
- The function mutates objects passed in by the caller.
- Callers can mutate the returned result and affect other calls.

For example:

~~~ts
const mutableLines = [
  { sku: "BOOK", quantity: 2, unitPriceCents: 60_000n },
];

const inputWithMutableLines: CheckoutInput = {
  id: "ORD-X",
  email: "x@example.test",
  lines: mutableLines,
};

const firstPlan = planCheckout(inputWithMutableLines, policy, context);
mutableLines[0]!.quantity = 4;
const secondPlan = planCheckout(inputWithMutableLines, policy, context);

// Two results can differ despite the same inputWithMutableLines variable.
~~~

**TypeScript's Readonly is a compile-time constraint, not a runtime deep freeze.** If data can be shared and mutated, you must establish snapshot policies, copying, or immutable ownership. For database state, snapshots also relate to **versions and concurrency contention** at the storage layer.

### Where Should Clocks and IDs Come From?

If the planner calls Date.now() or generates random UUIDs itself, identical input facts are no longer sufficient to reproduce an equivalent plan. A simple approach is for the shell to generate the **timestamp** and **ID** and pass them into the planner.

That may incur ID generation cost **even when the plan is rejected**. If avoiding that matters, split planning into two pure steps: step one evaluates conditions, and step two accepts an ID issued after validation passes. Such splitting should reflect genuine product needs; do not hide an ID generator inside the planner and still call it a pure function.

## 12. Trade-offs of the Return-Actions Design

### Benefits

**Data-driven testing.** Many business rules become input/output comparisons; no full production environment is needed to test plans.

**Easy previews.** Admin UIs, CLIs, or dry-run modes can display intended actions before the system executes them.

**Decoupling policy from infrastructure.** The planner does not care whether adapters are SQL, HTTP, an email provider, or fakes; the interpreter decides how to execute.

**Easy inspection of permissions and action scope.** Typed unions enable reviewing allowed operations and validating at boundaries.

**Reusable rule sets.** The same planner can serve simulations, tests, previews, and production, provided inputs and policies match.

### Costs and Limitations

| Trade-off | Cause | How to Manage |
| --- | --- | --- |
| Added abstraction layer | Requires Action, Plan, and interpreter types | Apply only when preview/test/audit delivers value |
| Evolving schemas | Adding new actions can impact serializers and interpreters | Versioning and exhaustiveness checks |
| Stale plans | External state changes after planning | Versioning, optimistic locking, commit-time checks |
| Mid-flight failures | Multi-step I/O is non-atomic | Transactions, outbox, retry/idempotency |
| Sensitive data | Command payloads may hold emails/tokens | Data minimization, redaction, access control |
| Dynamic step dependencies | I/O outputs unknown during planning | Multi-round planning or workflow/Task |
| Very large plans | Materializing all actions before running | Batching, generators, limits, and backpressure |
| Performance/latency | Allocating Plans and iterating over actions | Measure under real load; keep solutions simple when appropriate |

For instance, a task needing to write a single log line in a small application may only need one explicit service call. Wrapping it in a command DSL with multiple interpreter layers can make code harder to read without providing sufficient benefit.

**Functional design does not mean banning all side effects.** The goal is to isolate side effects where they can be orchestrated, tested, and observed, while expressing decision logic with functions and data that are easy to reason about.

## 13. Practical Design Workflow

When considering returning a list of actions, walk through these steps:

1. **Identify the core decision:** what conclusion must the business function reach, based on which data and policies?
2. **Capture required inputs:** state, timestamps, versions, IDs, authenticated permissions, and values needed for the decision.
3. **Define result types:** distinguish **Rejected**, **Planned**, and **Executed**. Do not label planned as I/O success.
4. **Design a finite command set:** each action has a name, minimal payload, and clear meaning; avoid overly broad arbitrary commands.
5. **Write a pure planner:** accept data, call no services, mutate no inputs, return a Plan.
6. **Write a controlled interpreter:** map each action to an adapter, specifying order, permissions, validation, errors, and execution outcomes.
7. **Design failure paths:** if step three fails, what did the first two steps already alter? Do you need rollback, retry, or compensation?
8. **Test both layers:** assert on plans; test with fake adapters; add integration tests for real adapters.
9. **Measure cost and complexity:** weigh preview, audit, replay capabilities, and action list size.

### Review Checklist

| Question | If Unanswered |
| --- | --- |
| Has the planner received all data needed to decide? | Hidden dependencies remain |
| Is "planned to do" separated from "done"? | Risk of reporting false success |
| Can actions be forged or altered from external sources? | Needs validation and authorization at boundary |
| Does action order carry business meaning? | Needs explicit enforcement in interpreter |
| If an action fails, what state remains? | Needs retry/transaction/outbox/compensation |
| Can the plan use a stale snapshot? | Needs version check or re-validation |
| Is sensitive data stored in commands or logs? | Needs minimization and redaction |
| Can the planner be tested without I/O? | Logic may still be mixed with execution |

## 14. Practice Exercises

### Exercise 1 — Identify Two Stages

An account registration function checks the email, writes the user to the database, and then sends a welcome email. Point out which step is a **pure decision**, which steps are **side effects**, and write a Plan containing the corresponding commands.

### Exercise 2 — Predict Planner Results

For **planCheckout** in section 4, predict the outcomes for three cases:

1. Valid order, two line items, valid ID and email.
2. Empty order, email missing the @ sign.
3. Order with quantity greater than maxQuantityPerLine.

In each case, should the interpreter run?

### Exercise 3 — Verify Execution Order

Write a fake repository and fake mailer that both push to a `calls` array. Execute a Plan containing SaveOrder followed by SendConfirmation. What values are expected in `calls`? If SaveOrder throws an error, is SendConfirmation called?

### Exercise 4 — Mid-Flight Failure Scenario

The order is saved successfully, but the email-sending call times out. Explain why retrying the **entire** Plan can be dangerous. Design an idempotency key or use an outbox to reduce duplicate-sending and lost-notification risks.

### Exercise 5 — Snapshots and Concurrency

The planner uses an inventory count of 10 units at time T1 and creates ReserveStock(7). Before time T2, another process reserves 6 units. Why can the action not be executed blindly? Propose a check condition at the database layer or state version level.

### Exercise 6 — Commands and Events

Classify these messages:

- SendWelcomeEmail(userId)
- UserRegistered(userId)
- ReserveInventory(sku, quantity)
- InventoryReserved(sku, quantity)

Which messages express **intent**, and which express **what has happened**? Should events be published immediately when the planner generates commands?

### Exercise 7 — Composing Plans

Given three Plans A, B, C as lists of actions, show by example that (A ++ B) ++ C and A ++ (B ++ C) yield the same action ordering. Is swapping A ++ B to B ++ A always valid?

### Exercise 8 — Architectural Choice

Should the following three features use command-data, Task/closure, or direct service calls? Explain:

1. An admin feature requiring dry-run and previewing 100 update operations.
2. A synchronous function that only formats monetary amounts.
3. A multi-step workflow calling APIs where the next step needs an ID returned by the previous step.

### Exercise 9 — Permissions and Data Safety

An application receives a JSON Plan from a client requesting save-order with a client-supplied total price. Is it safe for the interpreter to execute it directly? Describe validation boundaries, recomputation of trusted data, and required permission checks.

### Reference Hints

- **Exercise 1:** Validation and decision-making can be extracted into a pure planner; database/email belong in the interpreter. The Plan can contain SaveUser then SendWelcomeEmail; call neither when data is rejected.
- **Exercise 2:** (1) Planned with SaveOrder and SendConfirmation; (2) Rejected with email and empty-order errors; (3) Rejected for exceeding quantity limit. Run the interpreter only when Planned.
- **Exercise 3:** `calls` records save first, email second. If save is rejected, the sequential loop stops before email.
- **Exercise 4:** The order may already exist; retrying everything can cause duplicate side effects. Use a durable business ID, idempotent writes, an outbox, and appropriate deduplication on the sender/consumer.
- **Exercise 5:** Snapshot T1 is stale; at T2 only 4 units remain. Use transactions/conditional updates or optimistic locking on the inventory version.
- **Exercise 6:** SendWelcomeEmail and ReserveInventory are commands; UserRegistered and InventoryReserved are events. By definition, events are emitted only after success conditions are confirmed.
- **Exercise 7:** List concatenation is associative, not commutative in general; ordering of dependent steps must be preserved.
- **Exercise 8:** (1) Command-data supports auditing and dry-run; (2) regular pure function; (3) Task/flatMap or multi-stage workflows express I/O-dependent steps.
- **Exercise 9:** Not safe. JSON is untrusted data; validate schema/runtime types, enforce permissions, and recompute trusted business data on the server instead of treating a client Plan as execution authority.

## Key Takeaways

- **Returning a list of actions** means representing **intents to execute as data**, then letting a separate interpreter decide how to carry them out. **Planned is not Executed**.
- A planner can be a **pure function** when it receives all explicit inputs, performs no I/O, and mutates no observable state. This is one way to organize **functional core – imperative shell**.
- **Commands** ask the system to do something; **events** record what has happened under a contract. Never treat an intent as successful before adapters confirm it.
- The interpreter is responsible for **I/O ordering, errors, permissions, retries, idempotency, and execution outcomes**. A multi-action Plan **does not automatically form an atomic transaction**.
- Action lists compose via associative concatenation, yet **dependent steps must not be arbitrarily reordered**.
- This design is useful for **testing, previews, auditing, and simulation**, at the cost of action types, interpreters, schemas, and handling dynamic flows. Use it when those benefits outweigh the cost.

Good functional design helps readers answer two separate questions: **"Given this data, what does the system decide to do?"** and **"How did the system execute that decision, and with what outcome?"**. Separating these two questions is the foundation for managing side effects transparently without sacrificing the simplicity of pure logic.
