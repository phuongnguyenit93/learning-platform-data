# Relationship Between Build Order and Weaving Results in AOP Architecture

In **Aspect-Oriented Programming (AOP)**, **weaving** is the process of combining cross-cutting behavior (**advice**) with execution locations (**join points**) selected by a **pointcut**. A program may pass through several stages: source analysis, compilation, code generation, bytecode transformation, component linking, class loading, or creating wrappers at runtime. **The order in which stages and transformations execute can directly affect the final code, the selected point set, and runtime behavior.**

However, **"build order" does not automatically equal "advice execution order."** A tool may build multiple aspects in any order yet use explicit precedence rules to produce the exact same advice chain. Conversely, a system assembling wrappers sequentially can produce an **outer-to-inner nesting order opposite to the order wrappers were added**. These layers must be distinguished before concluding that a build-order change made the program behave differently.

This article presents the relationship among **build pipelines**, **weaving**, **advice precedence**, **weaving reproducibility**, effects of multiple transformations, and how to test them. Models and pseudocode explain general AOP architecture; exact timing, syntax, and semantics depend on the implementation mechanism.

## 1. Four Kinds of "Order" That Must Be Separated

The word "order" in AOP can refer to different concepts:

| Order | Question | Example |
| --- | --- | --- |
| **Build order** | Which module, source, class, or build step is processed first? | Code gen → compile → bytecode processing → packaging |
| **Transformation/weaving order** | Which transformation reads/modifies the program representation first? | `W1` processes classes before `W2` |
| **Advice composition order (precedence/composition)** | Which advice wraps outside / takes priority at a join point? | `Audit(Timing(Business))` |
| **Runtime execution order** | When running, in what order are before/after/around observed? | `Audit.before` → `Timing.before` → business |

These four orders **can influence one another**, yet must never be used interchangeably.

For instance, a build system compiles two files containing aspects in the order A then B. If the weaver uses a precedence declaration putting **B outside A**, runtime execution order remains `B.before → A.before → business → A.after → B.after`. Filename order or compilation timestamp is **not** proof that A has higher precedence than B.

Conversely, if a program builds a processing chain by sequentially wrapping A and then B:

~~~text
initial = Business
after A = A(Business)
after B = B(A(Business))
~~~

then B is the **outer layer** and typically runs its before-part ahead of A. This is a consequence of the **chosen wrapping operator**, not a universal law across all AOP weavers.

## 2. At Which Stages Does Weaving Occur?

An AOP architecture may choose different composition timings.

### 2.1 Weaving Before or During Compilation

Using source processing or an aspect-aware compiler, a tool can analyze pointcut declarations, types, and program structure, then emit composed code. Certain source information can aid matching and error checking before running.

Conceptual diagram:

~~~text
Business code + aspect declarations
              |
              v
     Analyze / select join points
              |
              v
       Compose behavior
              |
              v
     Resulting code / bytecode
~~~

Do not assume every source-level weaver can see elements generated at a **later step**, such as proxy classes created at runtime. The code and metadata available **at weaving time** determine what the tool can analyze.

### 2.2 Post-Compile Weaving on Bytecode

A weaver can read class files produced by the compiler and transform them:

~~~text
Java sources
     |
     v
Compiled classes
     |
     +---> Bytecode weaver + aspect definitions
                    |
                    v
              Woven classes
                    |
                    v
              Packaging
~~~

At this layer, signatures have undergone **type erasure**, and bridge/synthetic methods or generated code may already exist. A signature-based pointcut at bytecode level may need to understand structures differently from source generic syntax; an AOP engine may also **actively exclude** certain compiler-generated methods from its supported join point set.

If another transformation tool also injects code or alters descriptors in the same pipeline, **the order of transformations can cause them to see different representations**.

### 2.3 Weaving at Class Load Time

In a load-time weaving model, a transformer can alter class representations when the runtime prepares to load them. Then **transformer agent order**, whether classes are already loaded, which class loader is responsible, and runtime configuration become critical.

Classes loaded before interception config takes effect may not pass through the same transformation path. Do not assume changing a build file alone suffices to affect classes already loaded in a running JVM.

### 2.4 Wrappers or Proxies at Runtime

An AOP mechanism can create a wrapper/proxy intercepting calls across an interface or object boundary:

~~~text
Caller → Outer proxy → Inner proxy → Target object
~~~

Here, wrapper creation order and container/builder assembly rules can determine which proxy sits outside. However, proxies usually observe only calls **passing through them**; direct target calls or internal calls bypassing the proxy may not receive the corresponding advice.

**In summary:** weaving timing affects **the observable join point set**, available structural information, and properties of produced artifacts. That timing does not by itself provide a universal precedence rule across multiple advices.

## 3. What Is the "Weaving Result"?

A weaving result is not merely "a few extra logging lines in bytecode." It spans at least three observable layers:

1. **Produced artifacts:** intermediate source code, bytecode, loaded classes, proxies, wrappers, or weaver-generated metadata.
2. **Interception structure:** selected join points, advice composition order, continuation or short-circuit paths.
3. **Runtime behavior:** return values, exceptions, side effects, log order, measured timings, access control, and resource state.

Two builds may produce **different bytecode** due to timestamps, source paths, synthetic names, or metadata yet have **equivalent behavior** for all tested requirements. Conversely, two artifacts that both compile cleanly can still differ in advice order and violate security or transactional obligations.

Define clear comparison criteria:

- **Byte-for-byte reproducibility:** artifacts match byte for byte under a controlled build model.
- **Structural equivalence:** join point sets, advice chains, and transformation kinds are equivalent.
- **Behavioral equivalence:** observations permitted by business contracts remain identical.

Do not insist every valid build have identical bytes; however, **unintended structural or behavioral changes** must be detected.

## 4. Why Are Transformations Not Necessarily Commutative?

Let `P` be a program representation, and `W_A`, `W_B` be two transformations. Mathematically, the two orders:

~~~text
Result1 = W_B(W_A(P))
Result2 = W_A(W_B(P))
~~~

**do not necessarily yield the same result**:

~~~text
W_B(W_A(P)) ≠ W_A(W_B(P))
~~~

The inequality sign here represents a **possibility**, not a claim that every pair of weavers differs. If two transformations are independent and the tool defines a stable composition mechanism, they can yield equivalent results.

### 4.1 Point-Selection Interactions

Suppose `W_A` generates an extra `helper()` method and `W_B` selects all method executions in a scope. If `W_B` runs after `W_A`, it **may** see the new helper; if it runs before, the helper does not yet exist. Whether a join point genuinely exists for the helper and whether generated code is selected still depends on the weaver.

In the opposite case, if `W_A` deletes, renames, inlines, or alters descriptors that `W_B` relies on for matching, `W_B` may select a different set of points.

### 4.2 Behavioral Interactions

Suppose `W_A` adds validation and `W_B` adds caching:

~~~text
Validation(Cache(Business))
Cache(Validation(Business))
~~~

In the first structure, outer validation runs before the cache branch. In the second, a cache hit can return early and **skip inner validation**. If validation is a mandatory authorization check, the second order can be unacceptable.

This example illustrates how **advice composition order can affect contracts**, without implying what order any specific AOP tool automatically picks.

### 4.3 Measurement Interactions

~~~text
Timing(Transaction(Business))
Transaction(Timing(Business))
~~~

If timing wraps outside transaction, it can include transaction creation and commit/rollback time. If timing sits inside transaction, measured latency is narrower. Both measurements can be valid **if metric names reflect exact scope**; do not label both "pure business duration."

### 4.4 Exception Interactions

Advice A catches errors and returns a fallback, while advice B relies on exceptions to roll back. If A sits **inside B**, B may see the call return normally; if A sits **outside B**, B may receive the error and roll back before A returns the fallback. Two very different outcomes despite unchanged advice and pointcuts.

Hence, precedence decisions must stem from **business contracts**, not merely how neat log order looks.

## 5. Wrapper "Application Order" Can Reverse "Execution Order"

This is an especially common bug source with custom pipeline builders.

If the algorithm is:

~~~text
chain = Business
for each advice in constructionList:
    chain = Wrap(advice, chain)
~~~

each `Wrap` wraps **outside** the existing chain. Therefore:

~~~text
constructionList = [AUDIT, TIMING]

step 0: Business
step 1: AUDIT(Business)
step 2: TIMING(AUDIT(Business))
~~~

**Addition order:** `AUDIT` then `TIMING`.

**Before execution order:** `TIMING` then `AUDIT`, and finally `Business`.

**After execution order:** `AUDIT` then `TIMING` if both layers proceed and return normally.

This is a consequence of applying **outer** wrapping in a loop. Another builder might use `foldRight`, reverse the list before applying, or insert new additions **inside** the chain. Thus there is no universal formula that "the first element in the list is always outermost."

## 6. Standalone Java 17 Example: Build Order and Output

The following example uses **pure Java wrappers** to explain advice composition structure. It neither declares a pointcut language nor weaves bytecode automatically, and intentionally names `assemble` and `wrap` to show precisely **which construction rule creates which runtime order**.

The program has two illustrative layers `AUDIT` and `TIMING`, a `Business` step, a success branch, and an exception-throwing branch. Each wrapper prepends its name to the returned string, making visible that **nesting order can change return values**, not just log line order.

Save file `WeavingBuildOrderDemo.java`:

~~~java
import java.util.List;
import java.util.Locale;

public class WeavingBuildOrderDemo {
    @FunctionalInterface
    interface Step {
        String run(String input);
    }

    static Step business() {
        return input -> {
            System.out.println("BUSINESS " + input);
            if ("fail".equals(input)) {
                throw new IllegalStateException("refused");
            }
            return input.toUpperCase(Locale.ROOT);
        };
    }

    static Step wrap(String name, Step next) {
        return input -> {
            System.out.println(name + " BEFORE");
            try {
                String innerResult = next.run(input);
                String result = name + "(" + innerResult + ")";
                System.out.println(name + " AFTER " + result);
                return result;
            } catch (RuntimeException error) {
                System.out.println(name + " ERROR "
                        + error.getClass().getSimpleName());
                throw error;
            } finally {
                System.out.println(name + " FINALLY");
            }
        };
    }

    // Note: each iteration creates a wrapper OUTSIDE the existing chain.
    static Step assemble(List<String> constructionOrder) {
        Step chain = business();
        for (String name : constructionOrder) {
            chain = wrap(name, chain);
        }
        return chain;
    }

    static void demonstrate(
            String caseName, List<String> order, String input) {
        System.out.println("CASE " + caseName);
        Step chain = assemble(order);
        try {
            System.out.println("RESULT " + chain.run(input));
        } catch (RuntimeException error) {
            System.out.println("CALLER " + error.getMessage());
        }
    }

    public static void main(String[] args) {
        demonstrate(
                "AUDIT_THEN_TIMING",
                List.of("AUDIT", "TIMING"),
                "ok");
        demonstrate(
                "TIMING_THEN_AUDIT",
                List.of("TIMING", "AUDIT"),
                "ok");
        demonstrate(
                "FAIL",
                List.of("AUDIT", "TIMING"),
                "fail");
    }
}
~~~

Compile and run with JDK 17+:

~~~bash
javac WeavingBuildOrderDemo.java
java WeavingBuildOrderDemo
~~~

Exact stdout of the program:

~~~text
CASE AUDIT_THEN_TIMING
TIMING BEFORE
AUDIT BEFORE
BUSINESS ok
AUDIT AFTER AUDIT(OK)
AUDIT FINALLY
TIMING AFTER TIMING(AUDIT(OK))
TIMING FINALLY
RESULT TIMING(AUDIT(OK))
CASE TIMING_THEN_AUDIT
AUDIT BEFORE
TIMING BEFORE
BUSINESS ok
TIMING AFTER TIMING(OK)
TIMING FINALLY
AUDIT AFTER AUDIT(TIMING(OK))
AUDIT FINALLY
RESULT AUDIT(TIMING(OK))
CASE FAIL
TIMING BEFORE
AUDIT BEFORE
BUSINESS fail
AUDIT ERROR IllegalStateException
AUDIT FINALLY
TIMING ERROR IllegalStateException
TIMING FINALLY
CALLER refused
~~~

### 6.1 Analyzing the Two Construction Orders

First case:

~~~text
assembly: AUDIT → TIMING
result:   TIMING(AUDIT(Business))
~~~

Thus `TIMING BEFORE` appears ahead of `AUDIT BEFORE`; `AUDIT` finishes first and `TIMING` finishes afterward.

Second case:

~~~text
assembly: TIMING → AUDIT
result:   AUDIT(TIMING(Business))
~~~

Same two wrappers and same input `"ok"`, yet results are respectively:

~~~text
TIMING(AUDIT(OK))
AUDIT(TIMING(OK))
~~~

That means composition is **non-commutative** for this example. Changing assembly order alone alters observable output.

### 6.2 Analyzing the Error Branch

In the `FAIL` case, the business body throws `IllegalStateException`. The inner `AUDIT` wrapper observes the error first and runs `finally`, then the outer `TIMING` layer observes the error and runs `finally`. No success `AFTER` line appears because the inner step did not return normally.

The example preserves the original exception. In real AOP, if an around advice catches and **swallows or transforms an exception**, outer layers may see a different result or error type. Therefore, test error paths under **real nesting order**, rather than guessing from advice names.

### 6.3 Limitations of the Example

- `AUDIT` and `TIMING` are just wrapper labels. The program creates no audit store and performs no real timing.
- Prepending names to return values is intentional to illustrate **differences in outcomes**; a production measurement advice typically must **preserve the original result**.
- This is a **runtime assembly model**. You cannot infer a compile-time weaver wraps layers using this exact loop.
- The program registers no pointcuts and wraps only calls through the `Step` chain returned by `assemble`. Do not generalize this to all method-call/execution join points.

## 7. Build Order, Weaving Order, and Advice Precedence Must Be Configured Independently

An AOP system may provide a **precedence** mechanism at the aspect or advice level. Where present, it is typically used to resolve multiple advices matching the same join point. Verify:

1. Does precedence apply across **different aspects** or also across advices within **the same aspect**?
2. Does higher precedence mean **outermost**, running **`before` earlier**, or another rule?
3. When a `before` advice and an `after` advice match together, how is precedence defined?
4. Is **around** supported with `proceed`? If so, outer advice can block inner advice.
5. Do tied or undeclared precedences have a **guaranteed order**?
6. Does the platform treat a configuration list as order of **construction** or order of **execution**?

Never assume:
- Aspect files appearing earlier in a directory run earlier.
- If the compiler reads class A before class B, A has higher precedence.
- Classpath order, alphabetical names, or Reflection order form a precedence contract.
- Smaller numeric priority values always run first; numeric conventions must be checked per platform.
- An `after` always uses the same order as `before`.

### 7.1 In Nested Models, Entry and Exit Run in Opposite Directions

Once the structure is explicitly established:

~~~text
A(B(C(Business)))
~~~

then entry before proceeding is typically:

~~~text
A.before → B.before → C.before → Business
~~~

and upon normal completion:

~~~text
Business → C.after → B.after → A.after
~~~

This is a stack consequence of **around wrappers**, not a claim that all standalone `after` advice kinds always follow that exact order in every mechanism.

### 7.2 Order Can Be a Partial Relation

Critical invariants such as `Security` must run before side effects, or `Transaction` needing to wrap a certain block, can be expressed as **mandatory precedence relations**. Totally ordering every aspect is not always necessary.

Example:

~~~text
Security outside BusinessEffects
Timing may be outside or inside Audit (depending on desired metric)
~~~

If the platform cannot express a required relation, do not rely on incidental ordering; instead combine tightly coupled steps into one advice or a reliable business boundary.

## 8. Ordering and the Set of Observable Join Points

An advanced question is: **does a second weaver see code injected by the first weaver?**

Example:

~~~text
P0 = original classes

W1(P0) = original classes + generated helper
W2(W1(P0)) = W2 can see the helper

W2(P0) = sees only original classes
W1(W2(P0)) = helper is created after W2 finishes
~~~

In a mechanism where `W2` selects all executions and does not exclude helpers, the two orders **can** yield different join point sets. However, some AOP weavers have rules excluding generated code, resolve call/declaration pairs using source semantics, or disallow arbitrary multi-pass chaining like the diagram. Do not assume weaving twice always adds advice twice.

### 8.1 Call Join Points and Execution Join Points

- **Call join points** reside at call-issuing sites, with caller context and call-site signature per the model.
- **Execution join points** reside at supported method-body execution boundaries.

A transformation adding helper calls can change the **call sites** set before the next weaver scans; a transformation adding methods can change the **execution candidates** set. Both effects occur only when supported by the model and not filtered out as generated code.

### 8.2 Generics, Bridges, and Post-Compile Bytecode

In Java, generic type erasure can alter descriptors compared to source signatures; compilers sometimes emit **bridge methods** to preserve override dispatch. If a tool processes bytecode **post-compile**, it may see these members. Yet Reflection seeing a bridge does not prove AOP treats the bridge as a separate execution join point.

Distinguish:
- **Compiler-generated output:** existence of bridge/synthetic members in class files.
- **Weaver selector:** which members count as join points and which pointcuts match.
- **Transformation order:** which members are created/modified before selectors run.

Never inspect method counts in bytecode alone and deduce advice execution counts.

## 9. Incremental Builds and Inconsistent Weaving Results

**Incremental builds** recompile or reweave only items marked changed. That speeds up builds while creating dependency-management responsibilities:

- If an **aspect changes**, which classes subject to its pointcuts need reweaving?
- If a **class adds a new method** within a pointcut's scope, does the build detect it and update woven results?
- If **an annotation or signature** changes, are cached matches still valid?
- If **precedence** configuration changes, must artifacts containing multiple aspects' advice be regenerated?
- If a tool already transformed a class, next time does it read the **original class** or the **woven class**?
- If a build cache exists, does the cache key include **weaver version, configuration, and all relevant aspect declarations**?

An incremental pipeline with incomplete dependency tracking can emit **stale artifacts**: one class still carries the previous build's advice order while another is woven under new config. The program may still run, causing bugs to surface only on certain call paths.

**Do not assume "running build again" always clears state.** Proper intermediate artifact handling, dependency graphs, and invalidation are required; when in doubt, compare against a **clean build** from the same source and config.

### 9.1 Repeated Weaving and Idempotency

If transformation `W` adds instrumentation, never assume:

~~~text
W(W(P)) == W(P)
~~~

Some implementations add duplicate code when run twice, doubling logs or metrics; some weavers have markers, reject reweaving, or guarantee safe repeated weaving within supported scope.

The pipeline must clearly specify:
- Whether input to each pass is guaranteed to be **unwoven** artifacts.
- Whether the tool supports reweaving, and under what limits.
- Whether markers/metadata identify already-woven artifacts.
- How to test for duplicate advice, changed order, or missed points.

Do not try "weaving again to be sure" onto live artifacts without knowing the weaver's support policy.

### 9.2 Classes Generated After the Weaving Step

If a bytecode generator or code generator emits new classes **after** a compile-time weaver ran, new classes may go unwoven in that pass. Conversely, classes generated **before** may enter the candidate set if scanned.

In load-time models, classes generated and loaded later can undergo transformation under active config. Even so, that does not automatically guarantee classes created across multiple class loaders receive identical treatment.

## 10. Reproducibility of Weaving Results

To compare two builds, control **complete inputs**, not just repository commits:

| Factor | Why it matters |
| --- | --- |
| Compiler/JDK version | Bytecode, synthetic/bridge methods, and certain metadata can differ |
| Weaver version | Point selectors, generated code, and bug fixes can differ |
| Aspect/pointcut declarations | Determine join point set and advice |
| Precedence rules | Determine behavior when multiple advices match |
| Classpath/module path | Types, classes, libraries, and dependencies present at build time |
| Pipeline ordering | Which transform sees representations before/after |
| Generated sources/classes | Which elements exist prior to the weaving pass |
| Build cache/incremental state | Whether artifacts regenerate properly after changes |
| Runtime agent/class loader | With load-time weaving, class loading config has impact |
| Build parameters/profiles | Conditions toggling instrumentation and target environments |

A verification process can:
1. Record tool versions and precedence configs.
2. Perform a clean build from known sources.
3. Export **matched join point reports** or weaving logs if supported by the tool.
4. Run tests for advice ordering, results, and exceptions.
5. Compare against an incremental build from the same source.
6. Inspect both concrete class artifacts and actual call paths, not just "BUILD SUCCESS."

### 10.1 What Do Artifact Hashes Mean?

Artifact hashes tell whether two files are **byte-identical**. If hashes differ, investigate whether due to timestamps/metadata or code differences. If hashes match, the artifacts are byte-identical; yet runtime outcomes can still depend on **agents, classpath, configs, and class-loading environments**.

Hashes **do not replace** behavioral tests, especially with load-time weaving or runtime-generated proxies.

## 11. Conflicts Between Multiple Aspects and Multiple Instrumentation Tools

Beyond multiple advices, an application may use **multiple code transformers**: an AOP weaver, coverage tracker, profiler, tracing agent, or bytecode enhancer.

Tools can:
- Insert helper methods or fields.
- Modify calls or exception-handling bytecode.
- Generate try/finally blocks and alter stack/metadata.
- Generate proxies or alter dispatch paths.
- Require inputs in a specific class-file format.

Running two tools in a different order can cause one tool to scan **already-instrumented code** instead of original code. Duplicate logs, higher cost, verification errors, lost matches, or missing metadata may result.

**Prevention:**
- Read compatibility contracts and application-order guidance published by **the tools themselves**.
- Use only pipelines with explicit ordering tested on specific versions.
- Avoid implicit configs or unguaranteed runtime agent ordering.
- Track input/output artifact identity at each pass.
- Test error paths, resource cleanup, and concurrency, not just "the method still returns the right string."

Not every pair of transformations conflicts; the goal is **identifying interactions that can alter point sets or semantics**.

## 12. Security and Transaction Consequences

### 12.1 Security Requires Unbypassable Boundaries

Consider the structure:

~~~text
Cache(Authorize(Business))
~~~

If caching sits outside and can return early on a hit, inner `Authorize` **does not run**. If every request must be checked for authorization, this is an architectural bug even though each advice is written correctly.

The structure:

~~~text
Authorize(Cache(Business))
~~~

places authorization checks ahead of the cache branch; still, ensure all protected entry points pass through the outer layer and policies evaluate on trusted data.

When build/weaving alters wrapping order, the invariant "authorize before disclosing data" can be broken with zero compile errors.

### 12.2 Transactions and Retries

Two orders:

~~~text
Retry(Transaction(Business))
Transaction(Retry(Business))
~~~

can create different semantics:

- Outer Retry can create **a separate transaction per attempt**, if transaction assembly truly opens/closes transactions around each `proceed`.
- Outer Transaction can hold **one transaction boundary** across multiple attempts, letting earlier failures affect state in later attempts.

Never conclude from advice names alone that retry always creates a fresh transaction; it depends on transaction APIs and how advice manages real resources. For side-effecting operations, account for idempotency and rollback policies.

### 12.3 Auditing and Weaving Results

Audit advice sitting inside a short-circuiting layer may miss requests returned early. Outer audit advice can record every request reaching the outer layer, while still needing to limit sensitive data collected.

"Having an audit aspect" does not prove all auditable events are recorded. You must know **where weaving occurred and advice position in the chain**.

## 13. Testing Architecture Rather Than Just Testing Build Success

A minimal test matrix:

| Scenario | What to prove |
| --- | --- |
| Two advices match one execution join point | Entry/exit order matches published precedence |
| Change wrapper listing order | Output changes per assembly algorithm, or stays unchanged under explicit ordering rules |
| Add new class/overload | Pointcut matches intended points, neither missing nor over-matching |
| Aspect changes pointcut | Incremental build invalidates affected artifacts |
| Clean vs. incremental build | Advice structure and behavior are equivalent |
| Re-run weaver on already-woven artifact | No unintended duplicate behavior outside supported contract |
| Error in business logic | Error/finally advice and original exception follow proper order |
| Around short-circuit | Inner advice does not run; invariants remain protected |
| Calls via proxy vs. direct calls | Know which paths are instrumented |
| Class loaded before/after weaving agent | Load-time scope matches real configuration |
| Multiple tools transform same class | No lost metadata, broken stack, or unintended behavior change |
| Security/transactions/audit | Mandatory constraints hold under effective order |

### 13.1 Using Traces to Verify Order

Collect a sequential event list **within a single synchronous test**:

~~~text
[
    "Security.before",
    "Transaction.before",
    "Business",
    "Transaction.after",
    "Security.after"
]
~~~

That is an **expected trace of a defined nested structure**, not the default order of every AOP system. With multiple threads or asynchronous logging, log line order at a collector may not reflect full execution relationships; use trace/correlation IDs and properly scoped assertions.

### 13.2 Comparing Artifacts and Behavior

Where possible, perform two verification tracks:

- **Structural verification:** list of woven join points/advices, generated code kinds, and application sites; can use weaver reports, bytecode inspection, or tool-emitted metadata.
- **Behavioral verification:** test entry, exit, exceptions, short-circuiting, retries, and side effects.

A snapshot of final code or a single log test is not enough to prove an entire security policy remains intact.

## 14. Common Misunderstandings

1. **"Building A before B means A runs `before` ahead of B."** Not necessarily; precedence and composition algorithms determine effective order.
2. **"Adding a wrapper first means it is the outermost wrapper."** False with `chain = Wrap(next, chain)` as in the example; items added later sit outside.
3. **"Compile-time weaving is always better than runtime weaving."** Each timing has trade-offs in join point sets, flexibility, performance, and operations.
4. **"Two transformations can be swapped with no impact."** Not certain: they may not commute and may alter join point sets.
5. **"Having a bridge method definitely adds execution advice."** False if the model excludes bridges or defines join points differently.
6. **"Successful clean and incremental builds are equivalent."** Only when invalidation and inputs are handled properly; compare them.
7. **"Weaving once more surely changes nothing."** There is no universal idempotency guarantee.
8. **"Changing build order changes advice priority in all tools."** False; many tools determine precedence independently of build order.
9. **"Identical class files mean runtime weaving/proxies are definitely identical."** Runtime agents, class loaders, and configs can change intercepted classes.
10. **"Checking weaving results only needs comparing hashes."** Different hashes do not prove wrong behavior; identical hashes do not cover differing runtime conditions.
11. **"`after` order matches `before` order."** In nested wrappers, exit generally reverses entry.
12. **"All advices run because all match the pointcut."** Outer advice may stop proceeding, or the call path may not be woven.
13. **"Adding an aspect only affects itself."** A new aspect can change ordering, transaction boundaries, or exception states of existing layers.
14. **"Relying on generated class names as permanent build rules."** Generated classes, synthetic names, and compiler ordering can vary across tools/versions.

## 15. Weaving Pipeline Design Checklist

When introducing AOP to a build or changing weaving architecture, document:

- [ ] **Join point kinds** actually needed: call, execution, or tool-supported types.
- [ ] **Weaving timing:** source, compile-time, post-compile, load-time, runtime proxy, or multi-step.
- [ ] **Input to each step:** source, unwoven classes, or already-instrumented classes?
- [ ] **Transformation ordering:** which tool runs first, and what guarantees it?
- [ ] **Precedence rules:** which aspect/advice wraps outside, tie-breakers, and equal-priority cases.
- [ ] **Generated code and generics:** are bridge/synthetic/generated methods accounted for?
- [ ] **Build dependencies:** does changing aspects/pointcuts/precedence reweave affected classes?
- [ ] **Reweaving:** does the mechanism support reweaving or risk duplicate injection?
- [ ] **Reproducibility:** are JDK version, weaver, classpath, config, and cache keys pinned?
- [ ] **Business invariants:** do auth, transactions, audit, retry, and cleanup remain valid if order shifts?
- [ ] **QA:** are before/after order, success/error, short-circuit, and direct/proxy paths tested?
- [ ] **Observability:** is there evidence from artifacts or weaving reports alongside runtime traces?

## 16. Reasoning Exercises

### Exercise 1: Sequential Wrapping Builder

Given:

~~~text
pipeline = Business
pipeline = Wrap(Log, pipeline)
pipeline = Wrap(Security, pipeline)
~~~

**Question:** which layer runs `before` first?

**Answer:** `Security` wraps outside `Log`, so in the standard wrapper model: `Security.before → Log.before → Business`. On success, post-processing on the exit path is typically `Log.after → Security.after`.

### Exercise 2: Two-Pass Weaving

`W1` generates an extra `helper()` method; `W2` selects method executions by name/scope. Does switching from `W2(W1(P))` to `W1(W2(P))` guarantee keeping the same point set?

**Answer:** No. `W2` may see `helper` in the first order and not see it in the second. Yet the final outcome still depends on `W2`'s join point / generated-code rules; do not assume every helper is woven.

### Exercise 3: Precedence and File Order

A program has aspects Audit and Timer. Filename Audit precedes Timer in the directory. Is that enough to determine Audit runs before Timer?

**Answer:** No. File/directory order is not a precedence contract unless explicitly defined by the tool, which is generally unsafe to rely upon in design.

### Exercise 4: Same Code, Different Build

A clean build runs properly, while an incremental build after changing a pointcut misses advice on one class. What possibilities should be checked?

**Answer:** Invalidation of classes affected by the pointcut, cache keys, stale woven artifacts, build order, generated class lists, and whether weaver configuration was included in rebuild decisions.

### Exercise 5: Reordering Creates a Security Bug

A cache is moved from inside to outside the authorization layer. Cache hits do not proceed. What problem can occur?

**Answer:** Authorization sitting inside cache may not run on hits, allowing unauthorized callers to receive data unless equivalent checks exist. Precedence must be redefined to ensure authorization checks run before returning data.

### Exercise 6: Calling Proceed Multiple Times

A Retry advice wraps outside Transaction and calls continuation three times. Can you immediately say three transactions are created?

**Answer:** Only if the composition actually lets each continuation enter a fresh transaction region and the runtime provides those semantics. Do not infer from advice names; test transaction scope.

## 17. Conclusion

**Build order** defines the steps creating and transforming the program; **weaving order** defines which transformation sees which representation; **precedence** defines how advices are composed; and **execution order** reflects the effective chain when the program runs.

The four orders are related yet distinct. When transformations are **non-commutative**, changing order can alter final code, join point sets, or return results. When an AOP mechanism defines precedence and a stable pipeline, reordering file processing **may not affect** runtime behavior. What requires verification is **artifacts, woven point sets, and runtime invariants**, particularly with multiple aspects, multiple weavers, incremental builds, or proxy/runtime weaving.

**Remember:** Never guess advice order from filenames, compile order, or declaration order. Read the weaving mechanism's contract, explicitly describe the composition algorithm, test both success and error paths, and compare clean vs. incremental builds to ensure weaving results match intent.
