# Testing Domain Services and Policies with Meaningful Boundary Data

## 1. Test Domain Rules, Not Implementation Details

A learning platform allows enrollment only when the course is open, the current date falls within the enrollment window, the learner has completed all prerequisite courses, the learner is not already enrolled, and seats remain available.

This rule spans multiple domain concepts: course, learner, enrollment window, and capacity. It fits a **domain service/policy** because the decision does not belong solely to a single entity. The policy takes domain facts, returns a meaningful decision, and never directly accesses a database, HTTP, or a framework.

Good tests focus on the boundaries of the rule:

- Are the exact opening date and exact closing date accepted?
- What happens when exactly one prerequisite course is missing?
- Can a learner enroll when exactly one seat remains? What if the course is full?
- Is an already-enrolled learner rejected even when all other conditions pass?
- When multiple conditions fail at once, does the policy return all blockers in a stable order?

The goal is to prove **business semantics** across normal, boundary, and invalid cases. Tests should not depend on an ORM, database, mocking framework, or internal method call order.

### Learning Objectives

After this lesson, you will be able to:

1. Recognize whether a rule belongs in an entity, value object, domain service, or policy.
2. Design a pure domain service with explicit inputs and outputs.
3. Choose boundary data based on business inequalities and invariants.
4. Test outcomes, blockers, and determinism without infrastructure.
5. Distinguish a policy decision from concurrent write operations.

## 2. Choosing the Right Test Type

| Test Type | What to Prove | Example |
| --- | --- | --- |
| Value object test | Individual values and invariants hold | Valid calendar date; opening date not after closing date |
| Entity test | State and behavior owned by a single entity are correct | Course transitions from draft to published under valid conditions |
| Domain service/policy test | Rules coordinating multiple domain objects are correct | Whether a learner is eligible to enroll |
| Application test | Use case orchestrates ports and handles outcomes properly | When policy rejects, writer is not called |
| Integration test | Adapter/database enforces invariants under real execution | Two concurrent requests racing for the last seat result in only one success |

This lesson focuses on the policy and the value objects it uses. Integration testing is discussed at the end because a decision based on a snapshot does not by itself guarantee safety under concurrent requests.

## 3. Defining Domain Facts with Clear Invariants

Calendar dates should be modeled as a value object rather than comparing arbitrary strings or mixing local dates with timezone-aware timestamps.

~~~ts
// src/domain/date-only.ts
export class DateOnly {
  private constructor(readonly value: string) {}

  static parse(value: string): DateOnly {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) {
      throw new RangeError("INVALID_DATE_FORMAT");
    }

    const parsed = new Date(value + "T00:00:00.000Z");
    if (
      !Number.isFinite(parsed.getTime()) ||
      parsed.toISOString().slice(0, 10) !== value
    ) {
      throw new RangeError("INVALID_CALENDAR_DATE");
    }
    return new DateOnly(value);
  }

  compareTo(other: DateOnly): number {
    if (this.value < other.value) return -1;
    if (this.value > other.value) return 1;
    return 0;
  }
}
~~~

Once validated against the `YYYY-MM-DD` format, lexicographical string comparison matches calendar order. The value object rejects nonexistent dates such as February 30; HTTP adapters still need to validate types and formats before constructing it.

~~~ts
// src/domain/enrollment-window.ts
import { DateOnly } from "./date-only";

export class EnrollmentWindow {
  private constructor(
    readonly opensOn: DateOnly,
    readonly closesOn: DateOnly,
  ) {}

  static create(
    opensOn: DateOnly,
    closesOn: DateOnly,
  ): EnrollmentWindow {
    if (opensOn.compareTo(closesOn) > 0) {
      throw new RangeError("INVALID_ENROLLMENT_WINDOW");
    }
    return new EnrollmentWindow(opensOn, closesOn);
  }
}
~~~

~~~ts
// src/domain/seat-capacity.ts
export class SeatCapacity {
  private constructor(
    readonly limit: number,
    readonly enrolled: number,
  ) {}

  static create(limit: number, enrolled: number): SeatCapacity {
    if (
      !Number.isSafeInteger(limit) ||
      !Number.isSafeInteger(enrolled) ||
      limit < 0 ||
      enrolled < 0
    ) {
      throw new RangeError("INVALID_SEAT_CAPACITY");
    }
    return new SeatCapacity(limit, enrolled);
  }

  get remaining(): number {
    return Math.max(0, this.limit - this.enrolled);
  }
}
~~~

Allowing the enrolled count to exceed the limit models the case where an administrator lowers capacity after learners have already enrolled; the policy still treats the course as full. If the product domain strictly forbids that state, a tighter invariant can be placed where capacity is modified.

## 4. A Domain Policy Evaluating Multiple Conditions

The policy receives facts already constructed into valid domain types. It never queries a repository, reads the system clock, or persists data. The current date is passed in explicitly so tests can control it precisely.

~~~ts
// src/domain/enrollment-eligibility-policy.ts
import type { DateOnly } from "./date-only";
import type { EnrollmentWindow } from "./enrollment-window";
import type { SeatCapacity } from "./seat-capacity";

export type CourseId = string & { readonly __brand: "CourseId" };

export type CourseEnrollmentFacts = Readonly<{
  status: "draft" | "published" | "closed";
  window: EnrollmentWindow;
  prerequisiteCourseIds: readonly CourseId[];
  capacity: SeatCapacity;
}>;

export type LearnerEnrollmentFacts = Readonly<{
  completedCourseIds: readonly CourseId[];
  alreadyEnrolled: boolean;
}>;

export type EnrollmentBlocker =
  | { kind: "COURSE_NOT_OPEN" }
  | { kind: "WINDOW_NOT_OPEN" }
  | { kind: "WINDOW_CLOSED" }
  | {
      kind: "PREREQUISITES_MISSING";
      courseIds: readonly CourseId[];
    }
  | { kind: "ALREADY_ENROLLED" }
  | { kind: "COURSE_FULL" };

export type EnrollmentDecision = Readonly<{
  eligible: boolean;
  blockers: readonly EnrollmentBlocker[];
}>;

export class EnrollmentEligibilityPolicy {
  evaluate(input: {
    course: CourseEnrollmentFacts;
    learner: LearnerEnrollmentFacts;
    today: DateOnly;
  }): EnrollmentDecision {
    const blockers: EnrollmentBlocker[] = [];
    const { course, learner, today } = input;

    if (course.status !== "published") {
      blockers.push({ kind: "COURSE_NOT_OPEN" });
    }

    if (today.compareTo(course.window.opensOn) < 0) {
      blockers.push({ kind: "WINDOW_NOT_OPEN" });
    } else if (today.compareTo(course.window.closesOn) > 0) {
      blockers.push({ kind: "WINDOW_CLOSED" });
    }

    const completed = new Set(learner.completedCourseIds);
    const missing = course.prerequisiteCourseIds.filter(
      prerequisiteId => !completed.has(prerequisiteId),
    );
    if (missing.length > 0) {
      blockers.push({
        kind: "PREREQUISITES_MISSING",
        courseIds: missing,
      });
    }

    if (learner.alreadyEnrolled) {
      blockers.push({ kind: "ALREADY_ENROLLED" });
    }

    if (course.capacity.remaining === 0) {
      blockers.push({ kind: "COURSE_FULL" });
    }

    return {
      eligible: blockers.length === 0,
      blockers,
    };
  }
}
~~~

Blocker ordering is part of the contract in this example: course status, enrollment window, prerequisites, duplicate enrollment, and capacity. This keeps results deterministic and easy to read. If the UI needs only a single message, a presentation adapter can pick the highest-priority blocker; the policy itself should not translate user-facing messages.

## 5. Boundary Data Must Come from the Rule

For an enrollment window that includes both endpoints:

[
opensOn \le today \le closesOn
\]

The meaningful values are:

| Data | Expected Outcome |
| --- | --- |
| One day before opening date | Rejected: `WINDOW_NOT_OPEN` |
| Exact opening date | Accepted if other conditions pass |
| A day inside the window | Accepted if other conditions pass |
| Exact closing date | Accepted if other conditions pass |
| One day after closing date | Rejected: `WINDOW_CLOSED` |

For capacity:

| Limit | Enrolled | Remaining | Expected Outcome |
| ---: | ---: | ---: | --- |
| 10 | 8 | 2 | Eligible |
| 10 | 9 | 1 | Eligible |
| 10 | 10 | 0 | `COURSE_FULL` |
| 10 | 11 | 0 per policy | `COURSE_FULL` |
| 0 | 0 | 0 | `COURSE_FULL` |

For prerequisites, test an empty list (no prerequisites required), all prerequisites satisfied, and exactly one prerequisite missing. Testing only the "all satisfied" case easily misses bugs in membership checks for individual prerequisites.

## 6. Writing Readable Tests with Domain Data

Tests should construct real value objects and use small fixtures. Do not mock `DateOnly`, `EnrollmentWindow`, or `SeatCapacity`: their own invariants are part of what is being verified.

~~~ts
// test/domain/enrollment-eligibility-policy.test.ts
import { describe, expect, it } from "vitest";
import { DateOnly } from "../../src/domain/date-only";
import { EnrollmentWindow } from "../../src/domain/enrollment-window";
import { SeatCapacity } from "../../src/domain/seat-capacity";
import {
  EnrollmentEligibilityPolicy,
  type CourseId,
  type CourseEnrollmentFacts,
  type LearnerEnrollmentFacts,
} from "../../src/domain/enrollment-eligibility-policy";

const courseId = (value: string): CourseId => value as CourseId;
const day = (value: string) => DateOnly.parse(value);

function makeInput(overrides: {
  course?: Partial<CourseEnrollmentFacts>;
  learner?: Partial<LearnerEnrollmentFacts>;
  today?: DateOnly;
} = {}) {
  const course: CourseEnrollmentFacts = {
    status: "published",
    window: EnrollmentWindow.create(
      day("2026-06-01"),
      day("2026-06-30"),
    ),
    prerequisiteCourseIds: [courseId("FOUNDATION-101")],
    capacity: SeatCapacity.create(10, 9),
    ...overrides.course,
  };

  const learner: LearnerEnrollmentFacts = {
    completedCourseIds: [courseId("FOUNDATION-101")],
    alreadyEnrolled: false,
    ...overrides.learner,
  };

  return {
    course,
    learner,
    today: overrides.today ?? day("2026-06-15"),
  };
}

describe("EnrollmentEligibilityPolicy", () => {
  const policy = new EnrollmentEligibilityPolicy();

  it("allows enrollment when all conditions are satisfied", () => {
    expect(policy.evaluate(makeInput())).toEqual({
      eligible: true,
      blockers: [],
    });
  });

  it("accepts both the exact opening day and exact closing day", () => {
    const onOpeningDay = policy.evaluate(
      makeInput({ today: day("2026-06-01") }),
    );
    const onClosingDay = policy.evaluate(
      makeInput({ today: day("2026-06-30") }),
    );

    expect(onOpeningDay.eligible).toBe(true);
    expect(onClosingDay.eligible).toBe(true);
  });

  it("rejects the day immediately before the window opens", () => {
    expect(policy.evaluate(
      makeInput({ today: day("2026-05-31") }),
    ).blockers).toEqual([{ kind: "WINDOW_NOT_OPEN" }]);
  });

  it("rejects the day immediately after the window closes", () => {
    expect(policy.evaluate(
      makeInput({ today: day("2026-07-01") }),
    ).blockers).toEqual([{ kind: "WINDOW_CLOSED" }]);
  });

  it("reports only the missing prerequisite courses", () => {
    expect(policy.evaluate(makeInput({
      course: {
        prerequisiteCourseIds: [
          courseId("FOUNDATION-101"),
          courseId("ALGORITHMS-101"),
        ],
      },
    })).blockers).toEqual([{
      kind: "PREREQUISITES_MISSING",
      courseIds: [courseId("ALGORITHMS-101")],
    }]);
  });

  it("requires no prerequisites when the list is empty", () => {
    expect(policy.evaluate(makeInput({
      course: { prerequisiteCourseIds: [] },
      learner: { completedCourseIds: [] },
    })).eligible).toBe(true);
  });

  it("allows the last seat and rejects once full", () => {
    const oneSeatLeft = policy.evaluate(makeInput({
      course: { capacity: SeatCapacity.create(10, 9) },
    }));
    const exactlyFull = policy.evaluate(makeInput({
      course: { capacity: SeatCapacity.create(10, 10) },
    }));

    expect(oneSeatLeft.eligible).toBe(true);
    expect(exactlyFull.blockers).toContainEqual({ kind: "COURSE_FULL" });
  });

  it("treats over-limit capacity as full", () => {
    expect(policy.evaluate(makeInput({
      course: { capacity: SeatCapacity.create(10, 11) },
    })).blockers).toContainEqual({ kind: "COURSE_FULL" });
  });

  it("rejects an already-enrolled learner", () => {
    expect(policy.evaluate(makeInput({
      learner: { alreadyEnrolled: true },
    })).blockers).toEqual([{ kind: "ALREADY_ENROLLED" }]);
  });

  it("returns all blockers in a stable order", () => {
    expect(policy.evaluate(makeInput({
      course: {
        status: "closed",
        capacity: SeatCapacity.create(10, 10),
        prerequisiteCourseIds: [courseId("ADVANCED-201")],
      },
      learner: {
        completedCourseIds: [],
        alreadyEnrolled: true,
      },
      today: day("2026-05-31"),
    })).blockers).toEqual([
      { kind: "COURSE_NOT_OPEN" },
      { kind: "WINDOW_NOT_OPEN" },
      {
        kind: "PREREQUISITES_MISSING",
        courseIds: [courseId("ADVANCED-201")],
      },
      { kind: "ALREADY_ENROLLED" },
      { kind: "COURSE_FULL" },
    ]);
  });
});
~~~

The test fixture never reads the machine's current clock. Because `DateOnly` is passed into the policy, tests run deterministically on any day without fake timers.

## 7. Testing Value Object Invariants

~~~ts
import { describe, expect, it } from "vitest";
import { DateOnly } from "../../src/domain/date-only";
import { EnrollmentWindow } from "../../src/domain/enrollment-window";
import { SeatCapacity } from "../../src/domain/seat-capacity";

describe("domain value objects", () => {
  it("accepts a valid leap day", () => {
    expect(DateOnly.parse("2024-02-29").value).toBe("2024-02-29");
  });

  it("rejects a nonexistent calendar date", () => {
    expect(() => DateOnly.parse("2026-02-29"))
      .toThrow("INVALID_CALENDAR_DATE");
  });

  it("rejects a window whose opening date is after its closing date", () => {
    expect(() => EnrollmentWindow.create(
      DateOnly.parse("2026-07-01"),
      DateOnly.parse("2026-06-30"),
    )).toThrow("INVALID_ENROLLMENT_WINDOW");
  });

  it("rejects negative or non-integer capacities", () => {
    expect(() => SeatCapacity.create(-1, 0))
      .toThrow("INVALID_SEAT_CAPACITY");
    expect(() => SeatCapacity.create(10, 1.5))
      .toThrow("INVALID_SEAT_CAPACITY");
  });
});
~~~

These tests protect the invariants of the value objects. Policy tests can therefore assume valid constructed objects, keeping each policy test focused on a single business reason.

## 8. Using Tests to Verify Purity and Determinism

A well-designed domain policy typically:

- Returns the same result for the same input.
- Never reads the system clock, environment variables, database, or network.
- Never mutates prerequisite or completed-course arrays passed in by callers.
- Does not depend on the order of completed courses.
- Never mutates shared state across evaluations.

You can add a test like:

~~~ts
const purePolicy = new EnrollmentEligibilityPolicy();

it("does not mutate input data and produces deterministic results", () => {
  const input = makeInput();
  const before = [...input.course.prerequisiteCourseIds];
  const first = purePolicy.evaluate(input);
  const second = purePolicy.evaluate(input);

  expect(first).toEqual(second);
  expect(input.course.prerequisiteCourseIds).toEqual(before);
});
~~~

You do not need to mock every dependency for a pure policy. If a test has to mock a clock, repository, HTTP client, and framework just to evaluate a domain decision, logic may be placed in the wrong layer or the policy may be performing I/O.

## 9. Do Not Confuse Policy Tests with Concurrency Control

A policy receives a snapshot showing one remaining seat and returns `eligible: true`. Two requests can read that same snapshot almost simultaneously and both be deemed eligible. A policy unit test cannot prove that the system creates only one final enrollment.

The write adapter must enforce the invariant with an appropriate transaction, atomic update, or database constraint. Illustrative SQL example:

~~~sql
UPDATE courses
SET enrolled_count = enrolled_count + 1
WHERE id = $1
  AND status = 'published'
  AND enrolled_count < capacity
RETURNING id;
~~~

Within the same transaction, create the enrollment only if the update returns one row; otherwise, return a conflict/full result per contract. If the policy also depends on time, prerequisites, or other mutable state, the transaction or use case must ensure consistent reads or re-verify required conditions before committing. A unique constraint protects against duplicate enrollments.

An integration test can create one remaining seat, send two concurrent requests, and verify that only one succeeds. Such a test uses a real database or adapter integration; it does not replace deterministic unit tests for the policy.

## 10. Common Mistakes When Testing Domain Services

| Mistake | Consequence | How to Improve |
| --- | --- | --- |
| Testing only valid cases | Misses boundary dates, full capacity, and missing prerequisites | Test immediately before, at, and immediately after thresholds |
| Using the real current date | Tests depend on when they run | Pass clock/date in the input |
| Mocking value objects | Fails to exercise real invariants | Construct real value objects |
| Testing internal method calls | Refactoring implementation breaks tests despite valid behavior | Assert observable outputs |
| Letting the policy query repositories | Unit tests must stand up infrastructure | Pass facts into the policy; keep I/O in application |
| Returning only a boolean | Hard to know rejection reasons or test individual conditions | Return a decision with typed blockers |
| Checking capacity and assuming writes are safe | Race conditions can overbook | Use atomic updates/transactions/constraints |
| Packing many conditions into one big test | Hard to tell which rule broke | Focus each test on one boundary, plus one combined test |

## 11. Test Suite Design Workflow

1. Write down the rules as explicit conditions, e.g., both opening and closing dates are inclusive.
2. Identify value object invariants and write dedicated tests for them.
3. Enumerate every policy blocker.
4. For each threshold, test immediately before, directly on, and immediately after the threshold.
5. Test conditions independently plus one case where multiple blockers appear together.
6. Verify policy purity: no input mutation, no hidden clock or infrastructure reads.
7. Verify in application use case tests that writes are skipped when the policy rejects.
8. Verify concurrency and persistence invariants with integration tests.

### Review Checklist

- Does the policy represent a rule spanning multiple domain concepts?
- Are inputs validated domain facts rather than HTTP DTOs?
- Is time passed in instead of reading a global clock?
- Are opening/closing dates, last seat, full capacity, and over-capacity tested?
- Are empty, complete, and missing prerequisite lists tested?
- Are duplicate enrollment and multiple blockers tested?
- Do tests use real value objects without mocking the domain model?
- Is the policy free of I/O and input mutation?
- Are write invariants protected atomically at the persistence boundary?

## 12. Practice Exercises

**Scenario A — Enrollment Window:** Product changes the rule so the closing date is no longer accepted. Which tests must change? Why should you still keep the test for the day immediately before the closing date?

**Scenario B — Prerequisites:** A course requires three prerequisites; the learner has completed two. Design a test confirming the policy returns the exact missing course ID rather than just `false`.

**Scenario C — Capacity:** Exactly one seat remains, and two concurrent requests arrive. Which policy test should you keep, and what integration test should you add?

**Hints:** (A) The closing date becomes a blocker, while the day before still proves the window remains open; (B) assert the exact missing ID list; (C) keep the snapshot test allowing one remaining seat, and add a concurrent database test confirming only one reservation succeeds.

## 13. Conclusion

Testing domain services and policies is most valuable when test data reflects **real rule boundaries**: opening/closing dates, the final seat, missing prerequisites, and already-enrolled status. Construct real value objects, pass time and facts into the policy, and assert typed decisions and blockers.

Keeping domain services pure makes tests fast, deterministic, and framework-independent. At the same time, never confuse a valid decision on a snapshot with concurrency-safe writes; persistence invariants still require transactions, atomic updates, or constraints along with corresponding integration tests.
