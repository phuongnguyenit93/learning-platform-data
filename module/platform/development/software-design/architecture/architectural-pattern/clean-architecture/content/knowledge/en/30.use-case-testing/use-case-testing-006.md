# Testing Interactions with Output Boundaries or Direct Return Values

## 1. What Should We Test on a Use Case's Output?

A Use Case receives input, coordinates policies and dependencies, and sends results outward. In Clean Architecture, outputs typically take one of two forms:

1. The Use Case invokes an **output boundary** defined by the Application layer. An outer-ring Presenter implements the boundary and converts output data into a view model tailored for the interface.
2. The Use Case **returns a response model directly**. The inbound adapter receives that model and maps it into an HTTP response, CLI output, or another format.

Both approaches can conform to the Dependency Rule. What matters is that the output contract belongs to the Application layer and does not depend on frameworks. Tests must prove that the caller receives the right information or that the output boundary receives the right data, including on failure branches.

Running example: a Use Case that reads a learner's Enrollment details. The output includes the enrollment ID, course name, status, and whether it can be cancelled.

### Learning Outcomes

After this lesson, learners can:

- Distinguish output data, output boundaries, presenters, and response models.
- Write Use Case tests using a fake/spy output boundary.
- Test a presenter as an adapter converting output data into a view model.
- Directly test return values of a Use Case.
- Verify that error branches do not emit success outputs.
- Choose stable assertion levels and avoid testing implementation details.

## 2. Two Output Styles and Dependency Boundaries

~~~mermaid
flowchart TB
  subgraph A["Style 1: Output boundary"]
    C1["Controller"] --> U1["Input port / Use Case"]
    U1 --> O1["Output port"]
    O1 --> P["Presenter adapter"]
    P --> V["View model"]
    V --> C1
  end
  subgraph B["Style 2: Direct return value"]
    C2["Controller"] --> U2["Use Case"]
    U2 --> R["Application response model"]
    R --> C2
    C2 --> H["HTTP / CLI mapping"]
  end
~~~

| Criterion | Output boundary | Direct return value |
| --- | --- | --- |
| Output contract | Output port interface and output data | Response model owned by Application |
| Where converted to view | Presenter / adapter | Inbound adapter or caller |
| Use Case test | Verify output boundary receives the right data | Verify return value |
| Suitable when | Need a presenter, multiple view shapes, or explicit output flow | Simple API/query where a response model is enough |
| Risk to avoid | Deeply mocking presenter and implementation | Returning framework responses or Domain Entities outward |

There is no need to create a presenter for every Use Case. Nor should you abandon output boundaries just because direct testing feels simpler. Choose based on presentation separation needs and output complexity.

## 3. Style 1: Use Case Calling an Output Boundary

The Application layer defines the output data and the interface the Use Case calls:

~~~ts
// src/application/enrollment-overview-contract.ts
export type EnrollmentOverviewOutput = Readonly<{
  enrollmentId: string;
  courseName: string;
  status: "PENDING" | "CONFIRMED" | "CANCELLED";
  canCancel: boolean;
}>;

export interface EnrollmentOverviewOutputPort {
  present(output: EnrollmentOverviewOutput): Promise<void>;
}

export interface EnrollmentOverviewRepository {
  findOverview(enrollmentId: string): Promise<{
    id: string;
    courseName: string;
    status: "PENDING" | "CONFIRMED" | "CANCELLED";
    cancellationAllowed: boolean;
  } | null>;
}

export class EnrollmentNotFound extends Error {}
~~~

The Use Case depends on interfaces owned by the Application layer:

~~~ts
// src/application/get-enrollment-overview.ts
import type {
  EnrollmentOverviewOutputPort,
  EnrollmentOverviewRepository,
} from "./enrollment-overview-contract";
import { EnrollmentNotFound } from
  "./enrollment-overview-contract";

export class GetEnrollmentOverview {
  constructor(
    private readonly repository: EnrollmentOverviewRepository,
    private readonly output: EnrollmentOverviewOutputPort,
  ) {}

  async execute(input: { enrollmentId: string }): Promise<void> {
    const enrollment = await this.repository.findOverview(
      input.enrollmentId,
    );
    if (!enrollment) throw new EnrollmentNotFound();

    await this.output.present({
      enrollmentId: enrollment.id,
      courseName: enrollment.courseName,
      status: enrollment.status,
      canCancel:
        enrollment.cancellationAllowed &&
        (enrollment.status === "PENDING" ||
          enrollment.status === "CONFIRMED"),
    });
  }
}
~~~

The Use Case does not know whether the presenter renders HTML, JSON, or a CLI screen. It only passes output data through the port. Awaiting the output port reflects an asynchronous contract; if a project's port is synchronous, it can use a corresponding `present(output): void` signature.

## 4. Testing the Use Case with a Recording Fake or Spy

A recording fake captures data received through the output boundary. This approach is simple and keeps tests independent of any specific mocking framework:

~~~ts
// test/fakes/recording-enrollment-output.ts
import type {
  EnrollmentOverviewOutput,
  EnrollmentOverviewOutputPort,
} from "../../src/application/enrollment-overview-contract";

export class RecordingEnrollmentOutput
  implements EnrollmentOverviewOutputPort {
  readonly outputs: EnrollmentOverviewOutput[] = [];

  async present(output: EnrollmentOverviewOutput): Promise<void> {
    this.outputs.push(output);
  }
}
~~~

Success test:

~~~ts
import { describe, it, expect, vi } from "vitest";
import { GetEnrollmentOverview } from
  "../src/application/get-enrollment-overview";
import type { EnrollmentOverviewRepository } from
  "../src/application/enrollment-overview-contract";
import { RecordingEnrollmentOutput } from
  "./fakes/recording-enrollment-output";

describe("GetEnrollmentOverview", () => {
  it("sends correct output data through the output boundary", async () => {
    const repository: EnrollmentOverviewRepository = {
      findOverview: vi.fn().mockResolvedValue({
        id: "enr-42",
        courseName: "Clean Architecture",
        status: "CONFIRMED" as const,
        cancellationAllowed: true,
      }),
    };
    const output = new RecordingEnrollmentOutput();
    const useCase = new GetEnrollmentOverview(repository, output);

    await useCase.execute({ enrollmentId: "enr-42" });

    expect(repository.findOverview).toHaveBeenCalledWith("enr-42");
    expect(output.outputs).toEqual([{
      enrollmentId: "enr-42",
      courseName: "Clean Architecture",
      status: "CONFIRMED",
      canCancel: true,
    }]);
  });
});
~~~

The most important assertion is that the output data carries the right business meaning. Tests can also check that the repository received the right input, without asserting every internal call outside the contract.

### 4.1. Testing the Resource-Not-Found Branch

~~~ts
import { it, expect, vi } from "vitest";
import { GetEnrollmentOverview } from
  "../src/application/get-enrollment-overview";
import { EnrollmentNotFound } from
  "../src/application/enrollment-overview-contract";
import { RecordingEnrollmentOutput } from
  "./fakes/recording-enrollment-output";

it("does not invoke output boundary when Enrollment does not exist", async () => {
  const repository = {
    findOverview: vi.fn().mockResolvedValue(null),
  };
  const output = new RecordingEnrollmentOutput();
  const useCase = new GetEnrollmentOverview(repository, output);

  await expect(
    useCase.execute({ enrollmentId: "missing" }),
  ).rejects.toBeInstanceOf(EnrollmentNotFound);

  expect(output.outputs).toEqual([]);
});
~~~

This test ensures no success output is emitted when the Use Case fails. If a project's contract represents errors via an output model instead of exceptions, verify the corresponding error output instead; do not force a single error-handling style onto every application.

## 5. Testing the Presenter Independently with Output Data

The Presenter is an outer-ring adapter. It converts Application output data into a view model or format suitable for the caller:

~~~ts
// src/adapters/presenters/enrollment-overview-presenter.ts
import type {
  EnrollmentOverviewOutput,
  EnrollmentOverviewOutputPort,
} from "../../application/enrollment-overview-contract";

export type EnrollmentOverviewViewModel = Readonly<{
  heading: string;
  statusLabel: string;
  cancellationMessage: string;
}>;

export class EnrollmentOverviewPresenter
  implements EnrollmentOverviewOutputPort {
  viewModel?: EnrollmentOverviewViewModel;

  async present(output: EnrollmentOverviewOutput): Promise<void> {
    const statusLabel = {
      PENDING: "Pending",
      CONFIRMED: "Confirmed",
      CANCELLED: "Cancelled",
    }[output.status];

    this.viewModel = {
      heading: output.courseName,
      statusLabel,
      cancellationMessage: output.canCancel
        ? "You can cancel your enrollment."
        : "Enrollment cannot be cancelled at this time.",
    };
  }
}
~~~

Independent presenter test:

~~~ts
import { it, expect } from "vitest";
import { EnrollmentOverviewPresenter } from
  "../src/adapters/presenters/enrollment-overview-presenter";

it("converts output data into a display-ready view model", async () => {
  const presenter = new EnrollmentOverviewPresenter();

  await presenter.present({
    enrollmentId: "enr-42",
    courseName: "Clean Architecture",
    status: "CONFIRMED",
    canCancel: false,
  });

  expect(presenter.viewModel).toEqual({
    heading: "Clean Architecture",
    statusLabel: "Confirmed",
    cancellationMessage: "Enrollment cannot be cancelled at this time.",
  });
});
~~~

Separating Use Case tests from Presenter tests makes it clear where a bug lives: whether the Use Case emitted wrong output data or the Presenter transformed it incorrectly. Neither unit test requires starting a web server or real database.

## 6. Style 2: Use Case Returning a Response Model Directly

For simple APIs or queries, the Use Case can return an Application-owned result type:

~~~ts
// src/application/get-enrollment-overview-result.ts
export type EnrollmentOverviewResult =
  | {
      kind: "FOUND";
      enrollmentId: string;
      courseName: string;
      status: "PENDING" | "CONFIRMED" | "CANCELLED";
      canCancel: boolean;
    }
  | {
      kind: "NOT_FOUND";
    };

export interface EnrollmentOverviewReader {
  findOverview(enrollmentId: string): Promise<{
    id: string;
    courseName: string;
    status: "PENDING" | "CONFIRMED" | "CANCELLED";
    cancellationAllowed: boolean;
  } | null>;
}

export class GetEnrollmentOverviewDirect {
  constructor(private readonly reader: EnrollmentOverviewReader) {}

  async execute(input: {
    enrollmentId: string;
  }): Promise<EnrollmentOverviewResult> {
    const enrollment = await this.reader.findOverview(
      input.enrollmentId,
    );
    if (!enrollment) return { kind: "NOT_FOUND" };

    return {
      kind: "FOUND",
      enrollmentId: enrollment.id,
      courseName: enrollment.courseName,
      status: enrollment.status,
      canCancel:
        enrollment.cancellationAllowed &&
        (enrollment.status === "PENDING" ||
          enrollment.status === "CONFIRMED"),
    };
  }
}
~~~

Testing the return value directly:

~~~ts
import { it, expect, vi } from "vitest";
import { GetEnrollmentOverviewDirect } from
  "../src/application/get-enrollment-overview-result";
import type { EnrollmentOverviewReader } from
  "../src/application/get-enrollment-overview-result";

it("returns Application response model when Enrollment is found", async () => {
  const reader: EnrollmentOverviewReader = {
    findOverview: vi.fn().mockResolvedValue({
      id: "enr-42",
      courseName: "Clean Architecture",
      status: "CONFIRMED" as const,
      cancellationAllowed: true,
    }),
  };
  const useCase = new GetEnrollmentOverviewDirect(reader);

  const result = await useCase.execute({ enrollmentId: "enr-42" });

  expect(result).toEqual({
    kind: "FOUND",
    enrollmentId: "enr-42",
    courseName: "Clean Architecture",
    status: "CONFIRMED",
    canCancel: true,
  });
});

it("returns NOT_FOUND per contract when Enrollment is missing", async () => {
  const reader = {
    findOverview: vi.fn().mockResolvedValue(null),
  };
  const useCase = new GetEnrollmentOverviewDirect(reader);

  await expect(
    useCase.execute({ enrollmentId: "missing" }),
  ).resolves.toEqual({ kind: "NOT_FOUND" });
});
~~~

With this style, the controller receives the result and decides how to represent it:

~~~ts
const result = await useCase.execute({ enrollmentId });

switch (result.kind) {
  case "FOUND":
    return response.status(200).json(result);
  case "NOT_FOUND":
    return response.status(404).json({ code: "ENROLLMENT_NOT_FOUND" });
}
~~~

The controller snippet only illustrates an adapter. HTTP status codes and response objects belong to the adapter; never bring `response.status` into the Use Case. A CLI or message adapter can map the exact same Application result differently.

## 7. Choosing Assertions by Contract, Not Implementation Details

| Should verify | Avoid verifying |
| --- | --- |
| Output data or response model has right fields/meaning | Call order of private methods |
| Output boundary receives success data only when Use Case succeeds | Call counts of internal helpers irrelevant to the contract |
| Presenter produces the right view model | Temporary internal object structures inside the presenter |
| Error branches emit no success output | Exact SQL statements in Use Case unit tests |
| Promises are awaited and errors propagate properly | Verifying only that a function was called without checking payload |
| Adapter maps Application result to the right status/protocol | Forcing the Use Case to know HTTP statuses |

Interaction testing must verify **the right boundary**. If an output port is a meaningful dependency, recording calls and payloads makes sense. If the Use Case returns a result directly, comparing the response model suffices; do not invent an unused mock output port.

### 7.1. Avoiding Overly Broad Object Comparisons

If a response model includes timestamps or generated IDs, control them with a fake `Clock` or ID generator so test outcomes are deterministic. Assert only contract-relevant fields. Avoid snapshotting entire objects containing unstable metadata if changing that metadata does not affect callers.

### 7.2. Verifying No Sensitive Data Leaks

Output data and response models must never accidentally expose password hashes, access tokens, internal database keys, or private fields. Explicit assertions can be added:

~~~ts
expect(result).not.toHaveProperty("passwordHash");
expect(result).not.toHaveProperty("accessToken");
~~~

Even better is defining output types via an allowlist from the start, instead of returning a Domain Entity and stripping fields in the controller.

## 8. Handling Asynchrony and Output Boundary Failures

If an output boundary returns a `Promise`, the Use Case must `await` it when the contract requires presentation to complete before the Use Case finishes. Tests must `await execute`:

~~~ts
import { it, expect } from "vitest";
import { GetEnrollmentOverview } from
  "../src/application/get-enrollment-overview";

it("waits for output boundary completion", async () => {
  let completed = false;
  const output = {
    present: async () => {
      await Promise.resolve();
      completed = true;
    },
  };
  const repository = {
    findOverview: async () => ({
      id: "enr-42",
      courseName: "Clean Architecture",
      status: "CONFIRMED" as const,
      cancellationAllowed: true,
    }),
  };
  const useCase = new GetEnrollmentOverview(repository, output);

  await useCase.execute({ enrollmentId: "enr-42" });
  expect(completed).toBe(true);
});
~~~

If the output boundary fails, decide explicitly whether that failure should fail the Use Case. For an in-process synchronous presenter, errors should typically propagate to the error boundary. For non-essential notifications or side effects, do not use a presenter to hide background work; use a job/outbox with its own status and retry mechanism.

## 9. Minimum Test Matrix

| Case | Output boundary | Direct return |
| --- | --- | --- |
| Resource found | Receives expected output data | Returns `FOUND` with expected data |
| Not found | Success presenter not called, or error output sent per contract | Returns `NOT_FOUND` or defined error |
| Policy rejected | No success output emitted | Returns rejection error/result |
| Dependency failure | No success output emitted; error propagates properly | Promise rejects or returns contract error |
| Sensitive fields | Output contains no forbidden fields | Response model contains no forbidden fields |
| Presenter mapping | Correct view model | Not applicable if there is no presenter |

Beyond unit tests, adapter tests can prove that the controller maps output models to HTTP/CLI properly. Database integration tests are only needed when verifying queries, transactions, or persistence mapping; do not turn every Use Case test into an end-to-end test.

## 10. Common Mistakes

- **Mocking the presenter without asserting payloads:** Tests stay green even if the Use Case sends wrong data.
- **Asserting private implementation details:** Small refactors break tests even though behavior is unchanged.
- **Returning HTTP responses from the Use Case:** Couples Application to frameworks.
- **Returning Domain Entities directly:** Couples callers to internal models and risks field leaks.
- **Not awaiting the output boundary:** Tests finish before output completes.
- **Skipping failure-path tests:** The Use Case might emit success output before detecting an error.
- **Using one model for persistence, Domain, and presentation:** Changes in one layer ripple across all others.
- **Creating a presenter just to wrap an object needing no transformation:** Adds abstraction without clear benefit.

## 11. Review Checklist

- [ ] Output contracts belong to Application and import no frameworks.
- [ ] Choice between output boundary and direct response model fits the use case's needs.
- [ ] Output data contains only information the caller is permitted to receive.
- [ ] Use Case tests use fakes/spies for ports that need observation.
- [ ] Tests verify meaningful payloads, not merely that a function was called.
- [ ] Error branches emit no success outputs.
- [ ] Presenters are tested separately when meaningful mapping exists.
- [ ] Direct results are tested against the discriminated union / response contract.
- [ ] Async boundaries are awaited and errors handled per contract.
- [ ] Neither HTTP responses nor Domain Entities are returned directly from the Use Case.
- [ ] Adapter mapping tests exist where status/protocol mapping matters.

## 12. Hands-On Exercise

A view-schedule Use Case currently calls the repository and returns the raw ORM record straight to the controller. Another branch uses a presenter, but its test only checks that the presenter was called.

**Requirements:**

1. Design output data for the schedule containing only fields needed by the caller.
2. Write a Use Case version using an output boundary and a recording fake.
3. Write tests verifying the payload, missing resource, and policy rejection.
4. Write a Presenter converting output data into a view model with status labels.
5. Write a Use Case version returning a response model directly and test `FOUND`/`NOT_FOUND`.
6. Point out where the controller takes responsibility for mapping to HTTP responses.
7. Add tests ensuring the response contains no internal IDs or sensitive data.
8. Explain which option fits the system's API and CLI better.

**Self-assessment hint:** Tests must verify the contract observed by callers. The output boundary is an Application port; the presenter is an adapter. With direct returns, the response model still belongs to Application and adapters decide the transport protocol. Neither style may make the Use Case depend on frameworks.

## 13. Summary

Testing Use Case outputs has two main approaches: observing data sent across an output boundary or verifying a directly returned response model. With an output boundary, use a recording fake/spy to verify payloads and test the presenter separately when conversions exist. With direct returns, verify discriminated results and let adapters map them to transport protocols.

Verify behavior at stable boundaries, covering success branches, error branches, and permitted output fields. When output contracts belong to Application and contain neither framework responses nor Domain Entities, tests protect behavior while allowing presenters, controllers, or transports to change without modifying business policy.
