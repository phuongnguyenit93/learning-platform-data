# Precedence and Arbitration Rules When Multiple Aspects Conflict

In **Aspect-Oriented Programming (AOP)**, a **join point** can be selected by multiple **pointcuts** and affected by multiple **advices** belonging to different **aspects**. For example, a business invocation may simultaneously be guarded by authorization, caching, transaction, retry, audit, and tracing aspects. Each of those aspects has a reason to exist, yet **the coordination order determines which behaviors run first, which behaviors may be skipped, and what final result/exception the caller receives**.

Without defining **precedence** and conflict arbitration rules, a program may still compile successfully yet:
- Return cached data before checking authorization.
- Record incomplete audit logs because an outer layer short-circuits.
- Measure duration with a scope that does not match the metric name.
- Swallow exceptions so the transaction fails to see the error and roll back.
- Retry an entire operation with side effects without ensuring idempotency.
- Run validation after data has already been written or events emitted.
- Produce different outcomes when aspect wiring or build configuration changes.

This lesson explains how to reason about **precedence, entry/exit order, selection and behavior conflicts, mandatory constraints, ties/cycles, fallbacks, and testing** in AOP in general. **There is no universal precedence declaration syntax or numeric priority convention**. The Java 17 example uses plain Java wrappers to transparently express the composition mechanism; it is an illustrative model, not a claim that every weaver implements it that way.

## 1. Foundational concepts: multiple aspects affecting one join point

Terms to separate:

- **Join point:** a point in program execution where an AOP model can intervene, such as method call or method execution if supported.
- **Pointcut:** an expression selecting the points to be intercepted; different pointcuts can select the same point.
- **Advice:** behavior executed at the selected join point, e.g., before, after returning, after throwing, after/finally, or around.
- **Aspect:** a unit grouping pointcuts/advices, possibly with its own state/lifecycle.
- **Weaving:** how advices are integrated into the program via compiler, binary transformation, class loading, or proxies/wrappers.
- **Precedence / order:** priority relationships determining how advices are composed, ordered, or entered into the execution chain under the platform's contract.
- **Conflict resolution:** policy specifying what to do when multiple aspects match together, have opposing constraints, have equal priority, block continuation, or alter results/exceptions.

For example, a business operation `AccountService.transfer(...)` may match these concerns:

~~~text
Authorization: verify principal and permissions on the account
Validation:    verify request validity
Transaction:   establish data write boundary
Audit:         record allowed trace evidence
Tracing:       create a span for the call
Retry:         retry certain transient failures
~~~

**Matching together does not mean all of them always run**. If an outermost around advice does not call next, inner advices may not be entered; if an advice catches an exception and returns a fallback, outer layers may see a success branch instead of an error.

## 2. Distinguishing four kinds of order

| Concept | Question | Identical to runtime execution order? |
| --- | --- | --- |
| **Build-time processing order** | Does the weaver read aspect A or B first? | Not by default; the weaver may apply its own precedence |
| **Advice composition order** | Which aspect wraps outside / is evaluated first? | Determines structure, but requires knowing the advice kind |
| **Entry execution order** | Which before / around-entry sees the invocation first? | Typically outer → inner in wrapper models |
| **Exit execution order** | Which after/finally completes first? | Typically inner → outer in nested wrappers |

Take an around chain:

~~~text
A(B(C(Business)))
~~~

If A, B, and C all call the continuation exactly once without blocking:

~~~text
A.before
B.before
C.before
Business
C.after
B.after
A.after
~~~

The result is that **entry order and exit order are reversed**. If C throws an error, the after-success logic of C and outer layers does not automatically run; only error/finally handling code gets a chance to run as written.

**Be careful with non-around advices:** an AOP language may govern how before and after are ordered independently, for instance based on precedence or declaration order within the same aspect. Do not treat the wrapper diagram as the standard for every tool. To be certain, read the precedence contract of the model in use and verify actual behavior.

## 3. Priority is a composition rule, not inherently a numeric rule

A system might describe:

~~~text
AUTH > TX > AUDIT > METRICS
~~~

The `>` symbol here is **locally defined by convention** as “wraps outside / has higher precedence in the chain under consideration”. It does not mean:
- Higher numeric priority values always take precedence over lower ones.
- An aspect compiled earlier runs its `before` first.
- All advice types use the same sorting rule.
- Advices inside the same aspect are ordered identically to calls across different aspects.
- A high-priority aspect automatically runs on every call path, even paths bypassing the join point.

Some models use declaration order, some use numeric priority, some use before/after relations or dedicated directional specifications. The key is to **explicitly state the exact semantics of priority in words before using it**.

### 3.1 Aspect-level and advice-level precedence can differ

One aspect can have multiple advices matching one join point. Ordering rules **between aspects** can differ from ordering rules **between advices within one aspect**; some languages also have rules on advice kind, declaration location, or indeterminacy when two advices share the same condition.

Therefore specify:
- Does precedence apply only **across aspects** or also **within one aspect**?
- Does the outer around call `proceed` or not?
- Which side is `before` composed onto relative to `around`?
- What order do `after-returning`, `after-throwing`, and `finally` take after the call ends?
- With equal priority or undeclared order, is the order guaranteed?

If the tool does not guarantee a deterministic order for a critical case, that is a **design risk**; do not rely on the current system “happening to run right”.

### 3.2 Building a verifiable rule

A self-designed model might use:
1. Each rule is assigned a **distinct priority level**.
2. A **higher** numeric level (by local convention) means **outermost**.
3. Sort descending by priority.
4. Wrap from the **last element back to the first** to ensure the outermost wrapper is as intended.
5. If two rules share the same priority, **fail fast** unless an approved tie-break policy exists.
6. Verify security/side-effect constraints after composition.

This is the **rule of an illustrative builder**, not a universal law of AOP. The goal is producing deterministic results and letting readers verify the order directly from code.

## 4. Nesting order decides who gets to run

A chain:

~~~text
Outer(Middle(Inner(Business)))
~~~

has three key cases:

**Success path:** Outer enters first, Inner runs closest to the business logic; upon returning, Inner finishes before Outer.

**Error path:** advices already entered can observe the exception on the way back; if Inner converts the exception into a result, Outer may no longer see an error.

**Short-circuit path:** if Outer returns early without calling Middle, Middle/Inner/Business **do not run**; Outer itself may still run whatever cleanup it manages.

Thus, the statement “A has higher priority than B” must be interpreted specifically: does A wrap outside B? Does A have authority to skip B? Can A turn an error into a result?

### 4.1 Wrapper construction order can be the reverse of execution order

Suppose:

~~~text
chain = Business
chain = Trace(chain)
chain = Cache(chain)
chain = Auth(chain)
~~~

Result:

~~~text
Auth(Cache(Trace(Business)))
~~~

`Auth` is **added last**, yet sits **outermost** and enters first. If a builder uses `chain = Wrap(newAdvice, chain)`, you cannot treat list iteration order as runtime BEFORE order without knowing whether the builder iterates forward or backward.

Another weaver might analyze all aspects and build a precedence graph before generating artifacts rather than looping over wrappers like above.

## 5. What types of conflicts exist?

### 5.1 Before/after ordering conflicts

A must run before B, yet current precedence places B outside A. For example, authorization must precede cache returning personal data; if cache sits outside and returns a hit, authorization can be bypassed.

### 5.2 Selection conflicts

Two pointcuts overlap and both apply advice to one method, leading to:
- Logging/metrics counted twice.
- Two validation rules with differing behavior.
- Two transaction/retry wrappers not designed to nest.
- An overly broad pointcut selecting an advice's own helper code, causing reentrancy.
- A helper method or bridge method unexpectedly included or omitted depending on the weaver.

**Selection conflict differs from order conflict.** Changing precedence does not fix a pointcut that selected the wrong set of join points; you must fix the match rule or separate responsibilities.

### 5.3 Data mutation conflicts

One advice normalizes parameters into format X; another expects original format Y. If run in a different order, business data or cache keys can differ. An advice modifying the return value can also cause an outer advice to see a different response.

Not every AOP platform allows around advice to alter args or call next multiple times. Check the continuation and type contracts.

### 5.4 Exception handling conflicts

For example:
- `ErrorTranslator` converts infrastructure exceptions into business errors.
- `Transaction` advice needs to see errors to roll back.
- `Retry` advice selects certain transient error types.
- `Audit` advice wants to record both errors and successes.

If Translator swallows an exception **before** Transaction can observe it, the transaction may consider the call successful. Conversely, if Retry sits outside Transaction and each attempt creates a new transaction, the semantics differ from Retry sitting inside a single long-lived transaction. You cannot decide from aspect names alone; you must know **the error path and side effects**.

### 5.5 State conflicts

Two aspects may concurrently mutate a shared cache, registry, thread context, or tracing data. Priority does not automatically solve race conditions. Synchronous order within one thread does not ensure integrity when multiple threads run concurrently; thread-safety, ownership, and state lifecycle are required.

## 6. Arbitration rules that can be applied

A **set of arbitration rules** should be written as part of the design, not left to chance. Useful rule categories:

| Rule | Interpretation | Use case |
| --- | --- | --- |
| **Must precede** | A must wrap outside or perform checks before B's specific behavior | Authorization before cache returns data |
| **Must follow** | B may only run after A completes its condition | Audit after outcome is known |
| **Must surround** | A must enclose all of B's logic, including error/cleanup branches | Measuring end-to-end latency |
| **Mutual exclusion** | Two aspects must not instrument the same point in the same way | Two incompatible retry mechanisms |
| **Merge responsibilities** | Two functions are too interdependent to order independently | Validation and normalization sharing a single precondition |
| **Separate scopes** | Refine pointcuts to eliminate unwanted overlap | Avoiding double logging |
| **Reject on missing order** | Missing or colliding priority makes config fail fast | Security/transaction needing guaranteed order |
| **Partial order constraints** | Publish only the pairs that genuinely have a relationship | Metrics and audit can be independent |
| **Controlled retryability** | Allow retry when errors belong to the right class and operation is idempotent | Temporary failure |
| **Contract preservation** | Do not alter return/throw unless policy permits | Observation-only logging/metrics |

**Important:** “highest priority” does not always mean “allowed to skip everything else”. For mandatory audit or security, an invariant is needed: whether cache hit, deny, retry, or fallback, **every path must fulfill its corresponding obligation**.

### 6.1 Fail-fast or automatic tie-break?

For equal-priority conflicts there are two directions:
- **Fail fast:** refuse startup/configuration build if order is required but ambiguous. Makes issues easy to catch early, especially in auth/transaction.
- **Stable tie-break:** e.g., based on explicit declaration order or a stable ID, but only when ties are **semantically permissible**. An arbitrary tie-break can mask design bugs.

**Do not use hash map order or uncontracted reflection results as a security tie-break.** Results that appear stable in one run are not guaranteed across versions/JVMs/builds.

### 6.2 When is a total order not needed?

If two advices independently emit metrics via safe mechanisms without altering results, and order does not affect meaning, only a **partial order** among dependent pairs may be needed.

For example:

~~~text
Auth must precede Cache
Transaction must surround Mutation
Tracing may be outer or inner depending on metric scope
~~~

A valid partial order does not necessarily pin a unique position for every aspect. However, where observed output can differ—such as tracing scope—you must **clearly define the metric being measured** before accepting multiple orders.

## 7. Precedence relations as a graph and cycle handling

Each constraint `A -> B` can denote “A must sit outside / precede B” under the agreed convention. The constraint set forms a **directed graph**.

Valid example:

~~~text
Authorization -> Cache
Authorization -> BusinessEffects
Transaction   -> BusinessEffects
Audit         -> BusinessEffects
~~~

A topological order can be produced if the graph **has no cycles**. Topological order may not be unique if some pairs have no relation; every valid outcome must still preserve all constraint edges.

Conflicting example:

~~~text
A -> B
B -> C
C -> A
~~~

No linear order satisfies all three constraints. A proper builder should **detect the cycle and report a configuration error** instead of ignoring an edge, sorting alphabetically, or silently producing improper behavior.

### 7.1 Conceptual arbitration algorithm

~~~text
input: set of aspects + set of mandatory constraints
validate pointcut overlap and incompatible rules
construct directed precedence graph
if graph contains a cycle:
    reject configuration and report the cycle
compute topological order under the documented convention
for unconstrained ties:
    use an approved explicit stable policy or require more constraints
compose selected advice into an effective chain
assert protected invariants through success/error/short-circuit paths
~~~

This is **pseudocode**, not the API of any AOP tool. If a mechanism only supports **numeric priority**, required relations may have to be mapped to non-colliding numbers; if it cannot guarantee a mandatory constraint, update the architecture or move the protected responsibility to another boundary.

### 7.2 Do not create cycles by misdescribing semantics

A requirement like “Tracing must run before business and also after business” **is not** a cyclic precedence relation: it can be a single around advice with before and after parts. Express the requirement as **surrounding scope**, not two edges `Tracing -> Business` and `Business -> Tracing` treated as a conflict.

The graph describes **layer placement**, whereas a single layer can have both an entry phase and an exit phase. Distinguishing the two prevents false cycle reports.

## 8. Java 17 example: precedence, ties, and short-circuiting

The Java example below **does not use a special AOP compiler**. It constructs a wrapper chain with around-advice semantics in Java 17, using the **local convention that higher numeric priority => more outer wrapper**. The builder sorts by descending priority and wraps **from the end of the list back to the front**.

Three concerns:
- `AUTH`: checks the request; rejects ID `deny` before letting execution continue.
- `CACHE`: returns early for ID `cached`; if not a hit, proceeds.
- `TRACE`: logs before/after/error/finally when execution reaches that layer.

The example includes a **safe** configuration `AUTH > CACHE > TRACE`, a **risky** configuration `CACHE > AUTH > TRACE`, and a check for **duplicate priorities**. The results show why assembly order is not a decorative detail.

Save the file `AspectPrecedenceDemo.java`:

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Collectors;

public class AspectPrecedenceDemo {
    @FunctionalInterface
    interface Action {
        String run(String id);
    }

    @FunctionalInterface
    interface Wrapper {
        Action wrap(Action next);
    }

    record Rule(String name, int priority, Wrapper factory) {}

    static Action business() {
        return id -> {
            System.out.println("BUSINESS " + id);
            if ("fail".equals(id)) {
                throw new IllegalStateException("failed");
            }
            return "OK:" + id;
        };
    }

    static Action authorize(Action next) {
        return id -> {
            System.out.println("AUTH CHECK");
            if ("deny".equals(id)) {
                System.out.println("AUTH REJECT");
                throw new SecurityException("forbidden");
            }
            return next.run(id);
        };
    }

    static Action cache(Action next) {
        return id -> {
            if ("cached".equals(id)) {
                System.out.println("CACHE HIT");
                return "CACHED:cached";
            }
            System.out.println("CACHE MISS");
            return next.run(id);
        };
    }

    static Action trace(Action next) {
        return id -> {
            System.out.println("TRACE BEFORE");
            try {
                String result = next.run(id);
                System.out.println("TRACE AFTER");
                return result;
            } catch (RuntimeException error) {
                System.out.println("TRACE ERROR "
                        + error.getClass().getSimpleName());
                throw error;
            } finally {
                System.out.println("TRACE FINALLY");
            }
        };
    }

    static Action compose(List<Rule> specs) {
        List<Rule> ordered = new ArrayList<>(specs);
        ordered.sort(
                Comparator.comparingInt(Rule::priority).reversed()
                        .thenComparing(Rule::name));

        for (int i = 1; i < ordered.size(); i++) {
            if (ordered.get(i - 1).priority()
                    == ordered.get(i).priority()) {
                throw new IllegalArgumentException(
                        "ambiguous priority");
            }
        }

        System.out.println("ORDER " + ordered.stream()
                .map(Rule::name)
                .collect(Collectors.joining(">")));

        Action result = business();
        for (int i = ordered.size() - 1; i >= 0; i--) {
            result = ordered.get(i).factory().wrap(result);
        }
        return result;
    }

    static void scenario(String name, Action action, String id) {
        System.out.println("CASE " + name);
        try {
            System.out.println("RESULT " + action.run(id));
        } catch (RuntimeException error) {
            System.out.println("CALLER "
                    + error.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) {
        Action safe = compose(List.of(
                new Rule("TRACE", 10, AspectPrecedenceDemo::trace),
                new Rule("CACHE", 20, AspectPrecedenceDemo::cache),
                new Rule("AUTH", 30, AspectPrecedenceDemo::authorize)));

        scenario("safe-normal", safe, "ok");
        scenario("safe-cached", safe, "cached");
        scenario("safe-denied", safe, "deny");
        scenario("safe-error", safe, "fail");

        Action risky = compose(List.of(
                new Rule("AUTH", 20, AspectPrecedenceDemo::authorize),
                new Rule("TRACE", 10, AspectPrecedenceDemo::trace),
                new Rule("CACHE", 30, AspectPrecedenceDemo::cache)));
        scenario("risky-cached", risky, "cached");

        System.out.println("CASE duplicate-priority");
        try {
            compose(List.of(
                    new Rule("AUTH", 10, AspectPrecedenceDemo::authorize),
                    new Rule("CACHE", 10, AspectPrecedenceDemo::cache)));
        } catch (IllegalArgumentException error) {
            System.out.println("CONFIG " + error.getMessage());
        }
    }
}
~~~

Compile and run on JDK 17+:

~~~bash
javac AspectPrecedenceDemo.java
java AspectPrecedenceDemo
~~~

Expected stdout **for the exact Java 17 program above**:

~~~text
ORDER AUTH>CACHE>TRACE
CASE safe-normal
AUTH CHECK
CACHE MISS
TRACE BEFORE
BUSINESS ok
TRACE AFTER
TRACE FINALLY
RESULT OK:ok
CASE safe-cached
AUTH CHECK
CACHE HIT
RESULT CACHED:cached
CASE safe-denied
AUTH CHECK
AUTH REJECT
CALLER SecurityException
CASE safe-error
AUTH CHECK
CACHE MISS
TRACE BEFORE
BUSINESS fail
TRACE ERROR IllegalStateException
TRACE FINALLY
CALLER IllegalStateException
ORDER CACHE>AUTH>TRACE
CASE risky-cached
CACHE HIT
RESULT CACHED:cached
CASE duplicate-priority
CONFIG ambiguous priority
~~~

### 8.1 Reading the output: normal case

In `safe-normal`, the order `AUTH > CACHE > TRACE` produces:

~~~text
AUTH CHECK -> CACHE MISS -> TRACE BEFORE -> BUSINESS
                                     |
                                    return
                                     v
                              TRACE AFTER
                              TRACE FINALLY
~~~

`AUTH` runs before cache; `TRACE` on the inside only measures **calls that actually pass through cache**. If the tracing goal is measuring total time from caller entry until cache returns, this `TRACE` placement **fails to meet** the requirement because cache-hit branches bypass it.

### 8.2 Reading the output: safe and unsafe cache hits

`safe-cached` still prints `AUTH CHECK` **before** `CACHE HIT`. `risky-cached` prints only `CACHE HIT`: inner Authorization **is not called**.

In the demo, the mock cache chain returns a fixed value for an ID and **does not handle real user data**. This is purely an ordering illustration. In a real system, cache keys, policies, and access control must also be accurate per principal/tenant/resource.

### 8.3 Reading the output: denial and exception

For `safe-denied`, AUTH throws `SecurityException` before continuation; CACHE, TRACE, and BUSINESS are never entered. If auditing must record **every denial**, audit must sit at a suitable boundary (e.g., wrapping outside authorization) or be called explicitly within the denial branch itself.

For `safe-error`, TRACE has entered and sees `IllegalStateException`, so it prints `TRACE ERROR` and then `TRACE FINALLY`. There is no `TRACE AFTER` because the target did not return normally.

### 8.4 Duplicate priority is a design decision

The example's builder **does not silently guess** between two rules with the same number: it throws `IllegalArgumentException("ambiguous priority")`. This is a safeguard convention of the demo itself, **not mandatory default behavior for all AOP tools**.

In a real system, ties between two independent advices may be permitted; however, for security/transaction interactions, require explicit ordering or prove both orders preserve the contract. Alphabetical class name order is only a policy when **published and approved**; it carries no security value on its own.

### 8.5 Caveats to remember

- This example only **builds plain Java wrappers**; it does not declare pointcuts for a weaver.
- Higher `priority` on the outside is a **self-defined rule**; do not infer similar syntax/notation in all AOP frameworks.
- In the demo, CACHE intentionally short-circuits and AUTH only rejects ID `deny`; it is not real authentication/authorization.
- There are no production transactions, retries, audit stores, logging backends, sensitive data, or concurrency.
- It does not prove every independent `before` and `after` in an AOP language orders identically to these method wrappers.
- Calling `business()` directly bypasses all wrappers; proxy/delegation coverage differs from direct bytecode transformation at method execution.

## 9. Arbitrating conflicts among authorization, cache, and audit

This is an area prone to security vulnerabilities.

### 9.1 Authorization must also protect cache hits

If a cache contains identity- or permission-dependent data, the chain:

~~~text
Cache(Authorize(Business))
~~~

allows the outer cache to return results without calling inner `Authorize`. This design **violates** the invariant “every read is protected by an authorization check before returning data” unless Cache itself has an equivalent, verified authentication/authorization mechanism.

A clearer structure:

~~~text
Authorize(Cache(Business))
~~~

Yet you must still ensure every caller needing protection goes through the outer boundary; if there is a direct call to the target or unprotected cache, wrapper ordering cannot save it.

### 9.2 What does Audit need to record?

If the audit requirement is **every allow/deny decision**, placing Audit inside Authorization and letting it record only upon continuation is insufficient:

~~~text
Authorization(Audit(Business))
~~~

The denial branch may never invoke Audit. You must determine:
- Does Audit record **request attempts** or **business successes**?
- Must **denied requests** also be recorded?
- Must cache hits/fallbacks/exceptions be recorded?
- What minimal data may be retained?
- By what standard must events be emitted before/during/after side effects?

Never blindly log tokens or raw arguments just because an aspect sits on the outside. **Correct ordering and data minimization are two separate requirements**.

### 9.3 Do not turn access control into “best effort”

A security advice that only logs a warning and calls `proceed` when permission is missing provides no blocking guarantee. For security boundaries, define **fail-closed** behavior when permissions cannot be verified (per appropriate business policy) and test all exit paths.

## 10. Transactions, retries, exceptions, and precedence

A complex interaction often looks like:

~~~text
Retry(Transaction(Business))
Transaction(Retry(Business))
~~~

If Retry sits outside Transaction and calls the continuation three times, **each attempt may go through a new Transaction region**, provided Transaction actually starts/ends a transaction per continuation call. If Transaction sits outside Retry, the attempts may occur **within a single transaction boundary**, altering rollback/commit semantics.

You cannot draw firm conclusions solely from the names `Retry` and `Transaction`: you need to know the real implementation, transaction propagation mechanism, which error types are retried, and constraints once operations have caused side effects.

### 10.1 Error branches must be defined

Pseudocode:

~~~text
around retry:
    for attempt in 1..max:
        try:
            return proceed()
        catch transientError:
            if canRetrySafely(attempt): continue
            else: throw
~~~

If Retry advice **swallows all exceptions** without classifying them, it can repeat deterministic validation errors or side effects that succeeded on the first try whose response was lost. You need:
- Only retry potentially transient errors.
- Bounded attempts and backoff.
- Deadlines/cancellation.
- Idempotency or deduplication when needed.
- Clear distinction between logical call count and target execution count.

### 10.2 Exception translation and rollback

Suppose:

~~~text
Transaction(Translate(Business))
Translate(Transaction(Business))
~~~

In the first structure, if `Translate` catches an error and returns a **successful fallback**, the outer Transaction may view the call as a success and commit, unless transaction policy has an independent rollback signal.

In the second structure, Transaction can see the original error, decide to roll back, and then outer Translate maps the error into an appropriate response.

These are **possibilities under nested logic**, not a guarantee that every transaction manager behaves this way. If a transaction is marked rollback-only or has other rules, the behavior must be verified with real tests.

### 10.3 When to place metrics outside vs inside?

~~~text
Metrics(Retry(Transaction(Business)))
Retry(Transaction(Metrics(Business)))
~~~

The first pattern can measure **total duration** across multiple attempts; the latter can record one metric per attempt or just the business segment, depending on placement.

Metric names should distinguish:
- Request-level latency.
- Attempt-level latency.
- Transaction-level latency.
- Target-execution latency.

You cannot decide metrics ordering solely by “highest priority number”. Start from **the observation question**.

## 11. Conflicts in return values, args, and short-circuiting

An around advice may have the ability to:
- Transform args before `proceed` when supported by the model.
- Call `proceed` once or multiple times if the contract permits.
- Return a cached value, fallback, or transformed result.
- Convert an exception into a result.
- Throw a new exception.

If two advices both want to **modify args**, order can affect the actual values reaching the target. A `trim` normalization filter followed by an encryption filter differs from the reverse order when transformations do not commute.

If two advices both want to **modify the result**, the outer advice receives the result transformed by the inner one; the final result can depend on order. With primitive return types, generics, nullability, or checked exceptions, any transformation must preserve the contract the caller expects.

### 11.1 Transformations may not commute

Denoting two operations `A` and `B`:

~~~text
A(B(x)) != B(A(x))   (in some situations)
~~~

This is not a theorem that **all** advices fail to commute. Independent logging may yield identical business results in either order, yet log/latency outputs can still differ.

Determine **what is allowed to change**:
- Observation order only?
- Metric counts?
- Return value?
- Exception type?
- Side effects?
- Transaction state?
- Access control and auditing?

If the answer exceeds allowable differences, precedence is part of the **program contract** and cannot be left to default behavior.

## 12. Weaving order differs from advice precedence

In compile-time or post-compile weaving, a weaver may process aspects in an internal order; however, that order **does not by default** determine runtime advice order. The tool may construct an independent precedence graph before combining code.

Conversely, when using manual wrapper code:

~~~text
chain = Target
chain = A(chain)
chain = B(chain)
~~~

`B` wraps outside `A`, because each addition creates a new outer layer. Reading the statement order A then B and concluding `A.before` runs before B would be wrong.

Additionally, another bytecode transformation can alter **the set of join points** seen by a subsequent weaver. This is a **transformation order** conflict rather than necessarily an **advice precedence** conflict.

### 12.1 Can weaving multiple times duplicate advices?

Some tools support controlled reweaving, while others reject it or behave differently. Do not assume `W(W(P)) == W(P)` nor assume double logging always occurs. Follow the tool's contract, keep unwoven inputs, and inspect the artifacts.

### 12.2 Runtime proxies can skip advices

An interceptor chain on a proxy only receives calls **through the proxy**. Direct calls to the target or self-invocation on the target can bypass it, regardless of declared priority. With direct bytecode weaving on method execution, the scope may differ.

**Precedence rules cannot fix a join point that was never instrumented.**

## 13. Avoiding cycles and false ties when coordinating aspects

A **precedence cycle** differs from two aspects having equal priority. If A must wrap B, B must wrap C, and C must wrap A within **the same chain**, no single order can satisfy all three. The coordinator should reject conflicting configurations rather than silently dropping a constraint; cycle detection and handling of initialization/runtime cycles are practiced separately when analyzing circular dependencies.

A **tie** is not necessarily an error: if two advices are genuinely independent under the contract, the system may use a published tie-break or permit indeterminate ordering when all valid outcomes are equivalent. If policy depends on order, add an explicit constraint—never use class names, file discovery order, or registration timing as a workaround.

### 13.1. Classify constraints instead of setting one rigid priority table

During review, distinguish **mandatory invariants** (permissions, integrity, required commit/audit obligations), **functional contracts** (validation, caching, retry), and **observation/optimization** (tracing, metrics). This is a set of questions for surfacing conflicts, **not a universal ordering**: mandatory auditing or end-to-end metrics must sometimes wrap outside other policies. Only declare two aspects swappable once verified not to alter relevant invariants.

## 14. Mandatory test matrix for multiple aspects

| Case | What to verify |
| --- | --- |
| One join point with two before advices | Order is deterministic and not unintentionally duplicated |
| Around A wraps Around B | Entry/exit paths follow the precedence model |
| Outer short-circuits | Inner layer does not run; obligations remain protected |
| Business succeeds | Return value and side effects are correct |
| Business throws | After-success does not falsely run; after-error/finally are right |
| Inner catches and returns fallback | Outer sees success or error per contract |
| Cache hit before authentication | Unauthorized data is never returned |
| Authorization deny | Target causes no side effects; mandatory audit still exists |
| Multi-attempt retry | Unintended side effects do not repeat, transactions are right |
| Transaction rollback | Exception translation does not mask the rollback signal |
| Pointcut overlap | No duplicate or missing instrumentation |
| Two equal-priority advices | Approved tie-break or fail fast |
| Cyclic precedence constraints | Detected and reported as invalid configuration |
| Changing proxy build order | Result matches wrapping algorithm |
| Recompile/reweave/redeploy | Artifact/runtime uses the updated precedence |
| Direct-call and self-invocation | Know whether proxy scope intercepts them or not |
| Concurrent invocations | Aspect state does not race; per-call local order is valid |
| Async return | Distinguish handle return from actual completion |
| Logs/metrics/audit | No sensitive data recorded and no mis-scoped counts |

### 14.1 Testing order using an event list

In synchronous tests, use an event list rather than reading unsynchronized logs:

~~~text
expected_success:
  AUTH.before
  TX.begin
  METRIC.start
  business
  METRIC.end
  TX.commit
  AUTH.after
~~~

This is an **expected trace illustrating one concrete structure**, not the default order of every AOP tool. With multiple threads, do not check a global system-wide log order if the contract only requires order **within each invocation**; use a correlation ID and assert each chain separately.

### 14.2 Necessary negative tests

Not only prove what **must happen**, but also what **must not happen**:
- No business side effects after `AUTH DENY`.
- No cached private data returned without permission verification.
- No commit when the transaction must roll back.
- No "SUCCESS" audit emitted for a failed attempt.
- No duplicate charges due to retry.
- No tokens/secrets logged from arguments.
- No advice executed twice due to bad overlap.
- No arbitrary precedence when rules conflict.

## 15. Diagnosing when actual order differs from expectations

Move from **structure** to **behavior**:

1. Verify **which artifact, proxy, or aspect config version** runtime is actually using.
2. Verify the **join point kind** in question: call, execution, or another tool-supported kind.
3. List **which pointcuts actually match**, not only intended pointcuts.
4. List **advice types** and precedence/tie-break rules.
5. Inspect the **effective interceptor chain** after resolution, if the platform provides one.
6. Place safe trace markers at **entry, proceed, exit, throw, and finally**.
7. Check whether any layer returns early, hits cache, denies, falls back, or retries.
8. Compare **final result and side effects** against the business contract.
9. Compare success, error, async, and direct/proxy call paths.
10. Write a regression test for every mandatory constraint.

A trace that looks “reversed” can be right: an outer around runs BEFORE first but AFTER last. Never alter config just to flip a few log lines if doing so breaks security obligations.

## 16. Common misconceptions

1. **“An aspect compiled earlier has higher precedence.”** There is no such universal rule.
2. **“Lower numeric priority always runs first.”** Numeric convention depends on the platform; read the contract.
3. **“If a join point matches multiple aspects, all definitely run.”** An outer around can short-circuit.
4. **“After order matches before order.”** In nested wrappers, exit typically runs in reverse.
5. **“Equal priority is fine; Java always preserves declaration order.”** There is no universal AOP guarantee.
6. **“Changing precedence fixes an incorrect pointcut match.”** Selection and composition are distinct.
7. **“Audit inside Auth still sees all denied requests.”** Not if Auth returns/throws before calling next.
8. **“Cache and Auth can be swapped freely.”** An outer cache hit can bypass inner Auth.
9. **“Retry and Transaction always commute.”** Order can change transaction boundaries and side effects.
10. **“ExceptionTranslator returning fallback does not affect rollback.”** It can mask the error signal.
11. **“Read-only advices never conflict.”** Log/metric ordering, counts, and data collection can still differ.
12. **“One universal priority solves every dependency dimension.”** A constraint graph or architectural redesign may be needed.
13. **“With a cycle, picking a random order still works.”** It violates at least one invariant.
14. **“Reordering aspect files changes runtime advice order.”** Depending on the weaving model, never assume this.
15. **“If proxy precedence is right, every call path hits the advice.”** Direct target/self-invocation can bypass it.
16. **“Missing advice in trace means pointcut did not match.”** Log sampling, short-circuiting, or another call path could also cause it.
17. **“Ordering within one aspect matches ordering across aspects.”** Check the tool's specific rules.
18. **“High priority means safe.”** Only an order satisfying specific invariants is meaningful.

## 17. Arbitration rule design checklist

Before finalizing a multi-aspect configuration:

- [ ] Identify the exact **join point set** of each aspect; eliminate unintended overlap.
- [ ] Classify **advice types**: before, after-returning, after-throwing, finally, around.
- [ ] Identify which advices can **skip proceed**, retry, modify args/results, or convert exceptions.
- [ ] Write **security, transaction, audit, and side-effect invariants** in verifiable language.
- [ ] Express ordering constraints via **must precede / must surround** relations, not numbers alone.
- [ ] Define **numeric priority convention** if the tool uses numbers: ascending/descending direction, outermost meaning.
- [ ] Resolve equal priorities via an approved policy or fail fast.
- [ ] Detect constraint **cycles** and fail early.
- [ ] Ensure the structure satisfies **success/error/short-circuit/cache-hit** branches.
- [ ] Verify the **effective chain** when using proxies and the instrumented point set when using bytecode weaving.
- [ ] Check **direct/self calls** and uninstrumented points.
- [ ] Distinguish request-level, attempt-level, and target-level metrics.
- [ ] Keep logs/tracing/auditing under the principle of **minimal data**.
- [ ] Write regression tests for order, outcomes, rollback, idempotency, and cleanup.
- [ ] Pin tool/config versions if builds/reweaves could alter precedence rules.
- [ ] Have a rollback procedure when priority changes impact business logic.

## 18. Review exercises

**Question 1.** Given `A(B(Business))`, where both A and B are around advices forwarding once, which layer runs its `before` first and its `after` last?

**Answer:** `A.before` runs before `B.before`; on normal return, `B.after` runs before `A.after`. Do not read the names A/B and assume the same order for all advice types in other tools.

**Question 2.** Cache is outside Authorization and a cache hit does not call proceed. Does inner Authorization run?

**Answer:** not through this path. If data needs protection, move authorization to an unbypassable boundary or provide an equivalent trusted check mechanism.

**Question 3.** Two aspects have the same priority and both affect the result. Can class name order be used as a tie-break?

**Answer:** only if that is an explicit, approved policy proven to preserve the contract. For mandatory invariants, require explicit order or fail fast.

**Question 4.** A must wrap B, B must wrap C, C must wrap A. Can they be ordered?

**Answer:** no; the graph contains a cycle. Fix the constraints/architecture rather than randomly dropping an edge.

**Question 5.** Why can `Retry(Transaction(Business))` differ from `Transaction(Retry(Business))`?

**Answer:** a transaction boundary can be created per attempt or wrap multiple attempts; this impacts rollback, retry side effects, and idempotency. Test according to the actual implementation.

**Question 6.** Tracing sits inside Cache, and cache hits return early. Is the metric measuring total request latency sufficient?

**Answer:** no. Inner tracing does not see cache hits; if request-level latency is needed, place the span outside cache or use an equivalent measurement channel.

**Question 7.** An `ErrorTranslator` swallows an error inside Transaction and returns success. What is the risk?

**Answer:** Transaction may view the execution as successful and commit when it should have rolled back. Exact outcome depends on the specific transaction policy, so test error/rollback behavior.

**Question 8.** An overly broad pointcut causes an advice to run twice. Can it be fixed solely via precedence?

**Answer:** unlikely. Analyze overlap, join point kind, generated/bridge methods, and instrumentation layers; fix selection or remove duplication at the right place.

## 19. Conclusion

**Coordinating multiple aspects** is more than gathering advices onto the same join point. You must arbitrate **who enters first, who wraps whom, who has authority to stop continuation, who observes success/error, and which invariants must hold along every path**.

Four key takeaways:

1. **Precedence is a semantic relationship**; priority numbers and file order only mean something if the AOP mechanism defines them explicitly.
2. **Around nesting has two directions—entry and exit**, so “higher priority” does not mean running both before and after first.
3. **Conflicts must be classified**: pointcut overlap, data/result mutation, exceptions, state, short-circuiting, security, transactions, and auditing.
4. **Arbitration must be verifiable**: declare constraints, handle ties/cycles, fail fast when unsafe, and test success/error/cache-hit/retry branches along with side effects.

**Remember:** the right aspect order is the order that preserves **the program's contract**, not the order that makes a few log lines look tidy.
