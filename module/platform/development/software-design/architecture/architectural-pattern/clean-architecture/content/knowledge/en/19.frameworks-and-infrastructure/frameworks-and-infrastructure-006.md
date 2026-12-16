# Managing Resources and Connection Lifecycles in the Technical Responsibility Layer

## 1. Problem: business logic can be right while the process remains unsafe

A service on a learning platform has a simple **GetEnrollment** Use Case: receive a verified learner identity, look up the course enrollment, and return fields allowed for disclosure. Even with flawless business logic, the system can still fail if:

- Every HTTP request creates a new database client or connection pool without closing it.
- A transaction checks out a connection and throws an exception, failing to return the connection to the pool.
- The process opens its HTTP port before the database and message consumer are ready, accepting traffic while dependencies are still failing.
- Upon receiving `SIGTERM`, the server closes the database immediately while requests are mid-write.
- A background worker keeps using a queue connection after that connection has been closed.
- Startup fails on the third resource while the first two already-opened resources are never cleaned up.
- The liveness probe queries the database: a database hiccup causes the platform to restart the application continuously, worsening the outage.

These are **technical responsibilities of the Frameworks & Infrastructure layer**, not rules of Domain Entities. **Clean Architecture** uses the Dependency Rule to shield policy from frameworks, databases, and SDKs, while still needing an outer place responsible for **creating, sharing, monitoring, and releasing resources**.

### Learning Objectives

After this lesson, learners can:

1. Distinguish the lifecycles of a process, connection pool, borrowed connection, transaction, request, and background worker.
2. Identify **who owns a resource and who may close it**, preventing leaks and double-closes.
3. Design a **composition root** that opens resources in dependency order and closes them in reverse order.
4. Place **startup, readiness/liveness, graceful shutdown, timeouts, and signal handling** in the proper technical layer.
5. Use ports and Dependency Injection without letting Domain/Application import database clients, framework lifecycle hooks, or connections.
6. Test startup failures, repeated shutdowns, in-flight requests, throwing transactions, and dropped connections.
7. Establish a checklist for observing pool exhaustion, resource leaks, and multi-instance deployment hazards.

## 2. How does a "resource" differ from a business object?

A technical resource is something **allocated or registered**, finite in supply, and potentially requiring an explicit close/stop/release step:

| Resource | When created | When released | Appropriate owner |
| --- | --- | --- | --- |
| Database connection pool | At process startup | At process shutdown | Composition root / infrastructure |
| Connection borrowed from pool | When running a query/transaction | On completion, even on error | Repository/transaction adapter |
| HTTP server listener | When starting to accept traffic | When stopping traffic intake | HTTP framework adapter / bootstrap |
| Keep-alive HTTP client/agent | When configuring outbound adapter | At service shutdown | Infrastructure adapter / bootstrap |
| Redis/queue connection | When connecting to cache/broker | When worker or service stops | Infrastructure adapter |
| Background worker/poller | Once dependencies are ready | After stopping intake and draining in-flight work | Worker host / bootstrap |
| Timer/interval or subscription | When registering periodic work | On stop/cancel/unsubscribe | Component creating timer/subscription |
| File stream, socket, cursor | When opening an operation | When operation finishes or fails | Adapter using the resource |
| Stateful presenter | Per request | Post-request, GC-managed once unreferenced | HTTP adapter/request scope |

**Not every object needs `close()`.** Pure Domain Entities and stateless Use Cases can be instantiated once and reused. Conversely, any object holding references to sockets or timers typically needs an explicit lifecycle, even when TypeScript does not force a `dispose` call.

### 2.1. Two ownership rules

1. **Whoever allocates or receives ownership is responsible for releasing.** If an adapter borrows a connection from a pool, the adapter must release it; the adapter must never call `pool.end()` because the pool belongs to the process lifecycle.
2. **Close once, in reverse dependency order.** Because the HTTP server and background workers depend on the database, their work must stop before closing the database.

**Using is not owning:** multiple repositories can be injected with the same pool, yet no single repository owns the right to terminate that pool. The composition root owns the pool.

### 2.2. Lifecycles that are frequently confused

~~~text
Process / application instance
├── PostgreSQL Pool                       [process scope]
│   ├── Idle connections                   [managed by pool]
│   └── Borrowed connection for tx         [operation scope]
├── Redis/Broker Client                    [process scope]
├── Background Worker                      [process scope]
│   └── A single in-flight job             [job scope]
└── HTTP Server                            [process scope]
    └── HTTP Request                       [request scope]
        ├── Verified identity             [request scope]
        └── Presenter/View Model           [request scope]
~~~

A **pool is not an exclusive connection**. Creating a pool once per process and **borrowing/returning connections** per operation are two distinct operations. A transaction must hold one dedicated connection for its span without holding that connection indefinitely afterward.

## 3. Dependency Rule does not mean Application manages connections

In the diagram, an arrow **A -> B** indicates **source code A depends on B**.

~~~mermaid
flowchart TB
  subgraph OUTER["Frameworks, adapters, and bootstrap"]
    ROOT["Composition Root"]
    SERVER["HTTP Server Lifecycle"]
    HTTP["HTTP Controller"]
    PG["PostgreSQL Pool Resource"]
    REPO["PgEnrollmentLookup Adapter"]
    WORKER["Outbox Worker Lifecycle"]
  end
  subgraph APP["Application"]
    UC["GetEnrollment Use Case"]
    PORT["EnrollmentLookup Port"]
  end
  subgraph DOMAIN["Domain"]
    POLICY["Enrollment access policy / model"]
  end
  ROOT --> SERVER
  ROOT --> PG
  ROOT --> WORKER
  ROOT --> REPO
  ROOT --> UC
  SERVER --> HTTP
  HTTP --> UC
  REPO --> PORT
  REPO --> PG
  UC --> PORT
  UC --> POLICY
~~~

At runtime, the Controller calls the Use Case, the Use Case calls the Repository Port, and the concrete adapter queries the pool. That is **execution flow**—it never makes the Use Case import the PostgreSQL module.

Principles:

- **Domain:** business invariants and behavior; knows nothing of `SIGTERM`, Prisma, `pg.Pool`, Redis, Node `process`, or DI containers.
- **Application:** Use Cases, input/output models, and outbound ports describing read/write needs; never calls `connect()`/`end()` or handles OS signals.
- **Infrastructure adapters:** implement ports, hold libraries, and handle I/O, technical errors, timeouts, and connection release.
- **Composition root / application host:** creates and owns long-lived resources, configuration, adapter wiring, and startup/shutdown.

**Dependency Injection** means passing implementations to consumers. **Dependency Inversion** means placing contracts inward so imports never go from Use Case to framework. Having a DI container does not automatically guarantee resource cleanup or the Dependency Rule.

### 3.1. Why not put `start()`/`stop()` on Entities or Use Cases?

~~~ts
// WRONG: Use Case knows database lifecycle.
import { Pool } from "pg";

export class GetEnrollment {
  private readonly pool = new Pool();

  async execute(enrollmentId: string) {
    await this.pool.connect();
    // ...
    await this.pool.end();
  }
}
~~~

Beyond violating the Dependency Rule, this code risks:

- Opening or closing a pool on every invocation, causing connection overhead and contention.
- Error branches or early returns skipping `release`.
- A second request hitting an already-ended pool or spawning duplicate pools.
- Use Case unit tests needing PostgreSQL even when verifying pure policy.

Solution: the Use Case accepts the **`EnrollmentLookup` port**; the pool lives in infrastructure and is configured at bootstrap.

## 4. Designing a "lifecycle contract" in the outer layer

We need a uniform way to start and close **technical** resources. The lifecycle management interface below lives in **bootstrap/infrastructure**, never imported by Domain or Application:

~~~ts
// src/bootstrap/managed-resource.ts
export interface ManagedResource {
  readonly name: string;

  /** Ready for use, or throws if startup fails. */
  open(): Promise<void>;

  /** Stop and release; safe even when only partially opened. */
  close(): Promise<void>;
}
~~~

This is not a business Repository Port. It is an interface for the **application host** to organize resources and manage technical lifecycles.

### 4.1. Mandatory rules

- **Register cleanup before opening:** `open()` might allocate a socket/timer and then fail; a `close()` path must still run.
- **Open sequentially by dependency** when later steps require earlier ones; starting everything in parallel is not mandatory.
- **Close in reverse order**, continuing to close remaining resources even if one `close()` throws.
- **Idempotent shutdown:** two signals or two error paths triggering shutdown concurrently must not close twice.
- **Never report READY too early:** announce readiness only after mandatory dependencies and role-specific listeners/workers are active.
- **Never use fixed `sleep` delays** as a substitute for "connected" or "worker stopped" events.

### 4.2. Resource registry with reverse-order cleanup

~~~ts
// src/bootstrap/resource-registry.ts
import type { ManagedResource } from "./managed-resource";

export class ResourceRegistry {
  private readonly resources: ManagedResource[] = [];
  private closing: Promise<void> | undefined;

  async open(resource: ManagedResource): Promise<void> {
    if (this.closing) {
      throw new Error("RESOURCE_REGISTRY_IS_CLOSING");
    }

    // Record before calling open so partial starts still clean up.
    this.resources.push(resource);
    await resource.open();
  }

  close(): Promise<void> {
    if (this.closing) return this.closing;

    this.closing = (async () => {
      const errors: unknown[] = [];
      for (let i = this.resources.length - 1; i >= 0; i--) {
        try {
          await this.resources[i].close();
        } catch (error) {
          errors.push(error);
        }
      }

      if (errors.length > 0) {
        throw new AggregateError(
          errors,
          "RESOURCE_SHUTDOWN_FAILED",
        );
      }
    })();
    return this.closing;
  }
}
~~~

This example assumes **bootstrap opens resources sequentially** and no new `open()` calls arrive once shutdown begins. If a system intentionally starts resources in parallel, the registry must track in-flight opens and prevent `open`/`close` races. A small registry should not claim to handle every concurrency edge case it has not implemented.

**Why cache the closing Promise?** If `SIGTERM` and a fatal error trigger shutdown together, both receive **the exact same Promise**. Connections are never closed twice, and callers observe a single unified outcome.

**Why continue closing on error?** A Redis client failing to close must not make the application skip closing the PostgreSQL pool or HTTP server. Cleanup errors are aggregated for logging and marking shutdown failure.

## 5. End-to-end scenario: an enrollment lookup HTTP API

We assemble a service with:

- **`GetEnrollment`** in Application, validating received inputs and reading the learner's enrollment within the tenant.
- **`EnrollmentLookup`** as the outbound port Application requires.
- **`PgEnrollmentLookup`** implementing the port using a PostgreSQL pool.
- **`HttpServerResource`** receiving requests and managing the listener.
- **`OutboxWorkerResource`** (extension) sharing the pool and broker to process events.
- **`ResourceRegistry`** and composition root deciding open/close order.

Access rule: a learner may view only their own enrollment within the verified tenant. Identity context is verified at the inbound auth boundary; the storage layer **scopes queries by tenant and learner**.

### 5.1. Application defines a pure port

~~~ts
// src/application/enrollment-lookup.ts
export type EnrollmentView = Readonly<{
  enrollmentId: string;
  courseId: string;
  status: "PENDING" | "CONFIRMED";
}>;

export type VerifiedActor = Readonly<{
  tenantId: string;
  learnerId: string;
}>;

export interface EnrollmentLookup {
  findVisibleTo(input: Readonly<{
    enrollmentId: string;
    actor: VerifiedActor;
  }>): Promise<EnrollmentView | null>;
}
~~~

No `Pool`, `Socket`, `Request`, `Response`, `Client`, or `close()` appears in this port. It expresses only **what behavior the application needs**; callers need not know where the pool came from or when it closes.

### 5.2. Use Case cares only about the application goal

~~~ts
// src/application/get-enrollment.ts
import type {
  EnrollmentLookup, EnrollmentView, VerifiedActor,
} from "./enrollment-lookup";

export class GetEnrollment {
  constructor(private readonly lookup: EnrollmentLookup) {}

  async execute(input: {
    enrollmentId: string;
    actor: VerifiedActor;
  }): Promise<EnrollmentView | null> {
    if (
      !input ||
      typeof input.enrollmentId !== "string" ||
      !input.enrollmentId.trim() ||
      !input.actor ||
      typeof input.actor.tenantId !== "string" ||
      !input.actor.tenantId.trim() ||
      typeof input.actor.learnerId !== "string" ||
      !input.actor.learnerId.trim()
    ) {
      throw new Error("INVALID_GET_ENROLLMENT_INPUT");
    }

    return this.lookup.findVisibleTo({
      enrollmentId: input.enrollmentId,
      actor: {
        tenantId: input.actor.tenantId,
        learnerId: input.actor.learnerId,
      },
    });
  }
}
~~~

**Authorization note:** Application must only be called with a `VerifiedActor` **genuinely verified** by the auth boundary. TypeScript only expresses a contract; it does not verify tokens. In complex systems, Application must also check action roles/policies and ownership against returned data. Repository scoping by tenant/learner is an important defense layer, never to be replaced by hiding a button on the frontend.

## 6. PostgreSQL pool is a process-scoped resource

Example using the **`pg` (`node-postgres`)** library in the adapter. Configuration parameters are validated at the composition root before passing them in; credentials are never placed directly in source code.

~~~ts
// src/adapters/db/postgres-resource.ts
import { Pool } from "pg";
import type { ManagedResource } from "../../bootstrap/managed-resource";

export type PostgresConfig = Readonly<{
  connectionString: string;
  maxConnections: number;
}>;

export class PostgresResource implements ManagedResource {
  readonly name = "postgres";
  readonly pool: Pool;
  private closed = false;

  constructor(config: PostgresConfig) {
    this.pool = new Pool({
      connectionString: config.connectionString,
      max: config.maxConnections,
      connectionTimeoutMillis: 3000,
      idleTimeoutMillis: 10000,
      application_name: "learning-enrollment-api",
    });

    // Idle connection failures can emit errors; a listener is required.
    this.pool.on("error", (_error) => {
      // Send to sanitized logger/metrics; never print connection URL.
      // Depending on error type, mark degraded or trigger shutdown.
    });
  }

  async open(): Promise<void> {
    // Verify we can borrow a connection and run a minimal query.
    const client = await this.pool.connect();
    try {
      await client.query("SELECT 1");
    } finally {
      client.release();
    }
  }

  async close(): Promise<void> {
    if (this.closed) return;
    this.closed = true;
    // Do not call while borrowed connection operations are unfinished.
    await this.pool.end();
  }
}
~~~

This is a **Node.js + `pg`** example; exact API details must be confirmed against the library version in use. **`max`**, **`connectionTimeoutMillis`**, and **`idleTimeoutMillis`** are illustrative choices, not universal presets for all production workloads.

**Distinguish `open` from per-query work:** a pool can allocate connections on demand. Here `open()` checks initial connectivity and **returns the connection to the pool**. Later adapter queries check out connections as needed. Never hold one fixed connection open to share across all requests.

### 6.1. Calculating pool budgets across instance counts

If a deployment runs multiple processes/replicas:

\[
\text{Max app connections} \approx \text{replicas} \times \text{maxConnections per pool} \times \text{pools per replica}
\]

Suppose there are 6 replicas, each running one pool with max 12 connections; the application can request **up to 72 connections** from those replicas alone. Headroom must also be reserved for migrations, admin access, workers, background tasks, and other services.

**72 is an illustration, not a configuration recommendation.** Check database limits, query profiles, transaction hold times, autoscaling max replicas, connection proxies/poolers, and actual traffic before choosing numbers.

### 6.2. Pool exhaustion can stem from leaks or overly long work

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Borrowed connection count rises endlessly | Missing `release` on error branches | Instrument acquire/release, leak tests |
| Pending acquire requests climb | Pool max too low or slow queries | Pool waiting count, query duration |
| DB connection count grows per request | Creating `Pool`/`PrismaClient` per request | Inspect composition root and metrics |
| Transactions hold locks too long | Network calls or `sleep` inside transactions | Transaction tracing, `pg_stat_activity` |
| Shutdown hangs | Unreleased clients or workers keep spawning work | Drain metrics, resource ownership |

Increasing pool size may mask symptoms briefly yet **never fixes a leak**. Measure what is holding connections and why.

## 7. Repository adapter uses the pool without owning it

~~~ts
// src/adapters/db/pg-enrollment-lookup.ts
import type { Pool } from "pg";
import type {
  EnrollmentLookup, EnrollmentView,
} from "../../application/enrollment-lookup";

type EnrollmentRow = {
  id: string;
  course_id: string;
  status: string;
};

export class PgEnrollmentLookup implements EnrollmentLookup {
  constructor(private readonly pool: Pool) {}

  async findVisibleTo(input: {
    enrollmentId: string;
    actor: { tenantId: string; learnerId: string };
  }): Promise<EnrollmentView | null> {
    const result = await this.pool.query<EnrollmentRow>(
      [
        "SELECT id, course_id, status",
        "FROM enrollments",
        "WHERE id = $1 AND tenant_id = $2 AND learner_id = $3",
        "LIMIT 1",
      ].join(" "),
      [
        input.enrollmentId,
        input.actor.tenantId,
        input.actor.learnerId,
      ],
    );

    const row = result.rows[0];
    if (!row) return null;
    if (row.status !== "PENDING" && row.status !== "CONFIRMED") {
      throw new Error("UNSUPPORTED_ENROLLMENT_STATUS");
    }

    return {
      enrollmentId: row.id,
      courseId: row.course_id,
      status: row.status,
    };
  }
}
~~~

The adapter knows SQL, **`$1/$2/$3` placeholders**, and column names. The Use Case receives only `EnrollmentView`. The code assumes the `enrollments` table has those columns; in practice verify the real schema and validate IDs at the inbound adapter.

**Why does `PgEnrollmentLookup` have no `close()`?** It **borrows a pool** owned by `PostgresResource`; if the repository called `pool.end()`, other repositories and active requests would lose connectivity. If an adapter created its own private resource, it might need a corresponding `ManagedResource`; here it does not own the resource.

### 7.1. Creating a Pool per request is an anti-pattern

~~~ts
// WRONG: creates a pool in every handler with no clear lifecycle.
app.get("/enrollments/:id", async (req, res) => {
  const pool = new Pool({ connectionString: process.env.DATABASE_URL });
  const row = await pool.query("SELECT ...");
  res.json(row.rows[0]);
  // Pool is never ended; resources accumulate.
});
~~~

A good code review asks: **Who creates this pool? Who closes it? If the query line throws, is there still a cleanup path?** For process-scoped pools, the answer must live in bootstrap/application host.

## 8. Connections borrowed for transactions: always release

A multi-statement transaction must execute on the **same connection**—never call `pool.query()` separately per statement and assume they share a transaction.

~~~ts
// src/adapters/db/with-transaction.ts
import type { Pool, PoolClient } from "pg";

export async function withTransaction<T>(
  pool: Pool,
  operation: (tx: PoolClient) => Promise<T>,
): Promise<T> {
  const client = await pool.connect();
  let discard = false;

  try {
    await client.query("BEGIN");
    const result = await operation(client);
    await client.query("COMMIT");
    return result;
  } catch (error) {
    try {
      await client.query("ROLLBACK");
    } catch (rollbackError) {
      // Do not return a suspect connection to the pool for reuse.
      discard = true;
      throw new AggregateError(
        [error, rollbackError],
        "TRANSACTION_AND_ROLLBACK_FAILED",
      );
    }
    throw error;
  } finally {
    // release(true): drop connection from pool if rollback failed.
    client.release(discard);
  }
}
~~~

**Limitation to understand:** a network error during `COMMIT` can leave the **commit outcome unknown**. Attempting `ROLLBACK` after an error does not prove the database did not commit. For non-repeatable operations, use idempotency keys and business reconciliation; never retry blindly. This snippet addresses **connection ownership and release**, not distributed transaction semantics.

### 8.1. Scope error: sharing one connection across two requests

~~~ts
// WRONG: a singleton adapter holds an active transaction client.
class UnsafeEnrollmentRepository {
  private currentTransactionClient?: PoolClient;

  setCurrentTransaction(client: PoolClient) {
    this.currentTransactionClient = client;
  }

  // Request B can overwrite request A's client.
}
~~~

A transaction client is a resource **scoped to one transaction**, never stored in a mutable field on a shared singleton. Pass the client via callback or create a transaction-scoped adapter; never leak the client into Domain/Application.

### 8.2. Transaction callbacks should stay short and bounded

Avoid:

- Calling payment APIs, sending emails, or waiting on message brokers inside a database transaction.
- Running multi-minute batch jobs inside one open transaction unless truly required.
- Putting `sleep` or network retries between statements holding locks.
- Closing the pool inside a single operation's `catch`.

If you need to write to the database and reliably emit a message, use a **transactional outbox**: write the event in the same database transaction, let a worker publish after commit, and support idempotent consumers.

## 9. Caches, brokers, and HTTP clients: the same ownership principles

Databases are not the only resources needing lifecycles. Redis, RabbitMQ/Kafka clients, HTTP keep-alive agents, gRPC channels, and object-storage connections also carry resource costs and failure modes.

| Resource | When to connect? | When to stop? | What to monitor |
| --- | --- | --- | --- |
| Redis cache connection | At startup if mandatory; or lazily per policy | After jobs/requests using cache have stopped | Reconnect state, command timeouts, queue depth |
| Message broker producer | When worker/service prepares to emit messages | After producer flushes or durable retry handles remaining work | Pending publishes, confirms, retries |
| Message broker consumer | After processing dependencies are ready | Stop receiving new messages, finish or NACK in-flight jobs | In-flight messages, ACK/NACK, redeliveries |
| HTTP client/connection agent | When creating outbound adapter/host | At shutdown if client owns sockets/agent | Connection reuse, request timeouts, idle sockets |
| File handles/streams | When opening an export/report file | After the operation, even on error | Close count, open file descriptors |
| Timers/subscriptions | When starting scheduler/consumer | Cancel and await running callbacks | Timer count, unhandled rejections |

### 9.1. Redis Resource: illustrative standalone adapter

Assuming the **`redis`** library with `connect()`/`quit()`. Close APIs vary across library versions, so confirm against your pinned version when implementing.

~~~ts
// src/adapters/cache/redis-resource.ts — node-redis example
import { createClient } from "redis";
import type { ManagedResource } from "../../bootstrap/managed-resource";

export class RedisResource implements ManagedResource {
  readonly name = "redis";
  readonly client;
  private closed = false;

  constructor(url: string) {
    this.client = createClient({
      url,
      socket: {
        connectTimeout: 3000,
        reconnectStrategy: (retries) =>
          retries > 8 ? new Error("REDIS_RETRY_EXHAUSTED") : 100 * retries,
      },
    });
    this.client.on("error", (_error) => {
      // Filtered metrics/logs removing sensitive data.
    });
  }

  async open(): Promise<void> {
    await this.client.connect();
    await this.client.ping();
  }

  async close(): Promise<void> {
    if (this.closed) return;
    this.closed = true;
    if (this.client.isOpen) await this.client.quit();
  }
}
~~~

**Example warning:** this is an illustrative structure, not an adapter compatible with every `node-redis` version. When the client is reconnecting or a connection has failed, shutdown methods can differ across **`quit`/`close`/`destroy`**; enforce close timeouts per your actual version's API. Never swallow close errors and pretend cleanup is guaranteed immediately.

### 9.2. Must a cache be ready before serving traffic?

There is no single universal answer:

- If Redis stores **mandatory sessions** or indispensable state, readiness should reflect its availability appropriately.
- If Redis holds **optional cache**, a Redis outage may slow responses while still serving from the database; do not fail readiness simply because an optional cache is down.
- If a broker serves only background notifications, read APIs may still serve traffic while the consumer pauses; evaluate concrete operational SLAs.

A dependency outage may cause **degraded** mode rather than **unready**. That decision belongs to the application host's operational policy, not to Domain Entities.

### 9.3. Who closes an HTTP agent?

If an adapter creates its own keep-alive HTTP agent/dispatcher, that adapter or composition root owns closing it. If using a **runtime-managed global client/agent**, do not close a global resource shared by other modules.

When the application needs a shared client, the composition root configures it once and injects it into Gateway Adapters. Gateways receive only the minimal abstraction (e.g., `sendRequest`) and never mutate process-wide networking config.

## 10. HTTP server is an independent `ManagedResource`

The HTTP listener has a different lifecycle from the database. A service may open its DB pool cleanly yet **fail to bind its port**, or bind the port while readiness does not yet permit business requests.

~~~ts
// src/adapters/http/http-server-resource.ts
import { createServer, type Server } from "node:http";
import type { Express } from "express";
import type { ManagedResource } from "../../bootstrap/managed-resource";

export class HttpServerResource implements ManagedResource {
  readonly name = "http-server";
  readonly server: Server;

  constructor(app: Express, private readonly port: number) {
    this.server = createServer(app);
    this.server.requestTimeout = 30000;
    this.server.headersTimeout = 10000;
  }

  async open(): Promise<void> {
    await new Promise<void>((resolve, reject) => {
      const onError = (error: Error) => reject(error);
      this.server.once("error", onError);
      this.server.listen(this.port, () => {
        this.server.off("error", onError);
        resolve();
      });
    });
  }

  async close(): Promise<void> {
    if (!this.server.listening) return;
    await new Promise<void>((resolve, reject) => {
      this.server.close((error) => {
        if (error) reject(error);
        else resolve();
      });
      // On Node versions supporting this API, close idle keep-alive sockets.
      this.server.closeIdleConnections?.();
    });
  }
}
~~~

This example assumes a **modern Node.js version** supporting these APIs. Verify timeouts and `close` behavior on your deployed Node version—especially keep-alive connections, WebSockets, Server-Sent Events, and long-running requests.

**Do not call `closeAllConnections` immediately upon receiving `SIGTERM`** if you want in-flight requests to finish. Force-closing is a last resort after an explicitly managed deadline when draining cannot wait forever.

### 10.1. Connection types that `server.close` may not finish alone

- Upgraded WebSockets may need closing via a dedicated WebSocket server.
- SSE/long polling may require telling clients to reconnect and ending streams cleanly.
- gRPC streaming uses its own library drain/cancel mechanisms.
- A request holding a long transaction can stall shutdown or require hitting a deadline.

Therefore **closing the listener does not mean all work has stopped**. The application host must know which work groups must drain before releasing underlying resources.

## 11. Readiness, liveness, and staged startup

### 11.1. Three states to distinguish

| Mechanism | Question it answers | Typical usage |
| --- | --- | --- |
| **Startup check** | Has the process initialized all required components yet? | Avoid running health probes before boot completes |
| **Readiness** | Can this instance accept the traffic routed to it? | Load balancer/orchestrator removes instance from rotation |
| **Liveness** | Is the process stuck/broken in a way requiring a restart? | Restart deadlocked/corrupted processes that cannot self-heal |

Do not fail **`/live`** just because a single database query temporarily timed out; restarting all replicas at once can overload pools and databases. Conversely, readiness must not return 200 when there is no way to fulfill mandatory requests.

### 11.2. A simple HTTP health adapter

~~~ts
// src/adapters/http/create-http-app.ts
import express from "express";
import type { GetEnrollment } from "../../application/get-enrollment";

export type RuntimeReadiness = { ready: boolean };

export function createHttpApp(
  useCase: GetEnrollment,
  readiness: RuntimeReadiness,
) {
  const app = express();
  app.disable("x-powered-by");

  app.get("/live", (_req, res) => {
    res.status(200).json({ status: "alive" });
  });

  app.get("/ready", (_req, res) => {
    res.status(readiness.ready ? 200 : 503).json({
      status: readiness.ready ? "ready" : "not_ready",
    });
  });

  // Business route: real authentication middleware must
  // verify identity before constructing Use Case input.
  app.get(
    "/enrollments/:enrollmentId",
    verifiedAuthenticationMiddleware,
    async (req, res, next) => {
      if (!readiness.ready) {
        res.status(503).json({ code: "SERVICE_UNAVAILABLE" });
        return;
      }

      try {
        const actor = res.locals.verifiedActor;
        // Assumes middleware already verified and validated actor.
        const result = await useCase.execute({
          enrollmentId: req.params.enrollmentId,
          actor: {
            learnerId: actor.learnerId,
            tenantId: actor.tenantId,
          },
        });
        if (!result) {
          res.status(404).json({ code: "ENROLLMENT_NOT_FOUND" });
          return;
        }
        res.status(200).json({
          enrollmentId: result.enrollmentId,
          courseId: result.courseId,
          status: result.status,
        });
      } catch (error) {
        next(error);
      }
    },
  );

  return app;
}
~~~

**Important assumption:** `verifiedAuthenticationMiddleware` is a component that **must be genuinely implemented** in the inbound adapter: verifying token/session signatures, issuer/audience/expiry, and relevant claims. Never read `learnerId`/`tenantId` from the request body or a self-asserted header and place them into `res.locals`. The route also needs runtime UUID validation and an error middleware that never leaks SQL/stack traces, omitted here to keep the focus on lifecycle.

Readiness state is **infrastructure metadata**; the Use Case does not import it, flip `ready=true`, or decide Node/Kubernetes health probes.

### 11.3. Distinguish startup checks from runtime dependency health

`SELECT 1` at startup proves the database **was reachable at that instant**. It does not guarantee the database stays healthy throughout the process lifetime. When connections drop later, adapters need bounded timeouts/retries; health policy can mark the instance degraded/unready if mandatory dependencies are lost.

Never run heavy SQL queries or call every downstream API inside a liveness endpoint. Expensive probes can become extra load right when the system is already struggling.

## 12. Composition root opens resources in dependency order

Suppose the system needs a PostgreSQL pool, a background outbox worker, and an HTTP server. Ideal sequence:

~~~text
START:
  1. Validate config and secrets
  2. Open PostgreSQL pool and verify access
  3. Connect mandatory broker/cache (if any)
  4. Start Outbox Worker using opened dependencies
  5. Start HTTP listener
  6. Mark readiness = true

STOP:
  1. Mark readiness = false
  2. HTTP stops accepting new requests, drains in-flight requests
  3. Outbox Worker stops claiming jobs, drains/acks or requeues
  4. Close dedicated broker/cache connections
  5. Close PostgreSQL pool after no callers hold borrowed connections
~~~

For many deployments, a short wait **allows the orchestrator to observe unready status and remove the instance from the load balancer** before closing the listener. That is **deployment propagation delay**, not a substitute for controlled draining.

### 12.1. Sample bootstrap

~~~ts
// src/bootstrap/main.ts — illustrative wiring structure
import { GetEnrollment } from "../application/get-enrollment";
import { PgEnrollmentLookup } from "../adapters/db/pg-enrollment-lookup";
import { PostgresResource } from "../adapters/db/postgres-resource";
import { HttpServerResource } from
  "../adapters/http/http-server-resource";
import { createHttpApp } from
  "../adapters/http/create-http-app";
import { ResourceRegistry } from "./resource-registry";
import { loadValidatedRuntimeConfig } from "./runtime-config";

export async function bootstrap() {
  const config = loadValidatedRuntimeConfig();
  const registry = new ResourceRegistry();
  const readiness = { ready: false };

  try {
    const postgres = new PostgresResource({
      connectionString: config.databaseUrl,
      maxConnections: config.dbPoolMax,
    });
    await registry.open(postgres);

    // Construct remaining adapters AFTER the pool is registered.
    // If construction throws, catch still cleans up the opened pool.
    const repository = new PgEnrollmentLookup(postgres.pool);
    const useCase = new GetEnrollment(repository);
    const app = createHttpApp(useCase, readiness);
    const http = new HttpServerResource(app, config.httpPort);

    // If mandatory cache/broker/worker exist, open them here,
    // BEFORE opening the HTTP server and marking readiness.
    await registry.open(http);
    readiness.ready = true;

    return {
      readiness,
      registry,
      stop: async () => {
        readiness.ready = false;
        await registry.close();
      },
    };
  } catch (error) {
    readiness.ready = false;
    try {
      await registry.close();
    } catch (cleanupError) {
      throw new AggregateError(
        [error, cleanupError],
        "STARTUP_AND_CLEANUP_FAILED",
      );
    }
    throw error;
  }
}
~~~

`loadValidatedRuntimeConfig` is an **illustrative component** defined in Section 19 to validate environment variables, ports, and pool limits before creating resources. Never store sensitive config values in Domain, and never print raw database URLs on error.

**Key safeguard:** the registry registers each resource before calling `open`; if PostgreSQL or the HTTP listener partially opens and then fails, cleanup still runs. Adapters and the HTTP app are also constructed inside the `try` block **after the pool is registered** so any construction error still triggers cleanup. HTTP opens **after PostgreSQL**, so it closes **before PostgreSQL**, respecting dependency order.

### 12.2. Adding cache/workers

~~~ts
// Pseudocode wiring in bootstrap, after opening postgres:
await registry.open(redisResource);
await registry.open(outboxWorkerResource);
await registry.open(httpResource);
readiness.ready = true;

// Registry closes in reverse order:
// HTTP -> Worker -> Redis -> PostgreSQL.
~~~

This pseudocode extends the previous example; it is **not** a block meant to run alongside the existing bootstrap. Include only resources that actually belong to this process; if a worker is a separate deployment, it must have its own composition root and lifecycle.

## 13. Graceful shutdown: do not just call `process.exit()`

In orchestrated environments, a process can receive **`SIGTERM`** during rollouts, scale-downs, or planned maintenance. Shutdown must:

1. Flip readiness to **false** to shed new traffic.
2. Stop accepting new requests/jobs.
3. Let in-flight work finish within a deadline.
4. Stop workers/consumers, ACK/NACK or ensure unfinished work can retry.
5. Close dependency connections after their consumers have stopped.
6. Emit final metrics/logs and exit with the appropriate exit code.

**Never close the database before stopping HTTP/workers**, because active requests can lose connections mid-transaction.

### 13.1. Idempotent signal handling

~~~ts
// src/bootstrap/entrypoint.ts — illustrative
import { bootstrap } from "./main";

async function main(): Promise<void> {
  const running = await bootstrap();
  let shutdown: Promise<void> | undefined;

  function requestShutdown(_reason: string): Promise<void> {
    if (shutdown) return shutdown;

    // Mark unready immediately upon starting shutdown.
    running.readiness.ready = false;
    shutdown = running.stop();
    return shutdown;
  }

  for (const signal of ["SIGTERM", "SIGINT"] as const) {
    process.on(signal, () => {
      void requestShutdown(signal).catch((_error) => {
        // Log/metric with secrets filtered; report failed exit status.
        process.exitCode = 1;
      });
    });
  }
}

void main().catch((_error) => {
  // Log only safe info: never print credentials or URLs with secrets.
  process.exitCode = 1;
});
~~~

This minimal pattern illustrates **sharing one shutdown Promise** and not calling exit immediately on signal arrival. In production:

- Register signal handlers early enough not to drop signals during startup.
- Configure a **shutdown deadline** and monitor hung processes; never wait forever.
- Ensure requests cannot start new transactions after draining begins.
- Handle work outside the HTTP server (SSE/WebSockets, schedulers, workers).
- Choose final forced-termination handling per orchestrator and configured grace periods.

**Setting `process.exitCode` alone will not force a hung process to exit.** When resources refuse to close, use deadlines, appropriate force-close mechanisms, and supervisor termination after the grace period. Never call `process.exit(0)` before cleanup, as it can cut off commits, log flushes, or ACKs.

### 13.2. Shutdown timeouts do not erase in-flight work

Suppose the drain limit is 20 seconds:

- Requests finishing before the deadline: send responses and release connections normally.
- Unfinished requests: cancel per policy, return errors if sockets remain open, or let clients retry with idempotency keys.
- Transactions that may have committed while the client missed the ACK: **reconcile outcome** before replaying non-idempotent side effects.
- In-progress outbox jobs: keep events durable so another worker can resume; consumers must deduplicate redeliveries.

A timeout is a **wait boundary**, not a guarantee that transactions rolled back or messages were not sent.

## 14. Background workers: lifecycles must end before their dependencies

An outbox worker uses the database and broker to read events, publish messages, and record status. If the composition root closes the pool before the worker stops, the worker can throw errors mid-processing.

### 14.1. Worker Resource with stop signal

~~~ts
// src/adapters/jobs/outbox-worker-resource.ts
import type { ManagedResource } from "../../bootstrap/managed-resource";

export class OutboxWorkerResource implements ManagedResource {
  readonly name = "outbox-worker";
  private readonly controller = new AbortController();
  private running: Promise<void> | undefined;
  private closed = false;

  constructor(
    private readonly runLoop: (signal: AbortSignal) => Promise<void>,
    private readonly onFailure: (error: unknown) => void,
  ) {}

  async open(): Promise<void> {
    if (this.running) throw new Error("WORKER_ALREADY_STARTED");
    this.running = this.runLoop(this.controller.signal);

    // Prevent background rejections from becoming unhandled rejections.
    void this.running.then(
      () => {
        if (!this.controller.signal.aborted) {
          this.onFailure(new Error("WORKER_EXITED_UNEXPECTEDLY"));
        }
      },
      (error) => {
        if (!this.controller.signal.aborted) this.onFailure(error);
      },
    );
  }

  async close(): Promise<void> {
    if (this.closed) return;
    this.closed = true;
    this.controller.abort();
    if (this.running) await this.running;
  }
}
~~~

**Contract assumption:** `runLoop` observes `AbortSignal`, stops claiming new jobs, and **waits for in-flight jobs** to finish or requeue cleanly before resolving. On intentional shutdown, `runLoop` should **return normally** rather than throwing an `AbortError` treated as a failure; if it throws, `close()` propagates an error that the host must classify. Calling `abort()` alone is insufficient if the implementation ignores cancellation; in that case `close()` can hang forever.

An unexpected worker failure must report through `onFailure` so the host transitions operational state, marks unready, or initiates shutdown per policy. **Never swallow errors and keep `readiness = true` indefinitely** when a mandatory capability has stopped running.

### 14.2. Cancellation is not rollback

`AbortSignal` is used to **request** work cancellation. It does not guarantee:

- That an in-progress SQL `COMMIT` rolled back.
- That an external vendor receiving a request did not execute it.
- That a message was not ACKed or sent.

For operations with side effects, rely on transactions, idempotency, outboxes, and reconciliation. Never treat cancellation as a substitute for data consistency mechanisms.

### 14.3. Independent workers should have independent hosts

If the platform deploys the API, outbox publisher, and batch processor as separate processes, each process owns its own **composition root, pool, health policy, and shutdown**. Never rely on a system-wide singleton assuming direct sharing across OS processes; singletons apply only within a single configured process/DI container.

## 15. Connection loss, reconnects, and circuit breakers

Connections can drop while a process is running: database failover, DNS shifts, firewall timeouts, broker restarts, or expired TLS sessions. Resource lifecycle is not merely **open once, close once**.

### 15.1. Distinguish three error types

| Category | Examples | Appropriate policy |
| --- | --- | --- |
| **Configuration error** | Bad credentials, certificates, URLs | Fail startup with safe logging; no infinite retries |
| **Transient error** | Network glitch, broker down for seconds | Bounded retries with backoff; mark degraded |
| **Indeterminate write outcome** | Disconnect after `COMMIT` or publish | Reconcile via key/idempotency; never assume rollback |

Avoid building an infinite reconnect loop that keeps creating timers or sockets without closing old resources. Libraries often have built-in reconnect strategies; adapters should use them intentionally and observe state.

### 15.2. Timeouts and retry budgets

For an API with a 2-second latency budget, a repository call waiting 10 seconds and a gateway retrying 5 times makes no sense. Allocate an **overall deadline budget** across requests, I/O components, and shutdown.

- Connection acquire timeout: cap time waiting to borrow from the pool.
- Query/statement timeout: cap runaway queries in the database.
- Gateway request timeout: never let outbound HTTP hang forever.
- Retries: only for eligible errors, with backoff/jitter and max attempt limits.
- Cancellation: pass `AbortSignal`/deadlines through adapters when libraries support them, without leaking HTTP/Node types into Domain models.

If Application genuinely needs a deadline concept to coordinate a Use Case, define an Application-owned **deadline value** or pure abstraction; adapters map it to concrete cancellation primitives. Never force every Domain Entity to accept `AbortSignal` merely because the backend runs on Node.js.

### 15.3. Where do circuit breakers belong?

A circuit breaker for an HTTP Gateway or broker controls **infrastructure availability**. It can live inside an adapter or an outer wrapper with state, metrics, and retry policy. The Use Case can receive a semantic **`DEPENDENCY_UNAVAILABLE`** error code, without importing a circuit breaker library.

## 16. Testing `ResourceRegistry`: right order, exactly once

The registry can be tested completely using fake `ManagedResource` objects; no real PostgreSQL or HTTP listener is needed to prove **ownership logic**.

### 16.1. Open in order and close in reverse

~~~ts
// tests/bootstrap/resource-registry.test.ts
import { it, expect } from "vitest";
import { ResourceRegistry } from
  "../../src/bootstrap/resource-registry";

it("closes in reverse dependency order", async () => {
  const events: string[] = [];
  const fake = (name: string) => ({
    name,
    open: async () => { events.push("open:" + name); },
    close: async () => { events.push("close:" + name); },
  });

  const registry = new ResourceRegistry();
  await registry.open(fake("postgres"));
  await registry.open(fake("worker"));
  await registry.open(fake("http"));
  await registry.close();

  expect(events).toEqual([
    "open:postgres",
    "open:worker",
    "open:http",
    "close:http",
    "close:worker",
    "close:postgres",
  ]);
});
~~~

### 16.2. Failed startup still releases opened resources

~~~ts
import { it, expect } from "vitest";
import { ResourceRegistry } from
  "../../src/bootstrap/resource-registry";

it("cleans up partially opened resources on startup failure", async () => {
  const events: string[] = [];
  const registry = new ResourceRegistry();

  await registry.open({
    name: "postgres",
    open: async () => { events.push("open:postgres"); },
    close: async () => { events.push("close:postgres"); },
  });

  await expect(registry.open({
    name: "broker",
    open: async () => {
      events.push("open:broker");
      throw new Error("BROKER_START_FAILED");
    },
    close: async () => { events.push("close:broker"); },
  })).rejects.toThrow("BROKER_START_FAILED");

  await registry.close();
  expect(events).toEqual([
    "open:postgres",
    "open:broker",
    "close:broker",
    "close:postgres",
  ]);
});
~~~

**What this proves:** the registry cleans up properly when the startup caller actually invokes `close()` in its `catch` branch. In the bootstrap example, the `catch` block does exactly that. This test alone does not prove a real Redis or PostgreSQL library releases sockets cleanly; those require separate integration tests.

### 16.3. Calling `close` twice closes only once

~~~ts
import { it, expect } from "vitest";
import { ResourceRegistry } from
  "../../src/bootstrap/resource-registry";

it("is idempotent when two signals request shutdown concurrently", async () => {
  let closes = 0;
  const registry = new ResourceRegistry();
  await registry.open({
    name: "db",
    open: async () => {},
    close: async () => { closes += 1; },
  });

  await Promise.all([registry.close(), registry.close()]);
  expect(closes).toBe(1);
});
~~~

### 16.4. One failing `close` does not block cleanup of other resources

~~~ts
import { it, expect } from "vitest";
import { ResourceRegistry } from
  "../../src/bootstrap/resource-registry";

it("continues closing remaining resources if one close throws", async () => {
  const events: string[] = [];
  const registry = new ResourceRegistry();
  await registry.open({
    name: "postgres",
    open: async () => {},
    close: async () => { events.push("postgres"); },
  });
  await registry.open({
    name: "http",
    open: async () => {},
    close: async () => {
      events.push("http");
      throw new Error("HTTP_CLOSE_FAILED");
    },
  });

  await expect(registry.close()).rejects.toThrow(
    "RESOURCE_SHUTDOWN_FAILED",
  );
  expect(events).toEqual(["http", "postgres"]);
});
~~~

## 17. Integration testing real connection lifecycles

The registry tests above **do not test sockets, pools, or row locks**. Integration tests against PostgreSQL, a real HTTP server, and—if used—Redis/broker sandboxes are required.

### 17.1. Proving connections return to the pool when a transaction throws

A stronger check than counting `release` calls on a mock is creating a pool with **`max = 1`**, throwing inside a transaction, and verifying a connection can be borrowed again.

~~~ts
// tests/integration/connection-release.test.ts
import { Pool } from "pg";
import { it, expect } from "vitest";
import { withTransaction } from
  "../../src/adapters/db/with-transaction";

it("returns connection after transaction callback throws", async () => {
  const pool = new Pool({
    connectionString: process.env.TEST_DATABASE_URL,
    max: 1,
    connectionTimeoutMillis: 1000,
  });

  try {
    await expect(withTransaction(pool, async (tx) => {
      await tx.query("SELECT 1");
      throw new Error("INJECTED_FAILURE");
    })).rejects.toThrow("INJECTED_FAILURE");

    // If the connection leaked, borrowing again from max=1 times out.
    const client = await pool.connect();
    try {
      const result = await client.query("SELECT 1 AS ok");
      expect(result.rows[0].ok).toBe(1);
    } finally {
      client.release();
    }
  } finally {
    await pool.end();
  }
});
~~~

Run tests against a **prepared test database**, never production. Configure acquire timeouts and test timeouts so tests never hang indefinitely. If operations stall on real locks, enforce DB statement timeouts and clean up properly.

### 17.2. Testing readiness over lifecycle stages

Scenarios to automate:

| State | Expected behavior |
| --- | --- |
| Before dependencies connect | `/ready = 503` if listener is open |
| PostgreSQL open, mandatory worker not started | `/ready = 503` |
| Startup complete | `/ready = 200` |
| Shutdown begins | Readiness flips false before draining |
| DB outage after startup | Policy updates readiness/degraded per mandatory dependencies |
| Liveness during brief DB error | Does not fail automatically if process can still recover |
| Listener fails to bind port | Startup fails; already-opened pool must close |

In the Section 12 example, HTTP opens near the end so `/ready` is unreachable during most of startup; that is valid behavior. Readiness does not necessarily have to serve HTTP 503 **before the listener exists**.

### 17.3. Testing request draining

A test can install a handler awaiting a test-controlled Promise:

1. Open the HTTP listener on an ephemeral port.
2. Send a request and confirm the handler has started.
3. Trigger shutdown; mark readiness false and call `server.close()`.
4. Assert the **pool has not closed before the handler finishes**.
5. Resolve the handler's Promise so the response finishes.
6. Assert the server closes, and only then does the pool close.

Never use `sleep` guesses as proof of draining. Use barrier/promise fixtures that deterministically control when handlers start and end. When testing deadlines, use fake timers or test coordinators to bound wait time and prevent CI hangs.

### 17.4. Testing workers processing jobs during shutdown

| Scenario | Expected behavior |
| --- | --- |
| Worker idle when stop arrives | Stops polling/timers and finishes close |
| Worker claimed job, not yet ACKed | Waits for completion or requeues per contract |
| Worker publishes then crashes before ACK | Job may rerun; consumer deduplicates by event ID |
| Broker closes before worker | Test must catch shutdown-order violation |
| Worker loop throws unexpectedly | Host records error; does not silently stay ready |

**Never assume exactly-once delivery** just because only one worker instance runs. During retries or crashes around ACK, messages can reappear.

## 18. Observing and operating resource lifecycles

Without visibility into connection counts and drain durations, leaks typically surface only after the system is overloaded.

### 18.1. Useful metrics and logs

| Metric/event | Purpose |
| --- | --- |
| DB pool total / idle / waiting | Spot pool exhaustion or too many connections |
| Connection acquire latency | See requests waiting long for the pool |
| Query duration / long transaction count | Spot slow queries or prolonged lock holding |
| Redis/Broker reconnect count | Spot flaky connections |
| In-flight HTTP requests | Track drain progress |
| Worker in-flight jobs, queue lag | Gauge backlog during shutdown/restarts |
| Time to readiness | Detect abnormally slow startups |
| Shutdown duration and error count | Spot leaks or hanging `close()` calls |
| Open file descriptors / memory | Detect OS resource leaks |
| Retry count / ambiguous-commit count | Monitor network errors and indeterminate outcomes |

Log state transitions with **resource name, action, duration, normalized error code, and correlation ID**. Never log raw connection strings, passwords, bearer tokens, cookies, or private SQL bind parameters.

### 18.2. Alert on symptoms instead of over-logging

Alert when, for example:

- Pool waiting queue stays elevated over a meaningful window.
- Connection acquisition latency spikes well above baseline.
- An instance fails to become ready within its startup budget.
- A worker exits unexpectedly while the process remains alive.
- Repeated shutdowns exceed deadlines or cleanup throws errors.

Never trigger an immediate restart on a single TCP retry; many transient failover errors self-heal under a proper policy.

## 19. Configuration, secrets, TLS, and access control

The composition root is responsible for reading and validating **technical configuration** before opening connections:

- URLs/hostnames, ports, database names, and connection limits.
- Credentials/secrets from secret managers or controlled environment variables.
- TLS certificates, CAs, verification policies, and rotation.
- Timeouts, retry budgets, idle timeouts, and shutdown grace periods.
- Isolation of environment/test config from production.

### 19.1. Validating config immediately at startup

~~~ts
// src/bootstrap/runtime-config.ts — minimal validation example
export type RuntimeConfig = Readonly<{
  databaseUrl: string;
  httpPort: number;
  dbPoolMax: number;
}>;

export function loadValidatedRuntimeConfig(): RuntimeConfig {
  const databaseUrl = process.env.DATABASE_URL;
  const httpPort = Number(process.env.PORT ?? "3000");
  const dbPoolMax = Number(process.env.DB_POOL_MAX ?? "10");

  if (!databaseUrl || !databaseUrl.trim()) {
    throw new Error("MISSING_DATABASE_CONFIG");
  }
  if (
    !Number.isSafeInteger(httpPort) ||
    httpPort < 1 || httpPort > 65535
  ) {
    throw new Error("INVALID_PORT");
  }
  if (
    !Number.isSafeInteger(dbPoolMax) ||
    dbPoolMax < 1 || dbPoolMax > 100
  ) {
    throw new Error("INVALID_DB_POOL_MAX");
  }
  return { databaseUrl, httpPort, dbPoolMax };
}
~~~

The 1–100 pool range here is only an illustrative **config sanity guard**; real limits must be sized from database capacity and replica count. TLS config also requires its own schema and checks when deployed.

### 19.2. Secrets have their own lifecycle

When credentials expire or rotate, merely **updating a config string** does not re-authenticate existing open connections. Adapters may need mechanisms to open fresh connections, drain old pools, or coordinate controlled restarts. That is an operations/security concern in the infrastructure layer, never a reason to modify Domain logic when changing a database password.

Never include full connection URLs in exception text or telemetry. When identifying targets, log logical resource/cluster labels instead of secrets.

## 20. Common counterexamples to watch out for

| Counterexample | Consequence | Better design |
| --- | --- | --- |
| `new PrismaClient`/`Pool` per request | Connection explosion, hard shutdown | One host-owned pool/client shared by adapters |
| Use Case calls `connect()`/`disconnect()` | Domain/Application tied to framework lifecycle | Composition root manages lifecycle |
| Repo calls `pool.end()` after each query | Other requests lose the pool | Repo only borrows and releases connections |
| Missing `finally` when borrowing connections | Leaks when queries/transactions throw | `try`/`finally`, proper release/discard |
| Starting HTTP before mandatory deps are ready and marking ready | Takes traffic and serves mass errors | Dependency-ordered startup, ready last |
| `/live` queries the database | DB outage causes restart loop | Liveness for process health, readiness for serving |
| Closing DB before HTTP/workers | Mid-flight request/job failures | Close in reverse dependency order |
| Signal handler calls `process.exit(0)` immediately | Aborts commits, ACKs, log flushes | Controlled drain and deadline |
| Singleton stores transaction client in mutable field | Concurrent requests corrupt transactions | Transaction client per operation |
| Treating `AbortSignal` as rollback | Commit may have succeeded | Reconciliation/idempotency |
| Unmonitored infinite Redis reconnects | Hung startup or growing pending work | Retry budget, metrics, degraded policy |
| Creating timers/workers without unsubscribing/canceling | Process refuses to exit or runs post-shutdown | `ManagedResource` stop/cancel |
| Retrying all DB errors during shutdown | New work starts while draining | Reject new work, retry only within valid deadlines |
| Testing only a fake registry and claiming no pool leaks | Mocks lack real sockets/locks | Integration tests with `max=1` pool and shutdown |

## 21. Resource and connection review checklist

- [ ] Every socket, pool, listener, worker, or timer has a clear **owner** and `close` responsibility.
- [ ] Domain and Application never import Node `process`, HTTP servers, PostgreSQL/Redis clients, or SDK lifecycles.
- [ ] Adapters implement inner-defined ports; composition root wires implementations.
- [ ] Pools are shared at **process scope**, never created per request.
- [ ] Connections/transaction clients are borrowed and released in `try`/`finally`, never held in shared singleton fields.
- [ ] Startup enforces configuration validation, connectivity checks, and explicit readiness policy.
- [ ] Partially opened resources that fail are still cleaned up; partial startup leaks no connections.
- [ ] Resources close in **reverse dependency order**; one failing `close` never blocks closing others.
- [ ] Shutdown is idempotent across multiple signals or multiple trigger paths.
- [ ] HTTP/workers stop accepting work before pools/brokers close; in-flight work drains within a deadline.
- [ ] Policies exist for WebSockets/SSE/streams, timers, and background jobs if used.
- [ ] Liveness does not blindly depend on every downstream service; readiness reflects true serving capacity.
- [ ] Timeouts/retries/cancellation stay within request budgets and never equate cancellation with rollback.
- [ ] Credentials/TLS/secrets are managed and logged safely; rotation has a defined procedure.
- [ ] Unit tests exist for the registry, and integration tests cover connection leaks, startup failures, draining, and real DBs.
- [ ] Metrics track pool waiting/idle, reconnects, in-flight jobs, and shutdown duration.
- [ ] Import graph enforces the Dependency Rule automatically in CI.

## 22. Practice exercises

A learning enrollment service uses NestJS or Express with the following behavior:

~~~ts
// INTENTIONALLY WRONG example illustrating multiple lifecycle bugs.
app.post("/enrollments", async (req, res) => {
  const pool = new Pool({ connectionString: process.env.DATABASE_URL });
  const client = await pool.connect();
  await client.query("BEGIN");
  await client.query("INSERT INTO enrollments (...) VALUES (...)");
  await emailGateway.sendEmail(req.body.email);
  await client.query("COMMIT");
  res.status(201).json({ ok: true });
  // Neither client.release() nor pool.end().
});

process.on("SIGTERM", () => process.exit(0));
~~~

**Tasks:**

1. Identify at least **six flaws** involving the Dependency Rule, resource ownership, transactions, side effects, and shutdown.
2. Draw an ownership diagram for the HTTP Server, pool, borrowed connection, transaction, worker, and presenter; specify each resource's scope.
3. Define `EnrollmentRepository`/`RegistrationTransaction` ports in Application; place implementations and all SQL calls inside adapters.
4. Write a `PostgresResource` with `open`/`close` and a `ResourceRegistry` that opens by dependency and closes in reverse order.
5. Design startup failure handling when DB fails, Redis fails, or HTTP fails to bind its port; state which resources need cleanup.
6. Write graceful shutdown when `SIGTERM` arrives mid-transaction; specify what happens if the deadline expires.
7. Explain why a throwing transaction callback must still release its client; write an integration test with `max=1` pool.
8. Design separate readiness and liveness probes. If Redis is only an optional cache, should readiness fail when Redis briefly drops? Argue from the contract.
9. Write registry unit tests for close order, partial startup open, and double shutdown.
10. Suppose 8 replicas run with pool `max=15`; compute the maximum connection budget and list other connection consumers to reserve headroom for.
11. Propose how the outbox worker stops safely after claiming a job not yet ACKed; how are replays handled?
12. Design metrics/alerts to detect pool leaks and workers refusing to stop, ensuring logs never expose credentials.

**Self-assessment hint:** if Express/NestJS or PostgreSQL is replaced, Domain and Use Cases preserve their logic. On startup failure, zero orphaned pools or sockets remain. When `SIGTERM` arrives, the instance stops admitting new work, handles active work in a controlled way, and only then closes the connections that work depended on. Any borrowed connection always returns to the pool whether operations succeed or fail.

## 23. Summary

In Clean Architecture, **managing resources and connection lifecycles belongs to the technical responsibility layer**, primarily Infrastructure Adapters and the Composition Root/Application Host. Domain protects business policies; Application expresses needs via ports; adapters perform I/O; and the host handles pool creation, listener startup, startup sequencing, readiness, and graceful shutdown.

A resilient design requires **clear ownership, proper scoping, dependency-ordered startup, reverse-order shutdown, partial-startup cleanup, guaranteed connection release on every branch, and idempotent, deadline-bounded shutdown**. Readiness/liveness, retries, cancellation, outboxes, and observability help systems withstand operational failures without dragging framework details into business logic. Unit tests protect lifecycle orchestration logic; integration tests against real databases and brokers prove resources are released and in-flight work completes cleanly.
