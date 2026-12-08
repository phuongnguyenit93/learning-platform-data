# Reproducing Bugs, Narrowing Scenarios, and Creating Minimal Reproducible Examples

In software development, a report like "user filtering sometimes gives wrong results" only describes a **symptom**. To find the cause and apply a grounded fix, we need to turn the symptom into a repeatable scenario, identify which part actually triggers the discrepancy, and create the smallest example that explains and verifies the issue.

This lesson belongs to the **Testing and Debugging** topic of **COMPUTER_SCIENCE_FUNDAMENTALS**. The techniques below apply computational thinking, logical conditions, control flow, program state, testing, and systematic search. They apply to small functions, web applications, databases, network services, and distributed systems.

## 1. Distinguishing three goals

| Task | Question to answer | Required artifact |
| --- | --- | --- |
| **Reproduce** | What steps reproduce the exact same discrepancy? | Steps, inputs, environment, expected result, and actual result |
| **Isolate / narrow down** | Which component, data, or condition is needed for the bug to appear? | Smaller suspect scope, verified hypotheses |
| **Create a minimal reproducible example (MRE)** | What can be removed while keeping the exact bug? | Concise, reasonably self-contained code, data, and run command |

The three goals are related yet distinct. A bug may be reproducible in a large app without knowing where the fault lies. An MRE shows the issue vividly without automatically proving the *root cause*. Conversely, guessing a suspicious line is not enough without demonstrating the failure and proving the fix corrects the wrong behavior.

Also distinguish three concepts:

- **Symptom:** what is observed, e.g., an API returning HTTP 500 or a filtered list containing an invalid item.
- **Trigger condition:** the input, state, or timing causing the symptom to appear, e.g., string `"false"` used as a Boolean flag.
- **Root cause:** the mechanism violating requirements, e.g., the program relying on string truthiness instead of parsing inputs per contract.

A bug also requires a **test oracle** (criterion for right/wrong): specification, invariant, approved example, or reference result. Without knowing expected behavior, you might mistake a valid feature for a bug.

## 2. Capturing enough information to reproduce

Before editing code, write a "reproduction recipe" another person can follow. A useful record includes:

| Field | Specific question |
| --- | --- |
| Expected result | Per requirements, what should the program return or preserve? |
| Actual result | What is the wrong output, error code, exception message, or abnormal state? |
| Starting state | What are initial data, login state, database state, and configuration? |
| Steps | In what order, using which command, API route, or actions? |
| Environment | Code version, runtime, libraries, OS, timezone, relevant feature flags? |
| Frequency | Happens on every run or only intermittently? How many times observed? |
| Evidence | Failing assertion, timestamped logs, stack trace, request ID, or relevant screenshot? |

Example of a verifiable report:

> When the `active` field in input data is the string `"false"`, the function listing active user names still includes that user. Expected: excluded. Actual: included. Running the same code with this input fails on every attempt tested.

A report saying only "filter is broken, please fix" lacks both inputs and pass/fail criteria. The recipient must guess repeatedly, prolonging debugging and risking wrong directions.

### 2.1. Defining initial state

The same action can produce different outcomes due to hidden state: caches, cookies, global variables, leftover data from prior test cases, uncommitted transactions, event queues, or service startup order.

Describe how to reset the system to a known state—e.g., fixed test datasets, restarting processes, temporary databases, or isolated sessions. Only clean **test environments you are authorized to modify**; never delete real production data just to reproduce a bug.

### 2.2. Pinning variables that can affect behavior

For environment-dependent bugs, record factors capable of altering behavior:

- Exact source commit, compiler/runtime version, and locked dependencies.
- OS, CPU architecture, configuration, feature flags, and relevant environment variables.
- Date/time, timezone, locale, number formatting, and fake clock if used.
- Dataset, processing order, random seed (if randomness is used), system load, and thread count.
- Network and external services: latency, timeouts, response payloads, and permissions.

There is no need to dump every environment variable. Keep only information aiding reproduction and hypothesis testing; redact tokens, passwords, personal information, and sensitive data from shared logs or examples.

## 3. Controlled reproduction workflow

1. **Define the discrepancy:** state explicitly "for input X, expected Y but got Z." Express as an assertion when possible.
2. **Set up initial state:** prepare recorded data, code version, and configuration.
3. **Run exact steps:** execute a defined sequence, saving outputs, stack traces, and timestamps.
4. **Repeat:** determine if the bug reproduces deterministically; if intermittent, record failures out of total runs.
5. **Make one deliberate change:** vary a single factor to test a hypothesis, then rerun the exact same check.

Test outcomes can be viewed as an observation function:

\[
F(\text{code},\ \text{input},\ \text{state},\ \text{environment})
\longrightarrow \text{output or error}
\]

To determine which factor matters, hold other factors as constant as possible. Changing data, library versions, and config flags simultaneously makes it impossible to tell which change eliminated the bug.

### 3.1. Deterministic vs. intermittent bugs

A **deterministic bug** occurs every time under defined conditions. This is ideal for regression testing and input shrinking. An **intermittent/flaky bug** appears only on some runs—e.g., due to thread contention, scheduling, timing, external data mutations, or state leaking across tests.

| Manifestation | First area to inspect |
| --- | --- |
| Fails only when running the full test suite | Test-order dependencies, shared state, caches, unreleased resources |
| Fails only on CI or a specific machine | Version diffs, OS, env vars, permissions, load, resource limits |
| Occasionally times out | Network latency, slow queries, locks, retries, overly short timeouts |
| Fails only under concurrency | Race conditions, shared data, event ordering, concurrent transactions |
| Fails only near midnight or month-end | Timezones, time-lookup timing, calendar rules, interval boundaries |

For intermittent bugs, record e.g. "7 failures in 30 runs" along with conditions and evidence; never describe it as "always fails." A fixed random seed controls programmatic randomness, yet **does not guarantee** eliminating differences from concurrency, networking, or OS scheduling. Use fake clocks, mocked external services, controlled event ordering, and request/trace ID logging to make hard-to-reproduce bugs repeatable.

## 4. Narrowing the scenario with small experiments

Once a reproducer exists, the next goal is reducing how many factors must be reasoned about. A systematic approach:

| Dimension to narrow | Typical experiment | Helpful signal |
| --- | --- | --- |
| **Data** | Remove records, columns, fields, or characters | Which data is still needed to trigger the bug? |
| **Action steps** | Skip earlier steps or shorten a 10-step sequence to 5 | Which steps are actually required? |
| **Components** | Replace network/DB with fixed data; call a function directly | Which layer contains the bug? |
| **Configuration** | Toggle individual feature flags, locales, or permissions | Which condition turns the bug on/off? |
| **Time** | Pin clock, control execution schedule, disable retries | Does the bug depend on timing? |
| **Version** | Compare good and bad builds; find regression commit | Which change altered behavior? |

### 4.1. Halving the suspect scope

With a large set of steps or records and a stable check, test keeping one half to see if the bug persists. Keep the failing part and continue splitting. Example:

```text
16 failing records
  ├─ Keep first 8 records → no failure
  └─ Keep last 8 records → still fails
       └─ Keep 4 records → still fails
            └─ Keep 2 records → still fails
                 └─ Keep 1 record → still fails
```

This resembles **binary search**, with one vital difference: not every bug lives inside a single half. If a failure requires *interaction between two records in opposite halves*, neither half alone reproduces it. In that case, test complements or apply **delta debugging** to remove subsets while preserving the failure condition.

An expression close to the `ddmin` algorithm:

```text
Input: component set C producing the target failure
Repeat until no further reduction is possible:
    Partition C into reasonably sized subsets
    Test a subset; if failure persists, set C = that subset
    Otherwise, try removing each subset from C
    If any removal preserves failure, keep the complement
    If not reduced, split into smaller subsets
Output: C cannot be shrunk further under tested removals
```

"Minimal" here usually means **locally minimal** relative to tried removals, not a proof of uniqueness or absolute minimum size. When test runs are expensive, prioritize removals eliminating the largest chunks and cache tried cases.

### 4.2. Preserving the "failure signature" while shrinking

After each reduction, verify that the **same phenomenon** remains. If the original bug returned a wrong list and the shrunk version throws `KeyError` simply because you deleted the `name` field, that is a different error—not progress isolating the original bug.

A *failure signature* can include the failed assertion condition, exception type, key message, stack trace location, or violated invariant. Volatile details (line numbers, timestamps) need not match identically; what matters is preserving the same specification violation.

## 5. Running example: from a larger dataset to an MRE

Suppose an application reads accounts from two sources: internal data uses Boolean `active`, whereas an external import file can hold `"true"` or `"false"` as strings. Business requirements demand **returning only names of genuinely active accounts**.

### 5.1. Initial scenario

The Python program below contains a logic bug:

```python
def get_active_names(users):
    return [user["name"] for user in users if user["active"]]


users = [
    {"name": "An", "active": True, "source": "internal"},
    {"name": "Binh", "active": False, "source": "internal"},
    {"name": "Chi", "active": "false", "source": "import"},
    {"name": "Dung", "active": True, "source": "internal"},
]

expected = ["An", "Dung"]
actual = get_active_names(users)
print(actual)  # ['An', 'Chi', 'Dung']
assert actual == expected
```

**Observation:** the assertion fails because `"Chi"` appears in the result. This is self-verifiable without UI, database, or network services. Do not jump to conclusions yet; first confirm input, output, and discrepancy.

### 5.2. Verified narrowing

Strip away details unnecessary for the bug:

1. Remove `An` and `Dung`: bug persists because `Chi` is still included despite being inactive.
2. Remove `Binh`: bug persists.
3. Remove `source` field: does not affect the function under test.
4. Keep just one record with `active = "false"` and one output assertion.

Resulting minimal reproducible example:

```python
def get_active_names(users):
    return [user["name"] for user in users if user["active"]]


assert get_active_names([{"name": "Chi", "active": "false"}]) == []
```

Save this as `reproduce.py` and run in Python 3. `python reproduce.py` fails with `AssertionError`. The example needs only the relevant function, one input, and one expected-outcome check. It is short enough to read, edit, and share without extra libraries.

**Note:** if you also delete `name`, the program hits `KeyError` instead of returning the wrong list. That version no longer reproduces the bug under investigation.

### 5.3. From MRE to root cause

In Python, any **non-empty** string is truthy (`True`), including `"false"`:

```python
assert bool("false") is True
assert bool("") is False
assert bool(False) is False
```

The condition `if user["active"]` checks input *truthiness*, rather than interpreting the text `"false"` as inactive. The bug sits at the **data-representation boundary**: two sources represent the same concept differently, and the program fails to normalize before processing.

Do not slap on a quick patch like `user["active"] != "false"`: that still lets invalid values slip through, such as `"FALSE"`, `" false "`, or unclear numbers. Define an input contract and perform controlled conversion.

### 5.4. Fixing by data contract and regression testing

Suppose the contract permits real Booleans or strings `"true"`/`"false"`, case-insensitive with surrounding whitespace allowed:

```python
def parse_active(value):
    if isinstance(value, bool):
        return value

    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized == "true":
            return True
        if normalized == "false":
            return False

    raise ValueError("active must be a boolean or true/false text")


def get_active_names(users):
    return [
        user["name"]
        for user in users
        if parse_active(user["active"])
    ]


assert get_active_names([{"name": "Chi", "active": "false"}]) == []
assert get_active_names([{"name": "An", "active": True}]) == ["An"]
assert get_active_names([{"name": "Binh", "active": " FALSE "}]) == []

try:
    get_active_names([{"name": "X", "active": "unknown"}])
except ValueError:
    pass  # Invalid value rejected per contract.
else:
    raise AssertionError("Invalid active value must be rejected")
```

Here the MRE becomes a **regression test**: it fails on the old implementation and passes after the fix. Additional cases confirm Boolean, normalized string, and malformed inputs. In a real app, also add a test at the data-ingestion boundary to catch type shifts from external sources.

Crucially, an MRE pinpoints the deviation in one function; integration tests remain necessary to verify the real data pipeline produces that input and the fix works end to end.

## 6. Creating good MREs for other bug categories

An MRE is not always a single function. It is the **smallest setup sufficient for a reader to reproduce the exact behavior**, with dependencies and run steps clearly declared.

### 6.1. API or network bugs

Keep one request with method, relative URL, required headers, redacted payload, and faulty response. If the bug lives in JSON parsing, extract the payload and call that function directly. If the bug occurs only on slow networks, specify timeouts, request order, and latency simulation; removing the network entirely could hide the bug.

### 6.2. Database bugs

Keep minimal schema, a few sample rows, SQL statements or transaction operations, and expected outcomes. Lock contention, isolation levels, or update ordering bugs often require two concurrent transactions; do not collapse into a single query if doing so makes the phenomenon disappear.

### 6.3. UI bugs

Keep the component, props, state, and triggering actions. Strip extra CSS, APIs, and parent components where possible, while keeping event order and component lifecycle if they trigger the bug. "Only fails after clicking Save twice" is vital information about state and event ordering.

### 6.4. Concurrency bugs

Provide two tasks, the shared resource, the failing operation order, and the violated invariant. Adding logs or breakpoints can accidentally alter scheduling and make race conditions vanish (*Heisenbug*). Use test synchronization tools, controlled schedules, or event traces rather than concluding the bug is gone.

## 7. When a bug cannot be reproduced immediately

Failing to reproduce **does not mean** the initial report is wrong. Proceed systematically:

1. Compare code versions, data, configuration, and initial state between where the bug occurred and where you retried.
2. Gather evidence from the exact failing run: stack traces, request IDs, query logs, messages, and relevant timestamps.
3. Test hypotheses about rare inputs, boundaries, call ordering, concurrency, and timing.
4. Add bounded observability (structured logs, metrics, traces); avoid logging sensitive data or adding excessive logging that materially degrades performance.
5. For intermittent bugs, repeat in an isolated environment and record frequency; find a controllable trigger.

For example, a bug failing only when running the full test suite—yet passing when run alone—points to **shared state or execution order**. Change test order and drop earlier tests incrementally to locate the state polluter.

When no reliable reproducer exists yet, clearly report uncertainty and tested conditions. Never label a bug "fixed" just because a few reruns did not show it again.

## 8. Supporting techniques

### 8.1. Binary search over change history

If an older version **passes** a test and a newer version **fails**, inspect intermediate commits to narrow the change window. `git bisect` is the classic tool. Key requirements: the test must be reliable, and consistent build/env conditions must apply across commits; if a commit fails to compile, mark it skipped.

This method finds the *first change breaking the test within the inspected range*; it does not automatically prove which line caused it. After locating the commit, read the diff, verify the mechanism, and add a regression test.

### 8.2. Testing hypotheses with contrastive comparisons

In the example above, compare three inputs differing only in the **type or value** of `active`:

| Input | Expected result | Old code behavior |
| --- | --- | --- |
| `False` | Exclude account | Exclude account |
| `"false"` | Exclude account | Keep account — bug |
| `True` | Keep account | Keep account |

This contrast focuses attention directly on Boolean representation rather than user names, record order, or `source`.

### 8.3. Boundary and invariant testing

Many bugs surface at boundaries: empty lists, single elements, zero, maximum values, Unicode characters, timezone transitions, or duplicate requests. When narrowing, never remove a boundary element if it is the actual trigger.

An **invariant** is something that must hold in every valid state. E.g., "every element in the returned list must have normalized `active` equal to `True`." Invariants support clear assertions even when full outputs are not known beforehand.

## 9. Criteria for evaluating a minimal reproducible example

Before sharing an MRE with teammates or attaching it to a bug report, verify:

- **Reproducible:** others can follow instructions and observe the same discrepancy.
- **Includes comparison:** expected and actual are stated explicitly, ideally via assertions.
- **Deliberately minimal:** keeps only code, data, config, and steps needed for the same bug.
- **Self-contained:** includes environment and dependency instructions; avoids secret credentials or undocumented services.
- **Preserves the exact bug:** trimming did not turn the issue into a different error.
- **Safe to share:** uses synthetic or anonymized data, with no access keys or customer records.
- **Verifies fixes:** convertible into a regression test or before/after measurement.

Meeting every criterion strictly is not always possible. For hardware-, network-, or race-dependent bugs, an MRE may require specialized environments and multiple steps; the key is stating mandatory conditions and showing each remaining part's role.

### Common mistakes

| Mistake | Consequence | Correction |
| --- | --- | --- |
| Fixing right away without saving failing case | Lost evidence, hard to verify fix | Save failing input and test first |
| Changing multiple variables at once | Unknown which factor changed outcome | Run single-variable experiments |
| Shrinking until a different exception fires | Investigating the wrong bug | Keep checking the exact failure signature |
| Running only once for flaky bugs | Misjudging stability | Record failures out of total runs |
| Using real data in public examples | Information leak | Use synthetic data preserving bug traits |
| Checking only the MRE after fixing | Risks missing bugs on integrated paths | Keep both unit and real-flow tests |

## 10. Ready-to-use bug report template

```text
Title: [component] + [observed wrong behavior]

Requirement / invariant:
  ...
Expected result:
  ...
Actual result:
  ...
Environment:
  Commit / runtime version / relevant config / initial data
Steps to reproduce:
  1. ...
  2. ...
  3. ...
Frequency:
  ... failures / ... runs under identical conditions
Minimal example:
  Source code or path to test + run command
Evidence:
  Assertion, sanitized logs, stack trace
Ruled out:
  Factors changed without affecting the bug
Hypotheses / suspect scope:
  ... (distinguish from proven conclusions)
Regression test after fix:
  ...
```

## 11. Self-practice

**Exercise 1.** A test fails only when run after three other tests. Outline a narrowing plan. Hint: keep the failing test intact, vary the subset and order of preceding tests, inspect shared globals, temp files, and database records; after each change, confirm the exact same assertion fails.

**Exercise 2.** A money-adding API returns `0.30000000000000004` when adding `0.1` and `0.2`, while a test expects exact equality to `0.3`. Identify what must be clarified before editing code. Hint: clarify the contract for numeric types, precision, and comparison rules; binary floats have representation error, so the issue may lie in assertion design or type choice rather than addition itself.

**Exercise 3.** A concurrent service sometimes increments a counter fewer times than events received. The hypothesis is non-atomic updates. Propose an MRE with two tasks updating one counter, a way to control read/write timing to reproduce it, and an assertion checking the final total. Explain why random `sleep` calls fail to prove the cause.

In practice, **reproducing** turns vague descriptions into concrete checks, **narrowing** eliminates irrelevant factors, and a **minimal example** clarifies the failure mechanism for others to verify. Preserving the exact failure condition throughout and turning it into a regression test makes debugging an evidence-driven hypothesis workflow rather than guesswork.
