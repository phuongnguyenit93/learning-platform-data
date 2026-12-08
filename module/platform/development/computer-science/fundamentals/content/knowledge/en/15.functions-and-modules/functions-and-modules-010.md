# Appropriate Reuse and Avoiding Premature Abstraction

A learning platform has two screens displaying lesson completion progress. Seeing the same formula, a developer immediately extracts a shared function. Later, the product team decides the student screen counts only **mandatory** lessons, whereas the admin screen must also count **optional** ones. If that shared function bundled data fetching, computation, authorization, and UI formatting together, a small change triggers flag parameters, tangled branches, and regressions in unrelated callers.

Conversely, if the rule for "how a course code is normalized" appears in eight separate input handlers written slightly differently, the system may store `"CS101"` and `" cs101 "` as two distinct courses even though the domain treats them as one. **Failing to reuse** when warranted causes drift and bugs too.

Thus the key question is not "how do we eliminate every duplicate line of code?", but rather:

> **Which parts truly represent the same business rule that evolves together, and which merely look similar right now?**

This lesson belongs to the **Functions and Modules** chapter of computer science fundamentals. We move from the mechanics of functions and modules to contract design, separation of responsibilities, cohesion/coupling, testing, performance, and real-world scenarios involving operating systems, networks, and databases.

## Learning Objectives

After this lesson, you can:

1. Explain **purposeful reuse** versus **premature abstraction**.
2. Distinguish **code duplication**, **duplicated business rules**, **accidental similarity**, and **independent variation**.
3. Apply **DRY**, **YAGNI**, **KISS**, **cohesion**, and **coupling** meaningfully rather than as rigid slogans.
4. Decide when to **keep code separate**, **extract a small function**, **create a shared module**, or **design an extensible interface**.
5. Design functions with clear **parameters, return types, preconditions, exceptions, and side effects** for safe reuse.
6. Avoid bloated generic functions stuffed with flags, callbacks, configs, or pass-through layers lacking measurable value.
7. Use tests and small refactoring steps to extract shared cores once real axes of variation are known.
8. Recognize how reuse affects **performance, database queries, I/O, and module boundaries**.

## 1. What Reuse Is—and What It Is Not

**Reuse** means applying one unit of knowledge, behavior, or implementation in contexts where it **shares the same meaning and contract**.

A reused unit can be:

- A **pure function** such as computing distance or validating code syntax.
- A **module** holding operations within one data domain.
- An **interface** or protocol allowing implementations with the same responsibility to swap cleanly.
- A **library** solving a well-defined capability used across many places.
- A **centralized rule**, such as a `UNIQUE` constraint in a database.

Reuse does not mean **minimum line count**. A program can be shorter yet harder to understand, test, and change if callers pass piles of flags into a "one-size-fits-all" function.

### 1.1. Three Questions Before Sharing Code

1. **Do they share the same meaning?** Two snippets both divide two numbers, yet "lesson completion rate" and "refund rate" can have different rounding, empty-input, and validity rules.
2. **Do they share the same reason to change?** When product policies shift, must both places always change together?
3. **Is the contract stable?** Are input types, outputs, errors, side effects, and allowed variations already clear?

Seeing **syntactic similarity** alone is not enough justification for a shared abstraction.

### 1.2. At What Level Should You Reuse?

| Level | Example | Benefit | Cost to weigh |
| --- | --- | --- | --- |
| Expression | Summation formula | Simple, immediate to read | Repetition can occasionally stay clearer |
| Module-internal helper | `chuan_hoa_ma_khoa_hoc` | Centralizes one testable rule | Adds one call/definition jump |
| Shared public function | `tinh_tong_tien` | Stable interface for many callers | Compatibility constraints when editing API |
| Module or package | `course_codes`, `progress_rules` | Cohesive domain capabilities | Inter-module dependencies |
| Library/platform | Cross-service validation suite | Eliminates major duplicate logic | Versioning, config, deployment, support |
| Generic framework | Self-configuring rule engine | Flexible when multiple proven needs exist | Abstraction risk and steep learning curve |

**The smallest level meeting current needs** is usually the safest starting point.

## 2. Abstraction: Preserving What Is Stable, Hiding What Varies

**Abstraction** selects essential characteristics for a purpose while temporarily hiding implementation details. A function:

```python
def la_ma_khoa_hoc_hop_le(ma: str) -> bool:
    return ma.isascii() and ma.isalnum() and 3 <= len(ma) <= 12
```

gives callers a meaningful question: **is this code valid per this rule?** Callers do not need to copy-paste that predicate everywhere.

Still, this is an **illustrative** rule, not a universal standard for all course codes: it accepts ASCII alphanumeric strings of length 3–12. If real codes allow hyphens or Unicode, update the rule and tests per business contract.

### 2.1. What Details Does Good Abstraction Hide?

Good abstraction hides details **unnecessary for callers**, while exposing choices that **affect observable behavior**:

- A code validator returns **boolean**, while documenting **which rules it checks**.
- A pricing function returns amounts and errors; **rounding rules** must never shift silently.
- A network fetcher must declare **I/O, timeouts, and error modes**—never pretending to be an always-available pure calculation.

### 2.2. Abstraction Does Not Erase Underlying Complexity

If beneath an interface:

- Network connections can drop,
- Database queries incur latency,
- Data may be absent or change concurrently,
- Memory and call budgets are bounded,

renaming it `lay_du_lieu()` **does not eliminate those limits**. Good abstraction frees callers from **tracking every detail**, while exposing enough information to use the interface **correctly and safely**.

## 3. DRY Does Not Mean "Never Write Two Similar Lines"

**DRY — Don't Repeat Yourself** aims to avoid **multiple potentially conflicting sources of knowledge** for one rule. A useful formulation:

> Each piece of domain knowledge has one authoritative owner; consumers needing that rule rely on the defined source.

This differs from banning all repeated **syntax/text**.

### 3.1. Duplicated Business Rules: Worth Consolidating

A platform defines course-code rules:

- Trim leading/trailing whitespace.
- Compare case-insensitively.
- Reject empty codes after normalization.

If the course-creation UI, import API, and sync job each reimplement those rules, they will drift. Consolidate into:

```python
def chuan_hoa_ma_khoa_hoc(ma: str) -> str:
    if not isinstance(ma, str):
        raise TypeError("Course code must be a string")

    ket_qua = ma.strip().casefold()
    if not ket_qua:
        raise ValueError("Course code cannot be empty")
    return ket_qua


print(chuan_hoa_ma_khoa_hoc(" CS101 "))  # cs101
print(chuan_hoa_ma_khoa_hoc("cs101"))    # cs101
```

Callers share this function when **subject to the exact same course-code contract**. At the database, pair it with uniqueness constraints; calling one function in one process **does not prevent** concurrent requests from inserting duplicates.

### 3.2. Coincidental Syntax Similarity, Different Rules: Keep Separate

Example:

```python
def du_dieu_kien_qua_mon(diem: int) -> bool:
    return diem >= 50


def du_dieu_kien_nhan_hoc_bong(diem: int) -> bool:
    return diem >= 50
```

Both currently compare against 50, yet **"passing a course"** and **"earning a scholarship"** belong to distinct teams and evolve independently. Next term, scholarships may require 85 while passing stays 50.

Forcing both through one `du_dieu_kien(diem)` with a hard-coded threshold **couples two independent policies arbitrarily**.

Even if you extract a tiny helper accepting `nguong`, it adds questionable value over `diem >= nguong`. Writing functions merely to wrap a built-in operator can make code **harder to read**.

### 3.3. Two Kinds of Duplication

| Kind | Signal | Action |
| --- | --- | --- |
| **Duplicated knowledge/rules** | The same policy must be edited simultaneously in multiple spots | Consolidate behind one authoritative owner |
| **Accidental implementation similarity** | Syntactically alike today, yet different reasons to change | Keep separate; watch how they evolve |

Thus **duplicating a short snippet can be an intentional choice** to keep independent policies decoupled.

## 4. YAGNI and KISS: Do Not Build Before It Is Needed

**YAGNI — You Aren't Gonna Need It** reminds developers not to build features **merely because the future might someday want them**. **KISS — Keep It Simple** favors understandable solutions sufficient for the actual problem.

Suppose currently only one JSON progress report format is required:

```python
def tao_bao_cao_tien_do(da_xong: int, tong: int) -> dict[str, int]:
    if not 0 <= da_xong <= tong:
        raise ValueError("Invalid lesson counts")
    return {"completed": da_xong, "total": tong}
```

When requirements only ask for a data record, there is no reason to immediately build:

```text
AbstractReportFormatter
  ├── JsonFormatter
  ├── XmlFormatter
  ├── CsvFormatter
  ├── BinaryFormatter
  └── PluginFormatterRegistry
```

Such architecture makes sense once the product truly supports **multiple formats**, third-party plugins, or long-term extension contracts. For a single format, it adds names, classes, wiring, and tests delivering **zero current value**.

### 4.1. YAGNI Does Not Mean Ignoring Changeability

Avoid building speculative features, while still:

- Naming clearly.
- Writing input/output contracts.
- Separating pure logic from I/O where sensible.
- Testing current behavior.
- Avoiding coupling independent policies.

These habits make **future change easy** without building a "just-in-case framework for every imagined future."

### 4.2. The Cost of Premature Generalization

| Speculative addition | Potential cost incurred |
| --- | --- |
| Many default parameters | Hard to tell which config combinations are valid |
| Multi-branch Boolean flags | Combinatorial execution paths to maintain and test |
| Interfaces/abstractions with one implementation | Extra indirection jumps when reading code |
| Plugin registries for one plugin | Startup wiring, registration errors, config overhead |
| Premature internal event buses | Hard to trace data flow and execution order |
| Self-configuring rule engines | Business logic scattered into fragile configs |

Generalization is **an investment**; require concrete evidence to justify its cost.

## 5. When Should Two Code Blocks Call One Shared Function?

Evaluate by **semantics** and **change direction**, not by counting "how many identical lines."

### 5.1. Good Signals for Extraction

A shared unit is warranted when:

1. Both sites enforce **the same rule** and expect identical outcomes.
2. When the rule changes, **both sites must change together**.
3. The shared interface has a **domain-meaningful name and parameters**.
4. Inputs, outputs, and error handling can be defined cleanly.
5. It can be tested independently.
6. Extraction meaningfully reduces drift or maintenance cost.

### 5.2. Signals to Keep Separate

Be cautious when:

- The two sites have **different owners or change triggers**.
- Merging requires flags like `for_admin`, `strict`, or `legacy_mode`.
- The shared function must know **interface details across unrelated layers**.
- Calling overhead/complexity outweighs the replaced code.
- Actual differences are still unclear, or only one real use case exists.

### 5.3. There Is No "Magic" Repetition Count

A common heuristic says "wait for three occurrences before abstracting" (*rule of three*). That is **neither a theorem** nor a rigid rule. Two occurrences of a legal/financial calculation that **must stay identical** justify sharing immediately. Conversely, five syntactically similar checks representing five independent policies should often stay separate.

Watch for **evidence of stability in the shared concept**, not merely a counter of copied snippets.

## 6. Illustrative Scenario: Two Progress Screens

A computer science platform has:

- **Student screen**: shows completion ratio of mandatory lessons.
- **Admin screen**: summarizes completion ratio over a configurable report lesson set.

Initially both divide "completed / total." Let us evolve the design step by step without conflating policies.

### 6.1. Level 1 — Two Independent Functions

```python
def tien_do_hoc_vien(
    required_ids: set[int],
    completed_ids: set[int],
) -> float | None:
    if not required_ids:
        return None  # No mandatory lessons yet: ratio undefined.

    done = len(required_ids & completed_ids)
    return done / len(required_ids)


def tien_do_bao_cao(
    selected_ids: set[int],
    completed_ids: set[int],
) -> float:
    if not selected_ids:
        return 0.0  # Report-specific convention.

    done = len(selected_ids & completed_ids)
    return done / len(selected_ids)
```

Both have similar math yet **different empty-set conventions**:

- Student screen returns `None` when there are no mandatory lessons.
- Admin report returns `0.0` for statistical aggregation per reporting policy.

These are **two distinct contracts**. Never erase the difference by forcing one empty-set default without product sign-off.

### 6.2. Level 2 — Extracting the Stable Mathematical Core

The genuine shared core: for a **non-empty target set**, completion ratio equals the size of the **set intersection** divided by target size.

```python
def ty_le_tap_hop(
    target_ids: set[int],
    completed_ids: set[int],
) -> float:
    """Completion ratio on a non-empty target set.

    Does not define policy when target set is empty.
    Does not mutate either argument.
    """
    if not target_ids:
        raise ValueError("Target set must have at least one item")

    done = len(target_ids & completed_ids)
    return done / len(target_ids)


def tien_do_hoc_vien(
    required_ids: set[int],
    completed_ids: set[int],
) -> float | None:
    if not required_ids:
        return None
    return ty_le_tap_hop(required_ids, completed_ids)


def tien_do_bao_cao(
    selected_ids: set[int],
    completed_ids: set[int],
) -> float:
    if not selected_ids:
        return 0.0
    return ty_le_tap_hop(selected_ids, completed_ids)
```

Now there is a **single source of truth for the math**, while both **empty-data policies** remain owned by their respective callers.

**Note:** `set` arithmetic fits when lesson IDs are **counted uniquely**. If requirements track attempt counts, submission attempts, or retake history, a different data model is needed—never reuse this just because the word "progress" sounds similar.

### 6.3. Level 3 — When to Move the Shared Core into a Module?

If `ty_le_tap_hop` is only called within one module, keep it as an **internal helper**.

Once multiple stable features rely on it, organize as:

```text
learning/
  progress_rules.py       Calculation function and progress contract
  student_view.py         Student display policy
  admin_report.py         Admin reporting policy
```

This is an **illustrative layout**, not a requirement to create files on disk.

### 6.4. Why Not Merge Both Screens into One Function?

A questionable design:

```python
# Illustrates a HARD-TO-MAINTAIN API; not recommended.
def progress(
    target_ids,
    completed_ids,
    for_admin=False,
    zero_if_empty=False,
    include_optional=False,
    percent=False,
    legacy=False,
):
    ...
```

This shoves **unrelated decisions** into one call: lesson source, audience, empty-set handling, percentage formatting, and legacy mode. Callers must remember flag combinations; maintainers must test interacting branches.

**The simpler solution** shares the stable mathematical kernel while leaving distinct policies in their calling functions.

## 7. Intentional Duplication: Same Syntax, Different Reasons to Change

Consider two rules:

```python
def du_diem_qua_mon(diem: int) -> bool:
    return diem >= 50


def du_diem_nhan_hoc_bong(diem: int) -> bool:
    return diem >= 50
```

Today both expressions look identical. Tomorrow:

- Passing rules belong to the curriculum and assessment team.
- Scholarship rules belong to the financial aid and policy team.

If the scholarship team raises its bar to 85:

```python
def du_diem_qua_mon(diem: int) -> bool:
    return diem >= 50


def du_diem_nhan_hoc_bong(diem: int) -> bool:
    return diem >= 85
```

This is a **clean change**. Identical syntax earlier never meant both shared one **business constant**.

### 7.1. Wrong Pattern: Sharing Because the Number Matches

```python
# Design flaw mixing responsibilities:
COMMON_PASS_THRESHOLD = 50

def du_diem_qua_mon(diem: int) -> bool:
    return diem >= COMMON_PASS_THRESHOLD

def du_diem_nhan_hoc_bong(diem: int) -> bool:
    return diem >= COMMON_PASS_THRESHOLD
```

If one team edits `COMMON_PASS_THRESHOLD` for scholarships, they accidentally alter course-passing rules.

### 7.2. Better Pattern: Same Operator, Two Policies

If both really only compare thresholds, writing `diem >= nguong` directly is crystal clear; creating a helper just to wrap three characters adds zero clarity.

Only if threshold checking gains stable shared complexity (e.g., scale normalization) should you extract a shared core with a **clear contract**, while each policy still owns its own threshold.

## 8. Avoiding "Do-Everything Functions" by Picking the Right Abstraction Level

A well-designed function has **one easily named responsibility**. Warning signs of doing too much include:

- Vague names like `process_data` or `handle_anything`.
- Numerous behavioral mode flags.
- Parameters accepting unrelated shapes/types.
- Chains of `if` branching by caller intent.
- Return values with multiple unpredictable shapes.

### 8.1. Boolean Flags Can Make APIs Cryptic

```python
# Confusing API:
def lay_bai_hoc(course_id, include_hidden=False, as_dict=False):
    ...

# Readers must look up what two False arguments mean:
lay_bai_hoc(7, False, False)
```

For one minor option, keyword arguments help:

```python
lay_bai_hoc(7, include_hidden=False, as_dict=False)
```

Still, when two flags alter **data sources, authorization, and return types**, that signals you should **split functions by responsibility**, not merely require keywords.

### 8.2. How Many Configuration Combinations?

With `k` independent Boolean flags, theoretical combinations reach:

$$
2^k.
$$

Five flags yield **32 theoretical combinations**. Not every combination is valid or needs its own test, yet the growth exposes how quickly complexity explodes when bundling independent toggles.

If two flags cannot be enabled together, extra cross-validation is needed. If return type varies across three flags, callers lose a **stable contract**.

### 8.3. When Are Configuration Parameters Appropriate?

Parameters fit naturally when variation is **intrinsic to the same operation**:

```python
def gioi_han_diem(
    diem: int, *, lower: int = 0, upper: int = 100
) -> int:
    if lower > upper:
        raise ValueError("Invalid range")
    return max(lower, min(diem, upper))


print(gioi_han_diem(120))              # 100
print(gioi_han_diem(120, upper=150))   # 120
```

`lower` and `upper` are **data for one clamping rule**, not switches morphing the function into an unrelated action.

By contrast, adding `do_payment=True` inside a progress-reading function blurs responsibility boundaries badly.

## 9. Cohesion Within and Coupling Between Modules

Two key metrics for evaluating design:

- **Cohesion:** how tightly functions inside one unit serve one shared responsibility.
- **Coupling:** how much one unit needs to know about other units' details to work.

**Typical target:** each module has a **clear responsibility** (high cohesion) and **appropriate dependency interfaces** (controlled coupling).

### 9.1. Example Reasonable Boundaries

```text
┌────────────────────┐     ┌────────────────────┐
│ HTTP / CLI         │────▶│ Progress service   │
│ accept requests    │     │ business rules     │
└────────────────────┘     └─────────┬──────────┘
                                     │
                       ┌─────────────┴─────────────┐
                       ▼                           ▼
              ┌─────────────────┐        ┌─────────────────┐
              │ Ratio helper    │        │ Repository      │
              │ no I/O          │        │ DB reads/writes │
              └─────────────────┘        └─────────────────┘
```

The HTTP adapter handles requests, the service applies business rules, and the repository runs queries. The ratio calculation **needs to know neither** endpoint URLs nor DB connection strings.

### 9.2. Example Unnecessary Coupling

```python
# Hard-to-maintain dependency tangle:
def tinh_tien_do_tu_http(request, db_connection, ui_theme):
    # Reads cookies, checks auth, queries DB, computes ratio,
    # renders HTML, and writes logs in one function.
    ...
```

To reuse the progress formula in a batch job, you now have to construct fake `request` and `ui_theme` objects unrelated to progress math. That signals mixed responsibilities.

### 9.3. Shared Modules Must Not Become "Junk Drawers"

Names like `utils.py` or `common.py` are not inherently wrong, yet stuffing calculation helpers, DB queries, auth checks, networking, and HTML builders together binds **unrelated change reasons** into one file.

Prefer modules named after **capabilities or domain responsibilities**, such as `course_codes.py` or `progress_rules.py`, when functions genuinely cohere.

## 10. Unidirectional Dependencies and Avoiding Circular Imports

As shared modules interact, reuse creates a **dependency graph**. Understandable architectures maintain clear dependency direction:

```mermaid
flowchart TD
    A["api.py"] --> B["progress_service.py"]
    B --> C["progress_rules.py"]
    B --> D["progress_repository.py"]
    C --> E["Domain data types"]
    D --> E
```

This is an **illustrative diagram**, not a mandatory layout for every codebase.

If `progress_rules.py` imports `api.py` to read HTTP parameters, UI/API edits ripple back into domain logic. When modules mutually import at load time, Python hits **circular imports** and partially initialized module errors.

### 10.1. Improving Dependency Structure

- Place **stable shared domain types/concepts** at an appropriate shared layer.
- Pass **values** or **narrow interfaces** instead of letting core logic import outer interface layers.
- Avoid opening DB/network connections at import time inside modules meant for math/rules.
- If a circular import stems from over-splitting closely related code, consider **merging** rather than adding extra interfaces.

**Not every dependency cycle calls for another interface.** Sometimes the functions simply belong in one module.

### 10.2. Split Modules Only When Splitting Clarifies Responsibility

Ten tiny functions solving one narrow problem can be clearest in one single module. Turning every function into its own file increases navigation overhead without sharpening boundaries.

## 11. Stable Function Contracts Matter More Than Generic Names

A shared function is a **promise** to callers. Document:

1. **Input domain:** types, valid values, empty cases.
2. **Outputs:** return value and meaning.
3. **Errors:** when errors raise and which types.
4. **Side effects:** argument mutation, DB writes, network calls.
5. **Determinism:** do identical inputs give identical outputs?
6. **Costs:** algorithmic complexity, query counts, pagination, or resource limits.

### 11.1. A Computational Function with a Clear Contract

```python
def ty_le_hop_le(da_xong: int, tong: int) -> float:
    """Ratio over a non-empty target set.

    Requires: 0 <= da_xong <= tong and tong > 0.
    Returns float in [0, 1]; mutates no external state.
    """
    if type(da_xong) is not int or type(tong) is not int:
        raise TypeError("Two integers required")
    if not 0 <= da_xong <= tong or tong == 0:
        raise ValueError("Require 0 <= da_xong <= tong, tong > 0")
    return da_xong / tong


print(ty_le_hop_le(3, 4))  # 0.75
```

When two distinct policies exist for zero denominators, handle them **at the two callers** rather than adding flags:

```python
def ty_le_cho_hoc_vien(da_xong: int, tong: int) -> float | None:
    if tong == 0:
        return None
    return ty_le_hop_le(da_xong, tong)


def ty_le_cho_bao_cao(da_xong: int, tong: int) -> float:
    if tong == 0:
        return 0.0
    return ty_le_hop_le(da_xong, tong)
```

**Note:** these two wrappers illustrate separating zero-denominator policy; if inputs could be negative or mistyped, input validation must still apply per contract even when `tong == 0`.

### 11.2. Avoid Return Types That Morph Based on Flags

An API returning `float` when `as_percent=False` yet `"75%"` when `as_percent=True` forces callers to handle varying return types.

Clearer design:

```python
def dinh_dang_phan_tram(ty_le: float) -> str:
    if not 0.0 <= ty_le <= 1.0:
        raise ValueError("Ratio must be in [0,1]")
    return f"{ty_le * 100:.1f}%"


print(dinh_dang_phan_tram(0.75))  # 75.0%
```

Separating **computation** from **presentation** lets callers use numeric ratios across analytics, SQL, JSON, or UI without guessing return types.

## 12. Extracting Functions in Small, Verified Steps

**Refactoring** restructures internal code while **preserving observable behavior** under existing contracts. Extracting a function is a refactor—yet accidentally altering rules changes behavior rather than merely refactoring.

### 12.1. Safe Refactoring Process

1. **Record current behavior**: inputs, outputs, errors, side effects.
2. **Write tests** covering standard and boundary cases.
3. **Compare duplicates** to separate shared rules from differences.
4. **Extract one small function**, preserving step semantics.
5. **Migrate one caller** to the new function and test.
6. **Migrate remaining callers** only if they truly share the contract.
7. **Name and document clearly**, deleting dead code once unused.
8. **Re-measure performance/side effects** if query paths or loops shifted.

### 12.2. Do Not "Clean Up" and "Change Policy" Simultaneously

For example, when extracting course-code normalization, do not also switch from case-insensitive to case-sensitive silently—keep two distinct goals clear:

- **Refactor:** preserve the contract.
- **Business change:** explicitly update the contract and tests.

Small, separated steps make **isolating regressions** far easier, especially across multi-team codebases.

### 12.3. Function Contracts Cover Edge Cases, Not Just Main Formulas

If a function returned `None` for no data, changing it to `0.0` can make UI display "0%" instead of "no data yet." Both look like simple values, yet product meaning changed.

Preserve **edge behaviors** during refactors, or treat changes as explicit product decisions.

## 13. Reuse in SQL and Databases: Beyond Python Helpers

In real systems, a rule must be enforced **where it can actually be guaranteed**. For instance, "a learner has at most one active enrollment per course" cannot be enforced system-wide by an in-memory Python set inside one process.

### 13.1. Enforce Constraints at the Data Source

If the rule is **at most one enrollment per `(learner_id, course_id)`**, use a composite primary key:

```sql
CREATE TABLE enrollment (
    learner_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    PRIMARY KEY (learner_id, course_id)
);
```

This is a **minimal table example**: production schemas also need foreign keys to learner/course tables and status constraints. When multiple **enrollments across terms** are allowed, uniqueness keys must reflect that domain definition.

Why enforce uniqueness in the database? Two concurrent requests can both check "not yet enrolled" and both insert. A storage-level uniqueness constraint stops duplicate rows under concurrent writes.

### 13.2. Do Not Build One "Universal Query Helper" for Every Table

```python
# Easily abused API sketch:
def universal_query(table, fields, joins, filters, group_by, order_by, ...):
    ...
```

Generic query builders belong in database libraries, yet for a handful of business queries they:

- Obscure **query shapes**.
- Make permission and column whitelisting harder.
- Undermine index effectiveness.
- Complicate tracing when SQL is dynamically assembled across layers.

Dedicated helpers like `lay_dang_ky_theo_hoc_vien(id)` are often clearer and safer. Reuse **existing data-access libraries** rather than inventing a homegrown mini-ORM.

### 13.3. Watch for N+1 Queries Hidden by Extracted Helpers

A convenient helper:

```python
def lay_tieu_de_khoa_hoc(course_id: int) -> str:
    """Illustrative function querying DB by one ID."""
    ...
```

called inside a loop over 100 enrollments fires **100 queries**. Extracting a shared function does not reduce I/O; it only hides where queries happen.

The usual fix is **batching** once real usage needs it:

```text
Before: 100 calls to lay_tieu_de_khoa_hoc(id)
After:    1 call to lay_tieu_de_nhieu_khoa_hoc(ids)
```

Batching still needs attention to parameter limits, permissions, pagination, and DB constraints; the principle is **matching interfaces to real access patterns** instead of repeating expensive calls in loops.

## 14. Abstraction Can Mask Algorithmic Cost

Performance analysis must count **work inside called functions**, not function names or line counts.

```python
def co_hoc_vien(ids: list[int], target: int) -> bool:
    return target in ids
```

For an `n`-element list, membership requires linear scan, `O(n)` worst-case. Called inside a loop over `m` learners:

$$
T(m,n)=O(mn).
$$

When performing many lookups against **the same ID collection**, build a set once:

```python
def danh_dau_ma_da_dang_ky(
    query_ids: list[int],
    registered_ids: list[int],
) -> list[bool]:
    registered = set(registered_ids)
    return [course_id in registered for course_id in query_ids]


print(danh_dau_ma_da_dang_ky([7, 9, 8], [7, 8]))
# [True, False, True]
```

This checks whether queried course IDs appear in registered IDs. Under average-case hashing, time is roughly `O(m+n)` for `m` queries and `n` registered IDs, trading `O(n)` memory.

### 14.1. Optimization Is Not Writing a Generic Helper

Swapping a list for a set to match lookup patterns is a **data-structure decision**. It delivers far larger gains than deduplicating a few lines across helpers.

### 14.2. Abstractions Should Disclose Material Costs

If `get_course(course_id)` makes a network call, names and docs should indicate **I/O with latency and failure modes**, not masquerade as an in-memory dict lookup.

For large streams, returning a **full materialized list** consumes heavy RAM. **Iterators/generators**, pagination, or size caps may be warranted—yet add them only once requirements and access patterns are clear.

## 15. Dependency Injection: When Useful vs. Overkill

**Dependency injection** supplies a unit's external dependencies from outside rather than letting it construct or fetch them inside. It helps test logic without live DBs or networks.

### 15.1. Useful Case: Swapping Data Sources in Tests

```python
from collections.abc import Callable


def trang_thai_khoa_hoc(
    course_id: int,
    fetch_status: Callable[[int], str | None],
) -> str:
    if type(course_id) is not int or course_id <= 0:
        raise ValueError("Invalid course ID")

    status = fetch_status(course_id)
    return "NOT_FOUND" if status is None else status


fake_store = {7: "PUBLISHED", 8: "DRAFT"}


def fake_fetch(course_id: int) -> str | None:
    return fake_store.get(course_id)


print(trang_thai_khoa_hoc(7, fake_fetch))    # PUBLISHED
print(trang_thai_khoa_hoc(999, fake_fetch))  # NOT_FOUND
```

This function takes one **narrow callback**: fetch status by ID. It tests cleanly without standing up a DB.

### 15.2. You Do Not Need a DI Container for One Callback

When you only need to pass a function, pass it directly as shown. A system with dozens of collaborators, environment-driven wiring, and complex lifecycles may warrant a **DI container**; for small problems, a container only adds learning and debugging friction.

### 15.3. Do Not Abstract a Dependency Just to Mock Pure Math

For a pure function taking integers, inventing interfaces, mocks, factories, and repositories just to add two numbers is pointless.

Conversely, when a unit **genuinely calls an external service**, substituting a test double lets you test:

- Found vs. not-found cases.
- Timeouts or unavailable errors.
- Bounded retry behavior.
- Translating infrastructure faults into domain errors.

The deciding factor is **concrete value from substitutability**.

## 16. Extensible Design Once Evidence of Real Variants Exists

When a system genuinely has multiple strategies sharing **the same contract**, higher-order functions, protocols, or strategy objects fit well. Do not introduce them upfront without evidence.

### 16.1. Example: Multiple Course Ranking Criteria

```python
from collections.abc import Callable


def sap_xep_khoa_hoc(
    courses: list[dict[str, int]],
    key: Callable[[dict[str, int]], tuple[int, int]],
) -> list[dict[str, int]]:
    return sorted(courses, key=key)


courses = [
    {"id": 7, "lessons": 5, "learners": 100},
    {"id": 8, "lessons": 12, "learners": 80},
    {"id": 9, "lessons": 12, "learners": 120},
]

# Descending lesson count, breaking ties by ascending ID.
by_lessons = sap_xep_khoa_hoc(
    courses, key=lambda c: (-c["lessons"], c["id"])
)

# Descending learner count, breaking ties by ascending ID.
by_learners = sap_xep_khoa_hoc(
    courses, key=lambda c: (-c["learners"], c["id"])
)

print([c["id"] for c in by_lessons])   # [8, 9, 7]
print([c["id"] for c in by_learners])  # [9, 7, 8]
```

Here two real variants exist: **the same sorting operation** with **different ranking keys**. Passing `key` to `sorted` uses built-in language support without inventing a plugin system.

### 16.2. Sometimes You Do Not Even Need a Wrapper

In that example, callers could also invoke **`sorted(courses, key=...)` directly**. If `sap_xep_khoa_hoc` merely forwards parameters without adding useful contract guarantees, it can be a **redundant wrapper**.

Wrappers earn their keep when adding **validation, mandatory tie-breakers, purposeful logging, or stable domain rules** shared across callers.

### 16.3. Signs It Is Time for a Dedicated Strategy Abstraction

A strategy abstraction is worth considering when:

- At least two real implementations exist—not hypothetical ones.
- They share **one meaningful input/output interface**.
- Callers **need to select** a strategy at an explicit boundary.
- Correctness and performance of each strategy are independently testable.
- Evidence shows future extensions fit the same model.

If strategies differ completely in inputs, errors, lifecycles, and side effects, forcing one shared interface produces an ambiguous contract.

## 17. Least Coupling and Adaptability to Change

Good design is not having zero dependencies, but **depending on the right stable abstractions**.

### 17.1. Two Kinds of Change

**Implementation change:** optimizing membership checks from list to set while preserving exact outputs.

**Policy change:** course completion changes from 100% mandatory lessons to allowing specific exceptions.

These differ in scope:

- **Implementation** can be abstracted so callers stay unaware of optimizations.
- **Business decisions** affecting output semantics must be **explicitly published**.

Good abstraction prevents internal refactors from breaking callers, without falsely assuming all policies stay frozen forever.

### 17.2. Separating by "Reason to Change"

| Responsibility | When does it change? | Should be separated from |
| --- | --- | --- |
| Course-code normalization | Identifier format rules change | HTML UI, concrete DB queries |
| Ratio calculation | Scoring/completion rules change | HTTP, persistence |
| Authorization | User/role policies change | Pure mathematical functions |
| DB queries | Schema, indexes, access paths change | UI formatting |
| Percentage formatting | Locale, decimal places change | Division math itself |

**"One reason to change"** is a useful heuristic—not a mechanical rule limiting every function to one statement.

## 18. Testing Shared Cores and Divergent Policies

When splitting functions, ensure:

1. The shared core implements **the common rule accurately**.
2. Each caller preserves **its own specific policy**.
3. Edge cases do not shift accidentally.

### 18.1. Testing the Shared Ratio Kernel

```python
def test_ty_le_tap_hop() -> None:
    assert ty_le_tap_hop({1, 2, 3}, {1, 3, 99}) == 2 / 3
    assert ty_le_tap_hop({1}, set()) == 0.0
    assert ty_le_tap_hop({1}, {1}) == 1.0

    try:
        ty_le_tap_hop(set(), set())
    except ValueError:
        pass
    else:
        raise AssertionError("Empty target set must raise error")
```

### 18.2. Testing Distinct Policies

```python
def test_chinh_sach_tap_rong() -> None:
    assert tien_do_hoc_vien(set(), set()) is None
    assert tien_do_bao_cao(set(), set()) == 0.0
```

These two tests deliberately assert **two different outputs** for the same "empty target" situation. If someone later merges them into one default, tests immediately flag that the difference was **intentional**.

### 18.3. Tests Catch Wrong Abstractions

For the Section 7 threshold example:

```python
def test_chinh_sach_doc_lap() -> None:
    assert du_diem_qua_mon(60) is True
    assert du_diem_nhan_hoc_bong(60) is False
    assert du_diem_nhan_hoc_bong(85) is True
```

These tests protect **independent rules after divergence**, rather than only verifying one shared expression.

### 18.4. Safe Refactoring Also Checks Side Effects

If an old function **never mutated its input list** and an extracted replacement sorts the list in place, return values may match while **observable behavior broke**.

Beyond outputs, verify:

- Are mutable arguments modified?
- Do exceptions raise under the exact same conditions?
- Does it trigger extra queries or writes?
- Does side-effect ordering matter?
- For I/O, are transactions or idempotency affected?

## 19. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "Two similar blocks must be merged" | Couples policies that evolve independently | Check semantics and reasons to change |
| "DRY means zero duplicate lines" | Produces needless abstractions | Focus on single sources of knowledge/rules |
| "Two cases require a framework" | Unneeded layers and config complexity | Start with small functions |
| "YAGNI means skip tests/contracts" | Code becomes brittle and hard to change | Keep solid foundations; skip imaginary features |
| "One shared function must handle all variants" | Bloated flags and branches | Share stable core; keep separate policies distinct |
| "Dumping everything in `utils.py` is organized" | Cross-domain coupling | Group by cohesive responsibility |
| "Adding interfaces automatically reduces coupling" | Masks bad design and adds jumps | Add interfaces only for real substitutability |
| "Extracting functions never hurts speed" | Shared helpers can multiply queries or copies | Analyze and profile execution paths |
| "An in-app set guarantees global uniqueness" | Concurrent requests still insert duplicates | Enforce constraints at the source of truth |
| "Returning `None` vs. `0` is identical" | Changes edge-case domain meaning | Document and test edge contracts |
| "Refactors can bundle policy tweaks" | Makes regressions hard to diagnose | Separate structural changes from rule changes |
| "More functions always improves readability" | Fragmented jumping without clarity | Split only along clear boundaries |
| "If we don't generalize now, we'll be stuck" | Leads to over-engineered defensive code | Keep code simple, tested, and well-bounded |

## 20. Decision Process Before Extracting a Function

A short workflow when spotting duplicate code:

### Step 1 — Identify Current Need

Does the product currently need **one concrete behavior**, or are there already **multiple proven variants**? Do not start from a design pattern's name.

### Step 2 — Write Contracts for Existing Blocks

For each block: inputs, outputs, errors, side effects, bounds, and empty cases. If they differ, do not blindly assume they are the same function.

### Step 3 — Ask "Do They Change Together?"

When rules evolve, must every duplicate **change simultaneously**? If not, similarity may be coincidental.

### Step 4 — Pick the Smallest Abstraction

Prefer a small helper or cleanly named pure function over a strategy hierarchy or plugin system until real needs justify more.

### Step 5 — Write Tests Protecting Divergent Policies

Tests must verify not only shared math, but also **intentional differences**.

### Step 6 — Refactor One Call Site at a Time

Preserve behavior, migrate incrementally, and verify outputs and side effects. If the new function name or parameters feel awkward, the abstraction model is likely off.

### Step 7 — Observe Real Change History

Over several product iterations, notice which code actually changes together. Empirical history beats long-range architectural guessing.

### Decision Flowchart

```mermaid
flowchart TD
    A["Spot two similar code blocks"] --> B{"Same semantics and contract?"}
    B -- "No" --> C["Keep separate, name clearly"]
    B -- "Yes" --> D{"Change under the same rule?"}
    D -- "No / unclear" --> E["Hold off merging; add tests"]
    D -- "Yes" --> F{"Does shared part have clear boundary?"}
    F -- "Not yet" --> G["Clarify inputs, outputs, and side effects"]
    G --> F
    F -- "Yes" --> H["Extract small function"]
    H --> I["Test shared core + separate policies"]
    I --> J{"Do multiple modules genuinely need it?"}
    J -- "No" --> K["Keep helper close to callers"]
    J -- "Yes" --> L["Create stable API/module"]
```

Flowcharts do not replace engineering judgment. Where **uniqueness, safety, or compliance** must hold across systems, centralizing a rule at the authoritative layer may be warranted immediately even with few callers.

## 21. Self-Practice Exercises with Suggested Answers

### Exercise 1 — Code Duplication vs. Policy Duplication

Two functions both check `diem >= 50`: one to pass a course, one for a scholarship. Today they match. Should both be replaced immediately by `dat_nguong_50`?

**Answer:** Hold off. They may be **two independent policies**. If one threshold changes, the other must not shift silently; keep domain-specific names and test separately.

### Exercise 2 — Centralizing a Truly Shared Rule

Three APIs normalize course codes with `strip()` then `casefold()`. What risks arise if each writes its own? Where should the boundary sit?

**Hint:** Risk that one API skips normalization or empty checks. Create `chuan_hoa_ma_khoa_hoc(ma: str) -> str` with validation; every caller sharing the **same code contract** calls it, tested for case, whitespace, and empty strings.

### Exercise 3 — Separating Math from Policy

Student screen returns `None` when no mandatory lessons exist; admin report returns `0.0`. Both divide completed by total when positive. Which part should be shared?

**Answer:** Share the ratio calculation on a **non-empty set**; keep the two empty-denominator policies in their respective callers. Do not force one default onto both.

### Exercise 4 — Combinatorial Flag Explosion

A function has 6 independent Boolean flags. How many theoretical combinations exist? Must every combination have its own test?

**Answer:** `2^6=64` combinations. Not all are necessarily valid or require individual tests, yet many flags inflate comprehension and interaction-testing cost; check whether unrelated responsibilities were mixed.

### Exercise 5 — Is This Wrapper Useful?

A team writes:

```python
def my_sort(items, key):
    return sorted(items, key=key)
```

Does this help over calling `sorted` directly?

**Hint:** If the wrapper forwards arguments verbatim with no added contract, validation, or shared rule, it **likely adds no value**. Only if it enforces standard tie-breakers or domain safety checks does it earn its keep.

### Exercise 6 — Choosing Reuse Level

An app has one JSON endpoint and zero plans for other formats. Should it immediately build `AbstractFormatter` and four speculative subclasses?

**Answer:** Usually no. A simple formatting function with tests fits current needs; evolve only when real variants arrive.

### Exercise 7 — Dependency Analysis

A progress function takes `request`, `db_connection`, and `ui_theme`, queries DB, and returns HTML. Why is it hard to reuse?

**Answer:** It mixes I/O, domain math, and presentation. Reusing the formula in a batch job forces mocking unrelated web/UI dependencies. Separate pure progress math, data access, and presentation.

### Exercise 8 — N+1 Queries Hidden in a Helper

A screen loops through 200 enrollments and calls a helper querying course title per row. At most how many helper calls run? Does extracting the helper eliminate the bottleneck?

**Answer:** 200 calls; if each executes a DB query, 200 queries run. Extracting a helper **does not solve** I/O round-trip cost; consider batch loading or suitable query design.

### Exercise 9 — Uniqueness Under Contention

Two requests concurrently enroll learner 101 into course 7. Why is an in-memory `seen` set per process insufficient to ensure one record?

**Answer:** Separate processes hold separate memory, and check-then-write races concurrently. Enforce appropriate uniqueness constraints in the DB and handle conflicts in the app.

### Exercise 10 — Does Refactoring Change the Contract?

A function currently returns `None` on missing data; after refactoring it returns `0.0`. Since both signify "no progress," is this a pure refactor?

**Answer:** No. Changing return value semantics and type can break callers. This is a **behavior change** needing explicit sign-off and tests, not a pure structural refactor.

### Exercise 11 — Same Rule, Different Teams

Team A owns course codes and Team B owns order IDs; both currently run `strip().casefold()`. Should they create one `normalize_anything` for everything?

**Hint:** Only if there is a **genuinely shared low-level normalization contract**. If order IDs later become case-sensitive, sharing breaks them. Domain functions may call a tiny technical helper **when** rules truly match, without hiding domain differences.

### Exercise 12 — Interface vs. Callback

A function reads course status from a DB, and you want to fake it in tests. Currently only one operation needs swapping: `fetch_status(id)`. Do you need a full DI container?

**Answer:** No. Pass a `Callable[[int], str | None]` function parameter. Consider larger DI structures only once multiple collaborators and complex lifecycles appear.

### Exercise 13 — Testing Divergent Policies

Write two tests for "student with no mandatory lessons → `None`" and "report with no selected lessons → `0.0`." What happens if someone merges both functions and returns `0.0` everywhere?

**Hint:** The student-screen test fails, immediately signaling that the original difference was **intentional** rather than redundant duplication.

### Exercise 14 — Where Should Helpers Live?

A helper is used by two functions **inside the same module** and nowhere else. Must you create a new public package for it?

**Answer:** No. Keep it as an internal helper near its callers with a clear name and tests. Only promote to a shared public API when multiple modules genuinely share a stable contract.

## 22. Checklist Before "Generalizing"

1. **Problem:** what is the actual current need—proven real callers or imaginary scenarios?
2. **Semantics:** do the blocks share the same rule or merely syntax?
3. **Reason to change:** when one rule changes, must the other places always change together?
4. **Edge cases:** do empty, missing, not-found, error, and invalid inputs match?
5. **Contract:** are inputs, outputs, side effects, exceptions, and complexity clear for the shared part?
6. **Naming:** can the helper name state its responsibility without `any`, `generic`, or `universal`?
7. **Simplicity:** would a tiny helper or keeping two short blocks separate be clearer?
8. **Configuration:** are we piling on flags and hard-to-verify combinations?
9. **Modules:** which domain owns the shared piece, and does sharing introduce circular or cross-domain coupling?
10. **Data:** must integrity rules live at the source of truth rather than just in shared code?
11. **Performance:** does the new abstraction hide I/O, create N+1 queries, copy extra data, or alter Big-O?
12. **Testing:** are both the shared core and intentionally differing policies tested?
13. **Cost of change:** can editing one case still break unrelated cases?
14. **Evidence:** have enough real uses emerged to reveal stable variation patterns?
15. **Compatibility:** must existing callers or legacy data keep working; are refactors separated from policy changes?

**Remember:** **good reuse** puts **genuinely shared rules** in one place with a clear contract; **premature abstraction** adds machinery, parameters, and coupling before knowing what truly evolves together. DRY avoids duplicating **knowledge**, not identical lines of code. When unsure, keep solutions **simple, clearly named, testable, and easy to change**, extracting shared cores based on evidence from real use cases. Well-designed functions and modules help parts of a system collaborate without coupling independent policies together.
