# Explicit Data Flow and Limits with Control-Dependent Influence

In Java, data from an HTTP request, file, message queue, or external API can be copied, processed, and passed to a sensitive operation. **Taint analysis** (untrusted-data analysis) tracks these paths to detect risks such as improperly handled data entering an SQL query or OS operation. Yet information can also influence program behavior **without appearing directly inside the assigned value**: it decides which `if` branch runs, how many times a loop executes, or which callback is invoked.

That is the difference between **explicit data flow** and **information flow through control** (*implicit flow* or *control-dependent flow*). An analyzer that tracks only assignments and expression operands can miss the latter influence. Conversely, marking every value inside an input-influenced branch as dangerous can generate excessive **false positives**.

This lesson belongs to the **Untrusted Data** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. We will analyze Java examples on source code and CFGs, connecting them with data flow, fixpoints, symbolic execution, interprocedural analysis, and reading alerts in the IDE, build, and CI. The goal is to understand **when a control dependency actually relates to a security policy** and when tracking only explicit flow is an intentional choice.

## 1. Recognizing Two Kinds of Influence in Java Examples

~~~java
static String explicit(String input) {
    String copied = input;
    return "value=" + copied;
}

static boolean implicit(String input) {
    boolean flag = false;
    if ("admin".equals(input)) {
        flag = true;
    }
    return flag;
}
~~~

In `explicit`, the resulting string is built from `input`'s value itself. The data-dependency path passes through `input → copied → string concatenation → return`. This is **explicit flow**.

In `implicit`, `flag` is assigned only from two constants, `false` and `true`. There is no `flag = input` assignment. Nonetheless, the result still depends on `input`, because the comparison decides which branch assigns `flag = true` or not. This is **control-dependent flow**.

| Property | Explicit flow | Control-dependent flow |
| --- | --- | --- |
| Mechanism | Data is an operand in an assignment, computation, call, or return value | Data decides which operation or branch executes |
| Example | `copied = input` | `if ("admin".equals(input)) flag = true` |
| Key edge type | Data dependence / use–def | Control dependence / CFG |
| When is it meaningful? | Tracking content reaching a sink | Tracking value choice, permissions, actions, or disclosed info |
| Automatically a bug? | No | No |

**Note:** The word *implicit* describes the **kind of information dependency**, not that the condition is hidden in the code. The `if` is still an explicit Java statement; the dependency path of the result through that `if` is what is indirect.

## 2. Context: Source, Propagation, and Sink

A taint rule typically needs three kinds of information:

1. **Source**: a location treated as untrusted in the scope under analysis, such as a client-supplied HTTP parameter.
2. **Propagation**: how data is assigned and transmitted through parameters, returns, fields, array elements, collections, callbacks, or expressions.
3. **Sink**: a sensitive operation that can be influenced by data, such as SQL execution, OS commands, path creation, or HTML output.

~~~mermaid
flowchart LR
    S["Source: external input"] --> A["Assignment / expression"]
    A --> B["Parameter / return / field"]
    B --> C["Sink"]
    G["Validation / contract / model"] -.-> B
~~~

A **source is not by itself proof of a vulnerability**. Users are allowed to enter data, and the application must process it. Whether a vulnerability exists depends on sink usage conditions and context-appropriate defenses.

### Example: Explicit Taint Entering SQL

~~~java
import java.sql.SQLException;
import java.sql.Statement;

static void search(Statement statement, String userName)
        throws SQLException {
    String copied = userName;
    String query =
        "SELECT id FROM users WHERE name = '" + copied + "'";
    statement.executeQuery(query);
}
~~~

If `userName` comes from an untrusted request parameter, its data flows straight into the SQL query syntax:

~~~text
userName (TAINTED)
    -> copied (TAINTED)
    -> query via string concatenation (TAINTED)
    -> Statement.executeQuery(query) (SQL sink)
~~~

A more appropriate JDBC usage:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

static boolean exists(Connection connection, String userName)
        throws SQLException {
    try (PreparedStatement statement = connection.prepareStatement(
            "SELECT id FROM users WHERE name = ?")) {
        statement.setString(1, userName);
        try (ResultSet rows = statement.executeQuery()) {
            return rows.next();
        }
    }
}
~~~

Here `userName` is still external data, yet it is passed via a **bind parameter** rather than concatenated into SQL syntax. The analyzer must understand `PreparedStatement`'s contract to evaluate the sink properly. Calling `trim()` or adding a prefix does not automatically make input safe for SQL.

## 3. Explicit Flow Can Traverse Many Constructs

~~~java
static String decorate(String raw) {
    String trimmed = raw.trim();
    String output = "[" + trimmed + "]";
    return output;
}
~~~

`trimmed` and `output` are directly influenced by `raw`. Even though characters were modified, the information flow persists.

Common explicit channels:

| Construct | Example | What the tool must track |
| --- | --- | --- |
| Assignment | `b = a` | Value of `a` flows to `b`. |
| Expression | `n = count + 1` | `n` depends on `count`. |
| String concatenation | `s = prefix + input` | Content of `input` affects `s`. |
| Parameter | `helper(input)` | Actual argument to formal parameter. |
| Return | `return input.trim()` | Value returned to caller depends on input. |
| Field write | `request.name = input` | Heap object holds the value. |
| Collection | `list.add(input)` | An element receives input value. |
| Callback | `handler.accept(input)` | Taint passes through callback invocation. |

Propagation through the heap requires **alias/points-to analysis** when multiple references point to the same object:

~~~java
final class Message {
    String body;
}

static void update(Message a, Message b, String external) {
    a.body = external;
    String observed = b.body;
    // observed depends on external if a and b alias each other.
}
~~~

If `a` and `b` point to the same object, assigning via `a.body` affects reading `b.body`. An analyzer tracking only variable names while ignoring aliases can miss even **explicit flow**.

## 4. Control-Dependent Flow in the CFG

~~~java
static int chooseLevel(String input) {
    int level = 0;

    if ("premium".equals(input)) {
        level = 2;
    } else {
        level = 1;
    }

    return level;
}
~~~

At every assignment, `level` receives a **constant**; yet the resulting value is determined by `input`.

~~~text
input = "premium" -> level = 2
input = "other"   -> level = 1
~~~

CFG:

~~~mermaid
flowchart TD
    E([Entry]) --> C{"premium.equals(input)?"}
    C -->|true| T["level = 2"]
    C -->|false| F["level = 1"]
    T --> J["return level"]
    F --> J
~~~

`level = 2` depends on the true branch of the condition; `level = 1` depends on the false branch. Input data influences **which definition reaches `return`**, even without being an operand of either assignment.

### Implicit Flow Exists Even Without an Assignment on the False Branch

~~~java
static boolean accepted(String input) {
    boolean ok = false;

    if ("yes".equals(input)) {
        ok = true;
    }

    return ok;
}
~~~

When the condition is false, `ok` keeps its previous value. When true, it is assigned `true`. The very choice between "keep unchanged" and "overwrite" is a control-dependent influence flow.

## 5. Data Dependence and Control Dependence

A **Program Dependence Graph (PDG)** can contain:

- **Data-dependence edges**: connect statements defining data to points using that data.
- **Control-dependence edges**: connect conditions to statements whose execution depends on those conditions.

For `chooseLevel`:

~~~mermaid
flowchart TD
    I["input"] -->|data| C["if (premium.equals(input))"]
    C -->|control true| T["level = 2"]
    C -->|control false| F["level = 1"]
    T -->|data| R["return level"]
    F -->|data| R
~~~

Following only **data-dependence** edges, a tool sees `input → condition` and `assignment → return`, yet misses the link from the condition to the assignments. Thus it may evaluate `level` as one of two "clean" constants without seeing that input determines the outcome.

A fuller PDG connects these dependencies. However, **structural control dependence** does not by itself prove the corresponding path is **feasible**. Path conditions must still be checked.

## 6. Minimal Taint Model and Its Limits

An instructional abstract domain might contain:

~~~text
CLEAN         : no influence observed from sources of interest
TAINTED       : influence observed from a source
MAYBE_TAINTED : merged paths include both possibilities
~~~

An explicit-flow-only analyzer might use rules:

~~~text
label(constant) = CLEAN
label(a + b)    = JOIN(label(a), label(b))
label(x = expr) = label(expr)
~~~

Applied to `chooseLevel`:

~~~text
label(level = 2) = CLEAN
label(level = 1) = CLEAN
~~~

This **fails to capture that `input` selects the assignment**. An extension tracks the label of the governing condition, known conceptually as **pc-taint**:

~~~text
When entering a branch with a TAINTED condition:
    pcLabel = JOIN(pcLabel, TAINTED)

When executing x = expression:
    label(x) = JOIN(label(expression), pcLabel)
~~~

In the true branch, even though `2` is a CLEAN constant, the assignment can receive a TAINTED label from the condition's `pcLabel`. This captures **influence via branch selection**.

**Limitations:** This is only pseudocode illustrating the idea. A real implementation must handle pc-label scoping, branch join points, unassigned paths, loops, exceptions, callback calls, and distinguishing taint kinds. Tainting every variable inside every tainted-condition branch is usually very conservative.

## 7. "Influenced Data" Is Not Necessarily "Data with Dangerous Content"

~~~java
static String chooseMessage(String input) {
    if ("ok".equals(input)) {
        return "READY";
    }
    return "WAIT";
}
~~~

The result depends on input, yet belongs strictly to a set of **two constant strings**: `{"READY", "WAIT"}`. It contains no arbitrary user-entered string.

Three concepts must be distinguished:

1. **Content dependence**: characters or bits from input enter the final value.
2. **Selection/control dependence**: input decides which value or action is chosen.
3. **Security-relevant dependence**: whether that dependence violates a specific security policy.

An **SQL injection** rule primarily needs to know whether untrusted content can become **SQL syntax**. An **authorization** rule needs to know whether the user is permitted to trigger an action. An **information disclosure** rule cares whether outputs reveal restricted information.

Do not conclude "all implicit flows are SQL injection." Conversely, do not ignore control influence when **triggering an action** itself is what must be protected.

## 8. Security Example: Making Privilege Decisions from Self-Declared Client Data

~~~java
static boolean mayViewAdminArea(String roleFromRequest) {
    boolean allowed = false;

    if ("admin".equals(roleFromRequest)) {
        allowed = true;
    }

    return allowed;
}
~~~

`allowed` takes only two Boolean constants yet depends completely on `roleFromRequest`. If this parameter is chosen by the client, the code is not performing **trustworthy authorization**; it is trusting a self-asserted claim.

This is an **access-control** risk, not proof of SQL injection. A taint detector tracing only data strings to SQL sinks may miss this design flaw.

A sounder design evaluates privileges from identities and policies **maintained by the authentication/authorization system**:

~~~java
interface AuthorizationService {
    boolean mayViewAdminArea(AuthenticatedUser user);
}

static boolean mayViewAdminArea(AuthenticatedUser user,
                                AuthorizationService auth) {
    return auth.mayViewAdminArea(user);
}
~~~

`AuthenticatedUser` and `AuthorizationService` are illustrative application-defined types. Merely renaming parameters or adding an interface **does not guarantee safety**; the implementation must rely on trustworthy identity and privilege sources.

### Analysis Questions

- Does the role value come from the client or from server-side authenticated state?
- Does the permission check run on **every path** to the administrative operation?
- Is there a `return`, callback, or exception bypassing the check?
- Is the rule tracking data into a sink, or checking **operation-activation paths**?

Control flow is part of the necessary evidence; confirming a vulnerability requires understanding the **authorization policy**.

## 9. Controlling Sensitive Actions Without Passing Parameters

~~~java
interface AdminOperations {
    void deleteArchivedRecords();
}

static void maybeDelete(boolean deleteRequested,
                        AdminOperations operations) {
    if (deleteRequested) {
        operations.deleteArchivedRecords();
    }
}
~~~

`deleteRequested` is not passed into `deleteArchivedRecords()`, yet it decides whether that call executes. If this value comes from an unauthorized request, a specialized rule must inspect the **trigger condition** and call-site protection.

~~~mermaid
flowchart TD
    S["Source: deleteRequested"] --> C{"deleteRequested?"}
    C -->|true| A["deleteArchivedRecords()"]
    C -->|false| X([Return])
    A --> X
~~~

The statement alone does not prove a bug: `deleteRequested` might be a valid internal decision or already authorized at another boundary. Check **trust boundaries** and the application's contract.

## 10. Untrusted Data and Secret Data Are Two Distinct Goals

In **information-flow security** research, we typically distinguish:

| Goal | What must be protected | Example |
| --- | --- | --- |
| **Integrity** | Prevent untrusted sources from unauthorized control over critical behavior or data | Client chooses admin privileges itself |
| **Confidentiality** | Prevent disclosing restricted info through observable outputs | A secret bit decides a publicly returned result |

An example of **secret leakage via a condition**:

~~~java
static int exposeOneBit(boolean secretFlag) {
    int publicResult = 0;

    if (secretFlag) {
        publicResult = 1;
    }

    return publicResult;
}
~~~

`publicResult` receives only constants `0` or `1`, yet anyone observing the output knows `secretFlag` exactly. If `secretFlag` is a non-public secret, this is a **control-dependent information leak**.

This differs from untrusted HTTP input: a **secret** has a confidentiality level to keep hidden, whereas **untrusted input** poses origin and integrity concerns. Both exhibit implicit flows, yet their risk-evaluation policies differ.

### Not Every Influence Must Be Forbidden

Many legitimate programs let users select languages, themes, or filters. Having an `if` read input is normal. What matters is **whether that influence violates the protected property**, not merely that it exists.

## 11. False Negatives When Ignoring Control Dependence

~~~java
static boolean enabled(String fromUser) {
    boolean result = false;

    if ("enable".equals(fromUser)) {
        result = true;
    }

    return result;
}
~~~

If taint is attached only when a source value serves as an operand to an assignment, an analyzer can see all assignments to `result` are constants and mark `result` CLEAN.

If a caller later uses `enabled(fromUser)` as the sole condition gating a privileged feature, the dangerous dependency path can be missed. This is a **potential false negative** for an access-control rule if that rule needs to track control influence and lacks another detection mechanism.

However, do not assert that every analyzer omitting implicit taint misses all authorization flaws. A tool may have **dedicated rules** for authorization or path-sensitive reasoning without tagging every variable with implicit taint.

## 12. False Positives When Spreading Implicit Taint Too Broadly

~~~java
static int chooseDisplayMode(String external) {
    int mode = 0;

    if ("dark".equals(external)) {
        mode = 1;
    }

    return mode;
}
~~~

`mode` is influenced by input, yet can only be `0` or `1`. It holds no arbitrary client-entered string. If a tool marks every control-influenced result TAINTED and applies that same label to detect **all** injection bugs, false alerts can surge.

An even clearer case:

~~~java
static String sameResult(String external) {
    if ("A".equals(external)) {
        return "OK";
    }
    return "OK";
}
~~~

The return value is **always `"OK"`**, regardless of `external`. Overly coarse `pc-taint` propagation can flag the return path due to branch control, whereas value analysis can prove the output does not depend on input.

**Conclusion:** Detecting structural control dependence is not equivalent to proving output values vary with input. Combine **constant propagation**, value domains, and path reasoning when high precision is required.

## 13. Loops, Early Returns, and Exceptions Create Other Control Channels

### Early Returns

~~~java
static int resultFromGuard(String input) {
    if ("yes".equals(input)) {
        return 1;
    }
    return 0;
}
~~~

All outcomes are constants, yet input chooses the return path. This is a control-dependent influence flow.

### Loop Iteration Count

~~~java
static int iterations(int input) {
    int count = 0;

    while (count < input && count < 3) {
        count++;
    }

    return count;
}
~~~

`count` increments by constant `1`, yet **how many times it increments** is decided by `input`. On normal completion, the result belongs to `{0,1,2,3}`, yet still reflects information about `input`.

A CFG analyzer must propagate loop-body influence across **back edges**, updating facts until a fixpoint, or apply an equivalent loop-summarization method.

### Exceptions and Termination

~~~java
static String resultOrFailure(String input) {
    if ("fail".equals(input)) {
        throw new IllegalStateException("Rejected");
    }
    return "OK";
}
~~~

Even when normal return values are always `"OK"`, input also decides whether the program **returns or throws an exception**. If callers or users can observe that outcome, information can leak via control behavior.

Timing channels, resource consumption, and other side channels are not necessarily modeled completely by standard CFG-based taint checkers.

## 14. Ternary Operator and Short-Circuit Evaluation

~~~java
static String choose(boolean selection) {
    return selection ? "A" : "B";
}
~~~

`selection` determines the return value. When lowered to IR or SSA, compilers may represent selection via branches plus merge or via a select operation. If an analyzer inspects only the two constants and ignores **the selection condition**, it can lose control dependence.

~~~java
static boolean shouldRun(String input, boolean enabled) {
    return enabled && "run".equals(input);
}
~~~

`&&` short-circuits: when `enabled == false`, the right-hand side is not evaluated. An accurate model must capture executable CFG edges rather than assuming all operands always execute.

### Not the Same Kind of Dependence

For `result = condition ? valueA : valueB`, an analyzer must distinguish data directly affecting `valueA/valueB` from data affecting `condition`. Depending on the security question, one or both may be needed.

## 15. Flows Through Callbacks and the Heap

~~~java
interface Operation {
    void run();
}

static void schedule(boolean selected, Operation operation) {
    if (selected) {
        operation.run();
    }
}
~~~

`selected` controls **whether the callback runs**, even without being passed into `run()`. If `selected` is externally sourced and the callback performs a sensitive security operation, an action-control rule may need to examine control dependence across this call site.

~~~java
final class Flags {
    boolean enabled;
}

static void setFlag(Flags flags, String external) {
    if ("enable".equals(external)) {
        flags.enabled = true;
    }
}
~~~

`external` does not enter the literal `true` directly, yet it decides whether the field gets written. Interprocedural analysis must track **field sensitivity**, **aliases**, callbacks, and subsequent reads so influence via heap state is not lost.

The possibility that a callback executes asynchronously also makes state-update timing significant. A tool that does not model frameworks or `Executor`s can miss both call edges and control paths.

## 16. Validation, Allowlists, and Authorization Have Distinct Roles

### Validation Constrains the Data Domain

~~~java
static int checkedPageSize(String text) {
    int requested = Integer.parseInt(text);
    if (requested < 1 || requested > 100) {
        throw new IllegalArgumentException("size out of range");
    }
    return requested;
}
~~~

On normal return paths, `requested` lies in `[1,100]`. This is a useful arithmetic fact for bound-checking rules, yet does not mean `text` is safe for every sink.

### Allowlists Select Fixed Values

~~~java
static String chooseSortColumn(String input) {
    if ("created".equals(input)) {
        return "created_at";
    }
    return "id";
}
~~~

The result belongs to a set of two defined identifiers. This design differs from concatenating raw input as an SQL column name. Still, verify that all options are permitted by application policy rather than inferring safety from `if` alone.

### Authorization Is Not String Validation

Checking whether a client-sent string equals `"admin"` **does not prove** the user holds admin privileges. Privilege sources must be supplied by trustworthy authentication and policy systems.

| Mechanism | Goal | Does not replace |
| --- | --- | --- |
| Validation | Data format, values, and range | Principal authorization |
| Allowlist | Accept only predefined choices | Per-choice permission checks |
| Encoding/parameterization | Prevent data from acting as sink syntax | Resource/record access rights |
| Authorization | Principal holds permission for action or resource | Safe SQL/HTML syntax handling |

## 17. Checking Control-Path Feasibility

A control-dependence edge can exist in the CFG even when the corresponding execution path is **infeasible**:

~~~java
static int impossibleBranch(int input) {
    int result = 0;

    if (input > 10) {
        if (input < 5) {
            result = 1;
        }
    }

    return result;
}
~~~

For `result = 1` to run, we would need:

~~~text
input > 10 AND input < 5
~~~

This condition is **UNSAT**. Thus the snippet has no normal execution path making `result` equal `1`, even though a structural analysis sees an assignment branch.

Path-sensitive reasoning, value intervals, or SMT solvers can prune infeasible paths and reduce false positives. However, cost grows, especially with many branches, loops, or polymorphic calls.

**Lesson:** Having **structural control dependence** is not enough to prove a **feasible information flow** under Java semantics.

## 18. Information Policies and Intentional Disclosure

In confidentiality control, systems are sometimes allowed to release **a well-defined partial piece of information**, such as a coarse status rather than detailed sensitive data. **Declassification** describes permitting disclosure under an explicit policy.

In integrity analysis, **endorsement** can describe recognizing an untrusted source as accepted following a proper verification procedure.

Avoid misunderstandings:

- Converting a string to a Boolean does not automatically make data trustworthy.
- Returning one of two constants does not automatically mean disclosing that choice is allowed.
- A custom annotation named `@Safe` does not change runtime behavior or constitute proof unless supported by tools and contracts.
- Permitting information across a boundary must rest on **explicit policy**, not guesses from code structure.

Taint is a tool for **describing dependencies**. Deciding whether a dependency is allowed is a **security policy** question.

## 19. Choosing Precision Aligned with Risk

| Approach | Advantage | Limitation |
| --- | --- | --- |
| Explicit flow only | Fast, effective for many content-based injection rules | May miss influence via branch/action selection |
| Track all implicit flows | Covers broader dependencies | Easily taints constants and produces false positives |
| Control influence at critical sinks | Focuses on security impact | Requires accurate sink, permission, and callback models |
| Path-sensitive + value analysis | Prunes contradictory paths, proves values stay within allowlists | Resource-heavy, can time out |
| Interprocedural + summaries | Tracks across methods and libraries | Depends on call graph, classpath, and contracts |
| Dedicated authorization rules | Checks privilege decisions and paths to actions | Must know application identity/policy model |

A tool reporting only explicit taint can work very well for its intended goal. Omitting implicit flows is not necessarily a tool bug; what matters is **knowing the rule's scope** and supplementing checks for out-of-scope risks.

Conversely, a rule claiming to check **information-flow security** must state to what degree it covers explicit, implicit, exception/termination, and related channels.

## 20. Reading Analyzer Results in the IDE, Build, and CI

When receiving a finding or suspecting a missed buggy path, verify:

1. **Which source is marked?** HTTP request, file, API, or secret state?
2. **What is the safety property?** Injection, access control, data disclosure, or arithmetic bounds?
3. **Which sink is involved?** SQL parameter, path, HTML, sensitive operation call, or public result?
4. **Is there an explicit data path?** Assignments, expressions, arguments, returns, fields, aliases?
5. **Is there control dependence?** Does the source decide branches, loops, returns, or callbacks?
6. **Is the path feasible?** Are guards contradictory, or are values bounded?
7. **Are sanitizers or authorization context-appropriate?** `trim` does not replace SQL parameter binding.
8. **Are library/framework models sufficient?** Are reflection, callbacks, and dependency injection accounted for?
9. **Does the tool support implicit flow in this rule?** Or only value propagation?
10. **Are there coverage limits?** Timeouts, call depth, path budget, missing classpath, or `UNKNOWN`?

### Two Trace Patterns to Distinguish

Explicit data trace:

~~~text
Source: request parameter "name" (untrusted)
 -> local userName
 -> copied
 -> query by string concatenation
 -> Statement.executeQuery(query)
Finding: possible SQL injection
Reason: input contributes to SQL syntax
~~~

Control-influence trace:

~~~text
Source: client-provided role (untrusted)
 -> comparison role == "admin"
 -> branch selects allowed = true
 -> authorization decision
Observation: the decision depends on an untrusted claim
Further check: is trusted authorization performed elsewhere?
~~~

The two traces serve **two different rules**. Do not automatically turn the second trace into an SQL injection alert when there is no SQL sink.

### Environmental Differences to Check

Analysis results can differ between IDE and CI due to **JDK version, classpath, rule sets, source/sink models, callback models, annotations, entry points, solver budgets, and timeouts**. Fewer warnings do not prove improved accuracy if the tool skipped more paths due to timeouts.

Correlate findings with evidence and track **false positives, false negatives, coverage, and cost** per risk category.

## 21. Common Misconceptions

| Wrong claim | Accurate understanding |
| --- | --- |
| "Without `result = input`, `result` is independent of input." | `result` can still depend on branch conditions reading input. |
| "Every variable depending on input is dangerous." | Risk depends on dependency type, value domain, and sink. |
| "Every `if` reading untrusted input is a bug." | Branching on input is normal; what matters is the action/policy. |
| "Implicit flow matters only for secrets." | It also affects authorization and action selection. |
| "Input choosing between two constants is SQL injection." | Not automatically; check syntax at the SQL sink. |
| "`trim()` is a sanitizer for every context." | No; defenses must fit the sink. |
| "A client string saying `admin` proves privilege." | Server-side authentication and authorization are required. |
| "Turning on global implicit taint is always more accurate." | It can inflate false positives and cost. |
| "Seeing no findings means no dangerous flow exists." | Rules may omit implicit flows, or models/coverage may be lacking. |

## 22. Self-Check Exercises with Answers

### Exercise 1. Explicit Flow

~~~java
String copied = input;
String message = "prefix:" + copied;
~~~

**Question:** By what kind of flow is `message` influenced by `input`?

**Answer:** **Explicit flow**: `input` is the source of `copied` and an operand of the string concatenation creating `message`.

### Exercise 2. Condition Deciding a Value

~~~java
int flag = 0;
if ("ok".equals(input)) flag = 1;
return flag;
~~~

**Question:** Is there `flag = input`? Does the result depend on `input`?

**Answer:** There is no direct assignment, yet the result depends on `input` via whether `flag = 1` executes. This is **control-dependent** influence.

### Exercise 3. Selecting a Column via Allowlist

~~~java
String column = "id";
if ("created".equals(input)) column = "created_at";
~~~

**Question:** Can SQL injection be concluded from this snippet alone?

**Answer:** No. `column` takes only two fixed identifiers. Verify whether they are valid in context and whether other risks exist at the sink.

### Exercise 4. Admin Privilege

~~~java
boolean allowed = false;
if ("admin".equals(roleFromRequest)) allowed = true;
~~~

**Question:** Why is further investigation required?

**Answer:** If `role` is self-declared by the client, the `allowed` decision rests on an untrusted source. Privileges must be checked from a trusted identity and policy system.

### Exercise 5. Always the Same Value

~~~java
if ("A".equals(input)) return "OK";
return "OK";
~~~

**Question:** Does the returned content vary with input?

**Answer:** No, the return value is always `"OK"`. Coarse `pc-taint` propagation can over-report without leveraging constant reasoning.

### Exercise 6. Infeasible Path

~~~java
if (x > 10) {
    if (x < 5) result = 1;
}
~~~

**Question:** Is there an execution path reaching the assignment?

**Answer:** No. `x > 10 ∧ x < 5` is `UNSAT`. Structural control dependence does not prove path feasibility.

### Exercise 7. Early Return

~~~java
if ("yes".equals(input)) return 1;
return 0;
~~~

**Question:** What kind of dependence is this?

**Answer:** Input chooses the return path, creating an **implicit/control-dependent flow**.

### Exercise 8. Callback Without Parameters

~~~java
if (enabledFromRequest) callback.run();
~~~

**Question:** Can input influence the callback?

**Answer:** Yes, it decides whether the callback runs. Determining whether a bug exists requires knowing what the callback does and whether authorization is needed.

### Exercise 9. Boolean Operator

~~~java
boolean show = "public".equals(input);
~~~

**Question:** Should `show` be treated equivalently to an arbitrary user-entered string?

**Answer:** No. This is a Boolean result from a comparison involving source data, not a string carrying raw input syntax. Value types and sinks must be modeled.

### Exercise 10. Short-Circuit

~~~java
boolean result = enabled && "run".equals(input);
~~~

**Question:** When `enabled == false`, is the right-hand side evaluated?

**Answer:** No. Java uses short-circuit evaluation; the CFG must model evaluation paths accurately.

### Exercise 11. Loop Condition

~~~java
int count = 0;
while (count < input && count < 3) count++;
return count;
~~~

**Question:** Why does `count` depend on `input` even though it only adds constant `1`?

**Answer:** `input` determines the **number of iterations**; the number of increments determines the final result.

### Exercise 12. Choosing Analysis by Goal

**Question:** Does a rule checking for HTTP parameters concatenated into SQL within the same method always need whole-program implicit-flow analysis?

**Answer:** No. Explicit-taint analysis with accurate source/sink models usually suffices to detect string-concatenation paths. Implicit flow matters more when action selection, privilege conditions, or branch-based leaks are the target property.

## 23. Key Takeaways

**Explicit flow** transmits information through assignments, expressions, parameters, returns, and heaps. **Implicit flow** transmits influence through branch selection, return paths, loops, exceptions, or callback triggers. An analyzer traversing only data-dependence edges can miss control influence, while an analyzer tainting every control-dependence edge can over-report.

Input influence **does not automatically mean a vulnerability**. Client data inserted into SQL syntax differs from a client selecting between two constants; leaking one secret bit differs from permitting administrative actions on self-asserted claims. Reaching a conclusion requires cross-checking **trust boundaries, risk categories, CFGs, control dependence, path feasibility, value domains, source/sink/authorization models, and tool limitations**.

When reading a Java finding in the IDE, build, or CI, ask: **"Did the external value flow directly to the sink, or did it only decide a branch or action? Does the analyzer track that dependency type and have matching risk evidence?"** That is how you recognize both false positives and missed threats in untrusted-data analysis.
