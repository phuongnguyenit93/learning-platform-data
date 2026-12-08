# Expected Failures, Exceptions, and Choosing How to Represent Failure

A learner tries to enroll in a course, but the class is full. Is that a program bug? A service sends a network request and times out. Should it retry? A function dividing two numbers receives a denominator of 0. Should it return `None`, return a `Result` object, or raise an exception? If an application catches every exception and merely prints "An error occurred," has the problem really been handled?

**Not every failure carries the same meaning.** A full class is a completely normal business outcome. A dropped connection may be a transient infrastructure fault. An out-of-bounds array index may be a programming bug. Each situation requires a different **handling contract**: how it is represented, which layer is responsible for recovery, what information must be preserved, and when to stop.

Within the **Programming Foundations** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** module, this lesson connects control flow, data types, program correctness, and complexity to scenarios from **operating systems, networking, APIs, and databases**. Python 3 is used as the illustrative language, while the design principles apply more broadly.

After this lesson, you will be able to:

1. Classify **expected failures**, precondition violations, programming bugs, and environmental incidents.
2. Choose among **return values**, `None`, sentinels, status codes, `Result`, and **exceptions**.
3. Use `try/except/else/finally` with narrow scope, preserving causes and avoiding swallowed errors.
4. Design structured, testable errors that are safe to expose over APIs.
5. Decide when to **retry**, **roll back**, **inform the user**, **log**, or **propagate upward**.
6. Specify and test failure paths as part of the **specification**, not as an afterthought.

## 1. Failure Is Part of a Program's Specification

A function is often introduced only by its inputs and return value:

~~~python
def average(values: list[float]) -> float:
    return sum(values) / len(values)
~~~

The function works on non-empty lists of appropriate numbers. Yet on `[]`, the denominator is 0 and Python raises `ZeroDivisionError`. The key question is: **does the function have a complete contract yet?**

A practical contract should state:

- **Preconditions:** which inputs are accepted?
- **Success output:** what type is returned, and which properties hold?
- **Expected failure outcomes:** e.g., empty data, not found, unauthorized, no capacity.
- **Abnormal errors:** which cases may propagate as exceptions?
- **Side effects:** was data written, a transaction committed, or a resource opened?
- **Behavior on cancel/timeout:** does it stop, roll back, release resources, and report the right state?

For example, you could specify explicitly:

> `average(values)` accepts only non-empty lists containing finite numbers; returns the arithmetic mean. If the list is empty, report an input error instead of defaulting the average to 0.

Or another API might define: "With no data, return a `NO_DATA` result." Both can be valid **if consistent with callers' needs**.

### 1.1. "Error" and "No Result" Are Not the Same

Consider a lesson lookup function:

~~~text
find_lesson("L-101")
    -> found a lesson
    -> lesson does not exist
    -> cannot reach the database
    -> internal data has invalid structure
~~~

These outcomes should not be collapsed into a single empty value if callers must react differently. **Not found** can be a normal query outcome; **cannot reach database** means we do not yet know whether the lesson exists.

If both collapse to `None`, the app might wrongly tell users "Lesson does not exist" while the database is actually down.

## 2. Classifying Errors by Cause and Recoverability

A helpful classification:

| Category | Example | Meaning | Typical handling |
| --- | --- | --- | --- |
| **Unsuccessful business outcome** | Class full, prerequisites unmet | Valid conditions, yet business goal not achieved | Return structured reason; let user choose next step. |
| **Invalid input** | Malformed ID, score outside \([0,100]\) | Contract violated at input boundary | Reject and return actionable details to fix input. |
| **Not found** | Lesson ID does not exist | May be an ordinary lookup result | `None`, `Option`, or `NOT_FOUND` depending on API. |
| **State conflict** | Updating record based on stale version | Data changed between two steps | Return `CONFLICT`, reload data, possibly retry workflow. |
| **Transient infrastructure fault** | Timeout, connection drop, busy service | Not necessarily the user's fault | Bounded retry if safe; or report temporary unavailability. |
| **Resource exhaustion** | Out of memory/disk, file descriptor limit | Cannot proceed with current resources | Clean up or stop safely, alert operations. |
| **Programming bug / invariant violation** | Bad index, "impossible" state, type bug | Internal assumption broken | Preserve diagnostics, fix code; avoid hiding it. |

There is no absolute wall saying "expected errors always return values, unexpected errors always throw exceptions." A business workflow may use domain exceptions to represent expected outcomes, and a library may return `Result` for I/O errors. What matters is that **the contract is clear, callers can handle it, and information is not lost**.

### 2.1. Assessing Expectedness by Layer in the System

For the UI layer, `InvalidPassword` is an expected outcome to display to the user. For an internal function called after authentication succeeded, receiving a malformed password may be an **internal contract violation**.

For a file loader, "file missing" can be normal when checking optional settings, yet a critical error when starting a service whose config file is mandatory.

Therefore ask: **does this caller anticipate and know how to respond to that state?**

### 2.2. Separating Cause from Policy

"Network connection lost" is a **cause**. "Retry after 2 seconds" is a **handling policy**. Do not hardcode policy decisions into a low-level exception.

For instance, `TimeoutError` alone does not tell you:

- Is the operation safe to repeat?
- Did the server already process the request while the response was lost?
- Is there time remaining before the deadline?
- Which retry attempt is this?

Retry policies require context beyond the **error name**.

## 3. Designing Contracts: How Success and Failure Are Recognized

Consider course enrollment. A contract can be written as:

~~~text
ENROLL(course_id, learner_id)

Success:
  enrollment_id of the created enrollment.

Expected failures:
  COURSE_FULL
  PREREQUISITES_MISSING
  ALREADY_ENROLLED
  COURSE_CLOSED

Infrastructure failures:
  DATABASE_UNAVAILABLE
  DEADLINE_EXCEEDED

Contract violations:
  mistyped course_id/learner_id or corrupted internal invariants.
~~~

This design tells callers:

- When to display **"Course is full."**
- When to **allow retries**.
- When to **report a system error** instead of misreporting it as user error.

### 3.1. Guarantees About Side Effects

When a function reports an error, callers need to know whether data changed:

- **No changes:** safe to try an alternative without undoing anything.
- **Partial changes:** must roll back, reconcile, or compensate.
- **Unknown state:** e.g., timeout after sending a write request—the server operation may have succeeded.

A sound design never assumes **"got an error" = "nothing happened."** This is vital for DB transactions, payments, permissions, and distributed messages.

### 3.2. Termination and Postconditions

In correctness reasoning, a function can:

- Return a success result.
- Return a specified failure outcome.
- Raise an exception per contract.
- Fail to terminate if stuck waiting indefinitely.

**Merely catching exceptions after they happen** does not guarantee every network call or loop finishes. You need timeouts, cancellation, or explicit progress assumptions for total correctness.

## 4. Approach 1 — Returning a Special Value: `None` or a Sentinel

When **having no result** is normal, returning `None` is straightforward:

~~~python
def find_first_even(values: list[int]) -> int | None:
    for value in values:
        if value % 2 == 0:
            return value
    return None


assert find_first_even([1, 7, 4, 9]) == 4
assert find_first_even([1, 3, 7]) is None
~~~

Callers handle it directly:

~~~python
result = find_first_even([1, 3, 7])
if result is None:
    print("No even number found")
else:
    print("Even number:", result)
~~~

The key condition is that **`None` must not be a valid success value** of the function. If the found item itself could be `None`, returning `None` to signal "not found" becomes ambiguous.

### 4.1. When `None` Lacks Enough Information

Suppose:

~~~python
def fetch_course(course_id):
    ...
    return None
~~~

The caller cannot tell whether `None` means:

1. The course does not exist.
2. The user lacks permission to view it.
3. The service timed out.
4. The data was corrupted.

If those cases require different handling, use a **richer error code / result type** or let infrastructure exceptions propagate.

### 4.2. Dedicated Sentinel When `None` Is Valid Data

~~~python
MISSING = object()

def read_optional_field(payload: dict, key: str):
    return payload.get(key, MISSING)


payload = {"nickname": None}

assert read_optional_field(payload, "nickname") is None
assert read_optional_field(payload, "timezone") is MISSING
~~~

Here:

- `None` means the key **was provided with null**.
- `MISSING` means the key **was omitted**.

This illustrates **representing enough data states**, avoiding conflating "missing" with "empty."

**Limitation:** an `object()` sentinel only has identity inside the current process; when serializing via JSON, represent states via an explicit schema.

### 4.3. Do Not Use Valid Values as Error Codes

An array index search can return `-1` for not found because valid indices are \(0,\ldots,n-1\). Yet if another API accepts negative indices as data, using `-1` becomes ambiguous.

Likewise, never return `0` to mean "summation failed" if a valid sum can be 0.

## 5. Approach 2 — Success Flags, Status Codes, and Named Results

Instead of a sentinel, an API can return a **status–data pair**:

~~~python
def safe_divide(a: float, b: float) -> tuple[bool, float | None]:
    if b == 0:
        return False, None
    return True, a / b


ok, value = safe_divide(12, 3)
assert ok is True and value == 4

ok, value = safe_divide(12, 0)
assert ok is False and value is None
~~~

Advantage: callers see an explicit **success/failure** indicator. However, when multiple errors exist, `False` does not tell **why**.

We could extend it to:

~~~text
(success, value, error_code)
~~~

Yet that allows invalid combinations like `success=True` with `error_code="FAILED"`, or `success=False` while `value` holds something plausible. Most languages will not stop programmers from constructing contradictory combinations with arbitrary tuples.

### 5.1. Enums for Finite Statuses

~~~python
from enum import Enum


class EnrollmentProblem(Enum):
    COURSE_FULL = "course_full"
    COURSE_CLOSED = "course_closed"
    PREREQUISITES_MISSING = "prerequisites_missing"


def check_enrollment(
    course_open: bool,
    seats: int,
    prerequisites_met: bool,
) -> EnrollmentProblem | None:
    if not course_open:
        return EnrollmentProblem.COURSE_CLOSED
    if not prerequisites_met:
        return EnrollmentProblem.PREREQUISITES_MISSING
    if seats <= 0:
        return EnrollmentProblem.COURSE_FULL
    return None


assert check_enrollment(True, 0, True) is EnrollmentProblem.COURSE_FULL
assert check_enrollment(True, 3, True) is None
~~~

Here the function **only checks** eligibility. `None` means **no problem**, while `EnrollmentProblem` carries one of three failure reasons. That specification fits a checking predicate; for a function **actually creating an enrollment**, you also need to represent **the ID of the created result**.

## 6. Approach 3 — Exceptions: Diverting Control Flow Off the Happy Path

An **exception** signals a situation where the current execution path cannot proceed as expected. When raised, the runtime searches for a **matching handler** in the current call scope or outer call scopes.

~~~python
def reciprocal(x: float) -> float:
    if x == 0:
        raise ValueError("Cannot take reciprocal of 0")
    return 1 / x


try:
    value = reciprocal(0)
except ValueError as exc:
    print("Invalid input:", exc)
~~~

Here, `reciprocal(0)` does not return a normal value. It raises `ValueError`; the `except ValueError` branch catches it and decides what to do next.

### 6.1. An Exception Does Not Automatically Mean the Program Crashed

An exception can:

- Be caught and turned into **a failure result**.
- Be caught and trigger a **retry** or fallback.
- Be logged and **re-raised** to an outer layer.
- Go uncaught, causing the task or program to terminate abnormally according to the runtime environment.

Hence an exception is a **signaling and control-flow mechanism**; it does not dictate business policy by itself.

### 6.2. When Exceptions Are Usually Appropriate

Exceptions work well when:

- A function cannot deliver a value under its **normal contract**.
- A low-level library fails and only higher call layers know how to recover.
- **Root cause and tracebacks** must be preserved for diagnosis.
- A rare or abnormal failure requires unwinding multiple call levels cleanly.

However, a frequent "not found" lookup may read more cleanly returning `None` or `Option` rather than catching an exception every time, depending on library interface and application style.

## 7. `try`, `except`, `else`, and `finally`

Python provides four key clauses:

~~~python
try:
    result = operation()
except ExpectedError as exc:
    handle_expected_failure(exc)
else:
    handle_success(result)
finally:
    release_resource()
~~~

This is a conceptual template; `ExpectedError` and the handler functions must be defined in a real program.

- `try`: block where exceptions may occur.
- `except`: catches the listed exception types if raised in `try`.
- `else`: runs only if `try` **completes normally, with no exception and no early exit**.
- `finally`: executes whenever leaving the `try` structure via language control flow—on success, exception, or `return`—except when a process is forcefully killed or the environment cannot run cleanup.

### 7.1. `else` Narrows the Scope of Exception Catching

~~~python
def parse_positive_integer(text: str) -> int:
    try:
        value = int(text)
    except ValueError as exc:
        raise ValueError("Requires a valid integer") from exc
    else:
        if value <= 0:
            raise ValueError("Requires a positive integer")
        return value


assert parse_positive_integer("12") == 12
~~~

If post-parse validation sat inside an overly broad `try`, a `ValueError` from **another** step could be mislabeled as "string is not an integer."

Principle: **catch exceptions only around the operation whose errors you actually intend to handle**.

### 7.2. `finally` Is for Cleanup, Not Hiding the Original Error

~~~python
resource = acquire_resource()
try:
    use_resource(resource)
finally:
    resource.close()
~~~

This pattern ensures the resource closes upon leaving the block. However, if `resource.close()` **itself raises an exception**, the cleanup error can complicate tracing the original failure.

Avoid writing `return` inside `finally`: it can **suppress a prior return value or propagating exception**. Use appropriate resource-management mechanisms and handle cleanup errors intentionally.

### 7.3. Context Managers Are Cleaner for Resources

~~~python
def first_line(path: str) -> str | None:
    with open(path, encoding="utf-8") as file:
        line = file.readline()
    if line == "":
        return None
    return line.rstrip("\n")
~~~

`with` coordinates releasing the resource under the **context manager contract**, even when code inside the block raises an exception. Opening the file can still fail before a resource exists to close.

Here, an empty file is represented by `None`. **File does not exist** still raises `FileNotFoundError`, letting callers distinguish "file exists with no lines" from "cannot open file."

## 8. Catching the Right Exception Type at the Right Layer

A common mistake is catching too broadly:

~~~python
try:
    process_enrollment()
except Exception:
    return None
~~~

This collapses very different causes into one `None` result:

- Ineligible learner.
- Unreachable DB.
- Wrong data type.
- Programming bug like `AttributeError` or `KeyError`.

If callers interpret `None` as "enrollment does not exist," the program is **swallowing errors and reporting false semantics**.

### 8.1. Catch Narrowly with Specific Action

~~~python
def load_document(path: str) -> str | None:
    try:
        with open(path, encoding="utf-8") as file:
            return file.read()
    except FileNotFoundError:
        return None
~~~

Contract: "file missing" is expected and mapped to `None`; other errors such as **permission denied**, I/O errors, or decoding errors are not silently folded into "missing file."

If the app needs a status for every file-read failure, design an **explicit result type** instead of catching everything and guessing the cause.

### 8.2. When Is `except Exception` Acceptable?

At the **outermost boundary** of a task, such as a worker processing a message, catching `Exception` can be used to:

1. Log the error with full traceback.
2. Perform needed rollbacks and resource cleanup.
3. Mark the task failed or route it to the system's error-handling mechanism.
4. Prevent one bad record from crashing the whole worker, if that is the designed policy.

Even broad catches must **take reliable action**, never silently ignore.

In Python, `except Exception` does not catch every `BaseException` subclass; signals like `KeyboardInterrupt` and `SystemExit` should generally not be intercepted by ordinary business error handlers.

### 8.3. Re-Raising to Preserve the Original Error

~~~python
try:
    perform_operation()
except DatabaseUnavailable:
    log_temporary_failure()
    raise
~~~

Bare `raise` inside an `except` block **re-raises the active exception**, preserving error context. Avoid mechanically writing `raise exc` when the goal is simply forwarding the cause without altering the traceback.

## 9. Custom Exceptions and Exception Chaining

An application can define domain-meaningful error types:

~~~python
class EnrollmentError(Exception):
    """Error within the course enrollment domain."""


class CourseFull(EnrollmentError):
    def __init__(self, course_id: str):
        self.course_id = course_id
        super().__init__(f"Course {course_id} is full")


class PrerequisitesMissing(EnrollmentError):
    def __init__(self, missing_lesson_ids: tuple[str, ...]):
        self.missing_lesson_ids = missing_lesson_ids
        super().__init__("Prerequisites not yet completed")
~~~

Benefits:

- Callers can catch **the exact error type**.
- Errors carry structured data, not just a vague string.
- All domain errors can be caught via base class `EnrollmentError` at a suitable boundary.

### 9.1. Do Not Branch on Substrings Inside Error Messages

Avoid:

~~~python
if "is full" in str(exc):
    ...
~~~

Messages change with localization, phrasing, or attached details. Use **exception classes** or a stable `code` field for control flow; keep `message` for descriptive text.

### 9.2. Preserving Root Causes with `raise ... from ...`

~~~python
class CourseStoreUnavailable(Exception):
    pass


def load_course(store, course_id: str):
    try:
        return store.read(course_id)
    except ConnectionError as exc:
        raise CourseStoreUnavailable(
            "Unable to read course data"
        ) from exc
~~~

The storage layer knows it was a connection error; the business layer reports **unable to read data**. `from exc` preserves **the causal chain** for diagnostics.

Do not convert **every** error from `store.read` into `CourseStoreUnavailable`. If an error came from invalid internal data or a developer calling the API wrong, turning it into "service unavailable" hides the real bug.

### 9.3. Error Types Should Be Stable; Messages Can Evolve

An error design might carry:

~~~text
code: "COURSE_FULL"
message: "Course is full"
context: {"course_id": "CS-101"}
retryable: false
~~~

`code` is a machine-processable identifier. `message` is for human readers. `context` should contain **only needed and permitted fields**. A `retryable` flag, if included, must reflect the **operation contract**, not merely the error class name.

## 10. Approach 4 — The `Result` Type: Success or Failure

A very explicit representation is a **sum type**: a result belongs to **exactly one of two variants**:

\[
Result(T,E)=Ok(T)\ \vert\ Err(E).
\]

- `Ok(T)` holds a success value of type \(T\).
- `Err(E)` holds failure information of type \(E\).

Languages like Rust include `Result` in their standard library. In Python, we can illustrate it with two dataclasses.

### 10.1. Minimal Implementation Example

~~~python
from dataclasses import dataclass
from enum import Enum


@dataclass(frozen=True)
class Ok:
    value: int


class DivideFailure(Enum):
    ZERO_DENOMINATOR = "zero_denominator"


@dataclass(frozen=True)
class Err:
    error: DivideFailure


def divide_integers(a: int, b: int) -> Ok | Err:
    """Exact integer division using floor division.

    Preconditions: a and b are integers per specification.
    """
    if b == 0:
        return Err(DivideFailure.ZERO_DENOMINATOR)
    return Ok(a // b)


result = divide_integers(17, 5)

if isinstance(result, Ok):
    assert result.value == 3
else:
    print("Cannot divide:", result.error.value)

assert divide_integers(17, 0) == Err(
    DivideFailure.ZERO_DENOMINATOR
)
~~~

This example uses **floor division `//`**, not floating-point division. For negative integers, Python rounds `//` toward **negative infinity**; if business rules require rounding toward 0, define and implement a different division function.

### 10.2. Why Does `Result` Make Error Handling Explicit?

When a function returns `Ok | Err`, callers are reminded that **success and failure are two distinct data shapes**. No overloaded `None`; no magic error numbers like `-1` to remember.

~~~python
result = divide_integers(20, 0)

match result:
    case Ok(value=value):
        print("Result:", value)
    case Err(error=error):
        print("Failure reason:", error.value)
~~~

`match` requires Python 3.10+. `Ok` and `Err` here are defined concretely with dataclasses. In a larger program with many result types, use **generic types** or a suitable library so you do not redefine the same wrappers for every value type.

### 10.3. `Result` Does Not Guarantee Every Error Becomes a Value

In the example above, `divide_integers("17", 5)` violates preconditions and can raise `TypeError`. Out-of-memory conditions, runtime faults, or third-party library bugs can still raise exceptions.

A `Result` type is useful when it **models failures within an expected contract**. There is no requirement to catch every environmental exception and stuff it into `Err`.

### 10.4. Strengths and Trade-Offs

**Strengths:**

- Failure paths appear directly in the **return type**.
- Easy to check all branches of a finite failure set.
- Easy to pass `Err` across steps without repeatedly raising/catching exceptions.
- Easy to write tests for every error code.

**Trade-offs:**

- Code can become more verbose due to branching at call sites.
- Allocates extra wrapper objects for `Ok` or `Err`.
- If a caller forgets to check, Python does not enforce exhaustiveness like stricter static type systems.
- Overusing `Result` on every tiny helper can hurt readability.

Choose `Result` when **failure is a primary data branch of the interface**, not out of dogma that it is always "better than exceptions."

## 11. `Option`, `Result`, and Exceptions: Three Distinct Semantics

| Representation | Shape | Best when | Watch out for |
| --- | --- | --- | --- |
| **`Option[T]` / `T | None`** | Has a value or lacks one | "Not found" is normal, no further reason needed | Never collapse network errors into "absent." |
| **`Result[T,E]`** | `Ok(T)` or `Err(E)` | Multiple expected failures need explicit handling | Must inspect and propagate errors intentionally. |
| **Exceptions** | Interrupts normal return path | Cannot complete normal work; higher layer recovers | Catch narrowly, preserve cause, never swallow. |
| **Numeric/string error codes** | `"NOT_FOUND"`, `404` | Interfacing with protocols or existing code contracts | Separate codes from messages; version and scope carefully. |
| **Sentinel values** | A unique special object | Need to tell "omitted" apart from valid values | Never persist process-local sentinels as durable IDs. |

These representations **can coexist** at different layers:

~~~text
Pure lookup function
    -> Optional[Course]

Enrollment decision function
    -> Result[Enrollment, EnrollmentError]

Database query adapter
    -> may raise DatabaseUnavailable

HTTP controller
    -> returns HTTP response with status and error code
~~~

The key is **clean boundary translation**, never losing whether something was "not found" vs. "unreachable data source."

## 12. Complete Design Example: Course Enrollment

Suppose the requirement is: a learner may enroll only when the course is open, prerequisites are met, seats remain, and the learner is not already enrolled.

We separate two responsibilities:

1. **Deciding on a data snapshot**: return the rejection reason or acceptance.
2. **Persisting the actual enrollment**: must handle concurrency and DB constraints.

### 12.1. Modeling Business Errors with an Enum

~~~python
from dataclasses import dataclass
from enum import Enum


class EnrollmentErrorCode(Enum):
    COURSE_CLOSED = "course_closed"
    PREREQUISITES_MISSING = "prerequisites_missing"
    ALREADY_ENROLLED = "already_enrolled"
    COURSE_FULL = "course_full"


@dataclass(frozen=True)
class EnrollmentAccepted:
    course_id: str
    learner_id: str


@dataclass(frozen=True)
class EnrollmentRejected:
    code: EnrollmentErrorCode


@dataclass(frozen=True)
class EnrollmentFacts:
    course_id: str
    learner_id: str
    course_open: bool
    prerequisites_met: bool
    already_enrolled: bool
    remaining_seats: int


def decide_enrollment(
    facts: EnrollmentFacts,
) -> EnrollmentAccepted | EnrollmentRejected:
    if not facts.course_open:
        return EnrollmentRejected(
            EnrollmentErrorCode.COURSE_CLOSED
        )
    if not facts.prerequisites_met:
        return EnrollmentRejected(
            EnrollmentErrorCode.PREREQUISITES_MISSING
        )
    if facts.already_enrolled:
        return EnrollmentRejected(
            EnrollmentErrorCode.ALREADY_ENROLLED
        )
    if facts.remaining_seats <= 0:
        return EnrollmentRejected(
            EnrollmentErrorCode.COURSE_FULL
        )
    return EnrollmentAccepted(
        facts.course_id, facts.learner_id
    )


ready = EnrollmentFacts(
    "CS-101", "learner-7",
    True, True, False, 2,
)
assert decide_enrollment(ready) == EnrollmentAccepted(
    "CS-101", "learner-7"
)

full = EnrollmentFacts(
    "CS-101", "learner-7",
    True, True, False, 0,
)
assert decide_enrollment(full) == EnrollmentRejected(
    EnrollmentErrorCode.COURSE_FULL
)
~~~

The rejection branches **have a priority order**: if the course is closed and also full, it returns `COURSE_CLOSED`. This order must match confirmed policy, not an arbitrary default.

### 12.2. Why Not Raise Exceptions on Every Branch?

`COURSE_FULL` or `PREREQUISITES_MISSING` are **expected business outcomes** of attempting to enroll. When UIs frequently need to show the reason and let learners choose another course, a `Result` or named outcome type keeps flow clear.

Moreover, calling `decide_enrollment` repeatedly on the same facts **causes no side effects**. It is a **pure decision function** for easy testing; it does not itself create an enrollment row in the DB.

### 12.3. "Allowed" Is Not Yet "Enrolled Successfully"

Right after the decision step, another user could claim the last seat. Thus **preventing over-capacity** must be enforced at the storage layer, e.g., via a conditional update in a transaction.

Do not treat `EnrollmentAccepted` from a snapshot as **proof the transaction committed**. Distinguish:

~~~text
Allowed by snapshot
       ≠
Persisted successfully
       ≠
Notification sent successfully
~~~

Collapsing all three into a single Boolean `True` makes recovery very difficult when a later step fails.

## 13. Boundary Input Checks: Validation and Exceptions

Data from users, HTTP, files, and external environments **should never be assumed to have valid types or ranges**.

Suppose an API accepts `limit` as an integer from 1 to 100.

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class FieldError:
    field: str
    code: str
    message: str


def parse_limit(raw: object) -> int | FieldError:
    if isinstance(raw, bool) or not isinstance(raw, int):
        return FieldError(
            "limit", "INVALID_TYPE",
            "limit must be an integer"
        )
    if not 1 <= raw <= 100:
        return FieldError(
            "limit", "OUT_OF_RANGE",
            "limit must lie in [1, 100]"
        )
    return raw


assert parse_limit(10) == 10
assert parse_limit(True).code == "INVALID_TYPE"
assert parse_limit(0).code == "OUT_OF_RANGE"
~~~

In Python, `bool` subclasses `int`, so `isinstance(True, int)` returns `True`. We exclude `bool` explicitly so `True` is not accepted as `limit=1` when the specification demands **actual integers**.

### 13.1. Collect Multiple Errors or Stop at the First?

If a form has five fields, the UI may want to show **all input errors in one round-trip**:

~~~text
email: INVALID_FORMAT
age: OUT_OF_RANGE
course_id: MISSING
~~~

A design can return a **list of validation errors** instead of raising an exception at the first error. This saves the user from repeated fix-and-resubmit cycles.

However, some steps must stop early:

- If file structure cannot be parsed, rules depending on that structure cannot run yet.
- Before authentication succeeds, do not query private data just to build detailed validation errors.
- Large payloads may need a cap on collected errors to avoid exhausting resources.

### 13.2. Validation Differs from Programming Bugs

A `FieldError("age", "OUT_OF_RANGE", ...)` from user input is a **normal boundary failure**. Yet an internal function `calculate_grade(score: int)` called with a string after type validation has already passed indicates an **internal integration bug**.

Do not silently turn every `TypeError`/`AttributeError` into "Invalid user input" when the real cause is a code defect.

## 14. Representing Failure Over an HTTP API

An HTTP API conveys outcomes across process boundaries. Status codes and JSON bodies serve different roles:

- **HTTP status:** communicates the protocol-level outcome class.
- **Stable error code:** lets clients distinguish application scenarios.
- **Message:** explains the issue for users or developers within allowed bounds.
- **Request / correlation ID:** links logs for troubleshooting, distinct from user IDs.

Illustrative example:

~~~json
{
  "code": "COURSE_FULL",
  "message": "Course is full",
  "request_id": "req-481"
}
~~~

### 14.1. A Common Mapping Table

| Situation | HTTP status often considered | Notes |
| --- | --- | --- |
| Invalid JSON, malformed parameters | `400 Bad Request` | Describe fixable error without leaking sensitive data. |
| Not validly authenticated | `401 Unauthorized` | Typically an authentication issue, despite the confusing name. |
| Identity known but lacks permission | `403 Forbidden` | Some systems return `404` to hide resource existence. |
| Resource does not exist | `404 Not Found` | Do not infer this from a DB connection failure. |
| Conflicts with current state | `409 Conflict` | E.g., duplicate enrollment or stale version, depending on API. |
| Well-formed input violating validation rules | `422 Unprocessable Content` | Not every API uses this code; keep contracts consistent. |
| Rate limit exceeded | `429 Too Many Requests` | May include retry-after guidance. |
| Unhandled internal error | `500 Internal Server Error` | Never return tracebacks or internal details to clients. |
| Service temporarily unavailable | `503 Service Unavailable` | May suggest retry if the operation is safe. |

There is no single universal mapping for all domains. For instance, `COURSE_FULL` might use `409` or another `4xx` domain error response depending on API contract. What matters is **consistency, documentation, testing, and client compatibility**.

### 14.2. Do Not Return `200 OK` for Every Outcome Without Good Reason

Some APIs return `200` with `{"success": false}` for all errors. That makes it harder for clients, proxies, monitoring, and retry policies to distinguish protocol success from business failure.

If you genuinely choose to encode failures inside `200` for a **specifically designed application protocol**, document it clearly. For ordinary HTTP APIs, using appropriate status codes integrates better with the ecosystem.

### 14.3. Never Leak Internal Errors

Avoid putting directly into public JSON:

~~~text
DatabaseError: connection to 10.3.5.12 failed
SQL query: SELECT * FROM ... WHERE token='...'
Traceback: ...
~~~

Client responses should carry safe error codes and helpful guidance. Diagnostic internals belong in **access-controlled logs**, not public responses.

## 15. Database Transactions: Conflicts, Failures, and Rollback

In a DBMS, one business operation can involve multiple steps:

1. Check remaining seats.
2. Insert enrollment record.
3. Decrement seat count.
4. Write change event.

If step 3 fails after step 2, the system can end up with an enrollment **without an allocated seat** if proper transaction boundaries are missing.

### 15.1. Protecting Integrity with Conditional Operations

Conceptual SQL example:

~~~sql
BEGIN;

UPDATE courses
SET remaining_seats = remaining_seats - 1
WHERE course_id = :course_id
  AND remaining_seats > 0;

-- Application must verify updated row count = 1.
-- Then INSERT enrollment, backed by an appropriate UNIQUE constraint.
-- If any step fails, ROLLBACK.

COMMIT;
~~~

This is an **operation outline**, not standalone complete SQL for every DBMS. It requires checking row counts, catching constraint violations, and setting proper isolation scope.

### 15.2. Translating DB Errors to Domain Errors Only When Cause Is Known

If a `UNIQUE(course_id, learner_id)` constraint is violated, the business layer can return `ALREADY_ENROLLED`.

Yet if the DB raises a generic `IntegrityError`, **not every IntegrityError is a duplicate enrollment**. It could be a missing foreign key, a null in a NOT NULL column, or another constraint.

Translate to `ALREADY_ENROLLED` only when **the specific violated constraint is identified** via driver/DBMS metadata. When unsure, keep a structured generic error or propagate to a layer with enough context.

### 15.3. Rollback Does Not Undo Every Side Effect

Rolling back a DB transaction does not unsend an email, unpublish a message, or undo an external API call. When coordinating data changes with messages, consider:

- **Transactional outbox**: store outgoing events in the DB within the same transaction, then dispatch afterward.
- **Idempotent consumer**: process duplicate messages without creating duplicate unintended side effects.
- **Compensating action**: explicit reversal action when no atomic distributed transaction exists.

These are advanced systems techniques. The foundational lesson is: **"a function raising an exception" does not guarantee the system reverted to its prior state.**

## 16. Retry: When Should You Try Again?

A transient failure does not necessarily mean the operation **cannot succeed**. For instance:

- Timeout on a GET request.
- Service signaling temporary overload.
- Connection dropped before the request was sent.

Yet retrying is **not** valid for every error.

### 16.1. Classify Errors Before Retrying

| Situation | Usually auto-retry? | Reason |
| --- | --- | --- |
| Malformed input data | No | Same data remains invalid. |
| Course is full | Usually no | Learner needs another option; seats may not reopen. |
| Insufficient permissions | No | Retrying does not grant permissions. |
| Timeout while reading data | Possible | If within deadline and operation is safe. |
| HTTP `429` or `503` | Possible | Follow service contract and retry hints. |
| Timeout after a write request | **With caution** | Server may have executed it; needs idempotency/reconciliation. |
| Programming bug `TypeError` | No | Fix code or contract data. |

### 16.2. Retries Must Be Bounded

A practical retry policy typically needs:

1. **Maximum attempt count**.
2. **Per-attempt timeout**.
3. **Overall deadline** for the whole operation.
4. **Backoff** between attempts; optionally **jitter** to prevent synchronized client storms.
5. **Classification of retryable errors**.
6. **Safety guarantees when repeating** the operation.

~~~text
Attempt 1: transient failure
     -> wait per backoff policy
Attempt 2: transient failure
     -> wait per backoff policy
Attempt 3: success
     -> return result

If deadline/max attempts exceeded:
     -> return structured failure; do not loop forever
~~~

Never write unbounded `while True` network retries hoping the outage clears. Unbounded retry loops hold resources, amplify load, and violate latency requirements.

### 16.3. Idempotency Is Crucial When Retrying Writes

A read generally creates no new resource, whereas **creating an enrollment** or **charging payment** has side effects. If a client times out after the server already committed, blind retries can create duplicate records or double charges.

An **idempotency key** tracked by the server within a defined scope helps redeliveries of **the same logical operation** receive the same result without duplicate effects. However:

- The key must be bound to caller, operation, and payload per policy.
- The server must store/query outcomes and block duplicate processing **consistently**.
- Keys have retention lifetimes and expiry rules.
- Simply adding an `idempotency_key` field to JSON does not solve it on its own.

### 16.4. Retry vs. Fallback

**Retry:** try **the same goal** again after a likely transient issue.

**Fallback:** use an **alternative strategy**, such as serving stale cached data marked with a timestamp when the primary source is temporarily unavailable, if the contract allows it.

A fallback keeps a service responsive while trading off **freshness or completeness**. Label fallback results clearly rather than presenting them as guaranteed real-time data.

## 17. Timeouts and Cancellation: Stopping Does Not Mean Success

When waiting on DBs, networks, or locks, programs need **time bounds**. On expiry, an operation can be cancelled or return `DEADLINE_EXCEEDED`.

Key point:

> **A timeout bounds waiting time within the scope the timeout mechanism actually controls; it does not prove the remote operation never happened.**

For example, an enrollment command may have succeeded on the server while the response was lost in transit. The client gets a timeout, yet server state already changed.

### 17.1. Distinguishing Outcomes

~~~text
SUCCESS:
    Known to have completed successfully per contract.

FAILED:
    Known to have failed, with specific cause and guarantees.

UNKNOWN:
    Do not know whether the operation committed, e.g. timeout awaiting response.

CANCELLED:
    Caller requested cancellation; inspect how far work stopped.
~~~

For critical writes, an `UNKNOWN` outcome may require **status lookup by request ID / idempotency key** or reconciliation rather than blind retry.

### 17.2. Cancellation in Asynchronous Programs

In async systems, task cancellation must **propagate properly**, especially when implemented via runtime exceptions or signals.

~~~python
import asyncio


async def run_work():
    try:
        await asyncio.sleep(1)
    finally:
        print("Cleaning up local resources")
~~~

This snippet illustrates **the cleanup pattern in `finally`**; it performs no real I/O. In `asyncio`, `CancelledError` is an important cancellation control signal. Never catch and swallow cancellation signals indiscriminately, because parent tasks may be waiting for child tasks to **stop**.

Even inside `finally`, if cleanup involves async operations or I/O that can be cancelled or hang, use appropriate mechanisms to guarantee required resource release.

## 18. Logging, Metrics, and Preserving Error Context

An error handled cleanly for the user still needs **operational traces** to diagnose causes and monitor failure rates.

### 18.1. Useful Diagnostic Information

A structured error log might contain:

~~~json
{
  "event": "enrollment_failed",
  "error_code": "DATABASE_UNAVAILABLE",
  "request_id": "req-481",
  "operation": "create_enrollment",
  "attempt": 2,
  "retryable": true
}
~~~

Select fields based on operational needs:

- **Stable error code** for aggregation.
- **Operation name** to locate the step.
- **Request ID / trace ID** to correlate logs across layers.
- **Retry count**, duration, final outcome.
- **Root cause** or traceback in appropriately access-controlled storage.

### 18.2. Never Log Secrets

Never write directly to logs:

- Passwords, access tokens, API keys.
- Sensitive contents of private documents.
- Full queries with unnecessary user data.
- Personal data irrelevant to diagnosis.

A "course not found" error does not require logging the learner's entire profile. **Sufficient context** must go hand-in-hand with **data minimization**.

### 18.3. Avoid Logging the Same Error at Every Layer

If repository, service, and HTTP controller all log a full error record for the same root cause, the system creates three redundant log entries.

A helpful strategy:

- At lower layers: **attach structured context** or translate error types if appropriate.
- At **the boundary finally handling the error**: log at the appropriate severity.
- Use **request ID / trace ID** to link related events.

There is no rigid rule to "log strictly once in all scenarios"; retries, fallbacks, or rollbacks may deserve dedicated logs. Avoid **noisy duplicate logging that adds no information**.

### 18.4. Expected Failures Do Not Belong at ERROR Level

A learner missing prerequisites is an expected business outcome—it may only need metrics or a user message. Conversely, prolonged DB disconnection is an operational failure requiring alerts.

If every wrong password logs as a **critical system error**, dashboards drown in noise. Log levels should reflect **impact and actionability**, not merely taking a "failure" branch.

## 19. Layered Error Handling in Architecture

Applications commonly separate layers of responsibility:

~~~text
User / client app
         |
         v
HTTP controller / API boundary
  - parse input
  - authenticate & authorize
  - map failure to HTTP status/code
         |
         v
Application / domain service
  - business decisions
  - Result or meaningful domain errors
  - coordinate workflows
         |
         v
Repository / infrastructure adapter
  - SQL, file, HTTP, queue
  - connection, timeout, constraint errors
  - translate infra errors when cause is known
         |
         v
DB / operating system / network
~~~

### 19.1. The Layer That Knows How to Recover Should Handle It

A repository does not know whether the user should see "try again later" or "contact support." An HTTP controller should not have to decode individual SQLSTATEs or driver error codes.

Typical layout:

- Low layers **preserve technical cause**.
- Domain layer **translates understood errors into domain semantics**.
- Interface layer **maps domain semantics to response contracts**.
- Orchestration layer **decides retry, fallback, halt, or rollback** when it holds enough context.

You do not need one giant exception hierarchy covering the entire system. Structured error data and **clear responsibility boundaries** matter more than class count.

### 19.2. Keep the "No Data" Contract Consistent

If a repository defines `None` to mean **no record found**, the service must never treat `None` as **DB disconnected**. And if the DB layer hits a connection error, never turn it into `None` just to simplify the signature.

A misencoded error can cascade across layers:

~~~text
DatabaseUnavailable
    converted into None
        -> service treats as NotFound
            -> API returns 404
                -> user assumes course was deleted
~~~

This illustrates the consequences of **erasing error types at boundaries**.

## 20. Testing Both Success and Failure Paths

Testing a function only on valid inputs does not verify its **failure contract**. Test multiple categories:

1. Normal success.
2. Valid boundaries.
3. Wrong input types and out-of-range inputs.
4. Expected business rejections.
5. Infrastructure errors, timeouts, disconnects.
6. Resource cleanup on error.
7. Retries, cancellations, and concurrent conflicts.

### 20.1. Testing a `Result`-Returning Function

For `divide_integers` in Section 10:

~~~python
assert divide_integers(9, 3) == Ok(3)
assert divide_integers(9, 0) == Err(
    DivideFailure.ZERO_DENOMINATOR
)
assert divide_integers(-9, 2) == Ok(-5)
~~~

The negative case confirms **Python's floor division**, avoiding confusion with languages that truncate toward zero.

### 20.2. Testing the Right Exception Type

~~~python
def require_positive(n: int) -> int:
    if n <= 0:
        raise ValueError("n must be positive")
    return n


assert require_positive(1) == 1

try:
    require_positive(0)
except ValueError as exc:
    assert "must be positive" in str(exc)
else:
    raise AssertionError("Expected ValueError")
~~~

In stricter tests, besides **exception type**, assert **codes** or structured fields. Avoid brittle tests coupled to exact full message wording, which breaks easily on copy edits or localization.

### 20.3. Testing Connection Errors via Dependency Injection

Instead of physically unplugging the network, inject a fake storage object:

~~~python
class FakeStoreDisconnected:
    def read(self, course_id):
        raise ConnectionError("Simulated disconnect")


try:
    load_course(FakeStoreDisconnected(), "CS-101")
except CourseStoreUnavailable as exc:
    assert isinstance(exc.__cause__, ConnectionError)
else:
    raise AssertionError("Expected connection error translation")
~~~

This test verifies:

- The infra layer raises `ConnectionError`.
- `load_course` translates it to `CourseStoreUnavailable`.
- `__cause__` preserves the original cause.

It **does not** prove the real system reconnects automatically or maintains transaction safety on disconnects; those require integration and fault-tolerance tests.

### 20.4. Test Cases for Course Enrollment

| Case | Facts | Expected outcome |
| --- | --- | --- |
| Success | Open, prereqs met, not enrolled, seats > 0 | `EnrollmentAccepted` |
| Course closed | `course_open=False` | `COURSE_CLOSED` |
| Missing prerequisites | `prerequisites_met=False` | `PREREQUISITES_MISSING` |
| Duplicate enrollment | `already_enrolled=True` | `ALREADY_ENROLLED` |
| Full | `remaining_seats=0` | `COURSE_FULL` |
| Multiple errors at once | Closed and full | Code per specified **priority** |
| Race for last seat | Two concurrent writes | Capacity never exceeded, no duplicate rows |
| DB down | Infra failure | Never mapped to `COURSE_CLOSED` or `NOT_FOUND` |

Separating **decision-function** tests from **write-transaction** tests clarifies which layer owns any failure.

### 20.5. Property-Based Testing and Fault Injection

Some invariants can be checked across many inputs:

- `divide_integers(a, 0)` always returns `Err(ZERO_DENOMINATOR)` for any valid `a`.
- `decide_enrollment` **never** returns `EnrollmentAccepted` if any required condition is false.
- A timeout error **must never** cause duplicate enrollments for the same logical operation if the interface promises idempotency.
- Opened resources must be cleaned up when reads fail, per design.

**Fault injection** deliberately injects timeouts, disconnects, or write errors to test **real failure paths**. Simulations have limits: one simulation does not prove every real infrastructure failure will be handled right.

## 21. Complexity and Cost of Failure Representations

Choosing between exceptions and `Result` is primarily a **contract and expressiveness choice**. Do not claim one is always faster across all languages and runtimes.

### 21.1. Cost of Success vs. Failure Paths

For a function called \(n\) times, total cost depends on:

- Frequency of successes vs. failures.
- Cost of constructing and passing error objects.
- Cost of building stack tracebacks when exceptions are raised.
- Branch-checking cost at call sites.
- Cost of logging, serializing, and transmitting errors over networks.

In Python, raising an exception typically incurs noticeably more overhead than a simple branch check, yet that **is not reason enough** to turn every design into sentinels. When I/O or DB latency dominates, error-representation overhead can be tiny relative to network wait time.

### 21.2. Asymptotic Complexity Does Not Tell the Whole Story

Scanning an \(n\)-element array typically takes \(\Theta(n)\) time whether it returns `None` or `Result` when not found. Yet if failures trigger unbounded automatic retries, runtime **is no longer bounded** by the same function of \(n\).

To analyze total retry cost, include:

\[
T_{\text{total}}
=\sum_{i=1}^{k}T_{\text{attempt},i}
+\sum_{i=1}^{k-1}T_{\text{backoff},i},
\]

with bounded attempts \(k\) or an explicit probabilistic model. Network transfer and waiting cannot be treated as constant-time arithmetic when real latency matters.

### 21.3. Error Size and Memory Limits

Errors can produce huge payloads, such as thousands of validation errors from a big file. Without bounding collected error count or context size, "helpful error reporting" can consume excessive RAM.

Depending on the app, cap:

- Number of errors returned per request.
- Size of error messages and attached context.
- Retry counts and log entries per operation.
- Storage size of tracebacks, payloads, and snapshots.

A good error handler must not create a **new resource outage** just by trying to record every detail.

## 22. Error-Handling Anti-Patterns

| Anti-pattern | Problem | Alternative |
| --- | --- | --- |
| `except: pass` everywhere | Swallows errors, corrupts state silently | Catch specific types, handle purposefully or propagate. |
| Returning `None` for both "not found" and "DB broken" | Conflates absent data with unreachable data | Separate `NotFound` and `Unavailable`. |
| Using `0` or `-1` as errors when valid data | Ambiguous results | Dedicated sentinel or `Result` type. |
| `except Exception` wrapping long logic returning "Invalid input" | Hides programming bugs | Narrow `try` scope, use explicit validation. |
| Retrying every exception | Repeats permanent errors and unsafe writes | Retry only eligible faults, bounded with idempotency. |
| Branching on `str(exc)` substrings | Fragile to copy/language changes | Exception classes, stable codes, structured fields. |
| Putting tracebacks/SQL/tokens in HTTP responses | Leaks internals/secrets | Public error codes, access-controlled internal logs. |
| Logging the same error at every layer | Noise, cost, harder diagnosis | Log at handling boundary, correlate via request ID. |
| Using `finally: return ...` | Suppresses prior exceptions and returns | Keep `finally` primarily for cleanup. |
| Catching and ignoring task cancellation | Task keeps running when caller cancels | Propagate cancellation and clean up properly. |
| Assuming timeout means server did not write | Can cause duplicate side effects | Reconcile status, use idempotency keys. |
| Mapping all SQL constraint errors to one domain code | Misidentifies root cause | Inspect which constraint was violated. |
| Returning "success" after only checking preconditions | Data can change before commit | Separate decision from confirmed persistence. |
| Choosing error style based solely on microbenchmarks | Sacrifices correctness and clarity | Start from contract, then profile real workloads. |

### 22.1. The "Catch and Continue as If Succeeded" Bug

~~~python
def broken_save(store, record):
    try:
        store.write(record)
    except OSError:
        print("Write failed")
    return True               # Wrong: not necessarily saved
~~~

If `store.write` fails, the function still returns `True`. This violates the meaning of "saved successfully."

A fix under a Boolean contract:

~~~python
def try_save(store, record) -> bool:
    try:
        store.write(record)
    except OSError:
        return False
    return True
~~~

This fix only fits if every `OSError` from `store.write` genuinely belongs to failures where callers only need to know "did not succeed," and `store.write` has a clear contract on **atomic** vs. **partial** writes. When callers need causes or transaction guarantees, a plain Boolean still **lacks sufficient information**.

### 22.2. Do Not Turn Programming Bugs into Business Errors

~~~python
def broken_lookup(course):
    try:
        return course.title
    except AttributeError:
        return "Course not found"
~~~

`AttributeError` may mean the input object violated its contract or the code accessed the wrong attribute, **not** "course does not exist." Check `course is None` or use an explicit `NotFound` returned by lookup instead of guessing from a programming error.

## 23. Workflow for Choosing Failure Representations

When designing a new function or API, follow this order:

**Step 1 — Describe the success path.** What does the function return, what side effects occur, and when is it considered done?

**Step 2 — List expected failures.** Which scenarios are guaranteed possible for valid inputs: not found, full, conflict, expired?

**Step 3 — Separate missing data from access faults.** Do "record absent" and "cannot read DB" require different responses?

**Step 4 — Check the value domain.** Are `None`, `-1`, empty string, or `False` valid success values? If so, never repurpose them as error signals.

**Step 5 — Choose the result type.**

- Simply "present/absent": `Option`/`None`.
- Multiple expected failures needing display or branching: `Result` with structured error codes.
- Failure making normal continuation impossible, requiring outer-layer handling: appropriate exception.
- HTTP/SQL/network boundaries: protocol statuses, error codes, and transport contracts.

**Step 6 — Assign layer responsibilities.** Who handles retries, logging, rollbacks, user messages, cancellation, or exception translation?

**Step 7 — Preserve root cause and context.** Keep technical causes internally when translating errors, and never leak secrets externally.

**Step 8 — Define idempotency, timeouts, and commit status.** Especially for operations with side effects.

**Step 9 — Write success and failure tests.** Include validation errors, infrastructure faults, concurrency, and cleanup paths.

**Step 10 — Measure and refine.** Once contracts are clear and right, optimize error allocation, logging, retries, or transport overhead.

### 23.1. Quick Decision Table

| Question | Tends to favor |
| --- | --- |
| Is "not found" a normal outcome needing no extra reason? | `Option` / `None` |
| Does the caller need to know **one of several business errors**? | `Result` / named result type |
| Was an internal invariant violated? | Exception or bug to fix, never hidden |
| Is this an I/O error the current layer cannot recover from? | Propagate exception or structured error to appropriate layer |
| Crossing an API boundary? | Protocol status + stable error code + safe message |
| Risk that action executed yet response was lost? | Unknown status, reconciliation / idempotency |
| Safe to try again after transient fault? | Bounded retry based on deadline and operation safety |
| Need to report multiple form errors at once? | Structured list of validation errors |

## 24. Practice Exercises with Guided Solutions

### Exercise 1 — Not Found or Network Error?

**Prompt:** `find_course(id)` returns `None` both when no record exists and when the DB is down. What is wrong with this design?

**Solution hint:** two situations requiring different reactions are conflated. Keep "not found" as `None` or `NotFound`; make "DB unreachable" a distinct structured error/exception. Prevent clients from mistaking an outage for missing data.

### Exercise 2 — When Is `-1` Safe?

**Prompt:** An array-index search function returns `-1` when not found. When is this safe?

**Solution hint:** when every valid success result is a non-negative index and the contract explicitly defines `-1` solely as "not found." For functions that can return negative numbers as valid data, use another representation.

### Exercise 3 — Exception or Business Result?

**Prompt:** A learner meets prerequisites, yet the course is full. Must you raise an exception?

**Solution hint:** no. "Course full" is an expected business outcome; `EnrollmentRejected(COURSE_FULL)` can be cleaner to handle. A domain exception can also work if the API chose that convention and all layers obey the contract. No universal rule forces all business errors into one mechanism.

### Exercise 4 — Distinguishing `None` from Omitted

**Prompt:** In an HTTP PATCH, omitting `nickname` keeps it unchanged, whereas `"nickname": null` clears the nickname. How do you tell them apart?

**Solution hint:** check key presence or use a `MISSING` sentinel when reading the payload. Do not call `payload.get("nickname")` and treat both cases identically.

### Exercise 5 — Catching Too Broadly

**Prompt:** Why can `except Exception: return "Invalid input"` around an entire workflow be dangerous?

**Solution hint:** it can catch connection failures, programming bugs, or DB errors and misreport them as invalid user input. Catch only exceptions from the appropriate parse/validation step; let other errors reach responsible layers.

### Exercise 6 — Preserving Root Cause

**Prompt:** The repository hits `ConnectionError`. The domain layer wants to raise `CourseStoreUnavailable`. How do you keep the technical cause available?

**Solution hint:** raise `CourseStoreUnavailable(...) from exc` inside `except ConnectionError as exc`. This preserves the causal chain in logs/tracebacks for diagnosis.

### Exercise 7 — Resource Cleanup

**Prompt:** A function opens a file and processes data. If processing raises an exception, how do you ensure the file closes?

**Solution hint:** use `with open(...) as file:` or an appropriate `try/finally`. Avoid `return` inside `finally`, which suppresses exceptions. Note cleanup has limits if the process is forcefully killed.

### Exercise 8 — Never Report Fake Success

**Prompt:** A function catches `OSError` from `store.write`, prints an error, and returns `True`. What does this violate?

**Solution hint:** returning `True` when the operation is unconfirmed violates the postcondition of `True`. Return an explicit failure or propagate the error so higher layers decide; distinguish complete write failure from partial writes.

### Exercise 9 — Error Codes vs. Messages

**Prompt:** Why should a client not decide whether to retry by checking for the string "System busy" inside `message`?

**Solution hint:** messages can be localized or reworded. Rely on stable error codes and documented retry policies; for writes, also check safety/idempotency.

### Exercise 10 — Timeout After Writing

**Prompt:** A client sends an enrollment request and times out before getting a response. Can it conclude the enrollment was not created?

**Solution hint:** no. The server may have committed while the response was lost. Query status by ID/request ID, or retry via server-guaranteed idempotency; never blindly create duplicate enrollments.

### Exercise 11 — Retrying the Wrong Error Type

**Prompt:** An app retries 20 times on error code `INVALID_EMAIL`. Does this make sense?

**Solution hint:** usually no. The same malformed input will not become valid on retry. Return feedback so the user can fix it. Retries fit transient infrastructure faults with bounds and timeouts.

### Exercise 12 — Version Conflict

**Prompt:** Two users edit a document at version 7. User A saves version 8; user B submits an update based on version 7. What should the system do?

**Solution hint:** with optimistic concurrency control, B's operation should be rejected as `CONFLICT`, asking B to reload and resolve conflicts. Never overwrite silently, or A's changes are lost.

### Exercise 13 — DB Constraints

**Prompt:** The DB layer raises `IntegrityError` while creating an enrollment. Can you always return `ALREADY_ENROLLED`?

**Solution hint:** no. `IntegrityError` has multiple causes: unique, foreign key, not null, or check constraints. Return `ALREADY_ENROLLED` only when verifying the duplicate-enrollment constraint specifically failed.

### Exercise 14 — Testing `Result`

**Prompt:** `divide_integers(a,b)` returns `Ok(a//b)` or `Err(ZERO_DENOMINATOR)`. What are the minimum test cases needed?

**Solution hint:** `(9,3) -> Ok(3)`, `(9,0) -> Err(...)`, and a negative case such as `(-9,2) -> Ok(-5)` to verify Python's floor division behavior.

### Exercise 15 — Correctness of an Error API

**Prompt:** An API returns `404` whenever the repository returns `None`, yet the repository also returns `None` when the DB times out. What goes wrong?

**Solution hint:** clients may conclude the resource does not exist when the service merely failed to reach storage. Fix the repository contract to separate `NotFound` from `Unavailable`, and map HTTP statuses accordingly.

### Exercise 16 — Authorization Error Details

**Prompt:** A caller lacks permission to view a private course. Should the API return internal course details inside the "Forbidden" message?

**Solution hint:** no. Error messages must never leak unauthorized data. Systems may return `403` or `404` under policies hiding resource existence; authenticate and authorize from trusted data.

### Exercise 17 — Exceptions and Return Values

**Prompt:** Does using `Result` mean the system will never raise exceptions again?

**Solution hint:** no. `Result` models failures within the contract. Programming bugs, runtime errors, allocation errors, library calls, or unmodeled faults can still raise exceptions. Good design separates failure classes and defines handling boundaries.

### Exercise 18 — Collecting Form Errors

**Prompt:** A form has email, phone, and course code. Should you fail on the first invalid field or return a list of errors?

**Solution hint:** if errors are independent and safe to validate, returning a **list of validation errors** lets users fix everything at once. If input cannot even be parsed or authentication is required first, stop at the appropriate boundary. Choice balances UX and safety.

## 25. Failure-Path Design Checklist

~~~text
[ ] I defined clearly what counts as success.
[ ] I know which failures are expected for valid inputs.
[ ] I separated NotFound, InvalidInput, Conflict, and Unavailable.
[ ] I did not reuse a valid value as an error sentinel.
[ ] I chose Option/None, Result, or exceptions deliberately.
[ ] Error types/codes are stable enough for clients to handle.
[ ] I catch only exceptions this layer knows how to handle properly.
[ ] I do not swallow programming bugs with overly broad except clauses.
[ ] I preserve root causes when translating exception types.
[ ] Public responses never leak secrets, tokens, SQL, or tracebacks.
[ ] I know whether a failed operation could have modified data.
[ ] I have rollback/compensation when multi-step operations have side effects.
[ ] I never retry infinitely or retry unsafe writes blindly.
[ ] I distinguish Timeout, Cancelled, Failed, and Unknown.
[ ] Resources have guaranteed cleanup on block exit.
[ ] I avoid redundant duplicate logging of the same error at every layer.
[ ] I include request IDs / trace IDs when operational correlation is needed.
[ ] I test success, failure, boundaries, retries, and concurrency.
[ ] I accounted for logging, retry, and error-object overhead.
[ ] I never treat "checked preconditions" as "committed."
~~~

**Conclusion:** A failure is handled well only when the program **preserves its true meaning**. "Not found" is not "unable to read data"; "course full" is not a programming bug; "timeout" does not prove the server never executed the request. `None` and sentinels work well when absence is a simple state; `Result` shines when multiple expected failure outcomes need explicit representation; exceptions work well for unwinding situations where normal execution cannot proceed toward a layer able to recover or diagnose.

The right choice depends on **contracts, caller capability, side effects, and system boundaries**. Combining clean branching, narrowly scoped exception handling, structured error data, rollbacks, bounded retries, idempotency, and failure-path testing ensures programs know not only what to do when everything goes smoothly, but also how to **stay correct and resilient when reality diverges from the happy path**.
