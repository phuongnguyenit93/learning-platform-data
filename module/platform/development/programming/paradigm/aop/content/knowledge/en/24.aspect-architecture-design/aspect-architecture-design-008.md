# Keeping Core Business Rules Explicit When Needed in AOP

## 1. Design problem: AOP separates concerns, yet should not hide business logic

In **Aspect-Oriented Programming (AOP)**, an aspect encapsulates behavior applicable at multiple **join points** via **pointcuts** and **advice**. Mechanisms such as timing, structured logging, boundary access checks, or trace span creation often fit this organization well. As a result, many method bodies no longer repeat identical infrastructure code.

However, decisions like **how an order price is calculated, when state transitions are allowed, what conditions approve or reject a transaction, or who is authorized to modify data** should not vanish from the business model merely because logic can be injected via advice.

**Central principle:** rules that govern core system outcomes and state need **explicit contracts, business-meaningful names, clear ownership, and direct tests**. AOP should support cross-cutting concerns at appropriate boundaries rather than turning domain rules into invisible side effects of method names or aspect ordering.

In practice, cross-cutting policies that affect execution rights still exist—such as authorization, transactions, or rate limiting. Thus we cannot say all advice must be purely observational. The right criterion is that **domain-meaningful variations must be expressed as explicitly declared policies or contracts** that can be located, reviewed, and verified, instead of hiding specialized branches inside an overly broad advice layer.

## 2. Distinguishing core business logic from cross-cutting concerns

**Business rule:** a condition, calculation, or state transition the system must obey to produce accurate outcomes. Examples: an order can only be finalized if items remain available; discount rates depend on customer tier and promotions; a payment cannot exceed an approved limit.

**Business invariant:** a condition that must remain true across state-commit milestones, such as non-negative order totals per domain rules, never issuing a refund twice for the same payment, or preventing unauthorized resource ownership transfers.

**Cross-cutting concern:** a responsibility repeating across many parts where the application mechanism is largely uniform, such as recording operation completion events, measuring duration, correlation IDs, telemetry, or enforcing a described policy.

**Application service / use case:** coordinates calls, policies, and domain components to fulfill a concrete business intent.

**Domain service / policy object:** captures rules that do not naturally belong to a single entity or need reuse, with clear input/output contracts for testing.

**Aspect:** an interception mechanism at join points that can wrap a use case or boundary to apply a shared policy. An aspect cannot automatically distinguish a business method from a helper without properly designed pointcuts/metadata.

| Question | Usually Domain Logic | Usually Cross-Cutting Concern |
| --- | --- | --- |
| Does it decide pricing, limits, ownership, or state transitions? | Yes | Only supports protection/observation |
| Must domain experts approve rule changes? | Usually yes | Depends on shared policy |
| Does output vary by product/customer type? | Usually yes | Mechanism is typically uniform |
| Can it be described by generic operation name, outcome, duration? | Can supply metadata | Usually the core focus |
| If removed, does the business outcome become wrong? | Signal to keep explicit | If authorization, must have explicitly declared enforcement |
| Can it be tested directly with business inputs and outputs? | Should be done | Typically tests interception/metadata |

This table is an analytical tool. Not every responsibility belongs exclusively to one side. A good design can use an **aspect to trigger the check** while a **domain policy** defines the rule content. For instance, advice knows when to ask for permission; the policy knows whether an employee may approve a given file.

## 3. What does "explicit" mean?

A rule is sufficiently explicit when a maintainer can:

1. **Find it** by use case, policy, or invariant name.
2. **Know who owns it**: entity, domain service, application service, policy object, or official business configuration.
3. **Know when it runs**, relative to data reads, writes, and commits.
4. **Read its contract**: inputs, outputs, failure states, side effects, and applicability conditions.
5. **Test the rule directly** without booting an entire weaving system or opaque proxy chain.
6. **Assess impact** when editing rules: which use cases are affected, which data needs migration, which execution paths must uphold invariants.
7. **Distinguish** business outcomes from telemetry/logging and infrastructure error handling.

Explicitness does not require writing huge `if` chains inside every method. A well-named policy object, controlled decision table, state machine, or versioned rule evaluator is explicit if its call site, contract, and owner are visible.

Do not mandate a single representation style. The goal is giving business decisions **an architectural home and verifiable evidence**, rather than letting them fire merely because a pointcut happened to match.

## 4. Signs too much business logic has crept into an Aspect

### 4.1. Advice modifies return values by customer type

Around advice spots a pricing method, calls `proceed`, and silently subtracts 10% if a `ThreadLocal` carries a VIP flag. Readers of the pricing method mistakenly assume it returns the final price; discount rules do not live alongside pricing definitions, and tax/discount order can shift with advice ordering.

### 4.2. Advice transitions business state

After-returning advice around every method named `save` automatically transitions orders to `APPROVED`. Persisting data and making approval decisions carry distinct meanings; a method name or technical call cannot express approval criteria.

### 4.3. Pointcuts hardcode specialized class and method names

For example, "when class is `PremiumOrder` and method is `update`, apply regional tax X" couples business rules to code structure. Renaming the class silently drops the rule while business requirements never changed.

### 4.4. Adding a use case forces editing many `if` branches inside an Aspect

An aspect accumulating custom conditions for `Order`, `Invoice`, `Payment`, `Membership`, and `Refund` gradually becomes a convergence point for unrelated domains. Teams owning separate domains risk breaking each other unintentionally.

### 4.5. Advice errors or retries mutate business state silently

Generic around advice retries every exception, including non-idempotent money transfer methods. One user request can trigger duplicate side effects. If retry is an intentional policy, it needs explicit bounds on idempotency, retryable error types, attempt counts, and outcomes rather than running silently across every method.

### 4.6. Tests verify only proxies, skipping domain contracts

If testing a discount requires wiring weaving and pointcut configuration just to observe how 10% applies, pricing logic likely sits in the wrong layer. Pricing tests should invoke a pricing policy or use case with a clear contract; aspect tests should verify only the cross-cutting concern works.

## 5. When do domain rules belong in an entity, service, or policy?

There is no single rigid answer for every model, yet practical guidelines apply:

| Rule | Candidate Location | Rationale |
| --- | --- | --- |
| Status can transition from `DRAFT` to `APPROVED` only when conditions hold | Entity/aggregate or domain service | Protects state invariants |
| Final price computed from base price, tax, and promotions | Pricing policy/domain service | Clear business formula, varies by order type |
| A task must call three services in sequence | Application service/use case | Coordinates workflow and outcomes |
| An action requires permission on a resource | Authorization policy + enforcement point | Decides by subject/action/resource |
| Record operation outcomes in shared schema | Logging aspect at business boundary | Shared mechanism, minimal domain coupling |
| Measure duration of each operation | Metrics aspect or lifecycle instrumentation | Shared observation separated from domain formulas |
| Retry dependency calls with safe contracts | Retry policy + dedicated interceptor | Requires idempotency and error-type contract |
| Check stock limits before update | Domain/storage boundary, proper transaction | Prevents races and protects actual data |

A **domain service** does not have to be stateful. What matters is clear inputs, outputs, and preconditions. A **policy object** lets rules change without placing a list of method-name `switch`/`if` checks inside advice.

## 6. Do not confuse "cross-cutting" with "identical everywhere"

A requirement can appear across multiple domains yet share only a name.

For instance, "validate" appears in account creation, order placement, and payment. Structural input validation may share a common abstraction, whereas payment limit checks, user age rules, and inventory checks differ completely. You cannot create a single `ValidationAspect` matching every method named `process` and treat all rules as uniform.

Similarly:

- **Caching:** shared storage mechanics, yet keys, TTL, tenant isolation, and invalidation vary by domain.
- **Retry:** shared retry loop, yet idempotency guarantees, backoff, and error classification differ.
- **Transactions:** shared begin/commit mechanics, yet atomicity scopes and rollback rules can differ.
- **Authorization:** shared enforcement, yet resource policies and delegation differ.
- **Logging:** shared schema possible, yet never permitted to print raw arguments containing sensitive data.

Hence separate **stable mechanisms** from **varying policies**. Aspects coordinate mechanisms at boundaries; individual domains provide required metadata/policies.

## 7. An anti-pattern and how to improve it

### Anti-pattern: advice mutating prices

Not-recommended pseudocode:

~~~text
around *calculatePrice*(...):
    price = proceed()
    if currentUser.isPremium():
        return price * 0.9
    return price
~~~

Architectural bugs likely to occur:

1. One method returns post-tax price and another returns base price; 10% applies at inconsistent points.
2. Callers cannot tell discounts are part of the contract.
3. Advice relying on ambient context can lose it across executors or threads.
4. When one method calls another method also matching the pointcut, the discount can apply twice.
5. Method renames can drop or double-apply the rule.
6. Floating-point arithmetic can introduce currency rounding bugs without money types/rounding rules.
7. Promotion rules evolve over time without versioning or a policy owner.
8. Return values change after `proceed` without matching persisted or audited amounts.

### Design with clear responsibilities

~~~text
CheckoutUseCase
    -> validate input / build plan
    -> PricingPolicy.calculate(request, customerContext)
    -> produce PriceQuote per tested formula
    -> confirm/persist state when appropriate

ObservabilityAspect
    -> observe use-case boundary
    -> record start/outcome/metric
    -> return use-case result intact
~~~

`PricingPolicy` can be an interface with concrete implementations; external versioned rule engines also work when governed. What must stay clear is that **a use case explicitly invokes a formal policy**, and the policy determines prices. The aspect does not need to know customer tiers.

## 8. Runnable Java 17: explicit pricing rules, Aspect only records events

This example illustrates two responsibilities:

- **PricingService** calculates prices per concrete business rules: positive quantity, non-negative unit price in cents, 10% subtotal discount for premium customers; fractional cents in the discount are truncated via integer division.
- **OperationLoggingAdvice** observes methods annotated with `BusinessOperation`, logging start/end or error without altering the quote.

It uses a JDK dynamic proxy to demonstrate interception on interface methods with no external AOP library dependencies.

Create file **ExplicitBusinessRulesDemo.java**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public final class ExplicitBusinessRulesDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface BusinessOperation {
        String value();
    }

    record QuoteRequest(int quantity, int unitPriceCents, boolean premium) { }

    record PriceQuote(int subtotalCents, int discountCents, int totalCents) { }

    interface PricingService {
        @BusinessOperation("price.quote")
        PriceQuote quote(QuoteRequest request);
    }

    static final class DefaultPricingService implements PricingService {
        @Override
        public PriceQuote quote(QuoteRequest request) {
            if (request == null || request.quantity() <= 0
                    || request.unitPriceCents() < 0) {
                throw new IllegalArgumentException("invalid quote request");
            }

            // Pricing policy is explicit domain code.
            int subtotal = Math.multiplyExact(
                    request.quantity(), request.unitPriceCents());
            int discount = request.premium() ? subtotal / 10 : 0;
            int total = Math.subtractExact(subtotal, discount);
            return new PriceQuote(subtotal, discount, total);
        }
    }

    static final class OperationLoggingAdvice implements InvocationHandler {
        private final PricingService target;

        OperationLoggingAdvice(PricingService target) {
            this.target = target;
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            BusinessOperation metadata =
                    method.getAnnotation(BusinessOperation.class);
            if (metadata == null) {
                return invokeTarget(method, args);
            }

            String operation = metadata.value();
            System.out.println("BEGIN " + operation);
            try {
                Object result = invokeTarget(method, args);
                System.out.println("END " + operation + " outcome=returned");
                return result;
            } catch (Throwable error) {
                System.out.println("END " + operation + " outcome=threw type="
                        + error.getClass().getSimpleName());
                throw error;
            }
        }

        private Object invokeTarget(Method method, Object[] args)
                throws Throwable {
            try {
                return method.invoke(target, args);
            } catch (InvocationTargetException wrapper) {
                throw wrapper.getCause();
            }
        }
    }

    public static void main(String[] args) {
        PricingService service = (PricingService) Proxy.newProxyInstance(
                PricingService.class.getClassLoader(),
                new Class<?>[] { PricingService.class },
                new OperationLoggingAdvice(new DefaultPricingService())
        );

        PriceQuote premium = service.quote(new QuoteRequest(3, 1000, true));
        System.out.println("premium_total=" + premium.totalCents());

        PriceQuote regular = service.quote(new QuoteRequest(2, 500, false));
        System.out.println("regular_total=" + regular.totalCents());

        try {
            service.quote(new QuoteRequest(0, 1000, true));
        } catch (IllegalArgumentException error) {
            System.out.println("rejected="
                    + error.getClass().getSimpleName());
        }
    }
}
~~~

Compile and run on Java 17 or later:

~~~bash
javac ExplicitBusinessRulesDemo.java
java ExplicitBusinessRulesDemo
~~~

Exact expected stdout:

~~~text
BEGIN price.quote
END price.quote outcome=returned
premium_total=2700
BEGIN price.quote
END price.quote outcome=returned
regular_total=1000
BEGIN price.quote
END price.quote outcome=threw type=IllegalArgumentException
rejected=IllegalArgumentException
~~~

### Code analysis

**Domain rules are readable directly inside `DefaultPricingService`.** `QuoteRequest` validates `quantity` and `unitPriceCents`; when valid, `subtotal = quantity * unitPriceCents`; premium `discount = floor(subtotal / 10)` via integer division; `total = subtotal - discount`. With 3 * 1000 cents, subtotal is 3000, discount 300, total 2700. With 2 * 500 cents for a regular customer, discount is 0, total 1000.

**`Math.multiplyExact` and `Math.subtractExact`** catch integer overflow via `ArithmeticException` instead of producing corrupted numbers. Real applications may use a `Money` type and decimal arithmetic with dedicated rounding, currency, and limit rules; integer cents are used here for easily verifiable stdout.

**The aspect knows nothing about pricing formulas.** It checks only whether a method carries `BusinessOperation` and logs outcomes. When the premium discount rate changes from 10% to a new tier, we edit the pricing policy and price tests without touching pointcuts or logging logic.

**Advice preserves results and exceptions.** The proxy invokes the target once, returning `PriceQuote` intact or rethrowing the unwrapped cause from `InvocationTargetException`. `"outcome=returned"` describes only normal synchronous method return; if an API returns a failure wrapper or an incomplete `Future`, business success must be defined differently.

**The example instruments only proxy calls.** Calling `DefaultPricingService` directly skips advice while keeping the domain formula intact. This is a compelling reason why core rules must never live exclusively inside bypassable interception layers.

**Log lines exclude request payloads.** Production aspects must use structured loggers, stable schemas, proper correlation, and redaction. Never log raw arguments merely because reflection can access them.

## 9. Why core rules should not live exclusively inside proxies

AOP mechanisms intercept different points:

- **Proxies/interceptors:** generally observe calls routed through the wrapper. Direct target calls or self-invocation can bypass the interceptor.
- **Weaving on call join points:** selects method call sites; the pointcut set differs from execution join points.
- **Weaving on execution join points:** intervenes when methods execute; does not mean every constructor, field access, or async task is covered.
- **Runtime instrumentation:** can vary by config, environment, agent version, or class-loading order.

If a pricing rule or state invariant exists solely inside advice, any execution path bypassing advice drops the rule. For logging, missing a log is an observability flaw; for refunds or transfers, dropping core rules corrupts data and creates serious risk.

Mitigation steps:

1. Place domain invariants where state transitions execute or policies are explicitly invoked.
2. Map all entry paths: APIs, batch jobs, message consumers, schedulers, CLIs, test utilities, and cross-service calls.
3. Use AOP for boundary policy enforcement when justified, without assuming it replaces domain/storage safeguards.
4. Test both aspect-wrapped call paths and any direct paths that may exist.
5. Maintain coverage/architecture tests for protected operations whenever safety depends on pointcuts.

## 10. "Keeping explicit" does not mean copy-pasting logic everywhere

A common misconception is that only two choices exist: duplicate the same rule in every method or hide it in an aspect. In reality, rules belong in named abstractions:

~~~text
OrderApplicationService
  -> PricingPolicy.calculate()
  -> InventoryPolicy.ensureReservable()
  -> OrderAggregate.confirm()

RefundApplicationService
  -> RefundEligibilityPolicy.check()
  -> RefundAggregate.issue()

Cross-cutting aspects
  -> boundary logging / metrics / tracing
  -> authorization enforcement per declared policy
~~~

Each use case calls the appropriate policy rather than duplicating code. Explicitness lies in **dependency paths, names, and contracts**, not line count. When multiple use cases share a policy, a domain service or policy object enables reuse while keeping the rule framed as a domain decision.

An overly "clever" aspect turns business calls into mysteries: readers see `calculate()`, yet discounts and taxes are silently tacked on across advice layers absent from the contract. That coupling makes refactoring and maintenance harder than any saved boilerplate is worth.

## 11. Invariants must be protected near the point of state change

Some rules inspect state that can change between check time and use time (**TOCTOU — time of check to time of use**).

Example:

~~~text
T1: advice checks balance >= withdrawal
T2: another transaction modifies balance
T3: business method executes withdrawal
~~~

A check at method entry does not guarantee the invariant still holds at T3. Sensitive operations need consistent enforcement: check and update within an appropriate transaction, optimistic versioning, conditional updates, or locking per the data model.

Boundary advice can assist with early checks, yet **durable state invariants** must never rest solely on a boolean read too early. They belong to the contract of the authoritative write/commit operation.

Similarly:

- "Transition `DRAFT -> APPROVED` only when valid" must be enforced in state-transition logic even when triggered by batch jobs.
- "Never refund the same payment twice" needs idempotency keys/unique constraints or proper deduplication.
- "Never exceed inventory" requires concurrency control at write time.
- "Never access another tenant's data" requires data-source guards and resource authorization, not trusting caller-supplied tenant IDs.
- "Never honor revoked permissions" requires checking authorization decision lifetimes and revalidation points.

## 12. Authorization: shared mechanism vs. specific access rules

Authorization requires careful separation of responsibilities. An authorization aspect can:

1. Select marked or contracted protected operations.
2. Obtain the **trusted principal** and invocation context.
3. Resolve the action and resource descriptor.
4. Invoke a policy evaluator.
5. Deny before `proceed` when permissions are insufficient.
6. Emit safe decision events and clean up context.

However, **rules** like "employees may approve contracts only in their department and below their granted limit" belong in explicit, testable policies backed by trustworthy resource data. Never stuff per-contract special conditions into a shared `AuthorizationAspect`.

Furthermore, `ThreadLocal` context alone does not guarantee authenticated identity. Resource permissions can change; allow decisions require appropriate scope, expiration, and revalidation. Direct calls bypassing proxies must never bypass critical enforcement.

**This is not a reason to avoid AOP for security.** It is a reason to separate the **enforcement mechanism** from **policy evaluation** and place controls at proper trust boundaries.

## 13. Retries, transactions, and caching also carry domain rules

### Retry

A generic retry advice is safe only for operations with matching repetition contracts. Sending emails, charging cards, or changing state may not be idempotent. Never blindly retry every `RuntimeException`.

Express policies explicitly: attempt limits, backoff, retryable exceptions, deadlines, idempotency strategy, and final-attempt handling. If an operation cannot tolerate retries, exclude it or restructure the mechanism.

### Transaction

A transaction aspect can begin/end transactions, yet **atomicity boundaries** are tied to use cases and invariants. Mechanically splitting one operation across multiple transactions or holding a transaction across async boundaries produces unwanted states. Commit/rollback rules must reflect business rules and storage APIs.

### Cache

Caching advice reduces recomputation, yet keys, TTL, invalidation, tenant isolation, consistency, and sensitive data handling must be explicit. If a cache serves stale prices after a promotion changes, business policy fails. Never treat "every method starting with `get`" as proof caching is safe.

A general guideline: when a **policy embeds variable domain knowledge**, keep that knowledge in an explicit component even when the mechanism is coordinated by advice.

## 14. Aspect ordering can alter business meaning

An operation may be wrapped by multiple aspects:

~~~text
LoggingAdvice
  -> AuthorizationAdvice
    -> RetryAdvice
      -> TransactionAdvice
        -> businessOperation
~~~

With this order, outer logging captures denials too; retries can run inside or outside transaction advice. Reordering can cause transactions to span all retries, permission checks to run per attempt, or timers to measure different scopes.

Define and test:

- Which advice may **block calling `proceed`**?
- Which advice may **repeat `proceed`** and when?
- Which exceptions trigger rollback vs. retry?
- Does the timer measure operation, attempt, or dependency?
- At which milestone is the business outcome recorded?
- If an advice layer throws, what do outer layers see?
- With security context, which thread creates and closes the scope?
- For async tasks, which advice layers exit before the task finishes?

Core rules executed across multiple unordered or unverified advice layers are hard to keep correct. Invoking policies explicitly inside use cases keeps at least business decision points clear.

## 15. Asynchronous lifecycles: return is not the final outcome

A method may only submit work and return a `Future` or `CompletionStage`:

~~~text
around advice enters
  -> proceed() returns CompletionStage
around advice exits
  -> task still executing
  -> completion occurs later
~~~

If an aspect places "finalize order only if stock suffices" in after-returning, it may run **before the stock-check work finishes**. Likewise, recording success when a method returns a stage marks the wrong milestone.

Separate:

- **Invocation lifecycle:** duration the intercepted method runs until synchronous return/throw.
- **Task lifecycle:** from actual work execution until termination and resource cleanup.
- **Completion lifecycle:** signal that the result finished—success, error, cancel, or timeout per API.
- **Business commit lifecycle:** durably confirmed state changes.

Rules depending on final data must run where data resides and state changes are authorized. Completion observers can record metrics/logs at the right milestone, without replacing policies enforced at task/transaction boundaries.

Never hold short-lived invocation locks, transactions, or scopes until long-running tasks complete unless resources are designed for that lifecycle. When propagating identity or correlation across executors, use immutable snapshots, dedicated worker scopes, and `try/finally` cleanup.

## 16. Logging and tracing aid business understanding, not define it

Logging advice might emit:

~~~json
{
  "event": "operation_finished",
  "operation": "order.checkout",
  "outcome": "success",
  "duration_ms": 37,
  "correlation_id": "req-42"
}
~~~

This is illustrative data, not Java stdout. It aids search and aggregation, yet **is not proof a transaction committed** if emitted before commit.

Guidelines:

- Never log passwords, tokens, payment details, or full objects out of convenience.
- Operation names and error codes should be stable with bounded cardinality; never put per-order IDs into standard metric labels.
- If an operation makes multiple retry attempts, do not count each attempt as a business operation.
- If multiple aspects/instrumenters record business completion, avoid double counting.
- Auditing requires integrity guarantees and needs its own mechanism; never equate `logger.info` with durable audit events.

**Business rules** should emit clear outcomes; **observability aspects** consume those outcomes to observe, rather than guessing or silently mutating outcomes after business execution returns.

## 17. Valid cases for behavior-affecting aspects

Not all advice must be read-only. Some concerns govern control flow and can live in aspects when contracts are declared:

| Concern | Intentional Effect | Key Safety Conditions |
| --- | --- | --- |
| Authorization | Deny before processing | Trusted principal, resource policy, no bypass |
| Rate limiting | Reject or wait for permit | Clear key, quota, resource, and permit lifecycle |
| Transaction | Commit/rollback | Atomicity boundary, propagation, exception policy |
| Retry | Re-execute attempts | Idempotency, deadline, error types, attempt limit |
| Circuit breaker | Fail fast when dependency fails | Explicit breaker state, fallback, and error contract |
| Shared input normalization | Normalize contracted inputs | Never silently alter domain-specific meaning |

Common thread: **the impact is published in APIs, metadata, or architecture**, backed by tests for allow/deny, side effects, exceptions, concurrency, and pointcut matching. When domain logic changes frequently, keep policies explicit while letting aspects enforce the mechanism.

If a concern appears in only one place or requires many business exceptions, calling an API directly is usually simpler.

## 18. Common mistakes and how to fix them

### Mistake A: "Duplicate code means we need an aspect"

Repeated pricing snippets should probably become a `PricingPolicy`. AOP fits when **the policy applied at join points** is stable, independent of local formulas.

### Mistake B: "Business rules in advice stay easy to maintain"

Advice applying discounts based on method names makes policies hard to trace, test, and refactor. Move rules to policies with clear inputs/outputs and leave observation/boundary enforcement to advice.

### Mistake C: "If the pointcut matches, all paths are protected"

Proxies can be bypassed; self-invocation or direct target calls skip interceptors. Run runtime tests and place key invariants where bypassing is hard.

### Mistake D: "Changing aspect order affects only logs"

Retries, transactions, authorization, and caching can alter actual behavior, side-effect counts, or commit timing. Document composition contracts and test ordering.

### Mistake E: "Normal method return equals business success"

Methods can return `Result.Failure`, incomplete `Future`s, or uncommitted data. Observers and policies must respect lifecycles instead of mechanically assuming success in after-returning hooks.

### Mistake F: "Hiding rules in annotations is explicit enough"

Annotations can carry metadata; when policies depend on dozens of fields or domain branches, use named, versioned, tested components/policies. Never turn annotation strings into an untestable business DSL.

### Mistake G: "Instrumentation errors can fail the operation"

A logger or serializer throwing inside advice can mask original exceptions; stray callbacks can alter dependent stages. Define failure policies so observation never accidentally breaks business contracts.

### Mistake H: "More aspects mean cleaner separation"

Systems with overlapping pointcuts produce duplicate logs/metrics, tangled ordering, and poor understandability. Assign concern owners, clear scopes, consistent naming, and integration tests.

## 19. Decision questions: AOP vs. explicit abstraction

Before creating a new aspect, answer:

1. **Who owns the rule?** Domain team, security team, or platform team?
2. **Does the rule vary by product/customer?** If yes, where should the domain policy live?
3. **Can someone reading only the use case understand the business outcome?** If not, are rules hidden in advice?
4. **Does removing the AOP mechanism corrupt data?** If yes, protect invariants in domain/storage or trustworthy enforcement boundaries.
5. **Will the pointcut survive renames, helper extractions, or class moves?**
6. **Must it call `proceed` multiple times or alter return values?** If yes, are contracts and idempotency clear?
7. **Do multiple mechanisms observe the same operation?** If yes, who owns metric/log outcomes?
8. **Are async, retries, transactions, or cancellations involved?** Have lifecycle milestones been separated?
9. **Can the policy be tested standalone without weaving?**
10. **Does editing one business rule impact unrelated operations?** If yes, is advice scope too broad?
11. **Do performance/traceability costs justify reduced code scattering?**
12. **Can any call path bypass proxies or observers?** Do invariants still hold on that path?

If most answers point to varying domain logic or state dependence, prefer **policy objects, domain services, state machines, or use-case methods**. If the concern has uniform semantics and stable cut points, an aspect is a good candidate.

## 20. Testing architecture and behavior

### Business policy tests

- All premium/regular cases and quantity/unit-price boundaries match formulas.
- Invalid inputs throw defined exceptions.
- Overflow, rounding, and currencies obey contract.
- Changing pricing rules requires no edits to logging advice.
- Domain invariants hold even when calling implementations directly without proxies.
- Side effects reflect policy outcomes at commit time, not stale values.

### Aspect tests

- Pointcuts match only operations requiring observation or protection.
- Advice invokes `proceed` once unless retry is explicitly designed.
- Original return values and exceptions remain intact.
- Helper methods and direct calls emit no logs if outside pointcuts.
- Nested aspects do not double-count business outcomes.
- For async, never record completion merely because a method returns a stage.
- Thread/correlation contexts clean up in `finally`, never leaking into thread pools.
- Observer failures follow explicit policies without accidentally failing business calls.

### Integration tests

- Real entry paths (requests, messages, jobs) reach use cases accurately.
- Protected operations cannot bypass required enforcement.
- Ordering of authorization, retries, transactions, and logging matches contract.
- Pointcut changes do not silently disable business rules.
- Domain refactors do not arbitrarily inflate or drop business event counts.

A strong benchmark: **domain rule tests still pass when observation-only aspects are disabled**. For behavior-affecting authorization/transaction aspects, test mandatory boundaries explicitly without disabling safeguards in live systems.

## 21. Process for refactoring an Aspect overloaded with business logic

**Step 1 — Isolate behavior.** List conditional branches inside advice deciding prices, statuses, limits, ownership, or side effects; flag purely infrastructural branches.

**Step 2 — Identify domain owners.** Which rules belong to pricing, orders, payments, memberships, or inventory? Who approves policy updates?

**Step 3 — Write characterization tests.** Cover normal, boundary, failure, concurrency, and legacy data cases. Preserve valid behavior while exposing broken or ambiguous behavior.

**Step 4 — Extract named, contracted policies.** Move formulas, state transitions, and specialized rules to domain services/policies/aggregates. Publish inputs, outputs, errors, rounding, and versions.

**Step 5 — Have use cases call policies explicitly.** Reading code reveals when business decisions happen rather than relying on method names to trigger AOP advice.

**Step 6 — Narrow advice back to shared mechanisms.** Logging, metrics, tracing, or enforcement now receive proper metadata and policy components; delete leftover domain branches.

**Step 7 — Verify every call path.** Direct implementation calls, proxies, nested calls, async, retries, and alternate entry paths.

**Step 8 — Reconcile results and observability.** Refactored business logic preserves intended semantics; telemetry emits signals with proper owners and no duplicates.

You do not need to migrate every branch at once. Each extracted piece needs a contract and tests before switching call paths, especially on workflows touching critical data.

## 22. Quick review checklist

- [ ] Rules determining business outcomes appear via clearly named services/entities/policies.
- [ ] Domain invariants are protected at authoritative points even when proxies are bypassed.
- [ ] Aspects apply cross-cutting concerns with shared semantics and verified pointcuts.
- [ ] Pointcuts do not depend indiscriminately on helper names or volatile packages.
- [ ] Metadata/annotations express public policies without hiding dozens of domain special cases.
- [ ] Advice preserves return values and exceptions aside from explicitly published effects.
- [ ] Retries have idempotency and error policies; transactions have accurate boundaries.
- [ ] Async invocation, task completion, and durable commit are distinguished.
- [ ] Logging/auditing never fabricate business truth or leak sensitive data.
- [ ] Metrics/spans/logs have clear owners without double counting across tools.
- [ ] Policies have standalone unit tests; aspects have dedicated interception/composition tests.
- [ ] Domain refactors do not lose rules due to renames or changed call paths.
- [ ] Code organization helps maintainers understand business conditions directly from use cases.

## 23. Summary through a scenario

Suppose a team receives a requirement: "Premium customers get a 10% discount on eligible products; orders exceeding credit limits must be rejected; every quote request must log duration and outcome."

A clean architecture:

- **PricingPolicy** defines eligible items, discount rate, tax ordering, and rounding.
- **Eligibility/LimitPolicy** defines credit limits and rejection conditions.
- **QuoteUseCase** calls the policies, produces results, and coordinates behavior.
- **ObservabilityAspect** records one completion event, duration, and correlation ID at the selected boundary.
- **Authorization mechanism** permits only authorized callers to invoke the operation, backed by its own policy if needed.

When the discount rate changes, timing advice stays untouched; when log schemas change, `PricingPolicy` stays untouched. When adding a quote use case, reviewers see both the invoked policy and pointcut selection. Rules shaping business outcomes retain clear names, owners, and tests.

**Lesson:** keeping core business rules explicit is essential for AOP to deliver benefits without sacrificing explainability. Aspects handle cross-cutting mechanisms where cut points and contracts are clear; domain policies determine values, state, and invariants where they can be directly verified.