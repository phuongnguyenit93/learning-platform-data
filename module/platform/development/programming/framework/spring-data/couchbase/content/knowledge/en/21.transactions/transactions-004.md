# `@Transactional` at the Service Boundary and the Spring Proxy Mechanism

In the **Transactions** chapter of **SPRING_DATA_COUCHBASE**, adding `@Transactional` to a method looks simple. However, the annotation is only meaningful when **Spring actually intercepts the call**, **selects the right transaction manager**, and **the Couchbase operations needing protection all participate in the same transaction context**. If any of these three conditions fails, the application can still commit the first document successfully yet fail when writing the second document.

This lesson focuses on the **service boundary** and the **Spring AOP proxy mechanism**: where to place transactions, why internal method calls can bypass the interceptor, how exceptions determine the outcome, and how to verify transactions with real data. This knowledge connects to Spring Data Couchbase repositories, `CouchbaseTemplate`, document mapping, CAS/`@Version`, bucket/scope/collection, SQL++ queries, TTL, and differences when using the reactive API.

**Core message:** a method annotated with `@Transactional` **is not sufficient proof** that data is protected by a multi-document transaction.

## 1. Learning Objectives

After this lesson, you will be able to:

- Choose a **public application-service method** as the boundary for a business operation requiring atomicity across multiple documents.
- Explain the chain **caller → Spring proxy → transaction interceptor → transaction manager → target method**.
- Identify when `@Transactional` **is not applied** due to self-invocation, non-Spring-managed objects, non-proxyable methods, or calls crossing to another thread/context.
- Distinguish `@EnableTransactionManagement` from configuring the **Couchbase transaction manager** and transaction support across Couchbase Server/SDK/Spring Data.
- Use `@Transactional(transactionManager = "couchbaseTransactionManager")` when selecting the right manager in an application with multiple datastores.
- Explain exception/rollback behavior, limitations of `rollbackFor`/`noRollbackFor` depending on the Couchbase implementation, and why not to swallow errors.
- Recognize differences between imperative transactions, reactive `Mono`/`Flux`, and SDK callback transactions.
- Design an integration test that **deliberately injects a failure after the first mutation** to confirm the transaction truly aborts instead of completing partially.
- Distinguish proxy/transaction failures from CAS conflicts, wrong keyspaces, missing indexes, scan consistency issues, and ambiguous commits.

## 2. Starting from Business Logic: Transferring Points Between Two Accounts

Suppose two accounts reside in bucket `appdata`, scope `loyalty`, collection `accounts`:

```text
account::tenant-a::A101  rewardPoints = 150
account::tenant-a::A102  rewardPoints =  50
```

The application needs to transfer 40 points from A101 to A102. Business conditions:

- Both accounts belong to an **authorized tenant** and have status `OPEN`.
- Transfer amount is greater than 0, source has sufficient points, and source is not transferring to itself.
- When the transfer **is confirmed successful**, source has 110 points and target has 90 points.
- Total points across both accounts **remain 200**.

Invariant:

\[
P_{\text{source}} \ge 0,\qquad
P_{\text{source}}+P_{\text{target}}=200
\]

If only the source is updated and updating the target fails, the system sees 110 + 50 = 160: a state violating the invariant if the operation is published as completed.

Code **without a transaction**:

```java
Account from = accounts.findById(fromKey).orElseThrow();
Account to = accounts.findById(toKey).orElseThrow();

from.setRewardPoints(from.getRewardPoints() - 40);
accounts.save(from); // May commit independently.

to.setRewardPoints(to.getRewardPoints() + 40);
accounts.save(to);   // May fail.
```

Even if both entities have `@Version` for CAS checks, a successful `save(from)` **does not automatically roll back** when `save(to)` fails. `saveAll(List.of(from, to))` does not implicitly create a multi-document transaction either.

This is the use case for discussing `@Transactional`, **provided we ensure the annotation actually executes**.

## 3. What Is a Service Boundary?

A Spring application typically has layers:

```mermaid
flowchart TD
    A["HTTP Controller / Message Consumer"] --> B["Application Service: transferPoints"]
    B --> C["AccountRepository"]
    B --> D["TransferRepository / Template"]
    C --> E["Couchbase"]
    D --> E
```

A **service boundary** is a method representing **a complete execution of one use case**, such as `transferPoints(command)` or `reserveStock(orderId)`.

A transaction should typically encompass:

1. Reading the documents needed to check conditions.
2. Checking access permissions and invariants within the appropriate context.
3. Performing the mutations that must commit together.
4. Writing idempotency/audit documents that belong in the commit unit if required by business rules.
5. Completing or aborting before publishing the result.

Do not place transactions around individual repository operations if the business logic requires **both mutations to commit together**. Conversely, do not open a transaction spanning an entire HTTP request—including external service calls, sending emails, and rendering responses—as that lengthens the transaction, increases conflicts, and risks repeating side effects on retry.

| Where `@Transactional` Is Placed | Meaning | Assessment |
| --- | --- | --- |
| **Application service** executing one use case | Boundary aligned with business invariant | **Usually most appropriate** |
| Individual `save` methods | Each call has an independent boundary | Insufficient for a two-account transfer |
| Controller for every request | May wrap auth, network, and serialization | Usually too broad, hard to control |
| Domain entity/POJO created with `new` | No Spring transaction proxy | Ineffective under default proxying |
| Batch worker processing thousands of independent items | One large transaction easily times out | Split by invariant, batching/checkpointing |
| Repository fragment for a special operation | Reasonable if the business step is truly just that operation | Must be clear where the service coordinates steps |

**The best boundary is determined by the invariant**, not line count or a habit of putting annotations on every class.

## 4. How Does the Spring AOP Proxy Execute `@Transactional`?

Under standard **proxy-based transaction management**, Spring wraps the managed bean in a proxy. The caller must invoke **through the proxy** for the transaction interceptor to run.

```mermaid
sequenceDiagram
    participant C as Controller
    participant P as Spring proxy
    participant I as Transaction interceptor
    participant M as Couchbase transaction manager
    participant S as TransferService target
    participant DB as Couchbase

    C->>P: transferPoints(command)
    P->>I: Intercept method
    I->>M: Execute within transaction context
    M->>S: Invoke body of transferPoints
    S->>DB: Read/write supported operations
    DB-->>S: Mutation result
    S-->>M: Return result or throw
    M-->>I: Commit / abort per contract
    I-->>P: Result / exception
    P-->>C: Response
```

Conceptually:

- **Proxy** is the interception point for the call.
- **Interceptor** interprets `@Transactional` and selects the transaction manager.
- **Transaction manager** coordinates the datastore-specific transaction context.
- **Method body** contains business logic and operations needing to join the transaction.
- **Spring Data Couchbase operations** must actually support and join the corresponding context; a proxy does not turn arbitrary calls into transactional ones.

Implementation details and callback retry mechanics of Spring Data Couchbase can change between versions, so do not treat the diagram as a contract about every internal method call.

### 4.1. Transaction Manager Name

In Spring Data Couchbase lines using Spring transaction integration, docs/APIs include the class **`org.springframework.data.couchbase.transaction.CouchbaseCallbackTransactionManager`** and the bean is commonly named **`couchbaseTransactionManager`**.

These are distinct concepts:

| Name | What Is It? |
| --- | --- |
| `CouchbaseCallbackTransactionManager` | Java implementation class in versions providing this API |
| `couchbaseTransactionManager` | Bean name used to resolve the manager in `@Transactional` |
| "CouchbaseTransactionManager" | May appear as a descriptive/generic name in docs; do not assume it is always a valid class import |
| `@EnableTransactionManagement` | Enables Spring's processing of transaction annotations |
| `@Transactional` | Declares a transaction boundary on a method/class |

Verify the **actual class, bean name, and manager type** in your application's version; avoid adding a manual bean that collides with one already provided by Spring Data/Boot.

## 5. Conditions for the Annotation to Take Effect

Annotating a method with `@Transactional` **is not enough**. All of the following must hold simultaneously:

1. **The bean is Spring-managed**, not an object created with `new` outside the container.
2. **Spring transaction management is enabled** via proper configuration, e.g., `@EnableTransactionManagement` or corresponding auto-configuration.
3. **A suitable transaction manager exists** and is properly selected.
4. **The call actually passes through the proxy/interceptor**, without bypassing via internal calls.
5. **The method is interceptable** under the active proxy mode.
6. **Supported Couchbase operations** actually join the manager's transaction context.
7. **Server/SDK/bucket/permissions** support transactional execution.

If any condition is missing, the annotation still sits in source code yet proves zero atomicity.

### 5.1. JDK Dynamic Proxy vs. Class-Based Proxy (CGLIB)

In Spring AOP:

- **JDK dynamic proxy** is typically used when proxying by interface; calls must be exposed through the proxy interface.
- **Class-based proxy** typically uses subclass generation; **`final` classes/`final` methods** cannot be overridden to intercept this way.
- Spring Boot and `proxyTargetClass` configuration may choose class-based proxying; do not assume every application uses the same proxy mode.
- For predictable code across versions, prefer **public methods on non-final Spring service beans**, injected and called by other callers.

Newer Spring Framework versions support broader method visibility in some class-based proxy scenarios, but **never assume private methods or internal calls are intercepted**.

## 6. Enabling Transaction Management in Spring

An explicit configuration example for an application configuring Spring Data Couchbase manually:

```java
package com.example.loyalty.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.repository.config.EnableCouchbaseRepositories;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration(proxyBeanMethods = false)
@EnableTransactionManagement
@EnableCouchbaseRepositories(
        basePackages = "com.example.loyalty.repository")
public class RepositoryTransactionConfiguration {
}
```

This snippet primarily **enables transaction interception** and scopes repository scanning. It **does not automatically provide everything**—cluster, bucket, Couchbase operations, or transaction manager—unless created by other Spring Data/Boot configuration.

In Spring Boot, auto-configuration may already register infrastructure beans; extending `AbstractCouchbaseConfiguration` manually can also create them depending on version. Avoid declaring **two overlapping sets of infrastructure beans** just to enable `@Transactional`.

Example connection properties (test environment):

```yaml
spring:
  couchbase:
    connection-string: couchbase://localhost
    username: loyalty_app
    password: ${COUCHBASE_PASSWORD}
  data:
    couchbase:
      bucket-name: appdata
```

Passwords must come from secrets/environment variables; never commit real credentials. Keyspaces, transaction metadata permissions, and Server/SDK compatibility must still be configured properly.

### 6.1. What `@EnableTransactionManagement` Does Not Do

It does not:

- Automatically create bucket `appdata`, scope `loyalty`, or collection `accounts`.
- Automatically grant RBAC permissions or transaction metadata/ATR permissions.
- Automatically create SQL++ indexes.
- Turn a JPA transaction into a Couchbase transaction.
- Pull out-of-context Java SDK calls into a transaction.
- Eliminate differences between imperative and reactive transaction infrastructure.

## 7. Couchbase Entity and `@Version`

Example entity used for the points transfer use case:

```java
package com.example.loyalty.domain;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("loyalty")
@Collection("accounts")
public class Account {

    @Id
    private String id;

    @Field
    private String tenantId;

    @Field
    private String accountCode;

    @Field
    private long rewardPoints;

    @Field
    private String status;

    @Version
    private Long version;

    public Account() {
    }

    public Account(
            String id,
            String tenantId,
            String accountCode,
            long rewardPoints,
            String status) {
        this.id = id;
        this.tenantId = tenantId;
        this.accountCode = accountCode;
        this.rewardPoints = rewardPoints;
        this.status = status;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String tenantId) {
        this.tenantId = tenantId;
    }

    public String getAccountCode() { return accountCode; }
    public void setAccountCode(String accountCode) {
        this.accountCode = accountCode;
    }

    public long getRewardPoints() { return rewardPoints; }
    public void setRewardPoints(long rewardPoints) {
        this.rewardPoints = rewardPoints;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) {
        this.status = status;
    }

    public Long getVersion() { return version; }
    public void setVersion(Long version) {
        this.version = version;
    }
}
```

Explanation:

- `@Id` maps to the **document key**, e.g., `account::tenant-a::A101`.
- `@Scope` and `@Collection` specify the namespace within the bucket; they do not auto-create collections.
- `@Version Long` lets Spring Data Couchbase carry CAS metadata and check concurrent writes in supported operations.
- CAS **is not a business sequence number**; do not manually increment `version + 1`.
- Having `@Version` does not mean two entities will be updated in a single transaction.

Repository:

```java
package com.example.loyalty.repository;

import com.example.loyalty.domain.Account;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface AccountRepository
        extends CouchbaseRepository<Account, String> {
}
```

When calling `findById(key)`, the repository typically uses a KV lookup by key. Query methods over JSON fields typically require SQL++ and indexes. Even with a manager configured, check which operation types actually join transaction integration in your version.

## 8. Standard Pattern: `@Transactional` on a Public Service Method

Place the annotation on the method representing **the entire transfer command**:

```java
package com.example.loyalty.service;

import com.example.loyalty.domain.Account;
import com.example.loyalty.repository.AccountRepository;
import java.util.Objects;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TransferService {

    private final AccountRepository accounts;

    public TransferService(AccountRepository accounts) {
        this.accounts = accounts;
    }

    @Transactional(transactionManager = "couchbaseTransactionManager")
    public void transfer(
            String authorizedTenantId,
            String sourceKey,
            String targetKey,
            long amount) {

        if (amount <= 0 || Objects.equals(sourceKey, targetKey)) {
            throw new IllegalArgumentException(
                    "Invalid points transfer request");
        }

        Account source = accounts.findById(sourceKey)
                .orElseThrow(() ->
                        new IllegalArgumentException(
                                "Source account does not exist"));

        Account target = accounts.findById(targetKey)
                .orElseThrow(() ->
                        new IllegalArgumentException(
                                "Target account does not exist"));

        if (!authorizedTenantId.equals(source.getTenantId())
                || !authorizedTenantId.equals(
                        target.getTenantId())) {
            throw new IllegalStateException(
                    "Account does not belong to an authorized tenant");
        }

        if (!"OPEN".equals(source.getStatus())
                || !"OPEN".equals(target.getStatus())) {
            throw new IllegalStateException(
                    "Account is not allowed to transfer points");
        }

        if (source.getRewardPoints() < amount) {
            throw new IllegalStateException(
                    "Insufficient points");
        }

        long newTarget = Math.addExact(
                target.getRewardPoints(), amount);
        long newSource =
                source.getRewardPoints() - amount;

        source.setRewardPoints(newSource);
        target.setRewardPoints(newTarget);

        accounts.save(source);
        accounts.save(target);
    }
}
```

**Critical conditions for this example:**

- `authorizedTenantId` must come from an **authenticated/authorized context**, never trusting a client-supplied tenant blindly.
- The service is Spring-managed and the caller **invokes it through the bean/proxy**.
- `couchbaseTransactionManager` is the **correct and active** bean.
- Your Spring Data Couchbase version supports transactions for the `findById`/`save` path in this scope. Otherwise, use operations/SDK transactions documented for your version.
- All mutations belonging to the invariant must join **the same** transaction context.
- Accounts live in the exact `appdata.loyalty.accounts` collection; metadata, permissions, and timeouts are configured.
- Because the callback can retry, the code produces no external side effects and re-checks data on each retry attempt.
- A **`transferId`/idempotency key** is needed if clients may retry a transfer after a timeout.

**Do not infer atomicity solely from code examples.** Run an integration test that aborts after the first mutation on your actual version stack.

### 8.1. Why Place the Annotation on the Service Instead of Each Repository?

If individual `save` methods were transactional on their own, two `save` calls would be two separate commit units, failing to protect total points. A service boundary lets Spring wrap **both condition checks and the two account updates inside one transaction**—provided the operations properly join the context.

### 8.2. Transactions Do Not Replace Authorization

An atomically committed transaction can still commit **wrong-tenant data** if the service fails to check permissions. Atomicity concerns **the unity of the commit**, not whether the business request was authorized.

## 9. Proper Caller: Invoking Through a Spring-Provided Bean

Suppose a controller or coordinator service injects `TransferService`:

```java
package com.example.loyalty.web;

import com.example.loyalty.service.TransferService;
import org.springframework.stereotype.Component;

@Component
public class TransferEntryPoint {

    private final TransferService transfers;

    public TransferEntryPoint(TransferService transfers) {
        this.transfers = transfers;
    }

    public void execute(
            String authorizedTenantId,
            String sourceKey,
            String targetKey,
            long amount) {

        // This call goes through the injected bean reference.
        transfers.transfer(
                authorizedTenantId,
                sourceKey,
                targetKey,
                amount);
    }
}
```

Because `TransferEntryPoint` and `TransferService` are two separate beans, the call goes through `TransferService`'s proxy. This structure is easy to observe and test.

If you want to isolate side-effect-free input validation outside the transaction to shorten transaction duration, you can validate command formatting at the caller layer. However, **conditions depending on Couchbase state that must hold at commit** must be checked **inside the transaction**.

## 10. The Self-Invocation Trap: `this.transfer()` Bypasses the Proxy

This is the most common mistake when assuming a transaction is active.

```java
@Service
public class BadTransferService {

    public void handleRequest(
            String tenantId,
            String sourceKey,
            String targetKey,
            long amount) {

        // Called from a method on the same object:
        this.transfer(tenantId, sourceKey, targetKey, amount);
    }

    @Transactional(transactionManager = "couchbaseTransactionManager")
    public void transfer(
            String tenantId,
            String sourceKey,
            String targetKey,
            long amount) {
        // Mutations here may execute without passing through the interceptor.
    }
}
```

When `handleRequest` runs on the target object, calling `this.transfer(...)` **does not pass through the Spring proxy** under proxy-based AOP. Therefore, the annotation on `transfer` does not guarantee a transaction is opened.

```mermaid
flowchart LR
    A["Caller"] --> B["Proxy"]
    B --> C["handleRequest() on target"]
    C --> D["this.transfer()"]
    D --> E["Does not re-enter proxy"]
    E --> F["@Transactional on transfer is not intercepted"]
```

### 10.1. Preferred Fix: Split into Two Beans

```java
@Service
public class TransferCoordinator {

    private final TransferService transfers;

    public TransferCoordinator(TransferService transfers) {
        this.transfers = transfers;
    }

    public void handleRequest(
            String tenantId,
            String sourceKey,
            String targetKey,
            long amount) {

        transfers.transfer(
                tenantId, sourceKey, targetKey, amount);
    }
}
```

In this design, `TransferCoordinator` orchestrates while `TransferService.transfer` is the transaction boundary. This is usually clearer than self-injection or trying to look up the current proxy in business code.

### 10.2. Alternative: Move the Transaction to the Outer Method

If `handleRequest` itself is the use case and does not need a separate transaction boundary from `transfer`, you can place `@Transactional` **on `handleRequest`** called by an external caller through the proxy. Operations inside it can then participate in the active transaction, though you still must verify the manager and Spring Data Couchbase integration.

### 10.3. Do Not Fix by Instantiating with `new`

```java
TransferService service = new TransferService(repository);
service.transfer(...); // Not a Spring bean/proxy.
```

A manually constructed object does not receive transaction advice from the Spring container. Use dependency injection or intentional proxy configuration, never manual instantiation via `new` for transactional objects.

## 11. Calls and Methods That Are Not Intercepted as Expected

| Scenario | Problem | How to Handle |
| --- | --- | --- |
| **Self-invocation** | `this.method()` bypasses the proxy | Split services, call via another bean |
| `new TransferService(...)` | Object not managed by Spring | Use `@Service` and inject bean |
| `private` method with `@Transactional` | Not a suitable interception point for proxy-based AOP | Place annotation on public boundary |
| `final` method/class with class-based proxy | Cannot override to intercept | Keep service/method non-final or configure properly |
| Method called from constructor | Proxy is not ready yet | Do not run transactional workflows in constructors |
| `@PostConstruct` calling internal transactional method | Bean initialization is not a normal proxy call | Invoke another bean after context ready if truly needed |
| Annotation on interface when proxy strategy changes | Annotation discovery depends on proxy mode/config | Prefer annotating implementation public methods and testing |
| Method not on JDK proxy interface | Caller cannot invoke it through that proxy contract | Expose on interface or use class-based proxy |
| `@Async`/new thread | Context may not propagate to another thread | Establish transaction boundary where work executes |
| SDK callback running outside Spring context | Does not automatically join Spring-managed transaction | Use appropriate context/API |
| Multiple transaction managers | May select the wrong manager | Use explicit qualifier, verify beans |
| Exception caught and swallowed | Boundary appears to finish normally | Classify errors, report/abort per contract |

### 11.1. Note on Kotlin

Kotlin classes and methods are `final` by default. If using Spring AOP class-based proxies, configure the **kotlin-spring/all-open plugin** or make methods open as appropriate. Do not rely on a Java-class test to conclude a Kotlin service is being proxied properly.

### 11.2. Checking the Proxy via Test

```java
import org.junit.jupiter.api.Test;
import org.springframework.aop.support.AopUtils;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest
class ProxyWiringTest {

    @Autowired
    TransferService transferService;

    @Test
    void beanIsAopProxy() {
        assertTrue(AopUtils.isAopProxy(transferService));
    }
}
```

This test proves the bean is wrapped by an AOP proxy; it **does not prove the transaction interceptor is the right one** and **does not prove two mutations roll back together**. Many other advice types also create proxies. You still need a data test as in Section 21.

## 12. Choosing the Right Transaction Manager with JPA or Other Modules

A Spring Boot application may simultaneously use:

- `CouchbaseRepository` and the Couchbase manager.
- `JpaRepository` and `JpaTransactionManager`.
- Transactional components for messaging or other datastores.

If you write only:

```java
@Transactional
public void transfer(...) {
    // Which manager will Spring choose?
}
```

Spring must resolve a single manager from configuration. With multiple candidates, it may pick an unintended manager or fail with ambiguity.

Use an explicit bean name where appropriate:

```java
@Transactional(transactionManager = "couchbaseTransactionManager")
public void transfer(...) {
    // Supported Couchbase operations.
}
```

And for RDBMS-only business operations, select the corresponding JPA manager by its actual bean name, such as `transactionManager` or the project-configured name.

**There is no distributed transaction across Couchbase + JPA** from a single annotation. Selecting the Couchbase manager does not make PostgreSQL join a Couchbase commit; selecting the JPA manager does not make Couchbase mutations roll back with JPA.

A cross-datastore workflow typically requires a **source of truth**, **outbox**, **saga**, **idempotency**, and reconciliation per business requirements.

### 12.1. Inspecting Beans in the Application Context

```java
import java.util.Map;
import org.springframework.context.ApplicationContext;
import org.springframework.transaction.TransactionManager;

public void inspectManagers(ApplicationContext context) {
    Map<String, TransactionManager> managers =
            context.getBeansOfType(TransactionManager.class);

    managers.forEach((name, manager) ->
            System.out.println(name + ": " +
                    manager.getClass().getSimpleName()));
}
```

Output depends on the beans actually registered. Do not assume a bean named `couchbaseTransactionManager` exists solely because docs use that name; inspect the context and verify the exact class/manager when needed.

## 13. `@Transactional` and Error/Rollback Rules

In standard Spring transactions, default rollback typically occurs when a method throws an **unchecked exception** (`RuntimeException` or `Error`), while checked exceptions may follow different rules. However, Spring Data Couchbase uses **callback-based transaction integration**; some version lines document that `rollbackFor`/`noRollbackFor` or certain other transaction metadata attributes **are not applied identically to JPA managers**.

Therefore, distinguish:

1. **General Spring rules.**
2. **Actual behavior of `CouchbaseCallbackTransactionManager`** in your deployed version.
3. **SDK transaction errors**, including conflicts/retries, aborts, and ambiguous commit outcomes.

Do not claim `noRollbackFor = IllegalStateException.class` will always make Couchbase commit partially staged mutations. Likewise, do not mechanically set `isolation = SERIALIZABLE` if the Couchbase manager does not support that level.

### 13.1. Avoid Relying on Checked Exceptions to Control Commit

Example:

```java
@Transactional(transactionManager = "couchbaseTransactionManager")
public void transfer() throws BusinessCheckedException {
    // Stage mutation, then throw checked exception.
}
```

Do not guess "checked exception commits, unchecked rolls back." Verify compatibility of your transaction integration and write abort tests for each exception type if your business contract depends on it.

A simpler approach is designing **mandatory business aborts** using exceptions clearly handled by the active transaction mechanism, and verifying via integration tests.

### 13.2. Swallowing Exceptions Inside the Method Alters Completion Signals

Dangerous example:

```java
@Transactional(transactionManager = "couchbaseTransactionManager")
public void unsafeTransfer() {
    try {
        applySourceMutation();
        applyTargetMutation();
    } catch (RuntimeException ex) {
        logger.error("Transfer failed", ex);
        // Error is swallowed. The method may complete normally.
    }
}
```

The transaction infrastructure may observe the method body returning normally even though the business operation did not complete. Depending on the SDK/context, an earlier failed operation might already mark the transaction failed; however, **never rely on that ambiguity to protect data**.

Classify exceptions at the appropriate layer, ensure the transaction aborts per supported API/context, and propagate an error signal to the caller. Only translate exceptions into responses after the transaction outcome has been properly handled.

### 13.3. A Return Value Does Not Replace Rollback

```java
@Transactional(transactionManager = "couchbaseTransactionManager")
public boolean tryTransfer() {
    if (!businessCondition()) {
        return false;
    }
    // Other mutations...
    return true;
}
```

`return false` by itself is a **normal completion**, not a "rollback transaction" signal. If no mutations occurred earlier, returning early may be fine. If partial mutations were already staged, use a supported abort mechanism or throw an appropriate exception rather than relying on a boolean return to roll back.

## 14. Transaction Callbacks Can Be Re-Executed

Couchbase transactions include conflict-handling and retry mechanisms. In integrations using callbacks, business code inside a transaction may be executed multiple times per SDK/manager policy.

Consequence: never place **non-rollbackable side effects outside Couchbase** directly inside a retryable callback.

Avoid:

```java
@Transactional(transactionManager = "couchbaseTransactionManager")
public void transferAndNotify() {
    updateAccounts();
    emailService.sendReceipt(); // May be sent before commit or duplicated.
}
```

Similarly, avoid:

- Calling a payment gateway assuming a Couchbase rollback will refund it.
- Sending broker messages before the transaction commits.
- Calling an external API without an idempotency key.
- Incrementing a counter in another datastore.
- Generating a fresh request ID *on every callback retry*, making duplicate requests undetectable.

A common pattern is **transactionally writing the business record and an outbox event** in the same source of truth, then having a dispatcher publish events post-commit idempotently. For cross-datastore workflows, use sagas/reconciliation if required.

### 14.1. Idempotency Handles Retries Outside the Transaction

A client may resend a transfer command after an HTTP timeout. Even though the transaction SDK has internal retries, **a retry from the client is a new business invocation** without a stable identifier.

Design:

```text
transferId = transfer::tenant-a::T9001

Within the same protected business unit:
  ensure transferId is recorded only once
  deduct points from A101
  add points to A102
  save transfer status
```

When the client retries the same `transferId`, the system returns the existing outcome/status without transferring points again. Checking `existsById` before writing is not enough against concurrent requests; use insert-only or conditional writes protected inside the corresponding transaction.

## 15. Transaction Context Does Not Automatically Propagate Across Arbitrary Execution Flows

In traditional imperative models, Spring typically binds transaction context to same-thread execution per the manager's infrastructure. Couchbase callback integration has its own mechanics; **do not assume context automatically propagates across arbitrary threads or APIs**.

Example risking context detachment:

```java
@Transactional(transactionManager = "couchbaseTransactionManager")
public void transfer() {
    accounts.save(source);

    new Thread(() -> {
        accounts.save(target);
    }).start(); // Do not assume off-thread execution joins the transaction.
}
```

Similarly, with `@Async` or `CompletableFuture.supplyAsync(...)`, work may run after the outer method exits or on another thread/context. Annotating the outer method does not pull asynchronous mutations into the same transaction.

If a business operation needs multiple atomic operations, prefer executing them inside **the same callback/context supported by the transaction API**. For genuinely asynchronous work, use separate transaction boundaries and saga/outbox mechanisms rather than trying to stretch context across threads.

### 15.1. Do Not Hold a Transaction Open Across Slow HTTP Calls

Example:

```text
1. Open transaction
2. Call payment gateway (takes 4 seconds)
3. Write two documents
4. Send email
5. Commit
```

This flow easily prolongs the transaction, increases conflicts, and introduces external side effects outside Couchbase. A better design usually separates:

- Confirming/reserving short-lived business state in the datastore.
- Calling external services with an idempotency key.
- Updating completion/compensation status per workflow.
- Emitting post-commit events in a retryable manner.

## 16. Reactive `@Transactional` Differs from Imperative

Spring Data Couchbase provides `ReactiveCouchbaseRepository`/`ReactiveCouchbaseTemplate` returning `Mono` or `Flux`. In reactive code, a method **returns a publisher before real data operations start**; subscription triggers execution.

```java
import reactor.core.publisher.Mono;

public Mono<Account> load(String key) {
    return reactiveRepository.findById(key);
}
```

Therefore:

- Reactive transaction context must be attached to the **subscription/publisher** via supported reactive transaction integration.
- Do not assume imperative `ThreadLocal` context covers an entire reactive pipeline.
- `Mono.when(saveA, saveB)` only coordinates publisher results; **it does not create a multi-document transaction**.
- `retryWhen`/resubscribe can cause mutations to re-execute: idempotency is required.
- `block()` on an event loop can cause stalling and is not a way to "keep a transaction alive."

### 16.1. Reactive Service Structure Example

```java
package com.example.loyalty.service;

import com.example.loyalty.domain.Account;
import org.springframework.data.couchbase.core.ReactiveCouchbaseTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Mono;

@Service
public class ReactiveAccountService {

    private final ReactiveCouchbaseTemplate template;

    public ReactiveAccountService(
            ReactiveCouchbaseTemplate template) {
        this.template = template;
    }

    @Transactional(transactionManager = "couchbaseTransactionManager")
    public Mono<Account> suspend(String key) {

        return template.findById(Account.class)
                .one(key)
                .switchIfEmpty(Mono.error(
                        new IllegalArgumentException(
                                "Account does not exist")))
                .flatMap(account -> {
                    account.setStatus("SUSPENDED");
                    return template.replaceById(Account.class)
                            .one(account);
                });
    }
}
```

This example operates on **a single document** to focus on the reactive method mechanics. It assumes your Spring Data Couchbase version supports interception and corresponding reactive operations. For multiple documents, verify that **all participating publishers** execute inside the same transaction context rather than merely placing an annotation on a publisher-returning method.

### 16.2. `CouchbaseTransactionalOperator`

Spring Data Couchbase provides the **`CouchbaseTransactionalOperator`** API for programmatic transaction scoping in supporting version lines.

```java
import org.springframework.data.couchbase.transaction.CouchbaseTransactionalOperator;
import reactor.core.publisher.Mono;

public Mono<Account> suspendWithinOperator(
        CouchbaseTransactionalOperator operator,
        ReactiveCouchbaseTemplate template,
        String key) {

    return operator.execute(status ->
            template.findById(Account.class)
                    .one(key)
                    .flatMap(account -> {
                        account.setStatus("SUSPENDED");
                        return template.replaceById(Account.class)
                                .one(account);
                    }))
            .single();
}
```

This illustrates **the concept of using the dedicated operator**; return types, `execute` signatures, and publisher conversions must be checked against your version's Javadoc. Do not swap in another generic operator assuming a callback-based manager behaves identically.

### 16.3. Reactor Context vs. Internal Java Calls

Even when reactive transactions are configured properly, calling an internal method via `this` before the publisher is wrapped can bypass **transaction advice**. Ensure the publisher actually passes through the proxy or is wrapped by the operator. Do not mix imperative repository calls inside a reactive pipeline assuming they join the reactive transaction.

## 17. Spring `@Transactional` and SDK Transaction Callbacks

The Couchbase Java SDK also provides a transaction API independent of Spring:

```java
cluster.transactions().run(ctx -> {
    // ctx.get(...), ctx.replace(...), ctx.insert(...), ctx.remove(...)
});
```

Short two-document example:

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.transactions.TransactionGetResult;

public void transferWithSdk(
        Cluster cluster,
        Collection accounts,
        String sourceKey,
        String targetKey,
        long amount) {

    cluster.transactions().run(ctx -> {
        TransactionGetResult from = ctx.get(accounts, sourceKey);
        TransactionGetResult to = ctx.get(accounts, targetKey);

        JsonObject source = from.contentAsObject();
        JsonObject target = to.contentAsObject();

        long oldSource = source.getLong("rewardPoints");
        long oldTarget = target.getLong("rewardPoints");

        if (amount <= 0 || oldSource < amount) {
            throw new IllegalStateException("Insufficient points");
        }

        long newTarget = Math.addExact(oldTarget, amount);

        ctx.replace(
                from,
                source.put("rewardPoints", oldSource - amount));
        ctx.replace(
                to,
                target.put("rewardPoints", newTarget));
    });
}
```

This example **only illustrates SDK transactions**: production needs authorized tenant checks, account status checks, distinct source/target validation, idempotency, and access permissions. `Collection` must point to `appdata.loyalty.accounts`.

Key points:

- `ctx.get` and `ctx.replace` operate within **the same SDK transaction context**.
- `repository.save(...)` called outside the callback/context does not automatically join the SDK transaction.
- A Spring service with `@Transactional` does not automatically pull raw `cluster.collection(...).upsert(...)` calls into a Spring transaction.
- Spring Data Couchbase may support integrating operations inside an SDK callback depending on version, but verify the API and test it—**do not assume it merely because a Java method sits inside a lambda**.

If your architecture only needs one specialized transactional use case, you can build a dedicated SDK transaction adapter while keeping Repositories for regular CRUD.

## 18. Proxies Do Not Fix CAS, SQL++, or Wrong Keyspaces

Once a transaction is properly intercepted, other Couchbase requirements still apply.

### 18.1. CAS and `@Version`

`@Version` indicates the entity carries the document's CAS metadata. It detects updates from a stale copy in supported operations, but **does not create multi-document atomicity**. If an out-of-transaction SDK mutation modifies an account, a previously read Spring Data entity will hold an outdated CAS; the service must reload and recalculate from the latest state.

### 18.2. Bucket, Scope, Collection

A repository entity has:

```java
@Document
@Scope("loyalty")
@Collection("accounts")
class Account { /* ... */ }
```

This selects `appdata.loyalty.accounts` when the application's bucket is `appdata`. The same key in another collection is **a different document**; a transaction on the wrong collection fails to protect the intended invariant, even when both proxy and annotation run.

### 18.3. SQL++ and Indexes

Key-based reads are typically KV lookups. However, JSON-based queries such as:

```sql
SELECT META(a).id
FROM `appdata`.`loyalty`.`accounts` AS a
WHERE a.tenantId = $tenantId
  AND a.status = "OPEN";
```

typically require an appropriate SQL++ index:

```sql
CREATE INDEX ix_accounts_tenant_status
ON `appdata`.`loyalty`.`accounts`(
    tenantId,
    status
);
```

Transactions do not auto-create indexes. Standalone queries may use scan consistency such as `NOT_BOUNDED` or `REQUEST_PLUS`; these **do not replace transactions**, nor do they protect a quota checked with `COUNT(*)` before insert.

### 18.4. Set Invariants May Need a Guard Document

If the rule is that a tenant may have at most 100 ACTIVE reservations, two requests can both count 99 and insert two documents with different keys. A transaction alone may not suffice if isolation and conflict detection do not protect the predicate as expected. One solution is to read/update **`quota::tenant-a`** inside the reservation-creation transaction, creating a shared contention point and protecting the invariant.

### 18.5. TTL and Durability

- Documents with TTL can expire independently; they do not automatically update another counter/quota document.
- Verify whether `save`/replace preserves or resets expiration in your specific API.
- Durability is a storage acknowledgment policy, **not a substitute for atomicity**.
- Timeouts/cluster topology/ATR metadata/RBAC still affect transactions even when the service has `@Transactional`.

## 19. Why Should Transactions Be Short?

A good service boundary **should never be wider than the invariant it protects**.

Consider two designs:

```text
Design A:
@Transactional
  read 5,000 documents
  call external API
  send email
  update 2 accounts
  generate PDF report
  commit

Design B:
  authenticate and validate request
  @Transactional:
      read 2 accounts
      check points/status/tenant
      write 2 accounts + transfer record
  post-commit:
      publish event via outbox/dispatcher
      update report asynchronously
```

Design B is typically far more manageable because:

- Smaller read/write set reduces conflicts.
- Transactions are not held open across external network/IO calls.
- Retries/idempotency are clearly defined at the use-case boundary.
- Parts not requiring atomicity are separated from the protected core.
- Rollback testing and reconciliation on ambiguous commits are easier.

Long, wide transactions increase timeout probability, contention, and coordination overhead. "Put `@Transactional` on the biggest method" is not a good default.

## 20. Diagnosing When `@Transactional` Has No Effect

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Two mutations still complete partially | Proxy did not run, wrong manager, or out-of-context operation | Integration test failing between two writes |
| Annotated method called internally | Self-invocation bypassed proxy | Split beans, trace call path |
| Unit test instantiating `new Service` passes | No container/proxy in the test | Use `@SpringBootTest` with injected bean |
| `TransferService` bean is not an AOP proxy | Transaction advice not configured/detected | Check `@EnableTransactionManagement` and context |
| Bean is proxied yet does not roll back | Wrong manager/operation integration or rollback behavior | Check manager, mapping, version, and actual error |
| Both JPA and Couchbase managers exist | Wrong `TransactionManager` selected | Use qualifier, inspect beans |
| Exception caught in method and returned | Interceptor receives no error signal | Propagate/abort per contract |
| `@Transactional` on private/final method | Not proxyable as configured | Public non-final method/bean |
| Calling `@Async` after opening transaction | Work runs on another thread/context | Establish transaction boundary where execution runs |
| Annotation on reactive method without subscribing | Publisher never executed | Test subscription and transaction outcome |
| `Mono.when` writes partially | Publisher coordination is not a transaction | Use reactive transaction context |
| Callback retries and sends email twice | Internal retry/application retry | Outbox/idempotency |
| JSON query fails | Missing Query/Index Service/index | Check SQL++ `EXPLAIN` |
| Repository and SDK see different keys | Wrong bucket/scope/collection | Check actual keyspace |
| `@Version` conflict | Stale CAS | Reload or handle optimistic conflict |
| Commit timeout | Outcome may be unknown | Reconcile by `transferId` |
| Production fails transaction metadata | RBAC/ATR or topology differs from dev | Check permissions, timeouts, and cleanup |

## 21. Integration Test Proving Rollback on Real Data

The best test must **cause a failure after the first mutation** and verify both documents remain in their initial state.

### 21.1. Preparing Test Data

```text
account::tenant-a::A101   rewardPoints = 150
account::tenant-a::A102   rewardPoints =  50
```

Use a test Couchbase cluster with the bucket/scope/collection created, appropriate metadata permissions, and compatible SDK/Server versions. Reset fixtures before each test so tests do not depend on execution order.

### 21.2. Public Method Intentionally Aborting

For example, add a **test-only** method in `TransferService`:

```java
@Transactional(transactionManager = "couchbaseTransactionManager")
public void subtractThenThrow(
        String tenantId,
        String sourceKey,
        long amount) {

    Account source = accounts.findById(sourceKey)
            .orElseThrow();

    if (amount <= 0
            || !tenantId.equals(source.getTenantId())
            || source.getRewardPoints() < amount) {
        throw new IllegalArgumentException(
                "Invalid request");
    }

    source.setRewardPoints(
            source.getRewardPoints() - amount);

    accounts.save(source);

    // Force an error signal after the staged mutation:
    throw new IllegalStateException("FORCED_ABORT_TEST_ONLY");
}
```

Never expose an intentional abort method in production APIs. If the test fails, it signals that the transaction config or operation path is not protecting mutations as expected.

### 21.3. Test Calling Through the Spring-Injected Bean

```java
package com.example.loyalty;

import com.example.loyalty.repository.AccountRepository;
import com.example.loyalty.service.TransferService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@SpringBootTest
class TransferBoundaryIntegrationTest {

    @Autowired
    TransferService transfers;

    @Autowired
    AccountRepository accounts;

    @Test
    void failedTransactionDoesNotCommitSourceOnly() {
        String source = "account::tenant-a::A101";
        String target = "account::tenant-a::A102";

        // Fixture set A101 = 150 and A102 = 50.
        assertThrows(
                IllegalStateException.class,
                () -> transfers.subtractThenThrow(
                        "tenant-a", source, 40));

        Account actualSource = accounts.findById(source)
                .orElseThrow();

        Account actualTarget = accounts.findById(target)
                .orElseThrow();

        assertEquals(150L, actualSource.getRewardPoints());
        assertEquals(50L, actualTarget.getRewardPoints());
    }
}
```

**What this test proves if it passes:** when the transactional method is invoked through the Spring-injected bean, an error after the first mutation does not leave the source data committed as an independent completed write. It provides empirical evidence for the deployed combination of server, SDK, Spring Data, manager, and repository operations.

**What this test does not prove:** that every query type, SDK call, reactive publisher, timeout setting, or concurrency workload is protected. Write dedicated tests for each critical operation path.

### 21.4. Control Comparison Bypassing the Proxy

In a test environment, create a service variant with self-invocation and observe the difference. **Never share dirty-write risk fixtures without resetting**, because the control test deliberately leaves the deducted points persisted.

Comparing "call through proxy" vs. "call directly on target" isolates whether an issue lies in transaction advice or Couchbase execution.

## 22. Testing Concurrency and Ambiguous Commit States

After rollback testing, expand to harder scenarios.

### 22.1. Two Concurrent Transfers

Suppose A101 has 100 points and two requests simultaneously want to transfer 70 points to two different targets.

- Never report success for both if doing so makes the source balance negative.
- Transactions may hit conflicts and retry; verify source points on each valid execution.
- If a transaction retries internally, external side effects must not repeat.
- Record actual outcomes rather than relying on which request logged first.

### 22.2. Ambiguous Commits

If the client loses connectivity during commit, the outcome may be uncertain. Do not assume "exception means rollback"; do not re-call `transfer` with a new `transferId` either.

A safe workflow needs a **stable idempotency key** and a **lookup/reconciliation path**:

```text
Request transfer T9001
    |
    v
Transaction running
    |
    +-- COMMITTED: Return success
    |
    +-- REJECTED: Return business error
    |
    +-- UNKNOWN: Look up transferId and reconcile
                        |
                        +-- Already completed: Return prior outcome
                        +-- Not completed: Controlled retry
```

Ambiguous commits cannot be solved merely by choosing a proxy or manager.

### 22.3. Testing Other Boundaries

- Invoke the service under `@Async` and confirm the transaction is created in the right place.
- Enable both JPA/Couchbase managers and verify the qualifier.
- Use a reactive publisher, subscribe once, and verify the result.
- Trigger a CAS conflict with two updates to one key.
- Trigger a missing-index error on a SQL++ query and distinguish it from transaction errors.
- Test TTL/expiration and missing metadata permissions.
- Measure p95/p99 latency, abort rate, retry count, ambiguous commits, and read/write set sizes.

## 23. Guided Practice

Practice on a **test Couchbase instance**, never production documents.

| Exercise | Task | Completion Criteria |
| --- | --- | --- |
| 1 | Trace the call path from controller to service | Identify the exact positions of proxy and transaction interceptor |
| 2 | Create `Account` entity with `@Version Long` | Document key and CAS mapping work correctly |
| 3 | Write `AccountRepository` | Basic KV read/write works in the right collection |
| 4 | Create public `TransferService.transfer` with `@Transactional` | Invariant checked inside transaction |
| 5 | Call service through injected bean | Verify proxy/interception |
| 6 | Call `this.transfer` from a method in the same class | Explain why transaction advice is bypassed |
| 7 | Enable an additional JPA manager | Explicitly select `couchbaseTransactionManager` |
| 8 | Write `subtractThenThrow` and integration test | Both accounts remain in initial state after abort |
| 9 | Catch and swallow the exception in a control version | Analyze why returning normally is dangerous |
| 10 | Test CAS conflict with two requests | New copy is not overwritten by stale version |
| 11 | Write a reactive workflow using `Mono.when` | Prove it is not a transaction, replace with supported API |
| 12 | Implement `transferId` idempotency key | Retrying the same request does not credit/deduct twice |
| 13 | Create a derived query by status | Check indexes/scan consistency, do not confuse with proxy |
| 14 | Design an outbox for transfer notifications | Avoid sending side effects directly in a retryable callback |

For every exercise, answer: **are we testing the proxy, manager, operation, or business condition?** A test that only proves a proxy exists is insufficient to conclude mutations are atomic.

## 24. Self-Check Questions

1. Why does placing `@Transactional` on a Java method not yet prove a Couchbase transaction is active?
2. Which steps of a points transfer command should the application service boundary enclose?
3. What role does the Spring proxy play in transaction interception?
4. Why does `this.transfer(...)` usually fail to trigger `@Transactional` on `transfer`?
5. Why is calling `new TransferService(...)` not equivalent to injecting a Spring bean?
6. When can a `final` method or Kotlin class prevent class-based proxy interception?
7. Does `@EnableTransactionManagement` automatically create the Couchbase cluster and metadata collection?
8. Why must you specify `transactionManager = "couchbaseTransactionManager"` when JPA is also present?
9. Can a single `@Transactional` atomically commit both PostgreSQL and Couchbase?
10. Why must Spring Data Couchbase `rollbackFor`/`noRollbackFor` be checked per version?
11. What is dangerous about catching an exception after the first mutation and returning normally?
12. Why is `return false` not a rollback instruction?
13. What bug can sending an email inside a transaction callback cause when the callback retries?
14. Does an `@Async` method called inside a transaction automatically join its context?
15. Does `Mono.when(saveA, saveB)` create an atomic commit across two documents?
16. How does a reactive transaction context differ from merely calling a method returning `Mono`?
17. What does `@Version`/CAS protect, and what are its limits across two documents?
18. Can SQL++ `REQUEST_PLUS` replace a transaction manager?
19. What does a test asserting only `AopUtils.isAopProxy(service)` actually prove?
20. Why is a test that deliberately throws after the first mutation more important than checking annotations?
21. If a commit times out and the outcome is unknown, how should `transferId` be handled?
22. What signs indicate a transaction boundary is too wide or includes inappropriate side effects?

## 25. Key Takeaways

**`@Transactional` at a service boundary only protects business logic when the method is called through a Spring proxy, the appropriate transaction manager is selected, and every Couchbase operation needing protection truly joins the same transaction context.** Internal `this.method()` calls, objects instantiated with `new`, non-interceptable methods, new threads, or out-of-context publishers can all break transactional expectations.

Place transactions on **public use-case methods**, keep scopes short, check invariants inside the context, never swallow errors, and keep external side effects out of retryable callbacks. Distinguish `@Version`/CAS from multi-document atomicity; distinguish SQL++ scan consistency from transactions; and always select the right manager when an application uses multiple datastores.

**The decisive proof is an integration test on real Couchbase:** fail after the first mutation, call through the Spring-injected service, then re-read both documents and verify no partially completed state exists. Only after verifying rollback, conflicts, idempotency, and ambiguous commit states should you rely on transactions to protect a critical business invariant.
