# Binding Ports to Adapters and Resolving Multiple Implementations Through Explicit Configuration

A Clean Architecture system typically has multiple layers that need to be **wired together**: Controllers call Use Cases, Use Cases depend on Repository/Gateway **ports**, and SQL, email, object storage, or frameworks supply **adapters** implementing those ports. When multiple implementations exist—for instance, PostgreSQL and in-memory versions of a port, or an HTTP provider and SMTP for a Gateway—the practical question is: **who selects the implementation, using what configuration, and when?**

The central answer is the **Composition Root**: a place in the **outermost ring**, usually in bootstrap/main, that constructs objects, validates configuration, and wires dependencies from the outside inward. The business core does not decide on its own "whether to use PostgreSQL or in-memory," nor does it pull from a container to locate dependencies at runtime.

This lesson belongs to the **Composition Root** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module. The module's goal is applying Clean Architecture under the **Dependency Rule** to separate Entities, Use Cases, boundaries, and adapters from UI, databases, and frameworks; testing dependencies and refactoring for easier change. The immediate topic is **"Binding ports to adapters and resolving multiple implementations through explicit configuration"**.

**Learning objectives:** explain where dependencies are registered and instantiated; design ports around consumer needs; select implementations through typed configuration that checks early and avoids silent fallbacks; manage scopes/lifecycles; handle two implementations of the same port; test wiring, production configuration, and dependency boundaries.

## 1. What Exactly Does a Composition Root Do?

The Composition Root is the **central point that instantiates and wires the application's object graph**. It typically performs the following tasks:

1. Reads, parses, and **validates environment configuration**.
2. Creates peripheral resources such as DB pools, HTTP clients, and SMTP transports.
3. Instantiates adapters such as `SqlCourseReader` or `HttpAnnouncementSender`.
4. Binds the chosen adapters to the **ports** required by Application.
5. Instantiates Use Cases/Interactors and Input Adapters, Presenters, and Workers.
6. Registers routes, message handlers, or CLI commands.
7. Defines ownership and how resources are closed on application shutdown.
8. Refuses to start when configuration is missing, conflicting, or unsafe.

Key point: the Composition Root **is allowed to know both the inside and the outside**. It is the assembly point, not the place to implement business policies.

~~~mermaid
flowchart TB
    MAIN["Composition Root / Bootstrap"] --> UC["NotifyCourseOwner Use Case"]
    MAIN --> SQL["SqlCourseReader adapter"]
    MAIN --> MEM["InMemoryCourseReader adapter"]
    MAIN --> HTTP["HttpAnnouncementSender adapter"]
    MAIN --> SMTP["SmtpAnnouncementSender adapter"]
    UC --> CR["CourseReader port<br/>Application"]
    UC --> NS["CourseNoticeSender port<br/>Application"]
    SQL --> CR
    MEM --> CR
    HTTP --> NS
    SMTP --> NS
    UC --> COURSE["Course Entity<br/>Domain"]
    SQL --> COURSE
    MEM --> COURSE
~~~

Arrows represent **source-code dependencies**. At runtime, only **one concrete choice per binding** is used in an object graph, unless intentionally designed otherwise. It does not mean every adapter must be instantiated simultaneously in production.

## 2. The Dependency Rule and Dependency Injection Are Two Different Things

The **Dependency Rule** is an architectural rule: source code in inner rings must not depend on outer rings. **Dependency Injection (DI)** is the technique of supplying a dependency via a constructor, function parameter, or equivalent.

A system can use a DI container and still violate the Dependency Rule if a Use Case accepts `PrismaClient` or imports `SmtpAnnouncementSender`. Conversely, a Composition Root written with a handful of `new` statements can adhere strictly to the Dependency Rule.

~~~typescript
// Application knows only the interface it needs.
export interface CourseReader {
  findById(courseId: string): Promise<Course | null>;
}

export class NotifyCourseOwner {
  constructor(private readonly courses: CourseReader) {}
  // ...
}
~~~

~~~typescript
// Main: the place permitted to know implementations.
const reader: CourseReader = new SqlCourseReader(database);
const useCase = new NotifyCourseOwner(reader);
~~~

Practical rule: **ports belong to the inner consumer, while the decision binding concrete classes lives on the outside**.

## 3. Anti-Example: Use Case Selecting an Adapter Itself

~~~typescript
// ANTI-EXAMPLE: Application depends on environment and SQL.
import { SqlCourseReader } from "../adapters/persistence/SqlCourseReader";
import { InMemoryCourseReader } from "../adapters/test/InMemoryCourseReader";

export class NotifyCourseOwnerBad {
  private readonly reader =
    process.env.NODE_ENV === "production"
      ? new SqlCourseReader(globalDb)
      : new InMemoryCourseReader([]);

  // ...
}
~~~

Problems:

- Application imports concrete adapters and potentially DB/SDKs.
- Unit tests must manipulate environment variables and global state.
- Swapping DBs forces modifying the Use Case.
- Configuration scatters across many classes, obscuring which implementation production actually runs.
- Ad-hoc resource creation can cause each Use Case to open its own pool or SMTP client.
- Misconfiguration risks silently running with a fake adapter.

**Minimal code does not mean low coupling.** Moving selection to the composition root keeps the Use Case aware only of ports.

### Another Anti-Example: Service Locator

~~~typescript
// ANTI-EXAMPLE: hidden dependencies resolved at runtime.
export class NotifyCourseOwnerBad {
  async execute(input: Input) {
    const reader = GlobalContainer.resolve("courseReader");
    const sender = GlobalContainer.resolve("noticeSender");
    // ...
  }
}
~~~

The constructor hides dependencies, missing-binding errors surface only at runtime, tests require a global container, and Application depends on the service-lookup mechanism. **Using a container inside the Composition Root is fine; having the Use Case query the container itself is the problem.**

## 4. When Multiple Implementations Exist, Distinguish Two Different Problems

Having two implementations of a port does not necessarily mean **picking arbitrarily per request**.

| Problem | Example | Usually appropriate solution |
| --- | --- | --- |
| **Select one implementation at bootstrap** | PostgreSQL in production, in-memory in tests | Discriminated config + factory in Composition Root |
| **Select per deployment environment** | HTTP provider in production, SMTP in staging | Validated deployment configuration |
| **Two implementations coexist for two roles** | Read replica for public queries, primary for commands | Separate ports / qualifiers / factories by explicit role |
| **Select per tenant or runtime policy** | Region A uses provider A, region B uses B | Dedicated Routing Gateway, no branching inside Use Case |
| **Controlled rollout/canary** | 10% of commands use adapter B | Outer-ring router + sticky decision/observability |
| **Fallback on provider failure** | Try backup provider | Only when semantics/idempotency guarantee safety |

A `switch(config.kind)` at startup **is very different** from letting a Use Case branch on `process.env` or vendor settings.

## 5. Walkthrough Example: Notifying Course Owners After Publication

Suppose the platform emits an outbox event `CoursePublished` after a Course publication transaction. A worker receives the event and runs the `NotifyCourseOwner` Use Case:

- The Course must be in `PUBLISHED` status.
- The recipient is the course owner's email read from controlled data.
- Each event has a stable `deliveryId` for reconciliation.
- The Course can be read via PostgreSQL or an in-memory adapter for tests.
- Notifications can be sent via an HTTP notification service or SMTP.
- A provider accepting a send request **does not mean the email has been delivered**.

This example is chosen because it has **two independent ports**, and **each port has multiple implementations**. Use Case policies stay identical across every combination.

~~~text
Outbox Worker
   → NotifyCourseOwner
       → CourseReader            → SqlCourseReader | InMemoryCourseReader
       → CourseNoticeSender      → HttpAnnouncementSender | SmtpAnnouncementSender
~~~

**Note:** this is a post-commit outbox processing flow, not sending email before the Course publication transaction commits. Classes in the example are illustrative; real adapters must match the project's chosen SDKs/drivers.

## 6. Domain Entity Does Not Pick Databases or Email Providers

~~~typescript
// domain/Course.ts
export type CourseStatus = "DRAFT" | "PUBLISHED";

export type CourseSnapshot = Readonly<{
  id: string;
  title: string;
  ownerEmail: string;
  status: CourseStatus;
}>;

export type PublishedCourseNotice = Readonly<{
  courseId: string;
  courseTitle: string;
  recipientEmail: string;
}>;

export class Course {
  constructor(private readonly state: CourseSnapshot) {
    if (!state.id.trim() ||
        !state.title.trim() ||
        !state.ownerEmail.trim() ||
        (state.status !== "DRAFT" &&
         state.status !== "PUBLISHED")) {
      throw new Error("INVALID_COURSE");
    }
  }

  publishedNotice(): PublishedCourseNotice | null {
    if (this.state.status !== "PUBLISHED") return null;

    return Object.freeze({
      courseId: this.state.id,
      courseTitle: this.state.title,
      recipientEmail: this.state.ownerEmail
    });
  }
}
~~~

The Entity enforces the condition "notify only for published courses." It needs no knowledge of SQL rows, SMTP envelopes, HTTP headers, JSON, or runtime configuration.

In real systems, `Course` might manage additional publication invariants, versions, history, and ownership. This lesson narrows statuses to focus on **dependency wiring**, without prescribing Aggregate boundaries for every system.

## 7. Ports Owned by Application

~~~typescript
// application/ports/NotificationPorts.ts
import { Course } from "../../domain/Course";

export interface CourseReader {
  findById(courseId: string): Promise<Course | null>;
}

export type CourseNoticeCommand = Readonly<{
  deliveryId: string;
  courseId: string;
  courseTitle: string;
  recipientEmail: string;
}>;

export type NoticeQueueOutcome =
  | Readonly<{ kind: "ACCEPTED"; receiptId: string }>
  | Readonly<{
      kind: "THROTTLED";
      retryAfterSeconds?: number;
    }>
  | Readonly<{ kind: "INVALID_RECIPIENT" }>
  | Readonly<{ kind: "UNKNOWN" }>;

export interface CourseNoticeSender {
  queueCoursePublished(
    command: CourseNoticeCommand
  ): Promise<NoticeQueueOutcome>;
}
~~~

Neither port **knows** how SQL runs or which status codes SMTP/HTTP return. Another adapter only needs to preserve the contract's semantics; it does not need the same library.

**Do not put technology parameters into ports:**

~~~typescript
// ANTI-EXAMPLE
interface CourseNoticeSenderBad {
  send(
    smtpHost: string,
    httpUrl: string,
    sdkConfig: unknown,
    sqlTransaction: unknown
  ): Promise<unknown>;
}
~~~

A port should only ask for the **capability the Use Case needs**, never force the Use Case to pass adapter implementation details.

## 8. Use Case Is Unaware of Which Implementation Is Bound

~~~typescript
// application/NotifyCourseOwner.ts
import {
  CourseReader,
  CourseNoticeSender
} from "./ports/NotificationPorts";

export type NotifyCourseOwnerInput = Readonly<{
  courseId: string;
  deliveryId: string;
}>;

export type NotifyCourseOwnerResult =
  | Readonly<{ kind: "QUEUED"; receiptId: string }>
  | Readonly<{
      kind: "SKIPPED";
      reason: "INVALID_INPUT" | "NOT_FOUND" | "NOT_PUBLISHED";
    }>
  | Readonly<{ kind: "RETRY"; retryAfterSeconds?: number }>
  | Readonly<{ kind: "FAILED"; reason: "INVALID_RECIPIENT" }>
  | Readonly<{ kind: "RECONCILE" }>;

export class NotifyCourseOwner {
  constructor(
    private readonly courses: CourseReader,
    private readonly notices: CourseNoticeSender
  ) {}

  async execute(
    input: NotifyCourseOwnerInput
  ): Promise<NotifyCourseOwnerResult> {
    if (typeof input.courseId !== "string" ||
        !input.courseId.trim() ||
        typeof input.deliveryId !== "string" ||
        !input.deliveryId.trim()) {
      return { kind: "SKIPPED", reason: "INVALID_INPUT" };
    }

    const course = await this.courses.findById(input.courseId);
    if (course === null) {
      return { kind: "SKIPPED", reason: "NOT_FOUND" };
    }

    const details = course.publishedNotice();
    if (details === null) {
      return { kind: "SKIPPED", reason: "NOT_PUBLISHED" };
    }

    const outcome = await this.notices.queueCoursePublished({
      deliveryId: input.deliveryId,
      ...details
    });

    switch (outcome.kind) {
      case "ACCEPTED":
        return { kind: "QUEUED", receiptId: outcome.receiptId };
      case "THROTTLED":
        return {
          kind: "RETRY",
          retryAfterSeconds: outcome.retryAfterSeconds
        };
      case "INVALID_RECIPIENT":
        return { kind: "FAILED", reason: "INVALID_RECIPIENT" };
      case "UNKNOWN":
        return { kind: "RECONCILE" };
    }
  }
}
~~~

There is no `process.env`, `if (provider === ...)`, or `new SqlCourseReader()`. Regardless of which backend is enabled, the Use Case handles the four defined outcome kinds identically.

**Do not equate `QUEUED` with `DELIVERED`.** An HTTP service or SMTP server confirming acceptance for processing does not mean the message reached the inbox—that belongs to a separate stage. If the Use Case needs delivery confirmation, design a dedicated port and state workflow.

## 9. `CourseReader` Adapter #1: SQL

~~~typescript
// adapters/persistence/SqlCourseReader.ts
import { Course, CourseSnapshot }
  from "../../domain/Course";
import { CourseReader }
  from "../../application/ports/NotificationPorts";

export interface DbClient {
  oneOrNone(
    query: string,
    params: readonly unknown[]
  ): Promise<unknown | null>;
  close(): Promise<void>;
}

function parseCourseRow(raw: unknown): CourseSnapshot {
  if (raw === null || typeof raw !== "object" ||
      Array.isArray(raw)) {
    throw new Error("INVALID_PERSISTED_COURSE");
  }

  const row = raw as Record<string, unknown>;
  if (typeof row.course_id !== "string" ||
      typeof row.title !== "string" ||
      typeof row.owner_email !== "string" ||
      (row.publication_state !== "DRAFT" &&
       row.publication_state !== "PUBLISHED")) {
    throw new Error("INVALID_PERSISTED_COURSE");
  }

  return {
    id: row.course_id,
    title: row.title,
    ownerEmail: row.owner_email,
    status: row.publication_state
  };
}

export class SqlCourseReader implements CourseReader {
  constructor(private readonly db: DbClient) {}

  async findById(courseId: string): Promise<Course | null> {
    const raw = await this.db.oneOrNone(
      "SELECT course_id, title, owner_email, publication_state " +
      "FROM courses WHERE course_id = $1",
      [courseId]
    );

    return raw === null
      ? null
      : new Course(parseCourseRow(raw));
  }
}
~~~

The SQL adapter manages mapping data from the database. It does not decide whether emails are sent via HTTP or SMTP; **binding** belongs to the composition root.

Even though `DbClient` exposes `close()`, **`SqlCourseReader` does not close the connection after each query**. Shared pools/clients are created and closed by the owner of the resource lifecycle, typically the Composition Root or container scope.

## 10. `CourseReader` Adapter #2: In-Memory

~~~typescript
// adapters/inmemory/InMemoryCourseReader.ts
import { Course, CourseSnapshot }
  from "../../domain/Course";
import { CourseReader }
  from "../../application/ports/NotificationPorts";

export class InMemoryCourseReader implements CourseReader {
  private readonly records: Map<string, CourseSnapshot>;

  constructor(seed: readonly CourseSnapshot[]) {
    this.records = new Map(
      seed.map(item => [item.id, { ...item }])
    );
  }

  async findById(courseId: string): Promise<Course | null> {
    const row = this.records.get(courseId);
    return row ? new Course({ ...row }) : null;
  }
}
~~~

This version is useful in unit/lightweight integration tests or offline demos. It is not real persistence: process restarts wipe state, and it lacks constraints, isolation, or DB permissions.

**Crucial production guard:** never silently fall back to in-memory because a database URL is missing and keep running in production. Configuration errors must **fail fast**, preventing false success.

When a fake is needed in unit tests, an object literal implementing `CourseReader` often suffices; not every unit test needs the full Composition Root.

## 11. HTTP Adapter for `CourseNoticeSender`

To avoid coupling to a specific provider, the example uses a technical transport interface **internal to the adapter layer**:

~~~typescript
// adapters/notices/HttpAnnouncementSender.ts
import {
  CourseNoticeCommand,
  CourseNoticeSender,
  NoticeQueueOutcome
} from "../../application/ports/NotificationPorts";

export interface JsonHttpClient {
  post(
    url: string,
    body: unknown,
    token: string,
    timeoutMs: number
  ): Promise<{ statusCode: number; body: unknown }>;
}

function asRecord(value: unknown): Record<string, unknown> {
  if (value === null || typeof value !== "object" ||
      Array.isArray(value)) {
    throw new Error("INVALID_NOTIFICATION_PROVIDER_RESPONSE");
  }
  return value as Record<string, unknown>;
}

export class HttpAnnouncementSender
  implements CourseNoticeSender {
  constructor(
    private readonly http: JsonHttpClient,
    private readonly endpoint: string,
    private readonly token: string,
    private readonly timeoutMs: number
  ) {}

  async queueCoursePublished(
    command: CourseNoticeCommand
  ): Promise<NoticeQueueOutcome> {
    // ASSUMED provider protocol example.
    const result = await this.http.post(
      this.endpoint,
      {
        operation: "course_published",
        delivery_key: command.deliveryId,
        course_id: command.courseId,
        title: command.courseTitle,
        recipient: command.recipientEmail
      },
      this.token,
      this.timeoutMs
    );

    if (result.statusCode === 202) {
      const row = asRecord(result.body);
      if (typeof row.receipt_id !== "string" ||
          !row.receipt_id.trim()) {
        throw new Error("INVALID_NOTIFICATION_PROVIDER_RECEIPT");
      }
      return { kind: "ACCEPTED", receiptId: row.receipt_id };
    }

    if (result.statusCode === 429) {
      // Valid only if provider guarantees 429 means request was not accepted.
      return { kind: "THROTTLED" };
    }

    if (result.statusCode === 422) {
      const row = asRecord(result.body);
      if (row.code === "invalid_recipient") {
        return { kind: "INVALID_RECIPIENT" };
      }
    }

    // Unrecognized failures must not be guessed blindly.
    throw new Error("UNMAPPED_NOTIFICATION_PROVIDER_RESULT");
  }
}
~~~

**Explicitly stated scope limit:** `202`, `429`, `422`, and the response fields represent an **assumed provider contract**, not a universal standard across all APIs. Check the real provider's documentation, especially whether HTTP `429` truly guarantees the request was not processed.

If `JsonHttpClient.post()` times out after sending the request, the outcome may be **unknown**. A lower integration layer can classify exceptions clearly and let the adapter return `UNKNOWN`; never catch every exception into `INVALID_RECIPIENT`. Retries require real idempotency, not merely sending `delivery_key` in JSON.

**The Composition Root does not contain branches handling provider status codes.** The translator/adapter owns that. The root only selects and configures the adapter.

## 12. SMTP Adapter Also Implements the Same Port

An SMTP transport has its own requests, credentials, lifecycle, and errors. Yet it still implements the same inward-facing Application contract.

~~~typescript
// adapters/notices/SmtpAnnouncementSender.ts
import {
  CourseNoticeCommand,
  CourseNoticeSender,
  NoticeQueueOutcome
} from "../../application/ports/NotificationPorts";

export interface SmtpTransport {
  send(
    request: Readonly<{
      from: string;
      to: string;
      subject: string;
      text: string;
      messageKey: string;
    }>
  ): Promise<Readonly<{
    accepted: boolean;
    receiptId?: string;
  }>>;

  close(): Promise<void>;
}

export class SmtpAnnouncementSender
  implements CourseNoticeSender {
  constructor(
    private readonly transport: SmtpTransport,
    private readonly fromAddress: string
  ) {}

  async queueCoursePublished(
    command: CourseNoticeCommand
  ): Promise<NoticeQueueOutcome> {
    const response = await this.transport.send({
      from: this.fromAddress,
      to: command.recipientEmail,
      subject: "Course published",
      text: "Course " + command.courseTitle +
        " is now published.",
      messageKey: command.deliveryId
    });

    if (response.accepted &&
        typeof response.receiptId === "string" &&
        response.receiptId.trim()) {
      return {
        kind: "ACCEPTED",
        receiptId: response.receiptId
      };
    }

    // In practice, map SMTP reject/timeout/unknown explicitly.
    // Uncertain outcome -> never claim delivery succeeded.
    return { kind: "UNKNOWN" };
  }
}
~~~

With SMTP, the transport reporting **accepted** usually means only that the message was queued for delivery, not that the recipient read it. Duplicate/timeout handling also differs from an HTTP provider; sharing one port makes sense only when both implementations **can satisfy the same contract**.

Do not wire an SMTP adapter merely because the class shares a `queueCoursePublished()` method while ignoring real guarantees, failure modes, or limits.

## 13. Typed Configuration: Discriminated Unions Instead of Arbitrary Strings

An important step in wiring is representing **valid choices** in configuration.

~~~typescript
// main/AppConfig.ts
import { CourseSnapshot } from "../domain/Course";

export type PersistenceConfig =
  | Readonly<{
      kind: "postgres";
      connectionString: string;
    }>
  | Readonly<{
      kind: "memory";
      seed: readonly CourseSnapshot[];
    }>;

export type NotificationConfig =
  | Readonly<{
      kind: "http";
      endpoint: string;
      token: string;
      timeoutMs: number;
    }>
  | Readonly<{
      kind: "smtp";
      host: string;
      port: number;
      username: string;
      password: string;
      fromAddress: string;
    }>;

export type AppConfig = Readonly<{
  mode: "production" | "development" | "test";
  persistence: PersistenceConfig;
  notification: NotificationConfig;
}>;
~~~

Benefits:

- The compiler distinguishes each choice by `kind`.
- No reading `connectionString` on `memory` or `smtpHost` on `http`.
- Invalid configuration can be rejected right at parse/validate time.
- Using `switch(kind)` with `never` helps ensure adding a new implementation does not miss a case.
- Avoids confusing boolean combinations like `usePostgres + useMemory + useSmtp + useHttp` enabled together.

**TypeScript types do not validate runtime config.** Values coming from env, CLI, secret managers, or JSON always require parsing/validation before becoming `AppConfig`. Writing `process.env as unknown as AppConfig` only masks configuration errors.

## 14. Validating Configuration and Refusing Invalid Startup

~~~typescript
// main/validateConfig.ts
import { AppConfig } from "./AppConfig";

export function validateAppConfig(config: AppConfig): void {
  if (config.mode === "production" &&
      config.persistence.kind !== "postgres") {
    throw new Error("PRODUCTION_REQUIRES_DURABLE_PERSISTENCE");
  }

  if (config.persistence.kind === "postgres" &&
      !config.persistence.connectionString.trim()) {
    throw new Error("DATABASE_CONNECTION_STRING_REQUIRED");
  }

  if (config.notification.kind === "http") {
    const url = new URL(config.notification.endpoint);
    if (url.protocol !== "https:" ||
        url.username || url.password || url.hash) {
      throw new Error("INVALID_NOTIFICATION_ENDPOINT");
    }

    if (!config.notification.token.trim() ||
        !Number.isSafeInteger(config.notification.timeoutMs) ||
        config.notification.timeoutMs <= 0 ||
        config.notification.timeoutMs > 60_000) {
      throw new Error("INVALID_HTTP_NOTIFICATION_SETTINGS");
    }
  }

  if (config.notification.kind === "smtp") {
    if (!config.notification.host.trim() ||
        !Number.isSafeInteger(config.notification.port) ||
        config.notification.port < 1 ||
        config.notification.port > 65_535 ||
        !config.notification.fromAddress.trim() ||
        !config.notification.username.trim() ||
        !config.notification.password) {
      throw new Error("INVALID_SMTP_SETTINGS");
    }
  }
}
~~~

The validator above is a **step after parsing** config into a real discriminated union. Notes:

- Check for empty secrets at bootstrap; never print tokens/passwords in exceptions.
- Production may also require host allowlists, TLS validation, port policies, appropriate certificate pinning, and network checks in health/readiness probes.
- `memory` is allowed in development/test but forbidden in production.
- Never default to "if the HTTP token is missing, silently switch to SMTP," unless that is a **designed and tested requirement**.

### Runtime Config Parsing: Do Not Fake Types

A parser must read environment variables, verify the discriminator, and validate **every field of that branch** before returning `AppConfig`:

~~~typescript
// Pseudocode illustrating parsing; never cast env straight to AppConfig.
function readRawConfig(env: Record<string, string | undefined>) {
  return {
    mode: env.APP_MODE,
    persistenceKind: env.PERSISTENCE_KIND,
    notificationKind: env.NOTIFICATION_KIND
    // Remaining fields are read and validated according to kind.
  };
}
~~~

Use a schema validator suited to the project or a pure parser. **Never log the entire raw config** since it may contain secrets.

## 15. Factories Select Exactly One Implementation per Port

The Composition Root can delegate adapter creation to factories **in the main/infrastructure layer**, but those factories must not leak into the Use Case.

~~~typescript
// main/AdapterFactories.ts
import { CourseReader, CourseNoticeSender }
  from "../application/ports/NotificationPorts";
import { PersistenceConfig, NotificationConfig }
  from "./AppConfig";
import { DbClient, SqlCourseReader }
  from "../adapters/persistence/SqlCourseReader";
import { InMemoryCourseReader }
  from "../adapters/inmemory/InMemoryCourseReader";
import {
  HttpAnnouncementSender, JsonHttpClient
} from "../adapters/notices/HttpAnnouncementSender";
import {
  SmtpAnnouncementSender, SmtpTransport
} from "../adapters/notices/SmtpAnnouncementSender";

export type Closeable = Readonly<{
  close(): Promise<void>;
}>;

export interface BootstrapDrivers {
  connectPostgres(connectionString: string): Promise<DbClient>;
  createJsonHttpClient(): JsonHttpClient;
  connectSmtp(config: Extract<
    NotificationConfig, { kind: "smtp" }
  >): Promise<SmtpTransport>;
}

function unreachable(value: never): never {
  throw new Error("UNHANDLED_CONFIG_BRANCH: " + value);
}

export async function bindCourseReader(
  config: PersistenceConfig,
  drivers: BootstrapDrivers,
  owned: Closeable[]
): Promise<CourseReader> {
  switch (config.kind) {
    case "postgres": {
      const db = await drivers.connectPostgres(
        config.connectionString
      );
      owned.push(db);
      return new SqlCourseReader(db);
    }
    case "memory":
      return new InMemoryCourseReader(config.seed);
    default:
      return unreachable(config);
  }
}

export async function bindNoticeSender(
  config: NotificationConfig,
  drivers: BootstrapDrivers,
  owned: Closeable[]
): Promise<CourseNoticeSender> {
  switch (config.kind) {
    case "http":
      return new HttpAnnouncementSender(
        drivers.createJsonHttpClient(),
        config.endpoint,
        config.token,
        config.timeoutMs
      );
    case "smtp": {
      const transport = await drivers.connectSmtp(config);
      owned.push(transport);
      return new SmtpAnnouncementSender(
        transport,
        config.fromAddress
      );
    }
    default:
      return unreachable(config);
  }
}
~~~

This is **explicit binding**:

- `postgres` creates `SqlCourseReader`.
- `memory` creates `InMemoryCourseReader`.
- `http` creates `HttpAnnouncementSender`.
- `smtp` creates `SmtpAnnouncementSender`.

The exact same port interfaces are used across choices. No reflection to look up classes by arbitrary strings; no scanning the entire adapter folder for the "first implementation found"; no anonymous global container.

**Resource ownership:** `DbClient` and `SmtpTransport` are added to `owned` immediately upon successful creation so the root can close them on startup failure or shutdown. The HTTP client factory in this example needs no closing; if a real HTTP client owns a connection pool that must be closed, the driver contract must expose `close()` too.

## 16. Composition Root Wires and Manages Resources

~~~typescript
// main/createApplication.ts
import { NotifyCourseOwner }
  from "../application/NotifyCourseOwner";
import { AppConfig } from "./AppConfig";
import { validateAppConfig } from "./validateConfig";
import {
  BootstrapDrivers, Closeable,
  bindCourseReader, bindNoticeSender
} from "./AdapterFactories";

export type ApplicationRuntime = Readonly<{
  notifyCourseOwner: NotifyCourseOwner;
  close(): Promise<void>;
}>;

async function closeReverse(resources: Closeable[]): Promise<void> {
  const failures: unknown[] = [];

  for (const resource of [...resources].reverse()) {
    try {
      await resource.close();
    } catch (error) {
      failures.push(error);
    }
  }

  if (failures.length > 0) {
    throw new Error("APPLICATION_SHUTDOWN_FAILED");
  }
}

export async function createApplication(
  config: AppConfig,
  drivers: BootstrapDrivers
): Promise<ApplicationRuntime> {
  validateAppConfig(config);

  const owned: Closeable[] = [];
  try {
    const reader = await bindCourseReader(
      config.persistence, drivers, owned
    );

    const sender = await bindNoticeSender(
      config.notification, drivers, owned
    );

    const notifyCourseOwner = new NotifyCourseOwner(
      reader, sender
    );

    return {
      notifyCourseOwner,
      close: () => closeReverse(owned)
    };
  } catch (error) {
    try {
      await closeReverse(owned);
    } catch {
      // Production must also log cleanup failures without
      // masking the original startup error.
    }
    throw error;
  }
}
~~~

This is **sample wiring code**, not a full server. The outermost entrypoint loads/parses configuration, builds drivers, and calls:

~~~typescript
// main/startWorker.ts — illustrative bootstrap
const config = parseAndValidateEnvironment(process.env);
const drivers = createRealDrivers();

const app = await createApplication(config, drivers);

try {
  await runOutboxWorker({
    handleCoursePublished: event =>
      app.notifyCourseOwner.execute({
        courseId: event.courseId,
        deliveryId: event.deliveryId
      })
  });
} finally {
  await app.close();
}
~~~

`parseAndValidateEnvironment`, `createRealDrivers`, and `runOutboxWorker` are illustrative entrypoint/framework-specific integrations; no claim is made that they are built-in APIs. **The worker must have distinct rules for `QUEUED`/`RETRY`/`FAILED`/`RECONCILE`**, never ACKing every outcome alike.

**Real-world lifecycle:** stop accepting new work, complete or cancel in-flight work per policy, and only then close the DB pool/SMTP transport. Never close a process-scoped resource immediately when a single job finishes.

## 17. Why Select Implementations Before Running the Use Case?

When bindings are determined at bootstrap, every execution of the Use Case has **one clear dependency set**. This:

- Makes production configuration reproducible.
- Allows verifying all required dependencies before accepting traffic.
- Reduces `if/else` branching inside the Use Case.
- Makes it easy to test the exact object graph per configuration.
- Makes it obvious which adapter is currently active.
- Avoids creating new pools/clients per request.
- Reduces the risk of falling back to fake/unsafe providers due to transient errors.

However, not every selection is static for the entire process lifetime. When **routing by tenant, feature rollout, or region** is required, selection can happen at runtime—yet it should still be encapsulated inside a **dedicated outer-ring router/adapter** with clear identification, monitoring, and fail-safe rules. Never push `switch(provider)` into the Domain.

**Primary guarantee:** configuration for side-effecting work should remain stable at least across the window needed for retries and reconciliation; switching providers between retry attempts can send duplicates even when each provider supports idempotency individually.

## 18. Two Implementations of the Same Port Serving Two Roles

Not every case with multiple implementations is an **either A or B** choice. A system may need **both**:

- Course catalog screen queries read from a replica to offload traffic.
- Administrative Use Cases must read from primary for fresh data before making write decisions.
- Bulk jobs use a batch adapter.
- Synchronous requests use an adapter with stricter latency limits.

If both implement `CourseReader`, registering an ambiguous token like `"CourseReader"` twice can cause silent overwrites or resolution errors depending on the container.

**Approach 1 — Bind by explicit role in the Composition Root:**

~~~typescript
// main/RoleBindings.ts — illustrative example.
import { CourseReader } from
  "../application/ports/NotificationPorts";

export type CourseReadBindings = Readonly<{
  publicCatalogReader: CourseReader;
  commandValidationReader: CourseReader;
}>;

export function buildCourseReadBindings(
  replicaDb: DbClient,
  primaryDb: DbClient
): CourseReadBindings {
  return {
    publicCatalogReader: new SqlCourseReader(replicaDb),
    commandValidationReader: new SqlCourseReader(primaryDb)
  };
}
~~~

A catalog-browsing Use Case and a course-modification validation Use Case can be injected with **two distinct instances** implementing the same interface.

**Approach 2 — Split ports by consumer need:**

~~~typescript
interface PublishedCourseCatalogReader {
  listPublished(query: CatalogQuery): Promise<CatalogPage>;
}

interface CourseForCommandReader {
  loadForModification(
    courseId: string
  ): Promise<LoadedCourseWithVersion | null>;
}
~~~

When two consumers demand **different guarantees**—such as eventual-consistent queries vs. versioned loads for updates—splitting ports is usually cleaner than sharing one overly broad interface with a `readMode: "STRONG" | "EVENTUAL"` flag on every method.

**Never turn primary/replica into a Domain option.** It is an infrastructure policy or consistency requirement already represented in Application contracts, not a database name selected by an Entity.

### Replication Lag Risk

A replica can lag behind the primary. If a Use Case writes a Course and immediately checks the written state, reading from a replica can return stale data. Choose the binding according to **consistency requirements**, not "replicas are cheaper" for every read.

## 19. Qualifiers in a DI Container: Name by Responsibility

Many DI containers allow registration by **qualifier/name/token**. Names like `"primary"`, `"replica"`, or `"email-primary"` may be necessary in the wiring layer, but avoid letting the Use Case call:

~~~typescript
// ANTI-EXAMPLE: Use Case has to know implementation names.
const reader = container.get<CourseReader>("replicaCourseReader");
~~~

Better:

~~~typescript
// Illustrative wiring with tokens in the main layer.
const TOKENS = {
  publicCourseReader: Symbol("publicCourseReader"),
  commandCourseReader: Symbol("commandCourseReader")
};

// Container binds TOKENS.publicCourseReader -> SqlCourseReader(replica)
// Container binds TOKENS.commandCourseReader -> SqlCourseReader(primary)

// Use Case receives instance/interface directly via constructor,
// without resolving tokens itself.
~~~

A TypeScript-specific detail: **interfaces do not exist at runtime** after compilation. Token/decorator-based DI frameworks need concrete runtime tokens; do not assume writing an interface name in source code lets the container distinguish bindings automatically.

### Do Not Mix Outer Qualifiers into Business Policies

If a Use Case needs a reader with strong guarantees, define an explicit capability/contract or supply the right implementation at the Root. Never add `"readFromReplica"` to a Result or Domain Entity merely to work around a wiring choice.

## 20. Both Manual Composition and DI Containers Are Valid

Two common organizational styles exist:

**Manual Composition** builds the object graph using `new` and factory functions, as in sections 15–16.

**A DI container** registers providers/adapters, manages scopes, and resolves handlers. It is convenient when graphs grow large, request-scoped dependencies abound, or the framework integrates one natively.

| Criterion | Manual wiring | DI container |
| --- | --- | --- |
| Visibility of chosen implementations | Very clear directly in code | Requires inspecting bindings/config and overrides |
| Many dependencies | Can become verbose | Can stay compact with modules |
| Complex scopes/lifecycles | Must be managed manually | Often supported by container, but requires careful config |
| Duplicate binding errors | Caught by compiler/structure | Container-dependent: error, overwrite, or multi-binding |
| Testing wiring | Supply config and fake drivers | Resolve configured container and check registrations |
| Framework coupling | Hand-written root | Root depends on container, valid in outer ring |
| Service Locator in Use Case | Not needed | Risky if the container leaks into the core |

**The selection criterion is not "large projects must use a container."** If a few clear factories make the whole graph easy to understand, do not add extra technology. If a container significantly cuts wiring boilerplate, using one **in the Composition Root** still honors Clean Architecture.

### No Need for "An Interface for Every Class"

Ports belong where a dependency needs inversion or a contract needs protection. You do not need `IAppCompositionRoot`, `IServiceRegistrationFactory`, or an interface around every pure formatter just to satisfy a DI pattern.

## 21. Dependency Lifetimes: Singleton, Scoped, Transient

A type-correct binding with the wrong lifetime can still cause concurrency bugs, leaked transactions, or leaked user data.

| Lifetime | Appropriate examples | Risk if misused |
| --- | --- | --- |
| **Process/singleton** | Immutable config, DB pool, HTTP connection pool, stateless services | Never retain actor, transaction/session, or mutable request state |
| **Operation/request-scoped** | Auth context, transaction session, Unit of Work, session-bound adapters | Never reuse after the scope ends |
| **Transient** | Small pure mappers, single-task stateful objects | Excessive resource creation if the class holds connections |

Dangerous example:

~~~typescript
// ANTI-EXAMPLE: singleton holding current request state.
class SharedNoticeContext {
  currentRecipientEmail = "";
  currentTenantId = "";
}
~~~

Two concurrent requests can overwrite each other's state, sending notifications to the wrong person. When using singletons, hold only **immutable data or concurrency-safe state**—never request identity in shared fields.

### Transaction-Bound Repositories Need Their Own Scope

~~~mermaid
flowchart TB
    ROOT["Composition Root"] --> POOL["DB Pool<br/>process scoped"]
    ROOT --> WORKER["Worker"]
    WORKER --> TX["Transaction Runner"]
    TX --> SESSION["Sql Session<br/>operation scoped"]
    SESSION --> R1["CourseRepository(session)"]
    SESSION --> R2["EnrollmentRepository(session)"]
    SESSION --> R3["OutboxWriter(session)"]
    R1 --> UC["EnrollLearner Use Case"]
    R2 --> UC
    R3 --> UC
~~~

In real execution, the runner creates a session and a factory builds adapters/the Use Case inside that scope. **Never** construct a Repository bound to a transaction session once at startup and pass it into a long-lived singleton.

## 22. Transactions May Require the Composition Root to Build a Graph per Operation

A Use Case writing to multiple tables in the same database needs a transaction. The root can bind a **transactional decorator/factory** as the input handler; inside it, adapters sharing the same session are built on every execution.

~~~typescript
// main/transactionWiring.ts — conceptual form.
interface SqlSession {
  execute(sql: string, args: readonly unknown[]): Promise<void>;
}

interface TransactionRunner {
  run<T>(
    action: (session: SqlSession) => Promise<T>
  ): Promise<T>;
}

function createTransactionalHandler<I, O>(
  runner: TransactionRunner,
  makeInner: (session: SqlSession) => {
    execute(input: I): Promise<O>;
  }
): { execute(input: I): Promise<O> } {
  return {
    execute: input => runner.run(async session => {
      const useCase = makeInner(session);
      return useCase.execute(input);
    })
  };
}
~~~

Wiring:

~~~typescript
const enrollHandler = createTransactionalHandler(
  transactionRunner,
  session => new EnrollLearner(
    new SqlCourseRepository(session),
    new SqlEnrollmentRepository(session),
    new SqlOutboxWriter(session),
    ids,
    clock
  )
);
~~~

This wiring snippet **illustrates a different Use Case**, not declarations already present in the `NotifyCourseOwner` example. The key takeaway is that all three write adapters **are constructed from the same session** in the outer ring. Application never imports `SqlSession`.

**Never let the decorator open transaction A while adapters keep using autocommit connection B.** Having a wrapper without a shared transaction creates an illusion of atomicity.

### Does a `REJECTED` Result Commit?

Callback-style runners normally commit when the Promise resolves, even if it resolves to `{ kind: "REJECTED" }`. If the Use Case detects an error **after writing**, you need an explicit rollback signal / rollback-only contract or to order checks before writes. A clean Composition Root does not replace testing transaction semantics.

## 23. Runtime Routing by Tenant, Region, or Feature Flag

Some systems **must keep multiple implementations active in parallel**. For instance, an organization selects notification providers by data region or gradually migrates from SMTP to HTTP.

The clean approach is binding **a Routing Adapter** to the Application port:

~~~text
NotifyCourseOwner
      │
      ▼
CourseNoticeSender port
      │
      ▼
TenantRoutingNoticeSender (outer adapter)
      ├── Region A → HttpAnnouncementSender
      └── Region B → SmtpAnnouncementSender
~~~

The routing adapter receives **authenticated** information sufficient to pick the provider. If the Application contract needs `tenantId` for data-partitioning policy, add a **meaningful tenant identity** to the input/command; never add provider class names or SMTP hosts to the Use Case.

### When an Event Is Retried Multiple Times

If provider A initially returns `UNKNOWN` and rollout configuration switches to B, retrying the same event with provider B could send **two notifications**. Therefore, a routing design for side-effecting work needs:

1. **Sticky selection** keyed by `deliveryId` or persisted assignment.
2. Recording/logging which provider was chosen for reconciliation.
3. A policy for switching providers after `UNKNOWN`—never blind fallback.
4. Per-provider idempotency contracts.
5. Tenant-scoped rollout limits and observability of accepted/rejected/unknown outcomes.
6. Handling configuration changes mid-retry.

Putting the decision in an outer adapter **is not enough on its own**; workflow correctness must still be protected. Selection "per request" differs from selection "for a durable job."

## 24. Fallback Is Not a Safe Default

A dangerous anti-pattern:

~~~typescript
// ANTI-EXAMPLE: switching channels on provider failure without reconciliation.
try {
  return await primarySender.queueCoursePublished(command);
} catch {
  return backupSender.queueCoursePublished(command);
}
~~~

If primary already accepted the message and only the response was lost, backup may send the exact same notice a second time. For payments, permissions, or record creation, the risk is even worse.

**Use automatic failover only with guarantees:**

- The failure is classified as **not yet accepted by primary**, or
- Sufficient idempotency / end-to-end reconciliation exists to tolerate switching providers, or
- The business accepts possible duplicates with proper compensation/deduplication.

A "primary/backup" configuration does not by itself imply safe failover semantics. When unsure, return `UNKNOWN` for reconciliation.

## 25. Startup Must Fail Fast While Managing Already-Created Resources

Suppose:

1. The database pool opens successfully.
2. SMTP connection fails due to invalid credentials.
3. The root aborts startup.

Without cleanup, the DB pool could remain open even though the app never served a job. `createApplication()` in section 16 appends each resource to `owned` and closes them in reverse order if a later step throws.

Scenarios to verify:

- **Missing resource:** DB unreachable, invalid TLS, SMTP login failure.
- **Invalid config:** fail before creating any resources.
- **Adapter construction failure:** close already-opened resources.
- **Graceful shutdown:** stop accepting requests/jobs, wait or cancel per policy, close resources once.
- **Restart:** unacknowledged Outbox Events can be reprocessed with a stable `deliveryId`.
- **Liveness vs. readiness:** a live process is not necessarily ready to serve.
- **Readiness:** depending on workload, may check DB, provider, or outbox; avoid sending a test email via the provider on every probe.
- **Health check cost:** never allocate a new SDK client per health request.

**Be careful when cleanup throws:** the Root should record the cleanup error while preserving the original startup failure cause. During normal shutdown, report failures to close resources rather than silently ignoring them.

## 26. Configuration from Environment: Parse Explicitly, Avoid Dangerous Defaults

A deployment configuration file might be represented conceptually as:

~~~yaml
app:
  mode: production
persistence:
  kind: postgres
  connectionStringFromSecret: course-db-url
notification:
  kind: http
  endpoint: https://notice.example.edu/queue
  tokenFromSecret: notice-api-token
  timeoutMs: 5000
~~~

This is an **illustrative configuration**, not a schema for a specific deployment tool. `connectionStringFromSecret` and `tokenFromSecret` are references telling bootstrap where to fetch secrets, avoiding committing tokens directly to source control.

### Avoid Convenient-Looking Fallbacks

~~~typescript
// ANTI-EXAMPLE: typo in "production" silently becomes "development".
const mode = process.env.APP_MODE || "development";

// ANTI-EXAMPLE: missing DB URL silently falls back to memory.
const persistence = process.env.DB_URL
  ? new SqlCourseReader(db)
  : new InMemoryCourseReader([]);
~~~

A proper version must:

- Accept only exact allowed mode values.
- Reject unknown discriminators (e.g., `POSTGRESQLL`).
- Fail fast on missing secrets; never auto-substitute fake adapters.
- Forbid in-memory persistence in production in this example.
- Separate deployment-safety attributes (TLS/secrets/tenant scope) from minor settings.
- Avoid writing secrets into configuration error logs.

**Explicit configuration is part of the architecture**, because it determines which concrete implementation backs each port in deployment.

## 27. Secrets, Permissions, and Risks When Choosing Implementations

The Composition Root often handles API keys, database credentials, and connection URLs. Therefore:

- Never pass API tokens into Domain Entities or Use Case inputs just so an adapter can work.
- Never allow HTTP requests to supply `driverClassName`, DB URLs, or provider credentials.
- When choosing providers per tenant, tenant identity must be authenticated and mapped only to permitted configuration.
- Apply least privilege to DB users, SMTP accounts, and HTTP API tokens.
- Enforce URL allowlists/TLS policies in bootstrap or adapters to prevent SSRF when config could be influenced.
- Never log the full `AppConfig` because it may contain passwords/tokens.
- Isolate sandbox/staging/production configurations and block test credentials from reaching production.
- If supporting config hot-reload, define lifetimes for old/new clients and retries of in-flight jobs.
- Restrict implementation lookup tables built from external strings; never run arbitrary dynamic imports from untrusted input.

**Port abstraction does not replace security boundaries.** An adapter with the exact right interface that uses another tenant's credentials is still a severe bug.

## 28. Testing Wiring: Different Outcomes at the Edge, Same Policy Inside

A good composition test verifies:

1. Given config A, the Root builds `SqlCourseReader` and `HttpAnnouncementSender`.
2. Given config B, the Root builds `InMemoryCourseReader` and `SmtpAnnouncementSender`.
3. The Use Case receives the intended adapters without creating extra ones.
4. Invalid production config is rejected before creating resources.
5. When a bootstrap step throws, already-opened resources are closed.
6. No real network provider calls occur in wiring unit tests.
7. Mutating runtime configuration externally does not cause an in-flight job to switch providers unintentionally.

Do not test only individual factories while skipping the assembled object graph. A wiring bug such as mixing up tokens/qualifiers can occur even when every adapter and Use Case passes unit tests.

## 29. Pure Use Case Unit Tests Without the Composition Root

The Use Case in section 8 can be tested completely with fake ports:

~~~typescript
// tests/NotifyCourseOwner.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { Course } from "../domain/Course";
import {
  NotifyCourseOwner
} from "../application/NotifyCourseOwner";

test("DRAFT course does not call sender", async () => {
  let calls = 0;

  const useCase = new NotifyCourseOwner(
    {
      findById: async () => new Course({
        id: "course-1",
        title: "Clean Architecture",
        ownerEmail: "owner@example.edu",
        status: "DRAFT"
      })
    },
    {
      queueCoursePublished: async () => {
        calls++;
        return { kind: "ACCEPTED", receiptId: "receipt-1" };
      }
    }
  );

  const result = await useCase.execute({
    courseId: "course-1",
    deliveryId: "delivery-1"
  });

  assert.deepEqual(result, {
    kind: "SKIPPED", reason: "NOT_PUBLISHED"
  });
  assert.equal(calls, 0);
});

test("PUBLISHED: Use Case uses port with proper semantics", async () => {
  const ids: string[] = [];

  const useCase = new NotifyCourseOwner(
    {
      findById: async () => new Course({
        id: "course-1",
        title: "Clean Architecture",
        ownerEmail: "owner@example.edu",
        status: "PUBLISHED"
      })
    },
    {
      queueCoursePublished: async command => {
        ids.push(command.deliveryId);
        assert.equal(command.recipientEmail, "owner@example.edu");
        return { kind: "ACCEPTED", receiptId: "receipt-1" };
      }
    }
  );

  assert.deepEqual(
    await useCase.execute({
      courseId: "course-1",
      deliveryId: "delivery-1"
    }),
    { kind: "QUEUED", receiptId: "receipt-1" }
  );
  assert.deepEqual(ids, ["delivery-1"]);
});
~~~

No DB, SMTP, HTTP server, or DI container required. This is a sign of **properly inverted dependencies**. However, this test **does not prove the production Root binds the right implementations**; that belongs to a separate test.

## 30. Composition Test: Memory + HTTP Configuration

Example testing wiring through the real factory using fake drivers:

~~~typescript
// tests/createApplication.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { AppConfig } from "../main/AppConfig";
import {
  BootstrapDrivers
} from "../main/AdapterFactories";
import {
  createApplication
} from "../main/createApplication";

test("selects memory reader and HTTP sender per config", async () => {
  const config: AppConfig = {
    mode: "test",
    persistence: {
      kind: "memory",
      seed: [{
        id: "course-1",
        title: "Clean Architecture",
        ownerEmail: "owner@example.edu",
        status: "PUBLISHED"
      }]
    },
    notification: {
      kind: "http",
      endpoint: "https://notice.example.edu/queue",
      token: "test-token",
      timeoutMs: 2000
    }
  };

  const calls: string[] = [];
  const drivers: BootstrapDrivers = {
    connectPostgres: async () => {
      throw new Error("POSTGRES_SHOULD_NOT_BE_CREATED");
    },
    connectSmtp: async () => {
      throw new Error("SMTP_SHOULD_NOT_BE_CREATED");
    },
    createJsonHttpClient: () => ({
      post: async (_url, body) => {
        calls.push("http");
        const payload = body as Record<string, unknown>;
        assert.equal(payload.delivery_key, "delivery-1");
        return {
          statusCode: 202,
          body: { receipt_id: "receipt-1" }
        };
      }
    })
  };

  const app = await createApplication(config, drivers);
  try {
    assert.deepEqual(
      await app.notifyCourseOwner.execute({
        courseId: "course-1",
        deliveryId: "delivery-1"
      }),
      { kind: "QUEUED", receiptId: "receipt-1" }
    );

    assert.deepEqual(calls, ["http"]);
  } finally {
    await app.close();
  }
});
~~~

This test verifies the path from configuration to Use Case, while **making no real HTTP calls**. It catches regressions where the root accidentally selects SMTP or PostgreSQL instead of the declared branches.

## 31. Testing Production Guards and Resource Cleanup

### Never Fall Back to Memory in Production

~~~typescript
test("production rejects memory persistence", async () => {
  const config: AppConfig = {
    mode: "production",
    persistence: { kind: "memory", seed: [] },
    notification: {
      kind: "http",
      endpoint: "https://notice.example.edu/queue",
      token: "test-token",
      timeoutMs: 2000
    }
  };

  let clientsCreated = 0;
  const drivers: BootstrapDrivers = {
    connectPostgres: async () => {
      clientsCreated++;
      throw new Error("SHOULD_NOT_RUN");
    },
    connectSmtp: async () => {
      clientsCreated++;
      throw new Error("SHOULD_NOT_RUN");
    },
    createJsonHttpClient: () => {
      clientsCreated++;
      return {
        post: async () => ({
          statusCode: 202,
          body: { receipt_id: "x" }
        })
      };
    }
  };

  await assert.rejects(
    () => createApplication(config, drivers),
    /PRODUCTION_REQUIRES_DURABLE_PERSISTENCE/
  );

  assert.equal(clientsCreated, 0);
});
~~~

### Bootstrap Failure Must Close Already-Created Resources

~~~typescript
test("SMTP connection failure closes already-opened DB", async () => {
  const events: string[] = [];

  const config: AppConfig = {
    mode: "test",
    persistence: {
      kind: "postgres",
      connectionString: "test-db-url"
    },
    notification: {
      kind: "smtp",
      host: "smtp.example.edu",
      port: 587,
      username: "test-user",
      password: "test-password",
      fromAddress: "no-reply@example.edu"
    }
  };

  const drivers: BootstrapDrivers = {
    connectPostgres: async () => {
      events.push("db-open");
      return {
        oneOrNone: async () => null,
        close: async () => {
          events.push("db-close");
        }
      };
    },
    connectSmtp: async () => {
      events.push("smtp-open-attempt");
      throw new Error("SMTP_CONNECTION_FAILED");
    },
    createJsonHttpClient: () => {
      throw new Error("HTTP_SHOULD_NOT_BE_CREATED");
    }
  };

  await assert.rejects(
    () => createApplication(config, drivers),
    /SMTP_CONNECTION_FAILED/
  );

  assert.deepEqual(events, [
    "db-open",
    "smtp-open-attempt",
    "db-close"
  ]);
});
~~~

These two tests guard against failures easily missed when writing only Use Case unit tests: **unsafe configurations** and **resource leaks on bootstrap failure**.

### A Test Matrix Beats a Single Happy Path

| Persistence | Notice sender | What it protects |
| --- | --- | --- |
| Memory | HTTP fake | Lightweight wiring and Use Case Result test |
| Memory | SMTP fake | Correct SMTP transport selection |
| PostgreSQL fake client | HTTP fake | Correct SQL adapter instantiation and DB close |
| PostgreSQL fake client | SMTP fake | Initialization and cleanup of both resources |
| Memory + production | Any | Rejection before creating clients |
| Missing HTTP token | HTTP | Explicit configuration rejection |
| SMTP login failure after DB open | SMTP | DB cleanup and accurate error propagation |

Not every application needs to test the full Cartesian product if certain combinations are forbidden by design. **Document the supported configuration matrix** and test boundaries plus high-risk failure cases.

## 32. Integration Tests: Eliminating Illusions from Fake Drivers

Fakes test class selection and orchestration, yet cannot verify:

- Real SQL queries match the schema and mapping.
- Pools open/close properly under database or network failures.
- SMTP servers accept real messages with valid TLS/credentials.
- HTTP services return responses matching the contract and retry policies.
- Whether the provider actually deduplicates by `delivery_key`.
- Whether replica lag breaks consistency expectations.
- Whether the DI container/framework actually creates scopes as configured.

Therefore, run **controlled integration/contract tests** at boundaries:

1. Boot the object graph using test-environment configuration.
2. Call the real endpoint or outbox worker entrypoint rather than instantiating the Use Case directly past the Root.
3. Use a test database and matching schema.
4. Use an SMTP sink or HTTP test server/sandbox—never email real learners.
5. Verify status mapping, timeouts, unknown outcomes, and retries.
6. Verify resource cleanup/shutdown.
7. Verify logs/correlation contain no leaked secrets.
8. Verify errors when the container has missing/duplicate bindings.

**Never treat a fake PostgreSQL adapter as proof of real transactions**, or a fake HTTP `202` as proof that the production provider guarantees idempotency.

## 33. Architecture Tests for the Composition Root

An architecture can use a sleek container and still get import directions wrong. Conceptual rules:

~~~text
domain/
  ALLOW: domain/
  FORBID: application/, adapters/, main/, orm/, http/, di_container/

application/
  ALLOW: application/, domain/
  FORBID: adapters/, main/, orm/, http/, di_container/

adapters/
  ALLOW: application ports, domain, SDK/DB driver

main/
  ALLOW: domain/, application/, adapters/, frameworks/
~~~

Enforce these using `dependency-cruiser`, ESLint import restrictions, ArchUnit, or equivalent tools.

### Two Additional Semantic Checks

**1. No Service Locator in the core:** code reviews block `container.resolve()` calls from Use Cases, even if the container is not imported directly and is passed through an opaque interface.

**2. No environment branching in the core:** Use Cases never read `process.env.NOTIFIER_KIND`, never switch between PostgreSQL/SMTP themselves, and never accept raw credentials just to construct adapters.

**A "proper" Composition Root is the sole assembly point for that flow**, not any random file ending in `*Module`.

## 34. Preventing Configuration Drift Across Environments

A system can be tested with PostgreSQL + HTTP yet deployed to production with SMTP + memory due to copy-paste errors. To prevent this:

- Maintain a **versioned configuration schema**.
- Declare permitted combinations per environment explicitly.
- Validate required variables and fail fast at startup.
- Use deployment validation/CI with test secret references without exposing values.
- Log **safe implementation names** selected at startup without logging credentials.
- Provide readiness checks for critical resources.
- Pin SDK/driver versions and maintain migration and rollback plans.
- Track metrics per adapter/provider, latency, errors, and unknown outcomes.
- Clearly mark canary selection and sticky routing for side-effecting operations.
- Define reconfiguration/hot-reload policies; never swap clients mid-transaction or mid-job.

Non-sensitive startup log example:

~~~json
{
  "event": "composition.ready",
  "persistence": "postgres",
  "notification": "http",
  "mode": "production"
}
~~~

Never write connection strings, DB passwords, API keys, request headers, or learner emails into startup logs.

## 35. Refactoring from Scattered Adapter Instantiation to a Clear Root

A legacy project may instantiate `new SqlCourseReader()` in Controller A, `new SmtpAnnouncementSender()` in Worker B, and read environment variables inside another Use Case.

Incremental path:

1. **Inventory entry points:** HTTP, workers, CLIs, scheduled jobs.
2. **List real dependencies** of each Use Case and where concrete adapters are instantiated.
3. **Ensure ports belong to Application**; remove ORM/SDK types from the core.
4. **Centralize config parsing/validation** in bootstrap; eliminate scattered environment reads.
5. **Extract capability-specific factories** such as `bindCourseReader` and `bindNoticeSender`, avoiding a generic factory for all classes.
6. **Assign explicit lifetimes** for pools, transactions, request contexts, and stateless Use Cases.
7. **Migrate one entry point at a time** to the shared root while keeping existing unit/contract tests passing.
8. **Block unsafe fallbacks:** missing DB URLs never fall back to memory.
9. **Write composition tests** covering all genuinely supported configurations.
10. **Add cleanup and startup error policies**.
11. **Audit multi-bindings/qualifiers** where multiple instances share a port.
12. **Add architecture rules** and monitor active wiring reported at startup.

~~~mermaid
flowchart LR
    OLD["Scattered adapter instantiation"] --> PORT["Consumer-owned ports"]
    PORT --> CONFIG["Config schema + validation"]
    CONFIG --> FACTORY["Explicit binding factories"]
    FACTORY --> ROOT["Composition Root"]
    ROOT --> GRAPH["Use Case / Adapter graph"]
    GRAPH --> TESTS["Unit + Composition + Integration tests"]
    TESTS --> RULES["Architecture rules + monitoring"]
~~~

You do not have to rewrite all business logic or swap frameworks to get a Composition Root. The payoff comes from **centralizing dependency instantiation and wiring decisions, keeping multiple choices transparent**.

## 36. Anti-Patterns and Fixes

| Symptom | Why it is harmful | Fix |
| --- | --- | --- |
| Use Case calls `new SqlCourseReader()` itself | Application imports concrete adapter | Inject port; instantiate implementation in root |
| Use Case reads `process.env` to pick SMTP | Policy coupled to deployment | Parse config and bind in bootstrap |
| Controller A and Worker B each open separate pools unintentionally | Scattered resources, awkward shutdown | Root manages resource lifetimes |
| Container injected into every Use Case | Service Locator, hidden dependencies | Constructor injection |
| Two implementations overwrite the same token | Ambiguous binding | Explicit qualifiers/roles; test duplicate detection |
| Selecting adapter via reflection from user strings | Uncontrolled injection/config | Enum/discriminated config, exhaustive switch |
| Missing DB URL falls back to in-memory | Data loss / false illusion of success | Production fails fast |
| SMTP failure auto-switches to HTTP after timeout | May send duplicates | Idempotency/reconciliation policy |
| Singleton ORM session | Transaction leaks, concurrency bugs | Operation-scoped session |
| Request context stored in mutable singleton field | Tenant data leaks | Per-request state or immutable inputs |
| Root contains "Is Course eligible to publish?" logic | Business policy in wrong layer | Domain/Use Case |
| Adapter returns `ProviderResponse` to Application | SDK coupling | Port outcome tailored to consumer needs |
| Container module imported into Domain | Violates Dependency Rule | DI container restricted to outer ring |
| No cleanup on startup error | Pool/connection leaks | Ownership + reverse close |
| Only unit-testing Use Cases | Fails to catch wrong bindings | Composition tests + integration |
| Every GET hits a replica including read-after-write | Can read stale data | Bind per consistency requirement |
| Runtime config lacks versioning / sticky routing | Retries may switch providers | Persist assignment / rollout policy |

## 37. Applied Questions

**A.** A Use Case imports `SqlCourseReader`, yet its constructor accepts the `CourseReader` interface. Does this obey the Dependency Rule?

*Answer:* No, if the Use Case still imports the concrete adapter to instantiate it or inspect its type. Application should know only the port; concrete adapters are bound in the Root.

**B.** The same `CourseReader` token is registered in a container for both SQL and memory, and the framework picks the last registration. Is this an explicit choice?

*Answer:* No. Declare explicit roles, qualifiers, or config switches, and test duplicate registrations against container policy.

**C.** Production lacks a DB URL and falls back to `InMemoryCourseReader`. Because the endpoint still returns `200`, the system looks healthy. What is wrong?

*Answer:* Misconfiguration is masked and data is non-durable. Production must fail fast or use a deliberately designed fallback with explicit guarantees, never default to memory.

**D.** The HTTP notification provider times out; the Root catches the exception and falls back to SMTP. Why can this be dangerous?

*Answer:* The HTTP provider may already have accepted the request. Resending via SMTP risks duplicates; use an `UNKNOWN`/reconciliation/idempotency policy.

**E.** A `GET` API needs data immediately after a write command, yet the Root bound `CourseReader` to a lagging replica. Where is the fault?

*Answer:* Binding mismatches the **consistency contract**. Bind to primary / read-your-writes or an equivalent guarantee as required.

**F.** A Use Case calls `GlobalContainer.resolve("noticeSender")` on each `execute`. Even without importing an SDK, is this good design?

*Answer:* No. This is Service Locator; dependencies are hidden, tests get harder, and Application couples to container mechanics.

**G.** A DI container automatically creates per-request Repositories. Do we still have to write manual factories?

*Answer:* Not necessarily. A container is valid in the outer ring as long as scopes, qualifiers, lifecycles, and error semantics are tested.

**H.** Should `smtpHost` and `apiToken` live on the Domain Entity so multiple implementations can read the same data?

*Answer:* No. Those are infrastructure configurations owned by the Root/adapters.

**I.** The Root creates the DB pool successfully, then SMTP login fails. Why is cleanup necessary?

*Answer:* The application failed to start, yet the pool already allocated resources. The owning Root must release opened resources when a subsequent step fails.

**J.** Unit tests for `NotifyCourseOwner` with fake ports pass. Does that prove production selected SQL and SMTP properly?

*Answer:* Not yet. You also need composition tests with realistic config, adapter integration tests, and architecture rules.

**K.** If two implementations truly need to run concurrently per tenant, should `providerClassName` be added to the Input Model?

*Answer:* No. If tenant matters to the business, pass a verified tenant identity; an outer routing adapter picks the provider safely by policy.

**L.** A transaction runner runs `BEGIN` on connection A, while a Repository constructed at startup uses connection B. Does the wrapper guarantee atomic rollback?

*Answer:* No. The Repository must be created/bound inside the operation scope with session A, or use verified context propagation.

**M.** A DI library supports auto-scanning all adapters. Can we trust "first implementation found"?

*Answer:* No. Selection must be deterministic, reproducible, and testable; class scanning does not replace configuration decisions.

**N.** After upgrading an SDK, the HTTP adapter returns new status codes while the Use Case stays unchanged. What must be tested?

*Answer:* Adapter translator/contract/sandbox tests, retry/error semantics, and composition bindings selecting the right adapter. Use Case unit tests protect inner policy independently.

**O.** Must we always use a DI container and layered factories to achieve Clean Architecture?

*Answer:* No. Manual Composition via constructor injection can be clear and complete. The goal is right dependency direction, scopes, and configuration—not tool count.

## 38. Composition Root Code Review Checklist

- [ ] Ports are owned by the consumer/Application and contain no concrete ORM/SDK types.
- [ ] Domain/Application do not import the Composition Root, adapters, or DI containers.
- [ ] Every concrete implementation is instantiated in outer adapters/bootstrap.
- [ ] Configuration uses clear discriminators rather than arbitrary class-name strings.
- [ ] Raw config is parsed and validated at runtime; type casting does not replace validation.
- [ ] Only explicitly permitted combinations can start up.
- [ ] Production never silently falls back to memory/fake adapters.
- [ ] When multiple implementations share a port, explicit qualifiers/roles and contracts exist.
- [ ] No Service Locator or global resolver appears in Use Cases.
- [ ] If runtime routing is used, tenant/region comes from a trusted source and selection is sticky across retries.
- [ ] Failover after `UNKNOWN` has proper idempotency/reconciliation mechanisms.
- [ ] Singletons hold no mutable request state or transaction sessions.
- [ ] Transaction-scoped repositories share the same session when atomicity is required.
- [ ] The Root owns the lifecycle of pools, SMTP transports, and closeable clients.
- [ ] Bootstrap failures clean up already-created resources.
- [ ] Shutdown stops new work before closing dependencies.
- [ ] Secrets never enter Use Case inputs, Domain, or logs.
- [ ] Endpoints/providers are checked against TLS/allowlist policies.
- [ ] Use Case unit tests run with fake ports without a container.
- [ ] Composition tests verify config selects the intended adapters and lifecycles.
- [ ] Integration/contract tests verify real DB/SDK behavior and protocol assumptions.
- [ ] Architecture tests protect the Dependency Rule and forbid env branching in the core.
- [ ] Safe logging records selected implementations without exposing config secrets.
- [ ] An adapter can be swapped without modifying the Use Case if port semantics stay intact.

## 39. Summary

**The Composition Root is the deliberate point where ports are bound to matching implementations through explicit configuration.** It is the rightful place to know both Domain/Application and adapters/frameworks, never a place to relocate business policies out of Use Cases.

- **Application defines needs via ports**; Domain protects invariants.
- **Adapters fulfill port capabilities** using SQL, HTTP, SMTP, or other technologies.
- **The Composition Root selects implementations** at bootstrap or wires deliberate routing adapters when runtime selection is required.
- **Discriminated configuration and validation** keep branches clear, testable, and fail-fast when production lacks configuration.
- **Multiple implementations of one port** require distinct roles, qualifiers, or split capabilities; never let registration order decide.
- **A DI container is an optional tool**, not a prerequisite; Service Locator inside Use Cases remains an anti-pattern.
- **Scopes and resource ownership** matter just as much as types: singleton pools, per-transaction sessions, and no shared mutable request data.
- **Failover, replicas, and retries** must obey business semantics (consistency, idempotency, unknown outcomes), not just a `switch` statement.
- **Layered testing**: core unit tests, wiring composition tests, real-adapter integration/contract tests, and import-direction architecture tests.

The decisive question for every object graph is: **"Can we look at the configuration and Composition Root to know with certainty which port is bound to which adapter, at which scope, and under which guarantees—without opening a Use Case to hunt for technology `if/else` branches?"** If yes, dependency boundaries and deployment decisions are in their proper places.
