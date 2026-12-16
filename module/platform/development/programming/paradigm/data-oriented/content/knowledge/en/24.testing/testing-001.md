# Testing Transformations with Explicit Inputs and Outputs

One of the key benefits of **Data Oriented Programming (DOP)** is the ability to describe business behavior as **data transformations**: accepting an input value, applying published rules, and returning an output value. When dependencies are passed in as parameters instead of hidden in global variables, the system clock, a database, or UI state, testing usually becomes simpler: prepare the input, call the function, compare the result, and verify that the input was not unintentionally mutated.

In the **Testing** chapter, this lesson focuses on **testing transformations with explicit inputs and outputs**. We will build a learning-progress update operation, write tests runnable with Node.js, and then expand to data invariants, *property-based tests*, *metamorphic tests*, batch operations, I/O boundaries, and comparing results across two memory layouts. These techniques help keep contracts clear and reduce mutable state, while still allowing you to choose SoA, AoSoA, ECS, SIMD, or batch-processing pipelines when performance is needed.

> **Principle:** A good test must clearly state **what input is provided, what output is expected, and what conditions must remain unchanged**. "The function runs without error" does not prove the result is correct; "it does not mutate global variables" does not prove the function is pure; and testing a pure function does not replace testing data, storage, or concurrency boundaries.

## 1. From Implicit Operations to an Explicit Transformation Contract

Consider a progress-update function with many hidden dependencies:

```ts
// Intentionally HARD TO TEST example, not a recommended design.
async function completeLesson(lessonId: string): Promise<void> {
  const learnerId = currentSession.userId; // Global state
  const now = Date.now();                  // Real clock
  const row = await database.find(learnerId, lessonId);
  row.completed = true;                   // Directly mutates a shared object
  row.completedAtMs = now;
  await database.save(row);                // I/O inside logic
}
```

Testing this function requires setting up the session, clock, database, access permissions, and initial state; it is hard to reproduce failures if unexpected changes occur. Instead, we split the workflow into responsibilities:

```text
I/O layer: load state, authenticate identity, get current time
                           |
                           v
Transformation: decide(current, command, policy, nowMs)
                           |
                           v
Result: Success(nextState) or Failure(errorCode)
                           |
                           v
Orchestration layer: persist, publish, emit events, or return API error
```

The transformation function does not need to know whether the data comes from SQL, a JSON file, an ECS component, or an in-memory copy. For unit testing, we can construct input values directly in code and check the output **without calling real services**.

**Explicit inputs** do not have to be a single parameter: state, command, configuration, time, exchange rate, or random seed can all be separate parameters. **Explicit outputs** can be a new value, an error code, a list of changes (*patch*), or an event plan; what matters is not hiding business decisions inside hard-to-observe side effects.

## 2. Designing the Transformation and Contract Before Writing Tests

We choose a small problem: updating study time and completion status for a lesson. For the tests to have an independent standard, we publish the rules before implementing.

| Component | Valid Type/Domain | Rule |
|---|---|---|
| `current.lessonId` | Non-empty string | Lesson identity, not changed by the update. |
| `current.secondsSpent` | Non-negative safe integer | Accumulated study time, in seconds. |
| `current.status` | `not_started`, `in_progress`, `completed` | Status does not regress automatically to an earlier level. |
| `command.addedSeconds` | Non-negative safe integer | Time added; never subtracted implicitly. |
| `command.finishLesson` | Boolean | When `true`, the resulting status is `completed`. |
| `policy.maxSeconds` | Non-negative safe integer | Maximum limit for total time. |
| Success result | `ok`, `value`, `changed` | `value` is the new state; does not mutate `current`. |
| Failure result | `ok: false`, `error` | No changes published; error is represented explicitly. |

The agreed invariants:

1. `not_started` must be accompanied by `secondsSpent === 0`; adding positive time transitions status to `in_progress` if not yet completed.
2. `completed` never reverts automatically to `in_progress` or `not_started`. In this example, learners can still accumulate more time after completion, such as when reviewing the lesson.
3. If `finishLesson === true`, the output status is `completed`, even when added time is 0.
4. Total time must be a safe integer and not exceed `policy.maxSeconds`; if exceeded, return `LIMIT_EXCEEDED`.
5. A command that makes no changes returns `changed: false` and may reuse the original input object under the **immutable input contract**.

There is no single business rule for every platform. Another example might forbid adding time after completion, or require incrementing a revision even when the command changes no fields. **Tests must derive from the chosen contract**, not from an implicit business assumption.

## 3. Input and Output Model for TypeScript

```ts
type ProgressStatus = "not_started" | "in_progress" | "completed";

type LessonProgress = Readonly<{
  lessonId: string;
  status: ProgressStatus;
  secondsSpent: number;
}>;

type StudyCommand = Readonly<{
  addedSeconds: number;
  finishLesson: boolean;
}>;

type StudyPolicy = Readonly<{
  maxSeconds: number;
}>;

type UpdateResult =
  | Readonly<{ ok: true; value: LessonProgress; changed: boolean }>
  | Readonly<{
      ok: false;
      error: "INVALID_INPUT" | "LIMIT_EXCEEDED";
    }>;

// Conceptual contract:
// transitionProgress(current, command, policy) -> UpdateResult
```

`Readonly<T>` helps TypeScript catch many unintended assignments during type checking, but **does not freeze objects at runtime** and does not automatically protect nested data. For data coming from JSON or external sources, types and value domains must still be validated at runtime. The transformation function must also ensure it does not mutate the input through another reference.

For a valid input, the transformation does not need the system clock or database. If `completedAtMs` needs to be recorded later, the orchestration layer can pass `nowMs` as a parameter and validate that it is a valid timestamp. **Calling `Date.now()` inside the function** would cause two calls with the same state and command to return different results for reasons the test cannot control.

## 4. Executable Example: `progress.mjs` Takes Only Data and Returns a Result

So learners can run the example without installing external frameworks, we use **JavaScript ES modules on Node.js 20+**. The object shapes match the TypeScript types above; input validation still runs at runtime.

```js
// progress.mjs
const STATUSES = new Set(["not_started", "in_progress", "completed"]);

function isNonnegativeSafeInteger(value) {
  return Number.isSafeInteger(value) && value >= 0;
}

/**
 * @returns {{ok:true,value:object,changed:boolean} |
 *           {ok:false,error:"INVALID_INPUT"|"LIMIT_EXCEEDED"}}
 */
export function transitionProgress(current, command, policy) {
  if (current === null || typeof current !== "object" ||
      command === null || typeof command !== "object" ||
      policy === null || typeof policy !== "object" ||
      typeof current.lessonId !== "string" ||
      !current.lessonId.trim() ||
      !STATUSES.has(current.status) ||
      !isNonnegativeSafeInteger(current.secondsSpent) ||
      !isNonnegativeSafeInteger(command.addedSeconds) ||
      typeof command.finishLesson !== "boolean" ||
      !isNonnegativeSafeInteger(policy.maxSeconds) ||
      current.secondsSpent > policy.maxSeconds ||
      (current.status === "not_started" && current.secondsSpent !== 0)) {
    return { ok: false, error: "INVALID_INPUT" };
  }

  const nextSeconds = current.secondsSpent + command.addedSeconds;
  if (!Number.isSafeInteger(nextSeconds) ||
      nextSeconds > policy.maxSeconds) {
    return { ok: false, error: "LIMIT_EXCEEDED" };
  }

  let nextStatus = current.status;
  if (command.finishLesson) {
    nextStatus = "completed";
  } else if (current.status === "not_started" &&
             command.addedSeconds > 0) {
    nextStatus = "in_progress";
  }

  if (nextSeconds === current.secondsSpent &&
      nextStatus === current.status) {
    return { ok: true, value: current, changed: false };
  }

  const next = Object.freeze({
    lessonId: current.lessonId,
    status: nextStatus,
    secondsSpent: nextSeconds
  });
  return { ok: true, value: next, changed: true };
}
```

**The transformation accesses no external state:** the same `current`, `command`, and `policy` produce the same result according to the published arithmetic rules. With inputs kept immutable, returning the same reference in the *no-op* case is intentional; tests must verify that the input value **is not mutated**.

`Object.freeze(next)` in the example adds a runtime guard for a result object that only has primitive fields. It is a **shallow freeze**, not a deep-immutability solution for arbitrary object graphs. The function also does not silently coerce the string `"30"` into the number 30: wrong-type inputs return a specific error so the API layer can decide how to respond.

## 5. Building a Test Case Table from the Contract Instead of from Code

We can design tests **before writing the function** using a *decision table*:

| Initial State | Command | Limit | Expected Result |
|---|---|---:|---|
| `not_started`, 0 seconds | `+30`, not finish | 3600 | `in_progress`, 30 seconds, `changed=true` |
| `in_progress`, 120 seconds | `+60`, not finish | 3600 | `in_progress`, 180 seconds |
| `in_progress`, 120 seconds | `+0`, finish | 3600 | `completed`, 120 seconds |
| `completed`, 120 seconds | `+10`, not finish | 3600 | `completed`, 130 seconds |
| `in_progress`, 120 seconds | `+0`, not finish | 3600 | Unchanged; `changed=false` |
| `not_started`, 10 seconds | Any command | 3600 | `INVALID_INPUT` per initial state invariant |
| `in_progress`, 3599 seconds | `+2`, not finish | 3600 | `LIMIT_EXCEEDED`, no updated state returned |
| `in_progress`, 120 seconds | `-1` or `NaN` | 3600 | `INVALID_INPUT` |
| Any valid | Command `finishLesson: "yes"` | 3600 | `INVALID_INPUT`, no coercion |

What matters is that **expected output is determined independently of how the function is written**. If you write `expected = transitionProgress(input, command, policy)` inside the test and compare it against another call, the test only proves repeatability, not the business rules.

A test can compare the entire object instead of only `secondsSpent`. If it only checks one field, bugs that accidentally replace `lessonId`, change `status`, or return the wrong `changed` flag can slip through. At the same time, for transformations with many unrelated fields, tests should verify **which fields must remain unchanged**.

## 6. Writing Unit Tests Runnable with `node:test`

Create `progress.test.mjs` next to `progress.mjs`. The code below uses `node:test` and `node:assert/strict` built into Node.js 20+, requiring no third-party framework.

```js
// progress.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { transitionProgress } from "./progress.mjs";

const policy = Object.freeze({ maxSeconds: 3600 });

test("explicit inputs -> exact output", () => {
  const current = Object.freeze({
    lessonId: "DOP-01", status: "in_progress", secondsSpent: 120
  });
  const command = Object.freeze({ addedSeconds: 60, finishLesson: false });

  const result = transitionProgress(current, command, policy);
  assert.deepStrictEqual(result, {
    ok: true,
    value: {
      lessonId: "DOP-01", status: "in_progress", secondsSpent: 180
    },
    changed: true
  });

  // Input and command are not mutated by the function.
  assert.deepStrictEqual(current, {
    lessonId: "DOP-01", status: "in_progress", secondsSpent: 120
  });
  assert.deepStrictEqual(command, {
    addedSeconds: 60, finishLesson: false
  });
});

test("starting study transitions not_started -> in_progress", () => {
  const current = {
    lessonId: "DOP-01", status: "not_started", secondsSpent: 0
  };
  assert.deepStrictEqual(
    transitionProgress(current, { addedSeconds: 30, finishLesson: false }, policy),
    {
      ok: true,
      value: { lessonId: "DOP-01", status: "in_progress", secondsSpent: 30 },
      changed: true
    }
  );
});

test("completing a lesson does not require adding seconds", () => {
  const current = {
    lessonId: "DOP-01", status: "in_progress", secondsSpent: 120
  };
  const result = transitionProgress(
    current, { addedSeconds: 0, finishLesson: true }, policy
  );
  assert.equal(result.ok, true);
  assert.equal(result.value.status, "completed");
  assert.equal(result.value.secondsSpent, 120);
});

test("no-op command may reuse the original object", () => {
  const current = Object.freeze({
    lessonId: "DOP-01", status: "completed", secondsSpent: 120
  });
  const result = transitionProgress(
    current, { addedSeconds: 0, finishLesson: false }, policy
  );
  assert.equal(result.ok, true);
  assert.equal(result.changed, false);
  assert.strictEqual(result.value, current); // Same reference per contract.
});

test("rejects invalid values and exceeded limits", () => {
  const current = {
    lessonId: "DOP-01", status: "in_progress", secondsSpent: 3599
  };
  for (const bad of [-1, NaN, Infinity, 0.5, "2"]) {
    assert.deepStrictEqual(
      transitionProgress(current, { addedSeconds: bad, finishLesson: false }, policy),
      { ok: false, error: "INVALID_INPUT" }
    );
  }
  assert.deepStrictEqual(
    transitionProgress(current, { addedSeconds: 2, finishLesson: false }, policy),
    { ok: false, error: "LIMIT_EXCEEDED" }
  );
  assert.equal(current.secondsSpent, 3599); // Not partially mutated.
});

test("same input data yields equivalent results", () => {
  const current = {
    lessonId: "DOP-01", status: "not_started", secondsSpent: 0
  };
  const command = { addedSeconds: 10, finishLesson: false };
  assert.deepStrictEqual(
    transitionProgress(current, command, policy),
    transitionProgress(current, command, policy)
  );
});
```

Run in the directory containing the two files:

```text
node --test progress.test.mjs
```

In failure tests, we check the **error code**, not just expecting an arbitrary exception. That distinguishes malformed commands from valid commands that exceed a business limit. Database, permission, timeout, or serialization errors belong to the **orchestration/I/O layer**, and do not arise on their own from `transitionProgress()` in this example.

**Limitation of unit tests:** the cases above check a finite set of examples. They do not automatically prove that every numeric domain or every command sequence is correct. Therefore, beyond typical cases, we also need to test boundary values and general properties.

## 7. Testing Immutability and Not Mutating Inputs

New transformations are often used to replace designs that mutate objects in place. A common bug is a function that **returns a new object while accidentally mutating part of the old object**:

```ts
// Bug: mutates input even though the function returns a new object.
function wrongUpdate(current: { secondsSpent: number }, add: number) {
  current.secondsSpent += add;
  return { ...current };
}
```

A test that only checks whether the returned object has the right `secondsSpent` will miss this defect. To catch it, keep an **independent snapshot of the input before calling** and check that it did not change; for small data, `structuredClone()` can be used in tests when the structure supports it. `Object.freeze()` helps catch some writes to objects under strict mode, but it only shallow-freezes unless child objects are also frozen.

```js
const input = Object.freeze({
  lessonId: "DOP-01", status: "in_progress", secondsSpent: 10
});
const before = structuredClone(input);
transitionProgress(input, { addedSeconds: 5, finishLesson: false },
                   { maxSeconds: 100 });
assert.deepStrictEqual(input, before);
```

This is an illustrative snippet, assuming `assert` has already been imported as in the test file. For nested objects or `Map`, choose an appropriate snapshot/comparison approach; `Readonly<T>` or shallow freeze may not catch mutations made through a deep **alias**.

In DOP, **input immutability** is part of the agreement. However, some high-performance kernels are allowed to **write into a caller-supplied output buffer**. In that case, the contract is not "no mutation", but "write only to the authorized destination region, do not mutate the source region, and do not access out of bounds". Tests must verify that exact contract rather than forcing every API to return a new object.

## 8. Boundary Value and Data Partition Testing

A common strategy is **equivalence partitioning**: group inputs expected to have the same behavior, then choose a representative and boundaries for each group.

| Test Domain | Cases Worth Testing | Reason |
|---|---|---|
| Added time | `0`, `1`, `maxSeconds - current.secondsSpent`, over by 1 second | Catch off-by-one bugs at addition and limit boundaries. |
| Numeric form | `-1`, `NaN`, `Infinity`, fractional numbers, string `"5"` | Prevent uncontracted coercion or rounding. |
| Numeric overflow | Near `Number.MAX_SAFE_INTEGER` then adding past it | Catch precision loss of JavaScript `number`. |
| Status | Three valid statuses and unknown strings | Preserve the state machine. |
| Input invariant | `not_started` with positive time | Detect inconsistent source state. |
| Finish flag | `true`, `false`, `undefined`, `"yes"` | Accept only valid booleans. |
| Identity | Empty string, whitespace-only string, normal ID | Keep business keys lookupable. |
| No-op command | `addedSeconds=0`, `finishLesson=false` | Avoid creating a different state just from calling the function. |

If policy allows at most 3,600 seconds, test **3,600 as valid and 3,601 as invalid** from the same source state. If you only test "a very large value", it is easy to miss `>=` instead of `>` or confusing inclusive/exclusive bounds.

For floating-point numbers (`float`/`double`) or SIMD reductions, add cases for rounding error, `-0`, `NaN`, `Infinity`, precision loss in addition, and order sensitivity. Monetary data or critical counters may require integers/decimals rather than arbitrary approximate comparisons.

## 9. Property-Based Testing: Checking Laws Across Many Inputs

**Property-based testing** does not merely list a few fixed examples, but describes things that **must always hold** across a generated data domain. Suitable properties for the progress update include:

1. **Time never decreases:** for valid succeeding commands, `next.secondsSpent >= current.secondsSpent`.
2. **Status never regresses:** `not_started → in_progress → completed`; there is no path back to an earlier status.
3. **Identity preserved:** `next.lessonId === current.lessonId`.
4. **Input not mutated:** the initial state object keeps its value.
5. **Deterministic:** the same three immutable inputs yield equal result values.
6. **Respects limit:** `next.secondsSpent <= policy.maxSeconds`.

An example loop checking many **deterministic** combinations, without adding libraries:

```js
// This block can be added to progress.test.mjs.
test("property: time and status never regress", () => {
  const rank = { not_started: 0, in_progress: 1, completed: 2 };
  const statuses = ["not_started", "in_progress", "completed"];

  for (const status of statuses) {
    for (const start of [0, 1, 100, 250]) {
      if (status === "not_started" && start !== 0) continue;
      const initial = { lessonId: "DOP-01", status, secondsSpent: start };
      for (const add of [0, 1, 5, 100]) {
        for (const finishLesson of [false, true]) {
          const result = transitionProgress(
            initial, { addedSeconds: add, finishLesson },
            { maxSeconds: 1000 }
          );
          assert.equal(result.ok, true);
          assert.equal(result.value.lessonId, initial.lessonId);
          assert.ok(result.value.secondsSpent >= initial.secondsSpent);
          assert.ok(result.value.secondsSpent <= 1000);
          assert.ok(rank[result.value.status] >= rank[initial.status]);
        }
      }
    }
  }
});
```

The example above only scans **a finite set of combinations**, not a full random generator. Property-based libraries can generate values across diverse distributions, **shrink** failing cases to the smallest input, and save the seed for replay. If using random generation, control the **seed**, run count, data domain, and how failures are recorded; do not let tests become flaky because `Math.random()` changes constantly without logging the generation source.

**Warning:** a property that is too weak can let many buggy implementations pass. For example, "total time does not decrease" still passes if the function always adds double! You must combine properties with **concrete examples that have explicit expected outputs** and independent rules.

## 10. Metamorphic Testing: Comparing Relations Across Multiple Transformations

Sometimes it is hard to know the exact result for a very large input, but you can know **the relation that must hold** between different ways of executing. That is *metamorphic testing*.

In the progress example, when only **adding seconds** (`finishLesson=false`) and the total does not exceed the limit, adding `a + b` in one command must produce the same final state as adding `a` then adding `b`. This holds only because the current contract does not emit events depending on call count, does not read the clock, and has no per-step rules.

```js
test("splitting time into two commands does not change final state", () => {
  const maxSeconds = 1000;
  const policy = { maxSeconds };

  for (const status of ["not_started", "in_progress", "completed"]) {
    const secondsSpent = status === "not_started" ? 0 : 10;
    const initial = { lessonId: "DOP-01", status, secondsSpent };

    for (const a of [0, 1, 7, 100]) {
      for (const b of [0, 2, 5, 80]) {
        const once = transitionProgress(
          initial, { addedSeconds: a + b, finishLesson: false }, policy
        );
        const first = transitionProgress(
          initial, { addedSeconds: a, finishLesson: false }, policy
        );
        assert.equal(first.ok, true);
        const twice = transitionProgress(
          first.value, { addedSeconds: b, finishLesson: false }, policy
        );
        assert.equal(once.ok, true);
        assert.equal(twice.ok, true);
        assert.deepStrictEqual(twice.value, once.value);
      }
    }
  }
});
```

**Do not apply a metamorphic relation that violates the contract.** If `finishLesson=true` emits a unique event, or a transaction fee is charged per command, splitting `a+b` into two commands may differ from one command. If floating-point arithmetic changes addition order, results may also differ in low bits; in that case, use an appropriate error rule or a well-defined accumulation order.

Other relations worth testing include: **filtering then sorting must not drop elements**, **the sum of batches equals the sum of the whole set** (when there are no duplicates and the numeric domain is valid), and **results from a SoA layout must be equivalent to results from AoS** on the same logical data.

## 11. Testing Multiple Records and Batch Atomicity

An application often applies a batch of changes instead of a single lesson. We can separate **per-record transformation** from **batch application policy**. With an all-or-nothing model, one strategy is to create a working copy of the Map, apply each command to the copy, and return the new Map only if all commands succeed.

```js
// Add to progress.mjs.
export function applyBatch(currentByLesson, commands, policy) {
  if (!(currentByLesson instanceof Map) || !Array.isArray(commands)) {
    return { ok: false, error: "INVALID_INPUT" };
  }

  const draft = new Map(currentByLesson); // Copy outer structure.
  for (const command of commands) {
    const previous = draft.get(command?.lessonId);
    if (previous === undefined) {
      return { ok: false, error: "NOT_FOUND" };
    }
    const result = transitionProgress(previous, command, policy);
    if (!result.ok) {
      return { ok: false, error: result.error };
    }
    draft.set(command.lessonId, result.value);
  }

  return { ok: true, value: draft };
}
```

Here `transitionProgress` only reads `addedSeconds` and `finishLesson`; the `lessonId` field of the batch command identifies the record to update. A command is allowed to appear multiple times for the same lesson: commands are applied **in order** in the working Map. This choice needs to be documented in the contract if the real system uses grouping or parallelization.

```js
// Add to progress.test.mjs:
// import { transitionProgress, applyBatch } from "./progress.mjs";
test("failed batch does not mutate source store", () => {
  const original = new Map([
    ["A", Object.freeze({ lessonId: "A", status: "in_progress",
                          secondsSpent: 10 })],
    ["B", Object.freeze({ lessonId: "B", status: "not_started",
                          secondsSpent: 0 })]
  ]);

  const result = applyBatch(original, [
    { lessonId: "A", addedSeconds: 20, finishLesson: false },
    { lessonId: "B", addedSeconds: 999, finishLesson: false }
  ], { maxSeconds: 100 });

  assert.deepStrictEqual(result, { ok: false, error: "LIMIT_EXCEEDED" });
  assert.equal(original.get("A").secondsSpent, 10);
  assert.equal(original.get("B").secondsSpent, 0);
});
```

**Note on the example:** `new Map()` copies the outer mapping table, but **shares the value objects**; this is safe here because `transitionProgress` does not mutate source objects. Returning a new `Map` still means the caller can mutate it after receiving it; the storage layer must define ownership/publication rules before sharing across multiple places.

This is **atomicity at the pure transformation result level**, not a database transaction or multithreaded atomicity. If the orchestration layer already wrote two commands to the database before the third command failed, returning an error code does not automatically roll back prior I/O. For durable state, you need transactions, optimistic concurrency, revisions, or an appropriate commit protocol.

## 12. Explicit Inputs/Outputs Enable Controlled Error Testing

A transformation does not only return success values. It can also return error data **as part of the contract**:

```text
transitionProgress(current, command, policy)
    |
    +--> { ok: true, value, changed }
    |
    +--> { ok: false, error: INVALID_INPUT }
    |
    +--> { ok: false, error: LIMIT_EXCEEDED }
```

With a result type discriminated by `ok`, TypeScript can use a **discriminated union** to force callers to check the branch before accessing `value`. This keeps business errors distinct from database, network, or programming errors. Unit tests should check **error codes and that data remains unmutated**, rather than just calling `assert.throws()` for every case.

An API can choose to throw an exception for wrong-type inputs and return a `Result` for business errors — both can be reasonable. What matters is a consistent, tested policy. Do not write tests that accept throwing, `null`, `{ok:false}`, or silently ignoring, and call that fault tolerance.

When a transformation has multiple steps, decide clearly whether **partial success** is allowed. For example, `applyBatch()` fails the whole batch and does not publish `draft`; a streaming pipeline might need to record each failing record to continue processing valid ones. Those are two different contracts and need two different test suites.

## 13. Separating Time, Randomness, and I/O Boundaries for Stable Tests

Hidden inputs often make tests unstable (*flaky*): real wall-clock time, uncontrolled randomness, global config, network ordering, file state, and databases. They can be **turned into data inputs** at the transformation layer:

```ts
type ExpiryInput = Readonly<{
  expiresAtMs: number;
  nowMs: number;
}>;

function isExpired(input: ExpiryInput): boolean {
  if (!Number.isSafeInteger(input.expiresAtMs) ||
      !Number.isSafeInteger(input.nowMs)) {
    throw new Error("Invalid timestamp");
  }
  return input.nowMs >= input.expiresAtMs;
}

// Exact boundary testing, without waiting for the clock to tick:
console.assert(isExpired({ expiresAtMs: 1000, nowMs: 999 }) === false);
console.assert(isExpired({ expiresAtMs: 1000, nowMs: 1000 }) === true);
```

Similarly, a sampling transformation can accept a **seed** or the generated list of random values itself; an authorization decision can accept an already-authenticated `actor` and `permissions`; a currency conversion accepts an explicit `exchangeRate` instead of making a network call inside the calculation itself.

**Do not mock away all I/O operations in unit tests.** You still need dedicated tests for real load/save adapters, serialization/deserialization, schema migrations, transactions, retries, and authorization. What we want is **fast tests for decision logic** and **integration tests for boundaries with side effects**, not mocking everything and assuming the whole system works.

## 14. Golden Tests, Independent Oracles, and Regression Testing

A **test oracle** is the source that determines the expected output. For simple transformations, the oracle can be a rule table and hand calculation; for large pipelines, it can be a reference implementation, a specification in JSON fixtures, or a trusted system.

```json
{
  "name": "finish_without_extra_time",
  "input": {
    "current": { "lessonId": "DOP-01", "status": "in_progress", "secondsSpent": 120 },
    "command": { "addedSeconds": 0, "finishLesson": true },
    "policy": { "maxSeconds": 3600 }
  },
  "expected": {
    "ok": true,
    "value": { "lessonId": "DOP-01", "status": "completed", "secondsSpent": 120 },
    "changed": true
  }
}
```

**Golden fixtures** are especially useful when changing data structures from objects to SoA, switching implementation languages, or optimizing with SIMD: both old and new versions must pass the business-verified fixtures. But overly large snapshot tests carry a risk: developers may auto-update all expected outputs without reviewing semantic changes.

For an oracle to be truly independent, do not compute `expected` using the function under test or copy the buggy algorithm into an identical "reference" function. For small data, a slow-but-clear version or a hand-checked value table is usually more useful for verification.

In serialization, `decode(encode(x)) === x` is **not enough** to guarantee the right format: encoder and decoder could both use the wrong byte order. You need independent golden byte vectors and cross-language interoperability tests. The same principle applies to every data transformation with a boundary contract.

## 15. Equivalence Testing When Switching Between AoS, SoA, AoSoA, and ECS

In DOP, layout optimization must not change the meaning of data. A simulation can implement position updates in AoS and SoA:

```ts
type Particle = Readonly<{
  id: number;
  x: number;
  vx: number;
}>;

function moveAoS(source: readonly Particle[], dt: number): Particle[] {
  return source.map(p => ({ ...p, x: p.x + p.vx * dt }));
}

function moveSoA(
  x: Float32Array, vx: Float32Array, dt: number
): Float32Array {
  if (x.length !== vx.length) throw new Error("Column length mismatch");
  const result = new Float32Array(x.length);
  for (let i = 0; i < x.length; i++) {
    result[i] = x[i] + vx[i] * dt;
  }
  return result;
}
```

A test comparing two layouts must build **the same logical entities in the same order or with an explicit ID mapping**. For example:

```ts
const source: readonly Particle[] = [
  { id: 11, x: 1, vx: 2 },
  { id: 12, x: 4, vx: -1 }
];

const aos = moveAoS(source, 0.5);
const soa = moveSoA(
  Float32Array.from(source.map(p => p.x)),
  Float32Array.from(source.map(p => p.vx)),
  0.5
);

console.log(aos.map(p => p.x)); // [2, 3.5]
console.log([...soa]);          // [2, 3.5]
```

**Do not use this case to claim all float results are strictly equal.** Addition/multiplication with `Float32Array` stores results at `float32` precision, while JavaScript `number` normally computes in binary64. With other values, the two layouts may differ slightly due to rounding. If the contract allows error, test with published absolute/relative tolerances; if bitwise equality is required, choose matching representations and evaluation order.

When using **AoSoA**, test lengths not divisible by the block size to catch reading/writing **invalid lanes**. With **ECS**, an entity may lack `Velocity` and not belong to the Movement System query; compare by **entity ID**, not only by array slot. If entities are removed via swap-and-pop, tests must check that the entity → position mapping is updated, avoiding assigning one entity's coordinates to another.

If a kernel is vectorized with **SIMD**, tests need to cover loop-carried dependencies, aliasing, tail lanes, masks, duplicate-index scatters, and reduction error. SIMD is valid only when the computations are reorganized **equivalently under the contract**, not because loop indices look simple.

## 16. Differential Testing Between a Simple Version and an Optimized Version

When a pipeline already has a correct-but-slow version, you can keep a simple **reference implementation** as a temporary oracle to compare against the optimized version:

```text
Validated input
          |
          +--> Reference transform (easy to understand, may be slow)
          |
          +--> Optimized transform (batch/SoA/SIMD)
                          |
                          v
           Compare results by same schema/ID/unit
                          |
                          v
           Report error if difference exceeds tolerance
```

This is **differential testing**. You can run both on diverse small datasets in CI, or use shadow calculations on a small fraction of production traffic if double side effects are prevented. A reference pipeline can still have bugs; hence you need independent golden fixtures and general invariants, not relying solely on two implementations matching.

To avoid false comparison mismatches due to representation, normalize first: sort by ID if order is not part of the contract; compare consistent time units; distinguish missing from `null`; check element counts and duplicate keys; and do not silently drop elements the optimized version has not handled.

In batch calculations, verify that **splitting data into multiple batches and merging results** does not alter statistics, provided partitioning is accurate, non-overlapping, and the merge operation is suitable. For `COUNT DISTINCT`, you cannot simply sum distinct counts from each batch; you must merge ID sets or use a properly designed distinct algorithm.

## 17. Testing Performance Separately from Correctness

A pure transformation makes it easy to generate repeatable benchmark data, but **functional tests and benchmarks have different goals**:

| Check Type | Primary Question | How to Measure/Verify |
|---|---|---|
| Unit test | Is the result right for a specific input? | `assert` against expected output and error codes. |
| Property/metamorphic | Do invariants/relations hold across many inputs? | Data generation, fixed seed, property verification. |
| Integration test | Do parser/DB/API/queue wire correctly to the transform? | Real tasks or controlled integration environment. |
| Concurrency test | Do multiple readers/writers see consistent snapshots with no lost updates? | Schedules, versioning, appropriate race-detection tools. |
| Benchmark | How much time, memory, and I/O does execution take? | Warm-up, multiple runs, latency distribution, profiling. |

**Do not use a very fast unit test to conclude that code is fast.** A `map/filter/reduce` chain and a `for` loop may produce the same result, yet differ in passes and allocations; conversely, a version with fewer allocations is not necessarily faster if it increases cache misses or blocks vectorization.

When evaluating AoS/SoA, ECS, SIMD, or batch processing, measure **the cost of layout conversion, buffer allocation, queries, result serialization, and GC**, not just an arithmetic kernel in the middle of the pipeline. On JVM or Node.js, account for warm-up/JIT, representative data, multiple runs, and the difference between median and p95/p99.

Correctness is a **prerequisite** for benchmarking: never accept a faster result obtained by skipping business checks, dropping trailing elements that do not fill a lane, or miscomputing totals. A functional test can run on every commit; more expensive benchmarks usually run in a dedicated CI schedule or when hot paths change.

## 18. Common Misconceptions

| Misconception | What Must Be Understood Correctly |
|---|---|
| "A function with parameters is already pure." | It can still read globals, call `Date.now()`, or mutate input objects. |
| "Asserting the return value is enough." | You must verify inputs were not mutated and preserved fields/invariants remain intact. |
| "Unit testing a few happy paths is enough." | Boundary values, invalid inputs, state machines, and no-ops often hide bugs. |
| "Any failing test just needs to throw." | Check the exact error type/code per contract; business errors and infrastructure errors differ. |
| "Property-based tests prove correctness on their own." | Properties may be too weak; generators can miss critical domains. |
| "Same input giving same output proves the algorithm is right." | A function always returning 0 is deterministic too, yet business-wrong. |
| "Returning a new object is always immutable." | The function may have mutated input or shared mutable nested objects. |
| "If a batch returns an error, the DB rolled back automatically." | Local value rollback differs from external I/O transactions. |
| "Two layouts must have equal arrays at each slot." | With ECS, compare by entity ID; physical order can differ. |
| "Float32 and number can always be compared bitwise." | Precision and evaluation order may differ; choose tolerance per contract. |

## 19. Checklist for Testing a DOP Transformation

1. **State inputs explicitly:** which state, command, config, time, permissions, and data participate in the decision?
2. **State outputs explicitly:** which new value, change flag, error code, or decision is returned? Are any side effects allowed?
3. **Define valid domains:** types, units, numeric bounds, identity keys, missing/null states, schema versions.
4. **List invariants:** unchanged fields, monotonicity, alignment across columns, and relationships among values.
5. **Build a test case table:** happy paths, no-ops, lower/upper bounds, malformed data, and branch-specific errors.
6. **Verify no input mutation:** freeze/snapshot deeply at the appropriate level and check shared references.
7. **Add property/metamorphic tests:** use reasonable seeds/domains and keep independent test cases as an oracle.
8. **Test batches:** command ordering, duplicate data, local rollback, partitioning, and result merging.
9. **Separate I/O tests:** storage, serialization, permissions, clock, retries, and transactions need dedicated integration tests.
10. **Verify optimized layouts:** AoS, SoA, AoSoA, ECS, SIMD on the same logical data, matching IDs/tails/masks and arithmetic.
11. **Measure after correctness:** benchmark allocations, throughput, p95/p99, cache, and end-to-end latency, without guessing from source code.
12. **Keep tests readable:** case names state the contract; failures report input, expected, actual, and how to reproduce.

## 20. Practice Exercises

A learning platform is about to switch progress storage from an array of objects in the API to SoA columns for a batch processor. Business rules include adding study seconds, transitioning status, marking completion, and aggregating completed lessons per learner.

1. **Design a pure function:** write the contract for `transitionProgress(current, command, policy)` allowing a single-lesson update. Specify all data domains, output values, and error codes; explain why the DB and clock should not be called inside the calculation.
2. **Build a test table:** create at least 10 cases covering normal values, no-ops, `not_started` with positive seconds, exceeding limits, string instead of number, and invalid transitions from `completed` if disallowed by business rules.
3. **Test mutation:** intentionally write a version that directly mutates `current`; write a test that detects that even though the output has the right values, the input was changed.
4. **Property testing:** design a valid state generator; verify non-decreasing seconds, non-regressing status, preserved ID, and results within limits. How should seeds and minimized failing cases be recorded and stored?
5. **Metamorphic testing:** compare one `+a+b` command with two commands `+a`, `+b`. List conditions for this relation to hold, and cases with fees, events, or floats where it does not hold.
6. **Batch:** design `applyBatch()` so that when one command fails, no updates are published; distinguish transformation rollback from database transactions.
7. **SoA/AoSoA:** create two implementations of the same update and compare results by entity ID. What must be tested at the tail block, when removing via swap-and-pop, and when columns have mismatched lengths?
8. **System testing:** beyond unit tests for transformations, propose integration tests for JSON reading/writing, schema versions, event retries, duplicate handling, and learner data access permissions.
9. **Performance optimization:** after all functional tests pass, plan a benchmark of the object and SoA versions at sizes of 1,000, 100,000, and 1,000,000 records, including allocation cost, GC, and end-to-end latency.

**Takeaway:** **A transformation with explicit inputs and outputs is a powerful testing unit in DOP.** Start from the data contract, determine results and invariants independently of code, test both valid and invalid cases, verify no input mutation, and use property/metamorphic tests to cover general laws. When changing layouts to AoS/SoA/AoSoA, or applying ECS, batching, or SIMD, compare results by logical data first; optimization only makes sense when the contract remains intact and performance has been measured.
