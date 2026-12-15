# MVEL injection: keeping data separate from evaluated expressions

## 1. What is MVEL injection?

**MVEL (MVFLEX Expression Language)** is an expression language used in the Java ecosystem to read properties, perform arithmetic, evaluate comparisons, invoke logic, and check conditions in applications with flexible configuration or business rules. MVEL can appear directly via the `org.mvel2` library or indirectly inside rule systems, workflows, configurations, or products embedding an expression engine.

**MVEL injection** occurs when untrusted data enters the position of **MVEL expression code**, causing the engine to parse or execute syntax that the data source is not authorized to determine. Two situations must be distinguished:

- **Concatenating input into expression source:** An API intends to accept a value, yet the code appends that value into an MVEL string before calling `MVEL.eval(...)` or `MVEL.compileExpression(...)`.
- **Accepting an entire expression from the caller:** An API only needs a restricted business condition, yet allows users to supply arbitrary MVEL source evaluated under server privileges.

Not every use of MVEL is a vulnerability. An expression created and controlled by the development team can be pre-compiled and executed with separate data variables. Conversely, an expression editable by users can become an **intentional code-execution feature**; in that case, the threat model and execution privileges must be evaluated as an untrusted-code environment, not merely dismissed as "configuration data."

This lesson belongs to the **Expression injection** chapter of the **Injection Prevention** module. Sharing the same root cause as SQL/NoSQL, OS command, LDAP, XPath, template, XSS, or prompt injection, the boundary to preserve is that **untrusted data must never become executable syntax**. Specific protections depend on MVEL syntax and APIs; HTML encoding or SQL escaping cannot protect an expression evaluator.

### After this lesson, readers will be able to

1. Identify where MVEL source is constructed, compiled, cached, and evaluated.
2. Explain the differences between **expression source**, **compiled expression**, and **variable context**.
3. Distinguish **expression injection**, authorization flaws, and running arbitrary rules as a product feature.
4. Write Java code that keeps expressions fixed, validates values, and binds variables instead of concatenating strings.
5. Replace part of dynamic expression needs with enums, rule tables, or restricted DSLs/ASTs.
6. Analyze risks when the context contains privileged objects, when import/method/property access is enabled, and when compiling/evaluating user code.
7. Design tests ensuring input cannot alter the program or execution privileges.

## 2. Three components of an MVEL invocation

An MVEL expression can use values in a **variable context**:

```text
Server-controlled expression source:
    totalCents >= minTotalCents && status == 'PAID'

Variable context:
    totalCents     = 25000
    minTotalCents  = 20000
    status         = "PAID"

Evaluation result:
    true
```

In the example above:

- `totalCents`, `minTotalCents`, and `status` are **variable names appearing in the source**.
- The integers and string are passed as **values** in the context.
- The operators `>=`, `&&`, and comparison `==` belong to the **server-defined program**.
- The result `true` is output data, not proof that any arbitrary expression is safe to evaluate.

MVEL supports many expression forms beyond simple boolean conditions. Exact capabilities depend on version and how the engine is integrated. Certain configurations may permit property access, method calls, object creation expressions, or extended features. Do not treat MVEL as a harmless "string comparator" without examining the context provided to the engine.

### Common APIs in MVEL2

| API or component | Role | Security note |
| --- | --- | --- |
| `MVEL.eval(expression, vars)` | Parses and evaluates an expression string with variables | Dangerous if `expression` comes from an untrusted source. |
| `MVEL.compileExpression(source)` | Compiles source into an executable representation | Compiling is not a safety check; source still determines logic. |
| `MVEL.executeExpression(compiled, vars)` | Executes a compiled expression with variables | Safe against **source injection** when `compiled` is truly server-controlled and variables are not re-evaluated as code. |
| `ParserContext` / parser config | Configures typing, inputs/imports, and expression features | Type options and compilation **are not a security sandbox**. |
| Context/root object | Data and objects accessible to the expression | Passing services, sessions, repositories, or method-rich objects expands the privileges of an untrusted expression. |

**Do not equate valid syntax with valid authorization.** A program that compiles cleanly can still access sensitive data or perform computations outside business intent if the engine and context permit it.

## 3. Trust boundary: from HTTP input to expression evaluator

```mermaid
flowchart TD
    A["Client / DB / queue / rule config"] --> B{"Is input used as MVEL source?"}
    B -->|"Yes: string concat or raw eval"| C["MVEL parser / compiler"]
    C --> D["Expression holds server environment privileges"]
    D --> E["Context objects, methods, data, resources"]
    B -->|"No: schema-backed data"| F["Validate types, enums, permissions"]
    G["Fixed or approved DSL expression"] --> H["Evaluate with minimal context"]
    F --> H
    H --> I["Output/authorization/resource limits"]
```

Sources that should not be implicitly trusted:

- HTTP query/body/path/header; configurations edited by customers or business admins.
- Rules or expressions retrieved from databases, caches, JSON/YAML files, Excel sheets, or queues.
- Data from partner APIs, search results, or LLM responses.
- Values stored earlier and later concatenated into an expression in a subsequent processing step (*second-order injection*).
- Templates or scripts loaded from files users have permission to upload/replace.

**"Already in the database" is not a reason to treat a source as trusted.** You must trace **who has permission to create and modify** that string, the approval workflow, and how it is consumed at the evaluator.

An ordinary data string can be harmless in one context yet become code at an MVEL sink. For instance, the string `"totalCents >= 100"` is just text if stored in a notes field; it becomes a condition when the application calls `MVEL.eval(noteText, vars)`.

## 4. Anti-pattern: concatenating data into source before evaluation

### 4.1. Splicing a client numeric threshold into a condition

Suppose the backend only wants to check whether an order total is greater than or equal to a caller-chosen threshold:

```java
import java.util.Map;
import org.mvel2.MVEL;

public boolean unsafeCheck(
        String rawThreshold,
        int totalCents
) {
    // UNSAFE: rawThreshold is parsed as MVEL syntax.
    String expr = "totalCents >= " + rawThreshold;
    Object result = MVEL.eval(
        expr,
        Map.of("totalCents", totalCents)
    );
    return Boolean.TRUE.equals(result);
}
```

A valid input is `"10000"`, producing `totalCents >= 10000`. But if the string `"0 || true"` is sent, the resulting expression becomes:

```text
totalCents >= 0 || true
```

Here the caller injected a **logical operator** into the source, making the result evaluate to true regardless of order total. This example illustrates **condition tampering** on synthetic data, without requiring OS command execution. Actual risk also depends on the source, permissions, and MVEL integration configuration.

The flaw is not that the numeric string was "unescaped" under some general rule. The flaw is that **a business value was compiled into an expression**. Fix it by parsing into a number, checking the range, and then binding the value or comparing directly in Java.

### 4.2. API accepting an entire rule expression

```java
// UNSAFE if the contract only allows selecting a condition type.
String rule = request.getParameter("rule");
Object result = MVEL.eval(rule, variables);
```

If the product only supports "order above threshold," "paid," and "VIP customer," letting callers write full MVEL source grants program control far beyond business needs. Even if only comparisons are expected, the source can invoke expression engine capabilities the API never intended to expose.

If the product **intentionally** allows users to write MVEL rules, this is no longer a simple string concatenation bug; it requires authoring/approval/publishing authorization, restricting language features, and isolating evaluation under an untrusted-code execution model.

### 4.3. Concatenating property names, methods, or paths

```java
// UNSAFE: fieldName can become property/method syntax.
String expr = "order." + fieldName + " == expectedValue";
Object result = MVEL.eval(expr, variables);
```

Value binding does not automatically control **identifiers** or expression fragments. If the application needs to choose between `status` or `totalCents`, it must map from a business enum to **server-defined expressions**, or write Java code directly. Do not take raw property paths from requests merely because they pass an alphanumeric-and-dot regex.

### 4.4. Caching or compiling does not eliminate the vulnerability

```java
// UNSAFE: source is still controlled by the request.
Serializable program = MVEL.compileExpression(rawRule);
Object result = MVEL.executeExpression(program, variables);
```

Switching from `eval` to `compileExpression` and `executeExpression` **does not change the provenance of the source**. Caching compiled expressions only alters performance and storage lifecycle; it does not turn an untrusted source into a trusted one.

Furthermore, compiling arbitrary inputs on every request can lead to **CPU/memory exhaustion**, unbounded cache growth, and expensive expressions even when the application returns no sensitive data.

## 5. Proper fix: fixed expression, validated and bound values

If the business genuinely wants to use MVEL for a fixed condition, pass **values** into the context rather than the source. The example below uses common MVEL2 APIs; exact dependency/version details must be confirmed in the actual project.

```java
import java.io.Serializable;
import java.util.Map;
import java.util.Set;
import org.mvel2.MVEL;

public final class SafeOrderRule {
    private static final String TRUSTED_RULE =
        "totalCents >= minTotalCents && status == 'PAID'";

    // Source is a server-issued constant, not from requests.
    private static final Serializable COMPILED =
        MVEL.compileExpression(TRUSTED_RULE);

    private static final Set<String> ALLOWED_STATUS =
        Set.of("PAID", "PENDING", "CANCELLED");

    public static boolean qualifies(
        String rawMinTotal,
        int totalCents,
        String status
    ) {
        final int minTotalCents;
        try {
            minTotalCents = Integer.parseInt(rawMinTotal);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException("Invalid minimum");
        }

        if (minTotalCents < 0 || minTotalCents > 1_000_000) {
            throw new IllegalArgumentException("Minimum out of range");
        }
        if (totalCents < 0 || status == null
                || !ALLOWED_STATUS.contains(status)) {
            throw new IllegalArgumentException("Invalid order data");
        }

        // Context holds only primitive/immutable data needed by the expression.
        Map<String, Object> vars = Map.of(
            "totalCents", totalCents,
            "minTotalCents", minTotalCents,
            "status", status
        );

        Object result = MVEL.executeExpression(COMPILED, vars);
        return Boolean.TRUE.equals(result);
    }
}
```

**What changed for security?**

1. `TRUSTED_RULE` is a source string **controlled by the programmer**. Neither `rawMinTotal` nor `status` is concatenated into this source.
2. `Integer.parseInt` requires the threshold to be a Java-accepted integer, and then the code checks its **range**. The string `"0 || true"` is rejected before reaching MVEL.
3. `Map.of` keeps the values in context variables; they are not parsed as MVEL source.
4. The context contains only integers and strings—no `request`, repository, security context, service objects, or objects with sensitive methods.
5. The compiled expression never needs fragments, function names, or property paths from the client.
6. Authorization remains an independent step: if the caller is not permitted to query a given tenant's orders, an injection-safe source does not grant or check that permission.

**Limitation of the example:** for a simple comparison, using **direct Java** is usually easier to understand and reduces the attack surface compared to MVEL. The MVEL illustration is useful solely to demonstrate the binding API. Even fixed expression sources must be reviewed and tested according to the semantics of the deployed MVEL version.

### Context variables must not be re-evaluated as code

Binding stays safe only when the engine treats values as data. If program logic reads `ruleText` from the context and calls `MVEL.eval(ruleText, ...)`, the boundary is broken at that **second evaluation**. Therefore, check the **entire data flow**, not just the first call.

## 6. When multiple rules exist: enum and registry instead of raw MVEL

Many products only need a small number of condition types yet bring in MVEL for "extensibility." In such cases, a controlled registry is usually more appropriate.

```java
import java.util.Map;
import java.util.function.Predicate;

public final class OrderChecks {
    public record Order(int totalCents, String status) {}

    private static final Map<String, Predicate<Order>> CHECKS = Map.of(
        "paid", order -> "PAID".equals(order.status()),
        "large", order -> order.totalCents() >= 100_000
    );

    public static boolean evaluate(
        String rawCheck,
        Order order
    ) {
        if (rawCheck == null || order == null
                || order.totalCents() < 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        Predicate<Order> check = CHECKS.get(rawCheck);
        if (check == null) {
            throw new IllegalArgumentException("Unknown check");
        }

        return check.test(order);
    }
}
```

Here:

- Callers choose `"paid"` or `"large"` — **not** writing MVEL source.
- Java predicates are compiled, reviewed, and shipped with the code.
- Roles can be restricted to certain rules; **an allowlist does not replace authorization**.
- With multi-tenant data, database queries and `Order` retrieval must be authorized before the rule runs.
- The `Map` is immutable in this example; no endpoint allows callers to modify the registry.

If rules must vary by configuration, store **parameter values** instead of source. For example, a config record has `minTotalCents=100000`; the backend validates the integer and runs a fixed Java function.

## 7. Restricted DSL/AST for flexible condition requirements

When business logic needs to combine multiple conditions, choose a **data-based expression format** with a small grammar and schema validation instead of accepting arbitrary MVEL source.

Example JSON describing a comparison:

```json
{
  "op": "gte",
  "field": "totalCents",
  "value": 100000
}
```

The server defines that `op` can only be `gte` or `eq`, `field` must be in the allowlist, and `value` must match the type. A simple model in Java 17:

```java
public sealed interface OrderRule
    permits MinimumTotalRule, StatusRule {
    boolean matches(OrderView order);
}

public record OrderView(int totalCents, String status) {}

public record MinimumTotalRule(int threshold)
    implements OrderRule {

    public MinimumTotalRule {
        if (threshold < 0 || threshold > 1_000_000) {
            throw new IllegalArgumentException("Invalid threshold");
        }
    }

    @Override
    public boolean matches(OrderView order) {
        return order.totalCents() >= threshold;
    }
}

public record StatusRule(String expectedStatus)
    implements OrderRule {

    public StatusRule {
        if (!"PAID".equals(expectedStatus)
                && !"PENDING".equals(expectedStatus)) {
            throw new IllegalArgumentException("Invalid status");
        }
    }

    @Override
    public boolean matches(OrderView order) {
        return expectedStatus.equals(order.status());
    }
}
```

**API parser omitted in the example:** HTTP JSON must be parsed into **exactly one** rule type based on permitted enums, rejecting unknown fields and checking types, lengths, and nesting limits. Never add a `RawMvelRule`, `CallMethodRule`, or `ExpressionFromClient` "escape hatch" that evaluates strings dynamically.

A DSL can add `all`/`any` and other operations if genuinely needed, but must bound:

| Surface | Recommended limits |
| --- | --- |
| AST node count | Cap total number of conditions. |
| Depth | Cap nested `all`/`any` and recursion. |
| Readable fields | Field allowlist per role; no arbitrary property paths. |
| Operators | Enum per data type: number, text, boolean, date. |
| Values | Runtime schema with explicit min/max, size, format, and encoding. |
| Methods/functions | Only approved pure functions; no I/O/reflection/constructors by default. |
| Execution cost | Deadline, record count, concurrency, and rate limits. |
| Output | Type check, size limit, encode appropriately for downstream sink. |

**A typed AST is not automatically a sandbox** if the AST still has nodes that arbitrarily invoke methods, access resources, or execute code. Protective strength comes from the **set of allowed operations** and the evaluator executing strictly that set.

## 8. ParserContext, typing, and MVEL "sandboxes": limits to know

MVEL2 provides configuration APIs/`ParserContext` and may support stricter typing modes or input declarations depending on version. These options help catch **programming, type, or variable-name errors**, but must not be marketed as an isolation mechanism for untrusted code.

| Mechanism | What does it help with? | What does it fail to solve? |
| --- | --- | --- |
| Typed input variables | Increases ability to catch type/variable-name errors. | Does not prove the expression cannot access other resources or methods. |
| Strong typing | Reduces certain ambiguous types at compile time. | Not an authorization policy and does not bound I/O or CPU. |
| Pre-compiling source | Checks syntax, prepares execution representation. | Does not distinguish attacker source from trusted source. |
| Omitting sensitive helpers from context | Narrows exposed object graph. | Insufficient if the engine can still access classes/constructors/static APIs/extensions per config. |
| Blocking keywords with regex | May filter a few specific inputs. | Does not guarantee coverage of equivalent syntax, property/method access, aliases, or other versions. |
| Separate ClassLoader | Helps organize/load classes per application. | Not inherently a security boundary against arbitrary code. |
| Timeout | Reduces likelihood of tasks holding slots too long. | Does not prevent side effects before the deadline or out-of-scope access. |

### 8.1. Why can you not just "filter dots" or method names?

Expression languages typically offer multiple ways to express data access, method calls, properties, and operations. Banning only `.`, `new`, `class`, or specific method names can both break legitimate data and miss alternative syntax.

An expression containing only arithmetic operators can also incur heavy computational cost if resource limits are absent, depending on engine capabilities. Keyword blocking **does not prevent DoS**.

### 8.2. Java SecurityManager is not a primary plan

Security for arbitrary MVEL should not rely primarily on Java `SecurityManager`, which has been deprecated and removed from serving as a reliable control on modern JDKs. Use a design that **does not evaluate untrusted sources** whenever possible; if product requirements force executing user-written code, you need a **process/VM/container** boundary suited to the threat model with real OS privileges and quotas.

### 8.3. Check specific versions and integrations

MVEL may appear via another engine (e.g., a rule/workflow platform), accompanied by imports, property handlers, resolvers, root data, or platform-registered helpers. Do not assume the default settings of standalone MVEL2 match how MVEL is embedded inside a specific product.

During review, identify the **exact version**, who creates `ParserContext`, which object types are placed in variables, the classpath and exposed functions/helpers, as well as the privileges of the process running the evaluator.

## 9. Context is part of the attack surface

Suppose an expression is evaluated against a `user` object. If the application places an entire method-bearing service object into the context, the expression's capabilities depend on the APIs the engine allows accessing, not just the intended variable name.

### What should the context NOT contain?

```text
Do not pass into an MVEL context unless genuinely required:

- Full HttpServletRequest / HttpSession
- DataSource, JDBC connections, repositories, or service containers
- Filesystem, network clients, process runners
- Classloaders or reflection-related helpers
- Security tokens, secrets, environment maps
- Administrative objects with write/delete methods
- Data belonging to other tenants or users
```

Instead, build a DTO/Map containing **only the needed data**:

```java
Map<String, Object> vars = Map.of(
    "totalCents", order.totalCents(),
    "status", order.status(),
    "isVerifiedCustomer", verifiedCustomer
);
```

If `order` comes from a database, the backend must verify record access permissions before constructing the context. A valid expression can leak data **if the application placed secret data into the context**. That is an authorization and least-privilege issue, not solely source injection.

### Avoid "arbitrary property querying"

When callers should only filter by `status` and `totalCents`, do not let them pass `fieldPath` like `customer.internalNotes` and splice it into MVEL. Property names are also **structural and data selections**; they require allowlists and field-level permission checks.

## 10. When the product genuinely lets users write MVEL rules

Workflow management or automation products sometimes need a rule language. In that case, make **explicit decisions** on who can write, approve, and run rules, what data rules run on, and which APIs are provided.

### 10.1. Prefer reducing the language before isolating

If the need is only boolean conditions over a few fields, a restricted DSL/AST is more suitable than a general-purpose MVEL interpreter. If the product already lets users write MVEL, consider a migration plan or a mechanism to **compile/validate strictly a subset** enforced by a real parser/semantic checker. A regex or list of banned keywords **is not enough** to prove safety.

### 10.2. Separate evaluation from high-privilege backends

```mermaid
flowchart TD
    A["Rule author submits source"] --> B["Identity/RBAC, review, versioning"]
    B --> C["Job queue + size/rate limits"]
    C --> D["Isolated worker, no secrets"]
    D --> E["Compile rule in isolation"]
    E --> F["Evaluate on authorized DTO"]
    F --> G["Output cap and validation"]
    G --> H["Reclaim worker/process tree/temp files"]
    H --> I["Audit, controlled result"]
```

Layers to implement per the threat model:

- **Identity & lifecycle:** permissions for creating/editing/approving/publishing rules; versioning, audit, and rollback.
- **Isolation:** worker/process separated from backend, low-privilege account, no shared sessions, DB credentials, or cloud metadata.
- **Filesystem/network:** temporary workspace, read-only filesystem where possible, block unnecessary egress/ingress, protect paths to metadata services.
- **CPU/RAM/PID/disk/output:** limit both compile and evaluate; not just HTTP timeouts.
- **Input dataset:** pass authorized DTOs, cap record/field count; do not grant arbitrary DB re-query capability.
- **Classpath/dependency:** use only managed libraries; never let callers load jars, classpath entries, or custom method handlers.
- **Cancellation/cleanup:** tear down process trees, temp files, and queue slots on timeout or error; avoid infinite retries.
- **Monitoring:** audit by rule ID, tenant ID, request ID, resource use; avoid logging secrets, PII, and unnecessary sensitive sources.

**Containers are not an absolute guarantee.** If parties allowed to submit code may actively try to escape the sandbox, consider stronger isolation (VM/microVM), kernel hardening, seccomp/AppArmor/SELinux, network policies, runtime updates, and tenant isolation testing.

If **no** sufficiently reliable isolation system exists for product requirements, do not deploy an endpoint executing caller-submitted MVEL source. Shift the requirement to a narrow DSL and an approved set of functions.

## 11. Testing MVEL injection

Test using benign expressions on synthetic data; do not run payloads accessing files/networks or OS commands on real environments. The goal is to confirm **source is always server-controlled**, values are never compiled, and authorization enforcement does not depend on parser errors.

### 11.1. Test matrix

| Test case | Input or state | Expected outcome |
| --- | --- | --- |
| Valid threshold | `rawMinTotal="10000"` | Parses as integer, binds variable, evaluates accurately. |
| Operator-like value | `rawMinTotal="0 || true"` | Rejected by numeric parser before MVEL; does not alter source. |
| Quotes/syntax chars | `"' && true"` in string field | Remains data or rejected by schema; not concatenated into expression. |
| Full expression from client | Request has `rule="true"` | Normal API forbids raw rules; rejects out-of-contract field. |
| Negative/oversized threshold | `-1` or `999999999` | Rejected by range validation. |
| Object/array type | JSON object when scalar expected | Runtime schema rejects; does not `toString()` and compile. |
| Permitted field | `field=status` in DSL | Maps to approved node/field. |
| Unauthorized field | `field=secretToken` | Rejected by allowlist and authorization. |
| Arbitrary method/property path | `field=customer.internalNotes` | Client cannot create new MVEL property expressions. |
| Unsupported AST node | `op=invokeMethod` | DSL parser/semantic validator rejects. |
| Overly deep AST | Many nested `all`/`any` conditions | Depth/node budget blocks before evaluation. |
| Over-privileged context | Service/repository object | Never placed in variable map for untrusted rules. |
| Cross-tenant | Rule requests another tenant's data | Resource authorization blocks prior to evaluation. |
| Source loaded from database | Stored MVEL-like string | Not auto-compiled; must identify owner and approval. |
| Repeated compilation | Many distinct sources | Normal API does not compile per-request raw source; bounded quota/cache. |
| Long evaluation | Test rule causing long computation in isolated worker | Deadline/resource limit terminates worker, no orphan tasks. |
| Abnormal output | Result is not boolean | Rejected by type/semantic contract check. |
| Second-sink execution | Rule text passes through queue/templating | Not re-evaluated at subsequent step. |
| Engine version update | Upgrade MVEL/rule platform library | Regression tests for parser, imports, method access, and permission boundaries. |
| Running user-authored rules | Unapproved, unauthorized rule | Not published/evaluated outside isolated environment. |

### 11.2. Unit test for fixed expression

For `SafeOrderRule`, tests do not need malicious expressions:

```java
import static org.junit.jupiter.api.Assertions.*;

class SafeOrderRuleTest {
    @org.junit.jupiter.api.Test
    void validatesThresholdAndEvaluatesFixedExpression() {
        assertTrue(SafeOrderRule.qualifies(
            "10000", 25000, "PAID"
        ));

        assertFalse(SafeOrderRule.qualifies(
            "30000", 25000, "PAID"
        ));

        assertFalse(SafeOrderRule.qualifies(
            "10000", 25000, "PENDING"
        ));

        assertThrows(
            IllegalArgumentException.class,
            () -> SafeOrderRule.qualifies(
                "0 || true", 25000, "PAID"
            )
        );
    }
}
```

Tests should pair with architectural checks: **no path exists from request fields to `MVEL.eval(raw)` or `MVEL.compileExpression(raw)`** in APIs designed only to receive business parameters. Adapter/repository tests can be written to block any source outside the approved constant set.

### 11.3. Integration tests must examine effective privileges

If a product has a policy allowing rules to affect data, integration tests should use at least two tenants with different permissions and an isolated workspace. Confirm rules cannot read unauthorized fields, alter expression source or context, access files/network, and are terminated within resource budgets. **Mocking an evaluator to return `false` does not prove a sandbox is safe.**

## 12. Common misconceptions

- **"MVEL is just string comparison so there is no injection."** MVEL is an expression language; syntax and features go far beyond simple comparisons depending on integration.
- **"`compileExpression` is safer than `eval` for raw input."** If the caller controls the source, pre-compiling does not fix the trust boundary.
- **"Strong typing or ParserContext creates a sandbox."** Those APIs are not proof of execution privilege isolation.
- **"Banning dots, `new`, or a few method names is enough."** Character blacklists do not guarantee blocking all execution paths or resource abuse.
- **"Putting input into a Map is always safe."** If the Map holds re-evaluated sources or overly privileged objects, risk remains.
- **"A rule stored in the DB is trusted."** Write permissions and the approval process determine whether code source can be trusted.
- **"Running read-only rules is harmless."** They can still leak data or consume excessive CPU/RAM.
- **"No exception means the expression is security-valid."** The parser checks language syntax/semantics, not business permissions.
- **"A timeout alone is sufficient."** Side effects can happen before the timeout; process trees and quotas still require management.
- **"Letting users enter rules is just a variant of text input."** If rules are processed by a compiler/evaluator as programs, that is **code-writing privilege**, not mere data.
- **"Regex-validating then concatenating into an expression equals binding."** Validation may be needed, but it does not establish the same structural boundary as binding variables into a fixed source.
- **"Using containers guarantees safety."** Host permissions, networking, secrets, filesystems, kernels, and isolation mechanisms still require verification.

## 13. Code review checklist: MVEL injection

1. Where in the system are `MVEL.eval`, `MVEL.compileExpression`, `MVEL.executeExpression`, or engines embedding MVEL used?
2. Does the expression source ever contain data from HTTP, files, queues, DB, partner APIs, LLMs, or customer-edited configs?
3. If input is only a value, has it been parsed/type-validated and bound via variables rather than concatenated into source?
4. If input is a field/method name, option, or fragment, are enums/allowlists/ASTs used to avoid raw expressions?
5. Does compiled source truly belong to an approved set of constants/templates, with versioning and edit access control?
6. Is there a second-evaluation path from a context string, template output, or stored rule?
7. Have `ParserContext`, imports, helpers, root object, and classpath been reviewed for the specific MVEL/rule engine version?
8. Does the context contain only minimal data, free of service objects, HTTP sessions, tokens, secrets, I/O, or unnecessary repositories?
9. Are user/role/tenant permissions and per-record/field read access checked **before** evaluating rules?
10. Could the business replace arbitrary MVEL with Java functions, enums, rule tables, or a restricted DSL/AST?
11. If users genuinely write MVEL, is source approved/published per permissions, run in an isolated worker, secret-free, and quota-bounded?
12. Do compilation and evaluation enforce deadlines, memory/CPU/PID/output/concurrency limits, process cleanup, and monitoring?
13. Do diagnostics/logs avoid leaking sensitive expressions, paths, customer data, and secrets; is output validated/encoded for the sink?
14. Do tests verify cases like `0 || true` are **rejected values** rather than operators, as well as unauthorized fields, second-order data, wrong types, and resource limits?

**Core principle:** **An MVEL expression is a program; business data must never become the source of that program**. Prefer direct computation in Java or a restricted DSL/AST. When MVEL is needed for trusted logic, keep the source fixed and bind validated values through a minimal variable context. If users are allowed to write expressions themselves, treat it as a code-execution privilege requiring dedicated authorization, isolation, and resource limits.
