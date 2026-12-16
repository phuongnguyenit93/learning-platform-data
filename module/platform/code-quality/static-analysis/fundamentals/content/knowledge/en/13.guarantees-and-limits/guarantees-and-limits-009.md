# Distinguishing Rule-Level Guarantees from System-Wide Guarantees

A Java static analysis tool may report **“No division-by-0 errors found,”** **“No nullability warnings,”** or **“Quality gate: PASSED.”** Those messages are very useful, yet **they do not mean “the application has no bugs” or “the system is safe.”** Every analysis rule evaluates only one **kind of property**, over **a code scope**, and under **specific assumptions** about the program, libraries, inputs, and execution environment.

For instance, if a rule proves that the reference at `name.length()` is non-`null` along all modeled control paths, it has proven only one aspect: **no `NullPointerException` due to receiver `name` being `null` at that call site**. It does not prove the call will always succeed at the business level, throw no other exceptions, leak no data, have no race conditions, or that the whole application cannot hit NPEs elsewhere.

This lesson belongs to the **Guarantees and Limits** chapter of the Java source code and bytecode static analysis module. The focus is reasoning about **scope of assurance**: distinguishing proving one property under one rule, the quality of one scan run, and safety/correctness goals of the deployed system.

## 1. Learning Objectives

After this lesson, you can:

1. Describe **rule-level guarantees**, **scan-run scope**, and **system-level assurance** with conditional, non-overstated phrasings.
2. Distinguish **soundness**, **completeness**, **precision**, **false positives**, **false negatives**, and **coverage** for a defined property.
3. Read a `PASS` or `0 issues` result and pinpoint the exact ruleset, code version, assumptions, and unanalyzed portions.
4. Explain with Java examples why proving no null, no SQL injection, or no resource leak **does not imply** all other safety requirements.
5. Understand the conditions needed to combine multiple rule-level results into a project- or system-level **assurance argument**.
6. Integrate static analysis results into IDEs, builds, and CI with properly scoped quality gate policies.

## 2. Three Conclusion Layers That Must Not Be Equated

A conclusion must state **subject**, **property**, and **conditions of applicability**. Distinguish three layers:

| Layer | Possible Statement | What Must **Not** Be Inferred Solely from That Statement |
|---|---|---|
| **Rule / code point** | “Under the modeled data and analysis, the receiver at call `L` is definitely non-null.” | “All operations in the method are safe.” |
| **Scan run / build** | “Commit `C` passed rules `R` under config `K` on scope `M`.” | “Every defect, code point, and execution path was checked.” |
| **System in operation** | “Under verified deployment and operational conditions, the system meets goal `G`.” | Cannot reach this conclusion merely from one scanner's `PASS`. |

A **rule-level guarantee** answers a narrow question like “is there a division-by-0 path at this expression?”. **System-level assurance** requires covering protected goals, architecture, configuration, service interactions, real data, access control, environments, and operational processes.

A reasoning diagram:

```mermaid
flowchart TD
    A["Rule R: property P in scope S"] --> B["Analysis result + assumptions A"]
    B --> C["Conditional conclusion about P"]
    C --> D["Synthesize multiple properties and components"]
    E["Tests, reviews, specs, ops, and config"] --> D
    F["System requirements and threat model"] --> D
    D --> G["System assurance argument with explicit bounds"]
```

There is no valid direct arrow from “one rule reported no warnings” to “the system is safe” without additional proof steps and assumptions.

## 3. A Guarantee Must Be Tied to a Specific Property and Scope

### 3.1. Property to Check

A rule does not check “correctness” in general. It targets a category of properties:

- **Safety property:** never reaches a defined bad state, e.g., integer division by 0 or dereferencing a null receiver.
- **Protocol/resource property:** an opened resource is properly closed under a defined protocol, including in-scope exceptional paths.
- **Security property:** untrusted data does not reach a sensitive sink along a modeled dangerous path.
- **Style/maintainability property:** compliance with a convention or structural heuristic.

A *rule* warning of overly deep `if` nesting has not proven the program wrong or unsafe. Conversely, a rule detecting an SQL injection path can uncover severe risk even while the code compiles and runs smoothly.

### 3.2. Property Scope

Example:

```java
static int safeLength(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
```

If the tool accurately models `input == null` and `return`, it can prove `input.length()`'s receiver is non-null on **all paths reaching this call site**.

Yet saying:

> “This function has been proven safe.”

is **too broad**. A more accurate description:

> “Under modeled sequential Java semantics, call site `input.length()` cannot throw `NullPointerException` due to `input` being null.”

Even here, one must not deduce the whole system has no NPEs. Other methods can still dereference null; the environment can trigger other errors; business rules might forbid null while the function silently returns 0.

### 3.3. Conclusion Type Must Be Stated Clearly

| Result | Appropriate Phrasing |
|---|---|
| **Property `P` proven in a sound, scope-complete model** | “`P` holds for paths within analysis scope and stated assumptions.” |
| **Scanner detected no pattern `P`** | “No violation of `P` detected within scan scope/configuration.” |
| **Solver returned `SAT` for a buggy path** | “A witness exists in the model; verify against real preconditions/environment.” |
| **Solver returned `UNSAT` for one buggy path** | “The encoded path is infeasible in the model; other paths not yet concluded.” |
| **Solver returned `UNKNOWN`, timeout, or truncated path** | “Insufficient evidence for the path/property under inspection.” |
| **Heuristic/pattern-based rule** | “The rule did not recognize this risk pattern,” not an absolute proof. |

## 4. A Logical Model Helps Avoid Over-Inference

Suppose `T(S, E)` is the set of execution traces of program `S` under environment/assumptions `E`. A safety goal `P` can be written:

\[
\forall \tau \in T(S,E),\quad P(\tau).
\]

This is a statement **about all execution traces within the stated scope and model**, not every real-world circumstance.

A rule `R` typically inspects only part of the goal or a set of locations:

\[
\forall \tau \in T(S,E),\quad P_R(\tau, L_R),
\]

where `L_R` are the code points/operation types rule `R` covers. If `P_R` merely says “no division by 0 at integer divisions analyzed by the rule,” it **does not entail** the general goal `P_{\text{system}}` that “all security and functional requirements are satisfied.”

### 4.1. Why Whole-System Safety Cannot Be Inferred Automatically from Individual Rules

Suppose rules `R_1, R_2, \ldots, R_n` check properties `P_1, P_2, \ldots, P_n`. If all are proven true, we only have:

\[
\bigwedge_{i=1}^{n}P_i.
\]

To conclude system goal `G`, we must also prove:

\[
\left(\bigwedge_{i=1}^{n}P_i\right)\land A
\implies G,
\]

where `A` includes valid assumptions on environment, integration, versions, deployment, and other requirements. This is an **additional proof obligation**. If `G` includes authorization yet no `P_i` speaks about authorization, this implication does not hold.

**Key takeaway:** A suite of many rules never automatically becomes a complete system specification merely by checking many lines.

### 4.2. Guarantees Depend on Versions and Conditions

Even valid results are tied to:

```text
Code revision + dependencies + build flags + analyzer version
+ rule set/config + program model + input assumptions
+ runtime/environment assumptions
```

Changing dependencies, framework configs, compiler options, native code, deployment data, or actual call flows can cause **old evidence to no longer apply intact**.

## 5. Soundness, Completeness, and Precision: Three Distinct Concepts

A major source of confusion is assuming “no errors reported” is always proof. First, know whether **the tool promises to find all violations in the target class**.

### 5.1. Soundness for a Problem

In abstract-interpretation guarantee terms (*sound over-approximation*), if a tool describes **all real behaviors within the model**, proving “no bad states in the approximation” suffices to deduce **no real bad states within scope**.

Conversely, a pragmatic tool may use heuristics, truncate paths, skip libraries, or ignore exceptions; then **no warnings** creates no such guarantee unless backed by corresponding conservative completeness commitments.

The term `soundness` is used under different conventions in some bug-detector vs. abstract-interpretation literature. When reading tool docs, look for the **exact conditions of the guarantee**, rather than relying solely on the label “sound.”

### 5.2. Completeness and False Positives

A conservative analysis can **over-warn** because it retains spurious paths. For example, after joining branches, an interval domain might allow a pair of values that never occur simultaneously.

Within the question “is there a defect at this point?”:

| Situation | Meaning |
|---|---|
| **True positive** | Warning corresponds to a real buggy path under verified contract and model. |
| **False positive** | Warning with no real buggy path within that scope. |
| **False negative** | Real bug exists yet the rule does not warn. |
| **True negative** | No real bug exists and the tool does not warn. |

Do not equate **low false positives** with **defect coverage**. A rule that never warns has zero false positives, yet helps find zero defects.

### 5.3. A Rule May Merely Be a Heuristic

For instance, a rule like “method name contains `encrypt` without calling `Cipher` APIs” can suggest a cryptography review, yet provides no grounds to conclude every `encrypt` method not calling `Cipher` is insecure or every method calling `Cipher` is secure. It is a **signal check**, not a proof of overall security requirements.

## 6. First Java Example: An NPE Guarantee Applies Only at the Exact Code Point

Consider:

```java
static int countChars(String text, boolean reset) {
    if (text == null) {
        return 0;
    }
    if (reset) {
        text = null;
    }
    return text.length();
}
```

Denote input parameters symbolically as `T` and `R`. To reach `length()`, the first check must be false: `T != null`. Yet afterward comes a branch:

```text
Path 1:
    T != null AND R == false
    text != null at length()        -> no NPE from null receiver

Path 2:
    T != null AND R == true
    text = null at length()         -> NPE
```

A rule checking only “was there a prior `if (text == null)`” can miss the bug: it fails to track reassignment. A flow- and branch-sensitive rule can produce a witness:

```java
countChars("hi", true); // Throws NullPointerException.
```

**What the tool found:** a control path exists reaching `text.length()` with a null receiver. It does not prove every call to `countChars` fails, nor prove other calls in the program are safe.

### 6.1. Fixed Version and Conclusion Limits

```java
static int countCharsSafely(String text, boolean reset) {
    if (reset || text == null) {
        return 0;
    }
    return text.length();
}
```

Given short-circuit evaluation of `||`, every path to `text.length()` has `reset == false` and `text != null`. Thus we can prove **no null dereference at that point**.

Yet if the business contract requires `reset == true` to **log an audit record**, the code can still be business-wrong despite being null-safe. If the application invokes `countCharsSafely` without checking user permissions, that also lies outside the NPE rule's scope.

### 6.2. An Annotation Does Not Automatically Create a Global Guarantee

```java
static int size(@NonNull String value) {
    return value.length();
}
```

`@NonNull` is a **contract interpreted by a specific annotation system**, not a default Java runtime check. Using it as evidence requires knowing whether the analyzer recognizes the annotation, checks callers, whether libraries obey it, and what happens when callers violate the contract.

If an engine **assumes** `value != null` solely from the annotation without verifying callers, “no NPE warning in callee” does not prove callers will never pass null.

## 7. Second Java Example: No SQL Injection Does Not Mean Authorization Exists

A familiar example of rule-level vs. system-level difference is SQL queries using `PreparedStatement`. For SQL **value parameters**, placeholders separate user data from statement syntax.

### 7.1. A Query Can Be Injection-Safe Yet Have Broken Authorization

Suppose an API loads an invoice by `invoiceId` from a request:

```java
static Invoice loadInvoice(Connection connection, long invoiceId)
        throws SQLException {
    String sql = "SELECT id, owner_id, total FROM invoices WHERE id = ?";

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setLong(1, invoiceId);
        try (ResultSet rows = ps.executeQuery()) {
            if (!rows.next()) {
                return null;
            }
            return new Invoice(
                    rows.getLong("id"),
                    rows.getLong("owner_id"),
                    rows.getBigDecimal("total"));
        }
    }
}
```

With this fixed SQL string, `invoiceId` is passed via a **bind parameter**, not concatenated directly into SQL syntax. An SQL injection rule targeting untrusted data concatenation into statements may **not warn**, which accurately reflects the protection on that value slot.

However, if an authenticated user supplies **another user's** `invoiceId`, the method checks neither ownership nor tenant. If the calling layer omits authorization checks, the system can suffer **Broken Object Level Authorization (BOLA/IDOR)** despite having no SQL injection.

**Two distinct properties:**

```text
Property 1: invoiceId cannot alter SQL syntax
Property 2: caller only reads invoices their identity is authorized to access

Property 1 holding DOES NOT imply Property 2 holds.
```

### 7.2. Design Adding an Ownership Constraint

Suppose `ownerId` comes from a trusted authentication context, not a client-chosen query parameter:

```java
static Invoice loadOwnedInvoice(
        Connection connection, long invoiceId, long ownerId)
        throws SQLException {
    String sql = """
            SELECT id, owner_id, total
            FROM invoices
            WHERE id = ? AND owner_id = ?
            """;

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setLong(1, invoiceId);
        ps.setLong(2, ownerId);
        try (ResultSet rows = ps.executeQuery()) {
            if (!rows.next()) {
                return null;
            }
            return new Invoice(
                    rows.getLong("id"),
                    rows.getLong("owner_id"),
                    rows.getBigDecimal("total"));
        }
    }
}
```

Here an `owner_id = ?` filter is added, supporting the rule “only return invoices belonging to the authenticated owner.” Yet **the whole system still cannot be called safe**: one must verify `ownerId` genuinely originates from a trusted session/token, handle privileged roles, check other access paths, caching, logging, and tenant misconfigurations.

> The example uses Java 15+ text block `"""` syntax. On older Java versions, write the SQL as a regular string literal. The example assumes a suitable `Invoice` class and JDBC imports exist; the focus is security contracts, not describing a complete application.

### 7.3. Table of Independent Properties

| Property | Can Be Checked By | Inferred Solely from SQL Binding? |
|---|---|---|
| Parameter not interpolated into SQL syntax in this query | Taint rule + `PreparedStatement` analysis | — |
| Permission to read invoice | Authorization checks, cross-owner/tenant tests | **No** |
| No data leakage via logs | Log/secret-flow rules, config tests | **No** |
| Request rate limiting | Gateway/rate-limiting tests | **No** |
| Data correctness under concurrent updates | Transaction/isolation design and testing | **No** |
| Whole system free of SQL injection | Analyzing all SQL-building paths, including other APIs | **No**, one sound query is insufficient |

## 8. Third Example: Resource Guarantees Also Have Boundaries

Java provides `try-with-resources` to invoke `close()` automatically upon exiting a block under language semantics. This is a strong tool for reducing resource leaks, yet conclusions must stay precise.

```java
static String readFirstLine(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

Within standard `try-with-resources` scope, if `reader` initializes successfully, the language mechanism **attempts to call `close()` upon leaving the block**, even if reading or the `return` expression throws an exception. Distinguish:

1. **Called/attempted to call `close()`** — property of the cleanup mechanism.
2. **`close()` succeeded cleanly** — not always true; `close()` itself can throw an exception.
3. **No resource leaks of any kind in the system** — cannot be inferred, as other resources, methods, and operations exist.

A rule reporting unclosed `reader` in other code patterns can be helpful, yet **zero leak warnings** does not prove the whole application never leaks connections, sockets, transactions, or native-code resources.

## 9. Practical Analysis Scope: Which Code and Paths Were Seen?

Before interpreting `0 violations`, ask:

| Scope Dimension | Question to Verify | Example of What Might Not Have Been Seen |
|---|---|---|
| **Code set** | Which modules, source sets, generated files, test sources, and dependencies were included? | Modules missing from pipeline |
| **Language/types** | Java source, JVM bytecode, or also Kotlin/Scala supported? | Native/JNI or other runtime code |
| **Call graph** | Are virtual targets, callbacks, reflection, and dynamic class loading complete? | Framework-created call targets |
| **Control flow** | Are exceptions, `finally`, short-circuiting, and special branches modeled? | Resource leak path on `IOException` |
| **Heap/aliasing** | Are field writes tracked across aliases or escaping objects? | Helper call mutating an object |
| **Concurrency** | Are interleavings, shared data, and the Java Memory Model modeled? | Data race across threads |
| **Environment** | Are configs, dependencies, databases, networks, and permissions modeled? | Wrong runtime secrets/config |
| **Algorithm limits** | Are there timeouts, truncated paths, widening, or incomplete summaries? | Bug lying beyond exploration depth |

**Unanalyzed does not equal safe.** If a scanner fails to resolve a dynamic-dispatch call due to missing classpath, it must apply an appropriate fallback model or state the limit; report readers need to know that.

### 9.1. An Analyzer Sound Within Its Model Still Has Limits Outside the Model

For instance, a data-flow analysis may be sound under a **sequential model of loaded Java code**, yet say nothing about another thread mutating shared memory if concurrency is excluded from analyzed semantics. “Sound” must be read alongside **model scope**, not as a promise about every operational event.

### 9.2. Differences Between Source and Bytecode

Source analysis can see annotations and pre-compilation structure; bytecode analysis can see compiler-generated control paths and packaged classes. Both require accurate type info, libraries, and call models. A bytecode-based scanner missing certain runtime-loaded artifacts can miss real behavior.

**Never equate “scanned 100% of source lines” with “checked every runtime behavior.”** Lines of code, methods, paths, and properties are very different coverage units.

## 10. From Individual Rule Results to a System Assurance Argument

A project can pass thousands of rules yet still have severe defects. The issue is not necessarily a poor scanner: the **ruleset may simply not cover system goals**.

Suppose a Java service must satisfy goals:

| Goal ID | System Goal | Types of Evidence Usable |
|---|---|---|
| `G1` | No null dereferences at sensitive sites | Nullability analysis, edge-case tests |
| `G2` | No SQL injection on query paths | Taint analysis, API review, injection tests |
| `G3` | Users read only authorized data | Authorization design, cross-tenant tests, policy review |
| `G4` | Resources are not abandoned on exception paths | Resource analysis, try-with-resources, fault tests |
| `G5` | No secret leakage via logs or responses | Secret-flow review, tests, config audit |
| `G6` | Service remains available under target load | Load tests, timeout/retry strategy, monitoring |

A pair of nullability and SQL injection rules **does not cover** `G3`, `G5`, or `G6` merely because both `PASS`ed. **Traceability** from system requirements to actual evidence is required.

### 10.1. When Can Rules Compose into a Stronger Guarantee?

In compositional verification or *assume–guarantee* reasoning, each component can carry a contract:

```text
Component A:
    ASSUME: input satisfies precondition PA
    GUARANTEE: output satisfies QA

Component B:
    ASSUME: input satisfies precondition PB
    GUARANTEE: output satisfies QB
```

To compose them, one must prove that **A's output and the environment satisfy B's precondition**, side effects do not break assumptions, and deployed components match analyzed versions.

Example:

```java
static String normalize(String input) {
    return input == null ? "" : input.trim();
}

static int reportLength(String raw) {
    String normalized = normalize(raw);
    return normalized.length();
}
```

If `normalize`'s summary guarantees `return != null` and `reportLength` uses that result directly without mutating it, we can prove **no NPE from null receiver at `normalized.length()`**.

This combines **two pieces of evidence pointing toward one narrow property**, not a guarantee about the whole program. If the system has many other methods, the conclusion does not automatically extend to them.

### 10.2. Every Junction Needs Guard Conditions

For a compositional argument to hold:

1. **Preconditions** of each component are satisfied at actual call sites.
2. **Postconditions** and side effects are accurately modeled.
3. **Call graphs** and invocable implementations are sufficiently covered in scope.
4. **Environments** are brought into the argument, including shared state and exceptions.
5. **Critical goals** each have corresponding evidence; no goal is left uncovered merely for lack of a rule.
6. **Build/deployment** matches what the evidence checked.

None of the steps above can be replaced merely by increasing rule counts.

## 11. Tool Signals: “Pass,” “No Issue,” “Suppressed,” and “Unknown”

Java tools may use the same green badge or word `PASS` for very different meanings:

| Report Status | Correct Understanding | Follow-Up Question |
|---|---|---|
| `PASS` at quality gate | Conditions in gate policy were met | Which rules/metrics is the gate checking? |
| `0 issues` | No issues recorded under that ruleset and config | Disabled rules? Which scan scope? |
| `Suppressed / accepted` | Warning hidden/accepted by process | Confirmed false positive or accepted risk? |
| `Not analyzed / skipped` | Code segment or path was not checked | Why skipped? Needs re-scan? |
| `Timeout / unknown` | Tool could not conclude | Conservative fallback or explicit uncertainty? |
| `Proven safe for P` | Checker has grounds proving `P` under model | What are evidence, scope, assumptions, and version? |

A **quality gate** is a mechanism to **enforce quality policy**. For example, “no new blocker issues in changed files” is a sensible policy to govern pull requests, yet it **is not** a theorem that the entire system has no vulnerabilities.

### 11.1. “No Findings” Has at Least Three Interpretations

Zero warnings can occur because:

1. The analyzed target **genuinely satisfies the property** and the tool was capable of confirming it.
2. The rule **lacked sensitivity/precision** or had model gaps and missed violations.
3. The code/paths/defect class **was out of scope**, skipped, suppressed, or timed out.

Distinguishing them requires coverage reports, config, and evidence; the number `0` alone is not enough.

## 12. False Positives and False Negatives Do Not Mean the Same Across All Rules

### 12.1. Example of a False Positive from Merging Paths

```java
static int safeIfEnabled(boolean enabled) {
    String text = null;
    if (enabled) {
        text = "ready";
    }
    if (enabled) {
        return text.length();
    }
    return 0;
}
```

This snippet never throws NPE at `length()` due to null `text` because `enabled` does not change between the two checks. An analyzer merging states too early might retain `text=MAYBE_NULL` on the second branch and over-warn. **A false positive in one rule does not mean all warnings from the scanner are useless.**

### 12.2. Example of a False Negative from Missing Effect Models

```java
static int callUnknown(Box box, Plugin plugin) {
    Objects.requireNonNull(box);
    plugin.clear(box);          // May set box.label = null.
    return box.label.length();
}
```

If the engine assumes `plugin.clear(box)` **has no side effects**, it may think `box.label` remains non-null and miss a real NPE path. Reasoning properly requires considering **initial state of `label`**, mutations inside the plugin, aliases, and exceptional paths. Missing contracts/bytecode of plugins must be handled conservatively.

This explains why reducing false positives by **arbitrarily ignoring side effects** can make reports look cleaner without becoming more trustworthy.

### 12.3. Evidence-Backed Warning Classification

| Verdict | Minimum Useful Evidence |
|---|---|
| **True bug** | Feasible path/input and concrete error condition; reproducible test if feasible |
| **False positive** | Invariant or contract proving the reported path cannot occur |
| **Accepted risk** | Potential bug/risk accepted with clear authority and expiration |
| **Unverified** | Missing model, missing data, or not yet provable |

**Do not call a warning a false positive merely because it is hard to reproduce right away.** A bug depending on races, rare data, permissions, or request sequences can be hard to trigger while still being real.

## 13. Reading IDE, Build, and CI Reports Without Overstating

### 13.1. In the IDE

IDEs prioritize fast feedback: local rules, partial call graphs, library summaries, or incremental analysis. A warning disappearing after a fix is a good sign **for the checked property**, not certification that the system is ready to ship.

Reviewers should check whether the flagged line provides enough info on **branches, assignments, receivers, inputs**, and **call paths**.

### 13.2. In the Build

A step like `mvn verify` or `gradlew check` **does not automatically enable all static analyses**. Only configured plugins/tasks run, with their matching versions and classpaths. If a module is excluded, rules prove nothing for that module.

Better to record:

```text
Build revision: <commit-id>
Analyzer + version: <tool/version>
Rule set: <rule-pack/version>
Analyzed targets: <modules/classes/source sets>
Result: PASS according to gate <gate-id>
Skipped / timeouts: <count/details>
```

Instead of:

```text
Static analysis: PASS -> application is secure
```

### 13.3. In CI

Quality gates typically govern **change risk**: e.g., blocking new blocker warnings, tracking technical debt, or mandating review on security alerts. That is a **process rule**, not a proof of absolute security.

A gate on “changed code” does not fully reflect **pre-existing issues in untouched code**, runtime configuration, or dependencies exposed post-deploy. Conversely, new bugs can also emerge from interacting with old code even when old files were not modified.

### 13.4. Coverage Metrics Must Record the Right Units

| Metric | What It Measures | What It Does Not Prove |
|---|---|---|
| % lines scanned | Amount of text/bytecode read or analyzed by tool | Every path/property is proven |
| % rules enabled | Proportion of configured rules | Coverage of system goals |
| Issue count | Recorded issues | Absolute true bug count |
| Unit-test line coverage | Lines executed in tests | Logic correctness or security safety |
| Branch coverage | Control branches traversed in tests | Every data/path combination tested |
| Symbolic paths explored | Paths within engine/solver scope | Unexplored paths are safe |

**Different measurement units cannot be added or substituted for one another.** A system with 100% branch coverage can still violate access controls, and an analyzer scanning 100% of methods can still miss properties it never checks.

## 14. Gaps Commonly Outside a Java Analysis Rule

A running system is shaped by many layers that a source-code rule rarely covers:

- **Authentication and authorization:** who may invoke which action on which object; BOLA/IDOR and tenant isolation.
- **Deployment configuration:** service account permissions, firewalls, secrets, TLS, environment variables, feature flags.
- **Dependencies and supply chain:** library versions, container images, artifacts, SBOMs, and vulnerability advisories.
- **Multi-service interactions:** retries, timeouts, distributed transactions, message queues, inconsistent state.
- **Real data and migrations:** schema constraints, data quality, error recovery, database privileges.
- **Concurrency and shared state:** data races, deadlocks, atomicity, Java Memory Model.
- **Resources and performance:** exhaustion, load spikes, leaks over time, latency under load.
- **Environment shifts:** runtime JDK, logging config, proxies, certificates, native code, and plugins.
- **Business requirements:** correctness of pricing rules, order approvals, refunds, separation of duties.

A system can have **zero null defects in analyzed code** while still exposing invoices via IDOR or leaking keys via logging config. There is no contradiction: those are **different properties**.

## 15. Building an Auditable Assurance Argument

Instead of “the scanner is green so the system is good,” build evidence around a structure:

```text
CLAIM        : Which property needs to be assured?
SCOPE        : Which components, versions, paths, data?
ASSUMPTIONS  : Which models, caller contracts, environments?
EVIDENCE     : Analyzer outputs, tests, reviews, configs, traces...
GAPS         : Unanalyzed paths, missing rules, timeouts...
DECISION     : Sufficient to accept risk for the goal?
```

### 15.1. Example of a Scope-Accurate Conditional Conclusion

```text
Claim:
    At PreparedStatement calls in the loadOwnedInvoice flow,
    invoiceId and ownerId are not interpolated into SQL syntax.

Scope:
    Inspected build, analyzed JDBC calls.

Assumptions:
    Fixed SQL string; values pass through bind parameters;
    accurate JDBC API model.

Evidence:
    Code review + dataflow rule + corresponding tests.

Not established:
    Does ownerId come from a trusted source?
    Do all other endpoints enforce authorization?
    Is data free from leakage via logs?
    Is the entire system vulnerability-free?
```

Such a conclusion is **practically stronger** than “application is safe” because it states precisely what was checked and what remains missing.

### 15.2. Goal-and-Evidence Matrix

| Goal | Static Analysis Rule | Other Evidence | Conclusion Status |
|---|---|---|---|
| No NPE at `normalized.length()` | Nullability/dataflow | Null-input tests, caller review | Provable with stated conditions |
| No SQL injection in one prepared query | Taint/JDBC rule | Bind-parameter review | Evidence exists for that query |
| Read only same-tenant data | May require specialized rule | Authorization tests, policy review | Not proven by the two rules above |
| No secrets leaked in runtime logs | Secret-flow rule if present | Logging config, tests | Requires additional checks |
| Availability meeting SLA | Not a nullability-rule target | Load tests, monitoring, incident reviews | Not proven by static analysis |

This is a **way to organize evidence**, not a claim that real test runs were executed here.

### 15.3. Handling Gaps

If a system goal lacks a suitable rule:

1. Write down the **goal and behavior to prevent**.
2. Seek other evidence: authorization tests, integration tests, fuzzing, security reviews, configs, monitoring.
3. If developing a new rule, define **data sources, sinks, library models, and non-violation conditions**.
4. Document **assumptions**, inconclusive outcomes, and risk owners.
5. Tie evidence to the build and update when dependencies/configs/call flows change.

Never lower standards by turning an unrelated rule into a stand-in for that goal.

## 16. Worked Scenario Exercises

### Exercise 1. Distinguishing Rule-Level and System-Level

A report states: “No division-by-0 errors detected at `idiv`/`ldiv` instructions across analyzed classes.”

**Question:** Can we deduce the system never throws exceptions and all calculations are right?

**Solution:** No. The conclusion applies only to **zero denominators in specific integer divisions** within the analyzed classes and model. NPEs, I/O failures, business logic bugs, wrong arithmetic results, or unanalyzed paths can still exist. One must know whether the checker guarantees path coverage before using a negative result as a proof.

### Exercise 2. Authorization and SQL Injection

An endpoint accepts user-submitted `invoiceId`, uses `PreparedStatement` to query `WHERE id = ?`, with no owner check in the endpoint or calling layer.

**Question:** Does “No SQL injection findings” prove the endpoint is safe?

**Solution:** No. Bind parameters mitigate injection when passing values into SQL, yet do not prevent a user from guessing someone else's invoice ID. Authorization based on identity/tenant from a trusted context and cross-user access tests are needed.

### Exercise 3. `PASS` Report After Timeout

A scanner analyzed only 70% of expected methods due to a time limit, yet a quality gate based on recorded critical issues returned `PASS`.

**Question:** How should the conclusion be phrased?

**Solution:** “The gate passed under policy on available analysis results, yet 30% of expected methods were not analyzed due to timeouts; this cannot be treated as a safety proof.” Incomplete scope must be surfaced explicitly and a decision made on running a follow-up scan.

### Exercise 4. A Nullability Proof

```java
static int length(String text) {
    if (text == null) return 0;
    return text.length();
}
```

**Question:** What specific property can be proven?

**Solution:** No null-receiver dereference at `text.length()` in the sequential Java model of this snippet. Does not deduce the whole system has no NPEs or `length` meets all business expectations.

### Exercise 5. Multiple Rules All `PASS`

An application passes NPE, SQL injection, and resource-leak rules. The system goal is “only authorized staff may export customer data.”

**Question:** Do the three rules suffice to prove the goal?

**Solution:** No. The goal is **authorization**, requiring permission specifications, enforcement checks, role tests, and unauthorized-access tests. The passing rules address other concerns and do not imply authorization policy.

### Exercise 6. Sound Analysis Yet Over-Warning

An analyzer using an interval domain deduces `x ∈ [0,1]`, `y ∈ [1,2]` at a branch merge, warning that `y <= x` may hold. In reality only two states `(0,1)` and `(1,2)` exist.

**Question:** What is this issue? Should the warning be dismissed without further checking?

**Solution:** The interval domain allows spurious state `(1,1)`, so this may be a **false positive from lost correlation**. One can prove `y=x+1` by inspecting branches or relational domains, then confirm the spurious alarm. Never ignore a warning merely because “it probably rarely happens.”

### Exercise 7. Annotations and Caller Contracts

A library puts `@NonNull` on a parameter, yet callers can pass null with no runtime check.

**Question:** Does the analyzer assuming the parameter is non-null inside the callee guarantee callers never cause NPE?

**Solution:** No. The callee's conclusion is conditional on callers obeying the contract. One must prove compliance at call sites or add runtime guards. An annotation alone does not make the JVM block null inputs.

### Exercise 8. Resources in `try-with-resources`

```java
try (InputStream in = open()) {
    use(in);
}
```

**Question:** If `open()` creates the resource and returns normally, can we conclude “`close()` is attempted upon exiting the block”? Can we conclude “all system resources closed successfully”?

**Solution:** Under Java `try-with-resources` semantics, `close()` is invoked upon exiting the block for any successfully initialized resource, even if an exception occurs in the body. Yet `close()` can throw an exception and other resources elsewhere remain unchecked. Do not deduce all system resources closed cleanly.

### Exercise 9. Gate Quality and Release Process

CI blocks new blocker bugs while allowing existing issues and all medium warnings through. Someone writes: “Green build means clean of security bugs.”

**Question:** Rewrite the conclusion accurately.

**Solution:** “The current build satisfied the quality gate: no new blocker warnings under enabled rules and scanned scope. Pre-existing issues, other severity levels, and risks outside the ruleset must be tracked separately.” Never interpret a green badge as comprehensive security certification.

## 17. Checklist When Turning Analysis Results into Decisions

Before accepting a “proven safe” claim, check:

1. **Claim:** which bug/property, at which location/method/component?
2. **Rule:** does the rule **prove** the property or only **detect certain suspicious patterns**?
3. **Model:** are assumptions on integers, exceptions, heap, aliasing, library calls, and concurrency accurate?
4. **Coverage:** which code, methods, paths, languages, and dependencies were seen and unseen?
5. **Result:** what do `PASS`, `0 issues`, `UNSAT`, `UNKNOWN`, suppressions, or timeouts specifically mean?
6. **Composition:** do caller–callee pre/postconditions and deployment configs match?
7. **System goal:** do checked properties sufficiently cover business/security requirements?
8. **Evidence:** are exact source/bytecode versions, scan configs, logs, tests, and cross-check reviews present?
9. **Residual risk:** what gaps remain, and who owns verifying and accepting them?

A good conclusion typically reads:

> “For build `B` and scope `S`, rules `R` ran under configuration `K`, detecting no violations of `P`; limits `L` are recorded. This is supporting evidence for goal `G`, **not a whole-system guarantee** while unverified properties, paths, or environments remain.”

## 18. Summary

1. A **rule-level guarantee** speaks only about a specific property and scope, under stated semantic and algorithmic assumptions.
2. **System-wide assurance** requires an argument spanning components, integration paths, environments, policies, and business/security goals.
3. `No findings`, `PASS`, and `0 issues` **do not by themselves prove** absence of bugs: one must understand rulesets, coverage, soundness, suppressions, and timeouts.
4. A proof from static analysis can be very strong **for the exact question it answers**, yet must never be stretched to another question without additional proof steps.
5. **SQL injection** vs. **authorization**, **nullability** vs. **business correctness**, and **attempting close** vs. **closing cleanly** are pairs of non-equivalent properties.
6. Combining multiple rules requires **caller–callee contracts, environmental conditions, and inference from property sets to system goals**.
7. Credible evidence always includes **claim, scope, assumptions, evidence, gaps, and residual risk**, alongside exact build versions and configurations.

**Conclusion:** Java static analysis is not meant to turn a green checkmark into a promise that “everything is safe.” Its value lies in supplying **bounded yet clear evidence** about important properties of source code and bytecode. By distinguishing **rule-level** guarantees from **system-level** assurance arguments, developers can read warnings accurately, verify false positives cautiously, and use IDEs, builds, and CI to make evidence-backed quality decisions.
