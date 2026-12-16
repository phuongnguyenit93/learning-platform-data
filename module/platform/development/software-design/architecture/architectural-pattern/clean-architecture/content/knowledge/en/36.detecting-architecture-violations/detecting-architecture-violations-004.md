# Overly Generic Ports or Interfaces That Mirror a Framework's Exact API

## 1. Why Is This an Architectural Violation?

In Clean Architecture, a port is a contract that an inner ring requires in order to fulfill a capability. Adapters in the outer ring implement that contract using a specific database, HTTP client, message broker, or framework. The Dependency Rule requires Application and Domain to own their own language; they should not have to understand the API of the technology being used.

Two design patterns commonly erode this boundary:

- **Overly generic ports:** a huge interface providing CRUD, querying, sorting, paging, transactions, and numerous operations that a Use Case does not need.
- **Framework-mirroring interfaces:** an interface that merely renames or wraps the API of Axios, Prisma, Express, an ORM, or a message broker while keeping the library's exact data types and semantics.

When that happens, the interface gives the illusion of an abstraction, yet Application still depends on how the framework works. Changing the ORM or HTTP client still forces edits to Use Cases, tests, and multiple modules. A proper port expresses what Application needs to accomplish in the language of a business capability.

### Learning Outcomes

After this lesson, learners will be able to:

1. Recognize overly broad ports and framework-shaped interfaces.
2. Distinguish useful abstractions from wrappers that merely rename an API.
3. Design small, meaningful ports tailored to a Use Case's needs.
4. Place mappers and vendor-specific error translation in adapters.
5. Know when a generic abstraction is genuinely appropriate.
6. Test Use Cases through fake ports and verify boundaries with architecture tests.

## 2. Signs of an Overly Generic Port

Example of a single interface shared across every entity:

~~~ts
// Do not pull persistence query languages into Application.
export interface UniversalRepository<T, TId, TFilter, TSort> {
  findById(id: TId): Promise<T | null>;
  findMany(input: {
    filter?: TFilter;
    sort?: TSort;
    offset?: number;
    limit?: number;
    include?: string[];
  }): Promise<T[]>;
  create(value: T): Promise<T>;
  update(id: TId, value: Partial<T>): Promise<T>;
  delete(id: TId): Promise<void>;
  count(filter?: TFilter): Promise<number>;
  transaction<R>(work: () => Promise<R>): Promise<R>;
}
~~~

This interface can force a Use Case to know ORM filter/sort types, relation includes, pagination mechanics, and transaction semantics. A Use Case that only needs to find an `Enrollment` belonging to a learner and save its cancellation state ends up receiving arbitrary query, delete, and full-field update permissions.

Warning signs:

- Many generic type parameters solely to pass framework queries/options through.
- The interface has many methods unrelated to the same capability.
- Consumers must pass relation name strings, operators, or ORM query objects.
- Most Use Cases only use one or two methods while depending on the entire huge interface.
- Fakes in unit tests have to implement a host of unrelated methods.
- Switching databases forces changes to Application contracts even though the business rules did not change.

A generic repository is not wrong in every situation. The issue arises when the abstraction reflects how storage works rather than what the consumer needs, or when one giant interface becomes the gateway to all data.

## 3. Signs of an Interface Mirroring a Framework API

Example HTTP client interface:

~~~ts
import type {
  AxiosRequestConfig,
  AxiosResponse,
} from "axios";

// The interface simply repeats Axios's structure and types.
export interface HttpClient {
  get<T>(url: string, config?: AxiosRequestConfig): Promise<AxiosResponse<T>>;
  post<T>(
    url: string,
    body?: unknown,
    config?: AxiosRequestConfig,
  ): Promise<AxiosResponse<T>>;
}
~~~

If a Use Case has to know URLs, `AxiosRequestConfig`, `AxiosResponse`, status codes, and headers, this interface creates no meaningful boundary. It merely hides the library name behind another interface.

Similar examples include:

- `DatabaseClient.query(sql, params)` renamed to `DatabasePort.query(...)` while still exposing SQL and parameter binding.
- `SqsClient.sendMessage(...)` wrapped as `MessagePort.sendMessage(...)` while still exposing queue URLs, AWS requests, and responses.
- `ExpressResponse` replaced with `IResponse` having `status`, `json`, `send`, and `setHeader` identical to Express.

Not every interface with a `get` or `send` method is wrong. Check whether the consumer must understand framework semantics and whether the abstraction protects a stable capability.

## 4. Designing Ports Around Use Case Capabilities

Instead of creating a universal repository, start from the question: what does this Use Case need to do to complete its job?

For example, the cancel-enrollment Use Case needs to:

1. Load an `Enrollment` that the current learner has permission to cancel.
2. Persist the status change after Domain confirms the action is valid.

The port can be defined in Application:

~~~ts
// src/application/cancel-enrollment-port.ts
import type { Enrollment } from "../domain/enrollment";

export interface EnrollmentCancellationPort {
  findForCancellation(input: {
    enrollmentId: string;
    learnerId: string;
    tenantId: string;
  }): Promise<Enrollment | null>;

  saveCancellation(enrollment: Enrollment): Promise<void>;
}
~~~

This port expresses a concrete capability: find the exact enrollment within the actor/tenant scope and save the cancellation change. It does not let the Use Case pick tables, relations, SQL, query operators, or ORM options.

The Use Case depends solely on the contract:

~~~ts
// src/application/cancel-enrollment.ts
import type { EnrollmentCancellationPort } from
  "./cancel-enrollment-port";

export type CancelEnrollmentResult =
  | { kind: "CANCELLED"; enrollmentId: string }
  | { kind: "NOT_FOUND" }
  | { kind: "NOT_CANCELLABLE"; reason: string };

export class CancelEnrollment {
  constructor(
    private readonly enrollments: EnrollmentCancellationPort,
  ) {}

  async execute(input: {
    enrollmentId: string;
    learnerId: string;
    tenantId: string;
  }): Promise<CancelEnrollmentResult> {
    const enrollment = await this.enrollments.findForCancellation(input);
    if (!enrollment) return { kind: "NOT_FOUND" };

    const cancellation = enrollment.cancel();
    if (!cancellation.ok) {
      return {
        kind: "NOT_CANCELLABLE",
        reason: cancellation.reason,
      };
    }

    await this.enrollments.saveCancellation(enrollment);
    return { kind: "CANCELLED", enrollmentId: enrollment.id };
  }
}
~~~

`Enrollment.cancel()` here is Domain behavior, responsible for protecting invariants such as not cancelling an already completed enrollment. The port does not decide cancellation policy; it only supplies data and persists the outcome.

If an operation needs to save `Enrollment` and an outbox event atomically, the contract should express the corresponding commit capability or use a Unit of Work owned by Application. Do not add `beginTransaction`, `commit`, and `rollback` mirroring an ORM's API just to make the interface look generic.

## 5. Adapters Translate Business Contracts to Frameworks

The adapter is allowed to know about Prisma, SQL, or an ORM. It is responsible for translating concrete queries into Application's contract and mapping persistence rows back to Domain.

~~~ts
// src/adapters/persistence/prisma-enrollment-cancellation.ts
import type { PrismaClient } from "@prisma/client";
import type { EnrollmentCancellationPort } from
  "../../application/cancel-enrollment-port";
import type { Enrollment } from "../../domain/enrollment";
import { toDomain } from "./enrollment-mapper";

export class PrismaEnrollmentCancellation
  implements EnrollmentCancellationPort {
  constructor(private readonly db: PrismaClient) {}

  async findForCancellation(input: {
    enrollmentId: string;
    learnerId: string;
    tenantId: string;
  }): Promise<Enrollment | null> {
    const row = await this.db.enrollment.findFirst({
      where: {
        id: input.enrollmentId,
        learnerId: input.learnerId,
        tenantId: input.tenantId,
      },
    });
    return row ? toDomain(row) : null;
  }

  async saveCancellation(enrollment: Enrollment): Promise<void> {
    await this.db.enrollment.update({
      where: { id: enrollment.id },
      data: { status: enrollment.status.toLowerCase() },
    });
  }
}
~~~

This is an illustrative example; the Prisma schema and mapper must match the real project. In a system with concurrent updates, the adapter needs to use conditional updates/versions or transactions to ensure state is not overwritten. The port does not need to expose Prisma's transaction API; it needs to guarantee the persistence semantics required by Application.

When switching from Prisma to raw SQL or a document store, only the adapter and mapper change if the business contract remains suitable. If the contract is forced to change along with the database query language, the abstraction is not independent enough.

## 6. Replacing Framework-Mirroring Interfaces with Meaningful Contracts

Suppose a Use Case needs to capture payment. It does not need HTTP POST, URLs, headers, or a payment provider's response object. It needs a capability:

~~~ts
// src/application/payment-gateway.ts
export type CapturePaymentResult =
  | { kind: "CAPTURED"; providerReference: string }
  | { kind: "DECLINED"; reasonCode: string }
  | { kind: "PENDING_RECONCILIATION"; providerReference?: string };

export interface PaymentGateway {
  capture(input: {
    paymentId: string;
    amountMinor: number;
    currency: string;
    idempotencyKey: string;
  }): Promise<CapturePaymentResult>;
}
~~~

The adapter calls the provider SDK and translates the result into the contract:

~~~ts
// src/adapters/payment/provider-payment-gateway.ts
import type { PaymentGateway } from
  "../../application/payment-gateway";
import type { CapturePaymentResult } from
  "../../application/payment-gateway";
import { providerSdk } from "./provider-sdk";

export class ProviderPaymentGateway implements PaymentGateway {
  async capture(input: {
    paymentId: string;
    amountMinor: number;
    currency: string;
    idempotencyKey: string;
  }): Promise<CapturePaymentResult> {
    try {
      const response = await providerSdk.capture({
        reference: input.paymentId,
        amount: input.amountMinor,
        currency: input.currency,
        idempotencyKey: input.idempotencyKey,
      });
      return {
        kind: "CAPTURED" as const,
        providerReference: response.transaction_id,
      };
    } catch (error) {
      if (isDeclined(error)) {
        return {
          kind: "DECLINED" as const,
          reasonCode: toSafeDeclineCode(error),
        };
      }
      if (isTimeoutOrUnknownOutcome(error)) {
        return {
          kind: "PENDING_RECONCILIATION",
        };
      }
      throw mapProviderError(error);
    }
  }
}
~~~

The provider SDK, HTTP statuses, and vendor exception types stay inside the adapter. Application receives stable business outcomes and can swap providers without editing the Use Case. For timeouts or indeterminate outcomes, the contract must represent that state explicitly so reconciliation workflows can handle it; do not map every error into `DECLINED`.

## 7. Small Ports Do Not Mean One Interface per Method

A good port can contain multiple methods if they serve the same capability and share the same reason to change. Conversely, splitting one interface per method can bloat constructors with dependencies and make coordinating transactions hard to follow.

| Design | Evaluation |
| --- | --- |
| One universal CRUD interface for all aggregates | Easily leaks persistence semantics and unnecessary permissions |
| One interface with exactly one method even when operations always go together | Can create too many tiny abstractions |
| One port grouping cohesive operations of a Use Case/capability | Usually easy to understand and easy to fake |
| Interface keeping Axios/Prisma/SQS types | Framework still leaks into Application |
| Generic abstraction with stable semantics and no vendor types | May fit if multiple consumers genuinely share the same contract |

Do not use method count as the sole criterion. Look at cohesion: do the methods share the same actor, capability, consistency boundary, and reason to change? Does the consumer need all of them?

## 8. When Is a Generic Abstraction Reasonable?

A shared abstraction can work well if:

- Multiple consumers genuinely need the same capability.
- The contract is small and stable across implementations.
- Method names describe meaningful semantics rather than vendor details.
- Consumers do not need to pass framework query objects, transaction handles, or response types.
- Contract tests can be written to run against every implementation.

For example, `Clock.now()` or `IdGenerator.next()` are small, stable, framework-free abstractions. A `Page<T>` can also fit if pagination is a concept owned by multiple Use Cases and its semantics are agreed upon.

By contrast, `GenericQueryExecutor.execute(query: PrismaQuery)` is not an independent abstraction because the query type already forces the consumer to know about Prisma.

## 9. Testing Use Cases Through Narrow Ports

Fakes only need to implement the capability the Use Case uses. Tests can verify actor/tenant-scoped inputs and business outcomes instead of mocking individual ORM methods:

~~~ts
import { it, expect, vi } from "vitest";
import { CancelEnrollment } from
  "../src/application/cancel-enrollment";
import type { EnrollmentCancellationPort } from
  "../src/application/cancel-enrollment-port";

it("finds enrollment in the right tenant and saves when cancellation is valid", async () => {
  const enrollment = makeCancellableEnrollment("enr-42");
  const port: EnrollmentCancellationPort = {
    findForCancellation: vi.fn().mockResolvedValue(enrollment),
    saveCancellation: vi.fn().mockResolvedValue(undefined),
  };
  const useCase = new CancelEnrollment(port);

  const result = await useCase.execute({
    enrollmentId: "enr-42",
    learnerId: "learner-7",
    tenantId: "school-1",
  });

  expect(port.findForCancellation).toHaveBeenCalledWith({
    enrollmentId: "enr-42",
    learnerId: "learner-7",
    tenantId: "school-1",
  });
  expect(port.saveCancellation).toHaveBeenCalledWith(enrollment);
  expect(result).toEqual({
    kind: "CANCELLED",
    enrollmentId: "enr-42",
  });
});
~~~

`makeCancellableEnrollment` is a fixture that creates a valid Domain Entity via the project's constructor/factory. This test needs no knowledge of Prisma queries, tables, or column names.

### 9.1. Testing the Disallowed Cancellation Branch

~~~ts
it("does not save when Domain rejects cancellation", async () => {
  const enrollment = makeCompletedEnrollment("enr-42");
  const port: EnrollmentCancellationPort = {
    findForCancellation: vi.fn().mockResolvedValue(enrollment),
    saveCancellation: vi.fn().mockResolvedValue(undefined),
  };
  const useCase = new CancelEnrollment(port);

  const result = await useCase.execute({
    enrollmentId: "enr-42",
    learnerId: "learner-7",
    tenantId: "school-1",
  });

  expect(result.kind).toBe("NOT_CANCELLABLE");
  expect(port.saveCancellation).not.toHaveBeenCalled();
});
~~~

The test focuses on the Use Case contract: when Domain rejects, no save operation is invoked. The fake does not have to implement CRUD methods, transactions, or query options that the Use Case does not use.

## 10. Testing Adapters and Contracts

Use Case unit tests do not prove that an adapter maps the database/provider accurately. Add adapter integration tests to verify:

- Queries load only the `Enrollment` belonging to the requested learner and tenant.
- Rows are mapped to Domain with accurate status/dates.
- State writes use the proper version/identity conditions.
- Provider declines, timeouts, and unavailability map to distinct outcome/error semantics.

If there are multiple implementations of the same port, create a shared contract test:

~~~ts
import { it, expect } from "vitest";

export function enrollmentCancellationContract(
  createPort: () => EnrollmentCancellationPort,
) {
  it("returns null when Enrollment is not found in scope", async () => {
    const port = createPort();
    const result = await port.findForCancellation({
      enrollmentId: "missing",
      learnerId: "learner-7",
      tenantId: "school-1",
    });
    expect(result).toBeNull();
  });
}
~~~

Run this contract suite against real adapters on a test database or against supported implementations. Do not run it only on a fake and conclude the Prisma adapter is also correct.

## 11. Detecting Framework Leakage with Architecture Tests

Beyond code review, you can add rules preventing Application from importing framework SDKs. For example, a dependency-cruiser configuration:

~~~js
{
  name: "application-no-framework-sdk",
  severity: "error",
  from: {
    path: "^src/application(?:/|$)",
  },
  to: {
    path: "^node_modules/(?:axios|@prisma/client|express|@aws-sdk/)(?:/|$)",
  },
}
~~~

Package/resolver paths must match the repository's dependency-cruiser configuration, especially when using TypeScript aliases or package managers with different `node_modules` layouts. Rules should be tested with an intentional violating import to confirm they actually fail.

Architecture tests cannot decide whether a port is semantically too generic. They can catch framework dependencies leaking into Application; reviews and contract tests are still needed to evaluate interface size, cohesion, and usefulness.

## 12. Process for Refactoring a Suspect Port

1. Find consumers and record which methods each Use Case actually calls.
2. Identify the capability and business language the consumer needs.
3. Remove framework query types, response types, exceptions, and transaction handles from the contract.
4. Create a narrow/cohesive port owned by Application.
5. Move framework-specific code and mapping into the adapter.
6. Write Use Case unit tests with the new fake and adapter integration tests.
7. Update the composition root to inject the implementation.
8. Add an architecture rule to prevent framework leakage from returning.

Do not merely rename the interface while keeping all methods and vendor types intact. Refactoring only adds value when the new contract reduces what the inner ring needs to know.

## 13. Common Mistakes

- **Generic ports "for future reuse":** creating abstractions based on needs that do not exist yet.
- **Copying a framework API verbatim:** renaming an interface without reducing coupling.
- **Putting ORM query languages into Use Cases:** letting the persistence implementation drive Application.
- **One port holding every capability:** giving consumers excessive permissions and bulky fakes.
- **One port per method regardless of cohesion:** increasing dependency count and making transaction boundaries harder to maintain.
- **Mapping all provider errors into one generic error:** workflows cannot distinguish declines, timeouts, and transient errors.
- **Testing only with mocks:** real adapters can still have wrong queries or mappings.
- **Letting Domain know about frameworks:** violating the Dependency Rule at the innermost layer.

## 14. Review Checklist

- [ ] Ports are named after capabilities or consumer needs.
- [ ] Interfaces contain only related operations actually required by the Use Case.
- [ ] No framework query/options/response/exception types exist in Application.
- [ ] Ports do not merely rename a vendor API.
- [ ] Generic abstractions have stable semantics and are genuinely needed by multiple consumers.
- [ ] Adapters own mapping and external error translation.
- [ ] Transaction/consistency guarantees are expressed in an appropriate contract.
- [ ] Use Case tests use small fakes and verify meaningful behavior.
- [ ] Adapter integration/contract tests verify real implementations.
- [ ] Architecture tests prevent framework leakage.

## 15. Practice Exercise

A `CancelEnrollment` Use Case depends on `GenericRepository` with `Prisma.EnrollmentWhereInput` and calls `findMany`, `update`, `delete`, and `count`. Meanwhile, a `PaymentClient` interface mirrors `get`/`post` methods along with `AxiosResponse`.

**Requirements:**

1. List the subset of the API the Use Case actually needs.
2. Design `EnrollmentCancellationPort` around the cancel-enrollment capability.
3. Design `PaymentGateway` around the capture-payment business capability.
4. Move Prisma/Axios-specific mapping into adapters.
5. Write unit tests with fake ports for success, not-found, and policy rejection.
6. Write adapter/contract tests for query scoping and provider error mapping.
7. Add an architecture rule forbidding Application from importing Prisma/Axios.
8. Explain why the new ports make swapping implementations easier and what costs remain.

**Self-assessment hints:** The Use Case knows nothing about query syntax, HTTP config, or vendor responses. Ports provide enough to fulfill the capability without granting unnecessary permissions. Adapters can swap technologies without changing business policies.

## 16. Summary

Overly generic ports usually reflect framework needs or attempt to anticipate every future requirement. Interfaces mirroring frameworks merely disguise dependency names without removing coupling. Both cause the inner ring to know too much about how the outer ring is implemented.

Design ports from the capabilities Use Cases need, keep contracts small and cohesive, and let adapters translate framework APIs/schemas/errors. Generic abstractions remain appropriate when semantics are genuinely stable and shared across multiple consumers. Combine unit tests, adapter contract tests, and architecture rules to uphold the Dependency Rule as the system evolves.
