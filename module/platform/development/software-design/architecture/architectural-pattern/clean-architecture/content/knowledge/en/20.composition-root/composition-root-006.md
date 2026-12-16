# Managing Scope, Thread Safety, and Dependency Lifecycles

An order-management API handles many concurrent requests. The application has an `OrderRepository` reading the database, a `CurrentActor` holding user identity, a `Clock` providing time, an `HttpClient` calling shipping carriers, and a `UnitOfWork` managing transactions. If the composition root registers all of these dependencies as **singletons**, customer A's request can overwrite customer B's `CurrentActor`; the repository can hold onto a closed transaction session; an HTTP client can be disposed while another request is still using it.

Conversely, if the application constructs every dependency fresh on every request, it may create hundreds of unnecessary connection pools, HTTP connection handlers, caches, and background services. Both extremes stem from one unanswered question: **over what scope is each dependency shared, is it safe for concurrent use, and who is responsible for ending its lifecycle?**

In **Clean Architecture**, the composition root is where concrete implementations are wired into application ports and their lifecycles are managed. Domain/application need only capabilities such as `OrderRepository`, `Clock`, or `PaymentGateway`; the composition root and infrastructure decide which instances are shared, which are created per request/transaction, and when resources are released. These decisions must obey the **Dependency Rule**: dependencies point inward, and frameworks/DI containers are outer implementation details.

This lesson belongs to the **Composition Root** chapter of the Clean Architecture module: separating business policy from UI, databases, and frameworks; designing entities, use cases, boundaries, adapters, composition roots, and dependency tests. The lesson focuses on **scope, thread safety, and lifecycle** of dependencies in concurrent applications and background workers.

After this lesson, you will be able to:

- Distinguish **transient**, **scoped**, **singleton/application-scoped**, and **per-operation/per-transaction** lifetimes by usage semantics.
- Choose lifetimes based on real resource lifecycles rather than habit.
- Identify **stateless/immutable** dependencies that can be shared versus mutable per-request/job state that must be isolated.
- Explain thread safety in both multi-threaded runtimes and event loops with async interleaving.
- Avoid **captive dependencies**, service locators, ambient mutable contexts, and improperly shared transaction sessions.
- Build an explicit composition root, validate the object graph, and own shutdown/disposal.
- Create dedicated scopes for HTTP requests, messages/jobs, transactions, and periodic tasks.
- Design caches, HTTP clients, DB pools, repositories, clocks, and actor contexts with appropriate lifetimes.
- Test cross-request isolation, disposal, concurrency, cancellation, retries, and graceful shutdown.

## 1. Lifetime Is Part of the Runtime Contract

Every dependency raises three crucial questions:

1. **Who creates it?** Constructor, DI container, factory, request adapter, or transaction host?
2. **Who shares it?** A single method, a request, a transaction, a process, or multiple processes?
3. **Who terminates it?** Caller, scope owner, application host, pool manager, or no one (pure object holding no resources)?

Without clear answers, applications easily suffer connection leaks, race conditions, cross-user data leaks, prematurely disposed objects, or duplicate resource creation.

### 1.1. Common Lifetimes

| Lifetime | Meaning | Usually suitable examples | What to avoid |
| --- | --- | --- | --- |
| **Transient** | Creates a new instance each time resolved/requested from the container. | Pure mappers, stateless validators, small formatters. | Making heavy resources transient without clear ownership/disposal. |
| **Scoped** | One instance within a defined scope; resolves inside that scope share the same instance. | Request contexts, stateful request handlers, transaction-bound repositories. | Capturing a scoped object inside a longer-lived singleton. |
| **Singleton / application-scoped** | One instance per application container/process. | Immutable config, thread-safe HTTP clients, DB connection pools, stateless services. | Storing current user, current transaction, or mutable per-request data. |
| **Per-operation** | Created for a specific use-case/job execution, not necessarily a DI scope. | Idempotency contexts, operation correlation, batch execution state. | Sharing state between two calls to the same interactor. |
| **Per-transaction** | Lives strictly within one database transaction/session. | Connection clients, transaction-scoped repositories, transaction locks/contexts. | Escaping the callback or being reused by another request. |

These names represent **common lifetime models**, not a mandatory standard across all DI containers. One container might call scoped "request-scoped," "lifetime scope," or "child container." Read your framework's contract and verify actual behavior.

### 1.2. Lifetime Does Not Mean "How Many Classes"

Two instances of the same class can have different lifetimes:

- An `OrderRepository` holding no mutable state and taking a shared pool can be application-scoped.
- An `OrderRepository` holding a `SqlTransactionClient` for one transaction must live within transaction scope.
- An `OrderRepository` holding a mutable `CurrentActor` for one request would, if designed that way, need to be at least request-scoped—though passing the actor per invocation and keeping the repository stateless is usually far better.

Never decide lifetimes solely by suffixes like `Repository`, `Service`, `Manager`, or `Provider`. Inspect **state, resources, concurrency, and ownership**.

## 2. Lifetime and Thread Safety Are Two Different Axes

A singleton dependency is not automatically thread-safe; a scoped dependency is not automatically safe either. Lifetime specifies **how long an instance is shared**, whereas thread safety specifies **whether multiple concurrent executions can access it while preserving invariants**.

| Lifetime | Concurrency safety |
| --- | --- |
| Transient | Can still be shared if a caller stores and passes the same instance into multiple tasks. |
| Scoped | Multiple tasks within the same request scope may access it concurrently. |
| Singleton | Typically accessed concurrently by many requests/threads; must be immutable or thread-safe. |

Examples:

| Dependency | Lifetime | Thread/concurrency safety | Why |
| --- | --- | --- | --- |
| Immutable `RuntimeConfig` | Singleton | Safe to share if no nested mutable fields are exposed. | Read by many, mutated by none. |
| `pg.Pool` | Application-scoped | Driver pool is designed for concurrent acquisition per driver contract. | Manages multiple connections. |
| A `PoolClient` inside a transaction | Per-transaction | Do not share across requests/transactions; concurrent commands on one client must obey driver contract. | Session carries transaction state. |
| `CurrentActor` of a request | Request-scoped or invocation value | Do not share with other requests. | Differs per user. |
| Stateless `DateFormatter` | Singleton/transient | Can be shared if implementation is truly stateless/thread-safe. | Stores no mutable results. |
| Unsynchronized mutable `Array` cache | Singleton | Unsafe if multiple executions update it. | Races, lost updates, partial reads. |
| Mutating `Order` entity | Per-use-case/per-aggregate operation | Never share across concurrent commands. | Holds mutable business state. |

### 2.1. Event-Loop JavaScript Still Suffers Race Conditions

"Node.js runs on one JavaScript thread" does not mean async blocks execute atomically. Two requests can **interleave across `await`**:

~~~ts
class UnsafeCurrentActor {
  currentCustomerId = "";

  async loadOrders(customerId: string) {
    this.currentCustomerId = customerId;
    await someAsyncOperation();
    return repository.findByCustomer(this.currentCustomerId);
  }
}
~~~

A possible execution schedule:

~~~text
Request A: currentCustomerId = "CUSTOMER-A"
Request A: await ...
Request B: currentCustomerId = "CUSTOMER-B"
Request B: await ...
Request A: resumes → reads "CUSTOMER-B"
~~~

Request A can end up querying B's orders. This is a race condition even without two JavaScript instructions executing simultaneously on the event loop. In multi-threaded environments, worker threads, or multi-process deployments, memory visibility, shared memory, and process isolation also apply.

**Rule:** per-request/actor/operation data should be passed explicitly in invocation inputs/contexts, never stored in mutable singleton fields.

### 2.2. Immutability Reduces the Need for Locking

An immutable config object, a stateless formatter, or an adapter holding only a reference to a thread-safe pool is far easier to share than an object full of mutable fields. Note that `Object.freeze()` in JavaScript is shallow; it does not make a nested `Map`, client, or resource thread-safe.

Never conclude "TypeScript `readonly` means runtime immutable." TypeScript `readonly` is primarily a compile-time check; an aliased reference elsewhere can still mutate the underlying object.

## 3. The Composition Root Decides the Object Graph and Ownership

The composition root is the **assembly point**: it instantiates concrete infrastructure, injects it into application, and builds inbound adapters. It is not a place for business policies, and must not turn into a service locator for classes to look up dependencies on their own.

~~~mermaid
flowchart TB
  subgraph BOOT["Composition Root / Application Host"]
    CFG["Validated Runtime Config"]
    FACTORY["Infrastructure Factories"]
    CONTAINER["DI Container / Explicit Wiring"]
    LIFECYCLE["Start / Stop / Dispose"]
  end
  subgraph SHARED["Application-scoped"]
    POOL["DB Pool"]
    HTTP["HTTP Client"]
    CLOCK["Clock"]
    READER["Stateless SQL Adapter"]
  end
  subgraph REQUEST["Request Scope"]
    AUTH["Verified Actor"]
    CTRL["HTTP Controller"]
    UC["Use Case Instance / Invocation"]
  end
  subgraph TX["Transaction Scope"]
    SESSION["Pinned DB Session"]
    REPO["Transaction-bound Repository"]
  end
  CFG --> FACTORY
  FACTORY --> CONTAINER
  CONTAINER --> POOL
  CONTAINER --> HTTP
  CONTAINER --> CLOCK
  CONTAINER --> READER
  CONTAINER --> CTRL
  CTRL --> AUTH
  CTRL --> UC
  UC --> READER
  UC --> SESSION
  SESSION --> REPO
  LIFECYCLE --> POOL
  LIFECYCLE --> HTTP
~~~

This diagram is a conceptual model. In a simple read-only app, the use case needs no transaction scope; in a command requiring multiple atomic writes, the transaction host creates a dedicated scope. A DI container is only one way to perform wiring; explicit constructor injection is equally valid.

### 3.1. Explicit Wiring Makes Lifetimes Visible

~~~ts
// infrastructure/bootstrap/build-application.ts
const config = loadRuntimeConfig(environment);
const pool = createOrdersPool(config.database);
const httpClient = createHttpClient(config.http);
const clock = new SystemClock();

const orderReader = new PgOrderSummaryReader(pool);
const listOrders = new ListMyOrders(orderReader);

const verifier = new JwtActorVerifier(config.auth);
const server = createHttpServer({
  listOrders,
  verifier,
});

return {
  server,
  async stop() {
    await server.stopAcceptingAndDrain();
    await pool.end();
    await httpClient.close();
  },
};
~~~

This example shows:

- Config is validated before creating dependencies.
- Pool and HTTP client are created once per application host.
- The stateless adapter receives the pool via constructor.
- The use case receives an application port, not the pool.
- The host retains ownership to close resources on shutdown.

`SystemClock` is a pure object; it can be created once or use another stateless implementation. Do not force every dependency into a DI container if explicit constructor wiring is already clear.

### 3.2. Composition Root Is Not a Service Locator

Wrong:

~~~ts
class ListMyOrders {
  async execute(input: Input) {
    const reader = GlobalContainer.resolve("OrderSummaryReader");
    return reader.read(input);
  }
}
~~~

Letting the use case query a global container **hides dependencies from its constructor and contract**, forces unit tests to configure a container, and couples application to DI mechanics. Better:

~~~ts
class ListMyOrders {
  constructor(private readonly reader: OrderSummaryReader) {}
}
~~~

The composition root resolves the concrete `OrderSummaryReader` and injects it. A container may be used in the **composition root**, never as an arbitrary lookup API inside domain/application.

## 4. Dependency Lifetimes by Practical Scope

### 4.1. Application/Process Scope

Use for objects that:

- Are created once and reused across the process.
- Hold no state tied to a specific request.
- Are thread-safe/concurrency-safe by contract or properly synchronized.
- Have one clear owner for disposal/shutdown if they hold resources.

Examples: immutable config, DB pools, stateless SQL adapters, shared HTTP clients, clocks, metrics exporters.

**Application-scoped does not mean immortal.** It lives for the lifetime of an application host/process; when the host stops, the owner must close resources.

### 4.2. Request Scope

Each HTTP request may have:

- Correlation/request ID.
- Verified actor and tenant context.
- Request-local DataLoader/cache.
- Certain short-lived stateful handlers.
- Request cancellation/deadline.

Not every use case must be instantiated fresh per request. A stateless interactor can be a singleton; **inputs and actors are still passed separately per `execute` call**. Request scope is useful when a group of adapters genuinely shares a request context, not an excuse to store actors in globals.

### 4.3. Transaction Scope

A transaction scope typically comprises:

- One pinned DB connection/client.
- Scoped repositories sharing that session.
- Transaction metadata/isolation/cancellation.
- A lifecycle ending at commit/rollback.

Never let a transaction-scoped repository outlive the transaction. Never return a session or ORM transaction client in an output DTO. Never share one transaction client across two requests.

### 4.4. Job/Message Scope

Background workers have no HTTP requests, yet each job still has an **execution scope**:

- Job ID, verified tenant/service actor.
- Idempotency key and retry attempt.
- Repositories/gateways needed for the job.
- Transaction scope when updating state + outbox.

Creating a scope for **each message/job** prevents state leaking between jobs. A singleton worker host can run many jobs concurrently if its handlers and dependencies are thread-safe; scoping does not imply sequential processing.

### 4.5. Transient Scope

Transient fits pure mappers/validators, yet if a transient object implements `IDisposable`/`AsyncDisposable` or holds native handles, the DI container/caller must know **who owns and disposes it**. Creating a fresh object per resolve does not by itself prevent leaks.

## 5. Captive Dependency: Short-Lived Dependency Held by a Long-Lived Object

A **captive dependency** occurs when a long-lived object retains a reference to a shorter-lived object, "capturing" the short-lived object and reusing it outside its valid scope.

~~~ts
// Incorrect lifetimes.
class SingletonOrderService {
  constructor(
    private readonly requestContext: RequestContext,
    private readonly transactionRepository: TxOrderRepository,
  ) {}
}
~~~

If `SingletonOrderService` is constructed once:

- The first request's `RequestContext` may be reused for subsequent requests.
- `TxOrderRepository` may retain a committed/released transaction client.
- The DI container's scoping loses effect because the dependency escaped.

### 5.1. Fixes

**Option 1: pass data per invocation**

~~~ts
class ListMyOrders {
  constructor(private readonly reader: OrderSummaryReader) {}

  execute(input: { actor: VerifiedActor; limit: number }) {
    return this.reader.readForCustomer({
      tenantId: input.actor.tenantId,
      customerId: input.actor.customerId,
      limit: input.limit,
    });
  }
}
~~~

The interactor can be shared if stateless; the actor belongs to the invocation.

**Option 2: create transaction scope inside the operation**

~~~ts
class ReserveOrder {
  constructor(private readonly uow: ReservationUnitOfWork) {}

  execute(input: ReserveInput) {
    return this.uow.run(async (tx) => {
      // tx and repositories live strictly within the transaction callback.
      return reserveUsing(tx, input);
    });
  }
}
~~~

An application-scoped UoW can be stateless and allocate a fresh transaction client per `run()`. Scoped repositories exist only inside the callback.

**Option 3: use a factory / scope factory**

A singleton may hold a thread-safe factory to create scoped objects at the right moment rather than holding the scoped object itself. Still, the factory must not become an arbitrary service locator; its signature should express scope and ownership.

### 5.2. Container Validation

Some DI containers detect singletons depending on scoped services when validating the object graph. Enable scope/lifetime validation if your framework supports it. However, containers cannot catch every case:

- A singleton storing request data in a static field.
- An object capturing a scoped dependency via callback/closure and retaining it.
- A transaction client captured inside a background task.
- A singleton cache storing per-tenant results without the tenant in the key.

Therefore, static review, architecture tests, and concurrency tests are all necessary.

## 6. Dependency Thread Safety: State Patterns and How to Handle Them

### 6.1. Stateless

An adapter that takes input, calls ports/drivers, and returns output without storing invocation data in fields:

~~~ts
class PgOrderReader implements OrderSummaryReader {
  constructor(private readonly pool: Pool) {}

  async readForCustomer(query: OrderSummaryQuery) {
    const result = await this.pool.query(SQL, [
      query.tenantId,
      query.customerId,
      query.limit,
    ]);
    return result.rows.map(mapOrder);
  }
}
~~~

If the driver pool supports concurrent queries, the adapter can be shared. It must never add `this.currentTenant = query.tenantId`.

### 6.2. Immutable Shared State

Runtime configuration, immutable routing tables, or policy snapshots can be shared. When updates are required, construct a **new snapshot** and swap the reference using runtime-appropriate atomic/safe mechanisms rather than mutating fields mid-read.

### 6.3. Mutable Shared State

Caches, counters, in-memory queues, and rate limiters can be shared but require:

- Platform-appropriate synchronization/atomic operations.
- Keys scoped by tenant/user whenever data depends on permissions.
- TTL/invalidation and memory bounds.
- Awareness of multi-process/multi-instance deployments (in-memory locks do not synchronize across processes).

Never use a singleton `Map` as the source of truth for inventory or balances in a multi-instance application without an appropriate consistency protocol.

### 6.4. Per-Request Mutable State

Request-specific context should be a fresh per-request object or immutable values passed through functions. Never put `currentUser`, `currentLocale`, or `currentTenant` in a singleton.

If a framework offers `AsyncLocalStorage`/ambient context, it can help propagate correlation IDs to loggers, provided you understand:

- Context propagation across Promises, callbacks, and worker boundaries.
- Context does not authenticate an actor by itself.
- Never forward context into background jobs as a trusted credential without verification.
- Never retain references to the request scope after the request completes.
- Use ambient context for appropriate metadata, never to replace dependency injection and input contracts.

### 6.5. Synchronization Is Not a Cure-All for Bad Lifetimes

You could wrap a mutex around a mutable singleton, yet that does not make request A's transaction client valid for request B. Before adding a lock, ask whether the state ought to be shared at all or scoped instead. **Isolating state to the right lifetime is usually simpler and safer than synchronizing unnecessarily shared state.**

## 7. DB Pools and Transaction Clients Have Different Lifetimes

This is a common source of confusion:

| Object | Lifetime | Shared? | Owner |
| --- | --- | --- | --- |
| `Pool` | Application/process | Multiple requests can acquire concurrently per driver contract. | Composition root / application host. |
| `PoolClient` for a query/transaction | Operation/transaction | Never shared across other requests. | Adapter / transaction host. |
| `TxOrderRepository` holding `PoolClient` | Transaction scope | Used only inside that transaction. | UoW callback. |
| `PgOrderSummaryReader` holding `Pool` | Application scope if stateless | Can be used concurrently. | Composition root. |

A thread-safe pool does not make individual connections/sessions from that pool safe to share arbitrarily across multiple transactions. The pool manages allocation; the transaction host manages **one pinned session** for the duration of the transaction.

### 7.1. Transaction Scope Example

~~~ts
interface TransactionScope {
  readonly orders: TxOrderRepository;
  readonly inventory: TxInventoryRepository;
}

interface UnitOfWork {
  run<T>(work: (scope: TransactionScope) => Promise<T>): Promise<T>;
}

class PgUnitOfWork implements UnitOfWork {
  constructor(private readonly pool: Pool) {}

  async run<T>(
    work: (scope: TransactionScope) => Promise<T>,
  ): Promise<T> {
    const client = await this.pool.connect();
    try {
      await client.query("BEGIN");
      const scope = createScopedRepositories(client);
      const result = await work(scope);
      await client.query("COMMIT");
      return result; // Return only after commit.
    } catch (error) {
      try {
        await client.query("ROLLBACK");
      } catch {
        // Safely record rollback failure/unknown outcome.
      }
      throw error;
    } finally {
      client.release();
    }
  }
}
~~~

This is a **teaching skeleton**; a production implementation must distinguish `BEGIN`/statement/`COMMIT`/`ROLLBACK` errors, especially uncertain commit states when an ACK is lost. Yet the key lifetimes are clear: the pool is shared; the client, scope, and repositories are created inside `run()` and end in `finally`.

### 7.2. Never Let the Scope Escape the Callback

Wrong:

~~~ts
let savedScope: TransactionScope | undefined;
await uow.run(async (tx) => {
  savedScope = tx;
});
await savedScope!.orders.findById("O-1"); // Session is already closed.
~~~

Never return `TransactionScope` from a use case, store it in a singleton, or spawn fire-and-forget Promises using `tx` after the callback resolves. Every operation inside the transaction must be `await`ed before the callback finishes.

## 8. HTTP Request Scope and Application Service Scope

A request typically flows through authentication middleware, controller, use case, repository, and presenter. Not all of them need to be instantiated fresh:

~~~mermaid
sequenceDiagram
  participant HOST as Application Host
  participant SCOPE as Request Scope
  participant AUTH as Auth Adapter
  participant UC as Use Case
  participant READER as Shared SQL Adapter
  participant POOL as Shared DB Pool
  HOST->>SCOPE: create scope for request A
  SCOPE->>AUTH: verify credential
  AUTH-->>SCOPE: VerifiedActor A
  SCOPE->>UC: execute(input + actor A)
  UC->>READER: readForCustomer(query A)
  READER->>POOL: acquire/query/release
  POOL-->>READER: rows
  READER-->>UC: projection
  UC-->>SCOPE: result A
  SCOPE-->>HOST: dispose request scope
~~~

The request scope holds request context; the SQL adapter and pool can be shared dependencies. When the request finishes, only resources **genuinely belonging to the request** are disposed; never dispose the shared pool inside middleware.

### 8.1. Keep Request Context Small

~~~ts
export type RequestContext = Readonly<{
  requestId: string;
  actor: VerifiedActor;
  locale: string;
}>;
~~~

Never stuff `Pool`, `RuntimeConfig`, all of `process.env`, raw bearer tokens, or transaction clients into `RequestContext`. It holds verified/normalized invocation data, not a grab-bag of all dependencies.

### 8.2. Can a Singleton Use Case Serve Multiple Requests?

Yes, **if it is stateless and the dependencies it holds support concurrent use**:

~~~ts
const useCase = new ListMyOrders(sharedReader);

await Promise.all([
  useCase.execute({ actor: actorA, limit: 20 }),
  useCase.execute({ actor: actorB, limit: 20 }),
]);
~~~

Safety depends on:

- The interactor not writing the actor into a field.
- `sharedReader` not storing the current tenant/user.
- The pool/driver supporting concurrency per contract.
- Each request having separate query params bound safely.
- Outputs not being stored in shared mutable state.

Registering the use case as transient or scoped in a DI container can also be valid, yet it will not fix mutable state inside **`sharedReader`**. Audit the entire object graph, not just the lifetime of the top-level class.

## 9. Background Job and Message Consumer Scope

A singleton worker may process dozens of messages concurrently. If the worker stores `CurrentJob`, `TenantId`, or a transaction repository in fields, two messages can mix up contexts.

### 9.1. Create an Execution Scope per Message

~~~ts
interface JobScopeFactory {
  create(): Promise<{
    readonly listOrders: ListMyOrdersInputBoundary;
    readonly reserveOrder: ReserveOrderJobInputBoundary;
    dispose(): Promise<void>;
  }>;
}

interface ReserveOrderJobInputBoundary {
  execute(input: {
    actor: VerifiedActor;
    orderId: string;
  }): Promise<unknown>;
}

type OrderMessage = Readonly<{
  orderId: string;
  tenantId: string;
  producerIdentity: string;
}>;

class OrderMessageHandler {
  constructor(private readonly scopes: JobScopeFactory) {}

  async handle(message: OrderMessage): Promise<void> {
    const scope = await this.scopes.create();
    try {
      const actor = verifyServiceOrTenantActor(message);
      await scope.reserveOrder.execute({
        actor,
        orderId: message.orderId,
      });
    } finally {
      await scope.dispose();
    }
  }
}
~~~

`JobScopeFactory` is an illustrative outer-ring abstraction. In practice, a scope can be created via a DI container child scope, explicit factory, or transaction host. What matters:

- Each message gets its own context/actor.
- Every request/job-bound repository/handler lives inside that scope.
- The scope is disposed even when the handler throws.
- The worker host shares only dependencies designed for concurrent use.

### 9.2. Message Retries Create a New Invocation, Never Reusing an Old Transaction

If a job fails and the broker redelivers it, the new attempt needs a **new scope**. Never retain the `PoolClient`/transaction from the prior attempt; the old transaction must already be rolled back or classified. The idempotency key and attempt number travel in the message context, while a fresh transaction session is created for the attempt.

A retry might execute on a different process; an old process's in-memory cache/lock is not cross-instance deduplication. Use unique constraints, an idempotency store, or appropriate broker mechanisms.

### 9.3. Jobs Must Not Trust Tenant Claims from Unverified Messages

A message queue is an input boundary just like HTTP. Producer authentication, broker signatures/ACLs, schemas, tenant claims, and service-to-service permissions must be verified per architecture. A `tenantId` in JSON does not automatically make a trusted actor. After verification, the worker constructs a dedicated actor/service context, and the use case still applies business policy.

## 10. DI Containers and the Captive Dependency Rule

A DI container can manage transient/scoped/singleton registrations, yet **registration syntax does not replace lifetime design**.

### 10.1. Lifetime Registration Example (.NET-Style Illustration)

~~~csharp
// Composition root / Program.cs
services.AddSingleton<IRuntimeConfig>(runtimeConfig);
services.AddSingleton<NpgsqlDataSource>(dataSource);
services.AddSingleton<IOrderSummaryReader, PgOrderSummaryReader>();

services.AddScoped<IRequestContext, RequestContext>();
services.AddScoped<IOrderRequestHandler, OrderRequestHandler>();

services.AddTransient<IOrderSummaryMapper, OrderSummaryMapper>();
~~~

This follows one specific DI container's syntax to illustrate lifetimes, not a requirement to use .NET. `NpgsqlDataSource` is designed to be shared per driver contract; `IOrderSummaryReader` must be stateless if singleton; `IRequestContext` belongs to request scope; pure mappers can be transient.

### 10.2. The Container Should Catch Singletons Holding Scoped Services

A dangerous registration:

~~~csharp
services.AddSingleton<OrderRequestHandler>();
services.AddScoped<IRequestContext, RequestContext>();
~~~

If the singleton's constructor accepts `IRequestContext`, the first scope's context object may be held for the process lifetime, or the container will refuse to resolve when scope validation is enabled. Fixes:

- Make the handler scoped if it genuinely needs request context.
- Better yet, pass `RequestContext`/actor as a method input and keep the handler stateless if appropriate.
- If a background service must create scopes, inject `IServiceScopeFactory`, create a scope per job, and dispose it after processing.

### 10.3. Do Not Inject `IServiceProvider` Everywhere

A service accepting `IServiceProvider` and resolving arbitrarily:

~~~csharp
public sealed class OrderService(IServiceProvider provider)
{
    public async Task Handle()
    {
        var repository = provider.GetRequiredService<IOrderRepository>();
        // ...
    }
}
~~~

is using a disguised service locator. Dependencies disappear from the constructor, scope validation struggles to catch improper resolves, and unit tests must build a container. Inject `IOrderRepository` or a factory with a concrete contract instead.

`IServiceScopeFactory`/child-scope factories can be valid at the **host/worker boundary**, where that boundary owns creating and disposing scopes. Never pass a generic service provider into entities or interactors.

### 10.4. Scope Nesting Does Not Automatically Create Transaction Nesting

Creating a child DI scope does not open a database transaction. Similarly, opening a transaction does not create an HTTP request scope. **DI scope and transaction scope are two distinct concepts**; a transaction can live inside a request scope, but each has its own owner and cleanup.

## 11. Caches and Singletons: Tenant Isolation, Invalidation, Consistency

Caches are commonly registered as singletons to be shared and reduce I/O. That makes the cache a dependency with **mutable state accessed by many requests**, requiring well-defined keys, permissions, TTL, and invalidation.

### 11.1. Cache Keys Must Include Every Dimension Affecting the Result

Wrong:

~~~ts
const key = "orders:" + customerId;
~~~

If data varies by tenant, role, locale, or policy version, that key can return someone else's data. An illustrative key:

~~~ts
const key = [
  "order-summary",
  tenantId,
  customerId,
  permissionVersion,
  pageCursor ?? "first",
].join(":");
~~~

Include every dimension that actually affects the output; avoid raw PII in cache keys/logs. If the cache is a shared distributed store, configure appropriate namespaces, ACLs, and TTLs.

### 11.2. Caching Does Not Replace Authorization

The use case still authenticates the actor and checks permissions before reading the cache. A cache hit does not prove the current user is authorized to view cached data. If permissions are revoked, invalidation/versioning or a TTL aligned with security requirements is necessary.

### 11.3. A Thread-Safe Cache Can Still Be Business-Wrong

A perfectly locked cache using a key missing `tenantId` still leaks data across users. A structurally safe `Map` does not guarantee up-to-date versions or consistency across processes. **Thread safety protects memory access; authorization and consistency protect data meaning.**

### 11.4. Single-Flight and Stampedes

On simultaneous cache misses, many requests might hit the DB/API together. A single-flight mechanism can coalesce requests for the same key into one computation. Still:

- Keys must still include appropriate tenant/authorization scopes.
- In-flight Promises need timeout/cancellation policies.
- Never cache error results indefinitely.
- One caller canceling should not necessarily cancel a computation shared with other callers.
- In-memory coalescing merges only within one process, not across instances.

## 12. HTTP Clients, Message Producers, and Shared Resources

### 12.1. HTTP Clients Are Usually Application-Scoped

An HTTP client/pool can manage keep-alive, TLS sessions, socket pools, and DNS behavior. Creating a new one per request forfeits pooling and increases socket churn. Share it if the library guarantees thread/concurrency safety, and never store mutable per-request headers on a global client.

Wrong:

~~~ts
sharedHttpClient.defaults.headers.Authorization =
  "Bearer " + currentUserToken;
await sharedHttpClient.get("/profile");
~~~

Two requests can overwrite each other's headers. Use per-invocation headers/options instead:

~~~ts
await sharedHttpClient.get("/profile", {
  headers: { Authorization: "Bearer " + tokenForThisCall },
});
~~~

Still avoid logging tokens; when calling partners with service credentials, let the adapter/gateway supply the appropriate credential. Never store end-user tokens on a singleton HTTP client.

### 12.2. Message Producers and Consumers

A producer client can be application-scoped if the driver supports sharing; each message payload and correlation ID is invocation data. A consumer worker can be application-scoped while each handler/job scope remains isolated. If a producer/consumer has `close()` or async disposal, the composition root/host owns it.

### 12.3. Loggers, Metrics, and Tracing

Loggers and metrics exporters are typically shared. Request IDs, actor IDs, tenant metadata, and span contexts must be passed/propagated per invocation. Avoid storing `currentRequestId` in a singleton field. Never attach raw secrets/tokens/PII to structured logs merely because the logger is shared.

## 13. Resource Disposal and Graceful Shutdown

Every proper lifetime must have an **end**. Pure objects holding no resources rarely need disposal; connection pools, sockets, timers, consumers, file handles, and background tasks require explicit lifecycles.

### 13.1. Who Disposes a Dependency?

| Resource | Typical owner | When it ends |
| --- | --- | --- |
| DI request scope | HTTP host/framework | After response/exception and middleware finish. |
| Transaction client | Transaction/UoW adapter | After commit/rollback, including errors. |
| DB pool/data source | Composition root / application host | After stopping ingress and draining. |
| HTTP client/socket handler | Application host or gateway factory | After in-flight requests finish. |
| Background consumer | Worker host | After stopping polling and settling ACKs per policy. |
| Timer/periodic task | Hosted service / application host | After cancellation and awaiting task completion. |
| Pure transient object | No disposer needed. | When unreachable / GC'd. |

Never dispose a dependency **just because you used it** if you do not own it. For example, a controller must never call `pool.end()` after each request when the application host owns the pool.

### 13.2. Ordered Graceful Shutdown

~~~mermaid
flowchart TD
  A["Receive SIGTERM / stop signal"] --> B["Mark app stopping"]
  B --> C["Stop accepting new HTTP requests"]
  C --> D["Stop polling new jobs"]
  D --> E["Drain in-flight requests and jobs"]
  E --> F["Finish or rollback active transactions"]
  F --> G["Close consumers / producers / HTTP clients"]
  G --> H["Close DB pools and other shared resources"]
  H --> I["Exit process"]
~~~

Exact ordering depends on the application; workers may need to stop accepting jobs before draining. A transaction mid-commit may enter an uncertain state if the process is killed; never claim everything rolled back purely because shutdown ran. Set deadlines and design reconciliation/idempotency for critical commands.

### 13.3. Cancellation Tokens Do Not Automatically Roll Back Everything

Request aborts can propagate cancellation signals to queries/network calls if the driver supports it. However, cancellation:

- Can arrive after the DB already committed.
- May stop only the caller from waiting without halting server-side execution.
- Can require running rollback/cleanup in `finally`.
- Must not be forwarded to a shared computation/cache fill if one caller cancels while other callers remain.

Define explicit semantics: **canceling before writes start**, **canceling mid-transaction**, and **canceling during commit** are distinct situations.

### 13.4. Async Disposal Must Be Awaited

Wrong:

~~~ts
void pool.end();
process.exit(0);
~~~

The process can exit before cleanup finishes. Instead:

~~~ts
await server.stopAcceptingAndDrain();
await worker.stopAndDrain();
await pool.end();
await httpClient.close();
~~~

If disposing one resource throws, the host must log safely and continue cleaning up remaining resources per policy. Use `try/finally` or a lifecycle manager so one failure does not skip all subsequent cleanup.

## 14. Thread Safety Across Different Runtimes

### 14.1. Single Event Loop, Multiple Async Operations

In Node.js, a mutable singleton still suffers races due to interleaving across `await`, callbacks, and event handlers. Never rely on "single-threaded" execution to store actors/transactions in fields.

### 14.2. Multi-Threaded Processes

In Java/.NET/Go or worker threads, multiple threads can access an object simultaneously. If a dependency holds mutable shared state, use synchronization/atomic collections or avoid sharing state. An ORM `DbContext`/session typically forbids concurrent use; follow framework/driver documentation.

### 14.3. Multi-Process / Multi-Instance

A singleton is **one instance per process/container**, not a system-wide singleton. Running 20 replicas means up to 20 pools, 20 in-memory caches, and 20 hosted services. An in-process mutex does not synchronize across replicas; distributed locks/caches/queues require dedicated protocols.

### 14.4. Serverless and Warm Instances

A serverless execution environment can be reused across invocations or scale into multiple instances. A module-level pool may be reused within a warm instance, yet there is no guarantee of a single global pool. Budget connections accordingly and obey runtime freeze/thaw/termination semantics.

### 14.5. Read Library Concurrency Contracts

Never assume every client is thread-safe:

- Some HTTP clients/pools are designed for sharing; request options must still remain per-call.
- An ORM context/session may not support concurrent operations.
- A transaction connection generally cannot be used by multiple distinct transactions.
- An SDK may require one client per thread or supply a client factory.
- A cache implementation may be thread-safe while cached values remain mutable.

Lifetimes and thread safety must be decided from **specific driver/framework documentation**, then verified with tests/load tests when needed.

## 15. Managing Lifetimes with Factories and Scope Factories

An application-scoped dependency sometimes needs to create short-lived objects. Use a factory with an explicit contract to create fresh instances within the right scope.

### 15.1. Factory for Transaction-Bound Repositories

~~~ts
interface TransactionScope {
  readonly orders: TxOrderRepository;
  readonly inventory: TxInventoryRepository;
}

interface UnitOfWork {
  run<T>(work: (scope: TransactionScope) => Promise<T>): Promise<T>;
}

class ReserveOrderStock {
  constructor(private readonly uow: UnitOfWork) {}

  execute(input: ReserveInput) {
    return this.uow.run(async (tx) => {
      const order = await tx.orders.findInTenant(
        input.orderId,
        input.actor.tenantId,
      );
      if (!order) return { ok: false as const, code: "NOT_FOUND" };

      // Domain/application policy continues here.
      return reserveWithScope(tx, order, input);
    });
  }
}
~~~

`UnitOfWork` is application-scoped if it holds only a thread-safe pool/host and no current transaction. Each `run()` creates a new session and new scoped repositories. There is no need to register a singleton `TxOrderRepository` and swap its internal connection field.

### 15.2. Factory for Background Job Scope

~~~ts
interface JobExecutionScope {
  readonly handler: OrderJobHandler;
  dispose(): Promise<void>;
}

interface JobExecutionScopeFactory {
  create(): Promise<JobExecutionScope>;
}

class OrderWorker {
  constructor(private readonly scopes: JobExecutionScopeFactory) {}

  async process(message: OrderMessage) {
    const scope = await this.scopes.create();
    try {
      await scope.handler.handle(message);
    } finally {
      await scope.dispose();
    }
  }
}
~~~

The factory is a shared dependency; **the returned scope is a fresh object per job**. The factory must ensure every disposable resource inside the scope is disposed when the scope closes, even when the handler throws.

### 15.3. Factories Must Not Disguise a General Service Locator

Good:

~~~ts
interface ReportJobScopeFactory {
  createForReportJob(): Promise<ReportJobScope>;
}
~~~

Hard to control:

~~~ts
interface UniversalResolver {
  resolve<T>(name: string): T;
}
~~~

A named factory with a specific contract expresses the kind of scope to create; a generic resolver lets callers arbitrarily fetch dependencies and lifetimes.

## 16. `AsyncLocalStorage` and Ambient Context

Some Node.js applications use `AsyncLocalStorage` to attach request IDs, trace contexts, or locales across an async chain without threading arguments through every function. This can help, yet **must not by default replace input boundaries**.

### 16.1. Use Ambient Context for Appropriate Metadata

Conceptual example:

~~~ts
import { AsyncLocalStorage } from "node:async_hooks";

type TraceContext = Readonly<{
  requestId: string;
  traceId: string;
}>;

const traceStorage = new AsyncLocalStorage<TraceContext>();

export function withTrace<T>(
  context: TraceContext,
  work: () => Promise<T>,
): Promise<T> {
  return traceStorage.run(context, work);
}

export function currentTrace(): TraceContext | undefined {
  return traceStorage.getStore();
}
~~~

Trace context lets loggers include a request ID without altering every method signature. It **does not** grant access to orders, prove an actor is authenticated, or hold raw access tokens or DB connections.

### 16.2. Do Not Let Actor Authorization Depend on Vague Ambient Globals

If a use case silently calls `currentActor()` from `AsyncLocalStorage`:

- The `execute(input)` contract hides that the use case requires identity.
- Unit tests must set up ambient context.
- Background jobs lacking HTTP context may pick up an unintended fallback.
- Context can be lost across worker/process boundaries or callbacks that fail to propagate as expected.

Passing `VerifiedActor` through the input boundary keeps dependencies **visible and testable**. If a framework mandates ambient context, the adapter can read the context and construct an explicit input before calling the use case.

### 16.3. Do Not Capture Request Scope in Long-Lived Promises

A background task spawned inside a request might capture trace/request context and retain references to request objects after the response finishes. If work must continue after the request, create a **job payload** containing only allowed persisted data, correlation IDs, and proper identity/service authorization; create a fresh job scope when the worker processes it.

## 17. Cancellation, Timeouts, and Resource Ownership

Cancellation is part of lifecycle management, yet not all dependencies cancel the same way.

### 17.1. Distinguish Caller Cancellation from Shared Operation Cancellation

An HTTP request calls a singleton HTTP client:

- If the client call runs solely for that request, the request's signal can cancel the operation.
- If the request joins a shared single-flight computation with other requests, one caller canceling must not abort the computation for all callers.
- If a background job has already been accepted with durable semantics, client disconnect must not necessarily cancel the job.

### 17.2. Timeout Is Not Lifetime

A timeout limits how long an operation or resource wait takes; lifetime is how long an instance lives. An application-scoped HTTP client can run a 2-second request timeout; a per-operation DB transaction can enforce a 500 ms lock timeout. Do not allocate a fresh client just to change a timeout if the client accepts per-request options.

### 17.3. Pass Deadlines per Invocation

~~~ts
export type ExecutionContext = Readonly<{
  requestId: string;
  deadlineEpochMs: number;
  signal?: AbortSignal;
}>;
~~~

`ExecutionContext` can help when a use case or gateway needs deadlines or cancellation. Still:

- Never store it in mutable singleton state.
- Never use `signal` after the scope has closed.
- Never assume drivers honor cancellation without verifying.
- Never return `AbortSignal` or a raw HTTP request in an output DTO.
- If a transaction commit has already begun, the outcome may be uncertain even if the caller canceled.

## 18. Testing Lifetimes and Thread Safety

Unit testing one class in isolation cannot prove the object graph is constructed and disposed properly. Test across **application**, **composition root**, **adapters**, and **integration/runtime**.

### 18.1. Test That an Interactor Holds No State Across Calls

~~~ts
import { strict as assert } from "node:assert";
import { ListMyOrders } from "./list-my-orders";

const calls: Array<{ tenantId: string; customerId: string }> = [];
const reader: OrderSummaryReader = {
  async readForCustomer(query) {
    calls.push({
      tenantId: query.tenantId,
      customerId: query.customerId,
    });
    return [];
  },
};

const useCase = new ListMyOrders(reader); // Can be a singleton.
const actorA = {
  tenantId: "TENANT-A",
  customerId: "CUSTOMER-A",
  permissions: ["orders:read-own"],
};
const actorB = {
  tenantId: "TENANT-B",
  customerId: "CUSTOMER-B",
  permissions: ["orders:read-own"],
};

await Promise.all([
  useCase.execute({ actor: actorA, limit: 10 }),
  useCase.execute({ actor: actorB, limit: 20 }),
]);

assert.deepEqual(calls, [
  { tenantId: "TENANT-A", customerId: "CUSTOMER-A" },
  { tenantId: "TENANT-B", customerId: "CUSTOMER-B" },
]);
~~~

This test verifies the interactor forwards distinct inputs; ordering in `calls` may need control if the fake introduces async delays. The goal is proving there is no shared `currentActor` field.

### 18.2. Test Reproducing a Mutable Singleton Race Condition

~~~ts
function deferred() {
  let resolve!: () => void;
  const promise = new Promise<void>((r) => { resolve = r; });
  return { promise, resolve };
}

class UnsafeActorReader {
  currentCustomerId = "";
  constructor(private readonly pause: () => Promise<void>) {}

  async read(customerId: string): Promise<string> {
    this.currentCustomerId = customerId;
    await this.pause();
    return this.currentCustomerId;
  }
}

const gate = deferred();
const unsafe = new UnsafeActorReader(() => gate.promise);
const first = unsafe.read("CUSTOMER-A");
const second = unsafe.read("CUSTOMER-B");
gate.resolve();

assert.equal(await first, "CUSTOMER-B"); // Race reproduced.
assert.equal(await second, "CUSTOMER-B");
~~~

This test intentionally demonstrates the bug; real tests should use separate barriers/deferreds to control step-by-step ordering. A safe implementation must return A for request A and B for request B because IDs travel as invocation values rather than mutable fields.

### 18.3. Test Factories Creating Separate Scopes

~~~ts
let nextScopeId = 0;
let disposed = 0;

const factory: JobExecutionScopeFactory = {
  async create() {
    const id = ++nextScopeId;
    let closed = false;
    return {
      handler: {
        async handle(message: OrderMessage) {
          if (closed) throw new Error("Scope already closed");
          assert.equal(message.scopeTestId, id);
        },
      },
      async dispose() {
        if (!closed) {
          closed = true;
          disposed++;
        }
      },
    };
  },
};
~~~

With two concurrent messages, verify the factory yields two distinct scope IDs and disposes both on success and on failure. You do not need to test a specific DI container if the factory has a clear contract.

### 18.4. Test Captive Dependencies with DI Validation

If your container supports lifetime validation, construct a broken graph:

- A singleton handler constructor accepts a scoped context.
- Building/resolving the container must fail per validation settings.

Then change the handler to scoped or remove the context from its constructor and test that the graph resolves cleanly. This is a **composition root / DI registration** test, not a business-policy test.

### 18.5. Test Pool/Transaction Client Lifetimes

A fake pool with counters:

| Scenario | Assertion |
| --- | --- |
| Two concurrent read requests. | Pool is shared; each query acquires/releases per driver contract. |
| Two concurrent transactions. | Two independent clients/sessions. |
| Callback resolves. | `COMMIT` runs before `run()` resolves; client released afterward. |
| Callback throws. | `ROLLBACK` attempted; client released in `finally`. |
| Query throws. | No leaked client; error is not converted to `NOT_FOUND`. |
| Scope used after callback. | Guard rejects or test proves scope cannot escape. |
| Shutdown. | Server drains before pool closes; pool ends exactly once. |

Fake tests do not prove the real driver is thread-safe or rolls back properly. Integration tests against the production DB/driver are essential, especially with transaction contexts, RLS, or connection poolers.

### 18.6. Load/Concurrency Tests for Shared Dependencies

Load tests can send many concurrent requests for different tenants/actors with intentional delays and verify:

- No cross-tenant data is returned.
- Correlation/request contexts are never mixed up.
- Active/waiting pool counts do not grow unboundedly.
- No connection leaks occur after failed/canceled requests.
- Cache keys never collide across isolated scopes.
- HTTP headers are never overwritten by another request.
- Shutdown/drain never disposes resources while operations are still running.

Load tests must use synthetic data and controlled environments; never use production secrets or real personal data without approval.

### 18.7. Multi-Instance and Distributed Coordination Tests

When an invariant must hold across multiple processes, single-process mutex tests are insufficient. Run multiple workers/processes or integration tests against the real DB/queue/cache to verify:

- Unique constraints / conditional updates prevent duplicate writes.
- Distributed locks have leases, expiry, and fencing tokens where needed.
- Cache invalidation/consistency holds when multiple replicas update concurrently.
- Process restarts do not lose durable idempotency/deduplication state.

## 19. Step-by-Step Lifetime Refactoring

Suppose existing code has a singleton `OrderService` holding `currentUser`, creating pools inside repositories, and a controller calling `pool.end()` after each request. One path forward:

1. **Inventory dependencies:** classes, concrete types, mutable state, external resources, creators, current owners, and disposal sites.
2. **Label current scopes:** singleton/transient/request/transaction/job; note where containers/frameworks instantiate them.
3. **Spot captive dependencies:** singletons holding scoped services, closures capturing transactions, background tasks capturing requests.
4. **Extract invocation inputs:** convert actor, tenant, locale, and request ID into immutable parameters/contexts.
5. **Make interactors stateless:** hold only application ports; never store current results/actors in fields.
6. **Pick lifetimes for shared adapters:** make singleton only when the implementation and all sub-dependencies are thread/concurrency-safe.
7. **Separate pools from repository state:** create the pool in the composition root; stateless repositories accept the pool via constructor.
8. **Create dedicated transaction scopes:** each UoW `run()` acquires a fresh client, builds scoped repositories, commits/rolls back, and releases.
9. **Create request/job scopes where needed:** actors, correlation, and request-local caches live strictly for the invocation.
10. **Place scope factories at boundaries:** background workers create a scope per message; never inject a service locator into application.
11. **Clarify disposal:** identify who disposes request scopes, transaction clients, pools, HTTP clients, consumers, and timers.
12. **Design graceful shutdown:** stop accepting/polling, drain, await active work, close shared resources in order.
13. **Audit caches and ambient contexts:** tenant keys, invalidation, `AsyncLocalStorage` propagation, request context non-escape.
14. **Add tests:** DI validation, isolation, concurrency, disposal, cancellation, retries, transactions.
15. **Measure at runtime:** connection budgets, pool wait times, lock durations, memory/caches, socket counts, shutdown durations.
16. **Remove legacy paths:** eliminate `currentUser`, `currentTenant`, `currentTransaction` fields and per-request pools.

### 19.1. Document Lifetime Decisions

A compact decision table inside an ADR can suffice:

| Dependency | Chosen lifetime | Thread-safe? | Owner/disposal |
| --- | --- | --- | --- |
| Runtime config | Application | Immutable | Bootstrap, no disposal. |
| DB pool | Application | Per driver pool contract | Host, `pool.end()`. |
| SQL reader | Application | Stateless; uses pool | Host/container. |
| Use case | Application or transient | Stateless, concurrent-safe ports | Container/host. |
| Verified actor | Request/invocation | Immutable value | HTTP auth adapter/request. |
| Transaction client | Transaction | Never shared | UoW adapter. |
| Tx repository | Transaction | Never shared outside scope | UoW callback. |
| Job handler context | Job scope | Isolated per message | Worker scope factory. |
| Cache | Application | Implementation-dependent | Cache host; TTL/invalidation. |

Add **limits and assumptions**: which driver pool is used, replica count, whether DI container validation is enabled, background concurrency, and timeout/shutdown deadlines. This table lets reviewers understand decisions without guessing from annotations.

## 20. Anti-Patterns to Recognize

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Singleton holding `CurrentActor`. | Actor/tenant leaks across requests. | Pass actor per invocation or use proper request scope. |
| Singleton holding a transaction repository. | Uses closed sessions or wrong transactions. | Create scoped repositories inside UoW callback. |
| Making every dependency transient. | Pools/clients/resources recreated repeatedly and leaked. | Application-scope shared resources; dispose via owner. |
| Making every dependency singleton. | Captive dependencies, shared mutable state. | Choose lifetime by state/resource. |
| Injecting `IServiceProvider` everywhere. | Service locator, hidden dependencies. | Constructor injection / explicit factory contracts. |
| Treating DI scope as a transaction. | DI scope does not automatically `BEGIN`/`COMMIT`. | Dedicated transaction host with one pinned connection. |
| Fire-and-forget inside a transaction. | Callback resolves before I/O completes. | Await every operation before commit. |
| Singleton cache keys missing tenant. | Returns wrong tenant's data. | Scope cache keys/isolation by permissions. |
| Storing request ID in a singleton logger field. | Traces mix across requests. | Invocation context / controlled `AsyncLocalStorage`. |
| Disposing pool inside controller. | Breaks other concurrent requests. | Application host owns the pool. |
| Never disposing pools/clients/consumers. | Connection/socket/thread leaks. | Graceful shutdown and async disposal. |
| Using one mutex to fix every race. | Wrong-scope state sharing still persists. | Isolate state first; synchronize only genuinely shared state. |
| Singleton worker holding current job. | Concurrent jobs mix tenants/state. | Separate job scope per message. |
| Assuming singleton means system-wide. | Caches/locks do not sync across replicas. | Distinguish process scope from distributed coordination. |
| Letting request cancellation abort shared cache fill. | Disrupts other callers. | Separate ownership/cancellation policy for shared operations. |

## 21. Practice Exercises

### Exercise A — Choose Lifetimes for Six Dependencies

An API has `RuntimeConfig`, `Pool`, `PgOrderReader`, `VerifiedActor`, `TxOrderRepository`, and `OrderEntity`.

**Task:** Choose the right lifetime and owner for each object.

**Hint:** Config/pool/stateless reader can be application-scoped; actor is a request/invocation value; transaction repository lives strictly within a transaction; mutable entity lives within one use-case/aggregate operation and is never shared across concurrent commands.

### Exercise B — Why Is a Singleton Not Thread-Safe?

A singleton has a `currentTenant` field set before each `await`. Two concurrent requests execute and return cross-tenant data.

**Task:** Describe the interleaving that causes the bug and fix the method signature.

**Hint:** Pass tenant as a query parameter on every call instead of storing it in a mutable field. Event loops still interleave across `await`.

### Exercise C — Captive Dependency

`SingletonOrderService` accepts a scoped `IRequestContext` in its constructor.

**Task:** Describe the consequence and two fixes.

**Hint:** One request's context is retained past its scope and can leak the actor. Make the service scoped if it truly needs context, or better, pass the actor into methods so the service remains stateless.

### Exercise D — Pools and Clients Have Different Lifetimes

A singleton transaction host has a `currentClient` field. Request A starts a transaction, request B overwrites the field, and A commits on the wrong client.

**Task:** Redesign ownership.

**Hint:** The host holds a stateless pool; each `run()` acquires a local client, constructs its own scope/repositories, and commits/rolls back/releases inside `try/finally`. Avoid shared mutable fields.

### Exercise E — Can One Singleton Use Case Handle Two Actors?

`ListMyOrders` holds only a stateless `OrderSummaryReader`; each `execute` receives its own actor and limit.

**Task:** Under what conditions may it be registered as a singleton, and what tests are needed?

**Hint:** Reader/pool are concurrent-safe, and the interactor stores no invocation state. Test two concurrent actors/tenants and verify query params and outputs stay isolated.

### Exercise F — Job Retries

A singleton worker receives message A, the transaction times out, and the broker redelivers A. A developer reuses the `TxOrderRepository` from the first attempt.

**Task:** Explain why this is wrong and propose the right lifecycle.

**Hint:** The old transaction client is rolled back, closed, or unknown; retries need a fresh job scope and fresh transaction, plus a stable idempotency key and deduplication.

### Exercise G — DI Scope and Database Transactions

A developer opens a child DI scope and assumes all SQL queries inside automatically share one transaction.

**Task:** Distinguish the two concepts and design the contract.

**Hint:** DI scopes manage instance lifetimes; transaction scopes manage DB sessions and atomicity. UoW `run(callback)` allocates a pinned client and scoped repositories; a DI scope may hold the UoW without replacing it.

### Exercise H — Thread-Safe Cache with Wrong Tenant

A concurrent-safe cache uses key `orders:C-1`; customer `C-1` exists in two tenants.

**Task:** Explain why thread safety does not prevent data leaks and fix the key.

**Hint:** Keys must include tenant and any permission/version/cursor dimensions affecting results. Authorization must still run before cache reads.

### Exercise I — Proper Disposal Ownership

A controller calls `pool.end()` after each response while another concurrent request is querying.

**Task:** State the consequence and where cleanup must move.

**Hint:** The shared pool closes mid-request. The composition root/application host owns the pool; the controller only uses adapters, and shutdown drains before closing once.

### Exercise J — `AsyncLocalStorage`

A use case pulls the actor from a global `currentActor()` instead of its input. Unit tests must configure ambient context.

**Task:** Identify two issues and the appropriate role for ambient context.

**Hint:** Dependencies are hidden and tests get harder; context propagation across worker/async boundaries requires care. Ambient context can fit request ID/trace metadata; actors should be passed explicitly from auth adapters.

### Exercise K — Cancellation in Single-Flight

Two requests await the same cache fill; request A disconnects and cancels the shared Promise, causing B to fail too.

**Task:** Propose how to manage cancellation.

**Hint:** Separate caller cancellation from the shared computation's lifecycle. Cancel only when no subscribers remain or let the computation owner decide, with its own timeout.

### Exercise L — Shutdown During Transaction Commit

A process receives `SIGTERM` right while the DB is processing `COMMIT` before returning the ACK.

**Task:** What should the shutdown handler claim, and what mechanisms are required?

**Hint:** Never claim the transaction rolled back. Drain with a deadline, preserve correlation/operation IDs, classify commits as unknown, and use reconciliation/idempotency after restart.

### Exercise M — Multi-Instance Singletons

An application runs 12 replicas, each with a singleton in-memory lock.

**Task:** Does the lock protect shared system-wide resources?

**Hint:** No. Each process has its own lock. You need DB constraints/atomic updates, proper distributed coordination protocols, or an authoritative resource manager.

### Exercise N — Testing Captive Dependencies

The container supports scope validation, though the project has not enabled it yet.

**Task:** Propose one registration test and one runtime test.

**Hint:** Build the container with scope validation enabled to catch singletons holding scoped services; add a two-request concurrency test and a disposal test to catch state escapes invisible to the container.

### Exercise O — Transient Disposables

A transient mapper holds a native file handle; the container creates it repeatedly without disposing it.

**Task:** Explain why transient does not solve ownership automatically and what must be done.

**Hint:** Creating fresh instances does not auto-close resources. Callers/containers need clear scope/ownership and disposal; if no resource is needed, turn the mapper into a pure object.

## 22. Scope, Thread Safety, and Lifecycle Review Checklist

- [ ] Every dependency has an explicit creator, consumer scope, and disposer/owner.
- [ ] Lifetimes are chosen by state, resources, and concurrency contracts—not class names.
- [ ] Singletons hold only immutable/stateless state or explicitly protected mutable state.
- [ ] Interactors never store current actor, tenant, request ID, last result, or transaction in fields.
- [ ] Request-specific values travel via invocations or controlled request scopes.
- [ ] Singletons never hold request-scoped or transaction-scoped dependencies (captive dependencies).
- [ ] DI scopes are kept distinct from database transaction scopes.
- [ ] Pools/application resources are shared per contract; connections/clients/sessions are scoped separately.
- [ ] Every transaction uses one pinned connection and releases it after commit/rollback.
- [ ] Transaction repositories never escape their callback/scope.
- [ ] No un-awaited fire-and-forget I/O occurs inside transactions or before disposal.
- [ ] Background jobs/messages get a fresh execution scope for each attempt.
- [ ] Retries create a new transaction; idempotency keys never mutate arbitrarily between attempts.
- [ ] Cache keys include required tenant/permission/version/cursor dimensions; caching never replaces authorization.
- [ ] HTTP clients never mutate default headers per user request; per-call options stay separate.
- [ ] `AsyncLocalStorage`/ambient context is used only for suitable metadata and propagation is tested.
- [ ] Cancellation/timeouts are kept distinct from resource lifetimes and commit state.
- [ ] DI container scope/lifetime validation is enabled if supported by the framework.
- [ ] Service locator never appears in domain/application.
- [ ] Factories/scope factories have explicit contracts and clear disposal ownership.
- [ ] Multi-process/multi-instance deployments are distinguished from per-process singletons.
- [ ] Distributed locks/caches are never replaced by in-memory mutexes when cross-replica coordination is needed.
- [ ] The application host stops accepting requests/jobs before disposing shared resources.
- [ ] In-flight operations drain/cancel per deadlines and policy.
- [ ] Async disposal is awaited; one cleanup failure does not skip remaining resources.
- [ ] Startup failures clean up previously created dependencies.
- [ ] Unit tests verify invocation state does not leak across actors.
- [ ] Concurrency tests probe races under async interleaving/multi-threading.
- [ ] Job tests verify fresh scopes on retries and disposal even on exceptions.
- [ ] Pool tests verify acquire/release, transaction pinning, and zero leaks.
- [ ] Integration tests verify real driver/ORM concurrency contracts.
- [ ] Cache tests verify tenant isolation and invalidation.
- [ ] Shutdown tests verify drain/dispose order and handling uncertain commits.
- [ ] ADRs document lifetimes, thread safety, owners, limits, and driver/framework assumptions.

## Conclusion

**The composition root does more than wire interfaces to concrete classes; it decides who owns instances, over what scope instances are shared, and when resources terminate.** Transient, scoped, singleton, per-operation, and per-transaction are tools for expressing lifecycles; no lifetime is thread-safe by itself. A stateless singleton can serve many concurrent requests, whereas a singleton retaining an actor or transaction client can leak data and break atomicity.

In Clean Architecture, **domain/application hold policies and capabilities**, while the composition root and infrastructure manage pools, HTTP clients, request/job scopes, transaction sessions, caches, authentication adapters, and shutdown. Passing actors per invocation, constructing transaction repositories inside callbacks, creating an execution scope per job, and disposing shared resources via their owners keep object graphs understandable, testable, and safe under scale.

Solid lifetime design must be verified with **scope validation, concurrency tests, integration tests against real drivers, and shutdown tests**. Never infer thread safety from single-request success; never infer a transaction scope from a DI child scope; and never mistake a per-process mutex for system-wide synchronization. When each dependency has a clear scope, concurrency contract, and owner, the composition root stays true to its role: assembling implementation details without dragging frameworks or mutable runtime state into the business core.
