# Describing I/O Operations as Data Before Execution

An order-pricing function might only need input data to return an amount. Yet once the calculation finishes, the system still needs to **save the invoice**, **send an email**, **write a log**, or **call a payment API**. Those operations interact with the outside world, can fail, take time, or cause effects that cannot be trivially undone.

Functional programming thinking does not require eliminating I/O. An important approach is **separating deciding what to do from actually doing it**: first represent intent as data or a deferred computation, then hand that intent to an executor at the system boundary.

This lesson belongs to the **State and Side Effects** chapter of the **FUNCTIONAL_PROGRAMMING** module. It connects pure functions, immutable data, higher-order functions, composition, and reasoning about side effects to practical applications: building action plans, testing without touching external services, and controlling execution timing. The topic does not require using a specific Monad library; more importantly, it focuses on **understanding the limits of I/O representations** and choosing just enough abstraction.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **describing an operation** from **executing that operation**.
2. Explain why an already-created `Promise` is not always a lazy computation.
3. Represent I/O requests with a **command data type** (*command algebra*) and construct plans using pure functions.
4. Write an **interpreter** that translates commands into real calls to the I/O environment.
5. Use **dependency injection** and fake interpreters to test without calling the network, writing files, or sending emails.
6. Recognize cases where a static command plan cannot express dependencies on the result of a prior I/O step.
7. Distinguish command data, thunks `() => Promise<A>`, and composable structures like `Task`, `ReaderTask`, or command types with `bind`.
8. Design error handling, execution ordering, retries, cancellation, security, and resource limits for command interpretation.

## 2. What Are Side Effects and Why Separate Boundaries?

A **pure function** has a result depending only on its inputs, and calling it produces no observable side effects. For example:

```ts
function calculateTotal(
  subtotalVnd: number,
  shippingVnd: number,
): number {
  return subtotalVnd + shippingVnd;
}

const total = calculateTotal(100_000, 20_000);
// 120_000
```

Conversely, the following example calls an external service:

```ts
async function createInvoiceUnsafe(
  orderId: string,
  subtotalVnd: number,
  repository: { save: (id: string, total: number) => Promise<void> },
): Promise<number> {
  const total = subtotalVnd + 20_000;
  await repository.save(orderId, total); // Side effect.
  return total;
}
```

Inside one function, two concerns are mixed together:

- **Business decision:** what is the total amount?
- **Effect:** when, where, and how is the invoice persisted?

If you want to test the pricing calculation without calling a database, you must mock `repository` or extract the pricing logic altogether. This separation is the foundation of the **functional core, imperative shell** pattern:

- **Functional core:** transforms input data into output data or an action plan, without directly changing the outside world.
- **Imperative shell:** receives the plan and performs real I/O, managing errors, resources, state, and ordering.

This **does not mean** every program must construct a command tree before execution. For small applications, passing an I/O port as a parameter suffices. Explicit command representations are most useful when you need to **inspect, test, transform, record, or run a plan with multiple different interpreters**.

## 3. Three Levels of Describing Work

The phrase "I/O as data" can refer to different models. Distinguishing them helps avoid confusion.

| Representation | Example | Nature | Can structure be inspected before running? |
| --- | --- | --- | --- |
| **Command data** | `{ kind: "SendReceipt", ... }` | A value describing intent | Yes, if the data type carries sufficient info |
| **Thunk / Task** | `() => sendReceipt(...)` | A function deferring an operation | Usually cannot inspect function body structurally |
| **Already-created Promise** | `sendReceipt(...)` | A value representing an already-invoked async task | No; work may have already started |

An immutable command is merely data until an interpreter processes it. A thunk is merely a function until called, **though its body may read mutable state or cause side effects when run**. Meanwhile, a Promise typically starts work as soon as the Promise-creating function is called, without waiting for `await`.

### Example Distinguishing Creating a Promise from Creating a Thunk

```ts
function sendEmail(): Promise<void> {
  console.log("Starting to send email");
  return Promise.resolve();
}

// This call starts executing sendEmail's body immediately:
const started = sendEmail();

// The next line only creates a function:
const later = () => sendEmail();

// When ready to execute:
void later(); // Only now is sendEmail called.
```

`await started` only waits for already-created work; it is not an "start I/O" switch. By contrast, `later` is a **thunk**; its body executes only when `later()` is invoked.

**Note:** Thunks and Promises are JavaScript execution mechanisms. They can support functional-style design, but **are not themselves inspectable, serializable, or schedulable command structures**.

## 4. Describing Operations Using a Command Data Type

Consider the requirement: after receiving a valid order, the system must save an invoice and send a confirmation. We can express those intents using a **discriminated union**:

```ts
type Invoice = Readonly<{
  orderId: string;
  amountVnd: number;
}>;

type Command =
  | Readonly<{ kind: "SaveInvoice"; invoice: Invoice }>
  | Readonly<{
      kind: "SendReceipt";
      recipient: string;
      orderId: string;
    }>
  | Readonly<{ kind: "Audit"; message: string }>;
```

The following values **have not saved any file, made any network call, or sent any email**:

```ts
const commandA: Command = {
  kind: "SaveInvoice",
  invoice: { orderId: "A01", amountVnd: 150_000 },
};

const commandB: Command = {
  kind: "SendReceipt",
  recipient: "customer@example.test",
  orderId: "A01",
};
```

They only describe "save invoice" and "send receipt." At this stage, we can:

- Display planned steps for inspection.
- Record a copy of the plan for observation or approval, provided it holds no sensitive data.
- Select a simulated interpreter instead of the real interpreter.
- Count commands or check whether any command is missing.
- Specify step ordering before execution.

### Command Data Is Not an Event That Already Happened

`SaveInvoice` is an **intent** to save; it does not prove the invoice was saved successfully. An event like `InvoiceSaved` is typically used to describe a **fact that occurred** after the operation succeeded.

Do not record `InvoiceSaved` merely because a plan contains `SaveInvoice`: that misleads logs or downstream systems about actual state. Type names must reflect exact meaning: **requested command**, **completed event**, and **execution outcome** are three different kinds of information.

## 5. Pure Core: Turning an Order into a Plan

The goal is for business rules to **only produce values**. They do not know which database or email provider is used.

```ts
type Order = Readonly<{
  id: string;
  customerEmail: string;
  subtotalVnd: number;
}>;

type PlanError =
  | Readonly<{ kind: "INVALID_ID" }>
  | Readonly<{ kind: "INVALID_AMOUNT" }>
  | Readonly<{ kind: "INVALID_EMAIL" }>;

type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

type Plan = Readonly<{
  invoice: Invoice;
  commands: readonly Command[];
}>;

function planCheckout(order: Order): Result<Plan, PlanError> {
  if (order.id.trim() === "") {
    return { ok: false, error: { kind: "INVALID_ID" } };
  }

  if (!Number.isSafeInteger(order.subtotalVnd) || order.subtotalVnd < 0) {
    return { ok: false, error: { kind: "INVALID_AMOUNT" } };
  }

  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(order.customerEmail)) {
    return { ok: false, error: { kind: "INVALID_EMAIL" } };
  }

  const invoice: Invoice = {
    orderId: order.id,
    amountVnd: order.subtotalVnd,
  };

  return {
    ok: true,
    value: {
      invoice,
      commands: [
        { kind: "SaveInvoice", invoice },
        { kind: "SendReceipt", recipient: order.customerEmail, orderId: order.id },
        { kind: "Audit", message: "Requested completion for order " + order.id },
      ],
    },
  };
}
```

The `Plan` value can be inspected before running:

```ts
const planned = planCheckout({
  id: "A01",
  customerEmail: "customer@example.test",
  subtotalVnd: 150_000,
});

if (planned.ok === true) {
  console.log(planned.value.commands.map((x) => x.kind));
  // ["SaveInvoice", "SendReceipt", "Audit"]
}
```

Commands appear strictly as values; there are no calls to `save` or `send`. Input validation also happens before creating the plan, cleanly separating **data errors** from **operational errors**.

### Validating Data at the Boundary

The email regex in the example is a very simple illustration, **not a comprehensive email validator**. In real software, define business policies, length limits, and necessary checks before sending.

For monetary amounts, safe calculation also requires numeric domain bounds, currency units, rounding rules, and overflow checks. The pure core builds a plan based on declared data contracts; it does not replace boundary protection against untrusted inputs.

## 6. Interpreter: Turning a Plan into Real I/O Operations

An **interpreter** is the component that reads command values and executes them via real services. We describe the required **dependency ports**:

```ts
type Ports = Readonly<{
  saveInvoice: (invoice: Invoice) => Promise<void>;
  sendReceipt: (recipient: string, orderId: string) => Promise<void>;
  audit: (message: string) => Promise<void>;
}>;

async function executeCommand(
  command: Command,
  ports: Ports,
): Promise<void> {
  switch (command.kind) {
    case "SaveInvoice":
      await ports.saveInvoice(command.invoice);
      return;

    case "SendReceipt":
      await ports.sendReceipt(command.recipient, command.orderId);
      return;

    case "Audit":
      await ports.audit(command.message);
      return;
  }
}
```

A sequential interpreter:

```ts
async function executePlan(
  commands: readonly Command[],
  ports: Ports,
): Promise<void> {
  for (const command of commands) {
    await executeCommand(command, ports);
  }
}
```

At the application boundary, we decide whether to supply real or fake `ports`:

```ts
async function checkout(
  order: Order,
  ports: Ports,
): Promise<Result<Invoice, PlanError>> {
  const planned = planCheckout(order);
  if (planned.ok === false) return planned;

  await executePlan(planned.value.commands, ports);
  return { ok: true, value: planned.value.invoice };
}
```

**Limitation of this example:** `checkout` returns `Result` for **planning errors**, but does not catch errors from `ports`. If executing a command rejects, `executePlan`/`checkout` will return a **rejected Promise**. That is a distinct error boundary requiring an explicit policy in a real application; do not mistakenly think every failure case is wrapped in `Result`.

### Two Layers of Responsibility

| Layer | Question asked | Performs I/O? |
| --- | --- | --- |
| `planCheckout` | Given this data, what actions must be taken? | No |
| `executeCommand` | Through which service is this command kind executed? | Yes |
| `executePlan` | In what order are commands executed? | Yes |
| `checkout` | When do we plan and when do we run it? | Yes, in the execution phase |

This layering brings benefits even without using a functional library or algebraic terminology.

## 7. Testing Without Executing I/O Using a Fake Interpreter

Because a plan is data, it can be tested **without producing side effects**:

```ts
const order: Order = {
  id: "A02",
  customerEmail: "person@example.test",
  subtotalVnd: 80_000,
};

const planned = planCheckout(order);

if (planned.ok === false) {
  throw new Error("Invalid test data");
}

const kinds = planned.value.commands.map((command) => command.kind);
console.log(kinds);
// ["SaveInvoice", "SendReceipt", "Audit"]
```

We can also test the **interpretation** layer using fake ports:

```ts
const calls: string[] = [];

const fakePorts: Ports = {
  saveInvoice: async (invoice) => {
    calls.push("save:" + invoice.orderId);
  },
  sendReceipt: async (_recipient, orderId) => {
    calls.push("email:" + orderId);
  },
  audit: async (message) => {
    calls.push("audit:" + message);
  },
};

await executePlan(planned.value.commands, fakePorts);

console.log(calls);
// [
//   "save:A02",
//   "email:A02",
//   "audit:Requested completion for order A02"
// ]
```

**Separating two forms of testing:**

- **Pure core:** Tests the order, contents, and count of generated commands; does not invoke the interpreter.
- **Interpreter:** Tests mapping from commands to dependency ports, call order, and error-handling rules; uses fakes instead of real I/O.

The second form still runs `async` code, yet **never touches real systems**. Fake ports provide controlled trace observation.

### No Need to Test Every Business Rule Over the Network

Being able to test `planCheckout` directly reduces tests that depend on databases or email services. However, the system still needs **integration tests** for the real interpreter: a correct mapping does not prove external APIs work, data formats match, or transactions are safe.

## 8. A Simulated or Preview Interpreter

A major advantage of **structured command data** is supporting multiple interpreters:

```ts
function describeCommand(command: Command): string {
  switch (command.kind) {
    case "SaveInvoice":
      return "Save invoice for " + command.invoice.orderId;

    case "SendReceipt":
      return "Send receipt for order " + command.orderId;

    case "Audit":
      return "Write audit event";
  }
}

function previewPlan(commands: readonly Command[]): readonly string[] {
  return commands.map(describeCommand);
}
```

`previewPlan` only produces a list of descriptions, without performing I/O. It can display a plan preview to operators or verify which commands are permitted in a workflow.

**Warning:** A *dry run* mode is safe only if its entire call path **genuinely executes no mutating I/O ports**. Naming a function `dryRun` guarantees nothing by itself. Separate the data-only **preview** path from the **execute** path with clear interfaces.

### Observing and Filtering Sensitive Data

Do not expose full emails, tokens, payment details, or secret parameters in previews. Because commands are data, they are **easy to log or serialize**, and thus equally easy to leak sensitive information if no filtering policy is in place. `describeCommand` above retains only minimal information for illustration.

## 9. Command Ordering and Business Dependencies

In the plan `SaveInvoice → SendReceipt → Audit`, ordering carries business meaning: the receipt should only be sent **after** the invoice has been saved successfully.

```mermaid
flowchart LR
  A["Validate order"] --> B["Create plan"]
  B --> C["Save invoice"]
  C --> D["Send receipt"]
  D --> E["Record event"]
```

`executePlan` uses `for...of` and `await` to run commands **sequentially**. If instead we wrote:

```ts
await Promise.all(commands.map((command) =>
  executeCommand(command, ports),
));
```

then multiple commands could start concurrently, breaking the "save before sending" relationship. A command list structure by itself **does not force** the interpreter to follow one fixed strategy; ordering is part of **the contract between interpreter and plan**.

Independent commands, such as reading two separate reports, can be parallelized, provided independence is verified for both **data** and **side effects**. Do not replace a sequential `executePlan` with `Promise.all` merely because it looks faster.

### Sequential Execution Does Not Mean Atomic Transaction

Suppose saving the invoice succeeds, but sending the email fails. The interpreter has already completed the first command, and the second command throws an error; **the first command is not automatically undone**.

Therefore, a multi-command plan does not automatically become a **transaction**. The system must specify one of these approaches:

- Group transactional operations inside a single supported transaction mechanism.
- Design **compensation steps** when completed operations must be reversed by business rules.
- Persist send intents into an **outbox** for a delivery worker to process after the main data transaction commits, if the architecture requires it.
- Design retry policies and deduplication mechanisms for commands that may be re-executed.

These are operational decisions **after command data exists**, not problems solved automatically by Functor/Monad abstractions.

## 10. Retries, Idempotency, and Execution Errors

A command described before execution can be persisted and retried after a failure. This is useful, yet raises a question: **if the same command runs twice, is the outcome still correct?**

For instance, sending an email twice typically delivers two emails; charging money twice can have severe consequences. The property to verify is **idempotency**: does repeating the operation for the same request preserve the desired observable state?

A common approach is carrying a stable **request key**:

```ts
type SendReceiptCommand = Readonly<{
  kind: "SendReceipt";
  recipient: string;
  orderId: string;
  idempotencyKey: string;
}>;

const command: SendReceiptCommand = {
  kind: "SendReceipt",
  recipient: "customer@example.test",
  orderId: "A02",
  idempotencyKey: "receipt:A02:v1",
};
```

However, adding `idempotencyKey` to the type **does not make the operation idempotent**. The interpreter and receiving service must actually **store or check that key reliably**. Over an unreliable network, the service may execute the action while the caller misses the acknowledgment; retries then require conventions to prevent duplicating side effects.

### Error-Handling Boundary

An illustrative option uses an error union at the execution layer:

```ts
type ExecuteError = Readonly<{
  kind: "IO_FAILURE";
  commandKind: Command["kind"];
  cause: unknown;
}>;

type ExecuteResult =
  | Readonly<{ ok: true }>
  | Readonly<{ ok: false; error: ExecuteError }>;

async function executeSafely(
  command: Command,
  ports: Ports,
): Promise<ExecuteResult> {
  try {
    await executeCommand(command, ports);
    return { ok: true };
  } catch (cause) {
    return {
      ok: false,
      error: {
        kind: "IO_FAILURE",
        commandKind: command.kind,
        cause,
      },
    };
  }
}
```

This pattern surfaces failure on a single command explicitly, but **does not undo operations that already happened**. When exposing error data externally, avoid leaking `cause` which may hold sensitive details. Catching **every** exception can also hide programming bugs; a real system needs policies distinguishing expected failures from unexpected defects.

## 11. When a Later Step Depends on a Prior I/O Result

A `Command[]` list is a **static plan**: all parameters of every command are known at planning time. Not every business flow works like that.

For example: a profile must be created in the database first; the service returns a new `userId`; then a welcome message containing `userId` is sent. At planning time, `userId` is not yet known.

```text
Create user (I/O)
      |
      v
Receive userId from service
      |
      v
Use userId to build the next message
      |
      v
Send message (I/O)
```

A static list of commands cannot determine parameters for later steps on its own, unless:

- That data is supplied upfront or derivable during planning.
- The plan contains **result references/variables** and the interpreter knows how to bind them.
- We represent the program with a **dependent-step structure** (e.g., `bind`), or use an orchestration function that executes step by step and builds the next command from the result.

A simple, clear approach is letting the **imperative shell** orchestrate while keeping business computation pure:

```ts
type User = Readonly<{ id: string; name: string }>;

type UserPorts = Readonly<{
  createUser: (name: string) => Promise<User>;
  sendWelcome: (userId: string, message: string) => Promise<void>;
}>;

function makeWelcomeMessage(user: User): string {
  return "Hello " + user.name + ", account ID: " + user.id;
}

async function registerAndWelcome(
  name: string,
  ports: UserPorts,
): Promise<User> {
  const user = await ports.createUser(name);
  const message = makeWelcomeMessage(user); // Pure core.
  await ports.sendWelcome(user.id, message);
  return user;
}
```

Here, I/O port calls remain explicit at the boundary, while `makeWelcomeMessage` causes no side effects. Do not force every I/O-dependent workflow into a static `Command[]` if doing so complicates the model unnecessarily.

## 12. Task as a Deferred Function: Another Way to Describe Work

Instead of `{ kind: ... }` data, we can build **an unexecuted function**. In TypeScript:

```ts
type Task<A> = () => Promise<A>;

function mapTask<A, B>(
  task: Task<A>,
  transform: (value: A) => B,
): Task<B> {
  return async () => transform(await task());
}

function flatMapTask<A, B>(
  task: Task<A>,
  next: (value: A) => Task<B>,
): Task<B> {
  return async () => next(await task())();
}
```

These functions only **construct functions**. As long as the resulting `Task` is not called, neither `task` nor `next` executes through this pipeline:

```ts
const fetchNumber: Task<number> = async () => 21;
const doubled: Task<number> = mapTask(fetchNumber, (n) => n * 2);

const value = await doubled(); // 42
```

`mapTask` fits when the next step transforms the result into another value. `flatMapTask` fits when a **new Task** must be built from the previous step's result, such as a second step depending on a freshly read ID.

### Task Is Not the Same as a Command Data Tree

A `Task` is a **function value**. It can defer I/O, yet you generally cannot inspect inside it to ask "where will it send an email?" A structured command tree can be traversed, analyzed, or formatted into text, as long as the command type carries enough data.

Choose based on requirements:

| Requirement | More suitable approach |
| --- | --- |
| Need to **preview, inspect, serialize** the plan | Structured command data |
| Need to **defer** an I/O call and chain steps by results | `Task`/thunk or orchestration function |
| Multiple static independent steps with known data | `Command` list + interpreter |
| Next step depends on a prior I/O value | `Task` with `flatMap` or explicit orchestration |
| Need to swap config/dependencies at runtime | `ReaderTask` or passing `ports` into `Task` |

Every approach still needs rules for errors, cancellation, and resources. **Deferring a call does not by itself make running it multiple times safe.**

## 13. ReaderTask: Deferring I/O and Supplying Dependencies at Run Time

If a `Task` needs network access, a logger, or a repository, we can **pass dependencies at execution time**:

```ts
type ReaderTask<R, A> = (environment: R) => Promise<A>;

type Profile = Readonly<{ id: string; displayName: string }>;
type ProfilePorts = Readonly<{
  fetchProfile: (id: string) => Promise<Profile>;
}>;

function loadDisplayName(
  userId: string,
): ReaderTask<ProfilePorts, string> {
  return async (ports) => {
    const profile = await ports.fetchProfile(userId);
    return profile.displayName;
  };
}
```

Calling `loadDisplayName("u1")` only **constructs a computation** and does not invoke `fetchProfile` yet:

```ts
const job = loadDisplayName("u1"); // No I/O yet.

const fake: ProfilePorts = {
  fetchProfile: async (id) => ({ id, displayName: "An" }),
};

const name = await job(fake); // "An"; executed with fake ports.
```

The main point is **separating computation-building time from execution time**, and allowing different environments to be passed to the same computation. This pattern resembles **Reader** combined with **Task**; `R → Promise<A>` is a simple description rather than a full effect-tracking system.

A port method `fetchProfile` can be impure even if `ports` is marked `Readonly`. Unless implementations provide extra guarantees, purity here belongs to **building the `ReaderTask`**, not to invoking it.

## 14. Composing Commands by Laws Without Idolizing Monads

In functional models, `map` transforms the **result** of a computation; `flatMap`/`bind` uses the previous step's result to create the next step. Structures such as `Task`, `ReaderTask`, or a command-describing program type can support composition obeying corresponding laws.

For example:

```ts
function ofTask<A>(value: A): Task<A> {
  return async () => value;
}

const program: Task<string> = flatMapTask(
  ofTask(20),
  (n) => mapTask(ofTask(n + 2), String),
);

// await program() === "22"
```

At the pure semantic level, these operations relate to the three Monad laws:

1. **Left identity:** `flatMap(of(a), f)` is equivalent to `f(a)`.
2. **Right identity:** `flatMap(m, of)` is equivalent to `m`.
3. **Associativity:** how consecutive `flatMap` calls are parenthesized does not alter the computation's meaning.

These laws are reasoning tools, **not an automatic guarantee that side effects can be reordered or re-invoked arbitrarily**. When real I/O executes, logs, exception timing, retries, and resources can affect observable equivalence.

There is no need to implement a *Free Monad* or a heavy abstract effect system when you only have three I/O operations. A `Command` union and an explicit interpreter already deliver most of the benefits for testing and previewing. Increase abstraction only when driven by real needs and evidence that the added complexity pays off.

## 15. Data Representations Do Not Automatically Guarantee Immutability

A command may look like immutable data yet hold a reference to a mutable object. For example:

```ts
type MutableInvoice = { orderId: string; amountVnd: number };

const invoice: MutableInvoice = {
  orderId: "A03",
  amountVnd: 100_000,
};

const command = {
  kind: "SaveInvoice" as const,
  invoice,
};

invoice.amountVnd = 999_999;

// The plan now points to the new amount!
console.log(command.invoice.amountVnd); // 999999
```

If the goal is for **the plan to reflect state at planning time**, we must create a **data snapshot** or properly guaranteed immutable structure:

```ts
const originalForSnapshot: MutableInvoice = {
  orderId: "A03",
  amountVnd: 100_000,
};

const snapshot: Invoice = {
  orderId: originalForSnapshot.orderId,
  amountVnd: originalForSnapshot.amountVnd,
};

const stableCommand: Command = {
  kind: "SaveInvoice",
  invoice: snapshot,
};

originalForSnapshot.amountVnd = 999_999;
console.log(stableCommand.invoice.amountVnd); // 100000
```

In this simple example, two primitive fields were copied. For nested data, shallow copying is insufficient; design immutable structures, disciplined deep copies, or hold only IDs and define when data is re-read.

**`Readonly<T>` is only a shallow type constraint in TypeScript**; it does not freeze objects at runtime and does not stop another reference from mutating the object. When talking about "I/O as data," we must also consider **the stability of command data**.

## 16. Clocks, Random Numbers, and the External Environment

HTTP and files are not the only sources of effects. Reading the current time or generating random numbers also causes results to depend on more than explicit inputs.

Impure example:

```ts
function makeRequestId(): string {
  return "request-" + Date.now();
}
```

In a pure computation, we can **pass time or an ID already generated at the boundary**:

```ts
function buildAuditCommand(
  requestId: string,
  orderId: string,
): Command {
  return {
    kind: "Audit",
    message: "Request " + requestId + " for order " + orderId,
  };
}
```

`buildAuditCommand` does not need clock access. If the program needs unique or secure IDs, use a suitable ID-providing port at the boundary; that is the execution system's responsibility, not the string-concatenation example above.

When execution-time rather than planning-time timestamps are needed, a command can carry a **request to sample time at run time**, and the interpreter reads the clock. What matters is defining the **observation time** so two executions do not interpret the same plan differently.

## 17. Security and Command Execution Permissions

Data-based commands can be constructed from untrusted input. If an interpreter executes whatever is sent to it, it can open a severe attack surface. Therefore:

- **Define a closed command set:** a union type supporting only designed, controlled operations.
- **Validate data before creating or executing commands:** do not trust every value parsed from JSON just because it carries a TypeScript type annotation.
- **Check authorization at execution time:** user permissions can change between plan creation and execution.
- **Enforce resource bounds:** command counts, payload sizes, timeouts, and retry counts must be bounded.
- **Never build shell/SQL strings from untrusted text:** use appropriate APIs and parameterization.
- **Keep secrets out of serializable plans:** do not embed tokens, passwords, or access keys inside command objects for convenient logging.

If a system persists plans to run later, it must also verify **schema version**, data integrity, run-time permissions, and plan expiration rules. A command valid when created **is not implicitly authorized to run at any arbitrary future time**.

## 18. Computation, Orchestration, and State: Placing Responsibilities Right

This model can be summarized in three layers:

| Layer | Responsibility | Example |
| --- | --- | --- |
| **Pure rules** | Compute and validate data, construct plans | `planCheckout(order)` |
| **Action description** | Carry intent with parameters, unexecuted | `{ kind: "SaveInvoice", invoice }` |
| **Interpretation/orchestration** | Run I/O, manage errors, order, retries, resources | `executePlan(commands, ports)` |

This also clarifies **State** versus **I/O**:

- **State** can be modeled as a pure transformation `S → (A, S)`: returning a new state instead of mutating external state.
- **I/O** is an action interacting with the execution environment: network reads, file writes, sending emails, or external operations.
- A computation can **both perform a pure state update and produce an I/O description**. For example, a reducer takes order state and a user action, returning the new state alongside a list of commands to execute.

Reducer example:

```ts
type ScreenState = Readonly<{
  submitted: boolean;
  orderId: string;
}>;

type ScreenAction = Readonly<{ kind: "SUBMIT" }>;

type Transition = Readonly<{
  state: ScreenState;
  commands: readonly Command[];
}>;

function update(
  state: ScreenState,
  action: ScreenAction,
): Transition {
  if (action.kind !== "SUBMIT" || state.submitted) {
    return { state, commands: [] };
  }

  return {
    state: { ...state, submitted: true },
    commands: [{
      kind: "Audit",
      message: "Requested submit for order " + state.orderId,
    }],
  };
}
```

`update` can be tested purely; afterward, the outer system executes `commands`. **Do not interpret `submitted: true` in this example as proof that a network operation succeeded**: it only represents that a submission was requested in the UI model. If a "successfully persisted" state is needed, update it only when the interpreter returns actual success.

This connects **immutable data**, **pure state updates**, and **orchestrated effects**.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming `const p = sendEmail()` only describes I/O | Call may already have started sending | Use a thunk or command to defer |
| Assuming `Readonly<Command>` makes all payloads immutable | Nested references can still be mutated | Use snapshots or immutable data models |
| Assuming a command list is automatically a transaction | Earlier steps may have finished when later ones fail | Design transactions, outbox, or business compensation |
| Grouping dependent commands with `Promise.all` | Operations may run in the wrong order | Interpret sequentially when dependencies exist |
| Retrying payment/email commands without deduplication rules | Duplicated side effects | Use idempotency keys and real persistence checks |
| Running `dry run` while still calling some real services | Mutates data while user expects a preview | Use a pure preview interpreter, cleanly separated from execute |
| Wrapping every tiny function in `Task` or `Monad` | Harder to read and debug | Use abstractions only when they aid composition and testing |
| Creating commands from external data and trusting them blindly | Risk of unauthorized actions or corrupt data | Validate and authorize at the execution boundary |
| Logging full commands containing secrets | Data leaks | Filter sensitive fields and restrict log access |
| Confusing `Save` command with `Saved` event | Downstream systems think work succeeded prematurely | Emit completion events only after execution confirmation |
| Keeping a static plan for steps needing prior I/O results | Later step parameters are unknown | Use orchestration or `bind`-capable structures |
| Assuming a mock interpreter proves the real system works | Real connections and failures remain untested | Add integration tests for the real interpreter |

## 20. Self-Study Exercises

### Exercise 1 — Identifying Execution Timing

Given:

```ts
const taskA = sendEmail();
const taskB = () => sendEmail();
```

Which line has already called `sendEmail`? Which line only builds a value describing the computation?

**Answer:** `taskA` calls `sendEmail` as soon as the expression evaluates, so I/O can begin immediately. `taskB` only creates a thunk; the `sendEmail` call inside runs only when `taskB()` is invoked.

### Exercise 2 — Pure Command Planning

Write a function taking `orderId` and `amountVnd` and returning a `SaveInvoice` command without calling the storage port.

**Reference answer:**

```ts
function saveInvoiceCommand(
  orderId: string,
  amountVnd: number,
): Command {
  return {
    kind: "SaveInvoice",
    invoice: { orderId, amountVnd },
  };
}
```

The function only constructs an object and performs no I/O. Inputs must be validated per the caller's contract.

### Exercise 3 — Fake Interpreter

Suppose `commands = [SaveInvoice, SendReceipt]`. You want to test execution order without sending real emails. What is the right approach?

**Answer:** Supply fake `Ports` whose functions push command names into a `calls` array; call `executePlan` with those ports; then compare `calls` against the expected order. Do not pass real email ports in pure unit tests.

### Exercise 4 — Why Is a Static Command List Insufficient?

A request starts with `CreateUser`, which returns a database-generated ID, and must then send a message containing that ID. Can a pre-built static plan fill in the ID on its own?

**Answer:** No, if the ID only appears after I/O and the plan has no result-referencing mechanism. You need an interpreter that binds results, a program structure supporting `bind`, or an orchestration layer that runs the first step and then builds the next.

### Exercise 5 — Partial Failure

`SaveInvoice` succeeds, but `SendReceipt` fails. Does a sequential `executePlan` call automatically roll back the save operation?

**Answer:** No. `await` only enforces execution order; it does not create a transaction. The system must define appropriate compensation, outbox, retry, or manual recovery mechanisms.

### Exercise 6 — Is `Readonly` Enough?

A command holds a reference to an invoice object, and elsewhere code mutates the amount on the original object. Does the plan still keep the amount from creation time?

**Answer:** Not guaranteed; the reference can observe the mutated value. Type-level `Readonly` does not freeze at runtime. Use snapshots and appropriate immutable structures, especially with nested data.

### Exercise 7 — Distinguishing `Task` from `Command`

Given `const job = () => fetchProfile("u1")` and `const cmd = { kind: "ReadProfile", id: "u1" }`. Which lets you inspect the operation kind directly without running code, and which is a deferred function?

**Answer:** `cmd` is command data with `kind` and `id` fields, so its structure can be inspected. `job` is a deferred function—to execute it you invoke it; its body is not structured data for an interpreter to analyze arbitrarily.

### Exercise 8 — Safe Retries

A payment command may have succeeded at the payment gateway, but the response was lost. Should you immediately retry a fresh command with no stable identifier?

**Answer:** No. Risk of double-charging. An idempotency contract or payment-gateway status reconciliation mechanism is required. Putting `idempotencyKey` into command data alone is insufficient if the executing service does not enforce it.

### Exercise 9 — Choosing the Simple Way

A small script reads a file and prints the line count; there is no need to persist plans, replay, or swap interpreters. Should you build a general `Command` suite and `Free Monad`?

**Answer hint:** Usually no. A function with an injected file-reader port or a small shell is already clear enough. Abstraction should solve real needs, not be an end in itself.

## 21. Takeaways

**Describing I/O operations as data before execution** separates **intent** from **completed effects**. The pure core produces plans, while an interpreter at the application boundary decides when and how to invoke real services. This separation supports network-free testing, previews, and clear error responsibility.

Structured command data works well when you need to **inspect, analyze, or store plans**; `Task`/thunks fit when you need to **defer and compose computations**, especially when later steps depend on prior step results. Yet neither model automatically guarantees idempotency, transactions, deep immutability, security, cancellation, or proper retries. Keep business decisions as pure and explicit as possible, while treating I/O execution as a **boundary with its own contracts** for ordering, errors, resources, and permissions.
