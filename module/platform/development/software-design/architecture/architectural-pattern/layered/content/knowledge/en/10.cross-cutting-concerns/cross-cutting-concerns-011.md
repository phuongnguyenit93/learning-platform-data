# Cross-Cutting Concerns

## Avoiding Hiding Business Rules Inside Cross-Cutting Automation

In the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module — **Learning to organize software using layered architecture** — certain technical behaviors appear in many places: transactions, security, logging, timing, error handling, and input validation. Cross-cutting mechanisms such as Spring AOP, interceptors, filters, annotations, or callbacks apply those behaviors consistently without repeating code in every method.

However, automated mechanisms can also make a business decision disappear from the visible processing flow. For example, an aspect silently blocks order cancellation past a deadline, an entity listener changes order status when updating the database, or an annotation rejects an operation based on commercial rules not visible in the application service or domain model. When that happens, important behavior becomes hard to locate, hard to explain, and hard to test in proper context.

This lesson helps distinguish **cross-cutting execution mechanisms** from **business decision rules**, spot signs of hidden logic, and place each responsibility where it belongs. Examples use Java/Spring with an order cancellation workflow.

## 1. Cross-Cutting Mechanisms and Business Rules Are Two Different Things

A **cross-cutting concern** is a responsibility applied across many components or use cases, typically driven by a shared technical requirement. Examples:

- Opening, committing, or rolling back a transaction.
- Authenticating identity and checking boundary access permissions.
- Logging, tracing, and measuring execution time.
- Translating technical errors into appropriate responses.
- Applying retries, rate limits, or verifying request signatures.

A **business rule** describes conditions, constraints, or decisions governing the outcome of business activity. Examples:

- An order may only be cancelled before handover to the carrier.
- Customers may only cancel their own orders.
- Refund requests must fall within the window specified by sales policy.
- Total order value must not exceed remaining credit limit.
- Bookings cannot be confirmed if remaining capacity is insufficient.

A useful distinction is asking: **is this mechanism helping execute an action, or is it deciding whether the action is permitted and what the business outcome is?**

| Area | Typical Cross-Cutting Mechanism | Typical Business Rule |
| --- | --- | --- |
| Transaction | Begin, commit, roll back along use-case boundary | Which conditions must hold before changing state |
| Security | Verify token, check coarse endpoint permission | May this person cancel this specific order in its current state |
| Logging/audit | Record caller, timestamp, correlation ID, and technical outcome | Which meaningful business event must be stored in order history |
| Retry | Retry transient failures per technical policy | Whether a business operation may repeat or requires fresh confirmation |
| Validation | Check well-formed request and size limits | Whether an order qualifies for approval under policy |

The boundary is not always absolute. Some security or compliance policies can be business rules and should be expressed explicitly in application/domain. Some audit actions carry business meaning, while diagnostic logs serve operations only. Classify by meaning and who owns changes, not merely by library name.

## 2. Common Automated Mechanisms

In Java/Spring, the following mechanisms can run without appearing directly in a method body:

| Mechanism | How It Works | Suitable Examples |
| --- | --- | --- |
| AOP / method interceptor | Wraps method calls based on pointcuts or annotations | Timing, logging, applying transactions |
| Servlet filter / HandlerInterceptor | Runs before or after HTTP handling | Request ID checks, authentication, CORS |
| Method security | Checks permissions before invoking a method | Blocking callers lacking an authority from invoking a feature group |
| ORM lifecycle callback / entity listener | Runs when an entity is persisted, updated, or loaded | Setting technical timestamps, syncing audit fields |
| Event listener | Reacts when an event is published | Sending notifications after an order is successfully cancelled |
| Bean validation | Checks declarative constraints on data | Request name not blank, quantity in valid format |

These mechanisms are valuable when behavior is generic, applied consistently, and does not obscure business decisions from readers. Problems begin when annotations, pointcuts, or callbacks become the sole home for important policies.

## 3. Signs That Business Rules Are Being Hidden

Re-evaluate the design if you encounter one or more of these signs:

- A custom annotation such as `@CancelAllowedUntil(...)` decides the cancellation window while no domain policy or use case expresses that condition.
- An aspect inspects method names, packages, or arguments to infer business type and silently blocks or mutates data.
- An entity listener flips statuses like `PAID`, `CANCELLED`, or `SHIPPED` when the ORM saves an entity.
- Calling `orderService.cancel(id)` yields outcomes dependent on pointcut configuration, aspect ordering, or listeners that readers cannot easily find.
- Rules can only be tested indirectly by booting the entire Spring context; business conditions cannot be tested independently.
- Changing a commercial policy forces the team to edit annotations, AOP expressions, or framework config without seeing where domain state is decided.
- The same rule appears across multiple aspects, listeners, or interceptors, causing inconsistent behavior across flows.

Having annotations does not automatically mean poor design. `@Transactional` on an application service makes transaction boundaries easy to recognize; `@PreAuthorize` for coarse endpoint permissions clarifies access policy. Examine whether an annotation declares a generic mechanism or hides a contextual business decision.

## 4. Example: Do Not Hide Order Cancellation Policy in AOP

Suppose the business specifies: a customer may cancel their own order only when the order is in `PLACED` status and no more than 30 minutes have passed since placement. This is a business decision because it depends on owner, state, and order placement time.

A confusing design uses an aspect that checks conditions before any method named `cancel`:

```java
@Aspect
@Component
class CancellationPolicyAspect {

    @Around("execution(* *.cancel(..))")
    Object checkWindow(ProceedingJoinPoint joinPoint) throws Throwable {
        // Extract orderId from arguments, load order, and check deadline.
        // Reject call if past 30 minutes or order is not in valid state.
        return joinPoint.proceed();
    }
}
```

This snippet illustrates an approach to avoid. The pointcut can accidentally match unrelated `cancel` methods; readers cannot tell where policy lives; the aspect must fetch business data itself and may trigger extra transactions or hidden queries. If a call path bypasses the Spring proxy, the behavior may silently fail to run.

Move the condition into the domain model so state transition decisions are expressed right where the order is owned:

```java
public class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final Instant placedAt;
    private OrderStatus status;

    public void cancelBy(CustomerId actor, Instant now) {
        if (!customerId.equals(actor)) {
            throw new OrderAccessDeniedException(id);
        }
        if (status != OrderStatus.PLACED) {
            throw new OrderCannotBeCancelledException(id, status);
        }
        if (now.isAfter(placedAt.plus(Duration.ofMinutes(30)))) {
            throw new CancellationWindowExpiredException(id);
        }
        status = OrderStatus.CANCELLED;
    }
}
```

The application service coordinates loading the order, invoking the domain decision, and saving the outcome:

```java
@Service
class CancelOrderService {
    private final OrderRepository orders;
    private final Clock clock;

    CancelOrderService(OrderRepository orders, Clock clock) {
        this.orders = orders;
        this.clock = clock;
    }

    @Transactional
    public void handle(CancelOrderCommand command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(OrderNotFoundException::new);

        order.cancelBy(command.customerId(), clock.instant());
        orders.save(order);
    }
}
```

In this example, `Order` owns conditions regarding owner, status, and deadline; the application service orchestrates the use case; `@Transactional` declares the transaction boundary. A clock is injected so time can be controlled in tests. The illustrative code omits constructors, getters, and repository details; in a real project, error types and deadline policies should align with domain language.

If the 30-minute window can vary by customer tier or campaign, do not hard-code it inside an aspect. Place the policy in a clearly named domain policy/service invoked explicitly by the application service with the required data. What matters is that the use-case flow visibly shows that decision taking place.

## 5. Placing Cross-Cutting Mechanisms in Their Proper Roles

### Transaction: automatic wrapper around a use case

`@Transactional` is a good example of cross-cutting declaration. It tells Spring how to open and close a transaction around a method. It should not itself decide whether an order can be cancelled.

```java
@Transactional
public void cancel(CancelOrderCommand command) {
    // Load order, call order.cancelBy(...), save changes.
}
```

Transaction boundaries normally belong on the application service because the service knows which steps of a use case must commit or roll back together. State rules still live in the domain model or an explicitly called policy.

### Security: distinguishing coarse permissions from contextual permissions

Method security can gate a group of capabilities by authority:

```java
@PreAuthorize("hasAuthority('ORDER_CANCEL')")
public void cancel(CancelOrderCommand command) {
    // Check functional authority at method boundary.
    // Then domain still checks whether the order can be cancelled in context.
}
```

`ORDER_CANCEL` can be a general functional authority. Yet "this person may only cancel their own order while unshipped" depends on the order's data and state; it should be checked in the use case/domain. An annotation does not replace resource-level permission checks when it lacks full context or obscures policy.

### Logging and audit: recording differs from deciding

Aspects that log methods, duration, correlation IDs, and technical failures are appropriate as long as they avoid leaking sensitive data. However, business history such as "order was cancelled by customer" should be represented by an explicit event or domain record carrying clear content and actor. A single `cancel() called` log line does not replace queryable, auditable business records.

### ORM callbacks: keep callbacks simple and technical

Entity listeners can populate `createdAt`, `updatedAt`, or technical fields prior to persist/update. Do not let `@PreUpdate` check refund deadlines, mutate order status, or call a payment service. ORM callbacks can run during saves not obvious in use-case flows; they are also not the right place to coordinate multiple systems.

### Event listeners: reacting after decisions, not replacing decisions

After `Order.cancelBy` succeeds, the application can publish `OrderCancelled` to send an email or update a read model. Listeners react to an event that has already occurred; they should not be where the system decides whether an order qualifies for cancellation. If guaranteed event publication alongside data changes is needed, consider transactional outbox rather than emitting irreversible messages prior to commit.

## 6. Which Rule Should Go Where?

| Decision / Behavior Type | Typically Appropriate Location | Example |
| --- | --- | --- |
| Invariants of a domain object | Entity / value object / domain service | Order transitions from `PLACED` to `CANCELLED` only when eligible |
| Orchestrating a use case | Application service | Load order, check contextual permission, call domain, save, and publish event |
| Transaction boundary | Application service with `@Transactional` | Commit or roll back all data operations of the use case |
| Authentication and coarse functional permissions | Security filter / method security | Request has verified identity and `ORDER_CANCEL` authority |
| Logging, tracing, metrics | Filter, interceptor, or aspect | Record duration and correlation ID |
| HTTP and persistence mapping | Controller/mapper and repository adapter | Request DTO to command; domain to persistence entity |
| Reacting to occurred events | Event handler/listener | Send notification after order cancellation |

Sometimes a rule does not belong to a single entity, such as pricing policies spanning multiple aggregates. It can live in a clearly named domain service or policy object. The application service invokes that policy explicitly. Avoid turning it into an aspect simply to reuse it across multiple callers; reusing a policy does not require hiding the call site.

## 7. Making Automated Behavior Visible and Testable

When using cross-cutting mechanisms, readers need to see where they apply, in what order, and what side effects they carry. Helpful practices:

- Use standard framework annotations for behaviors with clear technical semantics, such as `@Transactional`, `@Cacheable`, or `@PreAuthorize` for functional authorities.
- Target aspects via annotations with names accurately describing the mechanism, rather than broad method-name pointcuts such as `*Service.*(..)` or `execution(* *.save(..))`.
- Keep aspects thin: identify the join point, invoke the technical mechanism, and record the outcome; do not load aggregates to apply business policies.
- Document execution order when multiple interceptors/aspects interact, especially transactions, security, retries, and logging.
- Avoid letting listeners silently mutate domain state; if a listener changes business data, evaluate whether that is a separate use case needing an explicit entry point.
- Do not couple automated mechanisms to package names or fragile naming conventions when explicit interfaces or annotations are possible.

Testing should reflect both kinds of responsibility:

1. **Testing business rules:** test `Order.cancelBy` with matching owner, wrong owner, within deadline, past deadline, and disallowed statuses. Use a fixed `Instant` so tests do not rely on the real clock.
2. **Testing use-case orchestration:** verify the application service loads the right order, calls domain, saves on success, and does not save when rules throw errors.
3. **Testing cross-cutting mechanisms:** verify `@Transactional` triggers rollback on failure, method security rejects callers lacking authority, and logging aspects do not alter business outcomes.
4. **Integration testing:** boot the Spring context when needed to confirm proxies, listeners, transactions, and interceptor ordering work together in a real environment.

If a rule can only be verified by running the entire application, consider extracting the decision into an object or policy that can be tested independently. If an aspect performs purely technical duties, integration testing the mechanism is appropriate.

## 8. Checklist When Reviewing an Annotation, Aspect, or Listener

Before adding an automated mechanism, ask:

1. Is it enforcing a technical policy or deciding a business outcome?
2. If the policy changes, where will the development team look to edit it?
3. Can a reader of the use case spot the conditions that change state?
4. Does the mechanism need to load business data, call repositories, or coordinate other services?
5. Will the behavior run across all necessary call paths, including internal calls, background jobs, and tests?
6. Can the rule be tested independently of Spring proxies or ORM lifecycles?
7. Are there execution orders, transactions, or hidden side effects that need to be made explicit?

A good cross-cutting mechanism keeps technical behavior consistent and reduces repetition. A good business rule has a clear name, context, and easy-to-find call site. Keeping these two parts distinct makes layered architecture easier to read, policies easier to evolve, and tests focused on the exact decisions being protected.

## Self-Check

1. Why should the condition "an order may only be cancelled within 30 minutes and by its owner" be expressed in the domain/use case rather than a generic aspect?
2. What can `@Transactional` automate and what should it not decide?
3. Does `@PreAuthorize` checking a functional authority replace the rule "only the order owner may cancel an unshipped order"? Why or why not?
4. An entity listener fits setting `updatedAt`, yet what risks arise if it mutates order status on its own?
5. What is the difference between a technical log of `cancel()` and a business event `OrderCancelled`?
6. How can you test the cancellation deadline policy without depending on real time or Spring AOP?
