# Identifying Adapters Containing Too Much Business Logic or Reverse Dependencies

In a content-publishing application, the same **publish article** operation might originate from an HTTP controller, a CLI tool, or a background job. In a system lacking clear boundaries, the controller may inspect content itself, decide permissions, update status via an ORM, and send emails. To "reuse" code, the SQL repository calls the email adapter directly; the email adapter accesses the controller to read user details. Changing the HTTP framework, swapping email providers, or adjusting article-review rules ends up rippling through layers of infrastructure.

These are two key warning signs to recognize:

1. **Adapters containing too much business logic:** policies on publishing eligibility, decision authority, pricing, quotas, or states are implemented directly inside HTTP/SQL/SDK code rather than entities, domain services, or use cases.
2. **Adapters depending on each other across improper boundaries:** HTTP controllers call SQL adapters directly, SQL adapters orchestrate email adapters, email adapters import controllers, or dependencies form cycles tying multiple technologies and workflows together.

In **Clean Architecture**, an adapter's job is to **translate between the outside world and inner contracts**. Entities hold invariants; use cases orchestrate a business goal; input/output ports describe contracts; adapters implement protocols and I/O; the composition root wires components together. The **Dependency Rule** requires inner code not to depend on outer code. The goal is not to ban every `if` statement in an adapter or forbid adapters from sharing helpers, but to **place decisions in the right layer and control dependency direction**.

This lesson belongs to the **Interface Adapter** chapter and focuses on reading an existing design, diagnosing root causes of drift, and refactoring step by step. After this lesson, you will be able to:

- Distinguish **valid mapping/technical logic in adapters** from **misplaced business policy**.
- Spot adapter coupling, import cycles, implicit workflows, HTTP/ORM/SDK leaks, and their consequences.
- Analyze the **source dependency graph** separately from **runtime call flow** to avoid misunderstanding the Dependency Rule.
- Redesign article publishing using entities, input boundaries, output ports, SQL adapters, HTTP adapters, and a composition root.
- Understand why updating the database and sending notifications require a consistent commitment—such as a **transactional outbox**—rather than hiding email calls inside repositories.
- Write unit tests, adapter contract tests, and architecture tests to stop business logic from drifting into infrastructure.

## 1. What Is an Adapter Responsible For and Not Responsible For?

An **Interface Adapter** converts protocol or technology information into data/behavior the application understands, or converts application outcomes into external protocol data. An adapter can contain substantial code, provided that code fits **the boundary it represents**.

| Component | Primary duty | Examples of appropriate work |
| --- | --- | --- |
| **HTTP input adapter** | Receive requests, authenticate and parse data, call input boundary, map results to HTTP | Read path parameters, validate JSON shape, map `FORBIDDEN` to `403` |
| **CLI input adapter** | Read args/config, verify actor, invoke use case, return text/exit code | Convert `--article-id` into an input DTO |
| **Database/output adapter** | Implement read/write ports, map rows/ORM to entities/DTOs, transactions and concurrency | `UPDATE ... WHERE version = ?`, commit, rehydrate aggregates |
| **SDK/integration adapter** | Convert application models to external APIs and back, handle technical errors | Map provider statuses to domain enums, bounded timeouts/retries |
| **Presenter/output adapter** | Format application results into structures for UI, HTTP, or CLI | Normalize JSON responses, format dates/times for display |
| **Composition root** | Instantiate concrete classes, supply configuration, and wire dependencies | Inject `SqlArticlePublicationStore` into `PublishArticleInteractor` |

Adapters **should not own** rules such as "unreviewed articles cannot be published," "an author cannot approve their own request," or "unpaid orders cannot be shipped." Those rules must hold across all invocation paths, not merely for one specific controller or driver.

### 1.1. Having an `if` in an Adapter Does Not Mean It Is Wrong

Branches like these are usually legitimate:

~~~ts
// HTTP adapter: protocol structure check.
if (typeof req.params.articleId !== "string") {
  res.status(400).json({ code: "INVALID_INPUT" });
  return;
}

// SQL adapter: technical result check.
if (affectedRows === 0) return "CONFLICT";

// SDK adapter: translate provider error code.
if (reply.status_code === "TEMPORARILY_UNAVAILABLE") {
  throw new ProviderUnavailable();
}
~~~

Conversely, branches like these are usually signs to re-examine ownership:

~~~ts
// HTTP adapter: business rules existing only in the controller.
if (article.body.length < 100 || !article.reviewedForPublication) {
  res.status(409).send("Cannot publish");
  return;
}

// SQL adapter: embedding business policy in queries for a single flow.
if (actor.role === "EDITOR" && article.status === "DRAFT") {
  await db.updateArticleStatus(article.id, "PUBLISHED");
}
~~~

**Diagnostic question:** if HTTP is replaced tomorrow by a CLI or queue, must this rule still hold? If yes, it likely belongs in the domain/use case, while the adapter only **executes the boundary mechanism** needed.

### 1.2. A Decision Can Be Checked at Multiple Layers While Ownership Stays Clear

For instance, an HTTP adapter may reject an empty body before calling the use case to fail fast. The entity still rejects publishing content that fails requirements. That is **defensive checking at multiple boundaries**, not duplicating two **sources of truth** for policy.

When a threshold changes from 100 to 120 characters, **one domain component** must be authoritative. If HTTP and SQL each hard-code a number, they can diverge.

## 2. Two Symptom Groups: Leaked Business Logic and Adapter-to-Adapter Coupling

### 2.1. Quick Identification Table

| Symptom when reading code | Suspected cause | Consequence | Appropriate direction to fix |
| --- | --- | --- | --- |
| Controller checks statuses, calculates fees/discounts, or decides approvals | Policy lives in input adapter | CLI/jobs bypass rules; changing routes impacts business logic | Move invariants to entities/domain services; orchestration to use cases |
| SQL repository checks role/eligibility then decides action | Business rules hidden in persistence | Mock repositories behave differently from real DB | Application/domain owns decisions; adapter upholds atomic write guarantees |
| Repository calls email/SMS/payment adapter after `save` | Workflow lives inside output adapter | Save succeeds while send fails; retries cause duplicate side effects | Use case orchestrates; use outbox/transactions when commitments require it |
| Email adapter queries database directly to pick recipients | Audience policy pushed into adapter | Swapping email providers requires rewriting recipient selection | Use case/domain policy and explicit output ports |
| HTTP controller instantiates `new SqlRepository(...)` | Composition/DI mixed into input adapter | Difficult to swap adapters for tests/CLI | Instantiate in composition root; controller accepts input boundary |
| Adapter A imports Adapter B, which imports Adapter A | Source code dependency cycle | Build/init failures, circular/uninitialized imports | Extract contracts inward or separate collaborators properly |
| Domain imports `PrismaClient`, `Express.Request`, or SDK types | Dependency direction violation | Tech changes force policy changes | Inner ports/DTOs, mapping in adapters |
| Use case tests require starting a web server or DB just to test rules | Infrastructure dependencies leaked into use cases | Slow, flaky tests with unclear failure causes | Fake ports/clocks; pure domain tests |
| Same publishing rule exists in HTTP, SQL, and worker | No single policy owner | Channels produce inconsistent outcomes | One domain method or shared domain policy |
| Adapter contains large `switch` statements by customer tier/order type | Variant domain algorithm misplaced | Adapter has too many reasons to change | Domain strategy/policy with dedicated tests |
| Presenter queries repository again to compute outcomes | Presentation executes new workflows | Hidden queries, data drift between steps | Use case returns meaningful output DTO, or dedicated read use case |
| Adapter calls another controller instead of an input boundary | Abusing protocol layer as internal API | Couples to request lifecycle/HTTP status | Call the right use case via boundary, unless truly separate services |

A single symptom alone **does not automatically prove bad design**. For example, a database adapter adding `WHERE status='DRAFT'` to stop race conditions can be a valid **consistency guard**; the mistake is letting SQL become the **only place** defining publishing conditions.

### 2.2. "Bloated" Adapters Usually Have Three Different Sources

- **Protocol complexity:** parsing, mapping, pagination tokens, status codes, retries, rate limits. This may be valid adapter work; improve it with mapper modules/helpers and contract tests.
- **Business complexity:** approvals, state transitions, discounts, limits, and permissions. Move these into domain/application.
- **Cross-system orchestration complexity:** DB writes, payment calls, sending emails, emitting events, retries. Re-examine use cases, ports, and transactions/sagas/outboxes. Adapters handle only their own slice's mechanics.

Do not see a 500-line adapter and blindly move **every line** into the use case. The goal is separating by **responsibility and reason to change**, not equalizing line counts.

## 3. Understanding "Reverse Dependencies" Precisely Under the Dependency Rule

Clean Architecture speaks of **source code dependency direction**: outer components may know and import inner contracts; inner components must not know frameworks, ORMs, SDKs, or concrete adapter classes.

| Source dependency | Usual assessment | Explanation |
| --- | --- | --- |
| `HttpArticleController → PublishArticleInputBoundary` | Correct | Adapter depends on application contract |
| `SqlArticleStore → ArticlePublicationStore` | Correct | Output adapter implements inner-owned port |
| `PublishArticleInteractor → Article` | Correct | Application uses domain |
| `PublishArticleInteractor → SqlArticleStore` | Wrong direction | Use case depends on concrete storage mechanism |
| `Article → Express.Request` | Wrong direction | Domain knows HTTP framework |
| `SqlArticleStore → HttpArticleController` | Very suspicious | Persistence depends on UI; prone to cycles |
| `HttpController → SqlArticleStore` directly | Suspicious | Input adapter bypasses use case/port; hard to swap and test |
| `SqlAdapter → SqlRowMapper` | Usually fine | Helper belonging to the persistence boundary itself |
| `EmailAdapter → SharedHttpClient` | Usually fine | Technical collaboration, provided it creates no inward dependency or hidden policy |

**There is no absolute ban saying "adapters may never import other adapters."** Adapters may share helpers, codecs, or an infrastructure wrapper if the relationship is one-way, clear in role, and hides no policy. Problems arise when adapters **orchestrate business workflows instead of use cases**, depend on each other cyclically, or force the inside to know concrete adapters.

### 3.1. Distinguish Three Relationships

1. **Source dependency:** file/class A imports or references types of B. This is what the Dependency Rule directly governs.
2. **Runtime call:** when a use case calls a port interface, execution enters the concrete adapter supplied by the composition root. That **does not** mean the use case code imports the adapter.
3. **Data flow:** requests, entities, DTOs, or events travel from one step to the next. Data can flow outward and back in without requiring reverse imports.

Do not draw one arrow and assume it simultaneously represents imports, call stacks, and data flow. When reviewing, clarify which relationship is being examined.

### 3.2. Adapter-to-Adapter Cycles

~~~mermaid
flowchart LR
    HTTP["ArticleHttpController"]
    SQL["SqlArticleRepository"]
    MAIL["EmailAdapter"]
    HTTP -->|"imports/calls directly"| SQL
    SQL -->|"imports/sends email"| MAIL
    MAIL -->|"imports formatter/reads actor"| HTTP
~~~

This illustrative design forms a **cycle**: HTTP → SQL → Email → HTTP. Common hazards:

- Module initialization encounters circular references, potentially yielding uninitialized values.
- Difficult to swap the SQL adapter with a fake without dragging along email and controller code.
- Impossible to reuse the email adapter standalone in a worker if it imports the HTTP controller.
- The "send email after saving" workflow is hidden inside a layer expected to handle persistence only.
- Editing one adapter forces unrelated adapters to rebuild/retest.

Even if the final import is removed and **no cycle remains**, the chain `HTTP → SQL → Email` can still reflect broken ownership if the controller decides policy and the SQL adapter orchestrates external side effects.

## 4. Distinguishing Domain, Application, and Infrastructure Logic

All three kinds of logic may use `if`, `for`, and `try/catch`. Classify by **reason to change**:

| Rule/algorithm | Proper owner | Why |
| --- | --- | --- |
| Article must be reviewed and at least 100 chars before publishing | `Article` entity or domain policy | Business invariant, applies to all channels |
| Caller needs `article:publish` permission | Use case/authorization policy | Needs actor context and application intent |
| Load article from repository, call `publish`, save, return result | Use case/interactor | Orchestrates an application task |
| HTTP `articleId` must be a string, body within size limit | HTTP adapter | Protocol structure and limits |
| Verify session/token to construct a trusted actor | Input/auth adapter | External authentication mechanism |
| SQL `UPDATE WHERE version = ?`, transactions, and commit | SQL output adapter | Concurrency and persistence guarantees |
| Insert event into outbox in the same transaction as article write | Application defines commitment; SQL adapter implements | Atomic commitment across data boundary |
| Email SDK returns HTTP 429 so back off | Email adapter/operations worker | Technical policy when calling provider |
| Who receives article-published notifications? | Use case/domain notification policy | Business decision on recipients |
| `NOT_READY` maps to HTTP 409 | HTTP presenter/adapter | Protocol convention |

### 4.1. Is Two Layers Checking Status Bad Duplication?

Entity `Article.publish()` guards "only a reviewed `DRAFT` article can be published." The SQL adapter can add `WHERE status = 'DRAFT' AND version = ?` to prevent lost updates. This is not two competing policy algorithms:

- **Entity:** decides which state transitions are valid for the object being manipulated.
- **SQL:** checks that the row was not modified between the use case's read and commit.

If SQL adds content checks defensively, they must **align with domain policy** and never invent different thresholds. You can also omit duplicating content predicates in SQL as long as all relevant writes check `version` and pass through domain policy.

### 4.2. Authentication Differs from Authorization

HTTP middleware can verify a token and supply verified `actor.subjectId` and `actor.permissions`. The use case still decides whether the actor may perform the **specific action**. A permission field sent by the client inside a request body is never proof of authorization.

CLIs and workers have different authentication mechanisms, yet the shared use case must enforce application-level authorization consistently. Do not put the only permission check inside an HTTP controller and assume other channels are "already safe."

## 5. Running Example: Publishing an Article and Sending Notifications

Lesson's illustrative business assumptions:

1. Articles have statuses `DRAFT`, `PUBLISHED`, or `ARCHIVED`.
2. Only `DRAFT` articles may transition to `PUBLISHED`.
3. Articles must have a non-empty title, trimmed body at least **100 UTF-16 characters by example convention**, and `reviewedForPublication = true`.
4. Only an authenticated actor with `article:publish` permission may issue the publish command.
5. `publishedAtEpochMs` must be recorded upon publishing, obtained via a `Clock` port.
6. An article may be published only once in this example lifecycle; calling again when already `PUBLISHED` returns `ALREADY_PUBLISHED` without emitting a second event.
7. Upon successful publication, the system writes **ArticlePublished** to a transactional outbox in the same transaction as saving the article, so a worker processes notifications independently.
8. Every modification on the same record checks and increments `version` to prevent overwrites.

These are illustrative requirements, not rules of a specific publishing product. A real system might support multi-version drafts, scheduled publishing, unpublishing, or republishing; in that case, lifecycle and idempotency must be specified separately.

### 5.1. Responsibility Separation Table

| Step | Owning component | What NOT to do |
| --- | --- | --- |
| Extract ID from URL and verified actor from middleware | HTTP input adapter | Pass raw `Request` into entity |
| Check publish permission | Application/use case | Rely on a single route to enforce permissions |
| Check status, review flag, and article length | Domain entity | Hard-code thresholds in both HTTP and SQL |
| Get current time | `Clock` port + system clock adapter | Read wall clock directly inside entity |
| Create event expressing publication occurred | Domain/application contract after valid transition | Put Kafka/SendGrid libraries into entity |
| Save article and outbox atomically, check version | Output port states commitment; SQL adapter implements | Call `save()` then call email SDK directly inside repository |
| Poll outbox, retry, and dispatch to notification workflow | Worker input adapter and relevant use cases | Put full retry/email schedule inside HTTP controller |
| Determine recipients per business rules | Notification policy/use case | Email adapter queries all tables itself and picks recipients |
| Send email via provider | Notification output port + email adapter | Let SQL adapter import SendGrid SDK |

## 6. Domain Entity: Policy Unaware of HTTP, SQL, or Email

Examples use TypeScript. Code under `domain` imports no frameworks or I/O libraries.

~~~ts
// domain/article.ts
export type ArticleStatus = "DRAFT" | "PUBLISHED" | "ARCHIVED";

export type ArticleSnapshot = Readonly<{
  id: string;
  title: string;
  body: string;
  reviewedForPublication: boolean;
  status: ArticleStatus;
  publishedAtEpochMs: number | null;
}>;

export type ArticlePublishedEvent = Readonly<{
  eventId: string;
  articleId: string;
  actorId: string;
  occurredAtEpochMs: number;
}>;

export class InvalidArticle extends Error {}

export class PublicationRuleViolation extends Error {
  constructor(
    public readonly code:
      | "ALREADY_PUBLISHED"
      | "INVALID_STATE"
      | "NOT_READY",
  ) {
    super(code);
  }
}

export class Article {
  private constructor(
    public readonly id: string,
    public readonly title: string,
    public readonly body: string,
    public readonly reviewedForPublication: boolean,
    private state: ArticleStatus,
    private publishedAtValue: number | null,
  ) {}

  static restore(data: ArticleSnapshot): Article {
    if (!data ||
        typeof data.id !== "string" || !data.id.trim() ||
        typeof data.title !== "string" ||
        typeof data.body !== "string" ||
        typeof data.reviewedForPublication !== "boolean" ||
        !["DRAFT", "PUBLISHED", "ARCHIVED"].includes(data.status)) {
      throw new InvalidArticle("Invalid article snapshot");
    }

    // In this example: DRAFT has no publish timestamp;
    // PUBLISHED/ARCHIVED must have a valid publish timestamp.
    if (data.status === "DRAFT") {
      if (data.publishedAtEpochMs !== null) {
        throw new InvalidArticle("DRAFT must not have a publish date");
      }
    } else if (typeof data.publishedAtEpochMs !== "number" ||
               !Number.isSafeInteger(data.publishedAtEpochMs) ||
               data.publishedAtEpochMs < 0) {
      throw new InvalidArticle("Missing valid publish timestamp");
    }

    return new Article(
      data.id, data.title, data.body, data.reviewedForPublication,
      data.status, data.publishedAtEpochMs,
    );
  }

  get status(): ArticleStatus {
    return this.state;
  }

  get publishedAtEpochMs(): number | null {
    return this.publishedAtValue;
  }

  publish(nowEpochMs: number): void {
    if (!Number.isSafeInteger(nowEpochMs) || nowEpochMs < 0) {
      throw new InvalidArticle("Invalid publish timestamp");
    }
    if (this.state === "PUBLISHED") {
      throw new PublicationRuleViolation("ALREADY_PUBLISHED");
    }
    if (this.state !== "DRAFT") {
      throw new PublicationRuleViolation("INVALID_STATE");
    }
    if (!this.title.trim() ||
        !this.reviewedForPublication ||
        this.body.trim().length < 100) {
      throw new PublicationRuleViolation("NOT_READY");
    }

    // All conditions checked before mutating state.
    this.state = "PUBLISHED";
    this.publishedAtValue = nowEpochMs;
  }

  snapshot(): ArticleSnapshot {
    return {
      id: this.id,
      title: this.title,
      body: this.body,
      reviewedForPublication: this.reviewedForPublication,
      status: this.state,
      publishedAtEpochMs: this.publishedAtValue,
    };
  }
}
~~~

**Key observation:** `Article.publish()` is the authority on status and readiness rules. It calls neither email adapters nor repositories, and knows nothing about HTTP or workers. `restore()` validates snapshots so bad ORM rows cannot sneak in as valid entities.

In JavaScript, `String.length` counts **UTF-16 code units**, not visible grapheme clusters. This example picks that criterion deliberately for a deterministic contract; if the business needs grapheme counts, word counts, or stripping HTML markup, change the rule in the domain and update tests and business specs—never put a different counting algorithm inside each controller.

### 6.1. A Domain Event Does Not Mean an Email Was Sent

`ArticlePublishedEvent` is a **data type expressing what happened**, not a `SendGridMessage`. Constructing the event after `publish()` succeeds does not prove the update committed. The application must request saving **state and event in the same transaction**, while a worker handles delivery post-commit.

## 7. Application Ports: Describing Required Guarantees, Not Copying SQL APIs

~~~ts
// application/publish-article-contract.ts
export type VerifiedActor = Readonly<{
  subjectId: string;
  permissions: readonly string[];
}>;

export type PublishArticleInput = Readonly<{
  articleId: string;
  actor: VerifiedActor;
}>;

export type PublishArticleResult =
  | Readonly<{
      ok: true;
      articleId: string;
      outcome: "PUBLISHED" | "ALREADY_PUBLISHED";
      publishedAtEpochMs: number;
    }>
  | Readonly<{
      ok: false;
      code:
        | "INVALID_INPUT"
        | "FORBIDDEN"
        | "NOT_FOUND"
        | "NOT_READY"
        | "INVALID_STATE"
        | "CONFLICT";
    }>;

export interface PublishArticleInputBoundary {
  execute(input: PublishArticleInput):
    Promise<PublishArticleResult>;
}
~~~

~~~ts
// application/publish-article-ports.ts
import type {
  Article, ArticlePublishedEvent,
} from "../domain/article";

export type LoadedArticle = Readonly<{
  article: Article;
  version: number;
}>;

export interface ArticlePublicationStore {
  loadForPublication(articleId: string): Promise<LoadedArticle | null>;

  /**
   * Conditionally updates DRAFT -> PUBLISHED by version and inserts event
   * into outbox within the SAME database transaction.
   * SAVED only after the entire transaction commits successfully.
   */
  commitPublishedWithOutbox(
    article: Article,
    expectedVersion: number,
    event: ArticlePublishedEvent,
  ): Promise<"SAVED" | "CONFLICT">;
}

export interface Clock {
  nowEpochMs(): number;
}

export interface EventIdGenerator {
  next(): string;
}

export class ArticleStoreUnavailable extends Error {}
~~~

**This port serves the use case's needs:** loading an article with its version and committing the update alongside an outbox entry. It **does not** accept `Prisma.TransactionClient` or return `AxiosResponse`. Method names state the commitment clearly, avoiding a vague `save(article)` that leaves outbox semantics ambiguous.

The event carries IDs, article, actor, and timestamp—no email SDKs, SMTP headers, or connections. `Clock` and `EventIdGenerator` are small ports easily faked in unit tests.

### 7.1. Do Not Create an Interface for Every Class

`Article` is an entity with concrete rules and does not need an `IArticle` interface merely mirroring its methods. `ArticlePublicationStore` exists because the application needs to **invert its dependency on persistence** and define a testable contract. The distinction lies not in class count, but in **real architectural boundaries**.

## 8. Interactor: Orchestrating One Goal Without Frameworks

~~~ts
// application/publish-article.ts
import { PublicationRuleViolation } from "../domain/article";
import type { ArticlePublishedEvent } from "../domain/article";
import type {
  PublishArticleInput, PublishArticleInputBoundary,
  PublishArticleResult,
} from "./publish-article-contract";
import type {
  ArticlePublicationStore, Clock, EventIdGenerator,
} from "./publish-article-ports";

export class PublishArticleInteractor
  implements PublishArticleInputBoundary {

  constructor(
    private readonly articles: ArticlePublicationStore,
    private readonly clock: Clock,
    private readonly eventIds: EventIdGenerator,
  ) {}

  async execute(input: PublishArticleInput):
    Promise<PublishArticleResult> {
    if (!input ||
        typeof input.articleId !== "string" ||
        !input.articleId.trim() ||
        !input.actor ||
        typeof input.actor.subjectId !== "string" ||
        !input.actor.subjectId.trim() ||
        !Array.isArray(input.actor.permissions)) {
      return { ok: false, code: "INVALID_INPUT" };
    }

    if (!input.actor.permissions.includes("article:publish")) {
      return { ok: false, code: "FORBIDDEN" };
    }

    const loaded = await this.articles.loadForPublication(input.articleId);
    if (loaded === null) {
      return { ok: false, code: "NOT_FOUND" };
    }

    const now = this.clock.nowEpochMs();
    try {
      loaded.article.publish(now);
    } catch (error) {
      if (error instanceof PublicationRuleViolation) {
        if (error.code === "ALREADY_PUBLISHED") {
          const previousTime = loaded.article.publishedAtEpochMs;
          if (previousTime === null) {
            throw new Error("Published article missing timestamp");
          }
          return {
            ok: true,
            articleId: loaded.article.id,
            outcome: "ALREADY_PUBLISHED",
            publishedAtEpochMs: previousTime,
          };
        }
        return { ok: false, code: error.code };
      }
      throw error; // Corrupted-data errors must not turn into INVALID_INPUT.
    }

    const event: ArticlePublishedEvent = {
      eventId: this.eventIds.next(),
      articleId: loaded.article.id,
      actorId: input.actor.subjectId,
      occurredAtEpochMs: now,
    };

    const result = await this.articles.commitPublishedWithOutbox(
      loaded.article, loaded.version, event,
    );
    if (result === "CONFLICT") {
      // Another request updated the record concurrently: do not report committed.
      return { ok: false, code: "CONFLICT" };
    }

    return {
      ok: true,
      articleId: loaded.article.id,
      outcome: "PUBLISHED",
      publishedAtEpochMs: now,
    };
  }
}
~~~

The use case:

1. Validates contract shape and actor permissions.
2. Loads the restored entity via the output port.
3. Obtains time from the clock.
4. Invokes domain behavior.
5. If the transition succeeds, builds an event and asks to save it atomically with the outbox.
6. Reports `PUBLISHED` only after the port commits.

**The interactor knows nothing** about routes, HTTP statuses, SQL syntax, email SDKs, or brokers. If a CLI is added tomorrow for the same goal, it calls this exact input boundary.

### 8.1. Idempotency of Publishing

Within this lesson's scope, an already `PUBLISHED` article returns `ALREADY_PUBLISHED` without writing a second event. This protects state and the outbox when a request is retried **after commit**. If two requests both read `DRAFT`, only one succeeds thanks to versioning; the other receives `CONFLICT` and can reload to observe `ALREADY_PUBLISHED`.

**State idempotency does not automatically guarantee exactly-once email delivery.** A worker might crash after sending an email yet before acknowledging the job. Deduplication mechanisms for delivery must be designed separately.

## 9. Thin HTTP Adapter: Parse, Call Boundary, Present Outcome

A good controller can be a few dozen lines handling protocol mechanics, without checking `body.length >= 100` or sending emails itself.

~~~ts
// infrastructure/http/publish-article-route.ts (illustrative code)
import type {
  PublishArticleInputBoundary,
} from "../../application/publish-article-contract";

export function registerPublishArticleRoute(
  router: Router,
  useCase: PublishArticleInputBoundary,
): void {
  router.post(
    "/articles/:articleId/publish",
    requireVerifiedEditor,
    async (req, res, next) => {
      try {
        const result = await useCase.execute({
          articleId: req.params.articleId,
          actor: {
            subjectId: req.auth.subjectId,
            permissions: req.auth.permissions,
          },
        });

        if (result.ok) {
          res.status(200).json({
            articleId: result.articleId,
            outcome: result.outcome,
            publishedAtEpochMs: result.publishedAtEpochMs,
          });
          return;
        }

        const statusByCode = {
          INVALID_INPUT: 400,
          FORBIDDEN: 403,
          NOT_FOUND: 404,
          NOT_READY: 409,
          INVALID_STATE: 409,
          CONFLICT: 409,
        } as const;

        res.status(statusByCode[result.code]).json({
          code: result.code,
        });
      } catch (error) {
        next(error); // Error middleware handles dependency failures.
      }
    },
  );
}
~~~

`Router`, `requireVerifiedEditor`, and `req.auth` are assumed to be supplied by the outer framework and middleware. **The actor must be authenticated**; never build `permissions` from `req.body.permissions`. For unauthenticated requests, middleware returns `401`; for authenticated actors lacking permission, the use case returns `FORBIDDEN` so the HTTP adapter maps it to `403`.

The controller can perform shape validation and rate limiting, while domain policy for publishing eligibility never depends on the HTTP adapter being invoked first.

## 10. SQL Adapter: Mapping and Durable Commits, Not Orchestrating Emails

A database adapter needs enough sophistication to fulfill **durable contracts**. Transactions, checking affected row counts, mapping, versioning, and database error handling are valid responsibilities. That is completely different from the adapter deciding who may publish or who receives emails.

### 10.1. Illustrative Mapper and Database Structure

~~~ts
// infrastructure/sql/sql-article-publication-store.ts
import {
  Article, type ArticleStatus,
  type ArticlePublishedEvent,
} from "../../domain/article";
import type {
  ArticlePublicationStore, LoadedArticle,
} from "../../application/publish-article-ports";

type ArticleRow = Readonly<{
  id: unknown;
  title: unknown;
  body: unknown;
  reviewed_for_publication: unknown;
  status: unknown;
  published_at_epoch_ms: unknown;
  version: unknown;
}>;

interface ArticleTransaction {
  markPublishedIfVersion(args: {
    id: string;
    expectedVersion: number;
    publishedAtEpochMs: number;
  }): Promise<0 | 1>;

  insertOutbox(args: {
    eventId: string;
    type: "ArticlePublished";
    payloadJson: string;
  }): Promise<void>;
}

interface ArticleDatabase {
  readArticle(id: string): Promise<ArticleRow | null>;
  transaction<T>(
    work: (tx: ArticleTransaction) => Promise<T>,
  ): Promise<T>;
  // transaction() resolves only after COMMIT succeeds;
  // callback throw -> roll back and reject.
}

function isArticleStatus(value: unknown): value is ArticleStatus {
  return value === "DRAFT" ||
         value === "PUBLISHED" ||
         value === "ARCHIVED";
}

export class SqlArticlePublicationStore
  implements ArticlePublicationStore {

  constructor(private readonly db: ArticleDatabase) {}

  async loadForPublication(id: string):
    Promise<LoadedArticle | null> {
    const row = await this.db.readArticle(id);
    if (row === null) return null;

    if (!isArticleStatus(row.status) ||
        typeof row.version !== "number" ||
        !Number.isSafeInteger(row.version) || row.version < 0 ||
        (row.published_at_epoch_ms !== null &&
         (typeof row.published_at_epoch_ms !== "number" ||
          !Number.isSafeInteger(row.published_at_epoch_ms)))) {
      throw new Error("Invalid article data from DB");
    }

    const article = Article.restore({
      id: row.id as string,
      title: row.title as string,
      body: row.body as string,
      reviewedForPublication: row.reviewed_for_publication as boolean,
      status: row.status,
      publishedAtEpochMs: row.published_at_epoch_ms as number | null,
    });
    return { article, version: row.version };
  }

  async commitPublishedWithOutbox(
    article: Article,
    expectedVersion: number,
    event: ArticlePublishedEvent,
  ): Promise<"SAVED" | "CONFLICT"> {
    const snapshot = article.snapshot();
    if (snapshot.status !== "PUBLISHED" ||
        snapshot.publishedAtEpochMs === null ||
        event.articleId !== snapshot.id ||
        event.occurredAtEpochMs !== snapshot.publishedAtEpochMs ||
        !event.eventId.trim() || !event.actorId.trim()) {
      throw new Error("Invalid publication save request");
    }

    return this.db.transaction(async (tx) => {
      const affected = await tx.markPublishedIfVersion({
        id: snapshot.id,
        expectedVersion,
        publishedAtEpochMs: snapshot.publishedAtEpochMs as number,
      });
      if (affected === 0) return "CONFLICT" as const;

      await tx.insertOutbox({
        eventId: event.eventId,
        type: "ArticlePublished",
        payloadJson: JSON.stringify(event),
      });
      return "SAVED" as const;
    });
  }
}
~~~

In this code, `ArticleDatabase` and `ArticleTransaction` are **adapter-internal abstractions** illustrating the driver. Do not use them as application output ports. In reality, column names, epoch types, and transaction APIs depend on the database/ORM.

**Note on `as` casts:** they only assist TypeScript at compile time without validating at runtime. `Article.restore()` validates domain fields, while the adapter must explicitly verify driver representations (such as epoch ms arriving as `bigint` or `Date`). Never assume every database driver returns plain `number` without precision loss.

### 10.2. Atomic Update and Outbox

An implementation of `markPublishedIfVersion` can run:

~~~sql
UPDATE articles
SET status = 'PUBLISHED',
    published_at_epoch_ms = :publishedAtEpochMs,
    version = version + 1
WHERE id = :id
  AND status = 'DRAFT'
  AND version = :expectedVersion;
~~~

After updating exactly one row, the adapter inserts the outbox event in the **same transaction**. Only after both operations commit does it return `SAVED`. If version/status fails to match, return `CONFLICT` and **insert no outbox event**. If inserting the outbox fails, **roll back the article update**.

Critical condition: **every edit path** must update `version` by the same rule, including background jobs and admin tools. If one code path edits body/review without incrementing `version`, `WHERE version = ?` no longer prevents lost updates.

The SQL adapter **has no authority to invent events** on arbitrary updates; the application specifies the business event paired with the operation, and the port defines the atomic commitment. Event creation logic can sit in the entity or interactor depending on design, as long as the event reflects a valid state transition.

### 10.3. Why Not Send Emails Directly Inside the Repository?

Consider a repository doing:

~~~ts
await db.updateArticle(article);
await emailAdapter.sendArticlePublished(article.id);
return "SAVED";
~~~

Three difficult failure cases arise:

- **DB committed, email failed:** the repository throws an error yet state already changed. Retries may send duplicate emails or produce confusing errors.
- **Email sent, transaction rolled back:** recipients are notified about an unpublished article.
- **Request times out after email:** caller retries; without deduplication, multiple emails go out.

A **transactional outbox** records an event needing delivery inside the same transaction as the article change. A worker reads the outbox after commit and sends notifications via a separate workflow. This solves atomicity **between DB state and event emission intent**, though **it does not by itself guarantee exactly-once email delivery**. The worker still needs retries, tracking, deduplication, or receiver-supported idempotency.

## 11. Email Adapter Should Not Pick Recipients or Make Business Decisions

An email adapter should only know how to turn a notification request **already determined by the application** into SMTP/SDK calls, alongside handling technical errors, timeouts, rate limits, and infrastructure metadata.

### 11.1. A Separate Port for the Notification Workflow

~~~ts
// application/notification-ports.ts
export type PublicationNotification = Readonly<{
  eventId: string;
  articleId: string;
  recipientId: string;
}>;

export interface PublicationAudienceReader {
  recipientIdsForArticle(articleId: string):
    Promise<readonly string[]>;
}

export interface PublicationNotificationSender {
  send(notification: PublicationNotification): Promise<void>;
}
~~~

An event-handling use case can:

1. Receive `ArticlePublishedEvent` from the worker after validating the event schema.
2. Determine recipients via `PublicationAudienceReader` and notification rules.
3. Ask `PublicationNotificationSender` to send to each recipient.
4. Record processing/deduplication status via an appropriate port.

`EmailSdkAdapter` implements `PublicationNotificationSender`; it **never needs to import `SqlArticlePublicationStore` or `ArticleHttpController`**. If actual email addresses must be loaded, define an appropriate port/capability and clarify data-access boundaries; do not push recipient selection into the SDK adapter.

### 11.2. Flow After Separation

~~~mermaid
sequenceDiagram
  participant HTTP as HTTP Adapter
  participant UC as PublishArticle
  participant Domain as Article Entity
  participant Store as PublicationStore Port
  participant SQL as SQL + Outbox Adapter
  participant Worker as Outbox Worker
  participant Notify as Notification Use Case
  participant Mail as Email Adapter

  HTTP->>UC: execute(input)
  UC->>Store: loadForPublication(id)
  Store->>SQL: executes via adapter
  SQL-->>UC: Article + version
  UC->>Domain: publish(now)
  Domain-->>UC: state PUBLISHED
  UC->>Store: commitPublishedWithOutbox(...)
  Store->>SQL: transaction
  SQL-->>UC: SAVED after commit
  UC-->>HTTP: PUBLISHED
  Worker->>Notify: process ArticlePublished
  Notify->>Mail: send(notification)
  Mail-->>Notify: technical outcome
~~~

The diagram depicts **runtime interactions**, not import directions: the application imports `ArticlePublicationStore` (interface), while the SQL adapter implements it. Source code has no dependency from the use case to `SqlArticlePublicationStore`.

### 11.3. Workers Can Receive the Same Event Multiple Times

Outbox polling or broker delivery typically provides **at-least-once** semantics. If the mail provider accepted the request yet the worker lost connection before recording ACK, a retry can send duplicate emails. Handling approaches:

- Store `(eventId, recipientId)` keys and sent/processed statuses.
- Use provider idempotency keys when supported with clear guarantees.
- Add backoff, retry limits, dead-letter queues, tracing, and reconciliation for uncertain outcomes.
- State "no lost notifications" requirements and "no duplicate notifications" limits explicitly; never promise exactly-once when mechanisms cannot guarantee it.

These decisions belong to **notification workflow** design and adapter mechanics, not a justification for the SQL repository to call the email adapter directly.

## 12. Composition Root: The Place Permitted to Know Concrete Adapters

After separation, bootstrap wires the components:

~~~ts
// infrastructure/bootstrap.ts (illustrative code)
const publicationStore = new SqlArticlePublicationStore(database);
const clock: Clock = new SystemClock();
const eventIds: EventIdGenerator = new UuidEventIdGenerator();

const publishArticle: PublishArticleInputBoundary =
  new PublishArticleInteractor(publicationStore, clock, eventIds);

registerPublishArticleRoute(router, publishArticle);

// Another process might initialize:
// const notificationSender = new EmailSdkAdapter(emailSdk);
// const notifyPublication = new NotifyArticlePublication(...);
// registerOutboxWorker(notifyPublication, ...);
~~~

**The outer composition root is allowed to import** use cases, domain policies, and adapters to wire dependencies. The controller depends only on `PublishArticleInputBoundary`; the interactor depends only on `ArticlePublicationStore`, `Clock`, and `EventIdGenerator`. There are no cycles among controller, SQL, and email.

The HTTP process and worker process do not have to share a single runtime instance. "Sharing the same policy" means sharing the same business modules/contracts while each process initializes its own dependencies.

### 12.1. Source Dependency Graph After Refactoring

~~~mermaid
flowchart TB
  subgraph INF["Outer Ring"]
    HTTP["HTTP Controller"]
    SQL["SqlArticlePublicationStore"]
    WORKER["Outbox Worker"]
    EMAIL["EmailSdkAdapter"]
    ROOT["Composition Root"]
  end
  subgraph APP["Application"]
    IB["PublishArticleInputBoundary"]
    UC["PublishArticleInteractor"]
    STORE["ArticlePublicationStore Port"]
    NOTIFY["Notification Use Case / Ports"]
  end
  subgraph DOMAIN["Domain"]
    ARTICLE["Article Entity"]
    EVENT["ArticlePublishedEvent"]
  end

  HTTP --> IB
  UC -. "implements" .-> IB
  UC --> STORE
  UC --> ARTICLE
  UC --> EVENT
  SQL -. "implements" .-> STORE
  WORKER --> NOTIFY
  EMAIL -. "implements" .-> NOTIFY
  ROOT --> HTTP
  ROOT --> UC
  ROOT --> SQL
  ROOT --> WORKER
  ROOT --> EMAIL
~~~

**Lines** in this diagram indicate dependency/implementation relationships on abstractions. Adapters may use shared infrastructure utilities, yet never import back to controllers or force the domain to know SDKs.

## 13. Inspecting a Codebase to Spot Overloaded Adapters

Do not rely solely on file names. A class in `infrastructure` can still harbor policy; a class named `Service` can still be a purely technical wrapper.

### 13.1. Reading Responsibilities by "Reason to Change"

Pick an adapter and list reasons it would need modification:

| Reason to change | Should it force editing `SqlArticlePublicationStore`? | Should it force editing `PublishArticleInteractor` or domain? |
| --- | --- | --- |
| Swapping Prisma for another SQL driver | Yes | No, if port keeps its contract |
| Renaming tables/columns or transaction API | Yes | No, if semantics stay intact |
| Raising content length threshold for publishing | No | Entity/domain policy may need edits |
| Allowing admins to publish without review | Not SQL alone | Domain/authorization policy must decide explicitly |
| Replacing email provider | No | Notification email adapter changes; use case can stay untouched |
| Changing HTTP response format | No | HTTP presenter/adapter changes |
| Requiring event persistence in the same commit | Yes, to implement the transaction | Application port/use case must state the commitment |

If an adapter frequently changes for **both business rules and unrelated technical changes**, responsibilities are mixed.

### 13.2. Tracing an Operation from Input to Side Effects

For `POST /articles/:id/publish`, trace:

1. Controller receives and authenticates input.
2. Use case handles authorization and sequence.
3. Domain decides valid states.
4. Output port describes persistence and outbox.
5. SQL adapter runs the transaction.
6. Worker/notification workflow handles external side effects.

Cross-check the real code: where do business branches live? Are rules duplicated across two channels? Does the repository make network calls? Does anything call another controller directly? Once a class belongs to the outer ring, **it must not be the sole guardian of policies that apply across all channels**.

### 13.3. Finding Clues via the Import Graph

Checks you can run via IDE, static analysis, or dependency linters:

- **From domain:** search for imports containing `express`, `nestjs`, `prisma`, `sequelize`, `axios`, `aws-sdk`, or email libraries.
- **From application:** search for imports from `infrastructure`, `controllers`, `database-adapters`, and concrete SDK classes.
- **From adapters:** look for back-and-forth imports among `http`, `sql`, and `email` with no clear technical reason.
- **Inside adapter classes:** search for `discount`, `approval`, `eligible`, `threshold`, `businessStatus`, `role`, or large `switch` statements over customer/order types.
- **Inside tests:** look for use case tests spinning up `Request`, `Response`, ORM sessions, or email SDKs.

Keywords only assist **investigation**, not automatic proof. For instance, an adapter checking `status` to map an enum or prevent concurrent updates can be completely valid. Review **semantics and ownership** before moving code.

### 13.4. Modeling with a Dependency Matrix

| From → To | Domain | Application | HTTP Adapter | SQL Adapter | Email Adapter |
| --- | :---: | :---: | :---: | :---: | :---: |
| **Domain** | ✓ | No | No | No | No |
| **Application** | Yes | ✓ | No | No | No |
| **HTTP Adapter** | When types needed | Yes | ✓ | Avoid direct | Avoid direct |
| **SQL Adapter** | Yes | Yes | Avoid | ✓ | Avoid if orchestrating business flow |
| **Email Adapter** | When types needed | Yes | Avoid | Avoid if orchestrating business flow | ✓ |

**Do not conclude that all imports between adapters are banned**; the matrix highlights areas for review. Pure infrastructure helpers can be valid dependencies. Inner layers importing outward layers is the direct Dependency Rule violation.

### 13.5. Two Kinds of Cycles

**Source code cycle:** A imports B, B imports C, C imports A. Detectable via module-graph analyzers, dependency rules, or strongly connected component checks.

**Runtime call cycle:** A calls B, and B calls A back via callbacks or messages. This is not necessarily wrong (e.g., event-driven mechanisms), though reentrancy, idempotency, and responsibilities require care. **Never equate call-graph cycles with Dependency Rule violations**.

## 14. Testing to Keep Business Logic Out of Adapters

Tests should be split by boundary; relying solely on end-to-end tests makes it hard to tell whether policy or adapter mapping broke.

### 14.1. Unit Testing Entities Without HTTP/Databases

~~~ts
// domain/article.test.ts (illustrative)
import { strict as assert } from "node:assert";
import {
  Article, PublicationRuleViolation,
} from "./article";

const makeDraft = (body: string, reviewed: boolean) =>
  Article.restore({
    id: "article-42",
    title: "Title",
    body,
    reviewedForPublication: reviewed,
    status: "DRAFT",
    publishedAtEpochMs: null,
  });

const notReady = makeDraft("Short content", true);
assert.throws(() => notReady.publish(10_000), PublicationRuleViolation);
assert.equal(notReady.status, "DRAFT");
assert.equal(notReady.publishedAtEpochMs, null);

const notReviewed = makeDraft("A".repeat(100), false);
assert.throws(
  () => notReviewed.publish(10_000),
  PublicationRuleViolation,
);
assert.equal(notReviewed.status, "DRAFT");

const valid = makeDraft("A".repeat(100), true);
valid.publish(10_000);
assert.equal(valid.status, "PUBLISHED");
assert.equal(valid.publishedAtEpochMs, 10_000);
assert.throws(() => valid.publish(10_001), PublicationRuleViolation);
~~~

This test needs no SQL client or mail SDK. If notification delivery changes, `Article` unit tests have no reason to change.

### 14.2. Unit Testing Use Cases with Fake Ports

~~~ts
// application/publish-article.test.ts (illustrative)
import { strict as assert } from "node:assert";
import { Article } from "../domain/article";
import { PublishArticleInteractor } from "./publish-article";
import type {
  ArticlePublicationStore, Clock, EventIdGenerator,
} from "./publish-article-ports";

const commits: Array<{
  articleId: string;
  expectedVersion: number;
  eventId: string;
}> = [];

const store: ArticlePublicationStore = {
  async loadForPublication() {
    return {
      article: Article.restore({
        id: "article-42",
        title: "Title",
        body: "A".repeat(120),
        reviewedForPublication: true,
        status: "DRAFT",
        publishedAtEpochMs: null,
      }),
      version: 7,
    };
  },
  async commitPublishedWithOutbox(article, expectedVersion, event) {
    commits.push({
      articleId: article.id, expectedVersion,
      eventId: event.eventId,
    });
    return "SAVED";
  },
};

const clock: Clock = { nowEpochMs: () => 10_000 };
const ids: EventIdGenerator = { next: () => "event-1" };
const publish = new PublishArticleInteractor(store, clock, ids);

const result = await publish.execute({
  articleId: "article-42",
  actor: {
    subjectId: "editor-1",
    permissions: ["article:publish"],
  },
});

assert.deepEqual(result, {
  ok: true,
  articleId: "article-42",
  outcome: "PUBLISHED",
  publishedAtEpochMs: 10_000,
});
assert.deepEqual(commits, [{
  articleId: "article-42",
  expectedVersion: 7,
  eventId: "event-1",
}]);
~~~

The fake proves the use case **calls the right ports and maps contract outcomes**; it **does not prove** the SQL adapter actually commits state and outbox atomically. Verifying that requires real database integration tests.

### 14.3. Test Matrix by Owner

| Concern | Appropriate test | What must be proven |
| --- | --- | --- |
| Body 99, 100, 101 chars; review false/true | Domain unit test | Exact threshold; state stays unchanged on error |
| Cannot publish `ARCHIVED` | Domain unit test | `INVALID_STATE`, `publishedAt` unchanged |
| Actor lacks `article:publish` | Use case unit test | `FORBIDDEN`, repository not called |
| Already published article | Use case unit test | `ALREADY_PUBLISHED`, no new outbox entry |
| SQL returns `CONFLICT` | Use case unit test | Never reports `PUBLISHED` without commit |
| Bad HTTP path param, missing token | HTTP adapter/auth test | Proper parsing and auth, no raw request passed to use case |
| `InvalidArticle` from corrupted row | SQL mapper test | Never silently treats corrupted row as `NOT_FOUND` |
| Two requests with same version | SQL integration test | Only one commit succeeds; newer state not overwritten |
| Outbox insert fails after update | SQL transaction integration test | Rolls back article update too; no half-committed state |
| Email provider returns 429/timeout | Email adapter/worker test | Backoff, error classification, never pretends sent |
| Worker delivers event twice | Notification workflow test | Deduplicates by ID/event and recipient per contract |
| Domain imports ORM or use case imports concrete SQL | Architecture/static test | Dependency Rule automatically protected |

### 14.4. Testing Adapters with a Fake Input Boundary

To test the HTTP adapter, you do not need to run real content policies. Supply:

~~~ts
const fakeBoundary: PublishArticleInputBoundary = {
  async execute(input) {
    assert.equal(input.articleId, "article-42");
    assert.equal(input.actor.subjectId, "editor-1");
    return {
      ok: true,
      articleId: "article-42",
      outcome: "PUBLISHED",
      publishedAtEpochMs: 10_000,
    };
  },
};
~~~

HTTP adapter tests verify **request → DTO**, verified actor, and result → HTTP response. Domain unit tests verify publishing rules; do not copy the 100-character test into route tests.

## 15. Gray-Area Boundary Cases

### 15.1. Can SQL Check Business Conditions to Protect Atomicity?

**Yes**, when enforcing a guarantee demanded by the application without becoming the **sole home** of the policy. For example, `UPDATE ... WHERE status='DRAFT' AND version=?` prevents overwriting a recently published or canceled article. The entity still decides publishing conditions, and the use case still orchestrates.

When rules grow complex (such as requiring two reviewers), do not write a competing formula in SQL against the domain. Use snapshot versions, appropriate constraints, or a reorganized policy so every write path upholds the same invariants.

### 15.2. Can a Controller Call a Repository Directly?

For a **very simple read-only query**, architectures sometimes choose a dedicated query handler/read model invoked by the controller. Yet having a controller directly import `SqlRepository` to decide permissions, filter business rules, and commit changes turns the input adapter into an application service. Check **whether there is an application goal and policy needing an owner**, rather than mechanically creating a class for every operation.

### 15.3. Can Adapter A Use a Helper from Adapter B?

An infrastructure utility such as a JSON serializer, HTTP client wrapper, retry decorator, or pure mapper can be used by multiple adapters without violating the Dependency Rule. What matters is whether the dependency is **one-way and purely technical**, rather than creating back-and-forth dependencies, import cycles, and hidden business workflows.

### 15.4. What If the Repository Needs Transactions and Audit Logs?

If an audit entry is a **mandatory record that must exist in the same commit**, the application port should express that commitment and the SQL adapter writes both tables in one transaction. If audit is a **best-effort monitoring log or external notification**, distinguish durability requirements and failure policies. Never equate `logger.info` with domain events, and never hide business state changes inside undocumented database triggers.

### 15.5. Do We Need a New Domain Service for Every `if`?

No. Single-entity invariants belong in `Article.publish()`, policies spanning multiple entities can live in a domain service, and authorization and sequencing belong in use cases. Adding classes merely to "pull code out of adapters" without identifying real owners leads to hollow abstractions.

### 15.6. Must All Adapters Be Classes?

No. An adapter can be a mapping function, a handler factory, or an implementation module. What matters are **contracts, import directions, and responsibilities**, not rigid class patterns.

### 15.7. Does Replacing Email with a Queue Require Editing the Domain?

If the policy "upon publishing, emit an event for notification processing" stays unchanged, the domain and `PublishArticle` can remain intact as long as port/outbox contracts hold. Worker/integration adapters and the composition root change. If business rules change who gets notified or when, the notification use case/domain policy needs edits.

### 15.8. Is a Long Data-Mapping Adapter Considered Business Logic?

Not necessarily. A mapper translating many SDK fields, validating formats, and normalizing units can be long yet still strictly play an adapter role. Extract helpers, test schemas, and version SDKs—**never push SDK types into entities just to shorten an adapter**.

### 15.9. Does Splitting an Adapter Automatically Fix Coupling?

No. Splitting `FatController` into `ControllerA` and `ControllerB` while both still import `SqlStore`, write their own business rules, and call the email SDK leaves coupling intact. You must **move policy ownership and invert dependencies**, not merely shuffle lines of code.

## 16. Step-by-Step Process for Refactoring an Overloaded Adapter

This can be performed incrementally on a running system:

1. **Trace a use case end-to-end:** from HTTP/CLI/job through domain, persistence, external calls, and outcomes.
2. **Document current behavior:** business rules, error codes, statuses, transactions, notifications, and retries.
3. **Write characterization tests before changing code:** especially boundary states, unauthorized actors, and concurrent updates.
4. **Classify each responsibility:** transport, authentication, authorization, invariants, orchestration, persistence, notification.
5. **Define input boundaries and neutral DTOs:** no `Request` or SDK responses in the application.
6. **Move invariants into entities/domain policies:** intention-revealing methods ensuring errors leave no half-mutated state.
7. **Move orchestration into the interactor:** permissions, load, call domain, commit, map application result.
8. **Design output ports around commitments:** versions, transactions, idempotency, and outboxes where needed; do not just copy CRUD methods.
9. **Trim adapters:** HTTP maps protocols, SQL handles mapping/transactions, email sends only defined requests.
10. **Remove improper adapter-to-adapter dependencies:** move concrete wiring to the composition root; keep technical helpers where sensible.
11. **Protect external side effects:** use outbox/saga/retry/dedup properly; avoid arbitrary network calls inside DB transactions.
12. **Check the import graph:** domain/application do not import `infrastructure`, SQL/email do not import controllers, no suspicious cycles.
13. **Run unit, contract, and integration tests:** identical business outcomes across channels; real adapters honor port promises.
14. **Delete legacy paths after verification:** avoid keeping old controller rules alongside new entity rules.

### 16.1. Refactoring and Business Changes Must Stay Separate

If you simultaneously raise content thresholds, change statuses, and swap email providers, it becomes very hard to tell whether a difference came from refactoring or from the new policy. Separate **preserving old behavior** and **changing policy** into two well-tested changes unless intentionally executing a combined business migration.

### 16.2. Metrics for Tracking Progress

Do not set a goal like "shrink every adapter under 100 lines." Instead measure:

- How many business rules **exist only inside adapters**.
- Whether use cases can be unit tested **without booting frameworks**.
- Whether domain/application import `infrastructure`.
- How many **adapter-to-adapter business calls** and import cycles exist.
- Whether swapping SDKs/DBs forces entity/use case edits when business contracts have not changed.
- Whether integration tests prove transactions, outboxes, and concurrency per port contracts.
- Whether HTTP/CLI/worker channels return identical business semantics.

These measure boundary quality, not "more abstractions are better."

## 17. Practice Exercises

### Exercise A — Classify Statements in an HTTP Controller

A controller receives `articleId`, checks a cookie, checks `body.length >= 100`, calls the database, and returns `409` when the article is not ready.

**Task:** which parts stay in the HTTP adapter, and which must move?

**Hint:** Parsing IDs, verifying sessions, and mapping errors to HTTP belong in the adapter. Length/review/status rules move to the entity; permissions and load/modify/save ordering move to the use case; SQL is accessed through an output port.

### Exercise B — Distinguish Race-Guard Logic from Domain Logic

The entity checks `status === "DRAFT"` before publishing. The SQL adapter still runs `UPDATE ... WHERE status='DRAFT' AND version=:version`.

**Task:** is this bad duplication?

**Hint:** Not necessarily. The entity guards transitions on a snapshot; SQL checks the snapshot was not modified before commit. Ensure all write paths follow the same version policy and SQL does not invent different business thresholds.

### Exercise C — Cycle Across Three Adapters

`HttpController` imports `SqlArticleRepository`, the repository imports `EmailAdapter`, and the email adapter imports `HttpController` to reuse a formatting helper.

**Task:** draw the source dependency graph, highlight the cycle, and propose cleaner boundaries.

**Hint:** HTTP → SQL → Email → HTTP is a cycle. HTTP depends on an input boundary; the use case depends on a publication port; the SQL adapter implements the port; the notification flow uses a separate port; pure formatting can move to a dedicated helper if truly needed.

### Exercise D — Why Does Sending Emails in a Repository Cause Bugs?

A repository commits an article update, sending email fails and throws an exception, and the HTTP client retries the entire request.

**Task:** describe the risks and propose a more resilient mechanism.

**Hint:** DB and email do not share a transaction; the client may misread a committed write as failed, and retries can send duplicate emails. Use a transactional outbox to persist event-emission intent in the same commit, and let a worker send with deliberate retries/deduplication.

### Exercise E — Find the Owner for a Multi-Variant Policy

`ShippingSdkAdapter` contains `if (tier === "GOLD") fee *= 0.8`, while `SqlOrderRepository` holds a maximum fee cap.

**Task:** evaluate this organization and where each rule belongs.

**Hint:** Tier discounts and fee caps are domain policies; adapters only translate codes/units, call SDKs, or persist data. The use case loads tier and facts through ports, invokes policy, then saves/returns outcomes.

### Exercise F — Are Passing Fake Tests Enough?

`PublishArticleInteractor` unit tests pass using a fake `ArticlePublicationStore` returning `SAVED`, yet the SQL adapter runs two update/article-insert/outbox statements without a transaction.

**Task:** identify what is missing.

**Hint:** Unit tests only prove the use case honors the contract. The adapter breaks the atomicity promise; add integration tests forcing an outbox insert failure to verify article rollback, plus concurrent version tests.

### Exercise G — When an Adapter May Call Another Helper

`EmailSdkAdapter` imports `HttpRetryUtility` and `JsonCodec` from a shared infrastructure package, with no reverse imports and no business rules.

**Task:** does this necessarily violate Clean Architecture?

**Hint:** No. This can be legitimate technical collaboration among outer modules. Verify the helpers neither pull business policy into adapters, create source cycles, nor expose technology to domain/application.

### Exercise H — Diagnosing via Import Graph and Tests

To test publishing states, a use case test must spin up `Express.Request`, a fake ORM transaction, and an email SDK. Meanwhile, an import `application/publish-article.ts → infrastructure/sql` exists.

**Task:** list at least three warning signs and redesign the tests.

**Hint:** The use case depends on HTTP requests, concrete SQL, and the email SDK; the Dependency Rule is violated. Introduce input DTOs and `ArticlePublicationStore`/`Clock`/`EventIdGenerator` ports. Unit test with fakes; write separate adapter tests for HTTP mapping, SQL transactions, and the email SDK.

## 18. Checklist for Reviewing Adapters and Dependency Direction

- [ ] Every adapter has a clear boundary: HTTP, SQL/ORM, SDK, presenter, or worker.
- [ ] Invariants/state rules have an **owner** in the domain, not solely in controllers/repositories.
- [ ] Use cases own orchestration and required authorization, rather than letting adapters make business decisions.
- [ ] HTTP adapters only parse, authenticate, and map inputs/outputs; never pass raw `Request` into the core.
- [ ] Persistence adapters only map and execute I/O contracts; never pick email recipients or calculate discounts.
- [ ] SDK adapters never return raw SDK responses or vendor types across ports.
- [ ] Entities/domain never import frameworks, ORMs, email clients, or infrastructure modules.
- [ ] Use cases depend only on domain and inner-ring ports/contracts.
- [ ] Adapters implement output ports and the composition root wires concrete dependencies.
- [ ] No import cycles among controllers, SQL adapters, and notification adapters.
- [ ] Every adapter-to-adapter dependency has a one-way technical reason without hiding workflows.
- [ ] Writes use versions/transactions where needed; ports state commitments explicitly.
- [ ] Post-commit event emission uses outbox/durability mechanisms when required by the business.
- [ ] Retries/duplicate messages are analyzed for real side effects rather than assuming exactly-once.
- [ ] Actors/permissions are verified across trust boundaries, never trusting self-declared data.
- [ ] Domain unit tests require no DB or HTTP; use case tests use fake ports.
- [ ] Adapter contract/integration tests verify real mappings, concurrency, and transactions.
- [ ] Static architecture tests guard import directions and catch cycles requiring cleanup.
- [ ] Never "shrink" adapters by pushing SDK/ORM types or protocol details into the domain.
- [ ] During refactoring, avoid maintaining two sources of truth for the same business policy.

## Conclusion

**A large adapter is not automatically wrong; an adapter owning too much policy and unchecked cross-dependencies is the real problem.** Classify every line by its reason to change: parsing/mapping/transactions/retries belong to adapters; invariants and calculations belong to the domain; permissions and sequencing belong to use cases; wiring belongs to the composition root.

When reading a dependency graph, distinguish source imports, runtime calls, and data flow. The **Dependency Rule** allows SQL/HTTP/email adapters to depend on inner ports, while forbidding entities/use cases from importing back to concrete adapters. One adapter may use another technical helper, yet must never create cycles or hide business workflows behind direct calls across controllers, repositories, and email services.

Through the article-publishing example, moving `publish()` into the entity, `PublishArticleInteractor` into the application, `commitPublishedWithOutbox` guarantees into the port/SQL adapter, and notifications into a worker keeps policies consistent across channels, makes transactions verifiable, and lets technologies change without rewriting core business logic. That is the practical payoff of Clean Architecture: **clear boundaries, inward dependencies, contract-driven testing, and resilience as requirements evolve**.
