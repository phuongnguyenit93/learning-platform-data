# Writing Clear Code: Naming, Function Length, and Nesting Depth

A program can run right today and still be painful to maintain tomorrow. Returning to a 180-line function full of single-letter variables and five nested levels of conditionals forces readers to hold too many details in their heads just to understand one small decision. Seemingly simple changes—adding a business rule, handling missing data, or fixing an authorization bug—thus become slow and prone to introducing new defects.

**Clear code** helps readers deduce **intent**, **what data represents**, **where control flow goes**, and **which invariants must always hold** without guessing. Three effective levers are **meaningful naming**, **keeping each function focused on one easily described responsibility**, and **reducing unnecessary nesting**. They complement function contracts, modular organization, testing, and data-structure selection.

This lesson belongs to the **Programming Foundations** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. It connects coding style with computational thinking, logic, algorithms, data structures, and complexity, while examining how code style impacts databases, operating systems, networking, error handling, and practical engineering problems.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Name variables, functions, classes, and constants by **role, domain meaning, units, and scope**.
2. Spot vague names, misleading names, or names leaking unnecessary implementation details.
3. Evaluate function length using **cohesion**, number of responsibilities, and reasoning difficulty rather than line count alone.
4. Distinguish **extracting functions to clarify intent** from mechanical splitting that creates pointless wrappers.
5. Flatten nesting using **guard clauses, early returns, continue, helper functions**, and well-structured conditions.
6. Trace how conditional branches affect **execution paths, invariants, exceptions, and data types**.
7. Refactor while preserving behavior using **characterization tests** and boundary tests.
8. Identify trade-offs among readability, performance, testability, and business semantics.
9. Conduct evidence-based code reviews without enforcing line counts or nesting limits as rigid absolutes.

## 2. What Does "Clear" Mean?

Code can be considered clear when a maintainer can answer five questions:

1. **What is this data?** What type, unit, bounds, and domain meaning does it carry?
2. **What does this function do?** Can it be summarized in one short, accurate sentence?
3. **Why does it do that?** Which business rule or technical constraint drives the condition?
4. **What happens on abnormal input?** Return a value, raise an error, skip, or retry?
5. **What must hold afterward?** What outputs, mutated states, and invariants are guaranteed?

"Clear" does not mean **shortest code**. A clever one-line expression can be harder to read than five lines spelling out steps. Conversely, a small, straight, well-named function can be clearer than splitting it into ten one-line functions that force readers to jump across files.

### 2.1. Cognitive Load

When reading code, a reader must track:

- Which variables are live in the current scope.
- Which conditions have already been checked.
- Which branches can still execute.
- Which values have been transformed.
- Which states or side effects may change.

When every nested branch adds another condition to remember, **cognitive load** rises. Good names and clean function structure relieve readers from reconstructing intent from scratch.

### 2.2. Clear Code Is Part of Correctness

An authorization check with deep nesting, double negations, and ambiguous exception handling is not merely "ugly style." It makes verifying whether **a blocked user can slip past the permission check** difficult.

Similarly, naming a timeout without units leads to scaling off by a factor of a thousand; calling a check **is_valid** when it only tests "non-empty" misleads callers into assuming full validation already happened.

**The goal of clear style is reducing misunderstanding and wrong edits**, not satisfying an isolated aesthetic checklist.

## 3. Naming: Turning Source Code into a Mini-Language

Names are part of the **communication interface** between writer and reader, not just labels for the compiler to locate data.

Compare:

~~~python
def f(a, b):
    return a * b
~~~

and:

~~~python
def calculate_line_total(unit_price, quantity):
    return unit_price * quantity
~~~

Both perform the same multiplication, yet the second lets readers infer **unit price**, **quantity**, and **line total**. It also prompts useful domain questions: does unit price include tax, which currency applies, and is rounding needed?

A good name does not replace a full data contract, yet **brings intent to the surface**.

### 3.1. Goals of Naming

Names should:

- **Distinguish** one entity from another.
- **Indicate role** without the reader inspecting implementation details.
- **Use consistent terminology** within the same domain.
- **Avoid misleading** readers about type, units, purity, or side effects.
- **Match scope:** local loop counters differ from public data fields.

### 3.2. Avoid Overly Generic Names for Important Data

| Vague name | Problem | More meaningful name |
| --- | --- | --- |
| data | Does not say what data | enrollment_rows, course_catalog |
| item | Unclear object | current_course, invoice_line |
| tmp | Unclear temporary purpose | normalized_email, cached_total |
| value | No unit or role | duration_ms, capacity_limit |
| flag | Unclear what is being checked | is_archived, has_consent |
| process | Unclear outcome | validate_submission, send_report |
| handle | Unclear scenario | retry_failed_upload, record_login_attempt |
| result | Too vague in long functions | eligible_recipients, shortest_path |

Words like **result** or **data** are not always wrong. In a three-line function, **result** can be completely unambiguous. Judge by **scope and context available** at the read site.

## 4. Naming by Role: Nouns, Verbs, and Predicates

A helpful convention:

- **Variables and objects:** nouns or noun phrases.
- **Action functions:** verbs or verb phrases.
- **Predicate functions:** names reflecting a true/false question.
- **Types and classes:** nouns representing a concept.
- **Constants:** names expressing an invariant rule within their scope.

Example:

~~~python
MAX_ACTIVE_ENROLLMENTS = 5

def count_active_enrollments(enrollments):
    return sum(1 for record in enrollments if record["is_active"])

def can_enroll(active_count, enrollment_limit):
    return active_count < enrollment_limit
~~~

**count_active_enrollments** tells you it **counts**. **can_enroll** asks about **eligibility/permission**. **MAX_ACTIVE_ENROLLMENTS** states a threshold, unlike an arbitrary magic number in data.

### 4.1. Condition Names Should Express Propositions

Compare:

~~~python
if user:
    ...
~~~

and:

~~~python
if user is not None:
    ...
~~~

The first skips **falsy** values like empty dictionaries, whereas the second accurately tests "was an object provided or not."

Likewise:

~~~python
if is_authenticated and has_course_access:
    ...
~~~

reads better than:

~~~python
if a and b:
    ...
~~~

and causes fewer mistakes when conditions contain multiple negations.

### 4.2. Name Functions After What They Actually Guarantee

A function named **validate_email** may be assumed to validate syntax, policy, and mailbox ownership. If it only trims whitespace and checks non-empty, **normalize_nonempty_email** or **nonempty_email_or_none** is much more accurate.

Never choose a name stronger than **what the function actually proves**.

## 5. Context Determines Name Length

Long names are not automatically good; short names are not automatically bad.

In a small loop:

~~~python
for i in range(len(scores)):
    print(i, scores[i])
~~~

**i** is clear because its scope is tiny and its index role is obvious. Yet if a long function simultaneously uses i, j, k, x, and y for unrelated purposes, readers struggle to follow.

Compare:

~~~python
for student_id, completed_lessons in progress_by_student.items():
    if completed_lessons >= required_lessons:
        eligible_student_ids.append(student_id)
~~~

Longer names tell readers immediately what each variable represents.

### 5.1. Wider Scope Calls for Clearer Names

- Temporary variable spanning two lines: can be short if unambiguous.
- Parameter used across many branches: should state its role.
- Public attributes or API functions: must be stable and clear to all callers.
- Cross-module names: align with shared domain vocabulary.

### 5.2. Avoid Repeating Already-Known Context

~~~python
class Course:
    def course_title_for_course(self):
        ...
~~~

Inside `Course`, **title** or **get_title** suffices if it simply retrieves the title. Conversely, if it returns a **localized title**, **localized_title** or **title_for_locale** adds useful information.

The goal is **increasing signal, reducing noise**, not "longer is always better."

## 6. Domain Vocabulary and Consistency

A system may distinguish separate concepts:

- **Course:** a course.
- **Lesson:** a lesson.
- **Enrollment:** an enrollment record.
- **Submission:** a submitted assignment.
- **Attempt:** one try/attempt.
- **Completion:** completion status or event.

Never use these words interchangeably if they denote distinct objects.

For example, **active_enrollment_count** is not **active_student_count** if a learner can enroll in multiple courses. Mixing those names causes quota bugs.

### 6.1. One Term per Concept

If you already use **student_id**, do not switch to **learner_code**, **student_key**, and **user_ref** in the same workflow if they refer to the same identifier kind. Switching names forces readers to wonder whether a conversion happened.

Conversely, **account_id** and **student_id** may truly be distinct identifiers; do not force them into one name just for superficial "uniformity."

### 6.2. Avoid Naming After Unnecessary Implementation Details

A function **get_courses_from_mysql** fits a MySQL adapter layer, yet if it serves as the domain data port, **list_available_courses** avoids coupling to one storage technology.

Distinguish:

- **Domain layer:** names express business rules/concepts.
- **Infrastructure layer:** names can mention protocols, caches, queries, or technologies.

Do not hide technology when callers need to know key operational traits—for instance, **fetch_remote_courses** warns that the call crosses a network.

## 7. Units and Value Domains Must Be Explicit

The name **timeout** leaves unclear whether it is in seconds, milliseconds, or microseconds. If two parts of a system use different units, errors can be off by a factor of a thousand.

~~~python
request_timeout_ms = 2500
retry_delay_seconds = 2.5
max_payload_bytes = 10 * 1024 * 1024
completion_ratio = 0.75
completion_percent = 75
~~~

Distinguish **0–1 ratios** from **0–100 percentages**. Also distinguish **absolute deadlines** from **durations**:

~~~python
from datetime import datetime, timedelta, timezone

started_at = datetime.now(timezone.utc)
timeout_duration = timedelta(seconds=30)
deadline_at = started_at + timeout_duration
~~~

### 7.1. Types Can Help Enforce Units

In larger systems, dedicated value types can represent durations, currencies, or byte sizes instead of passing raw integers everywhere.

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class DurationMs:
    value: int

def configure_timeout(timeout: DurationMs):
    if timeout.value < 0:
        raise ValueError("Timeout must be non-negative")
    return timeout.value
~~~

This illustrates clarifying data domains; in real systems, decide where types are validated and consider standard time libraries.

**Clear names and strong types reinforce each other.** Never rely solely on comments to prevent unit errors.

## 8. Boolean Names: Avoid Double Negations

Example:

~~~python
if not is_not_verified:
    allow_submission()
~~~

Readers have to resolve two negations mentally. When the true state is **verified**, use:

~~~python
if is_verified:
    allow_submission()
~~~

However, renaming must preserve meaning. **is_verified**, **is_valid**, and **can_submit** are not automatically equivalent:

- is_verified: passed a specific verification step.
- is_valid: satisfies a set of validation rules.
- can_submit: currently has permission or ability to submit.

### 8.1. Turn True/False Questions into Meaningful Variables

~~~python
has_remaining_attempts = attempts_used < max_attempts
is_submission_open = opened_at <= now < closed_at

if has_remaining_attempts and is_submission_open:
    accept_submission()
~~~

Both names express **business rules**, sparing readers from decoding comparisons at every use.

### 8.2. Do Not Pack Too Many Flags into One Function

~~~python
def generate_report(data, fast=False, compact=False, cached=False, strict=True):
    ...
~~~

A call **generate_report(data, True, False, True, False)** is opaque. If flags trigger meaningfully distinct modes, consider:

- Requiring keyword arguments at call sites.
- Using a typed configuration object.
- Splitting genuinely distinct behaviors into separate named functions.
- Rejecting invalid flag combinations.

Avoid building heavy configuration classes for a small function with one obvious option.

## 9. Consistent Naming Conventions and Style

Conventions make code easier to scan because readers immediately recognize symbol kinds.

In Python, common conventions include:

| Kind | Typical form | Example |
| --- | --- | --- |
| Variables, functions | snake_case | active_course_count, load_student |
| Classes/types | PascalCase | EnrollmentRecord, CourseCatalog |
| Module-level constants | UPPER_SNAKE_CASE | MAX_RETRIES |
| Convention-internal attributes | Leading underscore | _cached_tokens |
| Type parameters (if needed) | Per project style | StudentId, T |

In Java, JavaScript, or Go, conventions differ. **Never copy Python conventions mechanically into other languages.** Follow the conventions of the target language and existing codebase.

### 9.1. Abbreviations

Universal abbreviations like **id**, **url**, **http** are clear in context. Yet ad-hoc abbreviations like **usrEnrCnt** confuse newcomers.

Prefer **student_enrollment_count** when meaning matters and scope is not tiny.

### 9.2. Do Not Append Meaningless Numbers

~~~python
user1 = ...
user2 = ...
value3 = ...
~~~

If two objects play different roles, name their roles:

~~~python
requesting_user = ...
resource_owner = ...
previous_total = ...
~~~

If you genuinely have a collection of homogeneous items, a list or iterator beats numbered variables.

## 10. A Function Is a Unit of Intent

A good function lets readers answer: **"To achieve what goal does the system call this function?"**

Example:

~~~python
def eligible_students(progress_by_student, min_completed_lessons):
    return [
        student_id
        for student_id, completed in progress_by_student.items()
        if completed >= min_completed_lessons
    ]
~~~

The name states the result, parameters state threshold and input data, and behavior is predictable.

By contrast:

~~~python
def run(x):
    ...
~~~

communicates almost no intent, especially if the function also writes to a database, calls APIs, and sends emails.

### 10.1. Inputs, Outputs, and Side Effects

When evaluating a function, ask:

- Which parameters are **required inputs**?
- Does it **return a value** or **mutate state**?
- Which **exceptions** can it raise?
- Can it be called repeatedly with the same result?
- Does it access external systems (network, files, database)?

For instance, **get_user** implies retrieval, yet does not say whether it hits the network, queries a database, or reads a cache. Where I/O affects caller decisions, names, interfaces, and docs should make it clear.

### 10.2. Pure Functions vs. Functions with Side Effects

Pure functions derive outputs from inputs without modifying externally observable state under suitable assumptions. They are easy to test.

~~~python
def calculate_discounted_price(price, discount_ratio):
    return price * (1 - discount_ratio)
~~~

This function has a side effect:

~~~python
def save_discounted_price(repository, product_id, new_price):
    repository.update_price(product_id, new_price)
~~~

Programs do not need to consist solely of pure functions. However, **separating computation from I/O where appropriate** reduces dependencies tests must fake.

## 11. Function Length: No Absolute Line Threshold

Beginners often ask "what is the max number of lines a function should have?" No single number fits every language and problem.

A 12-line function packed with flags, branches, and hidden side effects can be harder to understand than a 35-line function of clear sequential steps serving one responsibility.

Instead of just counting lines, examine:

1. Does the function have **one goal expressible in a single sentence**?
2. Are steps inside at a consistent **level of abstraction**?
3. Are there multiple **independent reasons for the function to change**?
4. Are there many hard-to-follow branches, long-lived variables, or hidden states?
5. Can important rules be tested without mocking multiple systems?
6. Can readers grasp the main flow from the top without reading every infrastructure detail?

### 11.1. Signs a Function Has Too Many Responsibilities

~~~python
def process_submission(submission, database, email_client):
    # Validate format, submission permissions, grading, saving grade,
    # updating progress, sending email, writing audit log, retrying...
    ...
~~~

This function may be mixing:

- **Validation**.
- **Authorization**.
- **Business rules**.
- **Persistence**.
- **Notification**.
- **Retry and logging**.

Each concern can change for different reasons and has different testing needs. Extracting well-named steps clarifies what happens.

### 11.2. When a Longer Function Is Reasonable

An algorithm with sequential steps maintaining one cohesive invariant, minimal branching, and clean local data may read better together. If splitting forces passing dozens of parameters or creating convoluted intermediate layers, reconsider the split point.

**The goal is reducing reasoning effort, not hitting a line-count quota.**

## 12. Cohesion: Do the Lines Serve One Purpose Together?

**Cohesion** measures how closely parts of a unit work together toward a single purpose.

Example:

~~~python
def normalize_course_code(raw_code):
    code = raw_code.strip()
    code = code.upper()
    return code.replace(" ", "-")
~~~

The steps belong tightly together: all normalize a course code per defined rules.

By contrast:

~~~python
def normalize_and_save_and_notify(raw_code, repository, email_client):
    ...
~~~

The name reveals three responsibilities. It can split into:

~~~python
def normalize_course_code(raw_code):
    ...

def store_course_code(repository, course_id, normalized_code):
    ...

def notify_course_change(email_client, course_id):
    ...
~~~

coordinated by a higher-level orchestrator. Still, splitting prematurely or interpreting "single responsibility" as **one line per function** harms readability.

### 12.1. One Reason to Change Is Not One Line of Code

A function may need to:

- Validate inputs.
- Compute.
- Build the return value.

If those three steps form one cohesive **simple business rule**, keeping them together can still have high cohesion.

### 12.2. Name Before Extracting

If you cannot name a block of lines with a **meaningful intent**, it may not yet be a real abstraction. Names like **step_1**, **helper_2**, or **do_part** usually confuse readers.

Before creating a new function, write one sentence:

> Which question does this function answer, or which action does it complete?

If you cannot answer, rethink the responsibility boundary.

## 13. Abstraction Levels: Do Not Mix "What" with "How"

A high-level orchestration function should read like a **business workflow**, rather than interleaving low-level details.

Workflow example:

~~~python
def publish_course(course_id, repository, notifier):
    course = repository.get(course_id)
    ensure_course_can_be_published(course)
    repository.mark_published(course_id)
    notifier.notify_subscribers(course_id)
~~~

Reading this function reveals the steps at a glance:

1. Fetch the course.
2. Verify preconditions.
3. Mark it published.
4. Notify subscribers.

Details of checking conditions live in a domain-named helper:

~~~python
def ensure_course_can_be_published(course):
    if not course["title"].strip():
        raise ValueError("Missing title")
    if not course["lessons"]:
        raise ValueError("Course has no lessons yet")
~~~

### 13.1. Still Consider System Consistency

The snippet above **only illustrates splitting responsibilities**, not a complete atomic publishing transaction. If the DB write succeeds and notification fails, you still need retry policies, outboxes, or publishing states. Splitting functions does not automatically make side effects atomic.

In real engineering, we want both **readable code** and **correct system behavior**. Good names never substitute for transaction design.

### 13.2. Avoid Passing Through Trivial Wrapper Functions

~~~python
def publish_course(course_id):
    return do_publish(course_id)

def do_publish(course_id):
    return execute_publish(course_id)
~~~

When intermediate layers add no new contract, policy, or useful abstraction, extra hops only force readers to trace through more files.

**Abstract meaningful intent, not just to shrink line count.**

## 14. Parameters and Return Values Also Affect Clarity

A function with too many same-typed parameters is easily miscalled:

~~~python
def allocate_quota(user_id, course_id, max_count, current_count, allow_override):
    ...
~~~

If **max_count** and **current_count** are swapped, nothing immediately catches it because both are integers. Improve by:

- Naming clearly and using **keyword arguments** at call sites.
- Grouping parameters belonging to one concept into a type.
- Removing unused fields.
- Encoding domain constraints in types or validation.

Example:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class QuotaState:
    active_enrollments: int
    enrollment_limit: int

def can_enroll(quota: QuotaState) -> bool:
    return quota.active_enrollments < quota.enrollment_limit
~~~

### 14.1. Return Meaningful Results Instead of Ambiguous Tuples

~~~python
def check_submission(submission):
    # Illustrative example: return outcome with reason.
    if not submission["content"]:
        return False, "empty_content"
    return True, None
~~~

For richer statuses, define a result type:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class ValidationResult:
    is_valid: bool
    reason: str | None
~~~

Note that **str | None** union syntax requires Python 3.10+. In older environments, use compatible typing annotations.

### 14.2. Do Not Overload One Return Value with Multiple Meanings

If a function returns **None** for "not found" and also returns None on "network timeout," callers cannot tell them apart. Define a clear contract:

- Not found: None or an explicit result variant.
- Input error: ValueError or validation result.
- Infrastructure error: dedicated exception or error state.

Keep the interface consistent; not every failure belongs in None.

## 15. What Is Nesting Depth and Why Care?

**Nesting depth** is the number of nested control-flow levels a reader must track: `if` inside `for`, `if` inside `if`, `try` inside `while`...

Example:

~~~python
def has_access(user, course):
    if user is not None:
        if user["is_active"]:
            if course is not None:
                if course["is_published"]:
                    if course["id"] in user["enrolled_course_ids"]:
                        return True
    return False
~~~

Though short in line count, understanding **return True** requires mentally holding five nested conditions at once.

### 15.1. Why Is Deeper Usually Harder to Read?

The structure buries the **success path** at the deepest level, scattering rejection outcomes along outer branches.

An equivalent implementation on the defined input domain **returns early on unmet conditions**:

~~~python
def has_access(user, course):
    if user is None or course is None:
        return False

    if not user["is_active"]:
        return False

    if not course["is_published"]:
        return False

    return course["id"] in user["enrolled_course_ids"]
~~~

The new function still checks every rule while keeping the main flow at one indentation level.

### 15.2. Not All Nesting Is Bad

A `for` loop inside a `for` loop may naturally match a pairwise problem. A `try` inside a loop processing records may reflect "one failing record must not abort the batch."

Never flatten nesting if flattening **changes semantics** or obscures an important error-handling boundary.

**Question to ask:** Can we reduce how many conditions readers must remember simultaneously while keeping semantics identical?

## 16. Guard Clauses and Early Returns

A **guard clause** checks an exclusionary condition at the top of a function or step, exiting quickly when unmet.

~~~python
def calculate_completion_ratio(completed_lessons, total_lessons):
    if total_lessons <= 0:
        raise ValueError("total_lessons must be positive")

    if completed_lessons < 0 or completed_lessons > total_lessons:
        raise ValueError("completed_lessons out of valid range")

    return completed_lessons / total_lessons
~~~

Benefits:

- Abnormal conditions appear up front.
- Main logic sits at shallow indentation.
- Input contracts stand out immediately.
- Boundary test cases map cleanly to each guard.

### 16.1. `return`, `raise`, and `continue` Differ

| Construct | Effect |
| --- | --- |
| **return** | Exits the current function, optionally returning a value |
| **raise** | Raises an exception; handling depends on callers |
| **continue** | Skips the rest of the current loop iteration, advances to next |
| **break** | Exits the nearest enclosing loop |
| **pass** | No-op placeholder; does not alter control flow |

Never replace **raise** with **return None** just to shorten a function: that alters the error contract and hides invalid data.

### 16.2. Do Early Returns Cause Too Many Branches?

They add exit points, which is not inherently bad. Three clear guard clauses often beat a mutable **result** variable reassigned across nested blocks down to the end.

However, dozens of scattered returns with interleaved side effects and complex cleanup deserve rethinking. The golden rule is **every exit path must preserve invariants and release resources**.

## 17. Flattening Loops with `continue`

A common pattern:

~~~python
def active_student_ids(students):
    result = []

    for student in students:
        if student["is_active"]:
            if student["has_valid_id"]:
                if not student["is_blocked"]:
                    result.append(student["id"])

    return result
~~~

Can be written as:

~~~python
def active_student_ids(students):
    result = []

    for student in students:
        if not student["is_active"]:
            continue
        if not student["has_valid_id"]:
            continue
        if student["is_blocked"]:
            continue

        result.append(student["id"])

    return result
~~~

Each guard filters out one ineligible case. The main action stands clearly at the bottom.

### 17.1. Never Reorder Checks Arbitrarily

Order sometimes matters because:

- One field may not exist unless an earlier check passed.
- A check may have side effects, network calls, or DB queries.
- A cheap check belongs before an expensive one.
- A security/validation prerequisite must run first.

For example:

~~~python
if user is None:
    return False

if user["is_active"]:
    ...
~~~

differs sharply from accessing **user["is_active"]** before checking whether user exists.

In Python, **and** and **or** short-circuit left-to-right; regrouping conditions can alter behavior if the right-hand side raises exceptions or has side effects.

## 18. Complex Conditions: Name the Policy

Consider:

~~~python
if (is_owner or is_admin) and not is_suspended and resource_is_visible:
    grant_access()
~~~

As access rules grow, expressions lengthen. Extract meaningful parts into named variables:

~~~python
has_management_role = is_owner or is_admin
account_can_act = not is_suspended

if has_management_role and account_can_act and resource_is_visible:
    grant_access()
~~~

Or move the rule into a function:

~~~python
def can_manage_resource(is_owner, is_admin, is_suspended, is_visible):
    has_management_role = is_owner or is_admin
    return has_management_role and not is_suspended and is_visible
~~~

### 18.1. Operator Precedence

In Python, **not**, **and**, and **or** have distinct precedence levels. Never rely on readers' memory for critical policy expressions.

~~~python
# Different:
can_edit = is_admin or (is_owner and not is_blocked)
can_edit = (is_admin or is_owner) and not is_blocked
~~~

In the first line, **admins bypass the `not is_blocked` check**. In the second, blocked accounts cannot edit even if admin. This is a **business and security difference**, not merely formatting.

### 18.2. Decision Tables for Multi-Rule Logic

| Admin | Owner | Blocked | Can edit under "blocked always denied"? |
| --- | --- | --- | --- |
| No | No | No | No |
| No | Yes | No | Yes |
| Yes | No | No | Yes |
| Yes | Yes | No | Yes |
| No | Yes | Yes | No |
| Yes | Yes | Yes | No |

Tables make key combinations visible and drive test cases. With priority-ordered rules, a **decision table** or explicit rule sequence often beats a long `if` expression.

### 18.3. Do Not Hide I/O Inside a Boolean Condition

~~~python
if is_active and fetch_permission_from_remote_service(user_id):
    ...
~~~

The helper might incur network latency or timeouts. Separate explicitly:

~~~python
if not is_active:
    return False

permission = permission_service.fetch(user_id)
return permission.can_view
~~~

Under an appropriate contract, separating makes **infrastructure calls explicit** and enables targeted error handling.

## 19. Reducing Nesting with Helper Functions: Choosing Meaningful Boundaries

Example filtering submissions:

~~~python
def collect_accepted_submissions(submissions):
    accepted = []

    for submission in submissions:
        if submission["student_is_active"]:
            if submission["course_is_open"]:
                if submission["has_required_fields"]:
                    if not submission["is_duplicate"]:
                        accepted.append(submission)

    return accepted
~~~

Group the eligibility rules into a predicate:

~~~python
def is_eligible_submission(submission):
    if not submission["student_is_active"]:
        return False
    if not submission["course_is_open"]:
        return False
    if not submission["has_required_fields"]:
        return False
    return not submission["is_duplicate"]


def collect_accepted_submissions(submissions):
    return [
        submission
        for submission in submissions
        if is_eligible_submission(submission)
    ]
~~~

The caller shows **filtering intent**, and the eligibility rules can be unit-tested separately.

Note that **is_eligible_submission** here relies on precomputed flags; it **does not re-verify** their truthfulness. Real systems must verify authoritative sources for these fields, especially if coming from clients or untrusted inputs.

### 19.1. Split by Cohesion, Not Every `if`

Avoid creating:

~~~python
def is_active(x):
    return x["student_is_active"]

def is_open(x):
    return x["course_is_open"]

def has_fields(x):
    return x["has_required_fields"]
~~~

just to shorten one function, if these wrappers add no domain check, contract, or reuse. One **is_eligible_submission** capturing a complete rule beats a web of one-field getters.

## 20. Nested Loops: When to Use `any`, `all`, or a Better Data Structure

Suppose we check whether a student is enrolled in a course:

~~~python
def has_enrollment(enrollments, student_id, course_id):
    for enrollment in enrollments:
        if enrollment["student_id"] == student_id:
            if enrollment["course_id"] == course_id:
                return True
    return False
~~~

Combine the condition:

~~~python
def has_enrollment(enrollments, student_id, course_id):
    return any(
        entry["student_id"] == student_id
        and entry["course_id"] == course_id
        for entry in enrollments
    )
~~~

**any** stops as soon as a match is found. This is concise and clear for readers familiar with Python and short-circuiting.

### 20.1. Avoid Overusing Comprehensions

A comprehension with multiple `if` and `for` clauses, complex transforms, or side effects is harder to read than a regular loop.

~~~python
# When rules involve multiple steps, an explicit loop is often clearer:
normalized_ids = []
for raw_id in ids:
    if raw_id is None:
        continue

    normalized = raw_id.strip().upper()
    if not normalized:
        continue

    normalized_ids.append(normalized)
~~~

Choose the form that clarifies **data flow and error rules**, not the fewest lines.

### 20.2. Data Structures Change Complexity

If checking membership repeatedly across hundreds of thousands of enrollments, scanning O(n) per lookup gets slow. Build a set:

~~~python
enrollment_keys = {
    (entry["student_id"], entry["course_id"])
    for entry in enrollments
}

is_enrolled = (student_id, course_id) in enrollment_keys
~~~

Set lookup averages O(1) at the cost of O(n) extra memory to build; also factor in data updates and index construction cost.

**Clear code is not only formatting loops—it also means choosing data structures suited to the task.**

## 21. End-to-End Refactoring Case: Selecting Course Notification Recipients

Consider selecting recipients when a course is published.

### 21.1. Specification Before Editing Code

Inputs:

- **users**: list of users, each with **id**, **active**, **wants_updates**, **email**.
- **published_course_ids**: set of published course IDs.
- **enrollments**: set of **(user_id, course_id)** pairs representing enrollments.
- **course_id**: target course to notify.

Select a user only when:

1. The course is published.
2. The user is active.
3. The user opted into updates.
4. Email is not None and not whitespace-only.
5. The user is enrolled in the course.

Output is a list of **(user_id, normalized_email)** preserving **input user order**. Email is **stripped of leading/trailing whitespace only**; no claim is made of full RFC validation or mailbox ownership.

Domain assumptions for behavior comparison: every user has required keys; email is **str or None**; lookup sets are valid; no requirement to deduplicate repeated user records automatically.

### 21.2. Deeply Nested Version

~~~python
def select_recipients_nested(users, published_course_ids, enrollments, course_id):
    recipients = []

    if course_id in published_course_ids:
        for user in users:
            if user["active"]:
                if user["wants_updates"]:
                    if user["email"] is not None:
                        if user["email"].strip() != "":
                            if (user["id"], course_id) in enrollments:
                                recipients.append(
                                    (user["id"], user["email"].strip())
                                )

    return recipients
~~~

Correct within the stated domain, yet heavily nested:

- Published check wraps the entire loop.
- Rejection conditions appear as nested wrappers.
- Append sits deep inside.
- **strip** executes twice on valid records.

Not "unmaintainable," yet clearly improvable.

### 21.3. Flattened Version Using Guards and Meaningful Helpers

~~~python
def nonempty_email_or_none(email):
    if email is None:
        return None

    normalized = email.strip()
    return normalized if normalized else None


def select_recipients(users, published_course_ids, enrollments, course_id):
    if course_id not in published_course_ids:
        return []

    recipients = []

    for user in users:
        if not user["active"]:
            continue

        if not user["wants_updates"]:
            continue

        email = nonempty_email_or_none(user["email"])
        if email is None:
            continue

        enrollment_key = (user["id"], course_id)
        if enrollment_key not in enrollments:
            continue

        recipients.append((user["id"], email))

    return recipients
~~~

Key differences:

- **Published guard** at the top; the rest runs only for published courses.
- Ineligible cases exit via **continue**, eliminating deep nesting.
- **nonempty_email_or_none** clarifies that normalization only trims and checks non-empty.
- **enrollment_key** explains the lookup tuple.
- Each email is stripped once if the user passes the first two checks.

### 21.4. Do Both Versions Preserve Identical Behavior?

Within **the specified input domain**, both:

- Return [] if course_id is not in published_course_ids.
- Exclude inactive users, users opting out, and None/blank emails.
- Exclude unenrolled users.
- Return (user_id, stripped email) pairs.
- Preserve the order of `users`.
- Preserve repeated user records if input repeats them—**no silent deduplication**.

The refactoring **does not silently change business policy**.

Outside the specified domain—such as an integer email—both raise errors when calling `strip` in their respective branch. If you want to handle wrong types intentionally, that is a **contract change requiring separate review and tests**, not something to sneak into "code cleanup."

## 22. Testing Before and After Refactoring

**Refactoring** means restructuring internals without **intentionally changing observable behavior** within the defined contract.

A safe first step is writing **characterization tests** for current behavior before editing.

### 22.1. Testing Main Scenarios

~~~python
def test_select_recipients():
    users = [
        {"id": "u1", "active": True,  "wants_updates": True,  "email": " a@example.org "},
        {"id": "u2", "active": False, "wants_updates": True,  "email": "b@example.org"},
        {"id": "u3", "active": True,  "wants_updates": False, "email": "c@example.org"},
        {"id": "u4", "active": True,  "wants_updates": True,  "email": "  "},
        {"id": "u5", "active": True,  "wants_updates": True,  "email": None},
        {"id": "u6", "active": True,  "wants_updates": True,  "email": "d@example.org"},
    ]

    published_course_ids = {"course-1"}
    enrollments = {
        ("u1", "course-1"),
        ("u2", "course-1"),
        ("u3", "course-1"),
        ("u4", "course-1"),
        ("u5", "course-1"),
    }

    expected = [("u1", "a@example.org")]

    assert select_recipients_nested(
        users, published_course_ids, enrollments, "course-1"
    ) == expected

    assert select_recipients(
        users, published_course_ids, enrollments, "course-1"
    ) == expected

    assert select_recipients(
        users, published_course_ids, enrollments, "course-2"
    ) == []
~~~

These tests exercise the functions defined in Section 21; place them in the same runnable scope or import appropriately. No network or real email server is needed to test recipient-selection logic.

### 22.2. Additional Cases to Cover

| Case | Outcome to specify |
| --- | --- |
| Empty users | Returns [] |
| Unpublished course | Returns [] |
| Inactive user | Excluded |
| User opted out | Excluded |
| None / whitespace-only email | Excluded |
| Email with leading/trailing spaces | Selected and stripped if valid |
| Not enrolled | Excluded |
| Multiple valid users | Preserves input order |
| Duplicate user in input | Kept or deduplicated per contract, never silently changed |
| User missing keys | Error or validation mechanism per contract |
| Email sending fails | Error handling belongs in sending step, separate from selection |

### 22.3. Do Not Mix Refactoring and Bug Fixes

If you notice the old code lacks full RFC email validation, do not add it in the same commit and label the whole change a refactoring. Separate:

1. **Behavior-preserving refactoring**.
2. **Bug fix or policy change** with new tests and confirmed requirements.

Separating them helps reviewers assess **risk** and **change scope**.

## 23. Multiple Error Branches: Structuring Them Cleanly

When a function handles both exceptions and business steps, nesting can grow from `try/except` blocks.

Example:

~~~python
def fetch_score(client, student_id):
    try:
        response = client.fetch(student_id)
        if response is None:
            return None
        if "score" not in response:
            return None
        return response["score"]
    except TimeoutError:
        return None
~~~

Here **None** can mean "not found," "missing score," or "timeout." The code is short and shallow, yet **its error contract is ambiguous**.

A clearer alternative when callers must distinguish failures:

~~~python
class MissingScoreError(Exception):
    pass

def fetch_score(client, student_id):
    response = client.fetch(student_id)

    if response is None or "score" not in response:
        raise MissingScoreError(student_id)

    return response["score"]
~~~

`TimeoutError` propagates to callers to apply retry policies rather than being disguised as missing data.

### 23.1. Never Swallow Broad Exceptions

~~~python
try:
    do_everything()
except Exception:
    return None
~~~

This hides programming bugs, causes data loss, or tricks systems into treating crashes as "normal failures." Instead:

- Catch **specific errors you know how to handle**.
- Preserve enough context to diagnose root causes.
- Never leak sensitive data in error messages.
- Let unhandled errors reach layers with an appropriate policy.

### 23.2. Early Returns and Resource Cleanup

For files or connections, use resource-management constructs:

~~~python
def read_first_line(path):
    with open(path, "r", encoding="utf-8") as stream:
        line = stream.readline()
        if not line:
            return None
        return line.rstrip("\n")
~~~

The **with** block closes the file via the context manager even on early returns inside it. This ensures early returns **do not skip cleanup**.

For database transactions, define clear transaction boundaries and rollback policies on error. Extracting functions alone does not guarantee transactions are managed properly.

## 24. Comments, Docstrings, and Contract Documentation

Clear names reduce the need to explain **"what this line does,"** while comments remain vital for explaining **"why it must do this."**

### 24.1. Redundant Comments

~~~python
# Increment count by 1
count += 1
~~~

Comments that merely repeat the code add noise and go stale quickly.

### 24.2. Useful Comments

~~~python
# System accepts events delayed up to 2 minutes; close the window
# only after this grace period to avoid dropping late arrivals.
window_close_at = window_end_at + lateness_allowance
~~~

This comment explains **the business reason and assumptions** that an addition expression alone cannot convey.

### 24.3. Docstrings for Public Interfaces

~~~python
def completion_ratio(completed_lessons: int, total_lessons: int) -> float:
    """
    Return completion ratio in [0, 1].

    Preconditions:
    - total_lessons must be > 0.
    - 0 <= completed_lessons <= total_lessons.

    Raises ValueError if preconditions are violated.
    """
    if total_lessons <= 0:
        raise ValueError("total_lessons must be > 0")
    if not 0 <= completed_lessons <= total_lessons:
        raise ValueError("invalid completed_lessons")

    return completed_lessons / total_lessons
~~~

Docstrings are valuable when callers need to know:

- Meaning and range of return values.
- Valid parameter domains.
- Raised exceptions.
- Side effects.
- Data units.
- Consistency, timing, or version requirements if applicable.

You do not need a full page of documentation for every three-line internal helper.

## 25. Data Types, Invariants, and Naming

Names should align with types and domains:

- **student_ids** suggests a collection of IDs.
- **student_id** suggests a single ID.
- **students_by_id** suggests an ID → object mapping.
- **is_active** suggests a Boolean.
- **deadline_at** suggests a point in time.
- **timeout_duration** suggests a time span.

~~~python
students_by_id = {
    "u1": {"name": "Lan"},
    "u2": {"name": "Minh"},
}

student_ids = list(students_by_id)
student_id = "u1"
~~~

### 25.1. Names Cannot Replace Validation

A variable named **validated_payload** does not prove it was checked on every code path. When data comes from APIs, databases, or files, you still need:

- Type and required-field checks.
- Value-range checks.
- Access-control checks.
- Handling missing or null values.
- Input size caps.

This connects directly to **predicate logic**, **program contracts**, and **system security**.

### 25.2. Identifying a Function's Invariants

For example, a student enrollment function may need to guarantee:

> After succeeding, the student has at most one active enrollment record for the same course and total enrollments do not exceed capacity.

A nice name like **enroll_student** does not enforce that under concurrent requests. You may need **unique constraints**, transactions, race-condition checks, or locks at the data layer.

**Code style makes invariants visible; architecture and databases enforce them in real systems.**

## 26. Code Review: Evidence-Based Feedback, Not Mechanical Dogma

An effective review describes **concrete risks** rather than merely saying "function too long" or "name not clean."

Example of helpful feedback:

> This function both saves grades and sends email. If sending email fails, callers may not know the grade was already persisted. Can we separate grade saving from notification dispatch so error boundaries are clear?

Or:

> The `timeout` variable has no unit; config supplies milliseconds while the HTTP library expects seconds. Suggest naming it `timeout_seconds` at the call site and converting explicitly with validation.

These comments pinpoint **why** to change and **which behavior is at risk**.

### 26.1. Naming Review Checklist

- Do names reflect actual data and units?
- Are any names vague or misleading?
- Do Boolean names state clear questions?
- Are two terms used for one concept, or one term for two different concepts?
- Do function names hide important side effects?
- Are empty, null, and error values distinguished?

### 26.2. Function and Nesting Review Checklist

- Does the function have a clear primary goal?
- Does it mix I/O, business rules, and orchestration without good reason?
- Can nesting be flattened with guards/`continue` without altering behavior?
- Are condition evaluation order and short-circuiting preserved?
- Do state variables stay alive longer than needed?
- Do extracted helpers genuinely aid reading and testing?
- Are transaction, locking, or resource-cleanup boundaries needed?

### 26.3. Team Guidelines Should Be Starting Points

A team can use warnings like "function exceeds N lines" or "nesting deeper than M levels" as **review triggers**, not automatic proof code is defective.

Metrics like line count, cyclomatic complexity, or cognitive complexity offer useful signals, yet never replace reading **semantics, invariants, and interfaces**. A complex mathematical algorithm may warrant a longer single block, while a one-line expression can conceal severe risk.

## 27. Refactoring in Small, Verifiable Steps

A practical workflow:

1. **Document current behavior** from specs, users, and tests.
2. **Add or verify tests** for main paths, boundaries, errors, and output order.
3. **Rename** variables/functions for clarity, checking all call sites.
4. **Flatten conditions** with guards or `continue` while preserving evaluation order and side effects.
5. **Extract intent-revealing functions** where it separates responsibilities or rules.
6. **Re-run checks** after every small change.
7. **Reassess time and space** if data structures or infrastructure call counts changed.
8. **Review change scope** before merging.

### 27.1. Optimizing for Clarity Does Not Automatically Optimize Big-O

Extracting a condition into a helper usually does not change growth rate in n. Yet it can accidentally introduce expensive operations:

~~~python
def is_enrolled(repository, student_id, course_id):
    return repository.exists(student_id, course_id)

def eligible_students(repository, students, course_id):
    return [
        student
        for student in students
        if is_enrolled(repository, student["id"], course_id)
    ]
~~~

If each **repository.exists** executes a database query, a list of n students issues **n queries**. The code looks tidy yet suffers poor I/O performance.

A **batch query** or prebuilt enrollment set may be needed; that adds a preparation step while slashing network round-trips. Keep access controls and snapshot consistency intact when changing query patterns.

### 27.2. Re-Measure When Refactoring Alters Data Structures

Never promise "refactoring always makes code faster." Better names and shallower nesting mainly improve **comprehension and maintainability**.

Switching from linear scans to sets, per-row queries to batch queries, or recursion to iteration is an **algorithm/data-structure change** requiring Big-O, memory, and behavioral analysis.

## 28. Common Pitfalls When Trying to Write "Clean" Code

| Pitfall | Consequence | Better approach |
| --- | --- | --- |
| Long names with no real meaning | Readers still have to guess | Use precise domain terms |
| Inconsistent terminology | Confuses distinct concepts | Maintain a shared glossary |
| Tiny functions doing multiple jobs | Hidden responsibilities | Judge by cohesion, not line count |
| Extracting every statement into a helper | Forces jumping across files | Extract by meaningful intent |
| Avoiding all early returns | Deep nesting, mutable `result` tracking | Use guard clauses appropriately |
| Using early returns recklessly | Skips resource cleanup or state writes | Enforce resource management and invariants |
| Cramming all conditions on one line | Obscures rules and precedence | Name policy parts, use parentheses |
| Reordering checks during refactoring | Changes exceptions, I/O, or security | Preserve short-circuiting and required order |
| Overly broad `try/except` | Swallows errors and hides bugs | Catch specific exceptions |
| Returning `None` for all failures | Conflates missing data with infra faults | Define explicit error contracts |
| Comments repeating code | Clutter that goes stale | Explain *why*, not just *what* |
| Renaming a function without updating behavior | Name promises too much | Match name to actual guarantees |
| Mixing refactoring and policy edits | Hard to isolate regressions | Separate commits/changes |
| Testing only the happy path | Misses missing data, permissions, network errors | Test error branches and edge cases |
| Tidy code introducing N+1 queries | Higher latency and DB load | Measure end-to-end, batch when suitable |
| Treating linter passes as proof of correctness | Lint-clean code can violate policy | Combine tests, reviews, and type checks |
| Enforcing one line limit on all functions | Pointless forced splits | Use line count as a review signal |

## 29. Practice Exercises

### Exercise 1 — Renaming

Propose clearer names for these enrollment variables:

~~~python
a = 5       # Active enrollment quota limit
b = 3       # Current active enrollment count
c = b < a   # Whether another enrollment is allowed
~~~

Explain why the new names prevent bugs.

### Exercise 2 — Units

A function accepts **timeout=5000**, while the underlying library expects seconds. Propose a parameter name and safe conversion step.

### Exercise 3 — Booleans

Are these two expressions equivalent?

~~~python
a = is_admin or (is_owner and not is_blocked)
b = (is_admin or is_owner) and not is_blocked
~~~

Give one combination of values where they differ.

### Exercise 4 — Function Length

A 12-line function checks payment, writes to the database, sends email, and catches all exceptions with **except Exception**. A 40-line function implements a graph traversal with clear variable names, no I/O, and one consistent invariant. Which deserves refactoring first? Why can't line count alone answer this?

### Exercise 5 — Reducing Nesting

Rewrite using guard clauses:

~~~python
def can_access(user, document):
    if user is not None:
        if document is not None:
            if user["active"]:
                if document["published"]:
                    return document["id"] in user["allowed_document_ids"]
    return False
~~~

### Exercise 6 — `continue`

Write a function returning IDs of users who are active, opted into emails, and not blocked. Use a `for` loop with `continue` to keep the main logic at one indentation level.

### Exercise 7 — Error Contracts

A query function returns `None` when not found, on timeout, and on malformed server data. State at least two flaws in this design and propose a clearer contract.

### Exercise 8 — Behavior-Preserving Refactoring

In the notification example in Section 21, if `users` contains two entries with the same ID and email, is adding a **set** to deduplicate results still a pure refactoring? Why or why not?

### Exercise 9 — Hidden Costs

A function filtering n students calls a permission-check API per student. Despite having only one `for` loop, why can it be slow? What details are needed to evaluate real performance?

### Exercise 10 — Domain Naming

A system has **course_id**, **lesson_id**, and **student_id**. A parameter named **id** appears in a function querying relationships between two object types. Suggest clearer names and explain the risk of swapping arguments.

### Exercise 11 — Boundary Testing

List at least six test cases needed before refactoring `select_recipients` in Section 21.

### Exercise 12 — Nesting and Short-Circuiting

Why can this snippet fail?

~~~python
def is_active_user(user):
    if user["active"] and user is not None:
        return True
    return False
~~~

Write a clearer, correct version.

### Exercise 13 — Documentation

A comment says "add 1 to variable count" right before **count += 1**. Replace it with a comment that is only worthwhile when a business rule is non-obvious, or explain why it should be deleted.

### Exercise 14 — Code Review Feedback

Write a short, technically grounded review comment for:

~~~python
def update_user(user_id, db, mailer):
    user = db.get(user_id)
    user["status"] = "active"
    db.save(user)
    mailer.send_activation(user)
~~~

Assume sending email may fail after the database write succeeds.

### Exercise 15 — Team Rules

A team wants a rule: "Every function must be under 15 lines; every `if` at most two levels deep." State the benefits of thresholds as warnings, the drawbacks of enforcing them rigidly, and how to design a more flexible review standard.

## 30. Suggested Solutions

**Exercise 1.** Use **max_active_enrollments**, **active_enrollment_count**, **can_enroll**. Both integers have clear roles (limit vs. current count); the Boolean answers "is enrollment still allowed?".

**Exercise 2.** Use **timeout_ms** or **request_timeout_ms** at input, convert via **timeout_seconds = timeout_ms / 1000**, and validate non-negative/bounds before calling the library. Do not rename alone without converting.

**Exercise 3.** Not equivalent. If `is_admin=True`, `is_owner=False`, `is_blocked=True`, then **a=True**, **b=False**. The second denies all blocked accounts; the first lets admins bypass the block check.

**Exercise 4.** The 12-line function needs close attention because it mixes side effects and swallows exceptions; short length does not make it clear. The 40-line function can be sound if it has high cohesion and an easy-to-prove invariant. Read the actual code to decide.

**Exercise 5.** One version:

~~~python
def can_access(user, document):
    if user is None or document is None:
        return False
    if not user["active"]:
        return False
    if not document["published"]:
        return False
    return document["id"] in user["allowed_document_ids"]
~~~

**Exercise 6.** Example:

~~~python
def eligible_user_ids(users):
    result = []
    for user in users:
        if not user["active"]:
            continue
        if not user["wants_email"]:
            continue
        if user["blocked"]:
            continue
        result.append(user["id"])
    return result
~~~

**Exercise 7.** Callers cannot tell whether to show "not found," retry, or alert on corrupted data. Define **None solely for not found**, **TimeoutError** for timeouts, and **DataFormatError** (or similar) for invalid payloads so callers respond per policy.

**Exercise 8.** No, if the old contract preserved duplicates. Deduplicating alters the length/order or contents of observable output, making it a separate policy change requiring approval and tests.

**Exercise 9.** It can trigger **n network calls**, each adding significant latency; total time can be huge even for O(n) iterations. You need API latency, batching/concurrency support, rate limits, payload size, error policy, caching, and realistic n.

**Exercise 10.** Use **course_id** and **lesson_id** for the respective parameters instead of **id**. If both IDs are strings, type checkers may not catch swapped arguments; meaningful names and distinct identifier types reduce errors.

**Exercise 11.** Minimum cases: unpublished course; empty users list; inactive user; opted-out user; None email; whitespace-only email; not enrolled; email needing trimming; multiple valid users and ordering; duplicate IDs; users missing required keys per contract.

**Exercise 12.** **user["active"]** runs before **user is not None**, raising `TypeError` when `user=None`. Fixed:

~~~python
def is_active_user(user):
    return user is not None and bool(user["active"])
~~~

Here **bool(...)** makes the Boolean return explicit. If the contract demands **active** strictly be a `bool`, validate explicitly rather than coercing arbitrary truthy values.

**Exercise 13.** Unless there is a special reason, delete comments that merely restate the operation. If incrementing happens at a non-obvious moment, explain **why**, e.g., "Increment counter only after transaction commit succeeds so failed records are excluded."

**Exercise 14.** Example: "The function persists `status=active` before sending mail. If `mailer.send_activation` fails, the user is already active while the caller thinks the whole task failed. Define state boundaries and a retry/outbox mechanism or separate mail-status state, then test the mail-failure path."

**Exercise 15.** Line and nesting thresholds flag places to inspect, yet enforcing them as hard rules forces splitting clear algorithms into fragmented helpers or altering control flow unsafely. Use thresholds as **warnings**, paired with evaluating **cohesion, naming clarity, cognitive load, contracts, tests, and I/O calls**.

## 31. Pre-Completion Self-Check List

### Naming

- [ ] Do variable names indicate **role and data kind**?
- [ ] Is domain terminology consistent within the module?
- [ ] Do time, currency, size, and ratios have **explicit units**?
- [ ] Do Boolean names pose concrete questions and avoid double negations?
- [ ] Do function names accurately reflect **guarantees** and **side effects**?
- [ ] Are any names distinguished only by numbers or obscure abbreviations?
- [ ] Are any names overly verbose, repeating context already obvious from class/module?

### Functions

- [ ] Does the function have **one primary purpose** and sensible responsibility boundaries?
- [ ] Can readers follow the main flow at one consistent abstraction level?
- [ ] Are business rules mixed with I/O without good reason?
- [ ] Are inputs, outputs, errors, and invariants clear?
- [ ] Do extracted helpers improve readability/testing rather than adding pointless hops?
- [ ] Are there flag parameters or same-typed parameters easily swapped?
- [ ] Are unnecessary data structures or copies allocated?

### Nesting Depth

- [ ] Can rejection conditions use **guards/`continue`**?
- [ ] Does check order guard against missing data and preserve short-circuiting?
- [ ] Do key Boolean expressions use parentheses or named policy variables?
- [ ] Do any early returns bypass resource cleanup or transaction boundaries?
- [ ] Do nested loops reflect the problem naturally, or would a better data structure help?
- [ ] Are `try/except` blocks narrow instead of collapsing all errors into None?

### Verification

- [ ] Are main paths, boundaries, and error cases tested?
- [ ] Are **refactorings** kept distinct from **behavioral changes**?
- [ ] Are output order, empty inputs, duplicates, and exceptions checked?
- [ ] If query or data-operation counts changed, was **Big-O/I/O** re-evaluated?
- [ ] Were permission and concurrency implications reviewed?
- [ ] Does code review point out **concrete risks**, not merely stylistic preference?

## 32. Summary

**Naming** clarifies data meaning, business rules, units, and scope. **Function length** is only a signal; far more important is that each function has a clear purpose, strong cohesion, understandable contracts, and consistent abstraction. **Nesting depth** shapes cognitive load; guard clauses, early returns, `continue`, and meaningful helpers bring main logic out from deep conditionals.

Clear code must never trade off correctness. When refactoring, protect **evaluation order**, **exceptions**, **side effects**, **output ordering**, and **data invariants** with tests. Readable code must also be weighed alongside data structures, complexity, RAM, I/O, networks, and database consistency.

Instead of enforcing "every function under X lines" or "every `if` at most Y levels," ask: **"Will a reader understand the intent and conditions of this code accurately, can its behavior be verified, and does the next change carry low risk of misinterpretation?"** That is the foundation of clear, maintainable code suited to real-world systems.
