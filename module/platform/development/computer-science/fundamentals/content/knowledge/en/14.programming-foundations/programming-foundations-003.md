# Branching, Compound Conditions, and Avoiding Hard-to-Follow Logic

A learning platform needs to decide whether to allow a learner to enroll in a course. The learner must be logged in, the account must not be locked, the course must be open, prerequisite lessons must be completed, and seats must still be available. If all requirements are stuffed into a single long `if` expression, the program might run, yet it becomes hard to answer: **which condition failed, which condition is checked first, and is there any case accidentally allowed to enroll?**

*Branching* lets a program take different actions depending on state and data. Yet branching correctly is not merely placing `if`, `elif`, and `else` with valid syntax. We must translate requirements into **logical propositions**, consider **all important input combinations**, manage **evaluation order**, and organize code so others can verify which conditions lead to which outcomes.

This lesson belongs to the **Programming Foundations** chapter of the computer science fundamentals platform. Examples primarily use **Python 3** to focus on reasoning, though the principles apply broadly to Java, JavaScript, C#, SQL, and other languages once differences in operators, data types, and expression evaluation are accounted for.

After this lesson, you will be able to explain and apply these techniques:

1. Translate business rules into accurate Boolean expressions.
2. Distinguish independent branches, mutually exclusive branches, and priority order.
3. Safely use `and`, `or`, `not`, parentheses, and short-circuit evaluation.
4. Reduce nesting depth using **guard clauses**, meaningful condition names, and decision tables.
5. Test boundary cases, condition combinations, and rejection policies.
6. Distinguish in-program logic from real-world constraints of data, databases, and concurrent systems.

## 1. How Does Branching Control Execution Flow?

A program does not necessarily execute every statement in a straight line. A **conditional statement** decides whether to execute or skip a branch based on the evaluation result of a condition.

~~~python
completed_lessons = 8

if completed_lessons >= 5:
    print("Eligible for certificate")
else:
    print("Not eligible yet")
~~~

With the sample data, the program prints the eligible message. When `completed_lessons = 4`, the `else` branch executes.

Simple diagram:

~~~text
             [completed_lessons >= 5?]
                        |
              +---------+---------+
              |                   |
             True               False
              |                   |
         [Eligible]        [Not eligible]
              |                   |
              +---------+---------+
                        |
                    Continue
~~~

### 1.1. Conditions Must Be Defined from the Specification

Why **5** lessons? Should the condition use `>=` or `>`? Are partially completed lessons counted? These are **problem-specification** questions, not syntax questions.

If the requirement is "complete **at least** 5 lessons," the correct comparison is:

\[
completed\_lessons\ge5.
\]

If `> 5` is used, someone who has completed exactly 5 lessons will be rejected. A single character difference in an operator can break the entire business rule.

### 1.2. Conditions Do Not Have to Be Numeric Comparisons

Conditions can be based on:

- Boolean values: `is_active`.
- Relational comparisons: `score >= 80`.
- Set membership: `role in allowed_roles`.
- Data presence: `lesson is not None`.
- Results of predicate function calls: `has_completed_prerequisites(user, course)`.

What they have in common is that the condition must evaluate to **true or false** under the language's rules. Do not equate "an expression usable in an `if`" with "an expression designed accurately for business logic."

## 2. `if`, `elif`, `else`, and Independent Branches

In Python, the chain:

~~~python
if condition_a:
    action_a()
elif condition_b:
    action_b()
else:
    action_default()
~~~

means:

1. Check `condition_a`. If true, run `action_a()` and **do not check** `condition_b` in the same chain.
2. If A is false, check B. If B is true, run `action_b()`.
3. If all prior conditions are false, run the `else` branch.

**At most one branch** in an `if/elif/else` chain is chosen. This differs from **multiple independent `if` statements**.

### 2.1. Two Independent Conditions Can Both Be True

~~~python
is_student = True
has_discount_code = True

benefits = []

if is_student:
    benefits.append("student")

if has_discount_code:
    benefits.append("coupon")

assert benefits == ["student", "coupon"]
~~~

Both separate `if` statements can run. If you replace the second `if` with `elif`, the discount-code check will be **skipped whenever `is_student` is already true**.

Therefore:

- Use **independent `if` statements** when multiple rules can apply at the same time.
- Use **`if/elif/else`** when you need to choose **one branch out of several options by priority order**.

If actions have cumulative effects (discounts, awarding badges, logging), you must also determine **whether they are allowed to combine**. Changing `if` to `elif` is not just formatting; it can change the result.

### 2.2. `else` Is the Remainder, Not a New Condition

~~~python
if score >= 80:
    level = "Excellent"
elif score >= 50:
    level = "Pass"
else:
    level = "Fail"
~~~

The `else` branch means "**none of the above conditions held**." Within the domain of valid scores, that corresponds to `score < 50`.

If input can be `None` or a string not convertible to a number, the comparison may **raise an error before reaching `else`**. `else` does not automatically handle all invalid data.

## 3. Boolean Algebra: The Foundation for Combining Conditions

A **Boolean proposition** has two logical values: **True** and **False**. The basic operations:

- \(A\land B\): "A **and** B", true when both are true.
- \(A\lor B\): "A **or** B", true when at least one of the two is true.
- \(\neg A\): "**not** A", flips true/false.

In Python, they are typically written using `and`, `or`, and `not`.

### 3.1. Truth Table

| A | B | `A and B` | `A or B` | `not A` |
| --- | --- | --- | --- | --- |
| False | False | False | False | True |
| False | True | False | True | True |
| True | False | False | True | False |
| True | True | True | True | False |

Key points to remember:

**AND** requires **both** conditions.

\[
\text{enrolled}=
\text{logged in}\land\text{seats available}.
\]

**OR** requires **at least one** condition.

\[
\text{can view material}=
\text{purchased}\lor\text{granted free access}.
\]

**NOT** negates a condition.

\[
\text{locked}=\neg\text{active}.
\]

For business conditions, check whether the word "or" in natural language truly means **inclusive OR** (both A and B true is still accepted) or **exactly one of the two** (*exclusive OR*, XOR).

### 3.2. Inclusive "Or" and XOR

~~~python
has_email = True
has_phone = True

either_contact = has_email or has_phone
exactly_one_contact = has_email != has_phone

assert either_contact is True
assert exactly_one_contact is False
~~~

For example, "the user provides an email **or** a phone number" requires clarification:

- **At least one method:** `email_present or phone_present`.
- **Exactly one method:** `email_present != phone_present` when both are true Booleans.

You cannot infer XOR meaning solely from the word "or" in an unconfirmed description.

### 3.3. Implication in Business Requirements

The rule "if the account is a teacher, then identity must be verified" has the form:

\[
is\_teacher\Rightarrow is\_verified.
\]

This proposition is equivalent to:

\[
\neg is\_teacher\lor is\_verified.
\]

It **does not** mean "only teachers may be verified." A non-teacher may also be verified; the rule still holds.

Distinguishing **necessary condition**, **sufficient condition**, and **biconditional equivalence** helps avoid writing branches that block the wrong users.

## 4. Operator Precedence and Parentheses

In Python, considering only these three logical operators, precedence from highest to lowest is:

1. `not`.
2. `and`.
3. `or`.

Example:

~~~python
is_teacher = False
is_admin = True
course_is_open = False

a = is_teacher or is_admin and course_is_open
b = (is_teacher or is_admin) and course_is_open

assert a is False  # False or (True and False)
assert b is False  # (False or True) and False
~~~

The example above happens to give the same result; to see the difference, change `is_teacher=True`:

~~~python
is_teacher = True
is_admin = False
course_is_open = False

a = is_teacher or is_admin and course_is_open
b = (is_teacher or is_admin) and course_is_open

assert a is True
assert b is False
~~~

The two expressions have **different semantics**:

\[
A\lor(B\land C)
\quad\ne\quad
(A\lor B)\land C
\]

in general.

### 4.1. Place Parentheses to Express Meaning, Not Just Valid Syntax

If the rule is "teacher **or** administrator, **and** the course must be open," write:

~~~python
can_access = (is_teacher or is_admin) and course_is_open
~~~

If the rule is "teachers always have access; administrators only get in when the course is open," the expression is:

~~~python
can_access = is_teacher or (is_admin and course_is_open)
~~~

Before adding parentheses, determine **the actual rule**. Parentheses cannot fix an unclear business requirement.

### 4.2. Some Comparison Operators

~~~python
score = 75

assert 0 <= score <= 100
assert score >= 50 and score < 80
assert not (score < 50 or score >= 80)
~~~

Python allows **chained comparisons** like `0 <= score <= 100`. This is not pairwise comparison followed by comparing `True` to 100. It is a way of expressing two consecutive conditions with the specific evaluation semantics of chained comparisons.

Do not copy chained comparison syntax into another language without checking: not every language supports it or interprets it like Python.

### 4.3. Comparison Is Not Assignment

In Python:

- `x = 5`: assigns a value to a variable.
- `x == 5`: tests equality.
- `x != 5`: tests inequality.
- `x is None`: checks identity with the singleton `None`.

Confusing assignment and comparison is a classic bug across many languages. Some languages allow assignment inside conditional expressions, making type checks, compiler warnings, and code reviews essential.

## 5. Short-Circuit Evaluation: `and` and `or` Do Not Always Evaluate Both Sides

Python evaluates the operands of `and` and `or` left-to-right and **stops as soon as the truth outcome is determined**:

- For `A and B`: if A is false, B **is not evaluated**.
- For `A or B`: if A is true, B **is not evaluated**.

This is **short-circuit evaluation**.

### 5.1. Using Short-Circuiting for Safe Checks

~~~python
def first_item_or_none(values):
    if values is not None and len(values) > 0:
        return values[0]
    return None


assert first_item_or_none(None) is None
assert first_item_or_none([]) is None
assert first_item_or_none([7, 8]) == 7
~~~

The condition `len(values) > 0` is only evaluated when `values is not None` holds. Reversing the order can fail:

~~~python
# May raise TypeError if values is None:
# if len(values) > 0 and values is not None:
#     ...
~~~

Another safe way to structure this is with guard clauses:

~~~python
def first_item_or_none(values):
    if values is None:
        return None
    if not values:
        return None
    return values[0]
~~~

### 5.2. Short-Circuit Evaluation and Cost

Suppose `is_cached(key)` is cheap while `fetch_remote(key)` requires a network service call. The condition:

~~~python
if is_cached(key) or fetch_remote(key):
    ...
~~~

can avoid a network call when cached data suffices to produce True under the **defined logic**. Yet such expressions are often a sign to review: `fetch_remote` might return data rather than a Boolean, might raise errors, and a **cache hit** does not necessarily mean all other checks can be skipped.

Do not optimize condition order in a way that accidentally changes **security rules, data rules, or side effects**.

### 5.3. Python `and` and `or` Return Operands, Not Always `bool`

~~~python
value = "" or "Default"
assert value == "Default"

result = 0 and 123
assert result == 0
assert type(result) is int
~~~

In Python, `A or B` returns the first operand with true *truthiness*, or the last operand; `A and B` returns the first operand with false truthiness, or the last operand. Therefore:

~~~python
requested_limit = 0
limit = requested_limit or 100
assert limit == 100
~~~

The code above **loses the valid value 0** if 0 means "return no results." When you want a default **only when the value is missing**:

~~~python
requested_limit = 0
limit = 100 if requested_limit is None else requested_limit
assert limit == 0
~~~

### 5.4. Do Not Rely on Side Effects That Short-Circuiting Skips

~~~python
calls = []

def record_second():
    calls.append("called")
    return True

if True or record_second():
    pass

assert calls == []
~~~

If the program needs to log, measure, or modify data, do not hide that operation on the right-hand side of a Boolean expression where **you cannot be sure it will execute**.

Better: separate **checking conditions** from **actions with side effects**, unless short-circuiting itself is the designed and tested contract.

## 6. True Booleans and Truthiness

Python allows many non-`bool` values to appear in `if` statements:

| Value | Result when used as a condition |
| --- | --- |
| `False` | False |
| `None` | False |
| `0`, `0.0` | False |
| `""` | False |
| `[]`, `{}`, `set()` | False |
| Non-zero numbers | True |
| Non-empty strings | True |
| Non-empty lists/collections | True |

This is called **truthiness**. It is convenient for checking empty data, yet can erase **business distinctions**.

### 6.1. "Missing", "Empty", and "Zero" Can Differ

Suppose an API has a `comment` field:

- Field omitted: keep current comment unchanged.
- `""` passed: clear the comment contents.
- Another string passed: update the comment.

If written as:

~~~python
if payload.get("comment"):
    update_comment(payload["comment"])
~~~

the empty string is ignored, so **clearing the comment never happens**.

A clear approach:

~~~python
MISSING = object()

def requested_comment_update(payload: dict):
    value = payload.get("comment", MISSING)

    if value is MISSING:
        return ("NO_CHANGE", None)
    if not isinstance(value, str):
        return ("INVALID", None)
    return ("UPDATE", value)


assert requested_comment_update({})[0] == "NO_CHANGE"
assert requested_comment_update({"comment": ""}) == ("UPDATE", "")
assert requested_comment_update({"comment": "New"}) == ("UPDATE", "New")
~~~

When data distinguishes **missing**, **null**, **empty**, and **specific values**, model each state explicitly instead of collapsing everything under `if not value`.

### 6.2. Explicit Types for Important Rules

If a "verified" field must be a Boolean, do not assume the string `"false"` means False:

~~~python
assert bool("false") is True
assert bool("") is False
~~~

Non-empty strings have true truthiness. For JSON, form data, or environment variables, **parse and type-check** according to the contract before using them in conditional branches. Python type hints do not automatically coerce external data into the right type.

## 7. Overlapping Branches and Priority Order

Consider grading classification:

~~~python
def classify_wrong(score: int) -> str:
    if score >= 50:
        return "Pass"
    elif score >= 80:
        return "Excellent"
    return "Fail"
~~~

The branch `score >= 80` **is never chosen**: every score of 80 or above already satisfies `score >= 50` and returns in the first branch.

Fixed:

~~~python
def classify_score(score: int) -> str:
    if not 0 <= score <= 100:
        raise ValueError("Score must be in [0, 100]")
    if score >= 80:
        return "Excellent"
    elif score >= 50:
        return "Pass"
    return "Fail"


assert classify_score(100) == "Excellent"
assert classify_score(80) == "Excellent"
assert classify_score(79) == "Pass"
assert classify_score(50) == "Pass"
assert classify_score(49) == "Fail"
~~~

### 7.1. Order Is Part of the Specification

A chain of branches can express a **priority**:

1. Reject invalid data.
2. Handle high-severity special cases.
3. Handle lower-priority cases.
4. Provide a default branch.

Changing the order can change the result when **multiple conditions hold simultaneously**. If priority is not intentional, design conditions to be **mutually exclusive** or separate independent actions into distinct `if` statements.

### 7.2. Value Intervals: Know Your Endpoints

For integer scores in \([0,100]\):

| Interval | Result |
| --- | --- |
| \(80\le score\le100\) | Excellent |
| \(50\le score<80\) | Pass |
| \(0\le score<50\) | Fail |

Writing intervals explicitly avoids:

- **Gaps:** some score falls into no branch.
- **Unintended overlap:** a score satisfies multiple branches while ordering hides it.
- **Boundary errors:** exact scores of 50 or 80 get handled wrongly.

If scores are floating-point numbers, define handling for **NaN**, infinity, or rounding. In Python, greater-than/less-than comparisons with NaN can all evaluate to False, causing a branch chain to fall through to `else` unnoticed.

## 8. Deeply Nested Logic and Guard Clauses

One symptom of hard-to-follow code is **arrow code**: each rule opens another level of indentation.

~~~python
def may_start_course_nested(user, course):
    if user is not None:
        if user.is_authenticated:
            if not user.is_suspended:
                if course is not None:
                    if course.is_open:
                        if course.seats_available:
                            return True
    return False
~~~

This code may satisfy certain conditions, yet to see "why it was rejected" you have to trace through many levels. It also does not yet check prerequisites or existing enrollment if business rules require them.

A **guard clause** handles each unsatisfied condition and **exits the current path**:

~~~python
def may_start_course(user, course):
    if user is None:
        return False
    if not user.is_authenticated:
        return False
    if user.is_suspended:
        return False
    if course is None:
        return False
    if not course.is_open:
        return False
    if not course.seats_available:
        return False
    return True
~~~

The branches become nearly **flat**, making each condition easy to read and rejection reasons easy to add.

### 8.1. Guard Clauses Do Not Mean "Always Return as Early as Possible"

Multiple `return` points work well when each point has a clear meaning and no shared cleanup is needed. However, for resources that must be released, transactions, or operations that must run reliably, use mechanisms such as `try/finally`, context managers, or transactions instead of letting early exits skip mandatory work.

~~~python
def load_lines(path):
    with open(path, encoding="utf-8") as file:
        lines = file.readlines()

    if not lines:
        return []
    return [line.strip() for line in lines]
~~~

The context manager handles closing the file by contract, even if an exception occurs inside the block. **Readable structure** must go together with **proper resource management**, not just shallow indentation.

### 8.2. When Should You Keep a Nested Branch?

If two conditions together establish a **context**—for example, "only when authentication succeeds do we perform multiple permission-dependent actions"—placing those actions in one block can make the meaning clearer.

The goal is not **erasing every nested `if`**, but reducing nesting levels that force readers to keep too many conditions in mind at once.

## 9. Naming Conditions So Programs Express Rules

Compare two styles:

~~~python
if (user is not None and user.active and
        course is not None and course.open and
        user.completed >= course.required and
        not user.blocked):
    ...
~~~

and:

~~~python
authenticated = user is not None and user.active
course_available = course is not None and course.open
prerequisites_met = (
    course_available
    and authenticated
    and user.completed >= course.required
)
account_allowed = authenticated and not user.blocked

if prerequisites_met and account_allowed:
    ...
~~~

The named version reveals the concepts, yet this illustration contains an important detail: `user.active` does not necessarily mean **authenticated**. The name `authenticated` is only accurate if that is the **defined system rule**. Otherwise, a nice name can disguise a wrong check.

### 9.1. Condition Names Should Answer Business Questions

Prefer:

- `is_authenticated`.
- `has_active_subscription`.
- `prerequisites_met`.
- `can_view_private_material`.
- `course_has_capacity`.

Avoid names like:

- `flag1`, `check2`, `ok`.
- `is_not_unavailable`.
- `status_valid_flag` if it does not specify what "valid" means.

Meaningful names make code read like a **testable translation of the requirements**.

### 9.2. Extracting Long Conditions into Small Functions

~~~python
def has_required_lessons(completed_ids, required_ids):
    """All prerequisite lessons have been completed."""
    return set(required_ids).issubset(completed_ids)


completed = {"L01", "L02", "L03"}
required = {"L01", "L03"}
assert has_required_lessons(completed, required)
~~~

Well-named functions support logic reuse and independent testing. However, **do not extract every simple comparison into a function** that forces readers to jump across multiple files just to understand one condition.

### 9.3. Pure Predicates Are Easy to Reason About

A **predicate** should prefer taking data and returning a result **without mutating data or making unnecessary service calls**.

~~~python
def is_passing(score: int) -> bool:
    return score >= 50
~~~

With the same input, this function returns the same result, is easy to test, and composes cleanly in combined expressions.

Conversely, a function named `has_capacity()` that simultaneously **decrements remaining seats** causes the condition to mutate state and becomes dangerous if called twice. Separating **checking** from **updating** is a good default, though when atomicity is required in concurrent systems, the update operation must combine the check at the authoritative data store.

## 10. Decision Tables: Seeing All Combinations Instead of Reading One Long Expression

When multiple conditions exist, a **decision table** describes the outcome for meaningful scenarios.

For example, a system allows course enrollment when:

- The user is logged in.
- The account is not locked.
- The course is open.
- Prerequisites are completed.
- Seats are available.

A **priority-ordered** table might look like:

| Order | Logged in | Locked | Course open | Prereq met | Seats | Outcome |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | No | * | * | * | * | `UNAUTHENTICATED` |
| 2 | Yes | Yes | * | * | * | `ACCOUNT_LOCKED` |
| 3 | Yes | No | No | * | * | `COURSE_CLOSED` |
| 4 | Yes | No | Yes | No | * | `PREREQUISITES_MISSING` |
| 5 | Yes | No | Yes | Yes | No | `COURSE_FULL` |
| 6 | Yes | No | Yes | Yes | Yes | `ALLOWED` |

The `*` symbol means **the value does not matter for that row** because a higher-priority rule already decided the outcome.

This is a **priority-ordered table**, not a truth table enumerating all \(2^5=32\) combinations. The table compresses cases using the **first match wins** rule.

### 10.1. A Pure Implementation to Compute the Decision

~~~python
from dataclasses import dataclass
from enum import Enum


class EnrollmentDecision(Enum):
    UNAUTHENTICATED = "unauthenticated"
    ACCOUNT_LOCKED = "account_locked"
    COURSE_CLOSED = "course_closed"
    PREREQUISITES_MISSING = "prerequisites_missing"
    COURSE_FULL = "course_full"
    ALLOWED = "allowed"


@dataclass(frozen=True)
class EnrollmentFacts:
    authenticated: bool
    account_locked: bool
    course_open: bool
    prerequisites_met: bool
    seats_available: bool


def decide_enrollment(facts: EnrollmentFacts) -> EnrollmentDecision:
    if not facts.authenticated:
        return EnrollmentDecision.UNAUTHENTICATED
    if facts.account_locked:
        return EnrollmentDecision.ACCOUNT_LOCKED
    if not facts.course_open:
        return EnrollmentDecision.COURSE_CLOSED
    if not facts.prerequisites_met:
        return EnrollmentDecision.PREREQUISITES_MISSING
    if not facts.seats_available:
        return EnrollmentDecision.COURSE_FULL
    return EnrollmentDecision.ALLOWED


ready = EnrollmentFacts(True, False, True, True, True)
assert decide_enrollment(ready) is EnrollmentDecision.ALLOWED

full = EnrollmentFacts(True, False, True, True, False)
assert decide_enrollment(full) is EnrollmentDecision.COURSE_FULL

locked = EnrollmentFacts(True, True, False, False, False)
assert decide_enrollment(locked) is EnrollmentDecision.ACCOUNT_LOCKED
~~~

This code returns a **clearly named decision result**. The branches follow the table's exact order; when a user is locked and the course is also closed, it returns `ACCOUNT_LOCKED` first according to the defined priority.

### 10.2. Why Use `Enum` Instead of Arbitrary Strings?

If one place returns `"COURSE_FULL"` and another checks `"FULL"`, code easily suffers from hard-to-spot typos. A centrally defined set of outcomes helps validate legal states and supports testing.

However, enum types also need **compatibility rules** when data is persisted or sent over APIs. When adding a new rejection reason, older client apps might not yet know how to display it.

### 10.3. Priority Rules Must Be Confirmed

There is no universal law saying "account locked" must be reported before "course closed." A product might decide **not to reveal the existence of a course** to unauthenticated users, or require a generic error code to avoid leaking information.

**Decision tables reflect the chosen policy.** They do not decide policy on behalf of the designer.

## 11. Avoiding Combinatorial Condition Explosion

With \(k\) independent Boolean conditions, there are:

\[
2^k
\]

value combinations. Ten conditions already create up to **1,024 combinations**; twenty conditions create over a million.

You cannot assume every combination is valid or requires a distinct action. Some combinations are **impossible states** under system invariants, while others lead to the same outcome.

### 11.1. Grouping Conditions by Meaning

Instead of one chain of 15 conditions:

~~~text
is_logged_in
and email_verified
and not suspended
and correct_tenant
and course_open
and ...
~~~

you can split them into groups:

~~~text
access_allowed
    = identity_valid
      AND authorization_valid

enrollment_allowed
    = access_allowed
      AND course_accepting_enrollments
      AND learning_prerequisites_met
      AND duplicate_enrollment_absent
~~~

Each group needs a **clear contract and separate tests**. Avoid using generic group names like `all_ok` without knowing what they guarantee.

### 11.2. Separating Decision and Execution

A useful way to organize this:

~~~text
Type-checked input
          |
          v
Gather required facts/state
          |
          v
Compute decision (pure decision)
          |
          +-- reject --> reason / API response
          |
          +-- allow  --> execute controlled operation
                               |
                               v
                         check constraints on write
~~~

Separating the decision step aids testing, but does not replace **atomic constraints** when updating shared data. A decision valid at \(t_1\) may no longer be valid at \(t_2\).

## 12. Exhaustive and Mutually Exclusive Branches

When a state variable has only a few valid values, branches should cover **every permitted state** and not accidentally handle one state with two conflicting actions.

~~~python
from enum import Enum


class LessonState(Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"


def label_for_state(state: LessonState) -> str:
    if state is LessonState.DRAFT:
        return "Draft"
    if state is LessonState.PUBLISHED:
        return "Published"
    if state is LessonState.ARCHIVED:
        return "Archived"
    raise ValueError("Unsupported state")
~~~

The final error branch prevents silently treating a new, unhandled state as "draft" or "published."

### 12.1. `match/case` and Value Groups

From Python 3.10 onward, `match/case` can express structural choices:

~~~python
def status_label(state: str) -> str:
    match state:
        case "draft":
            return "Draft"
        case "published":
            return "Published"
        case "archived":
            return "Archived"
        case _:
            raise ValueError("Invalid state")


assert status_label("draft") == "Draft"
~~~

`match` works well for certain kinds of **data-pattern** selection, though it does not eliminate the need for specification and complete checks. A short `if/elif` chain can be clearer if there are only two Boolean rules.

**Note:** Python's `match/case` is **structural pattern matching**, not merely a value-comparing "switch" as in other languages. Complex patterns must be learned and tested separately.

### 12.2. When Conditions Are Not Mutually Exclusive

For achievement badges:

~~~python
badges = []
if completed_lessons >= 10:
    badges.append("Diligent")
if passed_final_exam:
    badges.append("Exam Passed")
if contributed_examples:
    badges.append("Contributor")
~~~

One person can earn **multiple badges**. Forcing this into `elif` loses results. **Enumerating mutually exclusive state values** and **accumulating multiple concurrent properties** are two different kinds of branching problems.

## 13. Simplifying Expressions: De Morgan and Logical Laws

Boolean equivalences help check and simplify conditions.

**De Morgan's Laws:**

\[
\neg(A\land B)\equiv(\neg A)\lor(\neg B),
\]

\[
\neg(A\lor B)\equiv(\neg A)\land(\neg B).
\]

Example:

~~~python
not_allowed = not (is_authenticated and account_active)
same_meaning = (not is_authenticated) or (not account_active)
assert not_allowed == same_meaning
~~~

### 13.1. Properly Negating an Interval

Condition for a score to lie in the interval:

\[
0\le score\le100.
\]

Negation:

\[
score<0\quad\lor\quad score>100.
\]

~~~python
def invalid_score(score: int) -> bool:
    return score < 0 or score > 100
~~~

**Common mistake:** writing `score < 0 and score > 100`. No ordinary real number is simultaneously less than 0 and greater than 100, so this condition is almost always false and fails to catch out-of-range data.

### 13.2. Distributivity

For Booleans:

\[
A\land(B\lor C)
\equiv(A\land B)\lor(A\land C).
\]

Logically, both expressions are equivalent. In real programs, however, if operands **have side effects, raise exceptions, or read mutable state**, the two forms can call functions different numbers of times or in different orders.

For instance, A on the right-hand side may be evaluated **twice**, whereas on the left-hand side only once. For conditions involving I/O or mutable data, do not transform expressions algebraically by rote.

### 13.3. Logical Equivalence Does Not Replace Type Specification

These transformations assume \(A,B,C\) are **pure Boolean propositions**. In Python, `and`/`or` can return the **operand** itself, not necessarily `bool`. If code relies on the **return value** rather than truthiness alone, transforming an expression must also preserve the language's semantics.

For special floating-point values like NaN, or missing data, ordering laws require extra assumptions; do not treat every machine numeric comparison as a standard total order.

## 14. Conditional Branches and Program Correctness Proofs

An algorithm can be described by:

- **Precondition**: what inputs are allowed.
- **Branches**: what each branch guarantees.
- **Postcondition**: upon completion, what rules the result must satisfy.

Consider the function:

~~~python
def shipping_fee(weight_kg: float) -> int:
    """Currency unit depends on business definition.

    0 < weight <= 1  -> fee 10
    1 < weight <= 5  -> fee 20
    5 < weight <= 20 -> fee 40
    """
    if not (0 < weight_kg <= 20):
        raise ValueError("Invalid weight")
    if weight_kg <= 1:
        return 10
    if weight_kg <= 5:
        return 20
    return 40
~~~

With precondition \(0<w\le20\), the three branches:

1. \(0<w\le1\).
2. \(1<w\le5\).
3. \(5<w\le20\).

are **mutually exclusive** and **cover the entire valid domain**. Since the function returns according to the fee table, the postcondition is satisfied.

### 14.1. Prove Each Branch and Completeness

A structured argument:

1. After the input check, \(w\) lies in \((0,20]\).
2. If \(w\le1\), the first branch returns 10 accurately.
3. If the first branch does not run, it follows that \(w>1\). If additionally \(w\le5\), it returns 20 accurately.
4. If the first two branches do not run, it follows that \(w>5\). From precondition \(w\le20\), the final branch returns 40 accurately.
5. No valid region remains unhandled.

This is a **proof by case analysis**, connecting directly to propositional logic and program correctness.

### 14.2. Handling NaN and Abnormal Data

In Python, `float("nan")` does not satisfy ordinary ordering comparisons, so `not (0 < weight_kg <= 20)` is True and the function rejects NaN. Still, if the specification requires finite numbers only, check explicitly:

~~~python
import math

def valid_weight(weight: float) -> bool:
    return math.isfinite(weight) and 0 < weight <= 20


assert valid_weight(1.0)
assert not valid_weight(float("nan"))
assert not valid_weight(float("inf"))
assert not valid_weight(0.0)
~~~

This illustrates how **clarifying the value domain** makes both code and proofs more precise.

## 15. Security Rules: Avoiding Unintended "Allow" Branches

In sensitive operations, a logic error can turn into an **authorization vulnerability**.

Suppose private progress data may only be viewed when:

- The caller is **authenticated**.
- The caller belongs to **the same organization (tenant)**.
- The caller is **the data owner** or has an **authorized admin role**.

The expression matching that rule:

\[
authenticated
\land same\_tenant
\land (is\_owner\lor is\_authorized\_admin).
\]

~~~python
def can_view_progress(
    authenticated: bool,
    same_tenant: bool,
    is_owner: bool,
    is_authorized_admin: bool,
) -> bool:
    return (
        authenticated
        and same_tenant
        and (is_owner or is_authorized_admin)
    )


assert can_view_progress(True, True, True, False)
assert can_view_progress(True, True, False, True)
assert not can_view_progress(False, True, True, True)
assert not can_view_progress(True, False, True, True)
assert not can_view_progress(True, True, False, False)
~~~

### 15.1. One Wrong Parenthesis Can Bypass Mandatory Checks

~~~python
# WRONG relative to the specification above:
allowed = (
    authenticated
    and same_tenant
    and is_owner
    or is_authorized_admin
)
~~~

Because `and` has higher precedence than `or`, the wrong expression is equivalent to:

~~~text
(authenticated AND same_tenant AND is_owner)
OR is_authorized_admin
~~~

When `is_authorized_admin=True`, the program can allow access even if `authenticated=False` or `same_tenant=False`. This is a **mandatory-check bypass** caused by missing parentheses.

### 15.2. Fail Closed

For access control, a safe principle is **deny by default** (*fail closed*): allow only when all necessary conditions have been proven true from trusted data sources.

~~~python
def authorize(request, record):
    if request.user is None:
        return False
    if not request.user.authenticated:
        return False
    if record is None:
        return False
    if request.user.tenant_id != record.tenant_id:
        return False
    return (
        request.user.id == record.owner_id
        or request.user.can_administer_progress
    )
~~~

This example illustrates **branch structure**, not a complete authentication system. The `authenticated` field and admin roles must be established by **server-side authentication/authorization mechanisms**, never trusting values sent directly by the client.

### 15.3. Authorization Checks Are Not Just Comparing IDs

A client can pass an arbitrary `learner_id` in a URL. Comparing it with a value in the request does not prove **the caller has permission to access it**; you must identify the caller via a trusted mechanism and check permissions against the target resource.

If private data spans multiple services, authorization checks must also tie into **tenant scope, sharing policies, and the authoritative enforcement point**.

## 16. From Multiple Boolean Flags to a State Model

A lesson object might be described using flags:

~~~text
is_draft
is_published
is_archived
~~~

Three Booleans permit \(2^3=8\) combinations. Yet the system may allow **only a single state at any moment**. Combinations where both `is_draft` and `is_published` are True create contradictions.

If the domain truly has three mutually exclusive states, model them with one variable:

~~~python
from enum import Enum


class PublicationState(Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"
~~~

Then only three states are defined, rather than eight flag combinations.

### 16.1. State Machine: Decisions Depend on Current State

Suppose the workflow is:

~~~text
DRAFT ------publish------> PUBLISHED
  ^                            |
  |                            | archive
  |                            v
  +------- (unsupported) ----- ARCHIVED
~~~

Define the valid state transitions:

| Current state | Action | Next state |
| --- | --- | --- |
| `DRAFT` | `publish` | `PUBLISHED` |
| `PUBLISHED` | `archive` | `ARCHIVED` |
| Any other case | Any unlisted action | Reject |

~~~python
def transition(state: PublicationState, action: str):
    if state is PublicationState.DRAFT and action == "publish":
        return PublicationState.PUBLISHED
    if state is PublicationState.PUBLISHED and action == "archive":
        return PublicationState.ARCHIVED
    raise ValueError("State transition not allowed")


assert transition(
    PublicationState.DRAFT, "publish"
) is PublicationState.PUBLISHED
~~~

A **finite state machine** model frames branches in terms of **state and events**, especially useful for orders, learning workflows, transactions, network connections, and multi-step systems.

### 16.2. Independent Flags Still Have Their Place

Do not turn every Boolean into an Enum. For example, **verified** and **notifications enabled** may be two **independent** attributes; a person can have or lack each independently in all combinations.

Merge into a single state only when there are **mutual-exclusion constraints or explicit transition workflows**.

## 17. Conditional Logic and Multi-Valued Data

Not every input has exactly two states.

### 17.1. `None` Differs from `False` and `0`

~~~python
progress = None

if progress is None:
    message = "No progress data yet"
elif progress == 0:
    message = "Started but no lessons completed yet"
else:
    message = "Has progress"
~~~

Replacing this with `if not progress` conflates **no data** and **progress equal to 0**.

When the variable is a non-negative integer, also check for negative numbers or invalid types at the input boundary rather than assuming every non-zero value is valid progress.

### 17.2. SQL Uses Three-Valued Logic

In SQL, comparison expressions involving `NULL` can evaluate to **UNKNOWN**, not simply Python's Boolean `False`.

~~~sql
-- Do not use equality to check for NULL:
SELECT id
FROM lessons
WHERE published_at = NULL;

-- Check NULL using SQL syntax:
SELECT id
FROM lessons
WHERE published_at IS NULL;
~~~

In a `WHERE` clause, rows where the expression evaluates to `UNKNOWN` are not selected as rows satisfying `TRUE`.

When translating a rule from Python to SQL, never assume `None`/`NULL` and `not`/`NOT` share the same truth table in all cases. Check the execution engine's semantics, especially with unique constraints and comparisons involving missing data.

### 17.3. String Comparison and Normalization

For lesson codes, you may need to distinguish:

~~~text
"cs-101"
"CS-101"
"CS-101 "
~~~

If the system treats them as the same code, normalization rules must be clear and consistent from **API** to **database**. If codes are case-sensitive or whitespace is meaningful, ad-hoc normalization can accidentally merge distinct records.

The condition `code == requested_code` is only true under **the string type's equality rules**, and does not automatically mean "two business codes are equivalent."

## 18. Branching in Systems with Concurrently Changing Data

Branching alone does not stop two requests from passing the same check when state can change between check time and update time.

Consider a course with **one seat** left:

~~~text
Request A: read seats=1 -> sees seat available
Request B: read seats=1 -> sees seat available
Request A: enrolls successfully
Request B: enrolls successfully

Result: capacity may be exceeded if the update lacks synchronization.
~~~

The condition:

~~~python
if seats_available:
    enroll_user()
~~~

may be true at check time, yet **gives no guarantee** that the subsequent action executes on **the same consistent state**.

### 18.1. TOCTOU: Time Of Check to Time Of Use

This is a **time-of-check to time-of-use** bug. When shared data mutates, the truth of a condition at time \(t_1\) does not necessarily hold at \(t_2\).

For capacity, a conditional update inside a transaction may be needed:

~~~sql
UPDATE courses
SET remaining_seats = remaining_seats - 1
WHERE course_id = :course_id
  AND remaining_seats > 0;
~~~

The application must verify the updated row count and enforce learner enrollment constraints within an **appropriate transaction/consistency design**. A standalone SQL snippet does not solve all issues such as duplicate enrollments, rollbacks, locking policies, and error responses.

### 18.2. Separating Single-Threaded Logic from System Contracts

`decide_enrollment` in Section 10 is useful for computing a decision **on a data snapshot**. However, the final write must obey the **constraints enforced at the authoritative store**.

Distinguish:

- **Conditional logic:** which decision is right given a set of facts?
- **Correctness under concurrency:** how can multiple processes change those facts?
- **Data integrity:** which invariants must hold after every transaction?

Do not treat adding more `if` statements as a substitute for transactions, locks, or atomic updates.

## 19. Branching and Program Complexity

The number of `if` statements does not by itself tell you an algorithm's time complexity.

~~~python
def choose_result(values, use_sorted_copy):
    if use_sorted_copy:
        return sorted(values)
    return list(values)
~~~

With \(n\) elements:

- The `sorted(values)` branch can take \(O(n\log n)\) in the worst case under standard comparison-based sorting models.
- The `list(values)` branch takes \(O(n)\) to copy a list of size \(n\).
- Evaluating `use_sorted_copy` is minor; **the cost lies in the work inside the branch**.

Thus time analysis must consider:

\[
T_{\text{worst}}(n)
\le T_{\text{condition}}(n)
+\max(T_{\text{branch1}}(n),T_{\text{branch2}}(n))
\]

in a model where exactly one of the two branches executes with appropriate bounds.

### 19.1. Conditions Themselves Can Be Expensive

~~~python
if course_id in all_course_ids:
    ...
~~~

The cost of `in` depends on the data structure:

- For a `list` of length \(n\), worst-case lookup is typically \(O(n)\) assuming constant-cost key comparisons.
- For a `set`/`dict`, lookup typically has expected cost \(O(1)\) under suitable hash-function assumptions.
- For database queries or network calls, cost also includes I/O, latency, and environmental conditions.

A "one-line" conditional branch can still perform substantial work.

### 19.2. Order Conditions by Cost or Priority?

Short-circuiting allows placing **cheap and frequently failing** checks first to reduce expected work. However, this is only safe if:

1. The conditions have the same meaning when reordered.
2. There are no side effects or mandatory ordering requirements.
3. Skipping later checks does not violate security, auditing, compliance, or consistency.
4. Business rules remain clear to readers.

Prioritize **correctness and verifiability first**; only optimize order once you understand and measure the cost.

### 19.3. Control-Flow Complexity Differs from Big-O

**Cyclomatic complexity** is a metric related to the number of linearly independent paths through a control-flow graph. Many decision points and Boolean operators can make testing, reviewing, and proving harder.

However, cyclomatic complexity **is not** time complexity \(O(f(n))\). A function with one branch containing a quadratic loop can still run slowly; a function with many simple branches can still run in constant time with respect to input size.

Measures of **code comprehension difficulty** and **execution cost** answer different questions.

## 20. Testing Branches and Compound Conditions

Testing a single happy path is not enough to know whether rejection conditions work properly.

### 20.1. Boundary Value Analysis

For the grade classification in Section 7, important values are:

~~~text
  -1  -> invalid
   0  -> Fail
  49  -> Fail
  50  -> Pass
  79  -> Pass
  80  -> Excellent
 100  -> Excellent
 101  -> invalid
~~~

Testing **just below, right at, and just above** each threshold is very effective at catching `>` vs. `>=` or `<` vs. `<=` mistakes.

### 20.2. Decision-Table Testing

For `decide_enrollment`, you need at least one case per branch:

| Case | Auth | Locked | Open | Prereq | Seats | Expected |
| --- | --- | --- | --- | --- | --- | --- |
| A | False | False | True | True | True | `UNAUTHENTICATED` |
| B | True | True | True | True | True | `ACCOUNT_LOCKED` |
| C | True | False | False | True | True | `COURSE_CLOSED` |
| D | True | False | True | False | True | `PREREQUISITES_MISSING` |
| E | True | False | True | True | False | `COURSE_FULL` |
| F | True | False | True | True | True | `ALLOWED` |

Also add cases where **multiple conditions fail simultaneously** to verify priority order, such as account locked **and** course closed.

### 20.3. Automated Testing of a Decision Function

~~~python
from dataclasses import replace

base = EnrollmentFacts(
    authenticated=True,
    account_locked=False,
    course_open=True,
    prerequisites_met=True,
    seats_available=True,
)

assert decide_enrollment(base) is EnrollmentDecision.ALLOWED
assert decide_enrollment(
    replace(base, authenticated=False)
) is EnrollmentDecision.UNAUTHENTICATED
assert decide_enrollment(
    replace(base, account_locked=True)
) is EnrollmentDecision.ACCOUNT_LOCKED
assert decide_enrollment(
    replace(base, course_open=False)
) is EnrollmentDecision.COURSE_CLOSED
assert decide_enrollment(
    replace(base, prerequisites_met=False)
) is EnrollmentDecision.PREREQUISITES_MISSING
assert decide_enrollment(
    replace(base, seats_available=False)
) is EnrollmentDecision.COURSE_FULL
~~~

This test suite builds on `EnrollmentFacts`, `EnrollmentDecision`, and `decide_enrollment` defined in Section 10. Each case changes **one condition** to verify that the condition directly affects the result.

### 20.4. Branch Coverage Does Not Mean Conditions Are Fully Tested

With:

~~~python
if is_authenticated and is_admin:
    allow()
else:
    deny()
~~~

Two cases:

~~~text
auth=True, admin=True  -> allow
auth=False, admin=True -> deny
~~~

already exercise both the True and False branches. Yet `auth=True, admin=False` has not been tested, so an error in handling the `is_admin` condition alone could go undetected.

**Branch coverage** tells you whether branches executed, not that every **subcondition** is handled accurately.

### 20.5. MC/DC Conceptually

**Modified Condition/Decision Coverage (MC/DC)** is a testing criterion requiring each atomic condition to be shown to **independently** affect the overall decision in appropriate pairs of test cases.

For \(D=A\land B\), you can use:

| A | B | D | Role |
| --- | --- | --- | --- |
| True | True | True | Acceptance baseline |
| False | True | False | Changing A alone flips D |
| True | False | False | Changing B alone flips D |

Three cases demonstrate the idea of independent effect for these two conditions. For expressions with more operators, repeated conditions, or short-circuiting, designing full MC/DC suites is more complex; follow the applicable testing definition/standard.

### 20.6. Property Testing

Certain rules should always hold:

- If `authenticated=False`, the outcome is **never** `ALLOWED`.
- If `account_locked=True` and the user is authenticated, the outcome is **never** `ALLOWED`.
- If no seats remain, even if all other conditions are true, the outcome cannot be `ALLOWED`.
- Raising a score from 79 to 80 must not downgrade the classification from "Excellent" to "Pass."

Many data combinations can be generated to check these properties automatically. However, **testing does not replace general logical proof**, and a programmer making the same mistake in both implementation and tests can still end up with green tests and a broken product.

## 21. Signs of Hard-to-Maintain Branching Code

| Sign | Why it causes trouble | Improvement direction |
| --- | --- | --- |
| Deeply nested `if` levels | Readers must remember a stack of preconditions in deep branches | Guard clauses, extract check groups. |
| Long conditions mixing `and`/`or` without parentheses | Hard to tell precedence and business meaning | Add parentheses, name predicates. |
| Names like `flag`, `ok`, `x1` | Do not convey the actual condition | Name after business questions. |
| Conditions that both check and write data | Evaluation order becomes a business side effect | Separate decision step from side-effect operations. |
| `elif` after a condition that already covers it | Subsequent branch never runs | Order from specific to general; check reachability. |
| Catch-all `else` that stays silent | Invalid data/state treated as valid | Reject or raise errors explicitly. |
| Using `if not value` where 0/False/empty is valid | Conflates distinct states | Check `is None`, type, or sentinel. |
| Testing only the happy path | Fails to verify rejection branches and priority | Decision tables, boundary tests, and combination tests. |
| Permission check missing a mandatory requirement | Can permit unauthorized access | Fail closed, verify condition grouping, test independently. |
| Multiple flags describing a single state | Contradictory flag combinations appear | Enum or state machine if appropriate. |
| Reordering checks to "optimize" without checking semantics | Short-circuiting may skip side effects or key checks | Separate pure predicates, verify ordering. |
| Checking then updating concurrent data in two separate steps | Race condition / TOCTOU | Transactions or atomic conditional updates. |

### 21.1. A Safe Refactoring Workflow

When encountering a function with hard-to-follow logic:

1. **Write down the existing specification**, including priority order and exceptions.
2. **Build behavioral tests** for expected outcomes, especially error branches.
3. **Construct a decision table** to spot missing gaps or overlapping branches.
4. **Extract and name pure conditions**; preserve necessary evaluation order.
5. **Flatten nesting** using guard clauses where helpful.
6. **Compare old and new outputs** on key combinations.
7. **Review side effects, errors, and resources** before treating the two versions as equivalent.

Do not simply replace:

~~~python
if A:
    if B:
        action()
~~~

with:

~~~python
if A and B:
    action()
~~~

without examining **whether A/B have side effects or raise errors**. For pure Boolean predicates, the two are equivalent; when other observable behavior exists, the transformation requires extra verification.

## 22. Practice Exercises with Guided Solutions

### Exercise 1 — Multiple `if`s vs. `elif`

**Prompt:** Users can simultaneously earn both the "completed 10 lessons" and "passed final exam" badges. Should you use two independent `if` statements or `if/elif`?

**Solution hint:** two independent `if` statements, because **both conditions can be true and both actions need to run**. `elif` skips the second check when the first condition holds.

### Exercise 2 — Priority Order

**Prompt:** What is wrong with this function?

~~~python
def rating(score):
    if score >= 50:
        return "Pass"
    elif score >= 80:
        return "Excellent"
    return "Fail"
~~~

**Solution hint:** the `score >= 80` branch is shadowed by `score >= 50`. Check the **highest threshold first**, then lower thresholds. If scores are only valid in \([0,100]\), handle out-of-range values first.

### Exercise 3 — Parentheses Change Meaning

**Prompt:** Compare:

\[
A\lor(B\land C)
\quad\text{and}\quad
(A\lor B)\land C.
\]

Find a truth assignment that makes the results differ.

**Solution hint:** choose \(A=True\), \(B=False\), \(C=False\). The first expression is true because A is true; the second is false because C is false.

### Exercise 4 — Negating an Interval

**Prompt:** Write the condition that an integer `age` **does not lie in** \([18,65]\).

**Solution hint:** `age < 18 or age > 65`, equivalent to `not (18 <= age <= 65)` under the assumed numeric type. Using `and` between the two inequalities is wrong.

### Exercise 5 — Short-Circuiting Prevents Errors

**Prompt:** Why can `if record is not None and record["active"]:` be safer than putting the dictionary lookup on the left?

**Solution hint:** when `record is None`, the right side is not evaluated. However, if `record` is a dictionary missing the `"active"` key, `KeyError` can still occur. Add missing-key handling rules, such as type checks or `get` if the requirement allows.

### Exercise 6 — Wrong Default with 0

**Prompt:** A parameter `limit=0` means "return zero rows." Why is `limit = user_limit or 50` wrong?

**Solution hint:** 0 has false truthiness and gets replaced by 50. If you only want a default when no value is provided, use `50 if user_limit is None else user_limit` or a sentinel when multiple missing/empty states must be distinguished.

### Exercise 7 — Extracting Guard Clauses

**Prompt:** Refactor:

~~~python
def access(user, resource):
    if user:
        if user.authenticated:
            if resource:
                if resource.published:
                    return True
    return False
~~~

**Solution hint:** check in order `user is None`, `not user.authenticated`, `resource is None`, `not resource.published` and return False, then finally return True. If this were a private resource, the example would still be **missing authorization rules**; refactoring only clarifies code and does not automatically add security.

### Exercise 8 — Decision Table

**Prompt:** Enrollment is allowed when authenticated, account is not locked, and seats are available. List the minimum four cases to test that each condition independently affects permission.

**Solution hint:** (True, False, True) → allow; (False, False, True) → deny; (True, True, True) → deny; (True, False, False) → deny. Test additional combinations where multiple conditions fail if you need to verify **priority rejection reasons**.

### Exercise 9 — Boundary Testing

**Prompt:** Scores range from 0 to 100; 80+ is Excellent, 50+ is Pass. List the boundary values to test.

**Solution hint:** `-1, 0, 49, 50, 79, 80, 100, 101`. If floating-point scores are allowed, add values right near thresholds like `49.9`, `79.9` and check the specified rounding rule.

### Exercise 10 — Three-State Data

**Prompt:** `progress=None` means no data yet; `progress=0` means no lessons completed yet; positive values are completed lesson counts. Write the distinguishing branches.

**Solution hint:** check `progress is None` first, then `progress == 0`, then `progress > 0`. Negative or non-numeric data should be rejected if out of domain. Avoid `if not progress`, which conflates None and 0.

### Exercise 11 — Security and Parentheses

**Prompt:** Rule: "authenticated **and** same tenant **and** (resource owner **or** valid admin)." Is `authenticated and same_tenant and is_owner or is_admin` correct?

**Solution hint:** no. That expression lets `is_admin=True` bypass authentication/tenant checks. You need `authenticated and same_tenant and (is_owner or is_admin)`. Authentication status and roles must come from trusted server-side sources.

### Exercise 12 — Terminal Branch in an Enum

**Prompt:** Lesson states are `DRAFT`, `PUBLISHED`, `ARCHIVED`. Why should there be an error branch when receiving a state outside this set?

**Solution hint:** if it silently falls back to a default label, a new state or corrupted data could be displayed as a valid state. An explicit error branch forces callers to handle it and helps catch missing cases in the design.

### Exercise 13 — Do Not Confuse Single-Threaded Correctness with Concurrent Correctness

**Prompt:** Two users simultaneously see one seat left in a course. Both execute `if seats > 0: enroll()`. Why can this fail?

**Solution hint:** between the check step and the write step, data can change. Enforce constraints and conditional updates **inside an appropriate transaction or atomic mechanism**, and handle duplicate enrollments, rollbacks, and transaction failures.

### Exercise 14 — Logical Transformations and Side Effects

**Prompt:** Why can transforming `A and (B or C)` into `(A and B) or (A and C)` change program behavior when A is a function with side effects?

**Solution hint:** the second form can evaluate A **more than once**, whereas the first typically evaluates A once. The two expressions are equivalent over pure Booleans, not necessarily when conditions read/mutate state, log, or raise errors.

### Exercise 15 — Complexity of a Condition

**Prompt:** Is `if target in values:` always \(O(1)\) just because it is one line?

**Solution hint:** no. If `values` is a `list` of length \(n\), element search has worst-case \(O(n)\) under a constant-time comparison model. For a `set`, expected cost is typically \(O(1)\) under suitable assumptions. Analyze **the operations executed**, not line count.

### Exercise 16 — Branching vs. State Machines

**Prompt:** Why can describing a lesson with three flags `is_draft`, `is_published`, `is_archived` be harder than using one `state`?

**Solution hint:** three flags generate up to 8 combinations, whereas the domain has only three mutually exclusive states. An `Enum` and transition table eliminate contradictory combinations and clarify which actions are allowed in each state.

## 23. Quick Pre-Submission Checklist

~~~text
[ ] I have translated requirements into testable conditions.
[ ] I know whether conditions are independent or mutually exclusive.
[ ] I used if/elif/else consistent with priority order.
[ ] I did not let an earlier condition completely shadow a later branch.
[ ] I placed parentheses when combining AND and OR to clarify meaning.
[ ] I understand short-circuiting and side effects that may be skipped.
[ ] I did not confuse missing values with 0, False, or empty strings.
[ ] I checked invalid inputs and special values.
[ ] I used predicate names with business meaning.
[ ] I reduced deep nesting with guard clauses where helpful.
[ ] I built a decision table for multi-condition rules.
[ ] Every valid state has a handling branch, with explicit error states.
[ ] I tested boundaries and important condition combinations.
[ ] I did not treat branch coverage as sufficient proof of logic.
[ ] Mandatory authentication/authorization checks cannot be bypassed.
[ ] I did not use plain if statements in place of transactions on concurrent data.
[ ] I have tests protecting behavior before and after refactoring.
[ ] I considered the true cost of conditions and branch operations.
~~~

**Conclusion:** Branching is the tool that turns **propositional logic** into **executable control flow**. `and`, `or`, and `not` help combine rules, yet real meaning depends on **specifications, evaluation order, data types, and side effects**. Writing syntactically valid conditions is only the first step; the crucial step is proving **nothing is missed, nothing is wrongly allowed, nothing is wrongly denied**, and every boundary case is handled according to policy.

To avoid hard-to-follow logic, **name conditions, extract pure checks, use guard clauses purposefully, build decision tables, and test every important branch**. When programs run across operating systems, networks, and databases, also account for **missing data, concurrent state, transactions, and access control**. A reliable system requires both **readable conditions** and **proper constraints where data is actually updated**.
