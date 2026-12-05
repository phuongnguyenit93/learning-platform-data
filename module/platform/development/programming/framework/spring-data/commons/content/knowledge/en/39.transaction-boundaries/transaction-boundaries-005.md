# Proxies, Self-Invocation, and Interceptor Scope

## 1. Annotations Do Not Automatically Wrap Every Method Call

In the **Transaction Boundaries** chapter of **SPRING_DATA_COMMONS**, you must distinguish the repository abstraction, Spring's transaction mechanism, and each store's transaction capabilities. Repositories provide data access; **@Transactional** provides metadata for the transaction infrastructure to process. Having an annotation in source code does not prove an actual call was handled by an interceptor.

This lesson examines **transactions via Spring AOP proxies**. In that model, the call must go through an appropriate proxy and the method must fall within a scope that can be intercepted.

~~~text
Caller → Service proxy → TransactionInterceptor → Target service
                                                       ↓
                                                Repository proxy
                                                       ↓
                                                  Concrete store
~~~

A service calling another method on itself via **this** will not go back through its own proxy. This explains many cases where propagation or rollback is declared yet does not behave as expected.

After this lesson, you should be able to distinguish:

- Calls through a proxy versus direct calls on the target.
- An existing outer transaction versus metadata on a self-invoked method.
- Use-case boundaries at the service versus per-operation repository boundaries.
- Limits arising from proxy type, method visibility/modifiers, threads, and stores.

## 2. Proxy, Target, and Interceptor

### Target Executes Business Logic

The target is the object containing the method bodies, such as checkout, validateOrder, and recordAttempt. These methods still execute as ordinary Java code.

### Proxy Receives Calls from Outside

When AOP infrastructure is properly configured, Spring can provide a proxy in place of the dependency used by other components. The proxy applies the corresponding advice before forwarding the call to the target.

If the application instantiates a service manually with **new**, that object does not automatically become a bean with transaction advice applied.

### Interceptor Manages the Transaction Scope

For a synchronous call, TransactionInterceptor's operation can be pictured as follows:

~~~text
1. Determine the method and effective transaction metadata.
2. Select the transaction manager.
3. Start, join, suspend, or reject a transaction according to propagation.
4. Invoke the target method.
5. Handle the result or exception according to transaction rules.
6. Complete the transaction scope and return the result to the caller.
~~~

Step 3 does not always open a new physical transaction. REQUIRED can join an existing transaction; SUPPORTS can run without creating a transaction when no suitable transaction exists.

A repository proxy may contain multiple interceptors serving queries and other features. Seeing that a repository is a proxy does not prove every store has the same default transaction policy.

## 3. Two Call Paths to Distinguish

### Calling Through the Proxy

~~~mermaid
sequenceDiagram
    participant C as Caller
    participant P as Service proxy
    participant I as TransactionInterceptor
    participant T as Target service
    C->>P: checkout(...)
    P->>I: handle call
    I->>I: determine transaction
    I->>T: checkout(...)
    T-->>I: result or exception
    I->>I: complete transaction scope
    I-->>C: return result or throw error
~~~

Here, the interceptor has the opportunity to apply checkout's metadata before the method body runs.

### Self-Invocation Within the Target

~~~text
Caller
  → CheckoutService proxy
    → Interceptor for checkout
      → Target CheckoutService
        → this.recordAttempt(...)
~~~

The recordAttempt call happens inside the target without passing through CheckoutService's proxy. Metadata on recordAttempt does not trigger another round of transaction handling.

**Bypassing the self-invoked method's interceptor does not mean the outer transaction disappears.** If checkout is running inside a transaction, operations inside can still use the resource bound to that transaction.

## 4. Example: REQUIRES_NEW Is Not Triggered Due to Self-Invocation

Suppose the application has two repositories:

~~~java
import org.springframework.data.repository.CrudRepository;

interface OrderRepository extends CrudRepository<PurchaseOrder, Long> {
}

interface AuditRepository extends CrudRepository<AuditEntry, Long> {
}
~~~

PurchaseOrder and AuditEntry are domain types mapped for a specific store. The examples in this lesson focus on call paths rather than presenting complete entities, schemas, and application configuration.

Illustrative assumptions: transaction management is enabled; the service is a Spring bean; repositories are properly configured; operations use resources managed by an appropriate transaction manager.

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CheckoutService {

    private final OrderRepository orders;
    private final AuditRepository audits;

    public CheckoutService(
            OrderRepository orders,
            AuditRepository audits) {
        this.orders = orders;
        this.audits = audits;
    }

    @Transactional
    public void checkout(PurchaseOrder order, AuditEntry attempt) {
        orders.save(order);
        recordAttempt(attempt);
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordAttempt(AuditEntry attempt) {
        audits.save(attempt);
    }
}
~~~

A common expectation is that the order has one transaction and the audit has an independent transaction. However, recordAttempt is self-invoked, so its REQUIRES_NEW metadata is not applied on this call path.

If the caller invokes checkout through the proxy:

1. Checkout's interceptor sets up the outer transaction scope.
2. orders.save goes through the corresponding repository.
3. recordAttempt runs as an internal Java call, equivalent to this.recordAttempt.
4. There is no inner interceptor invocation to suspend the outer transaction and open a new one.
5. If audits participates in the same transaction resource, the audit write can land inside checkout's transaction.

You should not describe the outcome as "self-invocation destroys all transactions." What is skipped is **the transaction boundary declared for the inner method**.

### What If checkout Has No Transaction?

Removing the annotation from checkout still does not activate the metadata on recordAttempt. However, the audits.save call can still go through its own repository proxy.

Depending on the module and configuration, each repository operation may have its own transaction or have no transaction as you expected. Either way, you cannot conclude that the entire use case was enclosed in a single transaction simply because all repository methods succeeded.

## 5. Which Metadata Is Skipped on Internal Calls?

| Declaration on self-invoked method | Expectation | What does not happen automatically via this |
| --- | --- | --- |
| REQUIRES_NEW | Open an independent transaction | Does not suspend the outer transaction to create a new boundary |
| NOT_SUPPORTED | Run outside a transaction | Does not suspend an active transaction |
| MANDATORY | Require an existing transaction | Does not perform this propagation check |
| NEVER | Forbid an existing transaction | Does not perform this propagation check |
| readOnly | Apply read configuration | Does not establish a new read-only scope from the inner annotation |
| timeout or isolation | Apply attributes of an appropriate boundary | Not applied merely via an internal call |
| rollbackFor | Apply a custom rollback policy | No inner interceptor handles exceptions per that metadata |

Even when passing through a proxy, not every attribute can alter an already-existing transaction. Propagation, the transaction manager, configuration validation rules, and the store determine which attributes actually take effect.

Read-only is also not a universal promise that every store blocks all write commands. Interpretation and enforcement depend on the data infrastructure.

### Exceptions Can Still Cause the Outer Transaction to Roll Back

If recordAttempt is self-invoked and throws IllegalStateException out of checkout, checkout's interceptor still receives that exception and applies **checkout**'s rollback policy.

This is not evidence that the annotation on recordAttempt worked. The interceptor at the outer boundary is handling the exception escaping the outer method.

If checkout catches the exception and returns normally, the outer interceptor no longer observes that exception in the same way. However, the resource or another proxied call may have already marked the transaction rollback-only. Catching an exception does not guarantee the transaction can still commit.

## 6. Proxy Type and Method Modifiers Determine Interception Scope

Spring can use interface-based proxies or class-based proxies. You should not infer the actual proxy type solely from the service name or the presence of annotations on the class.

| Case | Limitation to understand |
| --- | --- |
| Interface-based proxy | The entry point must belong to an interface exposed by the proxy |
| Class-based proxy | The subclass mechanism must be able to override the method to apply advice |
| Private method | Not an entry point intercepted by standard AOP proxies |
| Static method | Transaction advice is not applied as an instance call through a proxy |
| Final method | A class-based proxy cannot override to intercept that method |
| Final class | Cannot be proxied by subclassing; interface proxies are a separate case |
| Protected or package-private | Level of support depends on proxy type and version/configuration; check the environment |

A straightforward choice is placing transaction boundaries on **public** business methods of a concrete Spring bean and calling through an injected dependency. If using interface proxies, that method must be part of the exposed interface.

Changing a helper from private to public does not fix self-invocation if the call still remains within the same target.

### Where to Place Annotations

Placing transaction configuration explicitly on the implementation makes reading code and identifying boundaries easier. Do not assume every proxy mode or weaving mechanism handles interface annotations identically.

Class-level annotations can supply defaults; method-level annotations can declare more specific settings for methods within the supported scope. Neither makes a `this` call loop back through the proxy.

## 7. Fixing by Extracting the Boundary to Another Bean

If the audit truly needs an independent transaction, you can extract that responsibility into AuditService.

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AuditService {

    private final AuditRepository audits;

    public AuditService(AuditRepository audits) {
        this.audits = audits;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordAttempt(AuditEntry attempt) {
        audits.save(attempt);
    }
}
~~~

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CheckoutService {

    private final OrderRepository orders;
    private final AuditService auditService;

    public CheckoutService(
            OrderRepository orders,
            AuditService auditService) {
        this.orders = orders;
        this.auditService = auditService;
    }

    @Transactional
    public void checkout(PurchaseOrder order, AuditEntry attempt) {
        orders.save(order);
        auditService.recordAttempt(attempt);
    }
}
~~~

When auditService is an injected bean with an appropriate proxy, the call goes through AuditService's proxy and the interceptor has the chance to apply REQUIRES_NEW.

~~~text
CheckoutService proxy
  → Outer transaction
    → Target CheckoutService
      → AuditService proxy
        → Interceptor for recordAttempt
          → Independent audit transaction if supported
~~~

### An Independent Transaction Changes Business Semantics

REQUIRES_NEW is not just a trick to make an annotation "take effect." It changes commit relationships:

- The audit can commit and then the order can roll back.
- An exception propagating out from the audit can still cause the order transaction to roll back per the outer policy.
- The audit might not be able to read the uncommitted order.
- A foreign key from the audit to an uncommitted order can cause an error or lock wait depending on store behavior.
- The outer transaction may continue holding resources while the inner transaction needs another resource, increasing connection demand and contention/deadlock risk.

In the example, attempt should represent an attempt with an independent identifier, not rely by default on an uncommitted order record.

If the audit must confirm a **committed** order, design an appropriate after-commit or outbox mechanism. An audit written in an independent transaction does not by itself prove the order transaction succeeded.

If the requirement is for both order and audit to roll back together, one outer transaction and an internal helper may be the exact right design. Do not choose REQUIRES_NEW merely to avoid self-invocation.

## 8. When Self-Invocation Is a Reasonable Structure

Self-invocation only causes issues when you expect separate metadata on the inner method to be applied by an interceptor.

~~~java
@Service
public class CheckoutService {

    private final OrderRepository orders;

    public CheckoutService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void checkout(PurchaseOrder order) {
        validate(order);
        persist(order);
    }

    private void validate(PurchaseOrder order) {
        // Pure Java business validation.
    }

    private void persist(PurchaseOrder order) {
        orders.save(order);
    }
}
~~~

Validate and persist here are simply implementation steps of the use case, requiring no separate interceptor. Repository operations can join the outer transaction according to store and resource configuration.

The boundary is expressed clearly: one public business call corresponds to the desired consistency scope. There is no need to put annotations on every helper.

## 9. Programmatic Transaction Management

When a boundary is needed right inside an algorithm, you can use TransactionTemplate instead of relying on method interception.

The imperative example below requires an appropriate PlatformTransactionManager. If multiple managers exist, select the right one via configuration or qualifier.

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class AuditWriter {

    private final AuditRepository audits;
    private final TransactionTemplate auditTransaction;

    public AuditWriter(
            AuditRepository audits,
            PlatformTransactionManager transactionManager) {
        this.audits = audits;
        this.auditTransaction = new TransactionTemplate(transactionManager);
        this.auditTransaction.setPropagationBehavior(
                TransactionDefinition.PROPAGATION_REQUIRES_NEW);
    }

    public void recordAttempt(AuditEntry attempt) {
        auditTransaction.executeWithoutResult(status -> {
            audits.save(attempt);
        });
    }
}
~~~

The boundary is established when the template executes the callback, regardless of whether recordAttempt is intercepted by transaction advice. An internal helper can also use a template if that fits the program structure.

The template is still subject to the limits of the manager and store. It does not automatically create a distributed transaction or make two different resources atomic.

| Approach | Appropriate use case | What to control |
| --- | --- | --- |
| One transaction on outer service method | A use case needing shared commit/rollback | Resources and repositories must join appropriately |
| Extracting a separate bean | Distinct responsibility needing its own interceptor | Propagation must accurately reflect business rules |
| TransactionTemplate | Need to mark an explicit code block as transactional | Code depends more directly on the transaction API |
| AspectJ weaving | System intentionally uses weaving | Requires weaving infrastructure and corresponding verification |

AspectJ weaving can apply advice along call paths different from AOP proxies, including self-invocation when properly configured. Placing an ordinary annotation does not mean the application uses weaving.

Self-injecting the bean itself or accessing the current proxy can appear in some designs, but increases coupling to AOP internals. Before using them, consider whether the boundary can be expressed more clearly via a separate service or a template.

## 10. Repository Proxies Do Not Replace Use-Case Boundaries

In Spring Data Commons, keep the roles clear:

~~~text
Service:     orchestrates the use case and the desired consistency scope.
Repository:  accesses aggregates or data via the module's abstraction.
Store:       determines actual transaction capabilities and data rules.
~~~

Consider a use case:

~~~text
1. Read customer.
2. Create order.
3. Update related state.
~~~

If each repository operation has its own transaction, step 2 may already commit before step 3 fails. Nothing guarantees the whole sequence is an atomic unit without an appropriate outer transaction.

Putting a transaction on the service expresses the boundary, but you must also check:

- Does the repository module participate in the chosen transaction type?
- Does the repository use the exact datasource, session, or resource managed by the manager?
- Are there multiple stores or multiple managers along the same call path?
- Do isolation and locking mechanisms meet concurrency requirements?

Even a transaction enclosing all three steps does not automatically eliminate all race conditions or enforce every business rule.

The default behavior of a JPA repository is not a universal contract for every document, graph, or reactive repository just because they share the Spring Data abstraction.

## 11. Timing Scope: The Method Body Finishes Before Commit

With a proxy-opened transaction for an outer method, the method body may return normally while the caller still receives an exception when the interceptor performs commit.

~~~text
checkout starts
  → calls repository.save
  → reaches end of checkout body
  → interceptor completes transaction
  → commit may raise an error
  → caller receives result or exception
~~~

A try/catch around save inside the service may fail to catch an error that only surfaces at commit time after the target method returns.

Logging "success" at the end of the method body is not enough to prove data committed. You must observe the outcome of the proxied call and actual transaction behavior.

### Two Logical Scopes Joining the Same Transaction

Consider a call path through **two beans and two proxies**:

~~~text
OuterService.outer [REQUIRED]
  → InnerService.inner [REQUIRED]
      → throws RuntimeException
  → outer catches exception and continues
~~~

In standard shared-transaction participation, inner's interceptor can mark the shared transaction rollback-only. When outer reaches commit, the caller can receive UnexpectedRollbackException per the manager's mechanism because the transaction cannot commit normally.

This differs from outer calling a helper in the same class: with self-invocation, there is no inner interceptor to apply the helper's metadata. Still, the resource can transition into an error state, so never infer that catching an exception always rescues the transaction.

Under Spring's typical default rollback policy, RuntimeException and Error trigger rollback; checked exceptions need explicit rules if rollback is desired. Annotations, global configuration, and managers can alter the effective policy.

## 12. Threads, Async, and Reactive Change Context Scope

### Imperative Transactions Are Typically Thread-Bound

In the standard imperative model, the transaction context is bound to the thread. Handing work off to an executor does not automatically propagate the current transaction.

~~~java
@Transactional
public void checkout(PurchaseOrder order) {
    orders.save(order);

    executor.execute(() -> {
        // Does not automatically inherit checkout's transaction.
        processLater(order);
    });
}
~~~

A lambda calling a helper in the same target also does not pass through a proxy. If background work needs a transaction, it needs a managed entry point or an appropriate programmatic transaction API.

Beyond transaction boundaries, verify whether the data has already committed. Background work may start before the caller's transaction completes.

If using @Async, also verify whether the call passes through an async proxy and how advice is ordered/configured. Two annotations placed next to each other are not enough to prove the actual call path.

### Reactive Transactions Use the Pipeline Context

Reactive transactions use the reactive context and corresponding manager rather than thread-locals in the imperative style. A method returning a publisher must be evaluated alongside subscription timing and where the pipeline actually executes.

Self-invocation still affects whether metadata passes through a proxy. However, passing through a proxy is only part of it: the work must also belong to the pipeline and the appropriate reactive transaction scope.

Do not create detached subscriptions inside a service and assume all operations share the same transaction. Imperative TransactionTemplate is also not an equivalent substitute for reactive transaction management.

## 13. Entry Points Easily Misunderstood

| Situation | Common mistaken assumption | How to handle |
| --- | --- | --- |
| Instantiating service with new and calling it | Object does not automatically get a transaction proxy | Call a managed bean or explicitly use a transaction API |
| Annotation on private helper | AOP proxy does not intercept that helper | Place boundary on public method or use a template |
| Changing helper to public | Self-invocation still bypasses the proxy | Change call path if a separate interceptor is needed |
| Changing inner() to this.inner() | Both are internal calls | Do not treat a syntax change as a boundary change |
| Calling transactional helper from @PostConstruct in same bean | Initialization callbacks are not normal entry points through a complete proxy | Use a post-init task calling an appropriate transactional bean |
| Annotation present but transaction infrastructure missing | Metadata does not auto-configure a manager | Check activation mechanism and selected manager |
| Proxy exists but effective metadata is absent | Proxy may serve another feature | Inspect advisors and the actual invoked method |
| Using store A's manager to write store B | Not the same transaction resource just by being in the same service | Reconcile the manager with each repository's resource |

@EnableTransactionManagement can enable annotation-driven infrastructure in explicitly configured applications; some environments have auto-configuration mechanisms. In both cases, an appropriate manager and store transaction participation capability are still required.

## 14. Verifying Boundaries by Call Path and Data

When evaluating a specific case:

1. Determine whether the caller receives a Spring bean or constructs the object manually.
2. Trace the call path, marking service proxies, repository proxies, and self-invocation.
3. Check whether the method belongs to the interface and scope interceptable by the proxy.
4. Determine effective metadata, propagation, and manager.
5. Reconcile the manager with the resources used by the repositories.
6. Observe begin, join, suspend, rollback, and commit using appropriate infrastructure logs.
7. Inspect data after the call has completely finished, rather than only inside the method body.

Meaningful verification scenarios:

| Scenario | What must be proven |
| --- | --- |
| Calling from another bean through proxy | Interceptor engages at the right entry point |
| Self-invoking a method marked REQUIRES_NEW | No independent transaction arises from internal metadata alone |
| Moving the call to another bean | Propagation applies accurately per manager and requirements |
| Throwing an error after a save | Data rolls back or remains according to the boundary |
| Commit-time failure | Caller receives failure even though the method body completed |
| Offloading work to an executor | Do not confuse caller's transaction with background task's transaction |

When writing integration tests, avoid letting the test's own transaction inadvertently supply a context that production lacks. Tests calling the target directly or wrapping the entire case in a transaction can hide proxy or service-boundary bugs.

Verification must reflect both the call path and the data-confirmation timing of the real scenario. Do not use a single "transaction active" check as sole proof that independent propagation worked.

## 15. Applied Exercise

Given a use case that creates an order, records an audit of the attempt, and updates related data:

1. Trace the current call path, distinguishing proxy and target.
2. Identify which metadata is processed by an interceptor and which sits on self-invocation.
3. Decide whether the audit must commit with the order or is allowed to persist after the order rolls back.
4. Choose one outer transaction, separate service, or template according to that requirement.
5. Explain outcomes when the audit fails, the order fails, and commit fails.
6. Identify the manager, repository, and resource for each step.
7. If there is asynchronous work, define its separate transaction and data-readiness condition.

A sound design must explain both the call path and commit/rollback outcomes. Annotations express configuration intent; actual enforcement requires an interceptor handling the right call and a store supporting the chosen transaction scope.
