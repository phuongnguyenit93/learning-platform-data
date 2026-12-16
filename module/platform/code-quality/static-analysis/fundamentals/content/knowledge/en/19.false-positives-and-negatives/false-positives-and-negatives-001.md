# True Positives, False Positives, and Undetected Defects

In the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, we learn how to statically analyze Java source code and bytecode, from control-flow graphs (CFGs), data flow, and abstract interpretation to bug detection rules and security risks. An analyzer can generate hundreds of warnings, but **the number of warnings does not equal the number of real bugs**. Some findings identify real issues that need fixing; some exist only in a conservative model; and there are real bugs that do not appear in the report.

This lesson in the **False Positives and Negatives** chapter focuses on three foundational concepts:

- **True positive (TP):** the tool raises a warning about a real issue, within the defined property and contract.
- **False positive (FP):** the tool raises a warning, but the issue that the warning asserts or suggests **does not exist** under the checked semantics and scope.
- **False negative (FN):** a real issue within the evaluation scope that the tool **fails to detect or fails to report**.

For quantitative evaluation, we also need **true negative (TN)**: a case where **no issue exists** and **no warning is raised by the tool**. However, in source code analysis, identifying TNs requires a clear unit of evaluation and ground truth; every line without a warning must not be counted as a TN.

The goal of this lesson is not to judge a tool as "good" merely by having fewer or more warnings. The goal is **evidence-based classification**, explaining why FPs/FNs occur, finding ways to fix real bugs, and improving precision without inadvertently hiding other error paths.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define TP, FP, FN, and TN based on **the truth about the property being checked**, not just whether a report appears.
2. Read a **confusion matrix** and calculate precision, recall, and false positive rate when a reliable evaluation set is available.
3. Distinguish a **potential finding** from a **witnessed defect**, and understand why "cannot reproduce immediately" is insufficient to conclude an FP.
4. Verify Java warnings about null dereference, division by zero, SQL injection, resources, and data flow.
5. Identify causes of FPs due to over-approximation, branch merging, loss of correlation, and overly broad library models.
6. Identify causes of FNs due to missing scan scope, missing call targets, overly narrow models, exploration limits, suppressions, and unsupported rules.
7. Distinguish undetected bugs from out-of-scope bugs, duplicate warnings, low priority, and accepted risks.
8. Design triage workflows, regression tests, and result reporting practices for IDEs, builds, and CI.

## 2. Which "Truth" Are Definitions Based On?

A scanner can only be evaluated as right or wrong when we clearly specify the **property**, **unit of evaluation**, **input scope**, and **program semantics**.

For example, for the property "integer division by zero at the expression `100 / divisor`", a true warning requires a feasible execution path to that expression with `divisor == 0`. If a guard condition ensures that `divisor` is definitely non-zero on all paths reaching the expression, a division-by-zero warning here is false.

However, be careful with implicit conditions:

- If callers have a precondition `divisor != 0` and every caller genuinely complies, the contract scope must be documented explicitly.
- If a caller violates the contract, eliminating error paths based on an unverified precondition can hide real bugs.
- If a rule is about "style quality" rather than a "runtime bug", truth is evaluated against the **style/rule convention**, not whether an exception can be thrown.
- If the application has multiple runtime configurations, a bug may exist only under a specific configuration; not observing it in a test environment is insufficient to refute it.

### 2.1. Unit of Evaluation: Finding, Issue, or Location?

Suppose a bug from `UserRepository` causes three warnings at three call sites. We can count:

1. **Three findings:** each scanner message is one result.
2. **One root issue:** there is one common code fix cause.
3. **Three execution paths:** each caller may reach the sink under its own conditions.

Do not mix these units when computing precision/recall. To measure at the **issue level**, **matching/deduplication** rules are needed so multiple findings map to one root bug. To measure at the **rule-location** level, each rule–location pair can be evaluated individually.

### 2.2. Four States of an Evaluation Case

| Ground Truth of the Case | Scanner Reports an Issue | Scanner Does Not Report |
| --- | --- | --- |
| **Real issue exists** | **TP:** true warning | **FN:** missed defect |
| **No issue exists** | **FP:** false warning | **TN:** correctly silent |

"Real issue exists" must be verified against the defined criteria; it is **not** simply "the reviewer feels the risk is high."

## 3. True Positive: A Warning That Genuinely Points to a Defect

A finding is classified as a TP when it accurately describes a violation within the **evaluation scope**. For runtime bugs, strong evidence typically includes:

- A feasible control-flow path from an entry point to the faulty operation.
- The values/conditions required for the defect can be simultaneously satisfied.
- Types, heap, aliasing, calls, and exceptions are modeled appropriately.
- An input witness or a logical/contract proof establishing the possibility of the defect.
- Where possible, an actual test execution reproducing the exact result at the exact location.

**Not every TP requires a full exploit test.** For a defect proved directly from code, invariants, or contracts, reasoning alone can be strong enough. However, having a witness and regression test typically helps the fixer confirm faster.

### 3.1. Java Example: Division by Zero with a Real Path

~~~java
static int pricePerItem(int totalPrice, int itemCount) {
    return totalPrice / itemCount;
}
~~~

If the contract does not exclude `itemCount == 0`, the call:

~~~java
pricePerItem(100, 0); // ArithmeticException: / by zero
~~~

is a clear witness. A `possible-division-by-zero` rule reporting at the division expression is well-founded. Do not look only at the **parameter name** "itemCount" and assume the count is always positive.

An example fix according to a sample contract:

~~~java
static int pricePerItemChecked(int totalPrice, int itemCount) {
    if (itemCount <= 0) {
        throw new IllegalArgumentException("itemCount must be positive");
    }
    return totalPrice / itemCount;
}
~~~

This revision replaces an uncontrolled failure at the division with explicit precondition handling. **Intentionally throwing `IllegalArgumentException`** on invalid input differs from an unintended division-by-zero error; however, choosing which policy to enforce remains a business decision.

### 3.2. Java Example: Reproducible Null Dereference

~~~java
static int displayNameLength(String displayName) {
    return displayName.length();
}
~~~

If `displayName` is not constrained to be non-null, passing `null` leads to a `NullPointerException`. A nullness finding is a TP for the property "do not dereference null at this location."

An illustrative fix:

~~~java
static int displayNameLengthSafe(String displayName) {
    if (displayName == null) {
        return 0;
    }
    return displayName.length();
}
~~~

Returning 0 is merely an **illustrative convention**. An application might choose `Objects.requireNonNull`, return an `Optional`, or produce another error result depending on the contract.

## 4. False Positive: The Tool Warns, but the Error Path Is Not Real

FPs often arise when an analyzer uses **over-approximation**: it tries to retain all real behaviors while admitting some infeasible possibilities.

Given the set of real behaviors `B(P)` and the modeled set `O(P)`:

~~~text
B(P) ⊆ O(P)
~~~

If an error state exists only in `O(P)` and not in `B(P)`, a warning based on that state can be an FP.

### 4.1. Java Example: Merging Two Variables Loses Correlation

~~~java
static int safeDivision(boolean chooseLeft) {
    int x;
    int y;

    if (chooseLeft) {
        x = 1;
        y = 0;
    } else {
        x = 0;
        y = 1;
    }

    return 100 / (x + y);
}
~~~

Two real paths:

| `chooseLeft` | `x` | `y` | `x + y` |
| --- | ---: | ---: | ---: |
| `true` | 1 | 0 | 1 |
| `false` | 0 | 1 | 1 |

The denominator is always 1. However, an analysis that separately tracks after the join point:

~~~text
x ∈ {0,1}
y ∈ {0,1}
~~~

can form the spurious combination `(x=0, y=0)` and infer:

~~~text
x + y ∈ {0,1,2}
~~~

If a rule reports "denominator may be zero", that is an FP for the program above, caused by **losing the relationship between x and y**, not because the division condition is buggy.

### 4.2. How to Verify the FP in the Example

1. Read both branches of the `if`.
2. Record the set of real pairs: `{(1,0),(0,1)}`.
3. Compute `x + y = 1` on each pair.
4. Prove the path with `x==0 && y==0` is infeasible.
5. Document the reason: a **path-insensitive/non-relational join** created a spurious path.
6. If needed, add tests or fix the model/rule; there is no need to alter valid logic just to "make the dashboard look clean."

**Do not assume every analyzer will falsely report this example.** A path-sensitive analyzer or one with relational domains can recognize that the sum is always 1.

## 5. False Negative: A Real Bug Exists, but Is Not Reported

FNs are harder to notice than FPs because **there is no finding to review**. They are typically discovered through:

- Unit/integration tests reproducing a bug that the scanner did not warn about.
- Production incidents, bug reports, or security reviews revealing an issue.
- Cross-checking against another method that has a reliable witness.
- Manual audits or benchmarks with ground truth.
- Comparing scan scope against actual modules, source sets, and artifacts.

### 5.1. Example: A Module Containing a Bug Is Skipped

Suppose code in the `worker` module contains:

~~~java
final class ReportWorker {
    void findOwner(
            java.sql.Statement statement,
            String untrustedOwner) throws java.sql.SQLException {

        String sql = "SELECT id FROM reports WHERE owner = '" +
                untrustedOwner + "'";

        try (java.sql.ResultSet rows = statement.executeQuery(sql)) {
            while (rows.next()) {
                // Read data.
            }
        }
    }
}
~~~

If `untrustedOwner` actually comes from an untrusted message queue, concatenating it directly into SQL text can be a SQL injection path.

A pipeline that only scans the `api` module and outputs:

~~~text
Analyzed modules: api
Security warnings: 0
Scan status: completed
~~~

**does not prove `worker` is safe**. For a benchmark targeting the **entire application including worker**, the unreported bug in worker is an FN of the **overall detection process**. For a scanner itself that was **only assigned the `api` scope**, it must be stated clearly that **worker is out of scope**, rather than calling this an FN of the algorithm running within scope.

### 5.2. Fix the Bug and Fix the Scope

A fix for the SQL sink:

~~~java
void findOwnerSafely(
        java.sql.Connection connection,
        String untrustedOwner) throws java.sql.SQLException {

    final String sql = "SELECT id FROM reports WHERE owner = ?";

    try (java.sql.PreparedStatement statement =
                 connection.prepareStatement(sql)) {

        statement.setString(1, untrustedOwner);

        try (java.sql.ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                // Read data.
            }
        }
    }
}
~~~

`PreparedStatement` separates values from query syntax. However, fixing the code **does not replace** the task of bringing the `worker` module into scan scope and modeling the queue → worker → repository flow.

### 5.3. An FN Due to a Loop Bound

~~~java
static int readAt(int[] values, int target) {
    int index = 0;
    while (index < target) {
        index++;
    }
    return values[index];
}
~~~

With `values.length = 3` and `target = 9`, execution can go through 9 iterations and then read `values[9]`, throwing `ArrayIndexOutOfBoundsException`.

If a symbolic executor unrolls at most **8 iterations** and lacks invariants/summaries, this bug may go undetected. That is a **coverage limit**, not proof that the program is safe.

If the tool explicitly reports `analysis incomplete: loop bound reached`, you must **keep the status unverified**; it must not be interpreted as "0 bugs."

## 6. True Negative: When Not Warning Is the Right Decision

A **true negative** is a case verified to have **no defect of the kind under consideration**, and the scanner **does not warn** on that case.

For example, for the property "can the denominator be 0 at this division?":

~~~java
static int safelyDivide(int numerator) {
    int denominator = 5;
    return numerator / denominator;
}
~~~

This division statement cannot have a zero denominator given the shown code. If the analyzer does not report `division-by-zero` at that statement, this can be counted as **one TN at this rule-site unit**, assuming we have verified the ground truth.

However, you must **not** count every unflagged line across an entire repository as a TN. Many lines do not contain an operation relevant to the rule; some may fall outside scanner scope.

### 6.1. TN Requires a List of Eligible Cases

To count TNs in a benchmark, the set of units must be defined, such as:

~~~text
Every integer division in the audited codebase,
labeled as:
  may divide by 0 / definitely does not divide by 0
~~~

Then each division is a case with ground truth. An import declaration line is not a division-by-zero case. This matters because counting TNs arbitrarily makes **accuracy** look very high without reflecting bug-finding quality.

## 7. Confusion Matrix and Quality Metrics

When a reliably labeled evaluation set and clear finding-matching rules exist, we have:

| | Ground truth: defect exists | Ground truth: no defect |
| --- | ---: | ---: |
| Scanner **reports defect** | TP | FP |
| Scanner **does not report defect** | FN | TN |

The metrics:

~~~text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
FPR       = FP / (FP + TN)
Specificity = TN / (TN + FP)
Accuracy  = (TP + TN) / (TP + FP + FN + TN)
~~~

- **Precision**: among warnings counted as positive, what fraction are true?
- **Recall** (sensitivity): among real defects in the evaluation set, what fraction are detected?
- **False positive rate (FPR)**: among non-defect cases, what fraction are falsely reported?
- **Specificity**: among non-defect cases, what fraction are correctly identified as negative?
- **Accuracy**: the fraction of correct decisions across all labeled units.

If the denominator is 0, the corresponding metric is **undefined**; do not arbitrarily set it to 100%.

### 7.1. Illustrative Numeric Example

Suppose a test dataset has **100 independently audited rule-sites**, with:

~~~text
TP = 12
FP =  8
FN =  5
TN = 75
Total = 100
~~~

We compute:

| Metric | Calculation | Result |
| --- | --- | ---: |
| Precision | `12 / (12 + 8)` | 60.0% |
| Recall | `12 / (12 + 5)` | approx. 70.6% |
| FPR | `8 / (8 + 75)` | approx. 9.6% |
| Specificity | `75 / (75 + 8)` | approx. 90.4% |
| Accuracy | `(12 + 75) / 100` | 87.0% |

**These numbers are illustrative data only and do not represent the performance of any tool.**

### 7.2. Why Can Reporting Only Accuracy Be Misleading?

In a codebase with very few real bugs, a system that always "stays silent" can achieve high accuracy if there are many TNs, yet **recall is 0** while real bugs remain.

Conversely, a conservative analyzer with high recall that produces many FPs can create a heavy triage burden. Therefore, you must choose **metrics aligned with the goal**: screening for many risks, reducing noise for developers, or proving a safety property.

### 7.3. Challenges in Building Ground Truth

An evaluation set needs to check:

- Is a multi-line bug counted **once or multiple times**?
- Does the scanner report at the sink, source, or an intermediate line?
- Are multiple findings sharing one root cause merged?
- Have cases without findings been **audited** to know whether real bugs exist?
- At which commit, dependencies, configuration, and assumptions was the program evaluated?
- How is a finding in an "inconclusive" state handled when computing metrics?

If you only review **the findings generated by the scanner**, you can estimate precision on the reviewed sample, but **cannot reliably compute recall/FN** without a method to find unreported defects.

## 8. Severity, Confidence, and Correctness Are Distinct Axes

A warning can be **true yet low priority**, or **false yet assigned high severity by a rule**. The following three concepts should not be conflated:

| Attribute | Question |
| --- | --- |
| **Correctness (TP/FP)** | Does the issue described by the finding actually exist within scope? |
| **Severity/impact** | If the issue occurs, how severe can the consequences be? |
| **Confidence** | Given current evidence, how confident is the tool/reviewer in the conclusion? |

For example, a null dereference bug occurring only with rare input can still be a **TP**, though its business impact differs from a remotely exploitable SQL injection bug. A SQL injection warning with a spurious path is still an **FP**, even if its severity label is "critical."

### 8.1. "Not Exploitable" Must Be Stated Precisely

Not having a successful exploit payload does not prove a security rule finding is an FP. The error path might require a role, database data, or a rare state.

Conversely, if there is logical proof that the error condition can never be satisfied, a rule assigning high severity does not make that path real.

### 8.2. "Accepted Risk" and "Won't Fix" Are Not FPs

An organization may decide to **accept a real risk** due to fix cost, compensating controls, or business priorities. That finding can still be a TP. Assigning `accepted`, `won't fix`, or `deferred` is a **handling decision**, not evidence that the rule was wrong.

## 9. Why Does Static Analysis Produce False Positives?

Common causes include:

### 9.1. Loss of Correlation at Branch Joins

As seen in the `x+y` example: each variable can be 0 or 1, but they **cannot simultaneously both be 0**. A path-insensitive or non-relational analyzer can create spurious combinations.

### 9.2. Overly Coarse Abstract Domains

Suppose real values `{-5, 5}` are abstracted as the interval `[-5, 5]`, which contains 0. A division-by-zero rule may warn because it **cannot prove the denominator is non-zero**, even though all actual values are non-zero.

### 9.3. Conservative Library Models

~~~java
interface ExternalDirectory {
    String requireName(long id);
}

static int length(ExternalDirectory directory, long id) {
    return directory.requireName(id).length();
}
~~~

Without an implementation or annotations, an analyzer may use `MAYBE_NULL`. If the actual contract **guarantees non-null** in all valid cases, the NPE warning can be an FP. You must check the **contract by version and preconditions**, rather than assigning `NONNULL` based solely on the name `requireName`.

### 9.4. Call Graph with Possible but Unrealistic Targets

A call through an interface may have multiple implementations on the classpath. Conservative analysis may include an implementation that cannot be received at a specific call site, creating a spurious error path.

### 9.5. Rule Too Simple for the Context

A syntactic pattern rule may match code that looks risky without knowing runtime conditions, framework auto-escaping, or context policies. Read the **rule definition** before calling a finding an FP.

### 9.6. Missing Environment Information

The analyzer might not know that a configuration variable is fixed, or that an external contract guarantees a condition. Treat it as an FP only after having **evidence that the contract is genuinely enforced**.

## 10. Why Are Real Bugs Missed?

Causes of FNs are usually invisible in the warning list:

| Cause | Symptom | Remediation |
| --- | --- | --- |
| **Missing module/source set** | Scanner scans main of one module but not worker/test | Inventory and verify actual scope |
| **Missing classpath** | Unresolved classes, missing implementations | Fix dependency context, check logs |
| **Dynamic dispatch/reflection** | Call graph lacks actual callees | Framework models, entry point configuration |
| **Native/RPC/queue** | Data flow breaks at boundaries outside the JVM | Summaries, source/sink models, integration tests |
| **Overly narrow library model** | Marks return `NONNULL` or `CLEAN` without evidence | Review contracts and external models |
| **Solver/path/loop limits** | Timeouts, truncated paths, bounded depth | Increase budget or use invariants/summaries |
| **Ignored exception edges** | Misses leaks on `throw`/`finally` | Build accurate exception CFG |
| **Incorrectly modeled Java semantics** | Ignores overflow or aliasing/heap | Use bit-vector types and accurate heap models |
| **Disabled rule** | No findings of that type | Check rule profiles and plugins |
| **Suppression/baseline/filter** | Warning hidden despite previously being reported | Compare raw results against dashboard |
| **Generated code or stale artifacts** | Production code not scanned at the right version | Rebuild and verify target artifacts |

**An FN of the overall process** can stem from **rules**, **models**, **scope**, **configuration**, or **result presentation**, not necessarily from a weak data-flow algorithm.

### 10.1. Java Integer Overflow: A Soundness Trap

~~~java
static boolean overflow(int x) {
    return x > 0 && x + 1 < 0;
}
~~~

With `x = Integer.MAX_VALUE`, `x + 1` wraps around to `Integer.MIN_VALUE`, so the condition is `true` under Java `int` semantics. An analyzer using **unbounded mathematical integers** that concludes a sum can never become negative after addition will miss a real path.

Depending on the rule, this modeling mistake can produce **FNs** or **FPs**. Therefore, do not infer that "using a solver" proves every conclusion matches Java semantics.

## 11. Why Does "0 Warnings" Not Prove "0 Bugs"?

For a tool guaranteeing a **sound over-approximation** over a defined property and scope, the absence of error behavior in the over-approximated set can support a **proof of absence of errors** of that kind.

However, a production pipeline typically combines:

- Syntactic pattern style rules.
- Nullness or taint analysis with classpath/summary limits.
- Symbolic execution with time/depth bounds.
- Scanning only selected modules or changed lines.
- Dashboards with suppressions, baselines, or severity filters.

Thus, an appropriate conclusion is usually:

> Within the scope, configuration, and rules that ran to completion, no additional displayed findings were detected.

It should not be turned into:

> The entire application has no remaining bugs or vulnerabilities.

### 11.1. Do Not Confuse "Scan Completed" with "Full Coverage"

A job can complete **according to its configured task** while skipping an important module. To draw strong conclusions, verify both **scope completeness and rule guarantees**.

### 11.2. An Unexplored Path Is Not a Proven-Infeasible Path

In symbolic execution:

~~~text
UNSAT     : path is infeasible under the modeled constraints
SAT       : formula is satisfiable; check whether the execution model matches reality
UNKNOWN   : solver could not decide
TRUNCATED : path was not fully explored due to limits
~~~

`UNKNOWN` and `TRUNCATED` are **not** `UNSAT`. Ignoring them and reporting "checked with no errors" can cause FNs.

## 12. How to Verify a Warning from a Data-Flow Trace

Suppose the warning is:

~~~text
Rule: possible-sql-injection
Source: HttpController.requestParameter
Flow: controller -> service -> repository
Transformation: trim()
Sink: Statement.executeQuery(sql)
Severity: High
Feasibility: potential path
~~~

The review process includes:

1. **Source:** can the HTTP data actually be controlled by a user?
2. **Call chain:** does each caller pass the right argument to the right parameter?
3. **Assignment/return:** is there a reassignment with a constant or another source before the sink?
4. **Transformation:** `trim()` only strips whitespace; it is not a SQL sanitizer.
5. **Guard:** does a branching condition block the path to the sink?
6. **Sink:** is the data concatenated into the SQL statement or passed as a parameter value?
7. **Witness:** can it be reproduced with a harmless test in an isolated environment?
8. **Model:** do libraries, annotations, and classpath cause missing edges or spurious paths in the trace?

### 12.1. True Taint Example

~~~java
static void find(
        java.sql.Statement statement,
        String requestValue) throws java.sql.SQLException {

    String normalized = requestValue.trim();
    String sql = "SELECT id FROM users WHERE name = '" + normalized + "'";
    statement.executeQuery(sql);
}
~~~

When the parameter may be untrusted and non-null, calling `trim()` does not prevent data from altering SQL syntax. A warning about SQL string concatenation is well-founded under that contract.

The fix should use `PreparedStatement` to pass values as data, rather than adding a few `replace()` calls and calling it "sanitized."

### 12.2. Redundant Taint Warning Example if Assignment Order Is Ignored

~~~java
static void fixedQuery(
        java.sql.Statement statement,
        String requestValue) throws java.sql.SQLException {

    String sql = requestValue;
    sql = "SELECT id FROM public_items";
    statement.executeQuery(sql);
}
~~~

At the sink, `sql` is a reassigned constant. If the scanner still reports that data from `requestValue` can reach the sink **in this exact snippet**, that can be an FP due to **flow-insensitive analysis** or a rule that does not track overwrites.

However, to classify it as an FP, you must verify there are no other paths or side effects changing the SQL statement before the call site. **Do not mark the entire SQL injection rule as an FP based on a single case.**

## 13. A Warning Can Have Multiple Handling Options, but Only One Truth Category

During triage, keep two axes independent:

| Axis 1: Truth Conclusion | Axis 2: Action |
| --- | --- |
| Confirmed TP | Fix now / planned fix / accepted risk |
| Confirmed FP | Improve model / suppress with rationale |
| Not yet verified | Investigate / gather evidence |
| Out of scope of the rule | Route to another checker / document coverage |
| Duplicate of an existing finding | Link to canonical issue; do not treat as a logical FP |
| Previously fixed or stale finding | Re-run on current artifact; verify version |

### 13.1. A Duplicate Is Not Necessarily a False Positive

One root bug can lead to multiple valid findings. If verified to share the same root cause, reviewers can **group handling** or mark duplicates to reduce workload, but should not label the secondary warnings as FPs in technical evaluations of individual paths.

### 13.2. Out-of-Scope Issues for a Rule

A scanner with only nullness rules is not responsible for detecting all authorization or business logic bugs. If a benchmark is defined **solely for nullness properties**, an unreported authorization bug is **not an FN of the nullness rule**. If the product goal is detecting authorization bugs, a different checker and evaluation scope are required.

### 13.3. Unable to Verify Is Not Yet an FP

An SDK has no implementation available, and documentation does not clarify whether its return can be null. The analyzer reports `MAYBE_NULL` before `name.length()`. The appropriate status is **needs investigation**, not arbitrarily picking FP or TP.

## 14. Detailed Triage Workflow for Java IDE, Build, and CI

### Step 1 — Record the Result Accurately

Record rule ID, message, severity, source range, module, method, commit, and the relevant data-flow path. Treat a warning as **a hypothesis to evaluate**, unless the tool provides stronger proof.

### Step 2 — Identify Scope and Property

Does the rule state "may be null", "taint source reaches sink", "resource leak", or "style violation"? Did the scan cover `main`, `test`, or both? Were any source sets or dependencies omitted?

### Step 3 — Read the Entire Path

For interprocedural traces, follow **source → assignment → call argument → callee parameter → return/heap → sink**. For resources, follow **acquire → use → close/exit**. Do not inspect only the highlighted line.

### Step 4 — Check Feasibility

Record branch conditions, loops, exceptional exits, aliasing, and path conditions. Ask whether those conditions can hold simultaneously. If a witness exists, verify it fits preconditions and Java semantics.

### Step 5 — Check External Models

If the warning passes through libraries, reflection, proxies, or native code, inspect source/bytecode, annotations, method summaries, and artifact versions. An unverified `CLEAN` or `NONNULL` label from a model can cause FNs.

### Step 6 — Classify with Evidence

- **Confirmed TP:** document the path or conditions making the bug real.
- **Confirmed FP:** document why the warned path is infeasible or the property is not violated.
- **Needs investigation:** document what evidence is missing and who will verify it.
- **Out of scope:** document the rule boundary and supplementary verification plan.

### Step 7 — Fix the Root Cause or the Model

For TPs, fix the code/contract appropriately. For FPs, prefer improving summaries, rules, or principled filters before suppressing. Avoid disabling a rule project-wide because of a single noisy finding.

### Step 8 — Add Regression Tests

Write tests for real error paths and edge cases. For FPs, build analysis test fixtures to confirm the scanner does not re-trigger after the model is improved. For security, tests should run in an isolated environment without unintended side effects.

### Step 9 — Re-run Under the Exact Same Conditions

Use the same modules, source sets, JDK, classpath, rule profile, and commit-matching artifacts. Verify the finding disappears because **the code was fixed or the path was proven safe**, not because the scanner was skipped.

### Step 10 — Record the Decision

Document the reviewer, evidence, resolution, commit, tests, and unresolved limitations. For suppressions, use narrow scope and record a verifiable rationale.

## 15. Triage Workflow Diagram

~~~mermaid
flowchart TD
    A["Finding in IDE/CI"] --> B["Verify exact commit, module, rule"]
    B --> C["Read source, flow, sink, and path conditions"]
    C --> D{"Evidence of real defect?"}
    D -->|Yes| TP["Confirmed TP: fix and test"]
    D -->|Not yet| E{"Proof error path is infeasible?"}
    E -->|Yes| FP["Confirmed FP: fix model/rule or suppress with rationale"]
    E -->|Not yet| U["Needs investigation: gather code, contract, witness"]
    TP --> V["Re-scan with exact scope"]
    FP --> V
    U --> W["Do not treat as resolved"]
    V --> Z["Record and track results"]
~~~

This diagram is a **review workflow**, not an algorithm that every scanner must execute. A warning can be confirmed through formal reasoning, practical tests, or verified contracts; testing an exploit payload is not always required.

## 16. Guidelines for Safe Suppression

Suppression can be reasonable when:

- The warned path is proven infeasible within the defined scope.
- The rule has a known limitation and the finding genuinely does not apply.
- There is an approved policy exception with documented risk.

However, suppression **does not fix bugs** and can hide new findings if scoped too broadly.

### 16.1. Suppression Note Template

~~~text
Finding ID: <stable-id>
Rule: possible-null-dereference
Location: OrderService.fetch(...)
Decision: false positive
Evidence: guard returns on null path before dereference;
          analyzer loses branch refinement at merge
Scope: exactly one method/location
Reviewed by: <reviewer>
Review date: <date>
Revisit trigger: model/rule upgrade or method changed
~~~

This is a **descriptive template**, not the suppression syntax of SpotBugs, SonarJava, Semgrep, CodeQL, or Checkstyle. Each tool has its own suppression mechanisms and precedence rules.

### 16.2. What Not to Do

- Disable an entire security ruleset because of a few hard-to-handle warnings.
- Add `@SuppressWarnings` that neither the compiler nor scanner understands and assume the issue is solved.
- Rewrite safe logic into obscure code just to silence the scanner.
- Mark every warning not immediately reproducible as an FP.
- Use a baseline to hide a real bug without recording the risk.
- Rename a function to `sanitize` or `validate` and treat it as a valid barrier.

## 17. Using Analysis Results to Improve Rules and Models

When multiple FPs or FNs share the same cause, improving a **root model** can be better than patching individual reports.

### 17.1. With Many FPs

Actionable steps:

1. Group findings by rule and root cause.
2. Check for recurring correlation loss from joins, aliasing, or context sensitivity.
3. Check library contracts that can narrow states **without dropping real behaviors**.
4. Add positive/negative analysis tests for the rule or external model.
5. Measure precision changes on a fixed evaluation set.

### 17.2. With Many FNs

Actionable steps:

1. Check which modules/source sets/bytecode were not scanned.
2. Check unresolved classes, native/reflective calls, and framework entry points.
3. Check where source-to-sink propagation breaks across method summaries.
4. Inspect job timeouts, loop/path bounds, scanner failures, and suppressions.
5. Add tests with real bugs to verify rule detection.
6. Measure recall changes on an independent benchmark set.

### 17.3. Precision–Recall Trade-offs

A rule becoming **quieter** is not necessarily better: it might reduce FPs by **skipping many real error paths**, lowering recall.

Conversely, a more conservative rule may catch more real bugs while generating extra warnings. In CI, choices should depend on **goals and handling costs**, not solely on a lower finding count.

## 18. Evaluating Results by Program, Rule, and Version

An engineering team comparing two scanner configurations should hold constant:

- **The same commit** and built artifact set.
- **The same ground-truth case set** and TP/FP/FN/TN determination rules.
- **The same module/source-set scope**.
- **The same dependencies/JDK/toolchain** or explicitly record differences.
- **The same rule categories**; if rules are added/removed, raw counts cannot be compared directly.
- **The same handling of duplicates**, baselines, and severity filters.
- **The same budget** or explicitly note if one configuration runs longer.
- **The same input sources** for security rules, such as controller/queue sources.

### 18.1. Finding-Level vs. Issue-Level Evaluation

If one root vulnerability generates 10 similar warnings, finding-level precision and issue-level precision can differ significantly.

A transparent measurement methodology should report:

~~~text
Unit of evaluation: issue-level / rule-site-level / finding-level
Ground-truth construction: independently audited cases
Matching policy: how findings map to truth cases
TP / FP / FN / TN: counts under that policy
Unknown / excluded cases: listed separately
Scope and config: committed and reproducible
~~~

Do not place **unverified** cases into TP/FP by guessing; they can be left out of the calculation temporarily while reporting the number of inconclusive cases.

### 18.2. Tool Behavior Does Not Reflect All Bug Classes

Static analysis for nullness may achieve high accuracy on a nullness suite while saying nothing about business logic or authorization.

Tools should not be ranked by a **single overall precision number** when they check different property sets, languages, frameworks, and scopes.

## 19. Practical Scenario: Three Findings Appearing Together

Suppose a reviewer receives three findings:

| Finding | Description | Initial Evidence |
| --- | --- | --- |
| A | Division by zero at `100/(x+y)` | Two branches only produce pairs `(1,0)` and `(0,1)` |
| B | Null dereference at `lookup(id).length()` | API may return null when not found |
| C | No SQL injection finding in worker | Pipeline only scans the api module |

Classification:

- **A:** Can be confirmed **FP** if the branches behave as described and no other path reaches the division, because `x+y` is always 1.
- **B:** **TP** if the contract/implementation confirms `lookup` can return null at a valid call site and there is no guard.
- **C:** Not a finding to label TP/FP. This is a **scope gap**; if the worker code truly has SQL injection and the benchmark evaluates the whole application, it is a **pipeline FN**. Worker must be added and re-analyzed.

The key is knowing **when to prove**, **when to acknowledge insufficient information**, and **when the issue lies in scan configuration** rather than source code.

## 20. Self-Check Exercises

### Exercise A — Classifying from Ground Truth

An audited set of rule-sites has 7 real defects. The scanner correctly reports 5 defects, misses 2, and falsely reports 3 safe locations.

**Question:** What are TP, FP, and FN respectively? Can TN be computed?

**Answer:** TP = 5, FP = 3, FN = 2. **TN cannot yet be computed** without knowing how many safe audited rule-sites the scanner did not warn on.

### Exercise B — Computing Precision and Recall

Given TP = 12, FP = 8, FN = 5:

**Question:** What are precision and recall?

**Answer:** Precision = `12/(12+8)=60%`; recall = `12/(12+5)≈70.6%`. TN is not needed to compute these two metrics.

### Exercise C — Identifying an FP from Lost Correlation

~~~java
static int compute(boolean flag) {
    int x = flag ? 2 : 0;
    int y = flag ? 0 : 2;
    return 20 / (x + y);
}
~~~

**Question:** Is a division-by-zero finding based on the combination `x=0, y=0` correct?

**Answer:** No, for this code snippet. Both real paths have `x+y=2`; the combination `(0,0)` is infeasible. This is an example of an FP from a model that merges two variables' values independently.

### Exercise D — Real Bug Absent from the Report

~~~java
static int valueAt(int[] data, int index) {
    return data[index];
}
~~~

A test suite has the case `data = new int[]{1}`, `index = 3`, causing `ArrayIndexOutOfBoundsException`. The scanner only runs style rules and has no array-bounds checking rule.

**Question:** Is this an FP? When measuring which rule's quality would this be called an FN?

**Answer:** Not an FP because there is **no false finding**. If the benchmark/pipeline goal includes detecting out-of-bounds access bugs, this is an **FN of the overall process**. It should not be called an FN of a style rule that has no responsibility for checking array bounds.

### Exercise E — Warning Not Immediately Reproducible

An NPE warning appears on an SDK call, but a developer tests 10 inputs and sees no null.

**Question:** Is an FP proven yet?

**Answer:** Not yet. You must check the contract, edge cases, backend state, overloads, classpath, and paths. Not reproducing across 10 inputs is limited empirical evidence and **does not prove all inputs yield non-null**.

### Exercise F — TP with Accepted Risk

A real resource leak is confirmed, but the project team decides to defer fixing it due to low impact.

**Question:** Should the finding be changed to FP?

**Answer:** No. In terms of truth, it remains a **TP**. The handling status can be `accepted risk` or `deferred`, with a rationale, owner, and review deadline.

### Exercise G — Solver Timeout

A symbolic executor finds no bugs across 10,000 states, but 4 paths hit `UNKNOWN` and one loop is `TRUNCATED`.

**Question:** Can you conclude all paths are safe?

**Answer:** No. Unanalyzed parts are not proven-infeasible paths. Report the result as **partial/incomplete**, state the budget, and consider invariants or increasing coverage.

### Exercise H — Suppression and FN

A SQL injection rule can find the path from request to sink, but `@SuppressWarnings`/a baseline prevents the warning from appearing in the dashboard.

**Question:** Can you say the scanner failed to detect the bug?

**Answer:** You must distinguish **the engine generating the finding** from **the pipeline/UI hiding the finding**. For the report shown to developers, the bug can become an **operational FN** of the process; for raw engine metrics, the finding can still be a TP. The evaluation unit and layer must be defined.

### Exercise I — Choosing the Right Metric

A system that "never warns" achieves 99% accuracy on a dataset with very few defects, yet misses all real bugs.

**Question:** Why is it still unsuitable for bug finding?

**Answer:** Because recall is 0 despite high accuracy due to many TNs. In bug-finding tasks, recall/precision and triage cost matter; accuracy alone can mislead on imbalanced data.

### Exercise J — Writing a Triage Decision

A finding shows data flow from HTTP `name` through `trim()` to concatenated SQL in `Statement.executeQuery`. There is no guard blocking the data flow, though you have not yet verified the framework model marking the source.

**Task:** Write three sections: `evidence`, `unknowns`, and `next action`.

**Suggested answer:**

~~~text
Evidence:
  source-to-sink path includes trim() and raw SQL concatenation;
  trim() is not a SQL sanitizer.

Unknowns:
  whether HTTP source model and selected call target match runtime;
  whether endpoint is reachable for untrusted callers.

Next action:
  validate framework model and call chain;
  replace dynamic SQL value with PreparedStatement parameter;
  add regression test and rerun same rule/scope.
~~~

Do not assert that an exploit has occurred when you only have a **modeled risk path**.

## 21. Quick Review Checklist

1. **Rule and evaluation unit:** are we verifying a runtime bug, security path, or style violation?
2. **Is the finding real or merely possible?** What witness/contract/invariant supports it?
3. **Is the path complete?** Have source, data via param/return/field, call graph, and sink been checked?
4. **Are conditions feasible?** Are there guards, early returns, exceptions, or lost correlations?
5. **Are Java semantics accurate?** Are overflow, nullness, aliasing, heap, and multithreading modeled appropriately?
6. **Is the library model reliable?** Do version, classpath, annotations, and applicability conditions match?
7. **Is the scan scope sufficient?** Are any modules, source sets, compiled classes, generated code, or entry points missing?
8. **Does reporting config hide findings?** Disabled rules, suppressions, baselines, severity filters, timeouts?
9. **Is the triage verdict accurate?** TP, FP, needs investigation, out-of-scope, duplicate, or accepted risk?
10. **After handling, were tests added and scans re-run?** Not just lowering dashboard counts, while preserving real-bug detection.

## 22. Key Takeaways

- **TP:** a finding accurately describing a real defect/violation within the defined scope; supported by feasible condition proof or a witness.
- **FP:** the tool warns of a risk where no corresponding violation exists; often caused by over-approximation, lost correlation, or overly broad models.
- **FN:** a real defect exists but is not detected or displayed within the evaluation scope; may stem from rules, models, missing code, timeouts, or suppressions.
- **TN:** correctly staying silent on a case verified to be defect-free; unflagged lines must not all be counted as TNs.
- **Precision = TP/(TP+FP); recall = TP/(TP+FN).** Compute only with ground truth and clear units/matching; fewer warnings do not imply higher quality.
- **Severity, confidence, duplicate, accepted risk, and unverified status differ from TP/FP/FN.** A real bug with accepted risk is still a TP.
- **0 warnings does not prove 0 bugs** when scope, rules, or models have limitations. Only a sound and complete analysis for a specified property supports corresponding guarantees.
- In **IDEs, builds, and CI**, verify the exact source/bytecode, classpath, rule profile, scope, raw results, and job status; document triage decisions with evidence and regression tests.
