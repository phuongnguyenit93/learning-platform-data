# Documenting Scope, Contracts, and Ordering Decisions in AOP

## 1. Goal and problem to solve

Aspect-Oriented Programming (AOP) moves cross-cutting concerns such as authentication, authorization, logging, metrics, transactions, retries, and auditing out of business method bodies. A **pointcut** describes the selected set of *join points*; **advice** executes behavior at those points; **weaving**, instrumentation, or proxies route live calls through advice.

However, separating code does not separate responsibility or eliminate coupling. A method may look unrelated to auditing, yet in production must be audited; a call may require a transaction before touching data; or an async result may need context preserved until completion. If these facts exist only inside pointcut expressions and ordering config elsewhere, developers modifying code can hardly tell which changes break the contract.

**AOP architectural documentation must answer three questions:**

1. **Scope:** Which execution points must, may, or strictly must not receive advice? Which call paths pass through the AOP mechanism?
2. **Contract:** What may advice observe or alter? Can it skip the original operation, retry, translate exceptions, deny access, open transactions, allocate resources, or create side effects?
3. **Ordering:** When multiple advice layers apply, which are outer vs. inner, what are entry/exit and error-handling orders, why was that order chosen, and how is it verified?

This guide focuses on **general AOP** without tying learners to a single library or attachment mechanism. Exact pointcut expression syntax and precedence rules must always be checked against the engine in use; architectural docs should state the chosen engine's exact rules rather than assuming all engines share identical semantics.

## 2. From join points to actual application scope

### 2.1 Distinguish scope layers

- **Join point model:** points where the engine can intervene: method execution, method call, constructor, field access, or others depending on engine.
- **Pointcut expression:** declarative condition selecting join points within that model: package, class, name, signature, annotation, or call context.
- **Weaving/wiring:** how advice actually attaches. Interface proxies usually intercept only calls to the proxy object; bytecode weaving can have a different surface.
- **Runtime entrypoint:** path through which the live program calls business logic. A method appearing in a match list does not mean every path reaching it is intercepted.
- **Logical operation:** the business unit requiring policy, such as `order.place` or `payment.capture`. One operation may span multiple methods, and one method may serve multiple operations.

Never write a vague sentence like "applies to all services." Specify concrete inputs, exclusions, matching rules, and runtime observation.

### 2.2 Document scope via an operation catalog

A sound catalog can be structured as a table:

| Operation | Entry / Join Point | Mandatory Advice | Exclusions / Do Not Apply | Unit |
| --- | --- | --- | --- | --- |
| `order.place` | Order command gateway | Authorization, transaction, audit, metrics | Do not apply to pure helpers | One logical command |
| `order.quote` | Quote gateway | Metrics, tracing | No write transaction needed | One invocation |
| `payment.capture` | Capture command | Authorization, idempotency, audit, metrics | Never auto-retry non-idempotent ops | One payment intent |
| `invoice.preview` | Preview generator | Metrics | Do not emit data-mutation audits | One preview run |

This is an **architectural example**. In an actual project, each row also needs a stable ID, owner, where the pointcut is declared, where context is resolved, criticality level, and verification test suite. Method names may appear to locate code, yet **never become authorization grounds by themselves**.

### 2.3 Document coverage lists and gaps

This can be expressed as:

- `R`: set of operations/join points **required** to receive a policy.
- `M`: set of join points **actually matched and instrumented**.
- `R ∖ M`: points needing policy that were missed (*false negatives*).
- `M ∖ R`: points unexpectedly intercepted (*false positives*).

For instance, a pointcut matching `save*` can miss `placeOrder` even though it writes data. A package-based pointcut can accidentally catch pure utilities. Docs must record both **matching conditions** and **expected lists**, because copying raw regex alone fails to convey intent.

If the engine cannot dump matched lists, run integration tests via real entry points using test probes to record observed execution points. When changing a pointcut, diff the actual sets before and after.

### 2.4 Call paths that must be documented explicitly

| Call Path or Case | Risk Documentation Commonly Misses |
| --- | --- |
| External calls through proxy | Most visible path, yet wiring may be missing |
| Direct target calls | Bypasses proxy, advice never runs |
| Self-invocation (`this.method()`) | May skip proxy depending on engine |
| Classes/constructors/static/final/private methods | Interceptability depends on weaving/proxy tech |
| Overloads, generic bridges, interface annotations | Resolvers may pick wrong signature or miss metadata |
| Callbacks, executor tasks, event consumers | Entry path differs from initial HTTP/CLI call |
| Methods returning future/publisher | Returning handle does not mean work finished |
| Reflection and dynamic dispatch | Interception depends on call path and real engine |

When protecting a critical resource, documentation must identify the **enforcement boundary** that every path to the resource must traverse, or supplemental guards at the data store/resource layer. Never rely on "advice applies everywhere" unverified.

## 3. What belongs in an advice contract?

An **advice contract** clearly states the rights and duties of cross-cutting code. Document:

- **Preconditions:** what must exist before advice runs: authenticated principal, request context, deadline, transaction state, metric config.
- **Execution semantics:** does advice call the original operation, at most how many times, when; may it short-circuit or retry?
- **Success semantics:** does the caller receive the original or a transformed result? Are audits/commits/caches written?
- **Failure semantics:** is the original exception preserved, translated, or swallowed; may instrumentation errors fail the business call?
- **Cancellation/interruption:** on cancel, timeout, or thread interrupt, how are resources and signals handled?
- **Ownership:** who acquires and releases locks, transactions, context scopes, semaphore permits, spans, and buffers?
- **Side effects:** writing logs/audits, emitting telemetry, calling helper services, retrying, populating caches, publishing events; do they happen before or after commit?
- **Invariants:** mandatory guarantees, e.g., "an accepted call triggers exactly one underlying call" or "no side effects before authorization."
- **Non-functional properties:** overhead, allocations, timeouts, queue limits, and behavior when telemetry backends fail.

Not every advice is restricted to "execute target exactly once." Caching advice may return a cache hit without calling the target; retry advice may intentionally invoke multiple times. What matters is **documenting every exception to once-only execution**, along with idempotency, max attempts, and side-effect impact.

### 3.1 Illustrative contract table

| Aspect | Can Block Call? | Can Re-Invoke Target? | Modifies Result/Error? | Resources & Conditions |
| --- | --- | --- | --- | --- |
| Authorization | Yes, on deny | No | May return predefined denial error | Trusted principal/action/resource/context |
| Metrics | No, if pure observer | No | No, per telemetry isolation policy | Counters/histograms, bounded buffers |
| Retry | May stop after attempt limit | Yes, per policy | May surface final error when exhausted | Idempotency, backoff, deadline, cancellation |
| Transaction | May roll back/raise error | Typically no | Per transaction contract | Begin/commit/rollback, ownership |
| Mandatory audit | May fail closed | Never retries business logic | May reject if audit cannot be guaranteed | Audit store with defined durability |
| Tracing | No, if observation-only | No | No, unless explicitly published policy | Span/context scope, propagation |

This table does not dictate how every project must behave; it forces designers to **decide explicitly**. A metrics aspect can be designed fail-open, whereas an audit policy may be fail-closed. Never silently apply the convenience policy of telemetry to security.

### 3.2 Error contracts and `finally`

Synchronous around advice typically places cleanup in `finally`:

~~~java
long started = System.nanoTime();
try {
    return proceedOnce();
} finally {
    long elapsed = System.nanoTime() - started;
    recordMeasurement(elapsed);
}
~~~

This is **Java pseudocode**; `proceedOnce` and `recordMeasurement` merely illustrate the concept. Note that `recordMeasurement` can throw an exception and mask the business result/error if measurement failures are not isolated per contract. Likewise, transaction advice must distinguish normal completion from exceptions and handle rollback/commit per real semantics.

Extreme conditions such as fatal `Error`s, task cancellation, or process termination cannot rely purely on "finally always runs" to release resources. Docs must state guarantee bounds and any external recovery mechanisms.

## 4. Advice ordering is part of observable behavior

Suppose three around-style decorators wrap an operation:

~~~text
A(B(C(operation)))
~~~

On success, entry/exit order is:

~~~text
A enter
B enter
C enter
operation
C exit
B exit
A exit
~~~

This is **stack-like nested ordering**, not "A then B then C and done." With `finally`, exit generally occurs in reverse order. If any advice throws or short-circuits, inner advice layers may **never run at all**.

### 4.1 Documentation must use "outside/inside" terminology

Saying "authorization before transaction" remains ambiguous if an engine's precedence rules run opposite to list order. Write explicitly:

~~~text
Outer -> inner:
  Audit -> Authorization -> Transaction -> Operation

Success run:
  audit-start
  authorization-check
  transaction-open
  business
  transaction-commit
  audit-success

Denied run:
  audit-start
  authorization-deny
  audit-failure
  (transaction not opened, business does not run)
~~~

This order is **an illustrative chosen contract**, not the default of every AOP engine. For every engine, verify exact mapping from precedence/order config to the outer-to-inner chain.

### 4.2 What changes when aspects swap positions

**Authorization outside transaction:** permissions are verified before opening the business transaction; denied requests never open that transaction. If policy evaluation needs data consistent with the transaction, a separate coordination mechanism may be required; document the choice.

**Transaction outside authorization:** permission checks sit inside the transaction, which may help read consistent resource state, yet denied requests still incur transaction cost. If permissions must run before any side effects, evaluate side effects in transaction start/begin too.

**Retry outside transaction:** each attempt can open its own transaction. **Transaction outside retry:** multiple attempts may share one transaction depending on semantics; rollback, locking, and resource retryability differ. Never assume the two are equivalent.

**Metrics outside retry:** typically measures **logical operation** latency, including retries and backoff waits. **Metrics inside retry:** measures individual attempts. Both are useful, yet **counters, error denominators, and metric names** differ.

**Audit outside cache:** can audit cache-hit reads too. **Audit inside cache:** if cache returns before calling the target, inner advice may not run. If auditing is mandatory for every sensitive read, that order violates the contract.

**Tracing outside async callbacks:** spans may cover only future creation. End-to-end spans require closing at completion and propagating context across the lifecycle.

Thus "ordering" is not just a priority integer. Documentation should include **timing traces, semantics across success/deny/failure/cancel branches, and rationale**, then test that exact execution path.

## 5. Java 17+ example: proving order with explicit composition

To see how **outside/inside** alters behavior, the program below uses plain Java interfaces and decorators. It models wrapping behavior equivalent to around advice without runtime weaving. `audit`, `authorize`, and `transaction` represent three advice layers, and `business` is the core operation.

**File: `AspectOrderDemo.java`**

~~~java
public class AspectOrderDemo {
    @FunctionalInterface
    interface Operation {
        String call(String id);
    }

    static Operation audit(Operation next) {
        return id -> {
            System.out.println("audit enter");
            try {
                String result = next.call(id);
                System.out.println("audit success");
                return result;
            } catch (RuntimeException error) {
                System.out.println("audit failure");
                throw error;
            } finally {
                System.out.println("audit exit");
            }
        };
    }

    static Operation authorize(Operation next) {
        return id -> {
            System.out.println("auth check");
            if (!id.startsWith("ok-")) {
                throw new SecurityException("denied");
            }
            return next.call(id);
        };
    }

    static Operation transaction(Operation next) {
        return id -> {
            // Order trace only, not a real ACID transaction.
            System.out.println("tx begin");
            try {
                String result = next.call(id);
                System.out.println("tx commit");
                return result;
            } catch (RuntimeException error) {
                System.out.println("tx rollback");
                throw error;
            } finally {
                System.out.println("tx close");
            }
        };
    }

    static void invoke(Operation operation, String id) {
        try {
            System.out.println("caller=" + operation.call(id));
        } catch (SecurityException denied) {
            System.out.println("caller=DENIED");
        }
    }

    public static void main(String[] args) {
        Operation business = id -> {
            System.out.println("business " + id);
            return "saved-" + id;
        };

        Operation auditOutside =
            audit(authorize(transaction(business)));
        System.out.println("=== audit outside ===");
        invoke(auditOutside, "ok-7");
        invoke(auditOutside, "bad-3");

        Operation authOutside =
            authorize(audit(transaction(business)));
        System.out.println("=== auth outside ===");
        invoke(authOutside, "bad-3");
    }
}
~~~

Compile and run:

~~~bash
javac AspectOrderDemo.java
java AspectOrderDemo
~~~

**Exact stdout:**

~~~text
=== audit outside ===
audit enter
auth check
tx begin
business ok-7
tx commit
tx close
audit success
audit exit
caller=saved-ok-7
audit enter
auth check
audit failure
audit exit
caller=DENIED
=== auth outside ===
auth check
caller=DENIED
~~~

**Analysis:**

- With `audit(authorize(transaction(business)))`, audit **wraps outside** authorization and transaction. When `ok-7` is allowed, all three layers enter in order and exit in reverse order.
- With `bad-3` under audit-outermost, authorization rejects before transaction and business run. Audit still logs the denial and `audit exit` runs.
- With `authorize(audit(transaction(business)))`, authorization sits **outside** audit. When denied immediately by authorization, audit never executes. Changing only ordering altered observable behavior.
- The `transaction` code **does not open a real transaction**; it merely simulates lifecycle to demonstrate ordering. Production code must manage commits/rollbacks/connections, transaction nesting, and commit errors; never infer data atomicity from printed lines.
- Checking `id.startsWith("ok-")` is purely a **demo condition**, not a real security policy. Real authorization must rely on authenticated principals, actions, resources, and trusted context—never inferring access rights from caller-supplied IDs or prefixes.

With a real AOP engine, you do not necessarily wire decorators manually, yet the **ordering contract** must describe equivalent outcomes and be verified by integration tests through real interception points. If the engine cannot guarantee required ordering, revise the design or contract rather than pretending order does not matter.

## 6. Documentation template for an aspect

A compact yet verifiable specification can use this structure:

~~~yaml
aspectId: order-audit
purpose: "Record outcomes of order-mutating commands"
owner: "Audit Governance Team"
criticality: required
version: 1

scope:
  operationIds: ["order.place", "order.cancel"]
  joinPointKind: "method execution at command boundary"
  pointcutBinding: "verified annotation/manifest"
  exclusions: ["health probes", "pure utilities"]
  runtimeEntrypoints: ["command gateway", "job consumer"]

contract:
  allowedToShortCircuit: false
  originalInvocationCount: 1
  success: "write audit after confirmed outcome per policy"
  error: "record safe error category, preserve original error"
  cancellation: "record canceled per lifecycle contract"
  timeout: "explicit sink timeout configured"
  dataClassification: "never log tokens, secrets, or sensitive payloads"
  auditSinkFailure: "per approved fail-closed policy"

order:
  outside: ["authorization", "transaction"]
  inside: ["metrics"]
  rationale: "record denied calls before execution too"
  verifiedSequence: "verified in integration tests"

verification:
  coverageTest: "reconcile operation catalog with pointcut matches"
  orderTest: "success, deny, exception, retry, cancellation"
  performanceTest: "overhead at peak load"
~~~

**This is merely an illustrative YAML template**, not an executable framework configuration. `outside`/`inside` values require a consistent convention; this template expects engineers to derive concrete order and engine mapping explicitly. When many layers sit outside/inside, write **one complete nested chain** rather than two disconnected lists.

A statement like "audit runs after transaction" is also incomplete without knowing whether it writes before commit, after commit, after rollback, or after result publication. If audit persistence must stay consistent with data mutations, specify sink durability and atomicity; placing advice "after" does not create transactional guarantees by itself.

### Essential documentation fields

1. **Name and responsibility:** distinguish observational, semantics-altering, and mandatory control aspects.
2. **Owner and path to code/config:** identify who is responsible for updating pointcuts and tests.
3. **Operation contract:** does the policy apply to logical requests, method calls, attempts, or events?
4. **Join point/attachment mechanism:** method execution vs. call; proxy, weaving, or instrumentation; method-kind limitations.
5. **Selection criteria:** actual expressions, annotations, manifests, exclusion lists, and possible bypass paths.
6. **Behavior across all states:** success, failure, deny, timeout, retry, cache hit, cancel, async completion.
7. **Ordering/interactions:** full outer-to-inner chain, who owns transactions/context, who counts logical operations vs. attempts.
8. **Operational thresholds:** timeouts, overhead, memory/queue budgets, logging rates, sampling, and degraded modes.
9. **Verification tests:** where coverage/ordering tests live, commands to run, and expected outcomes.
10. **Decision rationale:** alternatives considered, risks, and triggers to revisit.

## 7. ADR: recording ordering decisions with rationale, not just config

An **Architecture Decision Record (ADR)** works well for decisions affecting the whole codebase. Include:

- **Context:** which aspects exist, what faces transactions, audits, retries, caching, tracing; what real bugs must be prevented.
- **Requirements:** no side effects before authorization; audits must capture denials; retries bounded; metrics end-to-end; deadlines.
- **Options:** authorization outside/inside transaction, audit outside/inside authorization, retry outside/inside transaction.
- **Concrete decision:** outer-to-inner chain and semantics across success/error/deny/cancel branches.
- **Rationale:** why that order satisfies data, security, and observability goals.
- **Consequences:** costs, trade-offs, remaining unprotected cases.
- **Verification:** integration tests or trace evidence, and review triggers.

Compact ADR example:

~~~markdown
# ADR: Audit Wraps Outside Authorization

## Status
Accepted

## Context
Every call entering the order gateway must record allow/deny outcomes.

## Decision
Outer -> inner chain: Audit -> Authorization -> Transaction -> Business.
Denial by Authorization does not open Transaction and does not run Business.
Audit emits one deny record containing sanitized metadata.

## Consequences
Denied calls incur audit cost.
Audit sink failures follow a separately approved policy.

## Verification
Integration tests confirm sequences across success, deny, and business failure.
~~~

This is **an ADR template**, not a description of a deployed system. Link ADRs from the operation catalog and pointcut code/configs so maintainers refactoring code can trace back to the rationale.

## 8. Metric naming and denominator definitions are contracts too

When metrics nest with retries or caches, order directly alters counts:

- `requests_total`: counts logical requests at boundary; one request may spawn multiple attempts.
- `attempts_total`: counts each attempt.
- `denied_total`: counts calls rejected before business logic runs.
- `operation_duration_seconds`: clarify whether it includes queuing/retries/backoff or only a single attempt.
- `transaction_duration_seconds`: actual transaction duration only, not synonymous with end-to-end latency.

For a request that fails twice and succeeds on the third try, metrics outside retry record one successful logical request; metrics inside retry record three attempts with two errors. Both numbers can be accurate by their definitions, provided their denominators are never mixed.

**Documentation must specify measurement units, start/end points, error categories, timeout/cancellation handling, and cross-instance aggregation.** Never reuse an old metric name when changing advice semantics; version or rename metrics so dashboards and alerts do not silently change meaning.

## 9. Contracts for asynchronous calls and streams

### 9.1 Future/CompletionStage

Around advice wrapping a method returning `CompletionStage<Result>` can finish the instant the method returns the stage, even though I/O and actual results arrive later. Document explicitly:

- **Observation boundary:** does it measure time until stage return or until stage completion?
- **Terminal timing:** success/exceptional completion/cancellation/timeout—guaranteed exactly one terminal emission?
- **Resource ownership:** where are transactions, semaphore permits, trace spans, or context scopes released?
- **Failure mapping:** throwing when creating the stage differs from exceptional completion later.
- **Callback affinity:** callbacks may run on the thread completing the stage; avoid blocking I/O or letting telemetry errors alter results.
- **Context propagation:** `ThreadLocal` on the caller thread does not automatically cross executors.

You cannot automatically guarantee a transaction wrapping a future-creating call covers all asynchronous work. If async data work needs transactions, place the boundary where data operations actually execute and verify via tests.

### 9.2 Publishers and event streams

A publisher may not start executing when created, and later have multiple subscriptions and multiple elements. Documentation must clarify whether **one operation** counts publisher creation, each subscription, each `onNext`, or the entire subscription lifecycle.

If advice hooks into callbacks, it must preserve `request(n)`, `cancel`, terminal signals, and ordering per protocol contract. Logging advice must never `subscribe` on its own to "peek at data," alter demand, or introduce unbounded queues that break backpressure. For infinite streams, never assume `onComplete` will arrive to close resources.

### 9.3 Cancellation and timeouts

Distinguish **representative handle state** from **background work actually stopping**. Canceling a `CompletableFuture`, for instance, does not guarantee underlying I/O was interrupted. If advice releases a semaphore permit as soon as a future turns canceled while the background job still consumes resources, concurrency limiters can admit work beyond real capacity. Policies must define "in-flight" by actual resource usage and provide matching cleanup.

## 10. Observation cost and resource limits belong in documentation

Advice ordering also shifts overhead and behavior under overload:

| Aspect / Position | Potential Impact |
| --- | --- |
| Outer tracing | Spans authorization, retry waits, and transactions; spans stay open longer |
| Inner metrics | Measures less outer overhead; may see only authorized attempts |
| Outer audit | Captures denials/cache hits when inner layers short-circuit |
| Outer rate limit | Rejects before allocating expensive resources |
| Inner rate limit | Outer layers still run and may cause side effects before rejection |
| Outer retry | Can re-enter inner advice layers multiple times |
| Outer transaction | Holds transaction across retries/backoff if designed that way, increasing lock hold time |

Do not conclude "outer is always better": choices must follow contracts. Every aspect adds overhead; broad pointcuts can also instrument metrics/logging libraries and trigger recursion. Document exclusion scopes and controls for memory allocations, label cardinality, queues, and I/O.

For asynchronous auditing/logging, define queue capacities, timeouts, retries, collector failure modes, and drop policies. For mandatory audits, an unbounded queue is not a durability solution—it risks OOM. For operational telemetry, sampling or dropping logs under an explicit policy can be acceptable.

## 11. Dependency maps and responsibility boundaries

A module may never import an aspect yet still rely on its behavior. Architectural docs should visualize relationships such as:

~~~mermaid
flowchart TD
  A[Entrypoint / command gateway] --> B[Advice chain]
  B --> C[Business operation]
  C --> D[Repository / resource]
  E[Operation catalog] --> B
  F[Policies and contracts] --> B
  G[Ordering ADR] --> B
  H[Integration tests] --> A
  H --> B
  H --> D
~~~

Diagram labels represent **responsibilities**, without prescribing a specific framework. **Operation catalog** declares what needs protection; **policies** specify expected behavior; **ADR** explains ordering; **tests** prove interception implements contracts; **resource boundaries** uphold vital invariants.

Ownership must also be clear:

- Business teams own operation semantics and resource descriptors.
- AOP platform teams own pointcut attachment mechanisms, advice lifecycles, and execution ordering.
- Security/data teams own permission policies, audit requirements, transactions, consistency, and protective boundaries.
- Operations teams own metrics/SLOs and cost budgets; semantic changes require coordination so dashboards do not break.

This eliminates "nobody knows who owns editing the pointcut" when a small change impacts multiple modules.

## 12. Testing documentation against runtime behavior

Documentation matters only when critical claims are **automatically verified**. At least three layers are needed:

### 12.1 Static or startup coverage checks

- Enumerate operations requiring advice alongside actually matched pointcuts.
- Flag unclassified new methods, missing bindings, and stale pointcuts.
- Check overloads, interface/implementation annotations, bridge/default methods, and `static`/`final`/`private` methods if relevant to the engine.
- Verify exclusions prevent accidentally selecting telemetry/runtime infrastructure.
- Detect known bypass paths and govern entry points.

When a mandatory policy is missing, CI/startup should fail or enforce fail-closed behavior per architecture rather than emitting an easily ignored warning.

### 12.2 Integration tests for ordering and semantics

Tests must run through production-like call paths, not invoke business objects directly. Use probes recording sequences to compare against ADRs:

| Scenario | What to Assert |
| --- | --- |
| Success | Accurate enter/exit order and ownership |
| Authorization deny | Zero business side effects; audit present/absent per contract |
| Business exception | Accurate rollback/translation, audit/metrics, and original error |
| Two retries then success | Accurate transaction, attempt, audit, and metric counts |
| Cache hit | Advice layers required to run still execute |
| Timeout/cancel | Resources and context released per lifecycle |
| Direct target call or self-invocation | Bypass detected, or boundary proven to disallow it |
| Future completes exceptionally later | "Success" was not recorded upon returning the stage |
| Concurrent calls | No context leaks or corrupted shared state |
| Reordered aspects | Tests detect divergence from decided sequence |

### 12.3 Refactoring regression checks

Run verification after: method renames, package moves, new overloads, annotation edits, interface changes, proxy wiring changes, sync-to-async conversions, or precedence edits. Diffing join point sets and instrumented operations should be part of code review. Security/transaction tests must verify **actual calls**, not merely whether matchers spot names on metadata.

No single test replaces all three layers. Business unit tests can pass even when audit advice is unattached; happy-path integration tests can miss ordering bugs on deny/rollback paths.

## 13. Workflow for maintaining documentation alongside code

A practical workflow:

1. **When creating an operation:** assign a business ID, classify audit, permission, transaction, retry, and metric requirements, and identify its owner.
2. **When declaring a pointcut:** state the join point model, expression/mapping, exclusions, engine, and technical limitations.
3. **When implementing advice:** write contracts for outcomes, errors, side effects, target invocation counts, cleanup, and async semantics.
4. **When composing aspects:** document the outer-to-inner chain and sequences for key branches, backed by an ordering ADR.
5. **When writing tests:** cover must-match operations, must-not-match operations, deny/error branches, ordering, and bypass paths.
6. **When refactoring:** update the operation catalog, pointcut diffs, and ADRs if order or contracts change.
7. **When deploying:** monitor advice invocation counts, metrics, and coverage anomalies without replacing tests with dashboards.
8. **During incident reviews:** trace operation -> pointcut -> advice contract -> ordering ADR -> tests and resource boundaries; record root causes and strengthen detection.

For long-lived documentation, keep catalogs and ADRs near code or in versioned doc repositories linked cleanly to commits/builds and reviewed in PRs. Treat every pointcut or ordering change as a **runtime behavioral change**, even when zero lines inside business methods changed.

## 14. Checklist before approving AOP changes

- [ ] Business purpose and mandatory criticality of each aspect are defined.
- [ ] Operation catalog and pointcut match sets are updated, including explicit exclusions.
- [ ] Proxy/weaving mechanics and bypass paths are documented and tested via real call paths.
- [ ] Advice contracts state whether short-circuiting, retries, result/error changes, or side effects are allowed.
- [ ] Start/end boundaries for transactions, metrics, spans, audits, and concurrency slots are specified.
- [ ] Outer-to-inner order and sequences for success/deny/error/cancel are documented clearly.
- [ ] Logical operations are distinguished from attempts, cache hits, method invocations, and subscriptions.
- [ ] Dedicated documentation covers futures/streams if the system has async boundaries.
- [ ] Sensitive operations never receive default-allow when annotations/policies are missing.
- [ ] Appropriate unit, integration, coverage-regression, and performance tests have passed.
- [ ] ADRs explain ordering choices, consequences, and triggers to revisit.
- [ ] Owners and sources of truth for contracts are identified.

## 15. Common misconceptions

**"Having a pointcut already documents scope."** Insufficient: matching expressions describe selection criteria, not the list of business operations **that must be selected** or runtime paths that can skip them.

**"AOP eliminates coupling."** AOP removes repeated calls from business code yet shifts coupling onto pointcuts, configurations, and runtime semantics. That coupling must appear in documentation and tests.

**"Advice ordering is an implementation detail."** False when it decides whether audits see denials, transactions wrap retries, metrics count requests or attempts, or authorization runs before side effects.

**"A table listing A before B is enough."** Lacks outside/inside semantics, exit paths, exception paths, and how the engine maps order. Document the complete nested chain alongside expected traces.

**"Around advice only observes."** It can short-circuit, invoke multiple times, alter results/errors, and manage resources and context. Each capability needs an explicit contract.

**"Business unit tests suffice to verify AOP."** Calling targets directly can bypass advice. Integration tests through real entry points are mandatory.

**"Adding an annotation guarantees it applies."** Annotations can be forgotten or invisible to the engine where placed. Reconcile required operations against actual coverage.

**"Intercepting an async call measures total duration."** Methods may return stages/publishers before work completes. Document exact lifecycle measurement points.

**"Audit and metrics are both logging; ignore sink errors for both."** Operational telemetry and compliance requirements differ sharply. Documentation must define sink failure responses per contract.

## 16. Conclusion

For AOP, **scope, contracts, and ordering** are three facets of the same architectural decision. Scope states *which execution paths are intercepted*; contracts state *what advice may do and must preserve*; ordering states *how behaviors interact across entry, exit, failure, and cancellation*. Sound documentation pairs an operation catalog, pointcut coverage, advice contracts, outer-to-inner chains, ADRs explaining choices, and tests verifying real call paths. When managed alongside code and configuration, renames, refactors, new aspects, or async migrations carry far less risk of silently altering runtime behavior.