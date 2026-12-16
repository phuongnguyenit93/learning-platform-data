# Selecting Adapters by Environment and Substituting Fakes in Testing

## 1. Problem: Business Policy Should Not Know Where It Is Running

A learning platform has a Use Case to **view course enrollment details**. The Use Case must read the `Enrollment` from storage and ask a student directory system whether the learner's account is currently active. In production, data comes from PostgreSQL and an HTTP Student Directory. During unit tests, we want fixed mock data to verify policies without opening network connections.

If the Use Case selects adapter types itself using environment variables, it becomes hard to maintain:

~~~ts
// WRONG: Application depends on infrastructure and runtime environment.
import { PrismaClient } from "@prisma/client";
import { FakeEnrollmentReader } from "../tests/fakes";

class ViewEnrollment {
  async execute(input: unknown) {
    const reader = process.env.NODE_ENV === "test"
      ? new FakeEnrollmentReader([])
      : new PrismaClient();
    // The Use Case now knows Prisma, fakes, process.env, and initialization.
  }
}
~~~

The **Composition Root** is where concrete implementations are wired and selected per environment. Domain and Application know only the **ports/interfaces owned by the inside**. Swapping PostgreSQL for a fake in tests means replacing a **component at the outer boundary**, not adding an `if` branch inside the Use Case's algorithm.

Core principle:

> The environment decides **which adapter is wired in**; the Use Case decides **which policy is enforced**. These two decisions must never be mixed.

### Learning Outcomes

After this lesson, learners will be able to:

1. Explain Composition Root, Dependency Injection, and Dependency Inversion in Clean Architecture.
2. Design Application-side ports independent of Prisma, HTTP clients, and test fakes.
3. Wire different adapters for **development, test, staging, and production** without modifying Domain/Use Cases.
4. Build fakes with controllable data, errors, and call tracking in unit tests.
5. Distinguish fakes, stubs, spies, mocks, in-memory adapters, and real integration adapters.
6. Block dangerous configurations such as serving fake fixture data in production.
7. Manage scopes, lifecycles, connections, and cleanup in the proper assembly point.
8. Test both the wiring process and contracts between ports and implementations.

## 2. Layers and Responsibilities When Choosing Adapters

| Component | What does it own? | Example | Should not contain |
| --- | --- | --- | --- |
| **Domain** | Business invariants and policies | Rule that only `ACTIVE` learners may view enrollment details under assumed requirements | HTTP, Prisma, test fakes, `process.env` |
| **Application** | Use Cases, input/output models, and outbound ports | `ViewEnrollment`, `EnrollmentReader`, `LearnerDirectory` | URLs, database credentials, DI containers |
| **Infrastructure Adapter** | Technical fulfillment of a port | `PrismaEnrollmentReader`, `HttpLearnerDirectory` | Access-control decisions in place of the Use Case |
| **Test Adapter** | Controllable implementations for tests | `FakeEnrollmentReader`, `FakeLearnerDirectory` | Production data, mandatory internet connections |
| **Composition Root** | Object creation, graph wiring, adapter selection, resource open/close | `buildProductionApp`, `createTestComposition` | New business invariants |
| **Inbound Adapter** | Translating requests into Use Case inputs | Express Controller, CLI command | Direct ORM queries |

The Composition Root belongs to the outer layer, typically in **bootstrap/main**, a service entrypoint, or DI container configuration. It may import both Application and concrete implementations to wire them. That permission **must never bleed inward** into the Use Case.

### 2.1. The Dependency Rule in the Import Diagram

Convention: **`A → B`** means **source code A depends on B**, not runtime call order.

~~~mermaid
flowchart TB
  subgraph BOOT["Composition roots / entrypoints — outer layer"]
    PROD["Production Bootstrap"]
    TEST["Test Composition"]
  end
  subgraph INFRA["Adapters — outer layer"]
    PRISMA["PrismaEnrollmentReader"]
    HTTP["HttpLearnerDirectory"]
    FAKEREAD["FakeEnrollmentReader"]
    FAKEDIR["FakeLearnerDirectory"]
  end
  subgraph APP["Application"]
    USE["ViewEnrollment Use Case"]
    READER["EnrollmentReader Port"]
    DIRECTORY["LearnerDirectory Port"]
  end
  subgraph DOMAIN["Domain"]
    POLICY["EnrollmentAccessPolicy"]
  end
  PROD --> PRISMA
  PROD --> HTTP
  PROD --> USE
  TEST --> FAKEREAD
  TEST --> FAKEDIR
  TEST --> USE
  USE --> READER
  USE --> DIRECTORY
  USE --> POLICY
  PRISMA --> READER
  HTTP --> DIRECTORY
  FAKEREAD --> READER
  FAKEDIR --> DIRECTORY
~~~

Execution flow may run **Use Case → `EnrollmentReader.findVisibleTo` → `PrismaEnrollmentReader`**. Yet at the import level, `PrismaEnrollmentReader` imports the Application port. The Use Case imports neither `PrismaEnrollmentReader` nor fakes. That is **Dependency Inversion**.

### 2.2. DI Differs from DIP

- **Dependency Injection (DI)**: technique of supplying dependencies via constructors, factories, or function parameters.
- **Dependency Inversion Principle (DIP)**: high-level policy does not depend on low-level implementations; both depend on appropriate abstractions.
- **Composition Root**: the place deciding **which concrete instances** are passed and their lifecycles.

Using a DI container does not automatically achieve DIP. If a Use Case receives a concrete `PrismaClient` via constructor injection, it is still coupled to that technology.

## 3. Distinguishing Runtime Environments and Test Types

Environment categories do not always map one-to-one to adapter types. What matters is **which contract must be real and which risks are acceptable**.

| Environment / test type | Database | External service | Goal |
| --- | --- | --- | --- |
| **Local development** | Real dev DB or fixture adapter only when explicitly enabled | Sandbox API or explicit fake | Fast development without touching production data |
| **Application unit test** | Fake / In-memory | Fake / Spy | Verify policy and orchestration deterministically |
| **Adapter integration test** | Real test DB using the target engine | Stub HTTP server or sandbox | Verify SQL, mapping, timeouts, and protocol errors |
| **Service integration / component test** | Real test DB | Contracted stub API | Verify wiring and multi-layer collaboration |
| **Staging** | Real staging infrastructure | Sandbox or real staging service | Verify production-like deployment |
| **Production** | Real production infrastructure | Authorized production service | Serve real data with security and observability |

**Do not assume every unit test should run the entire system on fakes.** A Repository Adapter test must hit a real test database to prove unique constraints, query scoping, and transactions; fakes cannot prove those guarantees.

### 3.1. Adapter Selection Matrix Is a Deployment Policy

A safe adapter selection policy might look like:

- **production**: real adapters mandatory; fakes or fixture files unsupported.
- **staging**: real adapters pointing to staging/sandbox systems; no silent fakes.
- **development**: real adapters pointing to dev environment by default; fixtures allowed **only if explicitly enabled** and surfaced in logs/health.
- **test**: never start production bootstrap; test composition creates fakes directly; integration tests use a dedicated factory against a test database.

This is an illustrative policy, not the only valid rule for every organization. Some demo environments may use simulated data, provided they have **a distinct mode name, restricted access permissions, and guards against accidentally using production credentials**.

### 3.2. Environment Should Never Decide Business Policy

~~~ts
// WRONG: test and production get different business outcomes.
if (process.env.NODE_ENV === "test") {
  return { approved: true };
}
return policy.checkEligibility(input);
~~~

Tests written like this do not test the real policy. Instead, construct the **same Use Case and same Domain policy**, swapping only data sources / I/O ports with fakes offering controllable responses.

## 4. Walkthrough Scenario: Viewing the Learner's Own Enrollment

Assumptions:

1. An `Enrollment` has **`enrollmentId`**, **`tenantId`**, **`learnerId`**, **`courseId`**, and status `PENDING` or `CONFIRMED`.
2. Only an authenticated learner who is still **`ACTIVE`** may view their own enrollment details.
3. Enrollments belonging to another tenant or learner must be treated as **not found within the permitted scope**.
4. The Student Directory may return `ACTIVE`, `SUSPENDED`, `null`, or a technical failure.
5. The Use Case knows nothing about PostgreSQL, HTTP SDKs, or how tests construct fakes.
6. The HTTP API exposes only `enrollmentId`, `courseId`, and `status`; never expose `tenantId` and `learnerId` in the response.

Two data sources:

- **`EnrollmentReader` port**: enrollment data stored in the platform's database.
- **`LearnerDirectory` port**: learner standing fetched from an external account management service.

One Use Case instance can run with **Prisma + HTTP** in production, **Fake + Fake** in unit tests, or **Prisma test database + stub HTTP** in component tests without changing business code.

## 5. Domain: Pure Policy That Never Reads Environment Variables

~~~ts
// src/domain/enrollment-access-policy.ts
export type LearnerStanding = "ACTIVE" | "SUSPENDED";

export type EnrollmentStatus = "PENDING" | "CONFIRMED";

export type EnrollmentDetails = Readonly<{
  enrollmentId: string;
  tenantId: string;
  learnerId: string;
  courseId: string;
  status: EnrollmentStatus;
}>;

export class EnrollmentAccessError extends Error {
  constructor(
    public readonly code: "LEARNER_INACTIVE" | "LEARNER_NOT_FOUND",
  ) {
    super(code);
  }
}

export class EnrollmentAccessPolicy {
  assertLearnerCanView(standing: LearnerStanding | null): void {
    if (standing === null) {
      throw new EnrollmentAccessError("LEARNER_NOT_FOUND");
    }
    if (standing !== "ACTIVE") {
      throw new EnrollmentAccessError("LEARNER_INACTIVE");
    }
  }
}
~~~

The domain policy accepts only **normalized values** and never makes HTTP calls. A Gateway Adapter translates raw responses from the Student Directory into `LearnerStanding` or a meaningful integration error. The domain does not care whether it is running locally, in CI, or in production.

This is a **minimal** example. Real products may need support staff permissions, unverified learners, deleted courses, or historical-data viewing policies. Those rules belong in Domain/Application, never tucked privately inside a Fake.

## 6. Application: Two Ports and One Stable Use Case

### 6.1. Declaring Ports on the Consumer Side

~~~ts
// src/application/view-enrollment-ports.ts
import type {
  EnrollmentDetails, LearnerStanding,
} from "../domain/enrollment-access-policy";

export type VerifiedActor = Readonly<{
  tenantId: string;
  learnerId: string;
}>;

export interface EnrollmentReader {
  findVisibleTo(input: Readonly<{
    enrollmentId: string;
    actor: VerifiedActor;
  }>): Promise<EnrollmentDetails | null>;
}

export interface LearnerDirectory {
  getStanding(input: VerifiedActor): Promise<LearnerStanding | null>;
}

export class DependencyUnavailable extends Error {
  constructor() {
    super("DEPENDENCY_UNAVAILABLE");
  }
}
~~~

**Interfaces reside in Application** because the Use Case needs those two capabilities. Both the real adapter and the fake must implement the contract. Never place interfaces inside the Prisma/HTTP package or `tests` folder and have Application import outward.

### 6.2. Use Case Does Not Depend on Concrete Implementations

~~~ts
// src/application/view-enrollment.ts
import {
  EnrollmentAccessPolicy,
} from "../domain/enrollment-access-policy";
import type {
  EnrollmentReader, LearnerDirectory, VerifiedActor,
} from "./view-enrollment-ports";

export type ViewEnrollmentResult =
  | Readonly<{
      found: true;
      enrollmentId: string;
      courseId: string;
      status: "PENDING" | "CONFIRMED";
    }>
  | Readonly<{ found: false }>;

export class ViewEnrollment {
  constructor(
    private readonly enrollments: EnrollmentReader,
    private readonly learners: LearnerDirectory,
    private readonly policy: EnrollmentAccessPolicy,
  ) {}

  async execute(input: Readonly<{
    actor: VerifiedActor;
    enrollmentId: string;
  }>): Promise<ViewEnrollmentResult> {
    if (
      !input || !input.actor ||
      typeof input.enrollmentId !== "string" ||
      !input.enrollmentId.trim() ||
      typeof input.actor.tenantId !== "string" ||
      !input.actor.tenantId.trim() ||
      typeof input.actor.learnerId !== "string" ||
      !input.actor.learnerId.trim()
    ) {
      throw new Error("INVALID_VIEW_ENROLLMENT_INPUT");
    }

    const details = await this.enrollments.findVisibleTo(input);
    if (
      !details ||
      details.enrollmentId !== input.enrollmentId ||
      details.tenantId !== input.actor.tenantId ||
      details.learnerId !== input.actor.learnerId
    ) {
      return { found: false };
    }

    const standing = await this.learners.getStanding(input.actor);
    this.policy.assertLearnerCanView(standing);

    return {
      found: true,
      enrollmentId: details.enrollmentId,
      courseId: details.courseId,
      status: details.status,
    };
  }
}
~~~

**Details absent from the Use Case:** PostgreSQL table names, `PrismaClient`, Student Directory URLs, HTTP statuses, test fixtures, `process.env`, `container.resolve()`, and connection closing logic.

**Actor data must be trusted:** `verifiedActor` must be constructed by an inbound authentication boundary after verifying tokens/sessions. Defining `VerifiedActor` in TypeScript does not mean an object copied from a request body is authenticated. Re-checking `learnerId`/`tenantId` in the Use Case acts as defense in depth if an adapter returns an out-of-scope record.

### 6.3. Why Not Pass the Use Case a Bag Containing Every Service?

~~~ts
// Discouraged: Service Locator obscures dependencies.
class ViewEnrollment {
  constructor(private readonly services: ServiceContainer) {}

  async execute(input: unknown) {
    const db = this.services.resolve("prisma");
    const directory = this.services.resolve("studentDirectory");
  }
}
~~~

When using a Service Locator in Application, the constructor no longer shows what the Use Case actually needs, and the inner layer learns about containers or technical resource keys. **Constructor Injection** with `EnrollmentReader` and `LearnerDirectory` keeps dependencies explicit and easy to test with fakes.

## 7. Implementing Real Adapters in Infrastructure

### 7.1. `PrismaEnrollmentReader`

Assume the Prisma schema defines an `enrollment` model with `id`, `tenantId`, `learnerId`, `courseId`, and `status`.

~~~ts
// src/adapters/db/prisma-enrollment-reader.ts
import type { PrismaClient } from "@prisma/client";
import type {
  EnrollmentReader,
} from "../../application/view-enrollment-ports";
import type {
  EnrollmentStatus,
} from "../../domain/enrollment-access-policy";

export class PrismaEnrollmentReader implements EnrollmentReader {
  constructor(private readonly db: PrismaClient) {}

  async findVisibleTo(input: {
    enrollmentId: string;
    actor: { tenantId: string; learnerId: string };
  }) {
    const row = await this.db.enrollment.findFirst({
      where: {
        id: input.enrollmentId,
        tenantId: input.actor.tenantId,
        learnerId: input.actor.learnerId,
      },
      select: {
        id: true,
        tenantId: true,
        learnerId: true,
        courseId: true,
        status: true,
      },
    });

    if (!row) return null;
    if (row.status !== "PENDING" && row.status !== "CONFIRMED") {
      throw new Error("UNSUPPORTED_ENROLLMENT_STATUS");
    }

    const status: EnrollmentStatus = row.status;
    return {
      enrollmentId: row.id,
      tenantId: row.tenantId,
      learnerId: row.learnerId,
      courseId: row.courseId,
      status,
    };
  }
}
~~~

The adapter uses Prisma and the database schema, while **Application knows nothing about Prisma**. The query enforces scoping by `tenantId` and `learnerId`, and its projection selects only needed columns. Never return raw ORM rows directly to avoid leaking technical columns.

### 7.2. `HttpLearnerDirectory`

An external Gateway can use `fetch` and Zod to validate responses at runtime:

~~~ts
// src/adapters/http-client/http-learner-directory.ts
import { z } from "zod";
import {
  DependencyUnavailable,
} from "../../application/view-enrollment-ports";
import type {
  LearnerDirectory, VerifiedActor,
} from "../../application/view-enrollment-ports";

const StandingSchema = z.object({
  standing: z.enum(["ACTIVE", "SUSPENDED"]),
}).strict();

export class HttpLearnerDirectory implements LearnerDirectory {
  constructor(
    private readonly baseUrl: URL,
    private readonly serviceToken: string,
    private readonly transport: typeof fetch = fetch,
  ) {}

  async getStanding(actor: VerifiedActor) {
    const url = new URL(
      "learners/" + encodeURIComponent(actor.learnerId) + "/standing",
      this.baseUrl,
    );

    try {
      const response = await this.transport(url, {
        headers: {
          Authorization: "Bearer " + this.serviceToken,
          "X-Tenant-Id": actor.tenantId,
        },
        signal: AbortSignal.timeout(2000),
      });

      // Valid only if upstream defines 404 as not found.
      if (response.status === 404) return null;
      if (!response.ok) throw new DependencyUnavailable();

      const data: unknown = await response.json();
      const parsed = StandingSchema.safeParse(data);
      if (!parsed.success) throw new DependencyUnavailable();
      return parsed.data.standing;
    } catch (error) {
      if (error instanceof DependencyUnavailable) throw error;
      throw new DependencyUnavailable();
    }
  }
}
~~~

**Assumptions to verify in deployment:** `fetch`/`AbortSignal.timeout` are supported by the runtime; upstream actually validates the token and tenant scoping; the endpoint interprets `404` per contract; the URL comes from validated config rather than arbitrary client-supplied hosts; bearer tokens and private responses are never logged.

This is a **real implementation**, yet it does not decide what a `SUSPENDED` learner may view. It merely returns `LearnerStanding` for the Domain policy to evaluate.

## 8. Wiring Dependencies Without Selecting Adapters Inside the Use Case

### 8.1. A Pure Factory to Wire the Application Graph

~~~ts
// src/bootstrap/compose-view-enrollment.ts
import { EnrollmentAccessPolicy } from
  "../domain/enrollment-access-policy";
import { ViewEnrollment } from "../application/view-enrollment";
import type {
  EnrollmentReader, LearnerDirectory,
} from "../application/view-enrollment-ports";

export type ViewEnrollmentDependencies = Readonly<{
  enrollments: EnrollmentReader;
  learners: LearnerDirectory;
}>;

export function composeViewEnrollment(
  dependencies: ViewEnrollmentDependencies,
): ViewEnrollment {
  return new ViewEnrollment(
    dependencies.enrollments,
    dependencies.learners,
    new EnrollmentAccessPolicy(),
  );
}
~~~

This factory needs no knowledge of which concrete adapters are passed in. It assembles the Application slice from ports. The **higher-level Composition Root** decides between real instances and fakes.

### 8.2. Flow of Selecting Implementations by Environment

~~~mermaid
flowchart TD
  A["Read and validate runtime config"] --> B{"Environment?"}
  B -->|"production / staging"| C["Real Prisma + HTTP Directory"]
  B -->|"development"| D{"Fixtures explicitly enabled?"}
  D -->|"No"| C2["Dev Prisma + Sandbox Directory"]
  D -->|"Yes"| E["Fake Development Adapter"]
  B -->|"test"| F["Dedicated Test Composition"]
  C --> G["composeViewEnrollment"]
  C2 --> G
  E --> G
  F --> G
  G --> H["Controller / CLI / Use Case"]
~~~

**Never** scatter adapter selection across `if` expressions in controllers, repositories, and domain services. A single clear selection point makes config audits straightforward, clarifies which environments use fakes, and prevents a production deploy from accidentally serving fixture data.

## 9. Environment Configuration: Fail Closed and Keep Fakes Out of Production

### 9.1. Separate `APP_ENV` and `ADAPTER_MODE`

Example convention:

- **`APP_ENV`**: `development`, `test`, `staging`, `production`; never guess when missing or invalid.
- **`ADAPTER_MODE`**: `real` or `fixtures`; `fixtures` is allowed only in permitted development contexts.
- **`DATABASE_URL` / `DIRECTORY_URL` / `DIRECTORY_TOKEN`**: required when using `real` adapters.

Avoid a generic `TEST_MODE` flag allowed everywhere, and never automatically pick fakes when database connection fails. **A production connection failure must surface as an error**, not an excuse to silently serve mock data.

~~~ts
// src/bootstrap/runtime-config.ts
export type AppEnvironment =
  | "development" | "test" | "staging" | "production";
export type AdapterMode = "real" | "fixtures";

export type RuntimeConfig = Readonly<{
  environment: AppEnvironment;
  adapterMode: AdapterMode;
  directoryUrl?: URL;
  directoryToken?: string;
}>;

function parseEnvironment(value: string | undefined): AppEnvironment {
  switch (value) {
    case "development":
    case "test":
    case "staging":
    case "production":
      return value;
    default:
      throw new Error("INVALID_APP_ENV");
  }
}

function parseAdapterMode(value: string | undefined): AdapterMode {
  if (value === undefined || value === "real") return "real";
  if (value === "fixtures") return "fixtures";
  throw new Error("INVALID_ADAPTER_MODE");
}

export function readRuntimeConfig(
  env: Record<string, string | undefined>,
): RuntimeConfig {
  const environment = parseEnvironment(env.APP_ENV);
  const adapterMode = parseAdapterMode(env.ADAPTER_MODE);

  if (
    (environment === "production" || environment === "staging") &&
    adapterMode !== "real"
  ) {
    throw new Error("FAKE_ADAPTER_FORBIDDEN");
  }
  if (environment === "test") {
    throw new Error("USE_DEDICATED_TEST_COMPOSITION");
  }

  if (adapterMode === "fixtures") {
    if (environment !== "development") {
      throw new Error("FAKE_ADAPTER_FORBIDDEN");
    }
    return { environment, adapterMode };
  }

  // Prisma reads DATABASE_URL via its datasource configuration.
  if (!env.DATABASE_URL?.trim()) {
    throw new Error("DATABASE_URL_REQUIRED");
  }
  if (!env.DIRECTORY_TOKEN?.trim()) {
    throw new Error("DIRECTORY_TOKEN_REQUIRED");
  }
  const rawUrl = env.DIRECTORY_URL;
  if (!rawUrl) throw new Error("DIRECTORY_URL_REQUIRED");
  const directoryUrl = new URL(rawUrl);
  if (directoryUrl.protocol !== "https:") {
    throw new Error("DIRECTORY_HTTPS_REQUIRED");
  }

  return {
    environment,
    adapterMode,
    directoryUrl,
    directoryToken: env.DIRECTORY_TOKEN,
  };
}
~~~

**This is an illustrative configuration**, not a complete security suite: real systems need hostname allowlists or network rules, TLS, credential policies, secret rotation, timeouts, and pool limits. Having a non-empty `DATABASE_URL` does not prove it points to the intended database cluster; deployment pipelines must govern routing/secret namespaces and target environments.

### 9.2. Never Let Production Errors Trigger a Fake Fallback

~~~ts
// WRONG: fake data could be served to real customers.
try {
  await prisma.$connect();
} catch {
  return new FakeEnrollmentReader(sampleData);
}
~~~

In production, when unable to connect to a required dependency, the Composition Root should **fail startup or mark itself unready** per policy. Never fabricate plausible-looking results from fixtures; doing so violates service correctness and risks leaking fake information.

### 9.3. Environment Should Never Dictate Business Policy

The Composition Root may use `APP_ENV` to wire adapters and tune timeouts/logging. **It must never alter business facts**, such as increasing seat counts, auto-activating learners, or relaxing permissions just because the environment is staging. If a demo scenario needs custom behavior, put it in a controlled product/demo mode rather than mixing it into real Use Case business policies.

## 10. Production Composition Root with Real Implementations

### 10.1. Initialize, Connect, and Wire the Use Case

~~~ts
// src/bootstrap/live-composition.ts
import { PrismaClient } from "@prisma/client";
import { composeViewEnrollment } from "./compose-view-enrollment";
import { PrismaEnrollmentReader } from
  "../adapters/db/prisma-enrollment-reader";
import { HttpLearnerDirectory } from
  "../adapters/http-client/http-learner-directory";
import type { RuntimeConfig } from "./runtime-config";

export async function createLiveComposition(config: RuntimeConfig) {
  if (config.adapterMode !== "real") {
    throw new Error("LIVE_COMPOSITION_REQUIRES_REAL_ADAPTERS");
  }
  if (!config.directoryUrl || !config.directoryToken) {
    throw new Error("LIVE_DIRECTORY_CONFIG_MISSING");
  }

  // Example: Prisma datasource in schema reads URL from DATABASE_URL.
  const db = new PrismaClient();

  try {
    await db.$connect();
    const enrollments = new PrismaEnrollmentReader(db);
    const learners = new HttpLearnerDirectory(
      config.directoryUrl,
      config.directoryToken,
    );
    const useCase = composeViewEnrollment({ enrollments, learners });

    return {
      useCase,
      // Composition Root owns Prisma Client and closes it.
      close: async () => { await db.$disconnect(); },
    };
  } catch (error) {
    try {
      await db.$disconnect();
    } catch (cleanupError) {
      throw new AggregateError(
        [error, cleanupError],
        "LIVE_COMPOSITION_START_FAILED",
      );
    }
    throw error;
  }
}
~~~

**`PrismaClient` is created once per application instance**, not per request. The repository adapter merely borrows the injected client and never disconnects after each read. If a separate HTTP client/agent has its own lifecycle, its owner in the Composition Root must close it too.

### 10.2. Production and Staging Entry Point

~~~ts
// src/bootstrap/live-entrypoint.ts — abbreviated
import { readRuntimeConfig } from "./runtime-config";
import { createLiveComposition } from "./live-composition";

export async function startLiveApp() {
  const config = readRuntimeConfig(process.env);
  if (config.adapterMode !== "real") {
    throw new Error("LIVE_ENTRYPOINT_REQUIRES_REAL_ADAPTERS");
  }

  const composition = await createLiveComposition(config);
  try {
    // Build HTTP adapter with composition.useCase.
    // registerRoutesAndStartServer lives in the framework layer.
    const server = await registerRoutesAndStartServer(
      composition.useCase,
    );
    return {
      // Stop accepting requests and drain before closing database.
      stop: async () => {
        try {
          await server.closeGracefully();
        } finally {
          // Still clean up database if HTTP shutdown throws.
          await composition.close();
        }
      },
    };
  } catch (error) {
    await composition.close();
    throw error;
  }
}
~~~

`registerRoutesAndStartServer` is an illustrative placeholder for the inbound adapter. In real deployments, shutdown must be idempotent and handle `SIGTERM`, readiness, and timeouts; even if `server.closeGracefully()` fails, database connections must still be cleaned up. That belongs to the host, not the Use Case.

**Important scope limit:** staging and production both pass through **`real` composition**, yet point to **isolated resources**. Never allow test databases or sandbox credentials to be configured as production endpoints merely because both use real adapters.

### 10.3. One Selection Point, No Scattered `if/else` Branches

Splitting entrypoints makes auditing straightforward:

~~~text
src/bootstrap/
  live-entrypoint.ts         -> calls createLiveComposition
  dev-fixtures-entrypoint.ts -> verifies development + fixtures
tests/support/
  create-test-composition.ts -> isolated fakes per test
  create-db-test-runtime.ts  -> real test DB + HTTP stub
~~~

All paths ultimately pass the same **`ViewEnrollment`** type into inbound adapters. No environment conditionals exist in Domain or Application.

## 11. Fake Adapters for Testing: Deterministic Yet Faithful to the Contract

A **Fake** is a working implementation of a port, typically backed by in-memory data. It differs from a **mock with pre-programmed expectations**: a fake maintains state and simple behavior so tests use it as a lightweight stand-in for the real port. A good fake lets you control data without simulating Prisma/HTTP internals.

### 11.1. `FakeEnrollmentReader`

~~~ts
// tests/support/fake-enrollment-reader.ts
import type {
  EnrollmentReader, VerifiedActor,
} from "../../src/application/view-enrollment-ports";
import type {
  EnrollmentDetails,
} from "../../src/domain/enrollment-access-policy";

export class FakeEnrollmentReader implements EnrollmentReader {
  readonly calls: Array<{
    enrollmentId: string;
    actor: VerifiedActor;
  }> = [];

  private readonly records = new Map<string, EnrollmentDetails>();
  errorToThrow: Error | null = null;

  constructor(records: readonly EnrollmentDetails[] = []) {
    for (const record of records) {
      this.records.set(record.enrollmentId, { ...record });
    }
  }

  async findVisibleTo(input: {
    enrollmentId: string;
    actor: VerifiedActor;
  }): Promise<EnrollmentDetails | null> {
    this.calls.push({
      enrollmentId: input.enrollmentId,
      actor: { ...input.actor },
    });

    if (this.errorToThrow) throw this.errorToThrow;
    const record = this.records.get(input.enrollmentId);
    if (!record) return null;

    // Preserve tenant scoping and learner ownership from the contract.
    if (
      record.tenantId !== input.actor.tenantId ||
      record.learnerId !== input.actor.learnerId
    ) return null;
    return { ...record };
  }
}
~~~

**Why does the fake check tenant/learner?** If the fake always returned records solely by `enrollmentId`, Use Case tests might pass while misunderstanding the "read within permitted scope" contract. Fakes should simulate **port semantics**, not SQL tables.

**Why return copies?** Prevents a test from accidentally mutating a fixture by reference and making other tests depend on execution order. More complex fakes may need deep copies for nested objects; this example has only primitive fields.

### 11.2. `FakeLearnerDirectory`

~~~ts
// tests/support/fake-learner-directory.ts
import type {
  LearnerDirectory, VerifiedActor,
} from "../../src/application/view-enrollment-ports";
import type {
  LearnerStanding,
} from "../../src/domain/enrollment-access-policy";

export class FakeLearnerDirectory implements LearnerDirectory {
  readonly calls: VerifiedActor[] = [];
  errorToThrow: Error | null = null;

  private readonly standings = new Map<string, LearnerStanding>();

  constructor(entries: ReadonlyArray<{
    tenantId: string;
    learnerId: string;
    standing: LearnerStanding;
  }> = []) {
    for (const entry of entries) {
      this.standings.set(
        JSON.stringify([entry.tenantId, entry.learnerId]),
        entry.standing,
      );
    }
  }

  async getStanding(actor: VerifiedActor): Promise<LearnerStanding | null> {
    this.calls.push({ ...actor });
    if (this.errorToThrow) throw this.errorToThrow;
    return this.standings.get(
      JSON.stringify([actor.tenantId, actor.learnerId]),
    ) ?? null;
  }
}
~~~

The fake returns **`null` for learners missing from the fixture**, `SUSPENDED` when the fixture says `SUSPENDED`, or **throws a technical error** when the test sets `errorToThrow`. It never defaults every learner to `ACTIVE`; that would mask eligibility policies.

### 11.3. Fakes Implement the Port, Not a Hidden API

The Use Case must never call:

~~~ts
// WRONG: Use Case depends on a fake-specific method.
this.enrollments.setTestData(someFixture);
~~~

If a method exists solely to manipulate test fixtures, it belongs to the **test harness API** and must never be added to an Application port just for test convenience.

### 11.4. Do Not Share Stateful Fake Singletons Across Independent Tests

A `FakeEnrollmentReader` with `calls`, `records`, and `errorToThrow` is **stateful**. Sharing one singleton across the entire test suite lets tests contaminate each other:

- Test B sees calls made by test A.
- Test B hits an exception left set by test A.
- Parallel tests overwrite each other's fixtures.

Prefer constructing a **fresh composition per test**, or enforce clear fixture lifecycles without sharing mutable state across parallel tests.

## 12. Dedicated Test Composition Does Not Read `process.env`

Instead of calling production bootstrap and altering `NODE_ENV` to trick it, tests call a dedicated factory accepting explicit data:

~~~ts
// tests/support/create-test-composition.ts
import { composeViewEnrollment } from
  "../../src/bootstrap/compose-view-enrollment";
import type {
  EnrollmentDetails, LearnerStanding,
} from "../../src/domain/enrollment-access-policy";
import { FakeEnrollmentReader } from "./fake-enrollment-reader";
import { FakeLearnerDirectory } from "./fake-learner-directory";

export type TestFixture = Readonly<{
  enrollments?: readonly EnrollmentDetails[];
  learners?: ReadonlyArray<{
    tenantId: string;
    learnerId: string;
    standing: LearnerStanding;
  }>;
}>;

export function createTestComposition(fixture: TestFixture = {}) {
  const enrollments = new FakeEnrollmentReader(
    fixture.enrollments ?? [],
  );
  const learners = new FakeLearnerDirectory(
    fixture.learners ?? [],
  );
  const useCase = composeViewEnrollment({ enrollments, learners });

  return { useCase, enrollments, learners };
}
~~~

This is **a Composition Root dedicated to testing**. It builds the exact same Domain Policy and Use Case as production, swapping only the port adapters. No `PrismaClient`, network connection, or DI container library is needed to test a business algorithm.

**Do not** make every Use Case dependency nullable for testing convenience:

~~~ts
// WRONG: fake fallback inside constructor.
constructor(reader?: EnrollmentReader) {
  this.reader = reader ?? new FakeEnrollmentReader([]);
}
~~~

When a required dependency is missing, the Composition Root must report a configuration error instead of silently creating a fake that lets production "run" on empty data.

## 13. Development Fixtures: A Controlled Option

A development team may want to run the UI offline without a database or Student Directory. That is reasonable if **permitted only in development**, clearly marked as fixture mode, and guaranteed free of production secrets/endpoints.

### 13.1. Separate Fixtures Entry Point

~~~ts
// src/bootstrap/dev-fixtures-entrypoint.ts — illustrative
import { readRuntimeConfig } from "./runtime-config";
import { composeViewEnrollment } from "./compose-view-enrollment";
import { DevFixtureEnrollmentReader } from
  "../dev-fixtures/dev-enrollment-reader";
import { DevFixtureLearnerDirectory } from
  "../dev-fixtures/dev-learner-directory";

export async function startDevFixtures() {
  const config = readRuntimeConfig(process.env);
  if (
    config.environment !== "development" ||
    config.adapterMode !== "fixtures"
  ) {
    throw new Error("DEV_FIXTURES_MODE_NOT_ALLOWED");
  }

  const useCase = composeViewEnrollment({
    enrollments: new DevFixtureEnrollmentReader(),
    learners: new DevFixtureLearnerDirectory(),
  });
  // Start HTTP app with explicit operational label: ADAPTER_MODE=fixtures.
  return startFixtureHttpApp(useCase);
}
~~~

`DevFixtureEnrollmentReader` and `DevFixtureLearnerDirectory` are dedicated development adapters; they can share ideas with test fakes but should not be arbitrarily imported from the test runner; `startFixtureHttpApp` is an assumed helper in the HTTP adapter.

**Runtime guards alone are not enough if the wrong entrypoint is built/deployed.** Pipeline controls are also needed so production artifacts never package or launch the fixture entrypoint, and production configs never grant fixture mode access to real data.

### 13.2. What Must Be Surfaced When Running Fixtures

- Startup logs carry a clear marker: **`ADAPTER_MODE=fixtures`** (never exposing secrets).
- Internal health/diagnostics may indicate demo mode; keep that label out of public APIs if unnecessary.
- Fixture data must never sync into real data stores.
- Never trigger real production payments, emails, or notifications from fixtures.
- Avoid real personal data inside fixtures.
- When switching back to live mode, restart/re-wire the graph through the proper process rather than hot-swapping instances inside a running Use Case.

If fixture mode is strictly internal, block public network access and apply **least privilege** to networks and credentials.

## 14. Protecting the True Nature of Test Doubles

Not every substitute object is a fake. Pick the right double for the goal.

| Type | Mechanism | When to use | Pitfall |
| --- | --- | --- | --- |
| **Stub** | Returns canned data | Simple branches with minimal state | Does not prove real storage logic |
| **Fake** | Working implementation, usually in-memory | Multi-case tests with state/call tracking | May not simulate transactions/concurrency |
| **Spy** | Records calls/arguments | Verifying Use Case sends right commands | Tests easily over-couple to internal call order |
| **Mock** | Declares expectations on interactions | Confirming mandatory collaborator interactions | Over-mocking implementation details |
| **Dummy** | Placeholder filling unused parameters | Branches not touching that dependency | Using a dummy for an active dependency hides bugs |
| **Real adapter** | Uses real or sandbox DB/services | Verifying integration, transactions, schemas | Slower; requires resource isolation |

In our example, `FakeEnrollmentReader` also records **`calls`**, so it doubles as a spy. Terminology matters less than **what the test aims to prove** and which semantics the substitute simulates.

### 14.1. Replace Fakes with Plain Functions When State Is Unneeded

TypeScript supports object literals:

~~~ts
const enrollmentReader: EnrollmentReader = {
  findVisibleTo: async () => ({
    enrollmentId: "enr-1",
    tenantId: "school-1",
    learnerId: "learner-1",
    courseId: "course-1",
    status: "CONFIRMED",
  }),
};
~~~

This can be a **good enough stub** for a small test. You do not always need a dedicated `Fake` class when an object literal expresses the scenario clearly. Still, a stub that unconditionally returns data without checking tenant/learner **cannot substitute** for a repository scoping contract test.

### 14.2. Never Use Fakes to Prove Unique Constraints or ACID

An in-memory `Map` can prevent duplicate keys in a single thread, yet it does not prove PostgreSQL enforces:

- `UNIQUE (tenantId, learnerId, courseId)`.
- Transaction rollback when the third SQL statement fails.
- Row locking, isolation, and optimistic concurrency across processes.
- Migrations, schema mapping, and indexes.

Those guarantees must be verified against the **real adapter and a test database**. Fakes can mimic contract-level outcomes, never be presented as proof of real infrastructure behavior.

## 15. Unit Testing the Use Case Using the Same Graph with Swapped Adapters

### 15.1. Correct Outcome When Learner Is `ACTIVE`

~~~ts
// tests/application/view-enrollment.test.ts
import { describe, it, expect } from "vitest";
import { createTestComposition } from
  "../support/create-test-composition";

const actor = {
  learnerId: "learner-1",
  tenantId: "school-1",
} as const;

const enrollment = {
  enrollmentId: "enr-1",
  courseId: "course-1",
  tenantId: "school-1",
  learnerId: "learner-1",
  status: "CONFIRMED",
} as const;

describe("ViewEnrollment", () => {
  it("reads the right scope and returns response without leaking tenant/learner", async () => {
    const { useCase, enrollments, learners } = createTestComposition({
      enrollments: [enrollment],
      learners: [{ ...actor, standing: "ACTIVE" }],
    });

    const response = await useCase.execute({
      actor,
      enrollmentId: "enr-1",
    });

    expect(response).toEqual({
      found: true,
      enrollmentId: "enr-1",
      courseId: "course-1",
      status: "CONFIRMED",
    });
    expect(enrollments.calls).toEqual([{
      actor,
      enrollmentId: "enr-1",
    }]);
    expect(learners.calls).toEqual([actor]);
    expect(response).not.toHaveProperty("tenantId");
    expect(response).not.toHaveProperty("learnerId");
  });
});
~~~

This test requires neither a database nor a real Student Directory. It exercises the **actual Use Case** and verifies which fields may be exposed in the response.

### 15.2. `SUSPENDED` Learner

~~~ts
it("rejects suspended learner", async () => {
  const { useCase } = createTestComposition({
    enrollments: [enrollment],
    learners: [{ ...actor, standing: "SUSPENDED" }],
  });

  await expect(useCase.execute({
    actor,
    enrollmentId: "enr-1",
  })).rejects.toThrow("LEARNER_INACTIVE");
});
~~~

Never replace the Domain Policy with a fake. The `SUSPENDED` **data** comes from the fake Directory, while the rejection decision comes from the **real `EnrollmentAccessPolicy`**.

### 15.3. Not Found or Wrong Tenant

~~~ts
it("does not leak enrollments from another tenant", async () => {
  const { useCase, learners } = createTestComposition({
    enrollments: [
      { ...enrollment, tenantId: "another-school" },
    ],
    learners: [{ ...actor, standing: "ACTIVE" }],
  });

  expect(await useCase.execute({
    actor,
    enrollmentId: "enr-1",
  })).toEqual({ found: false });

  // No need to call Directory when no Enrollment exists in scope.
  expect(learners.calls).toHaveLength(0);
});
~~~

Another vital test is **a fake adapter returning an out-of-scope record**. Even then, the Use Case must verify `tenantId` and `learnerId` itself before publishing, acting as a second line of defense. A test can inject a stub intentionally returning a wrong-tenant record and assert `found: false`.

### 15.4. Infrastructure Errors Are Not Silently Turned into Valid Outcomes by Fakes

~~~ts
import { DependencyUnavailable } from
  "../../src/application/view-enrollment-ports";

it("preserves DependencyUnavailable error from Directory", async () => {
  const { useCase, learners } = createTestComposition({
    enrollments: [enrollment],
    learners: [{ ...actor, standing: "ACTIVE" }],
  });
  learners.errorToThrow = new DependencyUnavailable();

  await expect(useCase.execute({
    actor,
    enrollmentId: "enr-1",
  })).rejects.toThrow("DEPENDENCY_UNAVAILABLE");
});
~~~

Application/HTTP error mappers can translate this into a temporary-unavailability error; tests must never default to `ACTIVE` or return `found: false` when the dependency actually failed.

## 16. Testing the Composition Root Itself and Adapter Selection Rules

Use Case unit tests prove policy, **yet do not prove production wires the right adapters**. Mode selection and wiring must be tested too.

### 16.1. Production and Staging Must Reject Fixtures

~~~ts
// tests/bootstrap/runtime-config.test.ts
import { describe, it, expect } from "vitest";
import { readRuntimeConfig } from
  "../../src/bootstrap/runtime-config";

describe("runtime config selection", () => {
  it.each(["production", "staging"])(
    "rejects fixture mode in %s",
    (environment) => {
      expect(() => readRuntimeConfig({
        APP_ENV: environment,
        ADAPTER_MODE: "fixtures",
      })).toThrow("FAKE_ADAPTER_FORBIDDEN");
    },
  );

  it("allows fixtures in development when explicitly configured", () => {
    expect(readRuntimeConfig({
      APP_ENV: "development",
      ADAPTER_MODE: "fixtures",
    })).toEqual({
      environment: "development",
      adapterMode: "fixtures",
    });
  });

  it("rejects unknown APP_ENV", () => {
    expect(() => readRuntimeConfig({
      APP_ENV: "unknown",
    })).toThrow("INVALID_APP_ENV");
  });

  it("test must use dedicated test composition", () => {
    expect(() => readRuntimeConfig({
      APP_ENV: "test",
    })).toThrow("USE_DEDICATED_TEST_COMPOSITION");
  });
});
~~~

### 16.2. Never Fall Back to a Fake When Database URL Is Missing

~~~ts
it("does not fall back to fake when production lacks DATABASE_URL", () => {
  expect(() => readRuntimeConfig({
    APP_ENV: "production",
    ADAPTER_MODE: "real",
    DIRECTORY_URL: "https://directory.example/api/",
    DIRECTORY_TOKEN: "dummy-for-config-test",
  })).toThrow("DATABASE_URL_REQUIRED");
});
~~~

An additional test should confirm **`APP_ENV=production` with omitted `ADAPTER_MODE`** selects `real` mode, yet still **refuses to start** if required secrets are missing. Never write tests depending on real credentials; use dummy values strictly to exercise parser validation.

### 16.3. Integration Testing Live Wiring Needs Test Resources

To prove the real Composition Root works, run an integration test using:

- `PrismaClient` pointed at a migrated **PostgreSQL test database**.
- `HttpLearnerDirectory` pointed at a **controlled HTTP stub server** or authorized sandbox.
- A real `ViewEnrollment` flow running through real adapters.
- Assertions on results, timeouts, error mapping, and closing the Prisma connection when the test ends.

Never point this test at production endpoints or force production bootstrap to run with fakes. You can create a **component-test composition** accepting test URLs/credentials from the test runner while still wiring the real adapters under the Dependency Rule.

## 17. Scope and Dependency Lifecycles Are Also Decided by the Composition Root

Not every dependency shares the same lifecycle. Choosing the right adapter with the wrong scope still causes bugs, especially under concurrent requests.

| Dependency | Usually appropriate scope | Reason |
| --- | --- | --- |
| `PrismaClient` or PostgreSQL `Pool` | Process / application instance | Reuses connections and avoids connection explosion |
| HTTP Gateway client with its own agent | Process or module scope | Reuses connections/TLS and manages timeouts |
| Stateless `ViewEnrollment` Use Case | Process scope or per request | Can be shared if genuinely stateless |
| Pure `EnrollmentAccessPolicy` | Process scope | Holds no per-request state |
| HTTP Presenter with `view`/`currentResult` field | Request scope | Avoids mixing data across two requests |
| Transaction client | Single transaction | Never shared between two requests |
| Verified actor, request ID, trace context | Request scope | Never store user data in a singleton |
| Fake adapter with `calls`/`records` | Single test | Prevents test cross-contamination |
| In-memory fake used in local demo | Per published demo scope | Fake data only; never assume multi-process persistence |

### 17.1. A Dangerous Bug: Singleton Holding the Current User

~~~ts
// WRONG: request A and B can overwrite each other's state.
class UnsafeViewEnrollment {
  private currentLearnerId = "";

  setActor(actor: VerifiedActor) {
    this.currentLearnerId = actor.learnerId;
  }
}
~~~

The stateless Use Case in the example receives `actor` inside **`execute(input)`**, never storing it in a field. Even if a DI framework makes it a singleton, two users can call the same instance safely without leaking state—provided all shared sub-dependencies are concurrent-safe too.

### 17.2. Request-Scoped Fakes Are Not Always Right

In unit tests, a fresh fake per test makes sense. In component tests, however, if a fake stands in for a **database shared across requests**, creating a new fake per request wipes state between commands. Match the scope to **the semantics of the system being simulated**. For concurrency or persistence tests, real adapters and a test database are often necessary.

### 17.3. Composition Root Manages Start/Stop

~~~ts
// Pseudocode host with multiple resources:
const db = await openDatabasePool();
const broker = await openBroker();

try {
  const ports = buildRealPorts({ db, broker });
  const application = composeViewEnrollment(ports);
  const server = await startHttpServer(application);

  // On stop: stop accepting requests before closing dependencies.
  await waitForShutdownSignal();
  await server.closeGracefully();
} finally {
  // Must execute cleanup for both broker and DB even if
  // one close() throws; use a suitable registry/aggregate cleanup.
  await closeAllInReverseOrder([broker, db]);
}
~~~

This is pseudocode illustrating **ownership and ordering**. Real implementations must handle partial startup, idempotent shutdown, worker draining, and deadlines. If `startHttpServer` fails, previously opened connections must still be closed.

### 17.4. Constructors Should Not Open All Connections Themselves

An adapter constructor that both opens sockets and registers timers makes it hard for the Composition Root to catch errors and clean up partial initialization. Design resources with explicit `open()`/`close()` or use async factories with explicit cleanup. Likewise, never call `connect()` inside every repository method and forget to release it.

## 18. Contract Tests Keep Fakes from Drifting Away from Real Adapters

Fakes make unit tests fast, yet you still must verify that fakes and real adapters agree on **the exact same contract**.

### 18.1. A Meaningful `EnrollmentReader` Contract

`EnrollmentReader` must guarantee:

1. Returns the `Enrollment` when ID, tenant, and learner match.
2. Returns `null` when the ID does not exist.
3. Returns `null` when the tenant differs.
4. Returns `null` when the learner differs, even if `enrollmentId` matches.
5. Never returns raw ORM rows or secrets.
6. When the backend is unavailable, throws a technical error rather than returning a fake `Enrollment`.

With the real adapter, contract tests **seed real records** and query via Prisma. With the fake, tests pass fixture data to the constructor. **Assertions are identical; setup and teardown differ.**

### 18.2. Writing a Reusable Assertion Suite

~~~ts
// tests/contracts/enrollment-reader-contract.ts
import { expect } from "vitest";
import type {
  EnrollmentReader,
} from "../../src/application/view-enrollment-ports";

export async function verifyEnrollmentReaderContract(
  reader: EnrollmentReader,
  id: string,
  learnerId: string,
  tenantId: string,
  missingId: string,
) {
  const actor = { learnerId, tenantId };

  const found = await reader.findVisibleTo({
    enrollmentId: id,
    actor,
  });
  expect(found).not.toBeNull();
  expect(found?.tenantId).toBe(tenantId);
  expect(found?.learnerId).toBe(learnerId);

  expect(await reader.findVisibleTo({
    enrollmentId: id,
    actor: { ...actor, tenantId: "another-tenant" },
  })).toBeNull();

  expect(await reader.findVisibleTo({
    enrollmentId: id,
    actor: { ...actor, learnerId: "another-learner" },
  })).toBeNull();

  expect(await reader.findVisibleTo({
    enrollmentId: missingId,
    actor,
  })).toBeNull();
}
~~~

When running against a UUID-backed database, **`missingId` must be a valid non-existent UUID** generated by the test fixture. An in-memory fake might accept any arbitrary string ID, whereas PostgreSQL UUID columns enforce format rules; tests must supply inputs valid under both adapters' contracts. Never infer compatibility between a fake and a real adapter purely from TypeScript structural typing.

### 18.3. An Often-Overlooked Difference: Errors and Timeouts

`LearnerDirectory` contract:

| Scenario | Fake should simulate | HTTP adapter must verify |
| --- | --- | --- |
| Valid `ACTIVE` | Returns `ACTIVE` | `200` + valid JSON → `ACTIVE` |
| Valid `SUSPENDED` | Returns `SUSPENDED` | `200` + valid JSON → `SUSPENDED` |
| Learner absent per contract | Returns `null` | Semantically matching `404` → `null` |
| Upstream timeout | Throws `DependencyUnavailable` | Timeout → `DependencyUnavailable` |
| HTTP `503` or unexpected JSON | Throws `DependencyUnavailable` | Proper error mapping and schema validation |
| Unauthorized tenant | Returns no out-of-scope data | Upstream verifies token and real tenant scoping |

**Never use fakes to claim TLS, DNS, networking, retries, or upstream authorization correctness.** Those belong to infrastructure integration and security tests.

## 19. Testing Inbound Adapter Wiring

The Use Case can be reused across multiple interfaces without knowing Express, CLI, or GraphQL.

~~~mermaid
flowchart LR
  WEB["Express Controller"] --> USE["ViewEnrollment"]
  CLI["CLI Adapter"] --> USE
  USE --> EPORT["EnrollmentReader Port"]
  USE --> LPORT["LearnerDirectory Port"]
  EREAL["Prisma Reader"] --> EPORT
  LREAL["HTTP Directory"] --> LPORT
  EFAKE["Fake Reader"] --> EPORT
  LFAKE["Fake Directory"] --> LPORT
~~~

A **component test** for the HTTP adapter can use real Express and the real Use Case while injecting fake Reader/Directory adapters:

~~~ts
// tests/http/view-enrollment-http.test.ts — illustrative
import express from "express";
import request from "supertest";
import { it, expect } from "vitest";
import { createTestComposition } from
  "../support/create-test-composition";

it("HTTP adapter forwards verified actor into the same Use Case", async () => {
  const { useCase } = createTestComposition({
    enrollments: [{
      enrollmentId: "enr-1",
      courseId: "course-1",
      tenantId: "school-1",
      learnerId: "learner-1",
      status: "CONFIRMED",
    }],
    learners: [{
      tenantId: "school-1",
      learnerId: "learner-1",
      standing: "ACTIVE",
    }],
  });

  const app = express();
  app.use((_req, res, next) => {
    // Test-only authentication stub; never use in production.
    res.locals.verifiedActor = {
      tenantId: "school-1",
      learnerId: "learner-1",
    };
    next();
  });

  app.get("/enrollments/:id", async (req, res, next) => {
    try {
      const output = await useCase.execute({
        actor: res.locals.verifiedActor,
        enrollmentId: req.params.id,
      });
      res.status(output.found ? 200 : 404).json(output);
    } catch (error) {
      next(error);
    }
  });

  const response = await request(app).get("/enrollments/enr-1");
  expect(response.status).toBe(200);
  expect(response.body).toEqual({
    found: true,
    enrollmentId: "enr-1",
    courseId: "course-1",
    status: "CONFIRMED",
  });
});
~~~

This test verifies **HTTP → Use Case → fake ports wiring**. It does not verify real token/session checks because it used a test-only authentication stub; real authentication middleware needs its own integration test. Never register test-only middleware in the production Composition Root.

## 20. Anti-Examples When Selecting Adapters

| Anti-example | Consequence | Fix |
| --- | --- | --- |
| Use Case reads `process.env` to pick Prisma/Fake | Violates Dependency Rule; tests diverge from production | Select in Composition Root |
| Repository interface placed inside Prisma package | Application imports outer layer | Move interface to Application |
| Production auto-falls back to Fake on DB error | Returns fake data looking real | Fail closed / unready |
| Every test mocks `PrismaClient` methods | Tests couple to ORM instead of business contract | Fake Application ports for unit tests |
| Using Fake instead of PostgreSQL to "prove transactions" | Never tests ACID, locks, or indexes | DB integration tests |
| Single stateful fake singleton shared across test suite | Test data contamination / flakiness | Fresh composition per test |
| `Container.resolve("db")` inside Domain | Service Locator hides dependencies | Constructor injection of ports |
| Production entrypoint imports test fixtures unchecked | Risk of broken builds/deploys | Separate entrypoints, runtime guards, and CI checks |
| Use Case constructor instantiates `PrismaClient` | Wrong dependency direction, hard cleanup | Composition Root owns client |
| Tests also fake out Domain Policy | Real policy goes untested | Keep Domain Policy, fake only I/O ports |
| Fake always returns `ACTIVE` | Hides rejection branches | Fake supports `ACTIVE`/`SUSPENDED`/`null`/errors |
| Fake skips tenant scoping checks | Masks out-of-scope read bugs | Fake and real obey the same contract |
| Adapter returns raw ORM row to Controller | Leaks internal data or ORM types | Map to DTOs / boundary data |
| Mixing request actor into a singleton | Races and cross-user data leaks | Request-scoped actor, stateless Use Case |

## 21. Adoption Process for a Framework-Coupled Project

Suppose a NestJS service or Express handler currently instantiates `PrismaClient` directly, calls `fetch` to Student Directory, and checks learner standing inline.

1. **Specify the Use Case:** goal, inputs, outputs, and business branches to verify.
2. **Extract the Domain Policy:** access/eligibility rules as pure models.
3. **Define outbound ports:** `EnrollmentReader` and `LearnerDirectory` in Application, including error and scoping contracts.
4. **Update the Use Case:** accept ports via constructor; drop Prisma, HTTP SDK, env, and fake imports.
5. **Write real adapters:** `PrismaReader`/`HttpDirectory` implementing ports with explicit data mapping.
6. **Write fakes/stubs in test-support:** controllable fixtures testing scoping, `null`, and errors.
7. **Set up Composition Roots:** live startup selects real adapters; test builder selects fakes; local fixtures use a guarded entrypoint.
8. **Validate configuration:** staging/production reject fixtures; credentials and endpoints are validated.
9. **Manage scopes and lifecycles:** process-scoped pools, request-scoped presenters, test-scoped fakes, startup cleanup, and graceful shutdown.
10. **Add layered tests:** domain/application unit tests, config selection, adapter integration, contracts, component/E2E, and architecture import rules.
11. **Test swapping adapters:** switch real → fake in tests without editing `ViewEnrollment` or Domain Policy.
12. **Monitor operationally:** log safe adapter modes, connection status, and error rates without exposing secrets.

A clean refactoring can begin with **one Use Case** first rather than changing the entire repository at once. The goal is reversing dependency direction, preserving behavior, and clarifying responsibilities.

## 22. Composition Root Review Checklist

- [ ] Use Case/Domain do not import Prisma, HTTP SDKs, test-support, `process.env`, or DI containers.
- [ ] Ports are defined on the consumer side with clear business contracts.
- [ ] Real adapters and fakes satisfy both signatures and port semantics.
- [ ] All required dependencies are injected; no silent fake fallbacks exist.
- [ ] Adapter selection lives in bootstrap/entrypoints, not environment branches scattered in Application.
- [ ] `APP_ENV`/`ADAPTER_MODE` hold valid values; staging/production reject fixtures.
- [ ] Production and staging use isolated databases, credentials, and endpoints.
- [ ] No test fixtures or test-only auth middleware leak into production.
- [ ] Development fixture mode is explicitly enabled with network/permission safeguards.
- [ ] Fresh fakes are created per test with no state leaking across parallel tests.
- [ ] Tests cover `null`, dependency errors, and tenant/learner scoping.
- [ ] Prisma/HTTP adapters have integration tests in suitable test environments.
- [ ] Fakes are never cited as proof of constraints, transactions, TLS, or networking.
- [ ] Pools/clients are owned by the Composition Root; transactions/presenters use accurate scopes.
- [ ] Startup errors clean up; shutdown stops accepting work before closing resources.
- [ ] Dependency graphs are checked via lint/architecture tests.
- [ ] Logs/metrics use only normalized adapter/mode names, never exposing secrets.

## 23. Practice Exercise

A platform currently has a `ViewEnrollmentService` class importing `PrismaClient`, calling `fetch()`, and reading `NODE_ENV` to substitute hardcoded array data when running tests. Existing tests only check the HTTP handler's JSON response and always use an `ACTIVE` learner.

**Tasks:**

1. Draw **before/after import-direction diagrams** showing adapter selection moved to the Composition Root; explain the difference between Dependency Injection and Dependency Inversion.
2. Extract `EnrollmentReader` and `LearnerDirectory` into Application-side interfaces; define contracts for wrong tenant, not found, and upstream error cases.
3. Move the `ACTIVE`/`SUSPENDED` learner rule into a Domain Policy; the Use Case uses only ports.
4. Build `PrismaEnrollmentReader` and `HttpLearnerDirectory` with data mapping, tenant scoping, timeouts, and runtime validation.
5. Build `FakeEnrollmentReader`/`FakeLearnerDirectory` capable of supplying fixtures, throwing errors, and recording calls.
6. Write `createTestComposition` using the **real Use Case/Policy**; test `ACTIVE`, `SUSPENDED`, `null`, wrong-tenant, and dependency-unavailable paths.
7. Design `RuntimeConfig` for `development`/`test`/`staging`/`production`; write tests confirming `production`/`staging` cannot run fixtures.
8. Create a separate `dev-fixtures` entrypoint and explain how to prevent accidentally building/deploying it to production.
9. Add a component test using real Express with injected fakes; point out what this test does **not** prove about authentication.
10. Design shared contract tests for the same port with both fake and Prisma adapters; specify which parts require real test PostgreSQL.
11. Analyze scopes for `PrismaClient`, stateless Use Case, stateful HTTP Presenter, `VerifiedActor`, and fake adapters.
12. Walk through migrating Prisma to another SQL driver or Student Directory to gRPC: list which files/classes change and which do not.
13. Propose how to stop the server and close the database in the right order if `SIGTERM` arrives while requests are in flight.

### 23.1. Self-Checking Results

A solid solution must demonstrate:

- **Application/Domain stay unchanged** when swapping real adapters for fakes.
- **The same real policy** evaluates `ACTIVE`/`SUSPENDED` across every environment.
- Production cannot silently serve fixtures when a dependency fails.
- Fakes make tests fast, while **real adapter integration tests** remain essential.
- Per-request/per-test stateful dependencies are never shared at the wrong scope.
- Changing an ORM or external protocol stays localized to adapters and the Composition Root.

## 24. Summary

**Selecting adapters per environment is the Composition Root's responsibility.** Domain and Application know only the contracts the business requires; real adapters, fakes, stubs, or sandbox implementations sit in the outer layer. The Composition Root reads configuration, selects implementations, wires the dependency graph, and manages scopes and resource lifecycles.

In testing, **fakes stand in for I/O, never for business policies**. A dedicated Test Composition makes unit tests fast, deterministic, and easy to drive into edge cases; integration/contract tests verify that real implementations honor those same contracts. Only with both test layers and configuration safeguards in place does a system become both **easy to evolve under the Dependency Rule** and protected against serving fake data, leaking resources, or misunderstanding infrastructure correctness.
