# Function Composition and Avoiding Duplicated Business Rules

In a learning platform, users can enroll in courses from the web app, mobile app, or a partner API. All three channels must enforce the same rules: the account must be active, the course must be published, the learner must not already be enrolled, and the course must have seats remaining. If each channel copies those four checks into its own code, a minor policy update can produce three inconsistent behaviors.

**Function composition** builds complex behavior by combining small functions with clear contracts and meanings. **Avoiding duplicated business rules** keeps each business decision in a single authoritative definition instead of scattering drifting copies across the codebase.

These two ideas are closely related yet **not identical**: splitting code into many functions does not automatically remove duplication, nor does reusing one function guarantee a correct workflow. The goal is finding **sensible functional boundaries**, **transparent data flow**, and **consistent business invariants**.

This lesson belongs to the **Functions and Modules** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, connecting computational thinking, logic, algorithms, data structures, and complexity to organizing programs running on operating systems, networks, databases, and real-world systems.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain **function composition** \(f\circ g\) and compatibility conditions between one function's output and the next function's input.
2. Distinguish **pure functions**, **side-effecting functions**, **orchestration functions**, and **modules holding business policy**.
3. Detect duplication of **knowledge/rules**, not merely identical lines of code.
4. Design functions with **input–output contracts**, preconditions, postconditions, and defined exceptions.
5. Build **pipelines** from small functions while preserving transformation order and error handling.
6. Separate **checking enrollment eligibility** from **executing an enrollment with database updates**.
7. Avoid mistakes like duplicating rules between APIs and UIs, premature abstraction, flag-heavy functions, and over-coupled central orchestrators.
8. Evaluate call overhead, data copying, I/O, query counts, and consistency when composing functions.
9. Write unit tests, contract tests, and integration tests to safeguard reuse.
10. Decide **when to extract a function**, **when to split a module**, and **when not to force two similar snippets together**.

## 2. Why Is Duplicating Rules Riskier Than Duplicating a Few Lines?

Consider two places checking whether a learner can enroll.

In the API:

~~~python
def can_enroll_from_api(user, course, active_enrollments):
    return (
        user["active"]
        and course["published"]
        and not active_enrollments
        and course["enrollment_count"] < course["capacity"]
    )
~~~

In a batch job:

~~~python
def can_enroll_from_batch(user, course, active_enrollments):
    return (
        user["active"]
        and course["published"]
        and not active_enrollments
        and course["enrollment_count"] <= course["capacity"]
    )
~~~

The two versions differ by a single operator: **<** vs. **<=**. Yet when enrollment count equals capacity, the API rejects while the batch job accepts. That is **business-rule drift**, not merely a stylistic difference.

If the team adds "suspended accounts cannot enroll," updating every copy becomes error-prone. Consequences include:

- Web and API channels return conflicting decisions.
- Testing one channel does not protect the other.
- Nobody knows which copy reflects the approved policy.
- Authorization gaps or corrupted data emerge from stale copies.
- Denial explanations shown to users become inconsistent.

**A rule should have one authoritative definition, with channels calling that rule.** Still, UI-level checks may serve user experience only; the write-handling backend must verify against authoritative data.

## 3. Understanding DRY Properly

**DRY — Don't Repeat Yourself** is often shortened to "don't repeat code." A more useful interpretation is **do not maintain the same piece of knowledge or business rule independently in multiple places**.

Distinguish two situations.

### 3.1. Syntactic Coincidence

~~~python
def square(x):
    return x * x

def calculate_area_of_square(side):
    return side * side
~~~

Both contain the same multiplication, yet **meanings may differ**: squaring a number vs. computing square area. Merging them into one helper sometimes helps, and sometimes obscures domain vocabulary.

### 3.2. Duplicated Business Rules

~~~python
# In the enrollment API:
if active_count >= enrollment_limit:
    reject("full")

# In the import job:
if active_count >= enrollment_limit:
    reject("full")
~~~

Both conditions express **the same capacity policy**. When the policy changes, both must change. This is a strong signal to unify behind one shared policy function.

### 3.3. "Two Snippets Look Alike" Is Not Enough to Decide

Ask:

1. Do they represent **the same concept** or merely perform a similar operation coincidentally?
2. Are they likely to change for **the same reason**?
3. If one rule changes, must both change?
4. If merged, will the shared name and contract stay clear?
5. Will sharing force two domains into an **unnecessary dependency**?

**DRY is knowledge management; abstraction is the implementation tool.** Not every pair of similar statements belongs in a shared helper.

## 4. Function Composition from a Mathematical Viewpoint

Suppose:

\[
g:A\rightarrow B,\qquad f:B\rightarrow C.
\]

Composition **f after g** is written:

\[
(f\circ g)(x)=f(g(x)).
\]

Data flows through the steps:

~~~mermaid
flowchart LR
    A["Input x in A"] --> G["g: A → B"]
    G --> B["Value in B"]
    B --> F["f: B → C"]
    F --> C["Output in C"]
~~~

For composition to make sense, **g's output must lie in the domain f accepts**.

For example:

~~~python
def normalize_course_code(raw_code: str) -> str:
    return raw_code.strip().upper().replace(" ", "-")

def require_nonempty_code(normalized_code: str) -> str:
    if not normalized_code:
        raise ValueError("Course code cannot be empty")
    return normalized_code

def parse_course_code(raw_code: str) -> str:
    return require_nonempty_code(normalize_course_code(raw_code))


print(parse_course_code(" cs 101 "))  # CS-101
~~~

Here:

- **g** = `normalize_course_code`, turning raw text into a normalized string.
- **f** = `require_nonempty_code`, verifying the normalized string is non-empty.
- **f∘g** = `parse_course_code`.

### 4.1. Composition Order Can Change Results

If you check non-emptiness **before** stripping whitespace, a string of spaces passes the first check:

~~~python
raw_code = "   "
print(bool(raw_code))         # True
print(bool(raw_code.strip())) # False
~~~

Thus:

\[
f(g(x))\neq g(f(x))
\]

in general. **Function composition is not commutative.**

### 4.2. Associativity

For compatible functions:

\[
h\circ(g\circ f)=(h\circ g)\circ f.
\]

When applying f, then g, then h to a value, how you **parenthesize** does not change the mathematical output, yet the execution order f–g–h must stay preserved.

In programs with **I/O, state, exceptions, or asynchrony**, regrouping calls often requires care regarding execution timing and semantics; never reorder side effects solely using pure-function algebraic laws.

### 4.3. Identity Function

The identity function is:

\[
id_A(x)=x.
\]

For compatible types:

\[
id\circ f=f,\qquad f\circ id=f.
\]

This helps when designing pipelines with optional transformation steps, though it is not a reason to create useless no-op wrapper functions everywhere.

## 5. Most Important Condition: Contracts Between Functions

A function is more than a name. It has a **contract**:

- **Inputs:** parameter types and meanings.
- **Preconditions:** conditions required for a valid call.
- **Outputs:** return type, units, and meaning.
- **Postconditions:** guarantees when the function finishes normally.
- **Side effects:** does it mutate state, write files, query DBs, or call networks?
- **Errors:** which cases return error values vs. raise exceptions?

For example:

~~~python
def calculate_completion_ratio(completed: int, total: int) -> float:
    """
    Return completion ratio in [0, 1].

    Conditions:
    - total > 0.
    - 0 <= completed <= total.

    Raises ValueError if conditions are violated.
    """
    if total <= 0:
        raise ValueError("total must be positive")
    if not 0 <= completed <= total:
        raise ValueError("completed out of range")

    return completed / total
~~~

The function returns a float in [0,1] on valid input. A downstream step wanting **percentage [0,100]** must convert units explicitly; never silently conflate ratio and percent.

### 5.1. Contract Surfaces Should Be Small Yet Unambiguous

Compare:

~~~python
def calculate_fee(x, a, b, c):
    ...
~~~

with:

~~~python
def calculate_final_fee(base_fee, discount_ratio, tax_ratio):
    ...
~~~

Names are clearer, yet still need specification:

- Is ratio in [0,1] or [0,100]?
- Does tax apply before or after discount?
- Are there rounding limits?
- Are currencies represented with floats or exact decimals/integers?

**Good names reduce guesswork; precise contracts eliminate remaining ambiguity.**

## 6. Pure Functions: A Foundation for Safe Composition

A **pure function** is generally understood as one that:

1. Returns identical outputs for identical inputs.
2. Produces no externally observable side effects.

~~~python
def is_enrollment_full(active_count: int, capacity: int) -> bool:
    return active_count >= capacity
~~~

Assuming valid inputs and no external state changes, it returns the same output for the same arguments.

Conversely:

~~~python
def enroll_student(repository, student_id, course_id):
    repository.insert_enrollment(student_id, course_id)
~~~

writes data—a **side effect**. It can fail if the DB is unavailable, the course is full, or two requests race.

### 6.1. Why Are Pure Functions Easy to Compose?

- Easy to test with input/output data tables.
- Minimal dependence on call order or hidden state.
- Easy to reuse across APIs, CLIs, background jobs, and tests.
- Cacheable under valid conditions when outputs depend strictly on inputs.
- Easy to reason about invariants and expected results.

### 6.2. Not Everything Needs to Be Pure

Real applications must read data and write results. The goal is **placing pure rules in units with clear contracts**, while **orchestrators** manage I/O, transactions, retries, and error handling.

A well-structured program may have:

- **Business core:** computations and decisions testable in isolation.
- **Orchestration layer:** combines decisions and calls necessary I/O ports.
- **Infrastructure layer:** implements database, file, or HTTP access.

This is a helpful design pattern, **not a mandatory multi-layer requirement** for every tiny script.

## 7. Step-by-Step Composition into a Pipeline

A **pipeline** is a chain of transformations where each step's output becomes the next step's input.

Example normalizing a course code and building a storage key:

~~~python
def strip_code(raw: str) -> str:
    return raw.strip()

def uppercase_code(code: str) -> str:
    return code.upper()

def replace_spaces(code: str) -> str:
    return code.replace(" ", "-")

def to_storage_key(code: str) -> str:
    return f"course:{code}"

def prepare_course_key(raw: str) -> str:
    stripped = strip_code(raw)
    upper = uppercase_code(stripped)
    normalized = replace_spaces(upper)

    if not normalized:
        raise ValueError("Course code is empty")

    return to_storage_key(normalized)


print(prepare_course_key(" cs 101 "))  # course:CS-101
~~~

Intermediate names make the **data flow** explicit and provide clear inspection points when debugging.

### 7.1. Nested Call Style

~~~python
key = to_storage_key(
    replace_spaces(
        uppercase_code(
            strip_code(" cs 101 ")
        )
    )
)
~~~

This is still composition, yet deeply nested chains become hard to read—especially when steps take extra arguments or raise distinct exceptions.

### 7.2. No Single Pipeline Syntax Fits Every Case

- **Intermediate variables:** clear flow, easy breakpoints, controlled logging.
- **Nested calls:** concise for 2–3 simple steps.
- **`compose` helper:** useful when many functions share compatible signatures and combine dynamically.
- **Dedicated pipeline class:** worthwhile only when complex configuration, error handling, observability, or variants demand it.

Pick the style making **contracts and errors clearest**, not shortest in characters.

## 8. A Simple `compose` Helper

We can write a helper composing two functions:

~~~python
from collections.abc import Callable
from typing import TypeVar

A = TypeVar("A")
B = TypeVar("B")
C = TypeVar("C")

def compose(
    outer: Callable[[B], C],
    inner: Callable[[A], B],
) -> Callable[[A], C]:
    def combined(value: A) -> C:
        return outer(inner(value))
    return combined


def trim(text: str) -> str:
    return text.strip()

def shout(text: str) -> str:
    return text.upper()

normalize = compose(shout, trim)

print(normalize("  hello "))  # HELLO
~~~

**`compose(outer, inner)`** runs **`inner` first, then `outer`**. The typing syntax illustrates standard Python generic type annotations.

### 8.1. When Should You Skip a General Helper?

Code like:

~~~python
def normalize_name(raw_name):
    return raw_name.strip().title()
~~~

is already crystal clear. Replacing it with multi-layered function combinators just to chain two string methods **over-abstracts** the code.

A `compose` helper earns its place when:

- Many **independent** steps genuinely need dynamic recombination.
- Step types/units align cleanly.
- Error propagation rules are defined.
- The team reads pipeline combinators comfortably.

**Do not create an abstraction merely because you can.**

## 9. Composing Functions Does Not Guarantee Type Compatibility

Consider:

~~~python
def parse_limit(text: str) -> int:
    return int(text)

def percent_of_limit(limit: int) -> float:
    return limit / 100

def label_percentage(value: float) -> str:
    return f"{value:.0%}"
~~~

Valid pipeline:

~~~python
def display_limit_percentage(raw_text: str) -> str:
    limit = parse_limit(raw_text)
    ratio = percent_of_limit(limit)
    return label_percentage(ratio)

print(display_limit_percentage("75"))  # 75%
~~~

Yet if `parse_limit` changes to return a dictionary, `percent_of_limit` no longer receives the type it expects. Types and input checks help catch such mismatches.

### 9.1. Distinguishing Type from Meaning

Two values are both `int`, yet have different units:

~~~python
timeout_ms = 5000
timeout_seconds = 5
~~~

A function expecting **seconds** still executes if passed **milliseconds** because both are numbers. The bug lies not in runtime types, but in **contract semantics**.

Prefer names and types that distinguish units:

~~~python
from datetime import timedelta

def should_retry(elapsed: timedelta, timeout: timedelta) -> bool:
    return elapsed < timeout
~~~

### 9.2. Do Not Force Compatibility with Arbitrary Casts

If the next step expects a **course ID** and the previous step returns a **display title**, casting to `str` fixes nothing. Add a semantically valid **lookup/mapping step** or fix the pipeline design.

## 10. Errors in a Pipeline: Where Did It Fail?

Suppose a pipeline runs:

~~~text
String received from API
  -> normalize
  -> validate format
  -> look up course
  -> check permissions
  -> persist enrollment
~~~

Errors have different natures:

| Step | Example error | Typical handling |
| --- | --- | --- |
| Normalization | Input is not a string | Return input error |
| Format validation | Empty code or bad syntax | Return validation error |
| Course lookup | No matching ID | Report not found |
| Permission check | Account suspended | Reject per policy |
| DB write | Write conflict, connection failure | Transaction, bounded retry |
| Send notification | External service transient outage | Retry per separate policy |

If every step merely returns **`None`** on failure, callers cannot distinguish **bad input**, **missing record**, and **infrastructure outage**.

### 10.1. Use Purposeful Exceptions

~~~python
class InvalidCourseCode(ValueError):
    pass

def require_nonempty_code(code: str) -> str:
    if not code:
        raise InvalidCourseCode("Empty course code")
    return code
~~~

Callers can handle `InvalidCourseCode` as an input error, while avoiding treating a network outage identically.

### 10.2. Use Result Types When Expressing Multiple Domain Branches

A domain function can return an object describing **allow/deny plus reason**, instead of raising exceptions for every routine denial. This fits well when denial is a **normal domain outcome**.

There is no absolute rule that **all errors must use exceptions** or **all errors must return `Result`**. What matters is **consistency**, so composed steps do not silently discard diagnostic context.

## 11. Running Case Study: Course Enrollment Rules

Let us design the logic checking whether a learner may enroll in a course.

### 11.1. Business Rules

An enrollment request is accepted when:

1. **Account is active.**
2. **Course is published.**
3. **Learner is not already enrolled in that course.**
4. **Active enrollment count is strictly less than capacity.**

Given a valid data snapshot:

\[
can\_enroll =
is\_active
\land is\_published
\land \neg already\_enrolled
\land (active\_count < capacity).
\]

Yet the system must distinguish **checking a snapshot** from **committing a successful enrollment**: seat counts can change before the write transaction executes.

### 11.2. Explicit Input Domains

- **`active_count`** and **`capacity`** are non-negative integers.
- **`capacity`** may be 0, meaning no new learners accepted.
- **`already_enrolled`** is a Boolean obtained from authoritative data.
- A user may double-click; business rules must decide whether re-enrolling rejects or returns the existing record.
- Decisions in this lesson adopt the policy **reject if already enrolled**.

Changing policy to **re-enrollment is an idempotent success** is a requirements change, not a pure refactor.

## 12. Representing Input with an Explicit Snapshot

Use a **`dataclass`** to bundle required decision facts:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class EnrollmentSnapshot:
    account_active: bool
    course_published: bool
    already_enrolled: bool
    active_count: int
    capacity: int
~~~

`frozen=True` prevents ordinary field reassignment on instances, fitting an immutable snapshot. It **does not deep-freeze nested mutable objects** if a field holds one, though here every field is a Boolean or int.

### 12.1. Validating Inputs Per Contract

~~~python
def validate_enrollment_snapshot(snapshot: EnrollmentSnapshot) -> None:
    if type(snapshot.active_count) is not int:
        raise ValueError("active_count must be int")
    if type(snapshot.capacity) is not int:
        raise ValueError("capacity must be int")
    if snapshot.active_count < 0 or snapshot.capacity < 0:
        raise ValueError("Counts and capacity must be non-negative")

    for field_name in ("account_active", "course_published", "already_enrolled"):
        if type(getattr(snapshot, field_name)) is not bool:
            raise ValueError(f"{field_name} must be bool")
~~~

Using `type(...) is int` rejects `bool` values, since in Python **`bool` is a subclass of `int`**. Production apps may pick other type policies, provided they stay consistent.

This validator holds one specific rule: **structural snapshot validity**. It does not decide eligibility.

## 13. Single Authoritative Source of Policy Rules

Write one function returning a **denial reason code** or **`None`** if accepted.

~~~python
def enrollment_denial_reason(snapshot: EnrollmentSnapshot) -> str | None:
    validate_enrollment_snapshot(snapshot)

    if not snapshot.account_active:
        return "account_inactive"

    if not snapshot.course_published:
        return "course_unpublished"

    if snapshot.already_enrolled:
        return "already_enrolled"

    if snapshot.active_count >= snapshot.capacity:
        return "course_full"

    return None


def can_enroll(snapshot: EnrollmentSnapshot) -> bool:
    return enrollment_denial_reason(snapshot) is None
~~~

This is a **policy unit**:

- All eligibility conditions have one definition.
- Check order defines **denial-reason precedence**.
- `can_enroll` merely converts the outcome to Boolean.
- Both APIs and background jobs can reuse the rule.
- Reason codes map cleanly to localized UI messages.

### 13.1. Why Not Keep Three Copies of the Same Expression?

If the API wants Booleans, the UI wants reasons, and batch jobs want counts, you do not need three separate condition blocks. All can build on `enrollment_denial_reason`:

~~~python
def api_decision(snapshot):
    reason = enrollment_denial_reason(snapshot)
    return {"allowed": reason is None, "reason": reason}

def batch_is_eligible(snapshot):
    return enrollment_denial_reason(snapshot) is None
~~~

When adding an `account_suspended` policy, we edit **one place** and add tests for that rule.

### 13.2. "One Rule Source" Does Not Mean "One Check Suffices"

A UI screen may call the rule to disable the **Enroll** button. Yet screen data can be **stale** or **untrusted**. When a user submits a real request, the backend must re-check against authoritative state.

Reusing logic **does not replace authorization and data-integrity checks at write time**.

### 13.3. When Multiple Denial Reasons Apply

This function returns the **first matching reason** by policy precedence. If requirements ask to show **all failing reasons**, that needs a different contract returning a list of codes.

Do not change output type from `str | None` to `list[str]` without updating callers and tests—that is an API change.

## 14. Composing Rules into an Enrollment Service

So far, `enrollment_denial_reason` is a pure decision function on a snapshot. Actually enrolling requires:

1. Authenticating and identifying the user.
2. Loading course/enrollment state from an authoritative store.
3. Evaluating policy.
4. **Protecting invariants under concurrent writes**.
5. Persisting changes and emitting events per design.

Diagram:

~~~mermaid
flowchart TD
    A["Enrollment request"] --> B["Authenticate and normalize IDs"]
    B --> C["Load authoritative state"]
    C --> D["enrollment_denial_reason(snapshot)"]
    D --> E{"Denial reason?"}
    E -->|Yes| F["Return denial result"]
    E -->|No| G["Persist enrollment in constrained transaction"]
    G --> H["Record outbox notification event"]
    H --> I["Commit transaction"]
    I --> J["Worker sends notification separately"]
~~~

### 14.1. Orchestration Pseudocode

~~~python
def enroll_student(command, repository, outbox):
    # Pseudocode: transaction/load_for_update/insert must match
    # concrete DB and isolation policies.
    with repository.transaction():
        snapshot = repository.load_for_update(
            command.student_id, command.course_id
        )

        reason = enrollment_denial_reason(snapshot)
        if reason is not None:
            return {"accepted": False, "reason": reason}

        # Persist with unique constraints and capacity guards.
        enrollment_id = repository.insert_enrollment(
            command.student_id, command.course_id
        )

        outbox.add({
            "type": "enrollment_created",
            "enrollment_id": enrollment_id,
        })

    return {"accepted": True, "enrollment_id": enrollment_id}
~~~

This is **architectural pseudocode only**; writing those lines alone is not automatically safe. `load_for_update` must guard shared capacity across concurrent applicants, not merely lock a non-existent enrollment row. You may need row locks on the course, conditional count updates, appropriate isolation levels, or equivalent mechanisms.

### 14.2. Why Are Transactions and Data Constraints Needed?

Suppose one seat remains and two requests arrive nearly simultaneously:

~~~text
Request A reads: 1 seat left
Request B reads: 1 seat left
A checks: allowed
B checks: allowed
A enrolls
B also enrolls
=> Over capacity without concurrency protection.
~~~

No amount of **better function naming** or **reusing a Boolean helper** fixes this. This is a **concurrency and state consistency** problem.

Solutions may include:

- **Unique constraints** on `(student_id, course_id)` for active enrollments where appropriate.
- **Atomic conditional updates** checking count < capacity.
- **Transactions** with appropriate locking/isolation on the data store.
- Retry and conflict-handling rules.

**A single policy source keeps channels consistent; databases and transactions protect invariants under concurrent requests.**

## 15. Separating Decisions, Writes, and Notifications

An anti-pattern:

~~~python
def enroll_and_notify(student_id, course_id):
    # Load lots of data...
    # Check permissions...
    # Compute capacity...
    # Write to database...
    # Call email API...
    # Retry...
    ...
~~~

This function is not merely long; it has multiple **reasons to change** and tangled failure modes. Responsibilities split cleanly as:

| Unit | Responsibility | Output / side effect |
| --- | --- | --- |
| `validate_enrollment_snapshot` | Check input domain | Returns `None` or raises input error |
| `enrollment_denial_reason` | Evaluate policy | Returns reason code or `None` |
| `repository.load_for_update` | Fetch authoritative state | Transactional DB read/lock |
| `repository.insert_enrollment` | Persist enrollment | Mutates database |
| `outbox.add` | Record pending event | Transactional write |
| `notification_worker` | Send notifications | Network I/O, independent retries |

### 15.1. Why Use an Outbox?

If enrolling succeeds and calling the email API **inside the same function** fails, you risk an inconsistent state:

~~~text
Enrollment persisted = True
Email sent = False
API returns error => user doesn't know enrollment already succeeded.
~~~

The **transactional outbox** pattern records both the business write and the pending notification event in one DB transaction, letting a background worker deliver notifications afterward. It avoids lost events when the primary commit succeeds, though it still demands **retries, idempotency, and duplicate handling**.

Not every tiny script needs an outbox. This illustrates how function boundaries tie directly to **side-effect reliability**.

## 16. Modules: Placing Related Functionality Together

Functions are units of behavior; **modules** group functions, types, and interfaces around shared concerns.

Illustrative layout:

~~~text
enrollment/
    domain/
        policy.py
        models.py
    application/
        enroll_service.py
    infrastructure/
        repository.py
        notifications.py
    interfaces/
        api.py
        batch.py
    tests/
        test_policy.py
        test_enroll_service.py
~~~

This is **one organizational option**, not a mandatory structure. Small projects may need only two files; large systems may need more packages.

### 16.1. Dependency Principle

Pure domain policies should avoid depending directly on HTTP details, SQL, or email libraries.

~~~mermaid
flowchart TD
    API["API / web UI"] --> APP["Enrollment service"]
    BATCH["Data import job"] --> APP
    APP --> DOMAIN["Enrollment policy"]
    APP --> PORT["Repository / outbox contracts"]
    INFRA["SQL / broker implementations"] --> PORT
~~~

In this diagram, **Domain** is testable without a database, while **Infrastructure** implements the data interfaces used by the service.

Still, do not invent dozens of mock interfaces for a ten-line script. Good boundaries **serve real axes of change**.

### 16.2. Internal vs. Public

A module should expose the functions callers truly need. Implementation helpers stay internal per language conventions.

If many modules reach deep into directory internals to import helpers, they become **coupled to implementation layout** instead of public contracts, increasing breakage during restructures.

## 17. Avoiding Duplication Across APIs, CLIs, and Background Jobs

When one rule applies across multiple system entrypoints:

~~~text
HTTP API     ───┐
Import CLI   ───┤──> use case / application service
Batch job    ───┤               |
Mobile backend ─┘               v
                        Shared domain policy
~~~

A clean design divides roles as:

- **Channel adapters:** translate incoming payloads and outgoing errors to each channel's format.
- **Application service:** orchestrates the use case and side effects.
- **Domain policy:** makes consistent decisions from normalized inputs.
- **Repository:** supplies state and persists writes.

For example, the same `course_full` reason code maps to:

- HTTP API: status code and JSON error payload per API contract.
- CLI: operator message and appropriate exit code.
- Batch: rejection counts grouped by reason.
- UI: localized message and next-step hint.

**Share the decision, not necessarily the presentation or transport protocol.**

### 17.1. Never Copy Sensitive Logic to the Client as the Sole Source of Truth

A mobile app can estimate "seats available" for smoother UX, yet cached UI state can go stale or be tampered with on the client.

Therefore:

> Client checks support UX; authoritative backend/transactional checks are mandatory whenever modifying protected state.

## 18. Reuse Is Not Tight Coupling

If every feature imports a giant `utils` module stuffed with date formatting, auth checks, email delivery, and DB queries, that module becomes a **central coupling bottleneck causing cascading changes**.

### 18.1. Signs of Overly Broad Abstraction

~~~python
def process(data, mode, strict, notify, use_cache, retry):
    ...
~~~

This function bundles disparate workflows behind one generic name. Callers must memorize flag combinations and valid pairings.

Instead of:

~~~python
process(payload, "enrollment", True, False, True, False)
~~~

prefer:

~~~python
decision = evaluate_enrollment(snapshot)
~~~

or a specifically named use-case service. When multiple structured variants genuinely share a flow, pass a **policy object** or callback rather than piling on flags.

### 18.2. Do Not Merge Domains Sharing Operations but Differing in Meaning

For instance:

~~~python
def check_limit(current, maximum):
    return current < maximum
~~~

might apply to enrollment caps, login attempt limits, and network connections. Yet those three domains have different **exception rules, data types, and update timings**.

A tiny math helper is harmless, yet if it misleads readers into thinking all three share **one policy**, the abstraction obscures intent. Writing the comparison explicitly inside each **domain policy** is often clearer to maintain.

## 19. Using Callbacks and Higher-Order Functions to Compose Behavior

A **higher-order function** takes functions as arguments or returns a function.

For example, filtering students by a passed predicate:

~~~python
from collections.abc import Callable, Iterable

def filter_students(
    students: Iterable[dict],
    predicate: Callable[[dict], bool],
) -> list[dict]:
    return [student for student in students if predicate(student)]


def is_active_student(student: dict) -> bool:
    return student["active"]


students = [
    {"id": "u1", "active": True},
    {"id": "u2", "active": False},
    {"id": "u3", "active": True},
]

print([x["id"] for x in filter_students(students, is_active_student)])
# ['u1', 'u3']
~~~

Here:

- `filter_students` handles iteration and collecting matching elements.
- `is_active_student` supplies the selection rule.
- Any predicate honoring **`dict → bool`** can be substituted.

### 19.1. When Are Callbacks Helpful?

- A general algorithm needs a swappable comparator or predicate.
- A policy genuinely has multiple real variations.
- You want to test an orchestrator with a lightweight fake callable.
- Independent steps compose without stuffing `if` branches into one function.

### 19.2. When Do Callbacks Obscure Code?

If there is only one check and no variation needed, threading callbacks through multiple layers makes it hard to tell **which rule actually executes**.

Prefer **direct calls and explicit names** for straightforward cases. Add flexibility only for real variation.

## 20. Composing with Objects and Dependency Injection

Composition extends beyond pure functions. A **service object** can coordinate collaborators via clear interfaces.

~~~python
class EnrollmentService:
    def __init__(self, repository, event_publisher):
        self.repository = repository
        self.event_publisher = event_publisher

    def preview(self, student_id, course_id):
        snapshot = self.repository.load_snapshot(student_id, course_id)
        return enrollment_denial_reason(snapshot)
~~~

Here `repository` is passed from outside instead of opening a DB connection inside `preview`—a form of **dependency injection**.

Benefits:

- Tests can pass an in-memory fake repository.
- The service stays ignorant of SQL details.
- Dependencies appear clearly at construction time.
- Implementations can swap without touching domain policy.

### 20.1. Do Not Mistake Dependency Injection for Proof of Correctness

A fake repository can return clean test snapshots while real SQL uses faulty transactions or locking. **Integration tests** remain essential for persistence and concurrency.

### 20.2. Composition vs. Inheritance

**Composition** builds behavior by assembling collaborating components; **inheritance** shares behavior via parent–child class hierarchies.

For example, a system needing multiple fee strategies can compose a `fee_policy` into a service, avoiding deep hierarchies like `BaseFeeCalculator` with many subclasses.

Inheritance still fits well when a genuine **subtype relationship** exists. Avoid dogmas like "composition always good, inheritance always bad." Pick whichever makes **contracts and variations** easiest to understand and test.

## 21. Designing Variants: Shared Core Rules vs. Specific Rules

Suppose a curriculum has two enrollment policies:

- Self-paced courses: enroll if account is active and course is published.
- Cohort-limited courses: additionally require available seats within capacity.

Do not duplicate the entire enrollment workflow when most steps match, yet do not cram everything behind flags like `is_self_paced, has_capacity, is_partner, allow_retry, ...`.

Instead, factor cleanly:

~~~python
def basic_enrollment_reason(account_active, course_published):
    if not account_active:
        return "account_inactive"
    if not course_published:
        return "course_unpublished"
    return None


def capacity_reason(active_count, capacity):
    if active_count >= capacity:
        return "course_full"
    return None
~~~

Each policy composes only its applicable checks:

~~~python
def self_paced_reason(account_active, course_published):
    return basic_enrollment_reason(account_active, course_published)


def limited_class_reason(account_active, course_published, count, capacity):
    base_reason = basic_enrollment_reason(account_active, course_published)
    if base_reason is not None:
        return base_reason
    return capacity_reason(count, capacity)
~~~

These snippets illustrate **splitting shared rules from differences**, without replacing the fuller Section 11–14 model checking `already_enrolled`, input validation, and concurrency.

### 21.1. Avoid Overly Generic Common Rules

Once two variants start evolving independently, let them **own separate pieces** rather than forcing differences through an opaque shared abstraction. Reuse stable parts, not entire use cases forced into uniformity.

## 22. When Rules Change Over Time or Across Versions

A platform may raise an enrollment cap from 20 to 30 for a new term. If historical audits must evaluate past enrollments under the **policy active at the time of enrollment**, reading only the **current config value** produces wrong reports.

### 22.1. Versioned Policies

You can store:

~~~text
policy_version = "enrollment-v3"
effective_from = "2027-01-01"
capacity = 30
~~~

When evaluating, the system resolves **which policy version applies** based on date, course type, or contract terms.

### 22.2. "Single Source of Truth" Does Not Mean "One Forever-Fixed Value"

Authoritative knowledge can be **a version-selection mechanism plus immutable historical policy versions**, rather than a single branch reading whatever setting is latest.

Examples:

- Historical audits evaluate using prior policy versions.
- New enrollments evaluate using the active policy.
- Tests simulate policies for specific dates.

Avoiding duplication must still respect **the temporal dimension of data**.

## 23. One Rule Source Does Not Mean One Physical Deployment

In a monolith, multiple modules can call **one domain function** directly. In a distributed system, a web app and a background service might run **separate deployments** of the same rule.

Options include:

1. **Versioned shared library**, consumed by compatible services.
2. **Authoritative business service**, exposing an API to evaluate or execute the use case.
3. **Data-driven rule definitions**, interpreted by a uniform, versioned engine.
4. **Controlled reimplementation** when differing languages/runtimes require it, guarded by shared contract tests and drift monitoring.

Each entails trade-offs:

| Approach | Benefit | Risk/cost |
| --- | --- | --- |
| Shared library | Identical code across callers | Must coordinate version upgrades and deploys |
| Central policy API | Single authoritative runtime decision point | Adds network dependency, latency, availability risk |
| Data-driven rules | Easy config/version management | Needs strict schema validation and execution tooling |
| Independent implementations | Tech-stack flexibility | Risk of semantic drift; needs shared contract tests |

**One authoritative semantic source** does not always equal **one process**. Account for availability, versioning, resilience, and network overhead.

## 24. Performance When Composing: Which Costs Grow?

Adding a small function call is usually negligible next to DB or HTTP calls, yet no abstraction is completely "free."

### 24.1. Step Counts Can Multiply or Accumulate

Suppose a pipeline has k steps, each scanning all n items:

\[
T(n,k)=\Theta(kn)
\]

if each step takes Θ(n) and runs sequentially, ignoring other costs. For fixed constant k, that is O(n). However, if k grows with input size, do not hide k inside a constant.

### 24.2. Intermediate Data Copies

~~~python
def positives(a):
    return [x for x in a if x > 0]

def squares(a):
    return [x * x for x in a]

def transform(a):
    return squares(positives(a))
~~~

For n elements, each stage allocates a **new list**. Total time is O(n), and auxiliary space for intermediate and output lists can reach O(n).

When streaming is desired:

~~~python
def transformed_values(a):
    for x in a:
        if x > 0:
            yield x * x
~~~

A generator processes items on demand, reducing intermediate memory to O(1) here, **excluding input source and final consumer storage**.

### 24.3. Repeated I/O Queries

~~~python
def active_course_titles(course_ids, repository):
    return [
        repository.get_course(course_id)["title"]
        for course_id in course_ids
    ]
~~~

If `repository.get_course` executes one DB query per ID, n courses generate **n round trips**. Wrapping it inside a list comprehension does not remove network/disk latency.

Use **batch queries** or appropriate caching, while verifying:

- Data freshness and consistency.
- Batch size and SQL/API limits.
- Per-object authorization rules.
- Handling missing records.
- Whether output ordering must be preserved.

**Readability and algorithmic complexity must be evaluated together**, not traded blindly.

## 25. Caching and Memoization: When Is Reusing Results Safe?

**Memoization** saves outputs of previous calls to avoid recomputing them. It works best when outputs depend solely on parameters and **no side effects need repeating**.

~~~python
from functools import lru_cache

@lru_cache(maxsize=None)
def fibonacci(n):
    if n < 2:
        return n
    return fibonacci(n - 1) + fibonacci(n - 2)
~~~

In a bounded-width integer model, memoization cuts naive recursive Fibonacci's exponential call tree down to O(n) evaluated states. For very large integers, account for bit-level cost and stack depth.

### 25.1. Do Not Blindly Cache Decisions Dependent on Live State

~~~python
def enrollment_denial_reason(snapshot):
    ...
~~~

An immutable snapshot evaluates deterministically, yet caching decisions solely by `student_id` and `course_id` fails when live state changes:

- The account might get suspended.
- The course might close.
- Seats might fill up.
- The learner might enroll elsewhere.

Stale cached decisions yield wrong outcomes.

**A function pure in its arguments still makes stale decisions if fed stale cached state.** Define complete cache keys, TTLs or invalidation, and never let a cache bypass authoritative checks at write time.

### 25.2. Caching Does Not Replace Transactions

Even if a cache says a seat is open, two concurrent requests can still race for the last seat. Protect invariants at the authoritative data store.

## 26. Composing Asynchronous Operations

I/O-bound steps often use **async/await** across modern languages. Asynchronous composition must clarify:

- Which steps must **await the prior step**?
- Which steps can run **concurrently**?
- Does one step failing cancel sibling steps?
- Are there timeouts or cancellation policies?
- Can retries trigger duplicate side effects?

### 26.1. Dependency Chains

~~~python
# Illustrative code:
async def load_and_summarize(student_id, repository):
    progress = await repository.fetch_progress(student_id)
    return summarize_progress(progress)
~~~

`summarize_progress` can stay pure, while `fetch_progress` is I/O. Summarizing must await loaded data.

### 26.2. Parallelism Is Not Always Permitted

**Sending an email** and **persisting data** cannot be swapped or run concurrently if emails must not go out before the write commits. Conversely, fetching two independent lookup lists can run concurrently if contracts and backends permit.

When pipelines have side effects, pure-function associativity **does not authorize reordering effects**.

### 26.3. Retries and Idempotency

A timed-out write call might already have committed on the server even though the client lost the response. Retrying without idempotency creates duplicate records or double notifications.

When composing I/O steps, define:

- **Idempotency request keys** where applicable.
- Retryable vs. permanent error classification.
- Bounded retry counts.
- How final state consistency is ensured.
- Per-step logging and tracing.

## 27. Testing Composed Functionality

Multi-step pipelines should be tested at **two levels**:

1. **Unit tests** for individual rules and pure transformations.
2. **Composition/integration tests** verifying steps connect properly with valid types and side effects.

### 27.1. Table-Driven Tests for Enrollment Policy

~~~python
def test_enrollment_policy():
    cases = [
        (
            EnrollmentSnapshot(
                account_active=True,
                course_published=True,
                already_enrolled=False,
                active_count=9,
                capacity=10,
            ),
            None,
        ),
        (
            EnrollmentSnapshot(
                account_active=False,
                course_published=True,
                already_enrolled=False,
                active_count=0,
                capacity=10,
            ),
            "account_inactive",
        ),
        (
            EnrollmentSnapshot(
                account_active=True,
                course_published=False,
                already_enrolled=False,
                active_count=0,
                capacity=10,
            ),
            "course_unpublished",
        ),
        (
            EnrollmentSnapshot(
                account_active=True,
                course_published=True,
                already_enrolled=True,
                active_count=0,
                capacity=10,
            ),
            "already_enrolled",
        ),
        (
            EnrollmentSnapshot(
                account_active=True,
                course_published=True,
                already_enrolled=False,
                active_count=10,
                capacity=10,
            ),
            "course_full",
        ),
    ]

    for snapshot, expected_reason in cases:
        assert enrollment_denial_reason(snapshot) == expected_reason
        assert can_enroll(snapshot) is (expected_reason is None)
~~~

This assumes `EnrollmentSnapshot`, `enrollment_denial_reason`, and `can_enroll` from earlier sections are in scope or imported.

### 27.2. Boundary Conditions to Verify

- `active_count=0, capacity=0` → full (no seats).
- `active_count=capacity−1` with `capacity>0` → one seat remaining if other conditions pass.
- `active_count=capacity` → full.
- Negative `active_count` or `capacity` → invalid input error.
- Boolean passed where integer expected → rejected by validation per contract.
- Multiple failing conditions → returns reason matching defined precedence.
- Already enrolled while seats remain → denied for `already_enrolled`.
- Policy called from two different adapters → identical snapshot produces identical decision.

### 27.3. Property-Based Thinking

Beyond concrete examples, state properties such as:

- Decreasing **capacity** alone never flips a previously full-rejected request into allowed.
- If `account_active=False`, enrollment is never allowed regardless of other fields.
- If `already_enrolled=True`, enrollment is never allowed regardless of capacity.
- For any valid snapshot, `can_enroll(snapshot)` holds iff `enrollment_denial_reason(snapshot) is None`.

Properties expose regressions whenever rules are edited or refactored.

## 28. Testing Orchestration Modules and Infrastructure Contracts

### 28.1. Using Fakes for Dependencies

Suppose an application service loads snapshots from a repository:

~~~python
class FakeEnrollmentRepository:
    def __init__(self, snapshots):
        self.snapshots = snapshots

    def load_snapshot(self, student_id, course_id):
        return self.snapshots[(student_id, course_id)]


def preview_enrollment(repository, student_id, course_id):
    snapshot = repository.load_snapshot(student_id, course_id)
    return enrollment_denial_reason(snapshot)


snapshot = EnrollmentSnapshot(
    account_active=True,
    course_published=True,
    already_enrolled=False,
    active_count=2,
    capacity=5,
)

fake = FakeEnrollmentRepository({
    ("u1", "CS-101"): snapshot,
})

print(preview_enrollment(fake, "u1", "CS-101"))  # None
~~~

Fakes verify that the **service wires data loading to policy evaluation properly**, without needing a real database.

### 28.2. Fakes Do Not Replace Integration Tests

A fake repository can be "too idealized":

- Does not simulate transaction conflicts.
- Does not simulate concurrent data edits.
- Does not enforce unique constraints.
- Does not simulate timeouts or deadlocks.
- Does not mirror how DBs treat `NULL`, foreign keys, or indexes.

Therefore add:

- **Integration tests** against real storage implementations.
- **Concurrency tests** for seat-capacity limits.
- **Contract tests** between interfaces and adapters.
- **End-to-end tests** for critical workflows.

Reusing a policy function prevents rule drift, yet **does not eliminate bugs at wiring and infrastructure boundaries**.

## 29. Refactoring for Reuse Without Changing Behavior

Refactoring restructures internal code **without intentionally altering observable behavior** within the contract.

A safe workflow:

1. **Document existing rules** and call sites.
2. **Write characterization tests** locking down even surprising behaviors protected by the current contract.
3. Compare duplicates to spot **true behavioral differences**.
4. Name and write the contract for the shared rule.
5. Move the rule into **one well-owned function/module**.
6. Replace each duplicate one by one with calls to the shared rule.
7. Verify **evaluation order, errors, and side effects** after every step.
8. Re-run tests and inspect query counts, memory, and latency if composition shifted costs.
9. Plan versioning if multiple services deploy independently.

### 29.1. Distinguishing "Merging Rules" from "Changing Policy"

If the API currently checks `active_count < capacity` while the batch job checks `active_count <= capacity`, the two copies **have different behavior**. Before merging, decide **which rule is correct**, then:

- Record the business decision.
- Write boundary tests at `active_count == capacity`.
- Fix the buggy copy.
- Only then point both callers to the single shared implementation.

Never disguise a **business behavior change** under the label "just a refactor."

### 29.2. Warning Signs to Review After Extraction

- Does the helper take too many parameters?
- Is the shared name meaningful or overly vague?
- Did modules introduce circular imports?
- Does a tiny change force edits across many callers?
- Did policy mix with HTTP formatting or SQL?
- For historical data/versions, did unifying alter past evaluations?

## 30. Common Anti-Patterns

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| Copy–pasting rules across API and batch | Policies drift after editing one copy | Single policy source with contract and tests |
| Merging code solely due to syntax similarity | Unrelated domains become coupled | Separate concepts; keep legitimate differences |
| Flag-heavy generic functions | Combinatorial complexity | Compose named steps and explicit policies |
| `utils` module holding everything | Cross-cutting coupling, blurred roles | Group by semantics and change boundaries |
| `get_*` function silently mutating data | Callers misunderstand side effects | Names/contracts reflect effects accurately |
| Pipeline reordering checks carelessly | Different errors and outputs than before | Lock order with tests and specs |
| Returning `None` for every failure | Cannot distinguish denial from timeout | Meaningful error/result types |
| Calling I/O inside per-item filters | Triggers N+1 queries or many HTTP calls | Batching, proper caching, measure I/O |
| Extracting needless functions | Hard to follow flow, empty wrappers | Extract only when abstraction adds clear value |
| Mixing side effects into pure calculations | Hard to test and retry | Pure policy core, separate orchestration |
| Caching decisions on live mutable state | Stale cache breaks auth or quotas | Read authoritative data, explicit cache invalidation |
| UI validation without backend checks | Security gaps and race conditions | Authoritative transactional checks on write |
| Retrying non-idempotent writes | Duplicate records or double side effects | Idempotency keys and transactional handling |
| Unversioned shared libraries | Services enforce mismatched rule versions | Versioning, contract tests, controlled rollout |
| Assuming fake tests prove transactions | Fails under concurrent contention | Integration and concurrency tests |

## 31. Practice Exercises

### Exercise 1 — Composition Order

Given:

~~~python
def strip_text(s):
    return s.strip()

def require_nonempty(s):
    if not s:
        raise ValueError("empty")
    return s
~~~

For an input of three spaces, what happens when calling `require_nonempty(strip_text(x))`? Why does reversing order to `strip_text(require_nonempty(x))` behave differently?

### Exercise 2 — Input and Output Types

Given \(g:\mathrm{str}\to\mathrm{int}\) and \(f:\mathrm{int}\to\mathrm{bool}\), describe the input and output types of \(f\circ g\). If a function h takes `list[int]`, can h replace f directly without an adapter step?

### Exercise 3 — Duplicated Rules

The enrollment API checks `active_count < capacity`; the batch job checks `active_count <= capacity`. For `capacity=10` and `active_count=10`, what does each return? What step must happen before extracting a shared function?

### Exercise 4 — DRY vs. Syntactic Coincidence

Two modules both check `current < limit`—one for daily email quota, the other for remaining course seats. Should you immediately extract one global policy? Explain using reasons to change and semantics.

### Exercise 5 — Pure Functions vs. Side Effects

Classify both functions:

~~~python
def compute_total(unit_price, quantity):
    return unit_price * quantity

def save_total(repository, order_id, total):
    repository.update_total(order_id, total)
~~~

Which is easier to test via an input/output table? Can both be composed inside a service?

### Exercise 6 — Checking Enrollment Eligibility

Given a valid snapshot:

~~~text
account_active = True
course_published = True
already_enrolled = False
active_count = 12
capacity = 12
~~~

What does `enrollment_denial_reason` return? If `already_enrolled=True` at the same time, which reason returns under the designed precedence?

### Exercise 7 — Concurrent Contention

A course has one seat left. Two requests check concurrently and both pass. Why does sharing one `can_enroll` function fail to prevent over-enrollment? What else is needed beyond the check function?

### Exercise 8 — Splitting Modules

An application reads HTTP JSON, authenticates users, evaluates enrollment policy, writes to DB, and sends emails. Propose three or four responsibility units and identify which can be pure functions.

### Exercise 9 — Pipelines and Memory

Given two functions each allocating a new list up to length n, what are the time and intermediate space complexities of composing them? What can a generator change if transformations stream element by element?

### Exercise 10 — Query Counts

A helper checks permissions with one SQL query inside a loop over n students. Why can code with a single loop still be slow? Suggest two redesign options and caveats.

### Exercise 11 — Caching Decisions

An app caches `can_enroll(student_id, course_id)` for one hour. Meanwhile the course fills up. What goes wrong if the backend uses cached results directly when writing? How do you guard against it?

### Exercise 12 — Policy Versions

Capacity policy changes from 20 to 30 between terms. A report must explain enrollment decisions from the prior term. Why is evaluating against current policy inappropriate?

### Exercise 13 — Errors in Pipelines

A flow runs **parse → validate → fetch from API → persist**. Distinguish malformed input, API timeout, and DB write conflict. Why should all three not return `None` as "no data"?

### Exercise 14 — Refactor vs. Behavior Change

Previously a batch job allowed re-enrollment, creating duplicate records. While unifying onto shared policy, you switch it to deny re-enrollment. Is this a refactor? What must happen before changing it?

### Exercise 15 — Distributed Shared Rules

A Python service and a Java service both enforce learner enrollment eligibility. Name two ways to keep rules consistent and the trade-offs of each.

### Exercise 16 — Generic Function Design

Given:

~~~python
def process(data, mode, strict, notify, use_cache, retry):
    ...
~~~

Point out three design issues with this interface and propose splitting by task or real policies.

## 32. Solution Hints

**Exercise 1.** `require_nonempty(strip_text("   "))` strips first, receives `""`, and raises `ValueError`. `strip_text(require_nonempty("   "))` sees `"   "` is truthy in `require_nonempty`, passes it through, and `strip` returns `""` without raising that error. Transformation order matters.

**Exercise 2.** Composition \(f\circ g:\mathrm{str}\to\mathrm{bool}\). You cannot substitute h expecting `list[int]` directly after g returning `int` without an intermediate step constructing `list[int]` or changing contracts.

**Exercise 3.** API rejects since `10<10` is false; batch accepts since `10<=10` is true. Confirm the intended business rule, write boundary tests at capacity, and only then merge both implementations.

**Exercise 4.** Do not merge into one shared policy yet. Both comparisons look syntactically alike, yet change triggers, errors, and domains differ; you may use low-level operators while keeping **two named domain policies**.

**Exercise 5.** `compute_total` is pure in a suitable arithmetic model and easy to test with input/output tables. `save_total` mutates DB state and needs interface/infrastructure testing. An application service can compute first then persist, defining an explicit error contract.

**Exercise 6.** With `active_count=capacity`, the reason is `course_full`. If `already_enrolled=True` simultaneously, because `already_enrolled` is checked before capacity, it returns `already_enrolled`.

**Exercise 7.** Both requests read the stale snapshot showing one seat free; pure-function accuracy cannot stop data from changing between check and write. Use transactions, conditional seat-count updates, suitable locking/isolation, and unique constraints.

**Exercise 8.** Split into: HTTP adapter parsing/validating format; domain policy evaluating rules; application service orchestrating; repository and notification adapters doing I/O. Data normalization and policy evaluation can stay pure once inputs are loaded.

**Exercise 9.** If each stage scans all n items into new lists, time is O(n) and auxiliary memory for intermediate/result lists is O(n). Generators can reduce intermediate memory to O(1) when consumed sequentially; total RAM still depends on input/output storage.

**Exercise 10.** It issues n SQL round trips, each incurring latency. Batch queries across multiple learners or build suitable indexes/caches, while preserving permissions, consistency, batch size limits, and missing-data rules.

**Exercise 11.** Stale cache entries can report open seats after the course fills. The backend must read authoritative state and guard capacity inside a transaction/constraint on write; caches should only assist UX or bounded read optimization.

**Exercise 12.** Historical reports must evaluate under the policy version active when the decision occurred if required by business rules. Applying the new policy misexplains historical outcomes.

**Exercise 13.** Parse/validate failures are invalid inputs; timeouts are infrastructure issues potentially needing retries; DB conflicts need transaction retries or concurrency error responses. Returning `None` hides causes and leaves callers unable to react appropriately.

**Exercise 14.** No. Changing from allowing duplicates to denying them alters business behavior. Confirm the intended rule, address legacy duplicate records, add tests, and roll out the policy change deliberately alongside or ahead of refactoring.

**Exercise 15.** Option 1: **shared policy evaluation service** with a versioned API, trading network latency and availability coupling. Option 2: **two implementations governed by one specification and shared contract tests**, trading synchronization overhead and drift monitoring. When services share a language, versioned shared libraries also work.

**Exercise 16.** `process` is a vague name; flags create combinatorial complexity; side effects (`notify`/`retry`/`cache`) mix with business variations. Split into `validate_data`, `evaluate_policy`, `persist_result`, and `schedule_notification` with typed configs where genuinely needed—avoiding pointless pass-through helpers.

## 33. Checklist Before Shipping Composed Features

### Semantics and Contracts

- [ ] Do function names clearly reflect intent?
- [ ] Does each step's output match the next step's expected input?
- [ ] Are units, domains, `None`, and invalid inputs specified?
- [ ] Are transformation and validation orders preserved?
- [ ] Are domain rejections distinguished from raised errors?
- [ ] Are state mutations and I/O explicit?

### Avoiding Duplication

- [ ] Are duplicated **business rules** distinguished from accidental syntax similarity?
- [ ] Do channels sharing decisions call a single policy source?
- [ ] Do any copies differ in comparison operators or branches?
- [ ] Can the rule be tested in isolation?
- [ ] Are legitimate differences across domains preserved?
- [ ] Have premature abstractions and bloated `utils` modules been avoided?

### Systems and Performance

- [ ] Are client-side rules re-verified by the backend on write?
- [ ] Do transactions and DB constraints guard concurrent contention?
- [ ] Are network errors, retries, and idempotency handled properly?
- [ ] Are there N+1 query risks or excessive intermediate copies?
- [ ] If caching is used, are expiration/invalidation and final write checks in place?
- [ ] Do services use consistent policy versions within scope?
- [ ] Are decisions, persistence, and notifications cleanly separated?

### Testing and Maintenance

- [ ] Are there unit tests for policies and transformations?
- [ ] Are there tests covering the full pipeline?
- [ ] Are there integration/concurrency tests for the DB layer?
- [ ] Have boundary values, denial reasons, and multi-condition failures been tested?
- [ ] Is refactoring kept separate from behavioral changes?
- [ ] Can a maintainer point to **one authoritative place** to update a rule when requirements change?

## 34. Summary

**Function composition** builds complex behavior from small steps with clear contracts. Mathematical composition \(f\circ g\) highlights input–output compatibility and execution order. In programs, this extends to **data transformation pipelines**, **orchestration functions**, **application services**, and **cohesive modules**.

**Avoiding duplicated business rules** means identifying business knowledge needing **one authoritative definition**. It is not a call to merge every similar snippet into one giant helper: distinct domains need distinct rules, and overly broad abstractions add maintenance drag.

Applied to course enrollment, **pure policy functions** unify decisions, **orchestrating services** compose steps, and **data transactions** guard invariants under concurrency. Tests, contracts, policy versioning, and I/O cost analysis ensure reuse never compromises correctness.

The central question is not merely **"how many functions did we extract?"**, but **"where is each rule defined, under what contracts do steps compose, and what guarantees the entire workflow remains right as data, users, and systems evolve?"**
