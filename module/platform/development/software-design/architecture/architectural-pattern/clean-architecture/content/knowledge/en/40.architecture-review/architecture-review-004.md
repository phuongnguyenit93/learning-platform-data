# Checking Whether Boundaries, DTOs, and Adapters Hide Implementation Details

## 1. Objective of a Boundary Review

In Clean Architecture, a boundary is a contract between two regions with different responsibilities. Domain and Application describe policies, use cases, and the data needed to execute them. Adapters translate those contracts to HTTP, databases, message brokers, or external providers.

A good boundary prevents inner rings from needing to know which technology implements them. If replacing Express with another HTTP framework forces a Use Case to change its Request/Response types, or swapping an ORM forces the Application layer to change its query types, implementation details have leaked across the boundary.

A review should not merely ask "do interfaces/DTOs exist?" It must verify:

- Does the contract express the consumer's needs in stable language?
- Do DTOs have the right owner and contain only the data that needs to cross the boundary?
- Does the adapter genuinely translate protocols, schemas, and errors, or does it merely forward raw vendor objects?
- Do dependencies point inward according to the Dependency Rule?
- When replacing a framework or schema, is the scope of required code changes confined to adapters and the composition root?

### Learning Outcomes

After this lesson, learners can:

1. Review dependency direction and ownership at each boundary.
2. Distinguish Application input/output models from API DTOs and persistence rows.
3. Detect framework/vendor types leaking into Domain or Application.
4. Evaluate whether an adapter hides external schemas, protocols, and errors.
5. Use unit, contract, integration, and architecture tests to verify boundaries.
6. Provide review feedback with concrete evidence and remediation steps.

## 2. Criteria to Check

| Criterion | Signs of Compliance | Signs of Leakage |
| --- | --- | --- |
| Dependency direction | Domain/Application do not import adapters/frameworks | Use Case imports ORM, HTTP, or SDK |
| Contract ownership | Input/output ports belong to Application; Domain types belong to Domain | Contract placed in adapter package and imported inward |
| DTO purpose | DTOs accurately represent data crossing one boundary | A single `CommonDto` shared across database, Domain, and public API |
| Adapter mapping | Translates field names, enums, dates, errors, and protocols | Returns raw ORM rows or provider responses to the Use Case |
| Security | Exposes only allowed fields | Serializes entire entities or provider objects |
| Change isolation | Changing frameworks mostly edits adapters/wiring | Changing frameworks forces edits to business policies |
| Testability | Use Cases are testable with fake ports | Unit tests must spin up Express/Prisma/Axios |

Do not judge boundary quality by the number of interfaces or DTOs. A small interface containing `AxiosResponse` still leaks the framework; a separate DTO that only renames fields while sharing the same owner and lifecycle may be unnecessary abstraction.

## 3. Tracing a Value Across Boundaries

Consider a learner viewing an enrollment record. Data flows from the database to Domain/Application, then through a presenter into an API response:

~~~mermaid
flowchart LR
  DB["Database row"]
  PA["Persistence adapter"]
  D["Domain / Application"]
  P["HTTP presenter"]
  API["API response DTO"]
  CLIENT["Client"]
  DB --> PA
  PA -->|"map row"| D
  D --> P
  P -->|"allowlist + format"| API
  API --> CLIENT
~~~

Each step has its own owner:

| Data Type | Owner | May Contain |
| --- | --- | --- |
| Persistence row | Persistence adapter | Column names, ORM scalars, schema-level nullability |
| Domain Entity/value object | Domain | Identity, invariants, and business behavior |
| Application input/output | Application | Data the use case needs to accept/return |
| API request/response DTO | Inbound HTTP adapter or contract module | Public fields and formats, API versioning |
| Provider request/response | Integration adapter | SDK types, vendor error codes, and schemas |

Not every flow requires all five model types. Create separate models only when semantics, ownership, security, or rate of change differ. However, whenever data crosses a boundary, it must be clear who owns it and who is responsible for translating it.

## 4. Checking Inbound Boundaries: HTTP Requests Must Not Enter Use Cases

A leaky design often passes the raw request object directly into Application:

~~~ts
// Avoid: Application knows about Express.
import type { Request, Response } from "express";

export class GetEnrollment {
  async execute(req: Request, res: Response) {
    const id = req.params.id;
    // ...
  }
}
~~~

The Use Case should receive only the data needed for the business operation:

~~~ts
// src/application/get-enrollment.ts
export type GetEnrollmentInput = Readonly<{
  enrollmentId: string;
  learnerId: string;
  tenantId: string;
}>;

export type EnrollmentSummary = Readonly<{
  id: string;
  courseTitle: string;
  status: "PENDING" | "CONFIRMED";
  createdAt: Date;
}>;

export type GetEnrollmentResult =
  | { kind: "FOUND"; enrollment: EnrollmentSummary }
  | { kind: "NOT_FOUND" };

export interface EnrollmentReader {
  findVisibleToLearner(input: GetEnrollmentInput):
    Promise<EnrollmentSummary | null>;
}

export class GetEnrollment {
  constructor(private readonly reader: EnrollmentReader) {}

  async execute(input: GetEnrollmentInput): Promise<GetEnrollmentResult> {
    const enrollment = await this.reader.findVisibleToLearner(input);
    return enrollment
      ? { kind: "FOUND", enrollment }
      : { kind: "NOT_FOUND" };
  }
}
~~~

The controller acts as an adapter, converting the request into input:

~~~ts
// src/adapters/http/get-enrollment-controller.ts
import type { Request, Response } from "express";
import type { GetEnrollment } from
  "../../application/get-enrollment";
import { presentGetEnrollment } from "./get-enrollment-presenter";

export function makeGetEnrollmentController(useCase: GetEnrollment) {
  type AuthLocals = {
    auth: { learnerId: string; tenantId: string };
  };
  return async (
    req: Request<{ id: string }>,
    res: Response<unknown, AuthLocals>,
  ) => {
    const result = await useCase.execute({
      enrollmentId: req.params.id,
      learnerId: res.locals.auth.learnerId,
      tenantId: res.locals.auth.tenantId,
    });
    const response = presentGetEnrollment(result);
    return res.status(response.statusCode).json(response.body);
  };
}
~~~

`Request`, `Response`, route parameters, and authentication middleware appear only in the adapter. The Application layer receives extracted, typed, meaningful values. TypeScript types do not replace runtime validation: the adapter must validate route/body parameters and read the auth context only after authentication middleware succeeds. Authorization still needs to be enforced in the use case/query per policy; having the controller read `learnerId` from the session does not by itself prove the record belongs to that learner.

## 5. Checking Outbound Boundaries: API DTOs Are Not Application Outputs

Application output describes the use case outcome. The presenter decides how to expose that outcome as an HTTP contract:

~~~ts
// src/adapters/http/get-enrollment-presenter.ts
import type {
  GetEnrollmentResult,
} from "../../application/get-enrollment";

export type EnrollmentResponseDto = Readonly<{
  id: string;
  courseTitle: string;
  status: "pending" | "confirmed";
  createdAt: string;
}>;

export function presentGetEnrollment(result: GetEnrollmentResult) {
  if (result.kind === "NOT_FOUND") {
    return {
      statusCode: 404,
      body: { code: "ENROLLMENT_NOT_FOUND" },
    };
  }

  const body: EnrollmentResponseDto = {
    id: result.enrollment.id,
    courseTitle: result.enrollment.courseTitle,
    status: result.enrollment.status === "CONFIRMED"
      ? "confirmed"
      : "pending",
    createdAt: result.enrollment.createdAt.toISOString(),
  };

  return { statusCode: 200, body };
}
~~~

The presenter uses an explicit field allowlist instead of serializing the raw Entity. That way, internal fields like `learnerId`, `paymentProviderReference`, audit metadata, or private data are not automatically exposed to the API when the Domain expands.

The API DTO is also where dates, field names, and enums are formatted for the public contract. If API v2 renames `status` to `state`, the v2 presenter can change without forcing Application to change its output model.

Do not create a single shared DTO for every boundary. `EnrollmentRow` reflects the persistence schema; `EnrollmentSummary` reflects the use case output; `EnrollmentResponseDto` reflects the public API. They may look similar today, but they have different reasons to change.

## 6. Checking Outbound Ports: Adapters Hide Vendor SDKs and Errors

Ports should express the capability Application needs, rather than copying a provider's API:

~~~ts
// src/application/payment-gateway.ts
export type CapturePaymentResult =
  | { kind: "CAPTURED"; reference: string }
  | { kind: "DECLINED"; reasonCode: string }
  | { kind: "UNKNOWN_OUTCOME" };

export type CapturePaymentInput = Readonly<{
  paymentId: string;
  amountMinor: number;
  currency: string;
  idempotencyKey: string;
}>;

export interface PaymentGateway {
  capture(input: CapturePaymentInput): Promise<CapturePaymentResult>;
}
~~~

The adapter knows the SDK and translates vendor outcomes to the contract:

~~~ts
// src/adapters/payment/provider-payment-adapter.ts
import type { PaymentGateway } from
  "../../application/payment-gateway";
import type {
  CapturePaymentInput,
  CapturePaymentResult,
} from "../../application/payment-gateway";

type ProviderCaptureResponse = {
  state: "approved" | "declined";
  transaction_id: string;
};

interface ProviderSdk {
  capture(input: {
    reference: string;
    amount: number;
    currency: string;
    idempotencyKey: string;
  }): Promise<ProviderCaptureResponse>;
}

interface ProviderErrorClassifier {
  isTimeoutOrConnectionLost(error: unknown): boolean;
  toUnavailableError(error: unknown): Error;
}

export class ProviderPaymentAdapter implements PaymentGateway {
  constructor(
    private readonly sdk: ProviderSdk,
    private readonly errors: ProviderErrorClassifier,
  ) {}

  async capture(input: CapturePaymentInput): Promise<CapturePaymentResult> {
    try {
      const response = await this.sdk.capture({
        reference: input.paymentId,
        amount: input.amountMinor,
        currency: input.currency,
        idempotencyKey: input.idempotencyKey,
      });

      if (response.state === "approved") {
        return {
          kind: "CAPTURED",
          reference: response.transaction_id,
        };
      }
      return {
        kind: "DECLINED",
        reasonCode: "PAYMENT_DECLINED",
      };
    } catch (error) {
      if (this.errors.isTimeoutOrConnectionLost(error)) {
        return { kind: "UNKNOWN_OUTCOME" };
      }
      throw this.errors.toUnavailableError(error);
    }
  }
}
~~~

`ProviderSdk`, the response shape, and the exception classifier belong to the adapter; the names in the example illustrate a specific SDK. Never map timeouts to `DECLINED`: the provider may have already processed the transaction before the connection dropped. `UNKNOWN_OUTCOME` lets the Application/workflow reconcile using the idempotency key.

A good adapter does more than wrap methods. It translates semantics, data types, errors, retryability, and indeterminate outcomes into a contract Application can handle consistently.

## 7. Checking Persistence Adapters and Query Leakage

Persistence ports should not force Application to know Prisma filters, SQL strings, or relation names:

~~~ts
// Avoid: ORM query types leak into Application.
import type { Prisma } from "@prisma/client";

export interface EnrollmentRepository {
  findMany(where: Prisma.EnrollmentWhereInput): Promise<unknown[]>;
}
~~~

A contract framed around consumer needs is much clearer:

~~~ts
import type { PrismaClient } from "@prisma/client";
import type {
  EnrollmentReader,
  EnrollmentSummary,
  GetEnrollmentInput,
} from "../../application/get-enrollment";

function mapStatus(value: string): "PENDING" | "CONFIRMED" {
  if (value === "pending") return "PENDING";
  if (value === "confirmed") return "CONFIRMED";
  throw new Error("Unsupported enrollment status");
}

export class PrismaEnrollmentReader implements EnrollmentReader {
  constructor(private readonly db: PrismaClient) {}

  async findVisibleToLearner(
    input: GetEnrollmentInput,
  ): Promise<EnrollmentSummary | null> {
    const row = await this.db.enrollment.findFirst({
      where: {
        id: input.enrollmentId,
        learnerId: input.learnerId,
        tenantId: input.tenantId,
      },
      include: { course: { select: { title: true } } },
    });
    if (!row) return null;
    return {
      id: row.id,
      courseTitle: row.course.title,
      status: mapStatus(row.status),
      createdAt: row.createdAt,
    };
  }
}
~~~

The Prisma adapter translates the input into a query and maps the row to an Application read model. When switching ORMs, the contract and Use Case do not need to know the new query syntax. Reviews must verify that the adapter preserves tenant/learner scoping; hiding technology must never weaken access control.

## 8. Signs of a Leaky Boundary

| Sign in Code Review | Risk | Remediation |
| --- | --- | --- |
| `Request`, `Response`, `HttpException` in Application | Use Case depends on HTTP framework | Switch to input/result types; map status codes in controller |
| `Prisma WhereInput`, ORM models in ports | Query/schema drives Application | Define ports by capability; map rows in persistence adapter |
| `AxiosResponse`, SDK exceptions in Use Case | Vendor protocol leaks into policy | Have adapter map to internal results/errors |
| Domain Entity serialized directly | Exposes internal fields and couples API to Domain | Have presenter construct response DTO via allowlist |
| One DTO shared across ORM, Domain, and API | Changes in one layer ripple across others | Split by ownership when semantics/lifecycles differ |
| Adapter merely forwards calls | Protocols, errors, and vendor semantics leak out | Map requests, responses, errors, and unknown outcomes |
| Unchecked `any`, `unknown` at boundary | External data can break invariants | Parse/validate before passing inward |
| Vendor enums/strings flowing across multiple layers | Switching providers has wide blast radius | Map to enums/values owned by Application/Domain |

Not every `unknown` is bad: at boundaries receiving untrusted data, `unknown` is safer than `any` provided it is parsed before use. The problem is letting unverified data travel deep into the Domain.

## 9. Testing Presenters and DTO Allowlists

Presenter tests prove that responses contain only the public contract:

~~~ts
import { it, expect } from "vitest";
import { presentGetEnrollment } from
  "../src/adapters/http/get-enrollment-presenter";

it("exposes only fields belonging to the Enrollment response", () => {
  const response = presentGetEnrollment({
    kind: "FOUND",
    enrollment: {
      id: "enr-42",
      courseTitle: "Clean Architecture",
      status: "CONFIRMED",
      createdAt: new Date("2026-12-10T08:00:00.000Z"),
    },
  });

  expect(response.statusCode).toBe(200);
  expect(response.body).toEqual({
    id: "enr-42",
    courseTitle: "Clean Architecture",
    status: "confirmed",
    createdAt: "2026-12-10T08:00:00.000Z",
  });
  expect(response.body).not.toHaveProperty("learnerId");
  expect(response.body).not.toHaveProperty("paymentProviderReference");
});
~~~

This test catches unintended changes to the public response. If responses are auto-serialized directly from Entities, adding a field to an Entity could cause the API to leak data without any visible change in the presenter.

## 10. Testing Use Cases with Fake Ports

Use Cases do not need an HTTP server or real SDK to test policies and orchestration:

~~~ts
import { it, expect, vi } from "vitest";
import { GetEnrollment } from
  "../src/application/get-enrollment";
import type { EnrollmentReader } from
  "../src/application/get-enrollment";

it("calls reader with input contract and returns Application result", async () => {
  const reader: EnrollmentReader = {
    findVisibleToLearner: vi.fn().mockResolvedValue({
      id: "enr-42",
      courseTitle: "Clean Architecture",
      status: "CONFIRMED",
      createdAt: new Date("2026-12-10T08:00:00.000Z"),
    }),
  };
  const useCase = new GetEnrollment(reader);

  const input = {
    enrollmentId: "enr-42",
    learnerId: "learner-7",
    tenantId: "school-1",
  };
  const result = await useCase.execute(input);

  expect(reader.findVisibleToLearner).toHaveBeenCalledWith(input);
  expect(result).toMatchObject({
    kind: "FOUND",
    enrollment: {
      id: "enr-42",
      status: "CONFIRMED",
    },
  });
});
~~~

The test uses only a fake `EnrollmentReader`. It does not need to construct an HTTP request, Prisma client, or database; adapters are verified separately via contract and integration tests.

## 11. Contract Testing Adapters

Adapter tests need to verify both sides:

- Internal input is translated to the vendor request with the right fields, amount, currency, and idempotency key.
- Vendor responses and errors are translated to `CAPTURED`, `DECLINED`, or `UNKNOWN_OUTCOME` with the right semantics.

~~~ts
import { it, expect, vi } from "vitest";
import { ProviderPaymentAdapter } from
  "../src/adapters/payment/provider-payment-adapter";

it("maps provider approval to internal result", async () => {
  const sdk = {
    capture: vi.fn().mockResolvedValue({
      state: "approved" as const,
      transaction_id: "provider-tx-8",
    }),
  };
  const adapter = new ProviderPaymentAdapter(sdk, {
    isTimeoutOrConnectionLost: () => false,
    toUnavailableError: () => new Error("Payment provider unavailable"),
  });

  await expect(adapter.capture({
    paymentId: "payment-9",
    amountMinor: 250000,
    currency: "VND",
    idempotencyKey: "enrollment-enr-42",
  })).resolves.toEqual({
    kind: "CAPTURED",
    reference: "provider-tx-8",
  });

  expect(sdk.capture).toHaveBeenCalledWith({
    reference: "payment-9",
    amount: 250000,
    currency: "VND",
    idempotencyKey: "enrollment-enr-42",
  });
});

it("does not treat timeout as decline", async () => {
  const adapter = new ProviderPaymentAdapter(
    {
      capture: vi.fn().mockRejectedValue(new Error("socket timeout")),
    },
    {
      isTimeoutOrConnectionLost: () => true,
      toUnavailableError: () => new Error("Payment provider unavailable"),
    },
  );

  await expect(adapter.capture({
    paymentId: "payment-9",
    amountMinor: 250000,
    currency: "VND",
    idempotencyKey: "enrollment-enr-42",
  })).resolves.toEqual({ kind: "UNKNOWN_OUTCOME" });
});
~~~

Add tests for decline and timeout cases. Timeout tests must verify that the adapter returns `UNKNOWN_OUTCOME`, not `DECLINED`. If there are multiple provider implementations, share a common contract suite to ensure every adapter obeys the same semantics.

## 12. Architecture Tests Preventing Framework Leakage

Manual reviews should be backed by automated rules. For instance, `dependency-cruiser` can block Domain/Application from importing adapters and specific framework packages:

~~~js
module.exports = {
  forbidden: [
    {
      name: "domain-no-framework-or-adapter",
      severity: "error",
      from: { path: "^src/domain(?:/|$)" },
      to: {
        path: "^src/(?:application|adapters|infrastructure|presentation)(?:/|$)|^node_modules/(?:express|@prisma/client|axios)(?:/|$)",
      },
    },
    {
      name: "application-no-framework-or-adapter",
      severity: "error",
      from: { path: "^src/application(?:/|$)" },
      to: {
        path: "^src/(?:adapters|infrastructure|presentation)(?:/|$)|^node_modules/(?:express|@prisma/client|axios)(?:/|$)",
      },
    },
  ],
};
~~~

Paths and resolvers must match your repository structure, especially when using TypeScript path aliases. Run the rules against the actual source root and test an intentional violating import to prove the rules fail as expected. Architecture tests detect invalid dependencies; they do not automatically judge whether DTOs have the right semantics or whether adapters map fields completely.

Add the command to CI:

~~~json
{
  "scripts": {
    "architecture:check": "depcruise --config .dependency-cruiser.cjs src"
  }
}
~~~

Make the job a required check if the team wants to block pull requests that violate the Dependency Rule.

## 13. Process for Reviewing a Boundary

When reviewing a new flow or refactoring pull request, trace the data end-to-end:

1. **Identify the consumer:** which layer needs the capability and why?
2. **Inspect the contract:** do the names, types, and semantics belong to the consumer's language?
3. **Inspect ownership:** are DTOs/ports defined in the layer that has authority to change them?
4. **Inspect dependency direction:** do imports point inward?
5. **Inspect mapping:** does the adapter translate data and errors or forward vendor objects?
6. **Inspect sensitive data:** do only necessary fields cross the boundary?
7. **Inspect failure semantics:** are timeout, unavailable, invalid input, and not-found distinguished?
8. **Inspect tests:** are there unit tests for the consumer and contract/integration tests for the adapter?
9. **Run a technology-swap thought experiment:** if the ORM/framework/provider were replaced, which files would need to change?

Good review feedback points to concrete evidence, for example: "`GetEnrollmentInput` is currently accepting `Express.Request`; extract the three required fields into an Application input type in the controller." Avoid generic comments like "needs more clean architecture."

## 14. Common Mistakes

- **Assuming an interface means an abstraction exists:** an interface can still expose the entire vendor API.
- **One DTO for every layer:** database changes can break both the API and the Domain.
- **Returning Entities directly over HTTP:** the public contract accidentally depends on internal models.
- **Adapters that only forward calls:** protocols, errors, and vendor semantics still leak outward.
- **Placing mappers in the Domain:** forces the Domain to know schemas or frameworks.
- **Using `any` to bypass mapping:** loses data validation at the boundary.
- **Testing only Use Cases with unit tests:** fails to catch adapters mapping fields or errors incorrectly.
- **Relying solely on architecture tests:** dependency direction may be valid while DTO semantics remain flawed.
- **Failing to test timeouts/unknown outcomes:** workflows might treat indeterminate transactions as definitive failures.

## 15. Review Checklist

- [ ] Domain/Application do not import HTTP, ORM, SDKs, or adapters.
- [ ] Ports are designed around the consumer's capabilities.
- [ ] Application inputs/outputs contain no framework/vendor types.
- [ ] API DTOs and persistence rows have clear owners and are not arbitrarily shared.
- [ ] Presenters/mappers use allowlists and format public contracts.
- [ ] Adapters translate requests, responses, errors, and unknown outcomes.
- [ ] External data is parsed/validated before entering inner rings.
- [ ] Tenant/actor scoping is preserved during mapping.
- [ ] Use Case unit tests exist with fake ports.
- [ ] Adapter contract/integration tests cover mapping and failure semantics.
- [ ] Architecture rules run in CI.
- [ ] The scope of changes required if replacing frameworks/schemas/providers has been evaluated.

## 16. Practice Exercise

An API for viewing an Enrollment currently passes `Express.Request` into the Use Case, the repository port accepts `Prisma.EnrollmentWhereInput`, the controller directly serializes the ORM entity, and the payment adapter returns the raw SDK response.

**Requirements:**

1. List every framework/vendor type currently crossing a boundary.
2. Design `GetEnrollmentInput` and `EnrollmentSummary` for Application.
3. Create `EnrollmentResponseDto` and a presenter using an allowlist.
4. Replace the query port with a `findVisibleToLearner` capability.
5. Design `PaymentGateway` with `CAPTURED`, `DECLINED`, and `UNKNOWN_OUTCOME` results.
6. Move Prisma/SDK mapping into adapters.
7. Write presenter tests, Use Case tests with fakes, and provider adapter contract tests.
8. Add architecture rules prohibiting framework imports in Domain/Application.
9. List which files would need to change if Express, Prisma, or the payment provider were replaced.

**Self-assessment hints:** inner rings know only business-meaningful contracts; adapters know technologies; the API exposes only allowed fields; timeouts are not mistaken for declines. Tests must prove both dependency direction and data semantics.

## 17. Summary

Boundaries, DTOs, and adapters hide implementation details when every contract has a clear owner, expresses the consumer's needs, and keeps framework types and protocols out of the inner rings. DTOs should serve a specific boundary; adapters must genuinely translate schemas, errors, and semantics; presenters must control what data is exposed.

Effective reviews combine tracing data flow, checking dependency direction, and verifying with unit, contract, integration, and architecture tests. The final test is practical: if you replace the HTTP framework, database, or provider, do business policies and Application contracts stay intact? If so, the boundaries are successfully protecting the system from change.
