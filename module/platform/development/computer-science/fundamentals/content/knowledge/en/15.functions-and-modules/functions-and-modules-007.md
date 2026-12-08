# Cohesion Within Modules and Coupling Between Modules

A learning platform must manage lesson content, record progress, check enrollment eligibility, send notifications, and export reports. Initially, everything lives in one file `helpers.py`. Later, changing progress calculation breaks email sending; swapping the database forces edits across dozens of business functions; testing one simple rule requires booting the entire system.

The problem is not merely **long code**. The problem is mixed responsibilities and components knowing far too much about one another's internals. Two concepts clarify this situation:

- **Cohesion:** do the functions and data **inside a single module** serve a meaningful, closely related responsibility?
- **Coupling:** how much must one module know and depend upon **other modules** to accomplish its work?

The typical design goal is **high cohesion, controlled coupling**. However, this is not a slogan demanding "one function per file" or "every module must be completely independent." A sound design needs **enough connections to collaborate on business workflows**, yet those connections must be **explicit, intentional, replaceable, and testable**.

This lesson belongs to the **Functions and Modules** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. We use Python to explain concepts ranging from functions, data, and imports to business boundaries, testing, dependency graphs, databases, and network communication. The emphasis is on **reasoning about program structure**, not merely naming files.

## 1. What Is a Module and Where Do Its Boundaries Lie?

In Python, a **module** is typically a `.py` file containing functions, classes, constants, and statements. A **package** organizes multiple modules under a shared namespace. In broader software design, a "module" is a **unit encapsulating a responsibility and an interface**—whether a file, package, library, or subsystem component.

Example:

~~~text
learning_platform/
    courses/
        __init__.py
        catalog.py
        enrollment_policy.py
    progress/
        __init__.py
        tracking.py
    notifications/
        __init__.py
        email_sender.py
    infrastructure/
        database.py
~~~

One view of responsibilities:

| Module | What users expect it to do | What should not default to belonging here |
| --- | --- | --- |
| `courses.catalog` | Retrieve and describe courses and related status | Sending marketing emails |
| `courses.enrollment_policy` | Decide enrollment eligibility from given facts | Opening DB connections or rendering HTML |
| `progress.tracking` | Interpret completion events and progress | Sending HTTP calls to a payment gateway |
| `notifications.email_sender` | Turn messages into email delivery via a provider | Computing final course grades |
| `infrastructure.database` | Organize storage access per technical contracts | Deciding whether a learner meets prerequisites |

This is only **one possible split**, not a mandatory template. Actual boundaries depend on the domain, codebase size, team structure, change frequency, and communication needs.

### 1.1. Functions, Classes, Modules, and Services Are Not the Same Concept

A function usually provides **one operation**; a class organizes state and behavior of **one object type**; a module groups components with related responsibilities; while an independently deployed service may span **many modules** and talk to other services over a network.

Cohesion and coupling principles apply across **multiple levels**, though the cost of change differs. An internal function call is far cheaper and easier to refactor than a public network API relied upon by external clients.

### 1.2. File Names Alone Do Not Create Good Boundaries

Moving every function out of one big file into 20 tiny files does not automatically increase cohesion. If those small files constantly read shared globals, call each other in every direction, and always change together, you have only **scattered one tangled module** across many places.

Useful boundaries must exhibit:

1. **A clearly describable responsibility.**
2. **Data or invariants owned by the module.**
3. **A minimal, relatively stable public interface.**
4. **Details free to change without external callers knowing.**

## 2. Cohesion: Why Are Components Placed Together?

**Cohesion** measures how closely related the functions **inside** a unit are. For any module, ask:

> "If you hide the module's name, do these functions together serve one clear concept or responsibility?"

Consider:

~~~python
# misc_helpers.py — low-cohesion example

def calculate_final_grade(scores):
    ...

def send_marketing_email(recipient, text):
    ...

def format_currency(amount):
    ...

def connect_to_database(settings):
    ...

def verify_access_token(token):
    ...
~~~

Each function may be "useful," yet **being useful** is not a shared responsibility. They change for completely different reasons: grading rules, email provider, currency formatting, DB driver, and auth policy.

A clearer structure:

~~~text
grading/
    policies.py           # Rules for computing and classifying grades
notifications/
    email_gateway.py      # Email delivery provider adapter
finance/
    money_formatting.py   # Formatting currency amounts per contract
infrastructure/
    database.py           # Database connections and data access
identity/
    token_verification.py # Verifying authentication tokens
~~~

**Common reason to change** is a pragmatic litmus test. When a business rule changes for grading, most edits should stay inside the **grading area**, without forcing maintainers to touch email or DB modules.

### 2.1. "One Responsibility" Does Not Mean "One Function"

A grading module can contain several functions:

- `validate_scores`.
- `weighted_average`.
- `classify_grade`.
- `final_result`.

They are cohesive when they collaboratively implement **academic evaluation policy** and share clearly defined rules.

Conversely, a single long function can have low cohesion if it simultaneously **queries a DB, computes grades, records invoices, sends emails, and renders a report**. Function counts and line counts **do not directly measure** cohesion.

### 2.2. Invariants and Data Also Create Cohesion

Suppose a `progress` module enforces the invariant: "each completed lesson is counted at most once." Adding completions, counting completed lessons, and computing completion rate all rely on **that invariant**. Keeping them behind one boundary often beats splitting them into `add`, `count`, and `percentage` modules purely because their verbs differ.

## 3. Classic Levels of Cohesion

Design literature describes **cohesion levels** from weak to strong. Treat these as a **classic analytical framework**, not an absolute scale fitting every architecture rigidly.

| Level | Meaning | Example |
| --- | --- | --- |
| **Coincidental** | Operations grouped purely for convenience, no clear theme | `utils.py` holding grading, email, tokens, SQL |
| **Logical** | Operations of a similar technical category serving different requests | One flag-driven dispatcher doing "all kinds of export" |
| **Temporal** | Operations running together during the same phase | Startup function initializing logging, config, and DB |
| **Procedural** | Sequential steps in one script whose data/roles are loosely tied | A file merely bundling steps A, B, C of one workflow |
| **Communicational** | Operations working on the same dataset | A module reading and updating a course profile |
| **Sequential** | Output of one step feeds directly as input to the next | Parse data, normalize, analyze structure |
| **Functional** | Parts collaborating toward one tightly defined task | Determining evaluation status from valid scores |

A module with "temporal cohesion" does not always need splitting. A **composition root** wiring components at startup intentionally groups configuration actions **at the same point in time**. What matters is whether it **absorbs business logic** or solely coordinates initialization.

### 3.1. Spotting Low Cohesion via Reasons to Change

Ask concretely: "When the rule for confirming lesson completion changes, which functions must be edited?"

- If changes stay inside `progress` and its tests, the boundary looks sound.
- If you must hunt through `email_utils`, `common.py`, and `database_helpers`, progress logic may be scattered.
- If editing `progress` forces edits in unrelated `payment` code, boundaries and dependencies are likely misaligned.

### 3.2. Using Module Names as a Sanity Check

Clear names are usually domain nouns or concepts: `enrollment`, `grading`, `course_catalog`, `report_export`.

Names like `misc`, `helpers`, `global_utils`, or `common_stuff` are not automatically wrong, yet they signal you should ask **whether the items inside truly share reasons to change**.

## 4. Example: Refactoring a Do-Everything Module into Cohesive Modules

Suppose initial code looks like:

~~~python
def process_course_action(course_id, learner_id, action, db, mail):
    course = db.fetch_course(course_id)
    if action == "enroll":
        if course["remaining_seats"] <= 0:
            return "FULL"
        db.create_enrollment(course_id, learner_id)
        mail.send(learner_id, "Enrollment successful")
        return "OK"
    if action == "grade":
        scores = db.fetch_scores(learner_id, course_id)
        return sum(scores) / len(scores)
    if action == "publish":
        db.set_course_status(course_id, "published")
        return "OK"
    raise ValueError("Unsupported action")
~~~

This code has multiple issues:

1. One function handles **enrollment, grading, and publishing**, which have distinct reasons to change.
2. Input `action` branches into nearly unrelated business workflows.
3. The function knows details of `db.fetch_course`, `db.create_enrollment`, and `mail.send`.
4. Creating an enrollment and sending an email have **different failure boundaries**.
5. Averaging `scores=[]` will divide by zero.
6. "Seats remaining" is checked on previously read data, requiring **concurrency safety on write**.

The fix is not merely splitting the three branches into three functions in the same file. Separate cleanly:

~~~text
enrollment/
    policy.py             # Eligibility decision rules
    service.py            # Orchestrate a single enrollment

grading/
    policy.py             # Grading and evaluation rules

publishing/
    workflow.py           # Publishing status and rules

notifications/
    sender.py             # Deliver notifications through a gateway

infrastructure/
    repositories.py       # Storage operations
~~~

The orchestration layer may still coordinate other modules, yet its job is **orchestrating one specific use case**, not owning every rule itself.

### 4.1. Splitting by "Domain Noun" May Not Be Enough

A huge `course` module can grow bloated because "everything relates to courses." As features expand, split into **catalog**, **enrollment**, **publishing**, and **progress** along **business capabilities** that evolve independently.

Conversely, creating a package for every single verb too early fragments simple logic unnecessarily. **Boundaries should reflect responsibilities and change history**, not a count of nouns.

## 5. Coupling: How Much Must One Module Know About Another?

**Coupling** describes the dependency relationship between components. If module A calls B, imports a type from B, or relies on a data format defined by B, A has a dependency on B.

~~~text
Enrollment Service
        |
        | calls to read course
        v
Course Repository
        |
        | runs SQL
        v
Database Driver
~~~

The issue is not the mere existence of an arrow. The issue is **what the arrow implies**:

- Does A know only B's **stable interface**?
- Must A know which SQL table B stores data in?
- Can A directly mutate B's internal variables?
- Does a minor internal tweak in B force A to change?
- Can A be tested with a suitable replacement for B?

### 5.1. Coupling Is About Relationship Quality, Not Just Import Counts

Two modules with a single import can still be tightly coupled if A directly manipulates **unstable internal state** of B.

Conversely, a module importing several **small, clear, stable interfaces** can remain highly maintainable. Counting imports is only an initial hint, **not sufficient to judge coupling strength**.

### 5.2. Dependencies Are Directed

If A imports B:

~~~text
A ------> B
~~~

then A **depends on** B. If the interface A uses changes incompatibly, A may break. That does not mean B depends on A.

Knowing dependency direction is central to architecture: stable business rules should **know as little as possible about volatile technical details**, such as specific DB drivers or HTTP client libraries.

## 6. Common Types of Coupling

These terms appear throughout structured design literature; use them to recognize **channels of cascading change**, not as an absolute ranking for all situations.

| Coupling type | Description | Example | Risk |
| --- | --- | --- | --- |
| **Content coupling** | One module reads/mutates another's internals directly | Reaching into "private" data structures of module B | Changing B's internals breaks A |
| **Common coupling** | Multiple modules share and mutate global state | `global_settings` updated from many places | Hard to trace who changed state |
| **External coupling** | Sharing a rigid external protocol/format/device | Two modules hard-coding one fixed file layout | Changing the external spec breaks many places |
| **Control coupling** | A controls B's internal flow via flags/modes | `process(data, mode="send_or_grade")` | B mixes disparate paths and responsibilities |
| **Stamp coupling** | Passing a large record when the callee uses a small part | Passing full `UserProfile` just to read `user_id` | Coupling to many irrelevant fields |
| **Data coupling** | Communicating via minimal, meaningful data | `calculate_grade(scores, weights)` | Usually clear if contract is stable |
| **Message / interface coupling** | Components interact via explicit abstract contracts | `CourseReader.get(course_id)` | Decouples from concrete implementations |

**Specifically:** `external coupling` is not always avoidable. When two components must honor an external data standard, **encapsulate parsing/serialization inside an adapter** rather than scattering format details across business logic.

### 6.1. Control Coupling via Flags

~~~python
def process_record(record, should_send_email, should_update_score):
    if should_update_score:
        update_score(record)
    if should_send_email:
        send_email(record)
~~~

Such a function forces callers to understand **two distinct mechanisms** and valid flag combinations. If this represents one concrete workflow, clearer options are:

~~~python
def update_score(record):
    ...

def send_email(record):
    ...
~~~

plus an orchestration function executing the **specified workflow**. Still, a Boolean parameter like `include_archived=False` is not automatically bad design; it can be a natural data-filtering option. Judge **whether the flag assigns multiple responsibilities or merely parameterizes one responsibility**.

### 6.2. Stamp Coupling

~~~python
def make_lesson_url(user_profile, lesson_id):
    return f"/learners/{user_profile['id']}/lessons/{lesson_id}"
~~~

If the function only needs an ID, write:

~~~python
def make_lesson_url(learner_id: str, lesson_id: str) -> str:
    return f"/learners/{learner_id}/lessons/{lesson_id}"
~~~

The second version knows less about user-profile structure. Still, **passing objects is not always bad stamp coupling**: when a function genuinely needs a cohesive domain entity to uphold business invariants, passing a meaningful `Course` type beats passing 12 loose scalars.

### 6.3. Coupling to Global State

~~~python
# global_state.py
CURRENT_TENANT = "tenant-a"
~~~

If dozens of functions silently read `CURRENT_TENANT`, serving two tenants concurrently becomes error-prone and tests must patch global state. Passing `tenant_id` or a properly scoped **request context** clarifies dependencies.

Not every global constant is harmful. An **immutable** lookup table of error codes or protocol limits can be a clean dependency; the danger lies in **mutable state lacking a clear owner**.

## 7. Cohesion and Coupling Are Two Separate Axes

Do not treat "high cohesion" and "low coupling" as two names for the same thing.

| | Controlled coupling | Tight coupling |
| --- | --- | --- |
| **High cohesion** | Focused module interacting through clear contracts | Module does one job yet reaches into many internals |
| **Low cohesion** | Unrelated tasks bundled behind a "shared" interface | "God module" doing everything and coupled everywhere |

For example, `grading` might be highly cohesive because it only computes grades, yet if it queries 12 SQL tables directly and hits three external APIs, coupling remains high. Conversely, a `generic_utils` full of unrelated pure helpers might have low coupling while still having weak cohesion.

### 7.1. "Reducing Coupling" Does Not Mean "Zero Dependencies"

An enrollment service **needs** to know about courses and learners. Replacing everything with non-communicating modules makes enrollment impossible. The goal is **limiting what each module needs to know**, allowing internals to evolve without breaking contracts.

### 7.2. Balancing Both Axes Involves Trade-offs

Keeping related rules together may produce a larger domain module with fewer cross-boundary calls. Splitting too finely solely to shrink file line counts multiplies interactions and coordination glue.

Good design optimizes **cost of change and correctness**, not module count.

## 8. Public Interfaces and Information Hiding

**Information hiding** means a module exposes **what outsiders need to use it** while keeping internals free to evolve independently.

~~~text
Caller
    |
    | find_course(course_id)
    v
+---------------------------+
|       CourseCatalog       |
| Public interface          |
|                           |
| Internally may use:       |
| - dict in RAM             |
| - SQL                     |
| - HTTP                    |
| - cache                   |
+---------------------------+
~~~

Callers need the **lookup interface**, not SQL table names or connection details. Thus changing storage technology **can** leave caller code intact, provided the contract holds.

### 8.1. Python Example: Isolating Details Inside an Adapter

~~~python
# bad_caller.py — depends directly on DB schema
def course_title(connection, course_id):
    row = connection.execute(
        "SELECT title FROM courses WHERE course_id = ?",
        (course_id,)
    ).fetchone()
    return None if row is None else row[0]
~~~

If many modules write SQL referencing column `title`, schema changes force widespread edits. An adapter:

~~~python
# course_repository.py — SQLite-like DB-API example
def find_title(connection, course_id: str) -> str | None:
    row = connection.execute(
        "SELECT title FROM courses WHERE course_id = ?",
        (course_id,)
    ).fetchone()
    return None if row is None else row[0]
~~~

Callers use:

~~~python
title = find_title(connection, "CS-101")
~~~

This is a first step **centralizing SQL in one place**. Coupling remains because callers still pass `connection`. To decouple further, define a `CourseRepository` interface and inject the dependency so the service does not know about connections at all.

### 8.2. Encapsulation Is Not a Security Mechanism

Python's `_internal` naming convention warns "not public API," yet cannot stop determined code from accessing it. Information hiding aims to **control dependencies and change**, not replace authorization checks, data access rules, or security boundaries.

## 9. Dependency Inversion: Depend on Contracts, Not Details

Applications commonly stack as:

~~~text
Enrollment business logic
         |
         v
Database queries / writes
         |
         v
PostgreSQL / SQLite driver / ...
~~~

If business logic directly imports a DB driver and executes SQL everywhere, swapping storage or testing independently becomes painful.

The **Dependency Inversion Principle (DIP)** directs high-level policies **not to depend directly on low-level details**; instead, both depend on an **appropriate abstraction**.

### 9.1. Defining the Contract with Python `Protocol`

~~~python
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Course:
    course_id: str
    title: str
    is_open: bool


class CourseReader(Protocol):
    def get(self, course_id: str) -> Course | None:
        ...


def display_course_title(
    course_id: str,
    reader: CourseReader,
) -> str:
    course = reader.get(course_id)
    if course is None:
        return "Course not found"
    return course.title
~~~

`display_course_title` knows **`CourseReader.get` returns `Course | None`**, without knowing whether data comes from SQL, HTTP, or RAM.

### 9.2. In-Memory Adapter for Examples or Testing

~~~python
class InMemoryCourseReader:
    def __init__(self, courses: list[Course]):
        self._by_id = {
            course.course_id: course for course in courses
        }

    def get(self, course_id: str) -> Course | None:
        return self._by_id.get(course_id)


catalog = InMemoryCourseReader([
    Course("CS-101", "Introduction to Algorithms", True),
])

assert display_course_title("CS-101", catalog) == "Introduction to Algorithms"
assert display_course_title("CS-999", catalog) == "Course not found"
~~~

`InMemoryCourseReader` satisfies `CourseReader`'s shape without formal inheritance. `Protocol` enables **structural type checking via static analyzers**; it does not enforce full business contracts at runtime.

### 9.3. Dependency Direction After Separation

~~~text
             +---------------------+
             | CourseReader        |
             | (contract / port)   |
             +---------------------+
                ^               ^
       uses     |               | implements
                |               |
       CourseService       SqlCourseReader
                                  |
                                  v
                             DB Driver
~~~

Here business policy does not import `SqlCourseReader`. The **composition root** selects and wires the concrete adapter.

### 9.4. Do Not Create Interfaces Just for Decoration

If a small program clearly has only one way to read data, adding ten interfaces for ten functions makes code harder to trace. Abstractions earn their keep when they:

- Stabilize a **boundary with distinct reasons to change**.
- Let tests substitute expensive or flaky dependencies.
- Clarify the contract between domain logic and infrastructure.
- Support multiple real implementations or likely evolution.

**Not every import needs its own interface.**

## 10. Dependency Injection and Assembling Modules

**Dependency injection (DI)** means a component receives its dependencies from outside rather than silently creating them inside.

### 10.1. Creating Dependencies Internally: Hard to Substitute

~~~python
class CourseServiceTightlyCoupled:
    def __init__(self):
        self.reader = RealSqlCourseReader()
~~~

This is a schematic example assuming `RealSqlCourseReader` exists. The class hard-codes its storage choice, forcing tests of business rules to open live DB connections or monkey-patch internals.

### 10.2. Receiving Dependencies from Outside

~~~python
class CourseService:
    def __init__(self, reader: CourseReader):
        self._reader = reader

    def title_of(self, course_id: str) -> str | None:
        course = self._reader.get(course_id)
        return None if course is None else course.title


service = CourseService(catalog)
assert service.title_of("CS-101") == "Introduction to Algorithms"
~~~

The service knows only the interface; the adapter arrives externally. This is **constructor injection**; function parameters or configuration objects work in other cases.

### 10.3. Composition Root

~~~python
# main.py — conceptual sketch
reader = SqlCourseReader(db_connection)
service = CourseService(reader)
controller = CourseController(service)
~~~

`SqlCourseReader` and `CourseController` are **illustrative names**, not defined earlier.

The startup entrypoint may know **wiring details**, freeing business services from knowing SQL, HTTP, or email providers. A composition root may use a DI container, yet **you need no framework** to apply the principle.

### 10.4. DI Alone Does Not Guarantee Low Coupling

If a service accepts an `EverythingManager` with 100 methods and reaches deep into its internal state, coupling remains high despite constructor injection.

What matters is **narrow, responsibility-aligned contracts**, not merely the mechanics of passing objects.

## 11. Interface Segregation: Require Only Needed Capabilities

Consider an interface:

~~~python
class GiantRepository(Protocol):
    def get_course(self, course_id): ...
    def save_course(self, course): ...
    def delete_course(self, course_id): ...
    def send_email(self, recipient, body): ...
    def export_pdf(self, report): ...
    def charge_payment(self, amount): ...
~~~

A function that only reads a course title and depends on this whole interface gets tied to a contract carrying far too many responsibilities.

A narrow contract:

~~~python
class CourseTitleReader(Protocol):
    def get_title(self, course_id: str) -> str | None:
        ...


def course_heading(
    reader: CourseTitleReader,
    course_id: str,
) -> str:
    title = reader.get_title(course_id)
    if title is None:
        return "Course does not exist"
    return f"Course: {title}"
~~~

This function depends on **exactly one capability**. Irrelevant dependencies disappear from its contract.

### 11.1. Narrow Does Not Mean Single-Method

An enrollment interface may sensibly combine closely related operations like `reserve_seat` and `confirm_enrollment` when designed together inside one clear business transaction.

What to avoid is forcing consumers of an interface to **know or implement unrelated capabilities**.

### 11.2. Avoid "Empty-Meaning" Interfaces

An `IManager` with `execute(data)` leaves inputs, postconditions, and errors unspecified. It may hide technology, yet **cannot hide ambiguity**.

Good abstractions speak **domain language**: `CourseReader`, `EnrollmentWriter`, `ProgressRecorder`.

## 12. Shared Data, Ownership, and Invariants

A cohesive module owns more than functions—it can own the **validity rules of a dataset**.

For instance, `progress` guarantees:

> Each lesson counts as completed at most once per learner, and completion rate equals completed lessons divided by total valid lessons.

If other modules freely mutate `completed_lesson_ids`, that invariant breaks.

### 12.1. Example Encapsulating a Rule

~~~python
class Progress:
    def __init__(self, lesson_ids: set[str]):
        self._all_lessons = frozenset(lesson_ids)
        self._completed: set[str] = set()

    def complete(self, lesson_id: str) -> None:
        if lesson_id not in self._all_lessons:
            raise ValueError("Lesson does not belong to course")
        self._completed.add(lesson_id)

    def completion_rate(self) -> float:
        if not self._all_lessons:
            return 0.0
        return len(self._completed) / len(self._all_lessons)

    def completed_ids(self) -> frozenset[str]:
        return frozenset(self._completed)


p = Progress({"L1", "L2", "L3"})
p.complete("L1")
p.complete("L1")
assert p.completion_rate() == 1 / 3
assert p.completed_ids() == frozenset({"L1"})
~~~

`Progress` uses a set, so calling `complete("L1")` twice still counts once. `completed_ids` returns a **`frozenset`** so callers cannot inject IDs directly into the internal set through the returned value.

### 12.2. Caveat on Abstraction Layers in Python

`_completed` can still be accessed directly by determined callers. Encapsulation here is a **usage contract and convention**, not hardware-enforced memory isolation.

Across multiple processes, an in-RAM `Progress` object cannot preserve DB-level invariants alone. You may also need **unique constraints**, transactions, or concurrency controls.

### 12.3. Who May Mutate Data?

A clean design establishes:

- **Owner of the rule**: e.g., `progress` controls completion recording.
- **Authorized readers**: e.g., `reporting` calls `completion_rate()`.
- **Update interface**: e.g., `complete(lesson_id)` instead of editing internal fields.
- **Transaction boundaries** when multiple actors access data.

Clear ownership reduces coupling through **shared state** and centralizes invariants in one place.

## 13. Dependency Graphs: Visualizing Change Impact

Import or API relationships form a **directed graph**:

\[
G=(V,E),
\]

where each vertex \(v\in V\) represents a module, and edge \(A\to B\) means A **depends** on B under a defined relationship.

~~~text
http_controller ------> enrollment_service
                             |
                             +----> enrollment_policy
                             |
                             +----> course_reader_port
                             |
                             +----> enrollment_writer_port

sql_course_reader ------> course_reader_port
sql_enrollment_writer --> enrollment_writer_port
~~~

This graph helps ask:

- Which modules have many dependents?
- Which modules depend on many details?
- If an interface changes, which components may be affected?
- Are there **dependency cycles**?

### 13.1. Fan-In and Fan-Out

A rough metric:

- **Fan-in:** how many components **depend on** this module.
- **Fan-out:** how many components this module **depends on**.

High fan-in often signals a **core shared contract**; change it cautiously. High fan-out may reflect legitimate orchestration, or knowing too many details—inspect the contents.

### 13.2. Afferent and Efferent Coupling

In some architecture metrics:

- \(C_a\): incoming dependencies on a package, called *afferent coupling*.
- \(C_e\): outgoing dependencies from a package, called *efferent coupling*.

A reference metric:

\[
I=\frac{C_e}{C_a+C_e},
\]

when \(C_a+C_e>0\).

This ratio is termed **instability** in dependency metrics: \(I\) near 0 means more packages depend on it than it depends on; near 1 means the reverse.

**Do not confuse this metric with bug probability**, runtime stability, or safety. It reflects only **structural dependency edges** under the chosen measurement, omitting edge strength, responsibility quality, and interface soundness.

### 13.3. Multi-Dimensional Dependencies

Real architectures carry multiple dependency edges:

- Runtime imports.
- Compile-time type dependencies.
- Network API calls.
- Shared database schemas.
- Shared environment variables, file formats, or event contracts.

A graph counting only **Python imports** misses coupling through databases, JSON schemas, or shared conventions. Always state **which kind of dependency is being examined**.

## 14. Dependency Cycles and Circular Imports

Dependency graphs can form cycles:

~~~text
module_a ---> module_b
    ^             |
    +-------------+
~~~

Cycles do not automatically mean code fails, yet they make modules **hard to understand, initialize, and evolve independently**.

### 14.1. Circular Import Example in Python

~~~python
# enrollment.py — risk illustration
from notifications import send_enrollment_notice

def enroll():
    send_enrollment_notice()

# notifications.py
from enrollment import enroll

def send_enrollment_notice():
    ...
~~~

Depending on import order, importing names not yet defined in a **partially initialized module** raises an import error. Not every circular import crashes immediately; Python's module cache and attribute lookup timing determine the outcome.

### 14.2. Untangling by Responsibility

Ask: **why does `notifications` need to call `enrollment`?**

- If just for data, pass a clear event or DTO.
- If orchestrating "enroll then notify," move coordination to an **application service** instead of mutual calls.
- If two modules share a contract, extract the **genuinely shared type or interface** into an appropriate module—avoid dumping everything into `common.py` haphazardly.

For example:

~~~text
enrollment_service ---> enrollment_policy
          |
          +------------> notification_port

email_notification_adapter ---> notification_port
~~~

Instead of `notifications` importing `enrollment_service`, the enrollment service coordinates or emits an event per contract.

### 14.3. Do Not Fix Architecture with Local Imports Alone

Moving `import` **inside a function** can dodge startup errors temporarily, yet **the bidirectional coupling remains**. Treat that as a short-term workaround; if modules are tightly entangled, revisit their responsibilities and boundaries.

## 15. Organizing by Layer, by Feature, and Dependency Direction

There are multiple ways to group modules. Two common layouts:

**By technical layer:**

~~~text
controllers/
services/
repositories/
models/
utils/
~~~

**By business capability (feature-oriented):**

~~~text
catalog/
enrollment/
progress/
grading/
notifications/
~~~

Neither is universally superior. Layering works well for small structures with clear technical roles. Feature grouping keeps changes within one business area close together.

### 15.1. A Hybrid Design

~~~text
learning_platform/
    enrollment/
        domain.py         # Policy and invariants
        service.py        # Enrollment use cases
        ports.py          # Storage/event contracts
        adapters/
            sql_store.py

    progress/
        domain.py
        service.py
        ports.py
        adapters/
            sql_store.py

    shared/
        ids.py            # Only well-defined shared identifier types
~~~

Each feature houses its related parts while preserving **policy–interface–infrastructure** separation inside where warranted.

### 15.2. Dependency Direction Principle

A frequently useful organization:

~~~text
             Web / CLI / API
                    |
                    v
             Application service
               /         \
              v           v
         Domain rules    Ports
                           ^
                           |
                   Infrastructure adapters
~~~

Business layers need not know `psycopg`, `requests`, or framework details. Adapters know how to talk to DBs/networks and fulfill domain-defined contracts.

Still, this diagram is **one architectural option**. For a tiny script parsing one CSV file, multi-layering is overkill; a few pure functions and one clean adapter suffice.

## 16. Complete Example: Boundary Between Enrollment Policy and Storage

Consider a small learning-platform problem: a learner wants to enroll in a course. We want:

- **Easily testable** enrollment rules.
- Business logic that does not import a DB driver.
- **Check-and-reserve** given its own contract to handle concurrency.

### 16.1. A Pure Policy

~~~python
from dataclasses import dataclass
from enum import Enum


class EnrollmentDenial(Enum):
    COURSE_CLOSED = "course_closed"
    PREREQUISITES_MISSING = "prerequisites_missing"
    COURSE_FULL = "course_full"


@dataclass(frozen=True)
class CourseFacts:
    is_open: bool
    required_lessons: frozenset[str]
    remaining_seats: int


def preliminary_decision(
    course: CourseFacts,
    completed_lessons: frozenset[str],
) -> EnrollmentDenial | None:
    if not course.is_open:
        return EnrollmentDenial.COURSE_CLOSED
    if not course.required_lessons.issubset(completed_lessons):
        return EnrollmentDenial.PREREQUISITES_MISSING
    if course.remaining_seats <= 0:
        return EnrollmentDenial.COURSE_FULL
    return None


facts = CourseFacts(
    is_open=True,
    required_lessons=frozenset({"L1", "L2"}),
    remaining_seats=1,
)

assert preliminary_decision(
    facts, frozenset({"L1", "L2"})
) is None
assert preliminary_decision(
    facts, frozenset({"L1"})
) is EnrollmentDenial.PREREQUISITES_MISSING
~~~

This function touches no DB, sends no email, and writes no records. Given identical facts, it returns the same answer: a **cohesive, testable domain unit**.

### 16.2. Write Contract Responsible for Preserving Invariants

~~~python
from typing import Protocol


class EnrollmentWriter(Protocol):
    def try_register(
        self, course_id: str, learner_id: str
    ) -> str:
        """Persist enrollment or raise structured error.

        Implementation contract:
        - prevent duplicate enrollments per defined rules;
        - never allow negative remaining seats;
        - verify state remains valid at write time;
        - return enrollment_id only after successful commit.
        """
        ...
~~~

In a real app, this interface might return a `Result` distinguishing `COURSE_FULL`, `ALREADY_ENROLLED`, and `DATABASE_UNAVAILABLE` instead of `str` and exceptions. This sketch highlights the **responsibility boundary of the write operation**, not a full production adapter.

### 16.3. Orchestrating Service Without Direct SQL

~~~python
class EnrollmentService:
    def __init__(self, writer: EnrollmentWriter):
        self._writer = writer

    def register(
        self,
        course_id: str,
        learner_id: str,
        facts: CourseFacts,
        completed_lessons: frozenset[str],
    ) -> str | EnrollmentDenial:
        denial = preliminary_decision(facts, completed_lessons)
        if denial is not None:
            return denial
        return self._writer.try_register(
            course_id, learner_id
        )
~~~

`preliminary_decision` is a **check on a snapshot**. Between checking and writing, someone else may claim the last seat. Hence `EnrollmentWriter.try_register` must perform **authoritative verification and concurrency control**; `preliminary_decision` cannot prove the enrollment succeeded.

A complete production design must also verify the learner is **authenticated, authorized, and actually completed prerequisites per authoritative sources**—never trusting client-supplied `facts` and `completed_lessons` for writes. This example intentionally isolates **responsibility separation**.

### 16.4. Testing the Service Without a Database Connection

~~~python
class FakeEnrollmentWriter:
    def __init__(self):
        self.calls: list[tuple[str, str]] = []

    def try_register(
        self, course_id: str, learner_id: str
    ) -> str:
        self.calls.append((course_id, learner_id))
        return "enrollment-001"


fake = FakeEnrollmentWriter()
service = EnrollmentService(fake)

result = service.register(
    "CS-101",
    "learner-7",
    facts,
    frozenset({"L1", "L2"}),
)
assert result == "enrollment-001"
assert fake.calls == [("CS-101", "learner-7")]

result = service.register(
    "CS-101",
    "learner-8",
    facts,
    frozenset({"L1"}),
)
assert result is EnrollmentDenial.PREREQUISITES_MISSING
assert len(fake.calls) == 1
~~~

This test proves **the service calls or skips the writer per the preliminary policy**, not that the SQL adapter prevents last-seat races. Storage invariants require **integration and concurrency tests** against real storage or equivalent environments.

### 16.5. Cohesion and Coupling in This Example

| Component | Responsibility | Dependencies |
| --- | --- | --- |
| `preliminary_decision` | Pure preliminary rules on `CourseFacts` | Domain data types |
| `EnrollmentService` | Orchestrate enrollment use case | Domain rules and `EnrollmentWriter` |
| `EnrollmentWriter` | Write contract and invariant guarantees | No driver specified |
| Concrete SQL adapter | Execute transactions, handle constraints, map errors | Driver, schema, connection |
| HTTP controller | Parse request, authenticate, map response | Service and HTTP contract |

Changing prerequisite logic mainly touches **policy**; swapping DB drivers mainly touches the **adapter**; changing HTTP payloads mainly touches the **controller**. That is the payoff of meaningful boundaries.

## 17. Change Propagation: Stress-Testing Architecture via Scenarios

Instead of debating abstractly "is this module small enough?", test concrete change scenarios:

1. **Swap databases** from SQLite to PostgreSQL.
2. **Add a prerequisite rule**: must finish all mandatory lessons.
3. **Change email providers**.
4. **Publish a new API version** while keeping the old mobile API running.
5. **Add reporting** without impacting enrollment writes.

For each scenario, write out:

~~~text
Change:
    ...

Modules expected to change:
    ...

Modules that should NOT change:
    ...

Must interfaces change?
    ...

Which invariants must be re-verified?
    ...
~~~

### 17.1. Goal: Containing Change Scope

For swapping DB drivers:

- Expected: edit DB adapter and connection config.
- Unexpected: edit grading formulas, prerequisite checks, or course display codes.

If minor changes routinely force widespread edits, dependencies likely **leak implementation details** or responsibilities are fragmented.

### 17.2. Sometimes Cross-Module Changes Are Legitimate

If a business rule shifts from "one enrollment per person" to "a person may enroll across multiple cohorts," you may legitimately update:

- Enrollment identifier types.
- Business rules.
- DB constraints.
- APIs and UI screens.
- Tests.

That is a genuinely **cross-cutting domain change**. The goal is not hiding every change, but preventing **unnecessary ripple effects** caused by bad coupling.

## 18. Code Reuse and the "shared/common" Trap

Reuse is a valid reason to extract a shared module, yet consider the **stability of the shared concept**.

Reasonable example:

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class CourseId:
    value: str
~~~

If every component truly agrees on the meaning and validation of `CourseId`, sharing it works well. However, if two systems follow different course-code standards, forcing one shared type creates false coupling.

### 18.1. Small Duplication Sometimes Beats Wrong Shared Abstraction

Two modules have similar formatting functions:

~~~python
def learner_display_name(...):
    ...

def instructor_display_name(...):
    ...
~~~

They look identical today, yet learner and instructor display rules may diverge later. Merging them into `shared_name_formatter` too early makes instructor changes break learner screens.

Share when **semantics and reasons to change truly align**, not merely when a few lines look alike. This balances **DRY** (avoiding duplicated knowledge) against **avoiding premature abstraction**.

### 18.2. Depending on High Fan-In Shared Modules

A `shared/common.py` imported by dozens of modules becomes a **high-blast-radius dependency**. Editing one function can demand retesting many modules. When a shared library has a narrow, stable API, that is fine; when it dumps unrelated utilities together, it becomes an unmanageable coupling hub.

## 19. Coupling Beyond Imports: Databases and Networks

Two services might share zero code imports yet remain **tightly coupled** through a shared DB schema or shared message format assumptions.

### 19.1. Sharing Database Tables

~~~text
Enrollment Service ----+
                       +----> courses table
Reporting Service -----+
~~~

If both directly read and write internal columns of `courses`, schema migrations break both. Worse, reporting might accidentally mutate data owned by enrollment.

Distinguish:

- **Sharing a data source via a stable contract.**
- **Sharing direct write access to internal tables.**

Decoupling options include read APIs, read models, domain events, views, or versioned schemas—each carrying different **data, latency, and consistency costs**.

### 19.2. Synchronous Network Calls

~~~text
Enrollment Service
      |
      | HTTP request
      v
Notification Service
~~~

If enrollment waits for email delivery before returning success, notification **availability and latency** directly gate enrollment.

Sometimes immediate confirmation is required. When email is secondary, emit an event after committing enrollment and send asynchronously.

### 19.3. Asynchronous Does Not Mean Zero Coupling

~~~text
Enrollment Service
      |
      | event: EnrollmentCreated
      v
Message Broker
      |
      v
Notification Consumer
~~~

**Temporal coupling** decreases, yet both sides still couple to:

- Event schema and semantics.
- Versioning rules.
- Delivery guarantees (duplicates/reordering possible).
- Idempotency and failure handling.
- When data becomes consistent.

**Moving from HTTP to a message queue does not yield "zero coupling."** Coupling shifts from synchronous calls to **event contracts and distributed behavior**.

### 19.4. Contract Versioning

If service A emits:

~~~json
{
  "event_type": "EnrollmentCreated",
  "schema_version": 1,
  "course_id": "CS-101",
  "learner_id": "learner-7"
}
~~~

and later changes the meaning of `course_id` or drops `learner_id`, old consumers break. Event contracts require backward-compatibility rules or version bumps, plus producer–consumer contract tests.

That is **semantic coupling**, invisible to import counters.

## 20. Cohesion, Coupling, and Algorithmic Complexity

Module boundaries do not erase internal algorithmic cost. A highly cohesive module can still contain an \(O(n^2)\) algorithm; a loosely coupled module can still make thousands of network calls.

### 20.1. Crossing Different Boundaries Has Different Costs

| Boundary | Typical costs to consider |
| --- | --- |
| In-process function call | Usually small, non-zero; depends on runtime and call pattern |
| Passing large structures across layers | May pass references or copy depending on design |
| JSON serialize/deserialize | Scales with payload size and format |
| Database calls | I/O, query planning, indexes, locks, transactions |
| Network service calls | Latency, bandwidth, timeouts, errors, retries |
| Emitting and consuming events | Broker, serialization, storage, delivery, consistency |

Never chop one tiny workflow into 20 microservices just so "every service does one thing." Network latency and failure handling easily dwarf code-splitting gains.

### 20.2. N+1 Queries: Clean Boundaries Can Still Be Slow

~~~python
def report_titles(course_ids, repository):
    return [
        repository.find_title(course_id)
        for course_id in course_ids
    ]
~~~

If each `find_title` runs a separate SQL query, a list of \(n\) IDs triggers roughly \(n\) round trips, no matter how clean the function's responsibility.

Add a suitable **batch interface**:

~~~python
def report_titles(course_ids, repository):
    return repository.find_titles(course_ids)
~~~

Batching cuts round trips, yet requires clear contracts for **output ordering, missing IDs, duplicate IDs, and max batch size**. Performance optimization must not compromise model correctness.

### 20.3. Trade-Off Between Information Hiding and Performance Control

Hiding SQL helps maintenance, yet overly restrictive interfaces can force callers into thousands of tiny queries. Design interfaces that preserve **efficient execution**, not just hidden details.

Sometimes a domain contract like `get_progress_for_many_learners(ids)` beats 1,000 calls to `get_progress(id)`.

## 21. Testing as the Reality Check for Module Boundaries

Modules with clear responsibilities and explicit dependencies are straightforward to test:

- Test **pure rules** without opening networks.
- Test **orchestrating services** with fake/mock adapters.
- Test **SQL adapters** against a real database.
- Test **API contracts** between clients and servers.
- Test **integration** for invariants spanning multiple modules.

### 21.1. Testing Pure Policies

~~~python
def test_preliminary_enrollment_decision():
    course = CourseFacts(
        is_open=True,
        required_lessons=frozenset({"L1"}),
        remaining_seats=2,
    )
    assert preliminary_decision(
        course, frozenset()
    ) is EnrollmentDenial.PREREQUISITES_MISSING
    assert preliminary_decision(
        course, frozenset({"L1"})
    ) is None
~~~

This test **depends on neither DB drivers nor HTTP**, avoiding flaky failures. Yet it does not prove write transactions are concurrency-safe.

### 21.2. Testing Interfaces with Fakes

~~~python
class AlwaysMissingCourseReader:
    def get(self, course_id: str) -> Course | None:
        return None


assert display_course_title(
    "missing", AlwaysMissingCourseReader()
) == "Course not found"
~~~

Fakes quickly exercise service branches. Still, fakes and real adapters can diverge on **errors, ordering, transactions, and missing-data handling**.

### 21.3. Contract Tests Prevent Overly Permissive Fakes

If `CourseReader.get` contracts to:

- Return `Course` when present.
- Return `None` when absent.
- Raise a dedicated error when storage is unreachable.

then both the RAM adapter and the SQL adapter should be checked against those behaviors within their implementation scope. A fake that always succeeds fails to exercise DB error paths.

**Not every dependency is replaceable by a fake in integration testing.** Transactions, locks, and DB constraints must be verified against real storage or closely matching environments.

### 21.4. Architectural Refactoring Needs Regression Tests

When splitting modules, **observable behavior should remain unchanged** if the task is purely a refactor. Test:

- Success results.
- Every denial reason.
- Condition priority order.
- Events and side effects.
- Timeouts and rollbacks.
- Edge inputs, missing data, and permissions.

Syntactically splitting modules while accidentally altering **business rules** is not a safe refactor.

## 22. Common Design Anti-Patterns

| Anti-pattern | Symptoms | Consequences | What to consider |
| --- | --- | --- | --- |
| **God module / God object** | One unit handles nearly all domain work | Many reasons to change, hard to test | Split by capability and invariants |
| **Utility dumping ground** | `utils.py` grows haphazardly | Fragmented logic, overly broad shared deps | Move to semantically owning modules |
| **Circular dependency** | A imports B, B imports A | Hard initialization, coupled edits | Extract orchestration or shared contracts |
| **Shared mutable state** | Multiple modules edit one global | Order-dependent and concurrency bugs | Define owners, pass explicit context |
| **Leaky abstraction** | Services know SQL tables or HTTP statuses | Infrastructure leaks into domain logic | Ports/adapters, domain contracts |
| **Flag-driven multipurpose function** | One function uses flags to do disparate jobs | Combinatorial branches and states | Split use cases when roles differ |
| **Anemic façade** | Module blindly forwards dozens of calls | Extra layers adding no contract value | Remove useless middle layers |
| **Over-fragmentation** | Every tiny function gets its own module | Painful navigation, noisy dependency graph | Group functions sharing responsibility |
| **Premature abstraction** | Complex interfaces for unproven needs | Verbose code, edits cross many files | Abstract once variation boundaries are clear |
| **Shared database without ownership** | Multiple services write the same tables | Hidden coupling, broken invariants | Define write ownership and contracts |
| **Distributed monolith** | Separate services always deploy together | Network overhead while staying tightly coupled | Enforce contracts and domain boundaries |

### 22.1. "Microservices" Do Not Guarantee High Cohesion

A system of 30 small services can still be a **distributed monolith** if every business request calls 15 services synchronously and schema edits require coordinated lockstep deployments.

Changing deployment boundaries without fixing **responsibilities, data ownership, and communication contracts** merely moves coupling from internal imports onto the network.

### 22.2. "Monolith" Does Not Mean High Coupling

A single-deployment application can organize **modules with clean boundaries, unidirectional dependency graphs, and independent tests**—often called a *modular monolith*.

What matters is **how responsibilities and dependencies are structured**, not process or repository count.

## 23. Controlled Design and Refactoring Process

Suppose you inherit a bloated `course_utils.py`. Rather than splitting by gut feel, follow these steps:

**Step 1 — List observable behaviors.** Which functions are called publicly? What are current outputs, errors, and side effects?

**Step 2 — Group by reason to change.** Do grading rules, enrollment eligibility, course status, notifications, and storage change together?

**Step 3 — Identify data and invariants.** Who owns `remaining_seats`, `completed_lessons`, or `published` state? Who may modify them?

**Step 4 — Map the current dependency graph.** Which imports, API calls, shared DB tables, and event schemas link components?

**Step 5 — Define one valuable boundary.** Pick a clearly describable capability, such as `enrollment_policy`.

**Step 6 — Design small contracts.** Specify inputs/outputs, errors, preconditions, postconditions, and side effects; avoid leaking unnecessary internals.

**Step 7 — Separate pure rules from infrastructure.** Pure calculations/decisions are easiest to unit test first; DB/network adapters get separate tests.

**Step 8 — Pass dependencies via parameters or constructors** where substitution/testing justifies it; do not mechanically wrap everything in interfaces.

**Step 9 — Update imports and break cycles.** If a cycle forms, rethink responsibilities rather than hiding imports inside functions.

**Step 10 — Run regression and integration tests.** Refactoring must preserve eligibility rules, persistence, and permission checks.

**Step 11 — Measure performance and interaction costs.** Watch for N+1 queries, redundant serialization, or sequential network hops.

**Step 12 — Re-evaluate after real use.** Did the new boundary localize rule edits? Are the interfaces genuinely easier to test and reuse?

### 23.1. Splitting Incrementally

A safe progression:

~~~text
State A: one large module
      |
      v
Extract pure functions with tests
      |
      v
Put I/O operations behind explicit adapters
      |
      v
Define interfaces at boundaries needing substitution
      |
      v
Update imports and relocate code by responsibility
      |
      v
Re-verify contracts and performance
~~~

Incremental splitting isolates **which step introduced a regression**. Changing architecture, business rules, tech stack, and optimizations all at once makes failures nearly impossible to trace.

## 24. Guided Practice Exercises

### Exercise 1 — Recognizing Cohesion

**Prompt:** `misc.py` contains `calculate_grade`, `send_email`, `connect_db`, and `format_money`. Is its cohesion strong?

**Solution hint:** Usually weak, because the functions serve unrelated responsibilities with different reasons to change. Move them to their respective owners: grading, notifications, infrastructure, or finance—though exact file count depends on scale.

### Exercise 2 — Can One Module with Multiple Functions Be Highly Cohesive?

**Prompt:** `grading_policy.py` has `validate_scores`, `weighted_average`, and `grade_band`. Must it be split into three modules?

**Solution hint:** No. If all three serve grading policy and evolve together, they have high cohesion inside one module.

### Exercise 3 — Data Coupling vs. Stamp Coupling

**Prompt:** A function needs only `learner_id`, yet receives a 40-field `UserProfile` object. What is the risk?

**Solution hint:** Coupling to the profile schema, potentially forcing edits when unrelated fields change. Passing `learner_id` is clearer. However, if the function genuinely needs multiple attributes to enforce domain invariants, passing the proper domain type makes sense.

### Exercise 4 — Control Coupling

**Prompt:** `process(course, mode)` handles `mode="publish"`, `"grade"`, or `"email"`. Why is it hard to maintain?

**Solution hint:** Branches have distinct responsibilities and change reasons, turning the function into a control-coupling hub. Split into separate business operations plus an orchestrator where needed; not every mode parameter is bad, though.

### Exercise 5 — Dependency Direction

**Prompt:** `EnrollmentService` calls `psycopg.connect` and runs SQL directly. How do you reduce driver coupling?

**Solution hint:** Define a port like `EnrollmentWriter` specifying the persistence contract, and implement it in a SQL adapter. The service accepts the port via dependency injection; the composition root chooses the adapter.

### Exercise 6 — Dependency Injection

**Prompt:** Why does injecting `CourseReader` via constructor make testing easier than instantiating a DB connection inside the service?

**Solution hint:** You can supply a fake/in-memory reader to test logic without a live DB; the service depends only on the interface, not storage technology.

### Exercise 7 — Circular Imports

**Prompt:** `enrollment.py` imports `notifications.py`, and `notifications.py` imports `enrollment.py`. How should you resolve this?

**Solution hint:** Determine who owns coordination; usually an application service invokes both or publishes a domain event per contract. Extract shared types if needed, rather than burying imports inside functions to mask the cycle.

### Exercise 8 — Progress Invariants

**Prompt:** Rule: each lesson counts as completed at most once. Who should enforce this rule?

**Solution hint:** The progress-owning module should provide `complete(lesson_id)` and manage the completed-ID set. Other modules read via interface; at the DB layer, appropriate unique constraints enforce it across concurrent processes.

### Exercise 9 — Fan-In and Fan-Out

**Prompt:** `shared_ids` is imported by 15 modules, while importing only one standard module. Does that imply poor quality?

**Solution hint:** No. High fan-in and low fan-out often indicate a stable shared contract. Verify that the ID types share consistent semantics and the API isn't churning disruptively.

### Exercise 10 — "SQL Changed, Business Code Broke"

**Prompt:** Renaming column `courses.title` forced edits in `grading` and `notifications`. What does this indicate?

**Solution hint:** DB schema details leaked into modules that do not own storage. Centralize data access behind adapters/repositories and expose domain types/DTOs.

### Exercise 11 — Asynchronous Boundaries

**Prompt:** Switching post-enrollment email sending from synchronous HTTP to publishing an event—does that eliminate all coupling?

**Solution hint:** No. It reduces temporal waiting coupling, yet event schemas, versioning, duplicate delivery, idempotency, and data consistency remain.

### Exercise 12 — N+1 Queries

**Prompt:** A function calls `repository.find_title(id)` for 5,000 IDs, each running a SQL query. Modularity looks clean, yet what happens to performance?

**Solution hint:** Roughly 5,000 queries execute, likely very slowly due to I/O latency. Consider a batch interface `find_titles(ids)` with clear contracts for ordering, missing IDs, and size limits.

### Exercise 13 — Shared/Common

**Prompt:** Two modules have nearly identical formatting code. Should you move it to `shared_utils` immediately?

**Solution hint:** Only if **semantics and reasons to change** genuinely align. If one formats learner names and the other instructor names with diverging future rules, premature sharing creates unwanted coupling.

### Exercise 14 — Unit Tests vs. Integration Tests

**Prompt:** `preliminary_decision` passes all unit tests with a fake writer. Can you conclude concurrent last-seat contention is safe?

**Solution hint:** No. Unit tests only verify snapshot logic. Real storage integration and concurrency tests are needed to prove seat limits hold under concurrent writes.

### Exercise 15 — Modular Monolith vs. Microservices

**Prompt:** A monolith has clean feature modules, zero circular imports, and strong tests. Is it necessarily tightly coupled simply because it deploys as one process?

**Solution hint:** No. **Deployment boundaries** differ from **responsibility boundaries**. A modular monolith can have strong cohesion and controlled coupling, while microservices can be tightly coupled over networks and schemas.

### Exercise 16 — Change Test

**Prompt:** You want to add the rule "course requires at least 80% of prerequisites completed" without editing controllers or DB adapters. Where should that rule live?

**Solution hint:** Put the rule in `enrollment_policy` or the prerequisite-owning component. Controllers and adapters supply facts per established contracts. If new facts are required, expand the interface deliberately; never claim every change stays strictly local.

### Exercise 17 — Overly Broad Interface

**Prompt:** A function only reads a course title yet depends on `SystemManager` with 100 methods. How can this improve?

**Solution hint:** Depend on a narrow contract like `CourseTitleReader.get_title` instead of the whole system. Avoid merely renaming an interface that still exposes 100 capabilities.

### Exercise 18 — Composition Root Responsibility

**Prompt:** Why is startup code allowed to know both `SqlCourseReader` and `CourseService`, while `CourseService` should know little about SQL?

**Solution hint:** The composition root's job is **wiring concrete implementations**. The service's job is executing business use cases via contracts. Centralizing technology choices at assembly time shields business policy from technical churn.

## 25. Checklist for Evaluating Module Boundaries

~~~text
[ ] Each module has one clearly stateable responsibility.
[ ] Functions inside share relatively aligned reasons to change.
[ ] Functions are not grouped merely because they are "useful" or run at the same time.
[ ] Data and invariants have clear owners.
[ ] Public interfaces are small yet sufficient for use cases.
[ ] Callers do not need unnecessary internal details.
[ ] Flags are not abused to bundle unrelated responsibilities.
[ ] Huge structures are not passed when only a few values are needed.
[ ] Dependencies are directed and intentional.
[ ] Import and cross-call cycles have been checked.
[ ] Database/network details live in appropriate adapters.
[ ] Abstractions and DI clarify boundaries rather than merely adding layers.
[ ] shared/common has not become a dumping ground.
[ ] Small changes have predictable, localized edit scopes.
[ ] The same invariant is not reimplemented differently in multiple places.
[ ] Unit tests cover pure rules and integration tests cover adapters.
[ ] Transactions and concurrency are verified at the authoritative store.
[ ] Coupling via SQL, event schemas, and APIs is accounted for.
[ ] N+1 queries, latency, serialization, and resources are considered.
[ ] Modularization has not needlessly exploded into excessive microservices.
[ ] Refactoring is guarded by behavioral tests and performance measurements.
~~~

**Conclusion:** **Cohesion** determines which functions and data **belong behind the same boundary because they share a responsibility**. **Coupling** determines **what one boundary must know about others** and where changes propagate. These two questions complement each other: *"What belongs together?"* and *"What needs to know about what?"*

In a learning platform, clearly separating **enrollment policy, progress tracking, grading, storage, and notifications** makes code easier to reason about, test, and evolve. Yet good design does not mean one function per file, interfaces everywhere, or mandatory microservices. Start from **invariants and reasons to change**, choose **right-sized contracts**, control **dependency direction**, and verify with **tests, dependency graphs, change scenarios, and runtime cost measurements**. The ultimate aim is a system that is **behaviorally correct, easy to modify without cascading breakage, and adaptable as requirements and technologies evolve**.
