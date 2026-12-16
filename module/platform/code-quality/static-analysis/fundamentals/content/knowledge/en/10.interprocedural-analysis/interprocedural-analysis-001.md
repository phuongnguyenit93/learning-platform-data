# Distinguishing Intraprocedural Information from Information Passed Across Calls

In the **Interprocedural Analysis** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, the central question is: **what does an analyzer know when looking at only a single method, and what additional information is needed when the program calls into other methods?**

Java static analysis does more than match syntactic patterns in source code or bytecode. Warnings such as `NullPointerException`, resource leaks, missing input validation, or SQL injection often depend on **values passed across one or more calls**. Reasoning accurately requires understanding control flow, data flow, abstract representations, how calls are bound to target methods, and the limitations of the tool.

This lesson helps you read warnings, distinguish *true positives* from *false positives*, and understand why analysis with different JDKs, classpaths, and configurations across IDE, build, and CI can differ. The goal is not to immediately write a complete analyzer, but to grasp **the boundary between intraprocedural information and information propagated across calls**.

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish **intraprocedural analysis** from **interprocedural analysis**.
2. Identify information flowing via **actual arguments → formal parameters → return value**, as well as other channels such as **shared objects, fields, static state, and exceptions**.
3. Distinguish a **single method's control-flow graph** from a **call graph** and an interprocedural control-flow model.
4. Understand how a **method summary** represents input–output relations and side effects without re-analyzing the entire method body at every call site.
5. Explain why **dynamic dispatch, aliasing, context sensitivity, and recursion** affect both precision and cost.
6. Trace a Java issue across multiple methods and evaluate the confidence level of a warning.

## 2. Why Is Analyzing a Single Method Limited?

Consider this code snippet:

~~~java
class InvoiceService {
    static int adjust(int amount) {
        return Math.max(0, amount);
    }

    static void process(int requestedAmount) {
        int finalAmount = adjust(requestedAmount);
        if (finalAmount < 0) {
            System.out.println("negative amount");
        }
    }
}
~~~

If we analyze **only** the body of `process` without having a contract for `adjust`, we can observe:

- `requestedAmount` is an input parameter whose concrete value is unknown.
- `adjust(requestedAmount)` is a call; `finalAmount` receives the **return value** from that call.
- The condition `finalAmount < 0` appears after the call.

However, from the CFG of `process` alone, the analyzer **does not automatically know** that `adjust` always returns a non-negative value. To conclude that the `finalAmount < 0` branch is infeasible, the analyzer needs one of the following sources of evidence:

- Analyzing the body of method `adjust`;
- A precomputed **summary** of `adjust`, such as **`return >= 0`** for all `int` inputs;
- A contract/annotation/library model that is accurate and sufficiently expressive.

Without evidence, a conservative analyzer may keep the possibility that `finalAmount < 0`. This is an **information boundary limitation at the call boundary**, not necessarily a bug in the intraprocedural CFG algorithm.

### 2.1. A Method Is Not a Standalone Program

In Java source code, we have method declarations, calls, receivers, arguments, and exceptions. When analyzing one method at a time, a call can initially be modeled as a "black box": it takes inputs, may return a result, mutate state, or throw an exception.

**Intraprocedural analysis** can reason deeply inside the chosen box, but if it ignores the internals of other boxes, it must make **assumptions** about unknown effects. A method can still be analyzed accurately against a contract; it is not strictly necessary to inline the full body of every callee.

## 3. How Do Intraprocedural and Interprocedural Differ?

| Criterion | Intraprocedural | Interprocedural |
|---|---|---|
| Primary scope | One method/constructor or specific code region | Multiple methods and call/return relationships |
| Control paths | CFG inside a single method | CFG plus call, return, and exception edges (or an equivalent summary-based method) |
| Sources of facts | Parameters, locals, field reads/writes, expressions in the body | Additional facts from callers, callees, and transitively related methods |
| Return values from calls | May be unknown or use an existing summary | Can be inferred from the target method's body/summaries |
| Side effects | Requires an approximate model for calls | Can track effects across methods |
| Precision and cost | Usually easier to isolate, faster | Can be more precise, but increases time, memory, and call graph requirements |
| Example question | "Has `x` definitely been assigned in this method?" | "Does a request value reach JDBC through controller → service → DAO?" |

Do not equate **interprocedural** with "always analyzes the whole program and is always precise." One tool may use **cheap summaries**, or expand calls only within a small scope; another tool may analyze interprocedurally without distinguishing call contexts. Precision depends on configuration and modeling.

## 4. Types of Information *Inside a Method*

Take an example:

~~~java
static int calculate(int raw) {
    int normalized = Math.max(0, raw);
    int doubled = normalized * 2;

    if (doubled > 100) {
        return 100;
    }
    return doubled;
}
~~~

Given a CFG and an appropriate abstract domain, intraprocedural analysis can determine:

1. **Input values at the assumption level:** `raw` has type `int`, though without caller information it can be any valid integer.
2. **Variable definitions and uses:** `normalized` is assigned before being read; `doubled` is computed from `normalized`.
3. **Value range information:** by the semantics of `Math.max(0, raw)`, `normalized >= 0`; this requires modeling the library call or knowing its summary to infer.
4. **Control flow:** `return 100` executes only if `doubled > 100`; the other branch returns `doubled`.
5. **Exception information:** primitive integer operations here do not throw checked exceptions; however, when other methods are called or objects are accessed, corresponding exception paths must be considered.

An important point: even when limiting the **analysis scope** to a single method, we may still need **library call models** such as `Math.max`. The boundary of the analysis technique and the boundary of data do not completely coincide.

### 4.1. Input Information May Be Unknown

Example:

~~~java
static boolean eligible(String userId) {
    return userId != null && !userId.isBlank();
}
~~~

When analyzing `eligible` in isolation:

- `userId` may or may not be `null`, unless a contract states otherwise.
- On the `userId != null` branch, calling `isBlank()` is null-safe.
- The return value depends on the input; the analyzer **cannot** assert on its own that the method always returns `true` or always returns `false`.

This is precisely the **relational** information between parameters and results that a method summary can retain for reuse at call sites.

## 5. The Caller → Callee → Caller Boundary

In a call:

~~~java
int answer = compute(requested);
~~~

- **Caller** is the method containing the call `compute(requested)`.
- **Call site** is the specific location of the call inside the caller.
- **Actual argument** is the expression `requested` at the call site.
- **Callee** is the selected method or the set of methods that may be invoked.
- **Formal parameter** is the parameter declared in the callee.
- **Return value** is the value the callee passes back to the call expression, if the call completes normally and is not `void`.
- **Call continuation** is the point in the caller where execution resumes after the call, if a normal return path exists.

Illustrative diagram:

~~~mermaid
flowchart TD
    A["Caller: requested = ..."] --> B["Call site: compute(requested)"]
    B --> C["Callee entry: formal parameter n = actual requested"]
    C --> D["Callee body: computation on n"]
    D --> E["Callee return: result"]
    E --> F["Caller continuation: answer receives result"]
    F --> G["Subsequent statements"]
~~~

The path above illustrates only **normal completion**. If the callee throws an exception, control may jump to a matching `catch` in the caller or propagate further outward, rather than reaching `answer = ...`.

### 5.1. Which Facts Must Cross the Boundary?

An interprocedural analyzer needs to consider the following kinds of information:

| Channel | Propagation direction | Example | Key point to remember |
|---|---|---|---|
| **Arguments → parameters** | Caller → callee | `validate(name)` | Bind the state of the actual argument to the corresponding formal parameter |
| **Receiver / `this`** | Caller → callee | `service.execute()` | The state and dynamic type of the receiver affect dispatch and fields |
| **Return value** | Callee → caller | `String s = normalize(raw)` | Cannot infer the result without the body or a summary |
| **Exceptions** | Callee → caller/handler | `parseInt(text)` may throw `NumberFormatException` | Caller statements after the call might not execute |
| **Heap side effects** | Callee → caller state | `user.setActive(true)` | Shared objects may be mutated |
| **Global/static state** | Bidirectional depending on operation | `Settings.mode = ...` | Not only the return value affects the caller |
| **Resource effects** | Bidirectional, per object | `socket.close()` | Open/closed state can span multiple calls |

**Never assume a call only modifies the variable on the left-hand side of an assignment.** It can mutate the receiver object, argument objects, static fields, or raise exceptions.

## 6. First Example: Propagating Nullness State Across a Call

Consider the program:

~~~java
class NameChecks {
    static String requireName(String input) {
        if (input == null) {
            throw new IllegalArgumentException("name is required");
        }
        return input;
    }

    static int length(String candidate) {
        String name = requireName(candidate);
        return name.length();
    }
}
~~~

**Analyzing `length` alone**, without knowing the contract of `requireName`, may treat the return value as `MAYBE_NULL` and warn at `name.length()`.

**Interprocedural analysis** looking into `requireName` sees:

- On the `input == null` path, the callee **throws an exception** and does not return normally.
- On the `input != null` path, the callee returns `input` itself, so the result is **non-null**.
- At the call site in `length`, if the call returns normally, `name` is `NON_NULL`.
- Therefore, `name.length()` cannot cause a `NullPointerException` due to `name` itself being null along that normal return path.

This information can be summarized as a contract:

~~~text
requireName(input):
    normal return:
        result == input
        result != null
    exceptional exit:
        may throw IllegalArgumentException when input == null
~~~

This is an **illustrative summary**, not the standard syntax of any specific tool. If an analyzer does not model exceptional paths, it may both report a false positive at `name.length()` and miss the abnormal control-flow path.

### 6.1. Conditional Facts Are Not Assignments

The statement `return input;` in the callee does not turn every argument into non-null. It is the guard `if (input == null) throw ...` that guarantees **every normal return** satisfies `input != null`.

A good summary should preserve **conditional facts**. Recording only "the method returns a `String`" loses crucial nullness information.

## 7. Second Example: Java Passes Arguments by Value, Yet Objects Can Mutate

Java **passes parameters by value** (*pass-by-value*), even when a parameter type is an object reference. The callee receives **a copy of the reference value**, not a "directly reassignable reference variable" in the caller.

### 7.1. Reassigning a Parameter Variable Does Not Change the Caller's Variable

~~~java
class ReassignDemo {
    static void replace(StringBuilder builder) {
        builder = new StringBuilder("new");
    }

    public static void main(String[] args) {
        StringBuilder original = new StringBuilder("old");
        replace(original);
        System.out.println(original); // old
    }
}
~~~

The callee assigns a new reference to the **local parameter variable** `builder`. The variable `original` in the caller still refers to the original object.

### 7.2. Mutating an Object Through a Parameter Affects the Caller

~~~java
class MutationDemo {
    static void appendTag(StringBuilder builder) {
        builder.append("-tag");
    }

    public static void main(String[] args) {
        StringBuilder text = new StringBuilder("old");
        appendTag(text);
        System.out.println(text); // old-tag
    }
}
~~~

Here the callee does not reassign the caller's variable, but it **mutated the state of the object** that the caller also references. An interprocedural analyzer must track **heap effects** and **aliasing**—two references potentially pointing to the same object.

### 7.3. Classification Table of Effects Through Parameters

| Action in callee | Observable by caller? | Reason |
|---|---|---|
| `primitiveParam = 10;` | Does not automatically change caller's primitive variable | Parameter receives a copy of the value |
| `objectParam = new X();` | Does not automatically change caller's reference variable | Local parameter variable is reassigned |
| `objectParam.field = 10;` | Possibly | Shared object may be mutated |
| `arrayParam[0] = 10;` | Possibly | An array is an object and its element is written |
| `SomeClass.staticField = 10;` | Possibly | Mutates shared static state |
| `return objectParam;` | Yes | Caller receives a reference to the same object, unless reassigned elsewhere |
| `throw new RuntimeException();` | Yes | Control does not continue along the normal return path |

The word "possibly" in the table means the caller observes the effect only if **that same object/state** remains reachable and is not overwritten by another operation. In multithreaded Java, memory model rules and synchronization must also be considered.

## 8. Runnable Comprehensive Java Example: Inputs, Returns, and Heap Effects

The following code demonstrates both **actual–formal binding** and **side effects**:

~~~java
public class MethodBoundaryDemo {
    static final class Account {
        private int balance;

        Account(int balance) {
            this.balance = balance;
        }

        int balance() {
            return balance;
        }
    }

    static int clampAmount(int requested) {
        return Math.max(0, requested);
    }

    static int deposit(Account account, int requested) {
        int amount = clampAmount(requested);
        account.balance += amount; // heap mutation, observable by caller
        return amount;             // separate return value
    }

    static void replaceLocal(Account account) {
        account = new Account(999); // only changes the copied reference
    }

    public static void main(String[] args) {
        Account account = new Account(10);
        int deposited = deposit(account, -5);
        replaceLocal(account);

        System.out.println("deposited=" + deposited);
        System.out.println("balance=" + account.balance());
    }
}
~~~

Run with JDK 11+:

~~~bash
javac MethodBoundaryDemo.java
java MethodBoundaryDemo
~~~

Expected output:

~~~text
deposited=0
balance=10
~~~

When analyzing:

1. `main` creates an `Account` with `balance == 10`.
2. `deposit(account, -5)` passes the `account` reference and `-5` across the call site.
3. `deposit` calls `clampAmount(-5)` and receives `0`.
4. `account.balance += 0` is a **heap write**; the effect is visible to the caller, though in this example the value remains unchanged.
5. `return amount` passes `0` back to `deposited`.
6. `replaceLocal(account)` reassigns the local parameter; the caller still holds the original reference.

An analyzer that tracks only **return values** may miss the `balance` update when `requested` is positive. Conversely, an analyzer that treats `account = new Account(999)` as changing the caller's variable mismodels Java semantics.

## 9. Call Graph and Interprocedural Control-Flow Graph

A **call graph** is a directed graph representing **calls that may occur** between methods or between call sites and target methods. An architectural example:

~~~java
class Controller {
    private final Service service = new Service();

    void handle(String input) {
        service.process(input);
    }
}

class Service {
    private final Repository repository = new Repository();

    void process(String input) {
        repository.save(input);
    }
}

class Repository {
    void save(String value) {
        // illustrative data persistence
    }
}
~~~

Simple call graph:

~~~mermaid
flowchart LR
    C["Controller.handle"] --> S["Service.process"]
    S --> R["Repository.save"]
~~~

However, **a call graph is not yet an interprocedural CFG**. A call graph only shows which method **may call** which method; it typically does not retain every statement inside a method, every branch, or exact return points to specific call sites.

### 9.1. Three Representation Layers to Distinguish

| Representation | Units | Question answered |
|---|---|---|
| **AST / bytecode IR** | Syntax/instructions or intermediate values | What expressions and operations exist in the code? |
| **Intraprocedural CFG** | Basic blocks/statements and control edges within one method | Can execution reach point B from point A inside this method? |
| **Call graph** | Methods/call sites and possible target methods | Which methods can this call enter? |
| **Interprocedural CFG (ICFG)** | Control nodes/edges across multiple methods, linking call/return/exception | Where can execution flow from a call site through a callee and back? |
| **Interprocedural data-flow graph** | Def–use relations, parameter–argument, return, heap/field, and sometimes control | Across which boundaries can a value or property propagate? |

An ICFG typically adds a **call edge** to the callee's entry and a **return edge** from the callee's exit back to the caller's continuation. For exceptions, there are also edges to appropriate handlers or abnormal exits.

### 9.2. Do Not Mismatch Returns Between Two Call Sites

~~~java
int a = helper(1); // site A
int b = helper(2); // site B
~~~

If the graph allows **the result of a call from site A** to freely return to **the continuation of site B**, the analyzer can construct impossible call/return paths. One solution is using an abstract call stack, matched call/return pairs, or algorithms for valid interprocedural paths.

The **matched call/return path** property is the essential difference between "stitching all methods into an ordinary graph" and semantically meaningful interprocedural analysis.

## 10. Method Summary: Condensed Information Crossing Calls

A **method summary** encodes a callee's effect on the caller's state. It enables reusing analysis results instead of stepping through every line of the callee at every call site.

A summary may describe:

- **Inputs:** formal parameters, receiver, relevant field/heap state, type/nullness/taint assumptions.
- **Normal outputs:** return value, relation between return and arguments, conditions that hold only on normal return.
- **Side effects:** which fields/arrays/objects may be read/written, which resources may be opened/closed.
- **Abnormal exits:** which exception types may be thrown or what conditions must hold to avoid exceptions.
- **Security:** whether a taint source propagates to the return value, another parameter, heap state, or a sink.

Examples of **illustrative** summaries:

~~~text
identity(x):
    return == x
    return.taint <- x.taint
    effects: none

requireNonNull(x):
    normal return implies x != null
    return == x
    exceptional exit if x == null

updateBalance(account, delta):
    mayWrite(account.balance)
    newBalance depends on oldBalance and delta
~~~

There is no **universal standard summary syntax** across all tools. Some tools synthesize summaries automatically; others use annotations, library model files, API rules, or on-demand call-site analysis.

### 10.1. Summaries Should Preserve Relations, Not Just a Single Output Label

Look at:

~~~java
static String identity(String text) {
    return text;
}
~~~

A coarse summary "`identity` returns `MAYBE_NULL`" can cause a false warning in the caller:

~~~java
String known = identity("fixed");
System.out.println(known.length()); // null-safe
~~~

A **relational** summary stating "return is the same value as argument" allows inferring the result from **the state at each call site**:

- For `identity("fixed")`, the result is `NON_NULL`.
- For `identity(maybeNull)`, the result may be `MAYBE_NULL`.

Similarly for taint: `identity` **neither introduces taint** nor **sanitizes taint**. The return state depends on the incoming argument's state.

## 11. Context Sensitivity: Same Method, Multiple Contexts

**Context sensitivity** is the degree to which an analyzer distinguishes different call sites of **the same method**. Merging all calls into one state can retain more possibilities than actually occur at a given call site.

~~~java
class Labels {
    static String passThrough(String input) {
        return input;
    }

    static void demo(String maybeNull) {
        String fixed = passThrough("ok");
        String unknown = passThrough(maybeNull);

        System.out.println(fixed.length());
        // unknown.length() may throw NullPointerException
    }
}
~~~

### 11.1. Context-Insensitive

A **context-insensitive** analysis may join the state of parameter `input` across both call sites:

~~~text
Site 1: input = NON_NULL
Site 2: input = MAYBE_NULL
Join:   input = MAYBE_NULL
~~~

If the tool retains only a single shared return state `MAYBE_NULL` without a relational summary, it may report a false positive at `fixed.length()`.

### 11.2. Context-Sensitive or Parameterized Summaries

An analysis that distinguishes call sites, or applies a relational summary `return == input` separately at each call site, can yield:

~~~text
Site 1 -> result NON_NULL
Site 2 -> result MAYBE_NULL
~~~

Common ways to construct context:

| Strategy | Idea | Trade-off |
|---|---|---|
| **Context-insensitive** | Merge all calls to a method | Faster, prone to mixing unrelated facts |
| **Call-site sensitivity** | Distinguish by the last one or few call sites | Higher precision; increases state count |
| **Object sensitivity** | Distinguish by receiver/allocation object context | Effective for OOP; cost can be large |
| **Parameterized summary** | Describe input–output relations reusable across callers | Strong reuse when the relational domain is expressive enough |
| **Flow/path sensitivity** | Track statement order and certain path conditions | Orthogonal axis to context sensitivity; also increases cost |

Do not treat "context-sensitive" as synonymous with "path-sensitive." **Context** distinguishes different calls; **path** distinguishes conditional paths within the same context.

## 12. Dynamic Dispatch: One Call May Have Multiple Callees

In object-oriented Java, an instance call resolves to a declaration based on **static type**, but the actual implementation executed may depend on the receiver's **runtime type**.

~~~java
interface Formatter {
    String format(String source);
}

class PlainFormatter implements Formatter {
    public String format(String source) {
        return source;
    }
}

class FixedFormatter implements Formatter {
    public String format(String source) {
        return "fixed";
    }
}

class Example {
    static String apply(Formatter formatter, String value) {
        return formatter.format(value);
    }
}
~~~

When analyzing `apply`, if the concrete class of `formatter` is unknown, the target set may include `PlainFormatter.format` and `FixedFormatter.format` (or other implementations in the application). The two targets have **different data summaries**:

- `PlainFormatter.format`: return depends on input, may preserve taint.
- `FixedFormatter.format`: return is a constant string, independent of input in this example.

A conservative analyzer must consider possible targets and join their effects appropriately. Picking only one "most common" implementation can miss bugs.

### 12.1. Overload, Override, Reflection

Separate these clearly:

- **Overload:** the compiler selects the signature from the static types of arguments and Java rules. Two calls with the same name may target different methods.
- **Override/dynamic dispatch:** once a method is statically selected, runtime may execute an overriding implementation based on the receiver object's class.
- **Reflection, proxies, dependency injection:** can make the target set hard to determine; incomplete modeling can cause missing edges or overly broad edges in the call graph.
- **Method references and lambdas:** can create indirect calls via functional interfaces; tools must model the corresponding linkage mechanism.

In JVM bytecode, instructions such as `invokestatic`, `invokevirtual`, `invokeinterface`, `invokespecial`, and `invokedynamic` reflect different invocation mechanisms. Never equate **one bytecode call instruction** with **a single statically known callee**.

## 13. Java Security Example: Data Flowing Through Controller → Service → DAO

In a web application, a user-controlled string can traverse multiple layers before reaching a JDBC API. Consider a minimal model where `userControlledName` is **assumed** to be untrusted data supplied by a caller:

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;

class UserRepository {
    void search(Connection connection, String name) throws SQLException {
        String sql =
            "SELECT id FROM users WHERE name = '" + name + "'";

        try (Statement statement = connection.createStatement()) {
            try (var rows = statement.executeQuery(sql)) {
                while (rows.next()) {
                    System.out.println(rows.getLong(1));
                }
            }
        }
    }
}

class UserService {
    private final UserRepository repository = new UserRepository();

    void searchUser(Connection connection, String rawName)
            throws SQLException {
        String trimmed = rawName.trim();
        repository.search(connection, trimmed);
    }
}

class UserController {
    private final UserService service = new UserService();

    void handle(Connection connection, String userControlledName)
            throws SQLException {
        service.searchUser(connection, userControlledName);
    }
}
~~~

Assume the caller passes a non-null string that may contain user-chosen SQL characters. Here, `trim()` removes leading/trailing whitespace and does **not** make the data safe for SQL concatenation.

### 13.1. Data Paths to Track

~~~mermaid
flowchart TD
    A["Source: userControlledName (untrusted)"] --> B["Controller.handle: actual argument"]
    B --> C["Service.searchUser: formal rawName"]
    C --> D["trim() -> trimmed (still tainted)"]
    D --> E["Repository.search: formal name"]
    E --> F["SQL concatenation: sql"]
    F --> G["JDBC Statement.executeQuery(sql)"]
~~~

Distinguish here:

1. **Interprocedural control flow:** `handle` calls `searchUser`, and `searchUser` calls `search`.
2. **Data flow through parameters:** `userControlledName → rawName → trimmed → name`.
3. **Taint propagation across transformations:** `trim` does not remove the influence of the original value.
4. **Actual sink:** `java.sql.Statement.executeQuery(String)` receives the complete SQL string.
5. **Exceptional paths:** `SQLException` may propagate back to the caller; the possibility of an exception does not automatically eliminate risk on the path to the sink.

A rule inspecting only `UserRepository.search` knows that **concatenating parameter `name` into SQL is dangerous when the parameter is untrusted**, but cannot prove the application's source of that parameter. An interprocedural analyzer using call graphs/summaries can connect data from the request entry point to the sink.

**The variable name `userControlledName` is not what proves taint.** In real applications, one must verify the framework, input ingestion points, annotations, or caller API contracts. This is necessary for a security warning to be meaningful.

### 13.2. Fixing the Boundary Between Data and SQL

Use `PreparedStatement` with placeholders for **values**, instead of concatenating directly into SQL syntax:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

class SafeUserRepository {
    void search(Connection connection, String name) throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setString(1, name);

            try (var rows = ps.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getLong(1));
                }
            }
        }
    }
}
~~~

Now `name` is bound as **data** via `setString`. If dynamic table/column names or structural SQL parts are needed, `?` placeholders do not replace SQL identifiers directly; an allowlist of permitted structural values must be designed. Calling `prepareStatement` does not itself guarantee safety if the SQL string **already** had untrusted data concatenated into its structure beforehand.

### 13.3. How Does a Security Summary Help?

Conceptually, the two methods have distinct summaries:

~~~text
UserService.searchUser(rawName):
    taint(rawName) -> taint(trimmed)
    forwards trimmed to UserRepository.search(name)

UserRepository.search(name):
    if taint(name):
        may flow into argument of Statement.executeQuery(String)
    effects: JDBC query; may throw SQLException
~~~

An analyzer can use these summaries to link call sites without necessarily re-expanding the entire method body on every call. However, **resolving the right receiver/call target** remains essential if the application has multiple repository implementations or uses dependency injection.

## 14. Organizing Interprocedural Analysis

No single strategy fits every project. Common approaches include:

### 14.1. Expanding the Callee Body at the Call Site (*Analysis Inlining*)

For simple calls, an analyzer can incorporate the callee's effects at the call site. This is intuitive, but **cost and path count grow rapidly** when the call graph is large or involves recursion, polymorphism, or many call sites.

### 14.2. Summary-Based Analysis

Analyze a method once or per context, store its summary, and apply that summary at call sites. This saves work when there are many callers, though overly coarse summaries can lose relational information.

### 14.3. Top-Down and Bottom-Up

- **Top-down:** start from entry points/callers, propagate input contexts down into callees, and infer effects on the way back.
- **Bottom-up:** infer summaries from callees first, then apply them in callers.
- **Hybrid:** many tools compute bottom-up summaries and specialize top-down with caller context when needed.

**Top-down/bottom-up is not identical to forward/backward data flow.** A taint problem can propagate facts forward within each method while computing summaries bottom-up; backward slicing can likewise use precomputed summaries.

### 14.4. Recursion and Cycles in the Call Graph

~~~java
static int sumDown(int n) {
    if (n <= 0) {
        return 0;
    }
    return n + sumDown(n - 1);
}
~~~

The callee of `sumDown` can be **itself**. Unboundedly expanding the method body at the call site would never terminate. Typically, we must **solve cyclic summary equations** using **fixed-point iteration** over an appropriate abstract domain. In infinite domains, widening may be needed to force convergence, and narrowing to recover precision when justified.

Call graphs can also form cycles without direct self-calls: `A → B → A`. Strongly connected components (*SCCs*) provide a way to organize solving mutually recursive relationships.

## 15. Where Can Interprocedural Analysis Go Wrong?

The following causes affect both functional bug detection and security finding detection:

| Omission or approximation | Possible consequence | How to review |
|---|---|---|
| Unknown callee return | Reports `MAYBE_NULL` even when return is always non-null; or misses an erroneous value | Inspect body/summary and normal return conditions |
| Ignoring heap writes/aliasing | Misses objects mutated through parameters | Points-to/heap abstraction and field/array models |
| Merging all call sites | Mixes clean and untrusted data | Context sensitivity or relational summaries |
| Overly broad call graph | Adds infeasible call targets/data paths | Improve points-to, type info, dispatch conditions |
| Missing call graph edges | Misses target methods, callbacks, proxies, or reflection | Framework models and dynamic call paths |
| Ignoring exceptions | Normal return paths assumed wrongly; misses resource leaks | Exceptional CFG and exception summaries |
| Overly optimistic library summaries | Misses real bugs (*false negatives*) | Accurate library contracts and version alignment |
| Overly conservative library summaries | Warns at many safe sites (*false positives*) | Refine summaries using evidence |
| Missing matching classpath/JDK | Fails to resolve symbols, overloads, or overrides | Align analysis environment with build |
| Ignoring concurrency and shared state | Wrong assumptions about ordering and values across threads | Concurrency/happens-before models if rules require |

**Do not equate "there is a path in the call graph" with "the method definitely executes."** A call graph typically represents a set of **possible targets**, while feasibility of a path depends on conditions, values, and program semantics.

## 16. Reading Warnings: Identifying the Crossed Boundary

Suppose a tool produces an illustrative finding:

~~~text
POTENTIAL_SQL_INJECTION
Controller.handle -> Service.searchUser -> Repository.search
Source: untrusted parameter userControlledName
Propagation:
    handle argument -> searchUser.rawName
    rawName.trim() -> trimmed
    search call argument -> Repository.search.name
    SQL concatenation -> sql
Sink: java.sql.Statement.executeQuery(java.lang.String)
~~~

How to evaluate such a warning:

1. **Source:** does the data genuinely come from an HTTP request, file, environment, or untrusted API? Is there an annotation/contract confirming it?
2. **Call edges:** was every call resolved to the right callee? Could overloading, overriding, dependency injection, or reflection change the target?
3. **Actual → formal mappings:** is it the right variable/argument at each call site? Was an unrelated value mixed in by context-insensitive analysis?
4. **Return/heap/exception:** does a return value or side effect change state? Is an erroneous path blocked by an early `throw` or `return`?
5. **Data transformations:** which operations actually neutralize risk versus merely reformatting? `trim()` is not a SQL injection sanitizer.
6. **Sink:** which exact JDBC API and overload is called? Is data bound as a parameter or concatenated into SQL syntax?
7. **Feasibility:** can the conditions along the data path hold simultaneously? An interprocedural graph path is not automatically a feasible runtime execution path.
8. **Remediation:** if risk is confirmed, fix at the proper place (e.g., parameterize SQL); if it is a *false positive*, document the reason, refine the rule/summary, or apply a narrow suppression rather than disabling checks wholesale.

If facts about a callee are incomplete, the appropriate conclusion may be **"undetermined."** A quality tool should expose assumptions and limitations rather than presenting a speculative path as an established fact.

## 17. Java Source vs. Bytecode: Are Call Boundaries the Same?

Semantically, **values and side effects still cross method boundaries** whether the input is `.java` source or `.class` bytecode. However, available information differs:

- **`.java` source:** the AST represents method invocations, receivers, actual arguments, returns, and method declarations; with a semantic model, symbols and types can be resolved. Source positions are convenient for reporting warnings to developers.
- **`.class`/`.jar` bytecode:** calls appear as JVM instructions, operand stack operations, and descriptors; method identification relies on linkage info and dispatch analysis. Local slots and the operand stack may not preserve the exact structure of source variables and expressions.
- **Generics and lambdas:** compilers may use erasure, bridge methods, or linkage forms such as `invokedynamic`. A bytecode data path may pass through synthetic nodes/calls that do not appear directly as developer-written source methods.
- **Libraries without source:** bytecode tools can analyze `.class` files when present; source-based tools still require classpath/binary signatures and appropriate summaries.

Thus, a tool reporting "data flows through `method X`" may correspond to a source-level chain, a sequence of bytecode instructions, or an inferred summary. Read the **representation level** that the tool actually operates on.

## 18. Integrating into IDE, Build, and CI

A practical workflow for Java interprocedural rules:

1. **Define the question:** checking nullable return values, resource tracking, or source-to-sink taint? Do you need locals, returns, heap state, or exceptions?
2. **Choose the analysis boundary:** is intraprocedural enough? If the rule depends on caller/callee interaction, summaries or interprocedural analysis are needed; if reflection/framework tracing is needed, identify required extra models.
3. **Prepare rule test cases:** one true bug spanning two–three methods, one safe case, one overload/override case, and one differing only by call site to test false positives.
4. **Run in IDE:** prioritize fast feedback; surface when source is incomplete or call graph/classpath is partial.
5. **Run in build:** use matching JDK, language level, dependencies, annotation processors, and configuration. Mismatches here can alter call target sets or resolved symbols.
6. **Reproduce in CI:** track rules, severity, evidence paths, and baselines. Prioritize well-evidenced new warnings; configure time/memory budgets when interprocedural analysis is expensive.
7. **Triage:** inspect actual/formal mappings, returns, heap effects, exception paths, context, and dynamic dispatch before suppressing a warning. When updating summaries or API models, re-run checks to avoid introducing new false negatives.

Java tools such as **Checkstyle, PMD, Error Prone, SpotBugs**, and dedicated security analyzers differ in AST, type, bytecode, and data-flow capabilities depending on version, rule, and configuration. Never assume every tool provides the same level of **interprocedural taint or context sensitivity**.

## 19. Self-Check Exercises

### Exercise 1 — Intraprocedural or Interprocedural Information?

~~~java
static int sanitizeScore(int x) {
    return Math.max(0, x);
}

static void handle(int score) {
    int safe = sanitizeScore(score);
    if (safe < 0) {
        alert();
    }
}
~~~

**Question:** If analyzing only `handle` without the body or a summary of `sanitizeScore`, can we prove the `alert()` branch infeasible? What information must cross the call boundary?

### Exercise 2 — Actual, Formal, and Return

~~~java
static String echo(String text) {
    return text;
}

static void run(String supplied) {
    String result = echo(supplied);
}
~~~

**Question:** Which are the actual argument, formal parameter, and return receiver? Which summary is more accurate: "return is always non-null" or "return preserves the nullness state of the argument"?

### Exercise 3 — Heap and Pass-by-Value

~~~java
static void mutate(int[] data) {
    data[0] = 9;
    data = new int[] {100};
}
~~~

**Question:** After a caller passes a non-empty array, what change can the caller observe? Does reassigning parameter `data` change the caller's reference variable?

### Exercise 4 — Dynamic Dispatch

~~~java
interface Converter {
    String convert(String input);
}

class Passthrough implements Converter {
    public String convert(String input) { return input; }
}

class Constant implements Converter {
    public String convert(String input) { return "safe"; }
}

static String run(Converter converter, String raw) {
    return converter.convert(raw);
}
~~~

**Question:** If the runtime class of `converter` is unknown, can we pick only `Passthrough`'s summary to reason with? Why do context and the call graph matter?

### Exercise 5 — Multi-Method Source-to-Sink

~~~java
static String wrap(String value) {
    return "name='" + value + "'";
}

static void send(Statement st, String raw) throws SQLException {
    st.executeQuery("SELECT * FROM users WHERE " + wrap(raw));
}
~~~

**Question:** If `raw` is untrusted data, describe its propagation path through `wrap` and the JDBC call. Analyzing only `send`, what summary of `wrap` is needed?

### Exercise 6 — Context-Insensitive False Positive

~~~java
static String identity(String s) { return s; }

String one = identity("known");
String two = identity(possiblyNull);
~~~

**Question:** Why can merging all calls to `identity` lose precision at `one`? How do parameterized summaries or call-site-sensitive analysis improve this?

### Exercise 7 — Exceptions and Return Paths

~~~java
static String require(String input) {
    if (input == null) throw new IllegalArgumentException();
    return input;
}
static int check(String x) {
    return require(x).length();
}
~~~

**Question:** Is there any normal return path from `require` where `result` is null? Why can ignoring exception edges produce false warnings?

### Suggested Answers

1. **Insufficient** without a contract or analyzing `sanitizeScore`. A summary stating **return value >= 0** (along with `Math.max` semantics) is needed to rule out `safe < 0`.
2. `supplied` is the **actual**, `text` is the **formal**, and `result` receives the **return**. The relational summary **`return == input`**, propagating the argument's nullness state, is more accurate than "always non-null," which fails when null is passed.
3. The caller can observe **the first element of the original array changing to 9**. The assignment `data = new int[] {...}` only reassigns the **local parameter variable**, leaving the caller's reference unchanged.
4. **Cannot** arbitrarily pick `Passthrough` if `Constant` could also be invoked. All possible runtime targets allowed by types/points-to/call graph must be considered and their effects combined; context helps narrow the receiver type at individual call sites.
5. Taint path: `raw → actual of wrap → formal value → string concatenation → return of wrap → SQL argument of executeQuery(String)`. Appropriate summary: **argument taint propagates to return** (and return forms a SQL string carrying the input). The exact JDBC sink must also be checked.
6. Merging `"known"` and `possiblyNull` into a single formal state can make the shared output `MAYBE_NULL`, causing a false positive at `one`. A summary `return == s` applied per actual argument, or context-sensitive analysis, preserves `one` as `NON_NULL`.
7. **No**: when `input == null`, `require` throws an exception; every normal return satisfies `input != null`. Ignoring exception branches and normal-return conditions can leave the tool assuming the result may be null and falsely warning at `length()`.

## 20. Key Takeaways

- **Intraprocedural information** includes local variable states, conditions, CFG, def–use facts, and computations inside the analyzed method body.
- **Information crossing calls** includes **actual → formal**, **receiver/this**, **return values**, **exceptions**, **heap/field/array writes**, static state, and resource effects.
- **Java passes parameters by value**: reassigning a parameter does not change the caller's variable, but mutating a shared object can affect the caller.
- **Call graphs** identify possible callees; **ICFGs and interprocedural data flow** represent control and values across call/return boundaries. Call/return paths must stay contextually matched.
- **Method summaries** condense input–output relations, side effects, and exceptional paths; relational summaries are generally more precise than fixed return labels.
- **Context sensitivity, dynamic dispatch, recursion, aliasing, and unmodeled libraries** determine both analysis precision and cost.
- When reading warnings, verify **data sources, each call boundary, actual call targets, return/side-effect paths, and sinks** before concluding whether an issue is a real bug or a false positive.

**Core question:** when a variable in a caller receives a value or is affected by a call, **which method produced that fact, which boundaries did it cross, and does the analyzer have sufficient evidence to connect them properly?**
