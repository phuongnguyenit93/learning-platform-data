# Handling Conditional Branches, Constant Values, and Infeasible Paths

When evaluating a SAST alert, the critical question is not only **"does untrusted data reach a dangerous function?"**, but also **"is there a valid execution path allowing that data to reach the dangerous function?"**. An analyzer that stitches data flow segments together without considering branch conditions can report bugs on paths **that can never occur**. Conversely, if a tool wrongly discards a branch that depends on runtime configuration, real flaws can be missed.

This lesson belongs to the **SAST Rules** chapter of the **DEVSECOPS_SAST_DAST** module. Its goal is to explain how conditions, **constant** values, and **infeasible paths** affect Semgrep rules, CodeQL queries, and triage decisions; how to write test examples that curb false alerts; and how to compare static evidence with controlled dynamic checks via ZAP/API tests in CI/CD.

## 1. Start from Execution Paths, Not Just Lines of Code

In static analysis, commonly related concepts include:

| Concept | Meaning | Verification Question |
|---|---|---|
| **AST – Abstract Syntax Tree** | Syntactic representation such as `if`, assignments, function calls | Are noteworthy statement patterns present in code? |
| **CFG – Control-Flow Graph** | Possible execution order across conditions, exceptions, loops | Which branches does execution traverse from source to sink? |
| **Dataflow** | Tracks how values are assigned, passed, transformed, and used | Which inputs does the sink value depend on? |
| **Taint analysis** | Marks untrusted inputs and tracks them to sensitive operations | Does an improperly handled source reach a sink? |
| **Constant propagation** | Infers constant values of variables/expressions within a scope | Which conditions are always true or always false? |
| **Path sensitivity** | Checks whether conditions needed along the same execution path can hold together | Do merged branches in a flow contradict one another? |
| **Reachability** | Determines whether code is reachable from entry points under given assumptions | Can the flagged path actually be triggered? |

SAST tools vary in analysis depth: pattern-based rules can locate risky calls **without understanding branches**; dataflow engines connect variables across functions; some queries also model control flow, constants, and path constraints. **Never assume Semgrep or CodeQL always proves path feasibility**: support depends on language, engine, rule/query, library models, and tool version.

### 1.1. CFG of a Simple Branch

```python
def choose_mode(allow_debug: bool) -> str:
    if allow_debug:
        return "debug"
    return "release"
```

```mermaid
flowchart TD
    A["Start"] --> B{"allow_debug?"}
    B -->|"True"| C["return debug"]
    B -->|"False"| D["return release"]
    C --> E["End"]
    D --> E
```

There are two paths, each bound to a **path condition**:

- Path 1: `allow_debug = True`.
- Path 2: `allow_debug = False`.

Both paths are valid when `allow_debug` is a runtime-determined boolean input. If `allow_debug` is known to be constant `False` in the inspected build, only one path remains feasible **under that assumption**.

### 1.2. What Is an Infeasible Path?

A path from entry to exit in a CFG is **infeasible** if **no valid set of inputs and states** satisfies all conditions along that path under the stated assumptions. Example with an unmodified integer `x`:

```python
def inspect(x: int) -> None:
    if x < 0:
        if x > 10:
            print("Unreachable for integer x")
```

The path condition is:

```text
x < 0  AND  x > 10
⇒ no integer x satisfies both simultaneously
⇒ path to print is infeasible
```

This differs from a **rarely executed path**. For example, `if is_admin and maintenance_mode` may occur rarely in production yet remains **feasible** when an administrator acts during maintenance.

## 2. Constant Values and Constant Propagation

**Constant propagation** infers known values at program points when reaching assignments are statically determinable. This reasoning can prune infeasible branches and avoid spurious taint propagation.

### 2.1. Literal Constants

```python
def query_user(conn, request):
    DEBUG = False
    if DEBUG:
        sql = "SELECT * FROM users WHERE id = " + request.args["id"]
        conn.execute(sql)
    return conn.execute("SELECT id FROM users WHERE id = ?", (42,))
```

In this exact snippet, the `if DEBUG` branch is always false because `DEBUG` is assigned literal `False` and never changed. A simple pattern rule seeing `conn.execute(sql)` with input concatenation may still alert. An analyzer understanding constants has grounds to exclude that path from the execution set **of this analyzed code version**.

Even so, never **close a security alert just because a variable is named DEBUG**. If the real value comes from an environment variable, command-line argument, feature flag, or configuration service, it can differ across environments.

### 2.2. Constants Inferred Across Expressions

```python
def get_label():
    limit = 2 * 5
    threshold = limit - 1
    if threshold > 20:
        return "unreachable-for-these-constants"
    return "normal"
```

When operations have clear, side-effect-free semantics, an analyzer can deduce `limit = 10` and `threshold = 9`, making `threshold > 20` always false. However, overflow semantics, mixed numeric types, overloaded operators, or runtime inputs can change the conclusion. Keep **language and type assumptions explicit** in reports.

### 2.3. Constant Folding vs. Constant Propagation

- **Constant folding:** simplifies constant expressions in place, e.g., `2 * 5` into `10`.
- **Constant propagation:** carries known values across assignments and uses, e.g., knowing `limit = 10` and substituting `limit` in subsequent conditions.
- **Dead code elimination:** removes unreachable code; typically a compiler optimization, not to be equated with scanners understanding every infeasible path.

SAST analyses can use constant information without modifying source code or running compiler optimizations.

### 2.4. Values That "Look Constant" Yet Depend on Runtime

```python
import os

MODE = os.getenv("APP_MODE", "safe")

def process(conn, request):
    if MODE == "legacy":
        sql = "SELECT * FROM users WHERE id = " + request.args["id"]
        return conn.execute(sql)
    return conn.execute(
        "SELECT * FROM users WHERE id = ?",
        (request.args["id"],)
    )
```

`MODE` may always equal `"safe"` in **a specific staging environment**, while code supports `"legacy"` elsewhere. Suppressing alerts based on the `"safe"` default risks **false negatives**. Record the exact finding: "legacy branch was not enabled in the tested configuration," rather than "code has no SQL injection risk."

**Code that does not run on staging today** can still run under another deployment profile, environment variable override, or feature flag.

## 3. Interaction Between Branch Conditions and Taint Flows

For injection alerts, the typical model is:

```text
source (untrusted input)
   ↓
assignments / argument passing
   ↓
checks, branches, processing functions
   ↓
sink (sensitive operation)
```

The core question: is there **a single valid execution path** that both reads data from the source and delivers it to the sink without proper protection?

### 3.1. Spurious Taint Paths from Contradictory Branches

```python
import subprocess

def run_action(request, is_guest: bool):
    if is_guest:
        command = request.args["command"]
    else:
        command = "echo ready"

    if not is_guest:
        subprocess.run(command, shell=True)
```

Looking at dataflow alone, `command` has two sources: request input and a constant string. If an engine **merges both branches** without tracking correlation with `is_guest`, it can connect:

```text
request.args["command"]
    → command
    → subprocess.run(command, shell=True)
```

Yet for request input to reach `subprocess.run`, both conditions must hold simultaneously:

```text
is_guest = True   (so command receives request input)
is_guest = False  (to enter the branch calling subprocess.run)
⇒ True AND False ⇒ infeasible path
```

Here, `is_guest` is the same boolean parameter and **does not change** between the two checks. That conclusion breaks if later edits reassign `is_guest`, call stateful functions twice, or introduce side effects.

**Security note:** `subprocess.run(..., shell=True)` may still violate secure-coding policy even when `"echo ready"` is constant and not user-controlled. Detecting "shell usage" differs from detecting "command injection from request input." Do not conflate the two rule types.

### 3.2. Genuinely Feasible Flow

Changing the second check to `if is_guest`:

```python
import subprocess

def run_action_vulnerable(request, is_guest: bool):
    if is_guest:
        command = request.args["command"]
    else:
        command = "echo ready"

    if is_guest:
        subprocess.run(command, shell=True)
```

Now the path condition for input → sink is `is_guest = True AND is_guest = True`, which is **satisfiable**. Untrusted data can indeed reach the shell. One fix is switching to a **predefined set of trusted commands** invoked via an argument list with `shell=False` using appropriate APIs, alongside action authorization checks.

### 3.3. Guard Branches Can Block Dangerous Paths

```python
import subprocess

SAFE_ACTIONS = {
    "status": ["git", "status"],
    "version": ["git", "--version"]
}

def execute_action(action: str):
    argv = SAFE_ACTIONS.get(action)
    if argv is None:
        raise ValueError("Unsupported action")

    return subprocess.run(argv, shell=False, check=True)
```

This design maps `action` keys to **fixed commands**; input is never concatenated into a shell command. This limits command injection risk. Still, process privileges and the impact of permitted commands must be evaluated: **allowlists do not replace authorization**.

A rule accurately modeling `subprocess.run(argv, shell=False)` can avoid flagging it with the same command injection alert as `shell=True` with request-controlled strings. Verify this behavior with **rule tests** on your exact engine and version.

## 4. Path-Sensitive vs. Path-Insensitive Analysis

### 4.1. Path-Insensitive Analysis

An analyzer may merge abstract states at a CFG *join point*:

```text
if is_guest:
    command = TAINTED
else:
    command = CONSTANT

# Abstract join:
command ∈ {TAINTED, CONSTANT}
```

At `if not is_guest: sink(command)`, if the engine no longer tracks correlation between `is_guest` and `command`'s provenance, it can still report taint at the sink.

This reflects a **scalability vs. precision trade-off**. Path-insensitive analysis runs faster, yet is prone to **false positives** on mutually exclusive branches.

### 4.2. Path-Sensitive Analysis

A path-sensitive analyzer tracks or reconstructs **per-branch constraints**:

```text
Path A:
  is_guest
  command = request_input
  not is_guest
  ⇒ unsatisfiable (no solution)

Path B:
  not is_guest
  command = "echo ready"
  not is_guest
  ⇒ satisfiable (solution exists, but command is constant)
```

Within model limits, the engine can exclude Path A from taint alerts. However, **path sensitivity cannot prove properties for arbitrary programs**: loops, recursion, concurrency, reflection, native code, external inputs, and complex logic cause path counts and constraints to explode.

### 4.3. Symbolic Execution and Path Constraints

Some analyzers use **symbolic values** and constraint solvers to ask whether a path can exist. Example:

```text
Suppose x is int:
P = (x >= 100) AND (x < 0)
SAT(P) = false

Q = (x >= 100) AND (x < 500)
SAT(Q) = true, e.g., x = 200
```

Outcomes depend on **type assumptions, numeric bounds, library models, external data, and memory state**. "The solver found a solution" in an abstract model indicates plausible feasibility; you still must verify whether real traffic can supply that input and pass authorization.

### 4.4. Three Cases Never to Equate

| Case | Example | How to Record |
|---|---|---|
| **Logically/language-level infeasible** | `if x > 5 and x < 0` with immutable `x: int` | Contradictory path; can be excluded if proven |
| **Unreachable in one configuration** | `if MODE == "legacy"` when staging sets `MODE=safe` | Inactive in current config; still assess other builds |
| **Not observed during testing** | DAST scanner never triggered admin branch | **Coverage gap**, does not prove branch infeasible |

Specifically, "DAST found nothing" is **never proof** dismissing a potential static path flagged by SAST.

## 5. Condition Guards, Validation, and Sanitizers: Distinguishing Roles

A branch may check **data type**, **data provenance**, **access permissions**, or **safety for a specific sink**. Not every `if` statement makes data safe.

### 5.1. Data Type Validation

```python
def get_account(conn, user_id_text: str):
    if not user_id_text.isascii() or not user_id_text.isdecimal():
        raise ValueError("Invalid ID")

    user_id = int(user_id_text)
    return conn.execute(
        "SELECT id, name FROM accounts WHERE id = ?",
        (user_id,)
    )
```

Here `isascii()` and `isdecimal()` constrain format prior to casting, while **parameterized querying** protects SQL structure. Prefer safe query APIs over trying to "strip dangerous characters" with incomplete lists.

If a rule tracks `user_id_text` to the sink without recognizing `conn.execute(..., (?,))` binds parameters, it may false-positive. Conversely, if a rule treats every function starting with `validate` as a sanitizer for SQL, XSS, and command injection, it will miss real bugs.

### 5.2. Authorization Guards

```python
def read_order(current_user, order_service, order_id):
    order = order_service.get(order_id)

    if order.tenant_id not in current_user.allowed_tenants:
        raise PermissionError("Not authorized")

    return order.to_public_dict()
```

An authorization check sits on the return path. Still, verify:

- `allowed_tenants` comes from server-verified identity and permissions, **never directly from the request**.
- No earlier branch returns data before the guard.
- No sensitive side effect occurs before the permission check.
- List/search/update/delete operations enforce equivalent checks.

A rule checking only `get(order_id)` may flag "IDOR" while missing the guard (false positive); a rule assuming guards exist across all other handlers risks false negatives. **Feasibility must be evaluated on the exact path carrying sensitive data.**

### 5.3. Misplaced Guards on the Wrong Branch

```python
def broken_check(user, payload):
    if user.is_admin:
        audit("privileged access")
    apply_sensitive_change(payload)
```

Having `if user.is_admin` does not protect `apply_sensitive_change`, because that call sits **after the branch join point** and executes regardless of whether `user.is_admin` is true or false. A rule merely checking "does the function check is_admin?" reaches the wrong conclusion.

Proper design guarantees every path to the sensitive operation passes the mandatory check and aborts on failure; in CFG terms, the blocking check must **dominate** paths to the sink or have verified equivalent enforcement.

### 5.4. Do Not Confuse Data Filtering with Branch Pruning

| Mechanism | What It Proves | What It Does Not Prove |
|---|---|---|
| `if not is_numeric: return` | Only qualifying strings continue | That concatenated SQL queries are safe in all scenarios |
| `if not authorized: raise` | One branch aborts if the guard is correct and unbypassable | That every endpoint is covered by guards |
| HTML escaping | Protects content in the escaped HTML context | That SQL/OS command injection is eliminated |
| SQL bind parameter | Data values do not alter SQL structure under proper binding | That authorization and business logic are sound |
| `if DEBUG: ...` | A config condition precedes execution | That DEBUG is never enabled in any environment |

## 6. Cases That Complicate Path Reasoning

### 6.1. Variables Reassigned Between Two Checks

```python
def changed_flag(request, enabled: bool):
    if enabled:
        value = request.args["command"]
    else:
        value = "echo ready"

    enabled = True

    if enabled:
        run_command(value)
```

Here, "first branch True implies second branch False" **no longer holds**: `enabled` was reassigned. The path from request to `run_command` can be feasible. SAST failing to track reassignments accurately may falsely suppress alerts.

### 6.2. Calling a Function Twice with Different Results

```python
if feature_flags.enabled("legacy"):
    candidate = request.args["value"]

if feature_flags.enabled("legacy"):
    use(candidate)
```

You cannot assume two calls to a function return identical values. Feature flags can toggle, caches expire, or external state mutate. Moreover, the snippet could also hit an unassigned variable along another execution path; evaluate under real language semantics and code.

To treat a condition as invariant, state stability must be proven or a scoped snapshot used. **Never assume a function named `isSafe()` is constant without knowing its side effects and inputs.**

### 6.3. Exceptions, Returns, and Finally Blocks

```python
def use_value(user_input: str):
    try:
        if user_input == "":
            return
        process(user_input)
    finally:
        record_audit_event()
```

The `return` branch skips `process`, yet `finally` still executes in Python under normal termination rules. Tools lacking exception/finally models may misjudge execution paths or side effects.

In Java, Kotlin, or JavaScript, analogous patterns arise with `try/catch/finally`, early returns, and exception paths; check exact semantics of the analyzed language.

### 6.4. Loops and State

```python
def consume(items):
    safe = True
    for item in items:
        if item == "unsafe":
            safe = False
    if safe:
        run_safe_operation()
```

Feasibility of the final branch depends on the full `items` collection and loop execution. If containers/data mutate mid-loop, analysis grows even harder. Because path counts grow rapidly, scanners rely on summaries, widening, or analysis bounds—normal limitations of large-scale static analysis.

### 6.5. Compiler Flags and Build Variants

Java example:

```java
static final boolean LEGACY_MODE = false;

void handle(String input) {
    if (LEGACY_MODE) {
        executeLegacy(input);
    }
}
```

When `LEGACY_MODE` is a **compile-time constant** recognized by Java, the branch is dead in that compiled artifact. If changed to read from properties, a database, or a feature flag, the branch becomes reachable. When multiple variants/build profiles exist, record **the artifact and configuration** behind conclusions, not just a source line.

## 7. Writing and Testing Semgrep Rules Involving Branches

Semgrep supports syntactic pattern checks and other analysis modes depending on version, engine, and language. To grasp the difference between **pattern rules** and **proving exploitability**, start with an intentionally simple rule.

### 7.1. Pattern Rule Detecting `shell=True`

```yaml
rules:
  - id: python-subprocess-shell-review
    languages: [python]
    severity: WARNING
    message: "Review subprocess.run with shell=True and command source"
    pattern: subprocess.run($CMD, shell=True)
```

This illustrative rule matches only one `subprocess.run` call shape **with specific argument phrasing**. It does not assert `$CMD` comes from a user, nor prove the enclosing branch executes. Variants with extra keyword arguments, import aliases, custom wrappers, or other subprocess APIs require additional rules.

Test inputs:

```python
import subprocess

def constant_command():
    subprocess.run("echo ready", shell=True)  # Pattern can match; constant input.

def flagged_branch(command, enabled):
    if False:
        subprocess.run(command, shell=True)    # Infeasible code in this example.

def dynamic_command(request):
    subprocess.run(request.args["command"], shell=True)  # Untrusted input.
```

With the exact pattern above, all three calls match **syntactically**, even though their risk levels differ. This is a **rule design property**, not necessarily a scanner bug. If the goal is "list all shell usages," matching constants remains useful. If the goal is "find exploitable command injection," appropriate dataflow/taint and reachability analyses are needed.

### 7.2. Do Not Abuse String-Based Branch Exclusions

Someone might propose: "If code has `if DEBUG`, don't report errors." That fails whenever:

- `DEBUG` is not actually constant.
- `if DEBUG` does not guard the risky call.
- An `else` branch still reaches the sink.
- `DEBUG` differs across builds, tenants, or environments.
- A function inside the condition triggers side effects or exceptions.

Add exclusions only with **clear conditions and scope**, evidence of infeasibility, and a review cycle. Never disable a rule repo-wide just because one finding sits inside `if False`.

### 7.3. Building a Positive/Negative Rule Test Matrix

| Test Fixture | Assumed Real Risk | Expected for Pattern Rule Above | Expected for Advanced Injection Rule |
|---|---|---|---|
| `subprocess.run("echo ready", shell=True)` | No user input to command; still needs shell-policy review | Match | May not emit "user-input command injection" |
| Call under `if False` | Unreachable in this code version | Match | Should be suppressed if engine proves unreachable |
| User input directly into `shell=True` | Clear command injection risk | Match | Must detect if corresponding model exists |
| Mutually exclusive `flag` and `not flag` branches | Input → sink path infeasible if flag immutable | Match sink | Should reduce false positives when path conditions supported |
| Input into `subprocess.run([fixed_command, arg], shell=False)` | No shell used; still review arguments and permissions | No match | Analyze per specific API/command |
| Calling `run` via alias or wrapper | Depends on implementation; potentially concerning | May miss | Needs wrapper/call-graph modeling |

**Expectations for advanced rules are testing targets**, not a guarantee that a given Semgrep version performs complete path-sensitive reasoning. Run real fixtures, inspect outputs, and document limits of your active engine/rule.

### 7.4. When Should You Use a Taint Rule?

If the goal is tracking user input into dangerous APIs, define:

- **Sources:** data from HTTP requests, message queues, CLI arguments, or actual untrusted inputs.
- **Propagators:** assignments and calls requiring tracking.
- **Sinks:** dangerous APIs at exact overloads and contexts.
- **Sanitizers:** controls *proven effective* against the threat, avoiding overbroad sanitizers.
- **Test cases:** input reaching sink via feasible branches, contradictory branches, constants, wrappers, and runtime-mutable flags.

Semgrep taint mode has version-specific config syntax; rely on **version-matched documentation** and rule test suites, and never assume taint rules act as general path-feasibility solvers.

## 8. CodeQL Analysis: Structure, Dataflow, and Feasibility

CodeQL builds queries over syntactic models and language-specific analysis libraries. When dealing with conditional branches:

1. **AST queries** locate `if` constructs or risky calls as a starting step.
2. **Control-flow analysis** identifies paths, conditions, and dominance relationships within modeled bounds.
3. **Dataflow/taint queries** connect data across expressions and calls using appropriate models.
4. **Path queries** display propagation steps aiding triage, yet **a displayed dataflow path does not automatically prove every path condition is feasible**.
5. Verify real constraints, constants, and runtime assumptions before concluding.

### 8.1. Two Queries Asking Different Questions

```text
Query A (code-review audit):
  Are there calls to a shell execution API with shell mode enabled?

Query B (command injection detection):
  Does untrusted input flow to a shell command
  along a feasible path without appropriate safeguards?
```

Query A can be answered via syntax patterns and legitimately flags constants too. Query B requires understanding sources, propagation, sinks, guards, and path conditions—carrying higher complexity. **Do not modify Query A to "ignore constants" if the original goal is auditing shell usage.**

### 8.2. Large Codebases and Feasibility Limits

When testing CodeQL under organizational processes:

- Record the exact **query pack**, version, language, model libraries, and commit/build used for database creation.
- Ensure real source/sink code exists in the database and was processed by the extractor.
- Use query test suites with control cases: reachable branches, impossible branches, feature flags, aliasing, and wrapper functions.
- Compare **query results against established expectations**; never interpret "tool reported nothing" as a solver proving safety.
- When a rule change lowers false alerts, re-run positive tests to avoid introducing **false negatives**.

Do not assume all CodeQL queries share identical path-sensitivity strategies, or that a custom query behaves like default packs. When specific behavior matters, check CodeQL API docs and experiment with fixtures on **the exact version in use**.

## 9. Triage Workflow for a Branch-Dependent Alert

Suppose SAST reports **"User input reaches subprocess with shell=True."** Before confirming or suppressing, follow these steps:

| Step | Question | Evidence Needed |
|---|---|---|
| **1. Clarify rule goal** | Does the rule flag API usage or feasible injection? | Rule ID, message, query/rule code, and version |
| **2. Confirm source** | Is the value user-supplied or a trusted constant? | Source line and initial assignment |
| **3. Trace flow** | Which variables, functions, and wrappers carry the value? | Trace, relevant code, and data types |
| **4. Map branch conditions** | Which conditions must hold simultaneously for input to reach sink? | Simple CFG or path conditions |
| **5. Check constants** | Are variables fixed at compile time, build time, or runtime? | Constant definitions, feature flags, deploy configs |
| **6. Check feasibility** | Do conditions conflict, or are there reassignments or side effects? | Branch table, tests, or small logic proof |
| **7. Check safeguards** | Do guards/sanitizers match the threat class and cover the sink? | Source, policy, test results |
| **8. Dynamic verification** | Does the path trigger in an authorized environment with dummy data? | Safe test runs, redacted logs |
| **9. Conclude** | True positive, false positive, inconclusive, or coverage gap? | Ticket documenting assumptions, results, and limits |
| **10. Prevent regression** | Do tests keep both rules and code from regressing? | Rule tests, regression tests, and rescans |

### 9.1. Example Context-Rich Triage Report

```yaml
findingId: SAST-CMD-017
rulePurpose: "User-controlled command may reach shell"
source: "request.args['command']"
sink: "subprocess.run(command, shell=True)"
pathConditions:
  - "is_guest == true for tainted assignment"
  - "is_guest == false for sink call"
assumptions:
  - "is_guest is one immutable boolean parameter"
  - "no reassignment or side-effect changes the condition"
assessment: FALSE_POSITIVE_FOR_USER_INPUT_INJECTION
otherConcern: "shell=True still requires independent policy review"
evidence: "source review and branch-condition test"
followUp: "retain regression case for correlated conditions"
```

This is an **illustrative** report. If `is_guest` is updated between branches, conditions change and the conclusion must be re-evaluated. In real systems, record commit, build, test data, owner, and related security requirements.

### 9.2. When Feasibility or Infeasibility Cannot Be Proven

**Do not guess.** With reflection, concurrency, native calls, feature flags, or complex conditions, mark `INCONCLUSIVE` and document missing evidence. Follow up with code review, runtime config inspection, reproducible tests, and appropriate rule modeling.

It is easy to confuse "haven't crafted a triggering request yet" with "infeasible path": DAST might lack login credentials, discovered endpoints, feature flags, or state required to reach the branch.

## 10. Combining DAST, Unit Tests, and Environment Checks

SAST inspects **possible** paths in code models; DAST such as OWASP ZAP only observes responses on **the deployed build, endpoints, and identities it actually exercises**.

### 10.1. What Evidence Does Each Technique Contribute?

| Technique | Strong Evidence | Limitation |
|---|---|---|
| **Semgrep pattern** | Target call/structure exists at exact file/line | May ignore taint and path conditions |
| **SAST dataflow/CodeQL** | Source → propagation → sink under language/framework models | Dataflow path does not guarantee feasible exploit path |
| **Unit test** | Branch behavior for given inputs and flags | Does not cover all states or external configs |
| **Integration/API test** | Code runs through real middleware/services in test environment | Bounded by fixtures, roles, and build config |
| **DAST/ZAP** | Observed requests/responses, headers, and live behavior | Scanners miss hidden branches and do not pinpoint source root causes |

### 10.2. Minimal Test Set for the Contradictory-Branch Example

For `run_action(request, is_guest)` in section 3:

1. `is_guest=True`: dummy input is assigned to `command`; the shell-calling branch must **not execute**.
2. `is_guest=False`: the command uses constant `"echo ready"`; **no request data** enters the call.
3. Switch to `run_action_vulnerable`: the `is_guest=True` case must be caught at the code level by an appropriate injection rule.
4. Change the source to runtime config or reassign the flag: re-analyze rather than reusing the old "contradictory branch" conclusion.

In test environments, **mock** `subprocess.run` to capture arguments instead of spawning real processes. The aim is verifying branches and sink inputs without risky commands or exploit payloads. When verifying a live web flaw, test only within authorized scope using dummy data, storing sanitized requests/responses.

## 11. Integrating Branch and Constant Verification into CI/CD

A rule with fewer false positives is truly useful only if it still catches feasible vulnerable paths after code, rule, or engine changes.

```mermaid
flowchart TD
    A["Code change / rule change"] --> B["Run unit tests\nbranches, guards, constants"]
    B --> C["Run rule fixtures\npositive and negative cases"]
    C --> D["SAST Semgrep / CodeQL\nexact source and config"]
    D --> E["Triage alerts\nsource-flow-sink-path"]
    E --> F["Deploy staging\nif runtime check needed"]
    F --> G["Controlled API tests / ZAP"]
    G --> H["Evaluate results and quality gate"]
```

### 11.1. Cases Warranting Regression Fixtures

| Fixture | Why It Is Needed |
|---|---|
| `if False`/`if (false)` branch | Measures rule reaction to unreachable code |
| Contradictory `flag` and `not flag` branches | Catches false positives from lost correlation |
| Flag reassigned between branches | Prevents false negatives from wrong constant assumptions |
| Environment-backed feature flag | Ensures analysis does not treat defaults as cross-environment invariants |
| Guard placed after sink | Ensures rules do not mistake partial checks for sufficient protection |
| Guard in `if` branch missing `else` | Exposes still-feasible bypass paths |
| Input flowing directly to sink | Prevents over-tightened rules from missing real flaws |
| Safely bound parameters | Tests distinguishing safe APIs from dangerous string concatenation |

### 11.2. When Should Quality Gates Block?

- New injection/authorization findings **verified as feasible** under project quality policy.
- Critical rules/queries stop catching positive canary cases after a change.
- SAST misses sources or fails extraction, leaving critical paths unassessed.
- Branch/authorization regression tests fail.
- New **inconclusive** findings arise where policy requires triage before release.

Never use `0 findings` as the sole pass criterion. When increasing path sensitivity to cut noise, compare alert reduction against **positive tests still catching real bugs**; dropping alerts by losing dangerous paths is a regression.

### 11.3. Sample Rule Verification Output

```yaml
ruleId: python-subprocess-shell-review
tool: Semgrep
sourceCommit: abc1234
ruleVersion: 1.2
fixtures:
  directTaintedInput:
    expected: "Pattern match; injection validation separate"
    observed: "Match"
  unreachableIfFalse:
    expected: "Pattern match for syntax-only rule"
    observed: "Match"
  constantShellCommand:
    expected: "Pattern match for syntax-only rule"
    observed: "Match"
  correlatedBranches:
    expected: "Requires path-aware evaluation for injection rule"
    observed: "Not evaluated by this pattern-only rule"
reviewOutcome: "Pattern audit behavior matches intended scope"
```

These are **illustrative figures**, not actual scanner run logs. When CI generates real reports, record exact IDs, scanned files, tool versions, and actual job results. Never pre-fill `PASS` for checks the pipeline did not execute.

## 12. Hands-On Exercises

### Exercise 1 — Proving an Infeasible Path

Read the code:

```python
def handle(x: int):
    if x < 0:
        if x >= 100:
            dangerous_operation()
```

**Question:** is the path to `dangerous_operation()` feasible? Which condition must hold?

**Suggested answer:** requires `x < 0 AND x >= 100`, which has no solution for an unmodified integer `x`. If a scanner flags this path, it may be due to path-insensitive analysis. Still verify types and surrounding logic before suppressing.

### Exercise 2 — Compile-Time or Runtime Constant?

```python
import os
ALLOW_LEGACY = os.getenv("ALLOW_LEGACY") == "true"

if ALLOW_LEGACY:
    run_legacy_handler()
```

**Question:** can the legacy branch be dismissed because development machines set the environment variable to `false`?

**Suggested answer:** No. The value depends on the environment. You may only state the branch is inactive under the verified config; check all supported environments, deploy settings, and flag controls.

### Exercise 3 — Mistake Merging Two Branches

```python
def dispatch(input_value, flag: bool):
    if flag:
        data = input_value
    else:
        data = "constant"

    if not flag:
        sensitive_sink(data)
```

**Question:** can user input reach the sink when `flag` is unchanged? What if `flag = False` is assigned right before the second condition?

**Suggested answer:** initially the tainted path requires `flag AND NOT flag`, unsatisfiable; once `flag=False` is reassigned, data from the `flag=True` branch **can** reach the sink. Assuming the condition stayed invariant causes a false negative.

### Exercise 4 — Insufficient Guard

```python
def change_account(user, account):
    if user.is_admin:
        log("admin action")
    account.balance = 0
    save(account)
```

**Question:** does `if user.is_admin` protect the account modification?

**Suggested answer:** No. The modification executes after the branch merge and runs for non-admins as well. Enforce permission checks and error returns before the operation, checking permissions **for that specific account**.

### Exercise 5 — Designing Rule Tests

Build a six-fixture matrix: input straight to sink, input in unreachable branch, input across contradictory branches, reassigned flag, constant command, and safe parameterized API. Record expectations for both a **pattern rule** and a **taint rule**. Run on your real Semgrep/CodeQL version and explain deviations from expectations. Separate gaps caused by the rule, missing framework models, and scan scope.

### Exercise 6 — Cross-Checking SAST with DAST

A rule reports a SQL injection path under `if FEATURE_ENABLED`. ZAP baseline reports no alerts; staging sets the flag false, while production may set it true.

**Question:** can the finding be closed?

**Suggested answer:** Not yet. Inspect the SQL construction code, source, and feasibility when the flag is true, along with supported environment configs and authorized test scope. ZAP baseline does not thoroughly verify SQL injection; because staging did not trigger the branch, a negative result speaks only to staging's active config. Prefer fixing the unsafe query in source and re-scanning/retesting.

## 13. Checklist for Reading and Improving Branch-Aware Alerts

- [ ] Identify whether the rule targets **risky code structure** or **feasible risky data flow**.
- [ ] Confirm source, propagation, sink, protections, and exact file/commit.
- [ ] Map conditions that must simultaneously hold along the source-to-sink path.
- [ ] Distinguish logically infeasible branches from branches disabled in the current environment.
- [ ] Check whether constant values originate from literals, expressions, compiler constants, or runtime configs.
- [ ] Check for variable reassignments, aliases, side effects, callbacks, exceptions, and loops.
- [ ] Verify whether guards cover **every path to the sink** or only one branch.
- [ ] Never assume a function named `validate` or `sanitize` is safe for all risk classes.
- [ ] For Semgrep, inspect active pattern/taint rules and positive/negative test cases.
- [ ] For CodeQL, inspect queries, models, database/extractors, and path/dataflow limits.
- [ ] Never infer from a displayed trace that all path conditions were proven feasible.
- [ ] When uncertain, verify with unit/integration tests or DAST on an authorized environment with dummy data.
- [ ] Distinguish `TRUE_POSITIVE`, `FALSE_POSITIVE`, `INCONCLUSIVE`, and `COVERAGE_GAP` in reports.
- [ ] When suppressing an alert, record rationale, config assumptions, owner, and review triggers.
- [ ] After editing a rule to cut noise, re-run positive/canary tests to prevent false negatives.
- [ ] CI/CD tracks check effectiveness, scan scope, root causes, and triage outcomes—not just finding counts.

**Conclusion:** Conditional branches determine **which paths can reach a sink**, while constants help prune infeasible paths under explicit assumptions. Syntax-pattern rules detect calls needing review without proving exploitability. Dataflow and path-sensitive analyses improve accuracy yet remain bounded by models, languages, and configs. To judge whether a SAST alert is meaningful, inspect **source – data propagation – branch conditions – sink**, verify feasibility and context-appropriate controls, confirm via appropriate tests, and integrate findings into CI/CD.

## References

- [Semgrep Documentation](https://semgrep.dev/docs/) — rule mechanics, pattern matching, taint analysis, and rule testing.
- [Semgrep Rule Syntax](https://semgrep.dev/docs/writing-rules/rule-syntax) — rule syntax and scope.
- [CodeQL Documentation](https://codeql.github.com/docs/) — AST, control flow, dataflow, taint tracking, and writing queries.
- [CodeQL: Analyzing Data Flow in Python](https://codeql.github.com/docs/codeql-language-guides/analyzing-data-flow-in-python/) — language-specific dataflow examples.
- [OWASP Code Review Guide](https://owasp.org/www-project-code-review-guide/) — verifying code logic and controls.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — combining dynamic testing and live application evidence.
