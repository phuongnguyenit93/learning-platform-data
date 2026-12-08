# Explicit Dependencies Instead of Accessing Global State

A coupon-validation feature passes on a developer's machine yet occasionally fails in the test suite. When run in isolation, the test passes; when run alongside other tests, the result changes. Closer inspection reveals the feature reads its repository from a mutable `static` variable and pulls the current time directly from the system clock. The outcome depends not only on the arguments passed in, but also on **state lying outside the caller's visibility**.

In the **CODE_QUALITY_FUNDAMENTALS** module, we study the properties that make source code **reliable, understandable, and easy to change**. This lesson in the **Structure and Dependencies** chapter focuses on the principle: **a component should explicitly declare what it needs to operate, rather than silently looking up or mutating global state**. Doing so helps readers follow data flow, testers control conditions, and maintainers swap a component with minimal impact elsewhere.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **explicit dependencies**, **hidden dependencies**, and **mutable global state**.
- Explain why accessing global state reduces understandability, testability, and concurrency reliability.
- Write Java code that passes dependencies via constructor or parameters, especially for repositories, configuration, and `Clock`.
- Recognize initialization boundaries, lifetime scope, and dependency ownership responsibilities.
- Choose right-sized improvements, avoiding turning dependency injection into unnecessary classes or parameters.

## 1. What Is a Dependency and When Is It Hidden?

A **dependency** is something a component needs in order to carry out its responsibility: input data, a time source, a storage mechanism, an HTTP client, policy configuration, or another service. A dependency does not have to be an object; it can be a value such as a time zone, a retry limit, or a currency code.

Compare:

~~~java
// Dependency is immediately visible in the signature.
boolean isExpired(Instant expiresAt, Instant now) {
    return !now.isBefore(expiresAt);
}
~~~

~~~java
// Dependency on current time is hidden inside the method body.
boolean isExpired(Instant expiresAt) {
    return !Instant.now().isBefore(expiresAt);
}
~~~

Both versions can be business-correct. Yet in the second version, the result changes with wall-clock time outside the caller's control. That is a **hidden dependency on the clock**, even though `Instant.now()` itself does not mutate a global variable.

The problem becomes clearer when a component accesses a shared object that can be modified from many places:

~~~java
// Example illustrating an organization prone to hidden dependencies.
final class GlobalState {
    static CouponRepository couponRepository;
}

boolean canRedeem(String code) {
    Coupon coupon = GlobalState.couponRepository.findByCode(code)
        .orElse(null);
    return coupon != null
        && coupon.active()
        && Instant.now().isBefore(coupon.expiresAt());
}
~~~

The signature `canRedeem(String code)` only indicates that `code` is needed, yet producing the right result also requires `GlobalState.couponRepository` to have been initialized, the repository to be in the right state, and the system clock to be at the expected instant. Another test could swap the global repository and unintentionally affect the current test.

### Concepts to Distinguish

| Concept | How to Recognize | Common Consequence |
| --- | --- | --- |
| Explicit dependency | Appears in parameters, constructor, or contract of the component | Easy to see what must be provided to construct and use the component |
| Hidden dependency | Component reaches out to an external source not stated in the contract | Hard to control during testing, hard to diagnose why behavior changed |
| Mutable global state | Shared data readable/writable from many places, e.g., an unprotected `static` field | Prone to unintended side effects across features and threads |
| Shared immutable constant | Value never changes after initialization, e.g., `static final int MAX_RETRIES = 3` | Usually causes no state-sharing issues if the value fits the context |
| Pure static function | `static` function depending only on parameters with no side effects | Usually easy to test; `static` itself is not a design flaw |

**Not every use of `static` is bad.** What matters is whether a component reads or mutates **hidden, mutable state**, and what difficulties that creates for understanding, changing, or verifying behavior.

## 2. Practical Effects of Global State

Suppose a system has `GlobalState.couponRepository` as above. Three different places may use it: web request handlers, background jobs, and the test suite. If one place replaces the repository with a mock version, another place can observe unexpected results.

| Problem | How It Arises | Symptom |
| --- | --- | --- |
| Test execution order affects results | Test A mutates global variable; Test B reads mutated value | Tests pass in isolation but fail when run together |
| Hard-to-reproduce bugs | Output depends on external data, time, and state beyond parameters | Sending identical arguments fails to reproduce the same outcome |
| Increased inter-component coupling | Many classes access a single shared object directly | Changing storage requires edits in many places |
| Hard to run multiple configs simultaneously | Global variable holds only one value at a time | Two tenants or two tests need different settings |
| Concurrency hazards | Multiple threads read/write shared state without proper synchronization | Race conditions, lost updates, inconsistent data |
| Hard-to-manage lifecycle | Unclear who creates, closes, and swaps resources | Resources stay open too long or are closed while still in use |

In Java, a `static` field can be accessed by multiple threads. Adding `volatile` can satisfy certain update visibility needs, yet **does not automatically make read-check-write sequences atomic** and does not solve arbitrary mutation from many places. Revisit ownership responsibilities and the concurrency model instead of merely adding a keyword.

## 3. Running Example: Validating Coupon Codes

Suppose the confirmed business requirements are:

- The coupon exists and is currently active.
- The coupon is valid only **before its expiration instant**; at the exact expiration instant it is no longer valid.
- Blank or non-existent codes are treated as invalid.
- The function only checks eligibility; it does not decrement usage counts or persist data.

We need two external sources: **the coupon repository** and **the current time**. Both sources should appear explicitly at the object creation boundary rather than being looked up in global variables.

### Data Model and Repository Contract

The snippets below illustrate Java 17 or newer. When placing them into a project, put each `public` type in its corresponding Java file.

~~~java
import java.time.Instant;
import java.util.Objects;

public record Coupon(String code, boolean active, Instant expiresAt) {
    public Coupon {
        Objects.requireNonNull(code, "code");
        Objects.requireNonNull(expiresAt, "expiresAt");
    }
}
~~~

~~~java
import java.util.Optional;

public interface CouponRepository {
    Optional<Coupon> findByCode(String code);
}
~~~

`CouponRepository` expresses exactly what the logic needs: look up a coupon by identifier. It does not prescribe whether data comes from JDBC, memory, or another service. This organization keeps the coupon validator focused on business policy.

### Passing Dependencies via Constructor

~~~java
import java.time.Clock;
import java.util.Objects;

public final class CouponEligibility {
    private final CouponRepository repository;
    private final Clock clock;

    public CouponEligibility(CouponRepository repository, Clock clock) {
        this.repository = Objects.requireNonNull(repository, "repository");
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    public boolean canRedeem(String code) {
        if (code == null || code.isBlank()) {
            return false;
        }

        return repository.findByCode(code)
            .filter(Coupon::active)
            .map(coupon -> clock.instant().isBefore(coupon.expiresAt()))
            .orElse(false);
    }
}
~~~

This design clearly expresses:

1. **Per-call business input** is `code`.
2. **Object-lifetime dependencies** are `CouponRepository` and `Clock`, supplied when constructing `CouponEligibility`.
3. **Expiration rule** is `now < expiresAt`; when `now == expiresAt`, the result is `false`.
4. **Missing or inactive** coupons also yield `false`.
5. The object cannot swap its own repository or clock after creation because fields are `final` with no setters.

`final` fields fix the **references** to dependencies. They **do not guarantee** that the underlying repository object is immutable, thread-safe, or side-effect-free. A real repository may still query a database; that matches its responsibility.

## 4. Why Passing `Clock` Makes Testing Reliable

Reading `Instant.now()` directly inside business logic ties tests to the real clock. If testing right around the expiration boundary or using `Thread.sleep()` to wait, results easily fluctuate with execution timing and machine speed.

`Clock.fixed(...)` lets us create a repeatable point in time:

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class CouponEligibilityTest {
    private static final Instant EXPIRES_AT =
        Instant.parse("2026-11-16T12:00:00Z");

    private CouponEligibility serviceAt(String currentTime, boolean active) {
        CouponRepository repository = code ->
            "SAVE10".equals(code)
                ? Optional.of(new Coupon("SAVE10", active, EXPIRES_AT))
                : Optional.empty();

        Clock fixedClock = Clock.fixed(
            Instant.parse(currentTime),
            ZoneOffset.UTC
        );
        return new CouponEligibility(repository, fixedClock);
    }

    @Test
    void acceptsActiveCouponBeforeExpiry() {
        CouponEligibility service =
            serviceAt("2026-11-16T11:59:59Z", true);
        assertTrue(service.canRedeem("SAVE10"));
    }

    @Test
    void rejectsCouponAtExactExpiry() {
        CouponEligibility service =
            serviceAt("2026-11-16T12:00:00Z", true);
        assertFalse(service.canRedeem("SAVE10"));
    }

    @Test
    void rejectsExpiredOrInactiveCoupon() {
        assertFalse(serviceAt("2026-11-16T12:00:01Z", true)
            .canRedeem("SAVE10"));
        assertFalse(serviceAt("2026-11-16T11:59:59Z", false)
            .canRedeem("SAVE10"));
    }

    @Test
    void rejectsUnknownAndBlankCode() {
        CouponEligibility service =
            serviceAt("2026-11-16T11:59:59Z", true);
        assertFalse(service.canRedeem("UNKNOWN"));
        assertFalse(service.canRedeem(" "));
        assertFalse(service.canRedeem(null));
    }
}
~~~

This test suite verifies points **before, at, and after the expiration instant** without waiting for real time to pass. The fake repository here is a simple lambda providing just enough data to test the policy. It neither boots the system nor writes to global variables.

**Limitation:** these unit tests do not prove the real storage adapter queries data accurately. If `CouponRepository` is implemented with JDBC or HTTP, integration tests are still needed for that adapter, covering missing data, connection failures, and expiration timestamps. Passing dependencies separates testing responsibilities; it does not replace every testing layer.

## 5. Constructors, Parameters, and Initialization Boundaries

Dependencies should appear at the level matching their **usage lifetime** and **ownership responsibility**:

| Passing Mechanism | When It Fits | Example |
| --- | --- | --- |
| **Method parameter** | Values varying per call | `canRedeem(String code)` |
| **Constructor injection** | Service needs a collaborator throughout its lifecycle | `CouponEligibility(CouponRepository, Clock)` |
| **Factory or application startup point** | Need to create and wire objects, select adapters, configure | Create real repository, real clock, then pass into service |
| **Explicitly scoped context object** | Multiple values belonging to one specific request/job | `RequestContext` holding verified tenant ID, correlation ID |

At the application startup point (often called the **composition root**), code can wire components together:

~~~java
// Illustration at the place where the production repository has been created.
CouponRepository repository = createCouponRepository();
Clock clock = Clock.systemUTC();
CouponEligibility eligibility = new CouponEligibility(repository, clock);
~~~

In this sketch, `createCouponRepository()` represents creating the real adapter, not a function defined in the example. The key point is that **one place knows how to construct objects**, while the business component knows only **the dependency contracts**.

You do not need Spring or a DI framework to apply this design. Plain Java constructors and parameters suffice for many programs. A framework can help automate wiring and lifecycle management as an application grows, yet it does not replace designing clear contracts and lifetimes.

### Do Not Turn a Parameter into a New "Global Bag"

A poor practice is passing a giant `ApplicationContext` object into every class:

~~~java
class CouponEligibility {
    private final ApplicationContext context;

    CouponEligibility(ApplicationContext context) {
        this.context = context;
    }

    // Internally pulls repository, clock, config, and any other service.
}
~~~

Even though `context` is passed through the constructor, the component can freely pull **any** dependency from inside it. Readers struggle to tell what it genuinely needs; every class becomes tied to a broad container. This pattern is often called a **service locator** or a variant of it.

Pass **only the exact contracts needed**. If a constructor requires ten different services, check whether the class shoulders too many responsibilities. Do not automatically hide everything inside a context object just to shorten the signature.

## 6. Depending on Contracts, Not Construction Details

In the example above, `CouponEligibility` needs `CouponRepository`, not how `JdbcCouponRepository` or `InMemoryCouponRepository` is constructed. This limits coupling between business logic and infrastructure details.

~~~text
      Application startup point
                |
        Create concrete adapter
                |
                v
    +-------------------------+
    | CouponEligibility       |
    | - CouponRepository      | ---> lookup contract
    | - Clock                 | ---> time source
    +-------------------------+
                |
                v
       Coupon validity rules
~~~

Replacing a JDBC repository with another adapter requires no edits to expiration rules as long as **both implementations adhere to the same contract**. That is a key benefit of separating dependencies.

However, not every object needs an interface. A simple value object, a pure class with stable behavior, or a utility with no I/O dependencies can be called directly. Creating interfaces solely to enforce "one interface per class" often increases code volume without increasing practical modifiability.

## 7. Lifetime Scoping and Concurrency

Even when dependencies are passed explicitly, **lifecycle and usage scope** must still be defined.

For example:

- `Clock.systemUTC()` can be shared by multiple services if usage requirements allow.
- A repository using a connection or transaction may need per-operation resources; never assume a JDBC connection can be freely shared across threads.
- Request-specific data, such as `tenantId` or user permissions, must be bound to the exact request/operation. Putting them in shared `static` variables risks reading another user's context.
- If using `ThreadLocal` or a framework-managed request context, understand propagation and cleanup across asynchronous threads; they do not safely make dependencies invisible.

| Design Question | Example to Clarify |
| --- | --- |
| Who creates the dependency? | Application startup point or a per-request factory? |
| Who owns the resource and closes it? | Who is responsible for closing pools, HTTP clients, or connections? |
| Can it be shared across threads? | Are repositories, caches, and stateful objects thread-safe? |
| What is the data scope? | Application-wide config, tenant-scoped, or per-request? |
| Can it be swapped in tests? | Can a fake repository and fixed clock be supplied? |

**Explicit dependency passing solves relationship visibility; ensuring concurrency safety and resource management still requires separate design decisions.**

## 8. When Is Dependency Injection Unnecessary?

A function with no I/O, clock, or shared-state dependencies can usually stay very simple:

~~~java
public final class Percentage {
    private Percentage() {
    }

    public static long calculate(long total, int rate) {
        if (total < 0 || rate < 0 || rate > 100) {
            throw new IllegalArgumentException("Invalid total or rate");
        }
        return Math.multiplyExact(total, rate) / 100;
    }
}
~~~

This function only needs its parameters and accesses no external state. It can be tested with inputs/outputs without instantiating objects or mocks. `Math.multiplyExact` signals an error if multiplication exceeds `long` range; overflow policy should match business requirements.

There is no clear benefit to creating `PercentageCalculatorInterface`, a factory, and a container just to call this function. Prefer the **simplest approach that fully expresses dependencies and preserves testable behavior**.

Immutable constants such as `static final int SECONDS_PER_MINUTE = 60` are also usually appropriate. The central issue is **mutable state, hard-to-control dependencies, or unclear responsibilities**, not the mere presence of the `static` keyword.

## 9. Incrementally Migrating Legacy Code Using Global State

A large project may have used a singleton or `static` variables for years. You do not need to replace everything at once if risk is high. Proceed step by step:

1. **Identify hidden dependencies:** read method bodies for `getInstance()`, mutable `static` reads, inline client instantiation, `Instant.now()`, or direct system configuration reads.
2. **Document existing behavior and business rules:** clarify inputs, outputs, errors, and side effects to preserve. Add tests around risky branches.
3. **Bring one dependency to the boundary:** e.g., add a `Clock` parameter or a constructor accepting `CouponRepository`.
4. **Update object creation sites:** select adapters and wire dependencies at an appropriate initialization layer, avoiding letting every call site construct them differently.
5. **Write independent tests:** use fakes/stubs and fixed data, verifying tests pass regardless of execution order.
6. **Remove old global access paths:** once all callers have migrated and tests pass, delete the unneeded shared path.
7. **Review lifecycle and deployment:** ensure resources are created, shared, and closed in the right scope; verify real integration flows.

### A Safe Migration Example

Suppose a legacy class reads `System.getenv("COUPON_ENABLED")` directly in multiple methods. If policy only needs an enable/disable flag at service creation time, you can use:

~~~java
public final class CouponFeature {
    private final boolean enabled;

    public CouponFeature(boolean enabled) {
        this.enabled = enabled;
    }

    public boolean isEnabled() {
        return enabled;
    }
}
~~~

The `enabled` value is read from the environment at initialization and passed in. Tests can construct `new CouponFeature(true)` or `new CouponFeature(false)` without mutating process-wide environment variables.

However, if the product requires **toggling the flag dynamically without restarting**, snapshotting the value once in the constructor will **change behavior**. In that case, the explicit dependency should be a `FeatureFlagProvider` with a clear contract regarding read timing and update consistency. How dependencies are passed must follow **real requirements**, not force everything into immutable values.

## 10. How to Evaluate After Refactoring

Do not judge the outcome solely by how many classes use injection. Check the impact on behavior and maintainability:

| Criterion | Before: Global State | After: Explicit Dependencies |
| --- | --- | --- |
| Reading signatures/constructors | Hard to tell which repository and clock are used | `CouponRepository` and `Clock` are visible |
| Testing time conditions | Depends on wall clock or requires global swap | Uses `Clock.fixed` |
| Running tests independently | May depend on order if tests mutate shared state | Each test builds its own service and fakes |
| Swapping storage adapter | Many places may access creation directly | Adapter selected at the wiring point |
| Tracing bugs | Must hunt where global state was mutated | Traceable from service construction and passed dependencies |
| Resource scope | Easily ambiguous if no one owns lifecycle | Clear location defining resource creation and closing |

These are **design expectations**, not automatic guarantees. If the underlying repository still holds unsafe shared state, or initialization passes the wrong adapter, bugs can still occur. Test and review critical paths.

During code review, ask:

- What dependencies does this component need? Can a reader spot them from its signature or constructor?
- Are values like time, configuration, permissions, and tenant ID scoped appropriately?
- Do tests have to alter process-wide state just to check one small feature?
- Does a change in an infrastructure adapter force edits to business rules?
- Who is responsible for creating, sharing, and releasing resources?
- Does adding an interface or factory genuinely solve a variation that needs support?

## 11. Practice Exercise

Given the following snippet in an order-processing system:

~~~java
final class AppGlobals {
    static int maxRetries = 3;
    static PaymentGateway gateway;
}

class PaymentService {
    boolean charge(String orderId) {
        for (int attempt = 0; attempt < AppGlobals.maxRetries; attempt++) {
            if (AppGlobals.gateway.charge(orderId)) {
                return true;
            }
        }
        return false;
    }
}
~~~

Assume `PaymentGateway` is an interface with method `boolean charge(String orderId)`. The snippet illustrates dependencies and omits real payment-safety policies.

**Question A.** Which dependencies are hidden in `PaymentService`? What happens if one test swaps `AppGlobals.gateway` while another test is running?

**Question B.** Redesign the constructor signature so `PaymentService` receives the exact dependencies it needs.

**Question C.** Why is adding constructor injection alone insufficient to conclude that charging is correct and safe during retries?

### Answer Hints

**A.** The two hidden dependencies are `maxRetries` and `gateway`. If modified while running, calls can receive unexpected configuration or objects; tests become order-dependent or suffer concurrency failures.

**B.** You can use:

~~~java
class PaymentService {
    private final PaymentGateway gateway;
    private final int maxRetries;

    PaymentService(PaymentGateway gateway, int maxRetries) {
        this.gateway = java.util.Objects.requireNonNull(gateway);
        if (maxRetries < 1) {
            throw new IllegalArgumentException("maxRetries must be positive");
        }
        this.maxRetries = maxRetries;
    }

    // The charge method will use these two fields of the object.
}
~~~

**C.** A charge call may succeed on the partner side while the response is lost. Retrying without an idempotency mechanism can charge twice. You must specify retryable error types, timeouts, backoff intervals, attempt limits, unique request identifiers, and transaction reconciliation. Dependency injection gives control over `gateway` and `maxRetries`, yet does not solve business rules or cross-system consistency on its own.

## Key Takeaways

**Explicit dependencies let readers see what a component needs and who supplies the conditions for it to run.** Replacing global state access with parameters, constructors, and clear contracts typically makes code easier to understand, tests repeatable, and infrastructure changes narrower in impact.

Prioritize **clarifying sources of data, time, configuration, permissions, and resource lifetimes**, while keeping the design just simple enough. Eliminating global state is a means to raise structure and dependency quality; final results still require confirmation through **correct behavior, suitable tests, and safe concurrency management**.
