# Do Not Use Aspects to Hide Missing Pieces in the Business Contract

## 1. The core problem

In Aspect-Oriented Programming (**AOP**), an **Aspect** encapsulates behavior appearing across multiple execution sites: timing, event recording, tracing context management, resource limiting, or applying defined technical policies. **Advice** executes at **join points** matched by a **pointcut**; depending on the AOP mechanism, advice may run before, after, or around the selected invocation/execution.

Injecting behavior without editing method bodies is powerful, yet dangerous: a single Aspect can mutate arguments, skip an invocation, swallow exceptions, alter return values, silently retry, or trigger side effects. If those changes quietly “patch over” an ambiguous API or an incomplete business model, readers of the business code cannot see the real contract being enforced.

**Principle:** the business contract must exist and be explicitly understood where the API is defined and consumed, regardless of whether checking some conditions is reused via AOP. An Aspect must never disguise a contract-violating operation as seemingly successful, nor invent new business semantics unknown to callers.

For example, if a money transfer requires `amount > 0` and sufficient balance, an advice silently turning `amount = -100` into `100` is not “technical handling”; it alters the transfer command's meaning. If an Aspect catches `InsufficientFunds` and returns a default “success”, customer behavior and reports diverge from actual balances.

This lesson explains how to recognize that boundary in **general AOP**, design clear contracts, classify execution policies, examine a runnable Java 17+ example, and test advice rigorously.

## 2. What is a business contract?

A contract specifies what the caller **is permitted to request**, what the provider **promises to perform**, and what happens when a request is invalid or cannot complete. It includes rules not necessarily expressible in a specific programming language's type system.

### 2.1. Layers of a contract

| Component | Question to answer | Example in money transfer |
| --- | --- | --- |
| **Preconditions** | Which input commands are valid? | Positive amount, valid source/destination accounts, non-identical accounts |
| **Invariants** | Which state properties must always hold? | Never create negative balances if overdraft is forbidden; conserve value across internal transfers |
| **Postconditions** | After success, what must be true? | Source debited and destination credited by exact amount |
| **Error semantics** | How are failures reported? | Invalid command throws; insufficient funds transfers nothing partially |
| **Atomicity and side effects** | On mid-way failure, what remains? | Do not debit source if destination cannot be credited under atomic contract |
| **Idempotency** | Does resending the same command repeat effects? | Same request key and payload return prior result per published rules |
| **Authorization** | Who may perform which action? | Only account owner or authorized principal |
| **Timing and concurrency** | How are timeouts, ordering, and races handled? | Timeout does not prove the transfer rolled back |
| **Observability** | Which statuses does the caller see? | Success, rejected, pending, unknown, duplicate |

A method's contract can be conveyed via types, API docs, action names, exceptions, or structured result types. A contract need not be a separate document file, yet it must be **discoverable, verifiable, and intelligible** to both callers and maintainers.

### 2.2. “Running without error” does not mean “contractually correct”

Suppose `reserve(item, quantity)` is called with `quantity = 0`. An Aspect silently changing it to `1` lets the call “succeed” without throwing, yet commits the caller to an action different from what was asked. Likewise, if an API promises an exception on missing permissions, an advice returning an empty value makes an authorization error look like “no data found”.

When an Aspect alters critical data, surface-level success can mask:

- Data types lacking valid value domains.
- Missing input validation on actual execution paths (including internal calls bypassing advice).
- Broken invariants in the domain/service layer.
- Undeclared idempotency rules.
- Unspecified side effects, transaction boundaries, consistency, or timeout contracts.
- Exceptions mistranslated from “forbidden” to “not found” or from “unknown outcome” to “definitive failure”.

An Aspect is not a substitute for defining those rules.

## 3. Dividing responsibilities: domain, API, and Aspect

A practical litmus test is asking: **If weaving is disabled or business logic is invoked via a path bypassing the Aspect, does that rule still hold?** For core domain invariants, the answer must be **yes**. An Aspect may add a boundary enforcement layer, yet the system must never lose domain correctness merely because advice did not run.

### 3.1. Rules belonging in the domain/API

Typical examples:

- An account must have sufficient funds before debiting.
- Orders cannot be placed with quantity 0 if the contract requires positive quantity.
- Order status must not jump directly from `CANCELLED` to `SHIPPED`.
- Price/tax/discount math must follow business rules.
- Payment creation requires a contractual idempotency key, not merely “guessing retries to avoid duplicates”.
- Transitions across success, rejection, and unknown outcome must be explicitly modeled.

These rules define the **meaning** of actions and data; they belong in domain models, application services, API contracts, and corresponding unit tests.

### 3.2. Cross-cutting concerns suited to Aspects

More suitable examples:

- Measuring elapsed time, incrementing counters, propagating trace/correlation context, emitting audit/diagnostic events per published policy.
- Standardizing telemetry formats without leaking sensitive arguments.
- Technical controls such as rate limiting or concurrency caps **when the contract explicitly states** requests may be rejected/throttled.
- Managing tracing context, deadlines, or coordinator-level resource cleanup.
- Translating technical exceptions into error types **already part of the API contract** at the proper boundary, preserving causes and business state.
- Enforcing **explicitly specified** access-control policies covering all trusted entry paths.

This list does not turn those policies into “purely technical” details in every system. **Authorization, quotas, deadlines, and transactions** are often part of the business contract. When so, caller-visible behavior must be documented and tested as a public contract, even though enforcement code is reused via an Aspect.

### 3.3. Quick decision table

| If an advice is… | Risk | Better design |
| --- | --- | --- |
| Turning negative amounts positive | Alters command meaning | `Money` value type / domain validation; return clear error |
| Swallowing errors and returning fake “OK” | Hides failures and creates false state | Preserve exceptions/error results per contract |
| Retrying side-effecting operations | Can execute twice | Explicit retry and idempotency rules; retry only safe ops |
| Turning “unknown outcome” into “definite failure” | Caller resends and duplicates effects | `UNKNOWN/PENDING` status and reconciliation |
| Opening/closing transactions over partial steps | Misrepresents atomicity | Define transaction boundaries from use case and data sources |
| Injecting missing default values in API | Hides missing preconditions | API defines explicit defaults or requires caller input |
| Attaching log tags and metrics | Usually low business impact | Keep telemetry isolated with observable self-failures |
| Rejecting based on published quotas | Visible policy behavior | Return defined overload errors; state units/quotas/retry-after |
| Enforcing published authorization rules | Valid yet security-sensitive | Enforce on all access paths, test bypasses and fail-closed policy |

The deciding factor is not the label “business” vs. “technical”, but **whether the contract changes, who owns the rule, and whether callers can predict and test it**.

## 4. How can advice break a contract?

### 4.1. Mutating arguments behind the caller's back

Around advice can often replace call arguments. That helps for well-defined technical handling, yet becomes dangerous when mutating business data. The snippet below illustrates an **anti-pattern, not a standalone program**:

~~~java
// WRONG: advice quietly "fixes" a semantically invalid transfer.
long amount = (long) args[2];
args[2] = Math.abs(amount);
return proceed(args);
~~~

A transfer of `-100` that should have been rejected quietly turns into `100`. Moreover, `Math.abs(Long.MIN_VALUE)` still yields a negative number due to overflow, so even this “normalization” is broken. The fix is letting the domain reject invalid values and documenting errors in the contract.

Even trimming an identifier canonically is permissible only when the contract specifies how identifiers are normalized. No “minor” mutation is automatically harmless: whitespace, casing, and Unicode normalization can alter IDs, signatures, or lookup keys.

### 4.2. Swallowing, mistranslating, or dropping error causes

Around advice can catch exceptions; that does not grant license to return fake success. Consider `pay()` throwing due to insufficient funds. If advice catches all errors and returns `PaymentResult.success()`, the caller marks the order paid without any money transferred.

Translating technical exceptions can make sense at a **defined boundary**: e.g., mapping a storage-specific I/O error to the API's `STORAGE_UNAVAILABLE` error. When translating, keep `cause`, distinguish transient vs. caller errors, and never swallow `InterruptedException`. Doing `catch (Throwable)` and ignoring it can accidentally mask critical JVM errors.

If a call times out, it may be unknown whether side effects occurred remotely. Never arbitrarily label the outcome “did not happen”; the contract may need an “unknown” state and query/reconciliation.

### 4.3. Retries changing execution count

A retry advice can turn one API call into multiple domain executions. For immutable, safe reads, retries within a published budget can be valid. For writes:

~~~text
Caller calls charge(100) once
   -> Advice calls charge(100) attempt 1: remote system debits money,
      but response is lost
   -> Advice automatically retries attempt 2: remote system debits again
   -> Caller receives “success” yet was charged twice
~~~

Retries must rely on **operation semantics**, error classification, deadlines, and stable idempotency tokens—not merely seeing an exception. Retrying can live inside an Aspect, while **the retry policy, idempotency, and unknown-outcome handling must live in the API contract**.

### 4.4. Caching hiding fresh state

An undocumented caching Aspect can serve stale data to workflows needing strong consistency, especially for permissions, inventory, or transaction states. If the domain permits eventual consistency or stale-while-revalidate, put those terms in the contract: cache keys, TTL, invalidation, ownership, and bypass mechanisms.

Never assume every method named `get*` is pure or cacheable. Getters can have side effects, context-dependent authorization, or time-sensitive data.

### 4.5. Transactions and misaligned boundaries

Advice starting and ending a technical transaction does not solve business atomicity across multiple data sources, message queues, or remote services. If a use case requires “persist order and emit event” consistently, design an outbox, compensation, or matching consistency model. Wrapping a call in an Aspect does not turn distributed side effects into one atomic transaction.

In asynchronous calls, the calling thread's transaction/resource context may end before workers finish. Define the unit of work, resource-owning thread, and completion point explicitly; never treat synchronous around advice as an automatic promise that “everything runs in one transaction”.

## 5. Java 17+ example: preserving the contract when adding an observation Aspect

This example models a simple money transfer using integer `long` values representing **the smallest currency unit**. The contract of `TransferService.transfer()`:

1. `amountCents` must be positive.
2. Both accounts must exist, be distinct, and source must have sufficient balance.
3. On invalid inputs, the operation throws `IllegalArgumentException` without modifying balances.
4. On insufficient balance, the operation throws `IllegalStateException` without modifying balances.
5. On success, debit/credit exact amounts and return a `Receipt`.
6. The Aspect only counts calls and failures; it never mutates inputs, retries, or alters results or exceptions.

The example runs sequentially to focus on contracts; a multi-threaded ledger would need synchronization/transactions. Create file `BusinessContractAspectDemo.java`:

~~~java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicLong;

public class BusinessContractAspectDemo {
    interface TransferService {
        Receipt transfer(String from, String to, long amountCents);
    }

    record Receipt(String from, String to, long amountCents) { }

    static final class Ledger implements TransferService {
        private final Map<String, Long> balances = new HashMap<>();

        Ledger() {
            balances.put("A", 1_000L);
            balances.put("B", 100L);
        }

        @Override
        public Receipt transfer(String from, String to, long amountCents) {
            if (amountCents <= 0 || from == null || to == null
                    || from.equals(to) || !balances.containsKey(from)
                    || !balances.containsKey(to)) {
                throw new IllegalArgumentException("invalid transfer");
            }

            long available = balances.get(from);
            if (available < amountCents) {
                throw new IllegalStateException("insufficient funds");
            }

            // Compute and validate both outcomes BEFORE mutating state:
            // if Math.addExact throws on overflow, balances stay unchanged.
            long newFrom = available - amountCents;
            long newTo = Math.addExact(balances.get(to), amountCents);
            balances.put(from, newFrom);
            balances.put(to, newTo);
            return new Receipt(from, to, amountCents);
        }

        long balance(String account) {
            return balances.get(account);
        }
    }

    static final class ObserveAdvice implements InvocationHandler {
        private final TransferService target;
        private final AtomicLong invocations = new AtomicLong();
        private final AtomicLong failures = new AtomicLong();

        ObserveAdvice(TransferService target) {
            this.target = target;
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            invocations.incrementAndGet();
            boolean completed = false;
            try {
                Object result = method.invoke(target, args);
                completed = true;
                return result;
            } catch (InvocationTargetException e) {
                throw e.getCause();
            } finally {
                if (!completed) {
                    failures.incrementAndGet();
                }
            }
        }

        String counters() {
            return "calls=" + invocations.get()
                    + ", failures=" + failures.get();
        }
    }

    public static void main(String[] args) {
        Ledger ledger = new Ledger();
        ObserveAdvice advice = new ObserveAdvice(ledger);
        TransferService observed = (TransferService) Proxy.newProxyInstance(
                TransferService.class.getClassLoader(),
                new Class<?>[] { TransferService.class },
                advice);

        try {
            observed.transfer("A", "B", -50);
        } catch (IllegalArgumentException e) {
            System.out.println("rejected: " + e.getMessage());
        }

        System.out.println("after rejected: A=" + ledger.balance("A")
                + ", B=" + ledger.balance("B"));

        Receipt result = observed.transfer("A", "B", 250);
        System.out.println("accepted: " + result);
        System.out.println("after accepted: A=" + ledger.balance("A")
                + ", B=" + ledger.balance("B"));
        System.out.println("observed: " + advice.counters());
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac BusinessContractAspectDemo.java
java BusinessContractAspectDemo
~~~

Expected output (**exact stdout when run sequentially**):

~~~text
rejected: invalid transfer
after rejected: A=1000, B=100
accepted: Receipt[from=A, to=B, amountCents=250]
after accepted: A=750, B=350
observed: calls=2, failures=1
~~~

Meaning of the example:

- Rejecting negative amounts is a **rule of `Ledger`**, not dependent on the proxy. Direct `ledger.transfer(...)` calls obey the same contract.
- The observation Aspect does not turn `-50` into `50`, hide `IllegalArgumentException`, or record a false “success”.
- With JDK dynamic proxies, reflection's `InvocationTargetException` is unwrapped so callers receive the **original cause**. Unwrapping preserves exception semantics rather than altering business causes.
- `invocations=2` and `failures=1` are purely telemetry; they do not affect balances.
- The code models an in-memory ledger solely for study. Addition is checked **before either update**, so overflow throws before mutating any balance in this sequential demo. In production, arithmetic errors still belong in the contract alongside proper concurrency, durability, transactions, and idempotency.
- The proxy intercepts **calls going through the interface proxy**. It does not automatically intercept self-calls inside the target object or other call paths.

A useful code-review rule of thumb is comparing direct `ledger.transfer(...)` against `observed.transfer(...)` through the Aspect. **Returned data, state mutations, and contractual exceptions must be equivalent**, apart from explicitly defined technical effects such as telemetry or published quota rejections.

## 6. Separating business validation from cross-cutting validation

Not all “validation” must be hand-written in every method, nor can every validation move into a shared Aspect. Distinguish:

### 6.1. Business-meaningful validation

Examples:

- `amountCents > 0`.
- Status `PAID` may transition to `REFUNDED` only under refund policy.
- Only products belonging to an eligible customer segment may be ordered.
- Refund amount must not exceed what was actually paid.

These rules typically depend on entities, state, and use cases. Express them in the domain model or application service, test them independently, and ensure they hold on non-woven paths.

### 6.2. Reusable boundary checks

Checks on payload size, header formatting, or general authorization rules can be applied by an interceptor/Aspect to avoid duplication. Even then:

- There must be a **public specification** in the API or policy intelligible to callers.
- Interception points must cover **every protected access path**; bypasses must not become vulnerabilities.
- Critical security rules should not depend solely on an easily bypassed proxy.
- Rejections carry explicit error codes, never disguised as “empty” data or false success.
- Domain invariants remain enforced where data is owned whenever necessary.

If an Aspect enforces authorization, it implements an observable contract; executing via advice does not make authorization a hidden implementation detail. In systems with multiple entry points, layer boundary checks and protect the domain appropriately.

## 7. How to write the contract before attaching an Aspect

A helpful decision workflow:

1. **State the use case and state:** what the command does, which entities change, and which invariants must always hold.
2. **Define the API clearly:** parameter/return types, preconditions, error types, side effects, retry policies, timeouts, and idempotency.
3. **Write contract tests without Aspects:** especially for bad inputs, race conditions, and mid-operation failures.
4. **List cross-cutting concerns:** telemetry, tracing, shared quotas, context propagation, or technical error mapping.
5. **Design advice strictly within documented authority:** specify whether it may mutate args, block calls, return fallbacks, or retry; disallow those by default.
6. **Verify behavior parity before/after weaving:** inputs, outputs, exceptions, side effects, execution counts, and latency.
7. **Ensure non-advised paths do not break invariants:** including internal calls, test paths, async tasks, or direct calls.
8. **Document policies for operations and observability:** maintainers should see why a call was rejected/timed out and which policy caused it.

A good contract can follow this structure:

~~~text
Operation: transfer(from, to, amount)
Preconditions: from/to exist and differ; amount > 0
Success: debit from, credit to, return Receipt
Failure: invalid transfer / insufficient funds / unknown outcome
Side effects: balances change exactly once upon success
Retry: allowed only with contractual idempotency key
Timeout: do not infer rollback when outcome is unknown
Cross-cutting: tracing, counters; quota if declared by API
~~~

This template is illustrative, not a claim that the ledger demo supports retries, idempotency keys, or distributed systems. Fields must reflect what the real API implements; mark unsupported features explicitly as unsupported.

## 8. Exception translation, fallbacks, and API compatibility

### 8.1. When is exception translation valid?

Mapping a low-level infrastructure error to a stable API error shields callers from low-level library coupling. For example, an API contract declares `STORAGE_UNAVAILABLE` for storage connection failures. Advice at the proper boundary can map matching errors, preserve `cause` for diagnostics, record metrics, and preserve success/failure visibility.

Never translate every `RuntimeException` to “not found”, since those exceptions may be bugs, validation errors, or authorization errors. Translation requires an explicit mapping table and clear handling for unrecognized errors.

### 8.2. Fallbacks are business outcomes

An Aspect returning cached data when downstream fails enforces **acceptable stale data** semantics. Callers must know: how stale data can be, whether stale markers appear, and which operations allow fallback. If an API promises realtime data, silent fallbacks cause bad decisions.

When replacing a write command, exercise extreme caution: “simulating success” for an unconfirmed write is usually unacceptable. A `QUEUED` or `PENDING` status can fit **if already in the contract** with a mechanism to complete later.

### 8.3. Existing contracts and backward compatibility

Adding an Aspect meant only to “standardize” can be a breaking change:

- Previously thrown exceptions get swallowed.
- Callers previously receiving `null` now receive exceptions, or vice versa.
- Previously succeeding calls now hit rate limits.
- Operations get retried and double side effects.
- Tracing advice adding thread-local context leaves async threads dirty if cleanup fails.

Evaluate changes by **observable behavior** and API versioning. Never treat unchanged target method bodies as proof of “no contract change”.

## 9. Special hazards at asynchronous boundaries

A method can return `Future<Result>` immediately while work is still running. Synchronous around advice observes “returned handle cleanly”, not “business operation succeeded”.

For example, advice:

~~~java
// Illustrating broken logic, not a standalone program:
Object handle = proceed();
audit("business-success"); // WRONG if handle is an unfinished Future
return handle;
~~~

If the worker later fails, the `"business-success"` audit contradicts reality. To report business status, attach an observer to the **appropriate completion signal**, preserve cancellation/error semantics, and prevent telemetry errors from corrupting the handle.

Other traps:

- **Timeout does not mean rollback:** caller stopping its wait does not prove background work or remote commands stopped.
- **Cancel does not mean resources closed:** the worker may still be running cleanup.
- **Callbacks may run on other threads:** context/authorization/transactions do not automatically travel via `ThreadLocal`.
- **Async retries can multiply side effects:** the same operation ID/idempotency key must be preserved per contract, retrying only when state permits.
- **Fan-out tasks:** one branch failing does not automatically specify whether the whole operation fails or rolls back; explicit combination rules are needed.

Never let an Aspect turn “request accepted” into “business completed”. If an API returns `CompletionStage<Receipt>`, the contract must state when the stage succeeds, which exceptions are emitted, cancellation responsibilities, and when side effects become visible.

## 10. Execution policies can be part of the contract

Some AOP mechanisms are called “execution policies” yet directly impact callers. Clarify them before enforcement.

| Policy | What callers can observe | What must be published |
| --- | --- | --- |
| Timeout/deadline | Timeout errors, unknown outcomes, early wait stop | Timing reference, meaning of timeout for side effects |
| Retry | Longer latency, commands running multiple times | Max attempts, retry conditions, idempotency |
| Quota/rate limit | Rejected requests | Quota unit, scope, exhaustion error, retryability |
| Cache | Potentially stale values | TTL/consistency, invalidation, how to request fresh data |
| Authorization | Blocked requests | Required permissions, error codes, protected scope |
| Circuit breaker | Downstream not called | Temporary rejection rules, returned errors |
| Bulkhead | Commands rejected when slots full | Overload behavior, wait/queue durations |
| Logging/tracing | Extra observational side effects | Logged fields, cost, access controls, retention |
| Transaction boundary | Success/failure tied to commit unit | Actual atomicity, data-source scope, consistency |

For example, a **quota of 100 calls/second** may be a product billing tier or internal protection. If callers were promised “every valid request is processed”, a hidden quota breaks that promise. If the API declares `TOO_MANY_REQUESTS`, the exact same mechanism becomes a valid implementation of a stated policy.

Name policies clearly, version them, and test compatibility. Avoid sweeping pointcuts like “all methods starting with `save`” when those methods carry different semantics.

## 11. Advanced AOP implementation details

### 11.1. Pointcut precision and weaving scope

Depending on the AOP mechanism, join points can include method execution, method call, constructors, or field access. With proxies, only calls passing through the proxy are intercepted; **self-invocation** usually skips that proxy. With bytecode weaving, intercepted points can be broader, requiring control over which classes/libraries are woven.

If an invariant is enforced solely in an Aspect, a bypassed call path creates invalid state. That is why **core invariants must be guarded in the domain**, while Aspects reuse behavior at well-defined boundaries.

### 11.2. Advice ordering and composition

Suppose advice layers stack as:

~~~text
TraceAspect
  -> RetryAspect
       -> ValidateBoundaryAspect
            -> TransferService
~~~

One caller invocation may generate **one logical trace** yet multiple validations and domain runs. Reordering to:

~~~text
RetryAspect
  -> TraceAspect
       -> TransferService
~~~

may cause each retry to create a separate trace or span depending on context propagation. Different orderings alter execution counts, transaction scopes, accounting metrics, and observed error types. A system must have tested composition rules rather than relying on incidental class-loading order.

If authorization advice runs outside cache, it checks cache hits too. If authorization runs only on the origin-load path, cache hits can bypass it. That is not just technical ordering: it governs the data-protection contract.

### 11.3. Advice is code with bugs and costs

Aspects can throw exceptions, deadlock, leak thread-locals, saturate log I/O, or hold locks too long. Ensure:

- Keep telemetry inside an isolated error scope; never swallow business exceptions.
- Avoid calling `proceed()` twice unless replay is explicitly authorized by policy.
- In around advice, return exact results or propagate exact errors when not intentionally altering the contract.
- Place advice resource cleanup in `finally`, while tracking who actually owns each resource.
- Measure overhead and apply log sampling/rate limiting without dropping required metrics.
- Guard against recursion: logging advice matching its own join points can cause an aspect to intercept itself.

### 11.4. Do not confuse enterprise policies with infrastructure protection

A business rule may cut across multiple modules, yet being “cross-cutting” does not make it an invisible detail. For example, tenant isolation or anti-fraud checks may run in many places. Encapsulating checks in an Aspect makes them reusable, **yet** policy sources, protection goals, rejection cases, and bypass tests must be published in the security/business model.

Similarly, a business quota computed from customer contracts differs from a technical limiter protecting CPU. Both need distinct metric names, errors, and tuning permissions so flipping a technical operations switch does not change commercial customer terms.

## 12. Testing contracts with and without Aspects

A strong testing strategy has four layers.

**Layer 1 — Direct Domain/API.** Invoke implementations without Aspects using valid, invalid, and boundary inputs. Verify preconditions, invariants, postconditions, and exceptions. This ensures contracts do not hide inside advice.

**Layer 2 — Isolated Advice.** Use a fake target recording call counts and arguments while returning canned results/exceptions. Verify advice calls once, never mutates inputs, never swallows errors, and never alters contractual values; test errors raised inside telemetry too.

**Layer 3 — Behavioral Equivalence.** Run the same test suite directly against implementations and through proxies/weaving. Compare results, exception types, state transitions, and side effects. For published policies like quotas, test rejection paths specifically rather than demanding literal equivalence.

**Layer 4 — Composition and Integration.** Test retry + transaction + tracing + authorization + cache (as applicable), boundary-bypass calls, async flows, and side-effecting operations. Inject faults after downstream commits to uncover double charges, lost updates, and “unknown outcome” bugs.

### 12.1. Required scenario matrix

| Scenario | Expectation |
| --- | --- |
| Valid command, observation Aspect active | Result/state identical to direct call; telemetry increments |
| Invalid precondition | Rejected with exact error type; state unchanged |
| Unauthorized caller | Rejected on every protected path, zero data leaked |
| Telemetry advice fails | Never turns business success/failure into an uncontracted state |
| Retry after ambiguous timeout | Never re-executes side effects without idempotency guarantees |
| Cache hit after permission revocation | Never accidentally bypasses authorization |
| Exception from target | Preserves type/cause or maps per documented contract |
| Self-call / non-proxied path | Domain invariants still hold |
| Async callback fails after returning Future | Never records business success when returning the Future |
| Adding a new Aspect | Regression tests verify ordering and `proceed` counts |

### 12.2. Contract mutation testing

A helpful technique is intentionally writing a broken advice in tests: flipping a negative input positive, replacing an exception with success, auto-retrying a write, or skipping validation. The contract test suite **must fail** when semantics change. If tests stay green, coverage may only be measuring branches rather than real business outcomes.

No dedicated mutation framework is needed: create fake broken advices per failure mode and compare states and errors. What matters is testing invariants independently of implementation details.

## 13. Red flags during design reviews

Scrutinize closely whenever you hear statements or patterns like:

- “We don't need domain validation, the Aspect handles it.” → Risk of bypasses and missing invariant ownership.
- “On error, the Aspect returns a default object so the UI doesn't break.” → Creates false success or hides permission failures.
- “Retry every exception three times just in case.” → Multiplies side effects and amplifies load on failing downstreams.
- “The target method didn't change so the contract didn't change.” → Around advice can change observable behavior.
- “Timeout means the transaction was cancelled.” → Often only the caller stopped waiting while side effects still occurred.
- “All `save*` methods have identical transactions.” → Different operations carry different consistency boundaries.
- “No need to test objects directly since production uses Aspects.” → Leaves invariants unprotected on bypassed paths or broken weaving configs.
- “The Aspect checks permissions so every path is safe.” → Must prove pointcut/boundary coverage and test unauthorized paths.
- “Rate limiting is technical so callers don't need to know.” → If callers can be rejected, error and retry contracts are required.
- “Advice logs everything so auditing is covered.” → Logging/telemetry does not guarantee audit completeness, durability, access control, or compliance.

Whenever an Aspect alters anything callers **can observe**, treat it as a requirements change, not mere infrastructure refactoring.

## 14. Pre-release decision checklist

Before approving a new Aspect, answer clearly:

1. **Where is the contract?** In which API/domain are preconditions, invariants, postconditions, errors, and side effects defined?
2. **What does the advice add?** Telemetry only, or does it mutate args, alter returns, throw, suppress, retry, cache, or reject?
3. **Are there bypass paths?** What happens on direct calls, self-calls, workers, other endpoints, background jobs, or weaving config changes?
4. **Who owns business decisions?** Domain/service or published policy? Who is authorized to change and test the rules?
5. **Are errors preserved accurately?** Are invalid input, missing authorization, transient errors, and unknown outcomes distinguished?
6. **Are side effects safe if advice repeats?** Are idempotency keys, deadlines, and retry caps aligned with the contract?
7. **Is Aspect ordering tested?** Especially authorization, retry, cache, transaction, and metrics.
8. **Are pre/post-weaving tests present?** Comparing observable behavior with reliable state/exception assertions.
9. **Are async tasks tracked at the right point?** Returning a handle differs from business completion; cleanup matches lifecycle.
10. **Can operators distinguish domain vs. policy failures?** Telemetry identifies rejection source or policy parameters without leaking sensitive data.

AOP is powerful when consistently enforcing a **clearly defined contract**, reducing cross-cutting duplication, and improving observability. It becomes hazardous when leading code readers to believe one contract applies while runtime silently enforces another. Therefore, keep **business validity rules explicit and independently testable**, and use Aspects to implement appropriate cross-cutting policies within declared boundaries.