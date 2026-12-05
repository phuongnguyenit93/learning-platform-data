# CRUD, Query Methods, and Custom Methods Can Have Different Configurations

## 1. Same Repository Does Not Guarantee the Same Transaction Boundary

In the **Transaction Boundaries** chapter of the **SPRING_DATA_COMMONS** module, you must distinguish the shared repository API from the storage module's transaction policy. A single interface can combine inherited CRUD methods, derived queries, declared queries, and custom fragments. Those methods can obtain their transaction configuration from different places.

For example, the following two calls both return accounts, but they do not necessarily start a transaction in the same way:

~~~java
repository.findById(id);             // Inherited CRUD
repository.findByDisplayName(name);   // Application-declared query method
~~~

A name starting with `find` describes query intent; it is not a universal rule for Spring to automatically assign `readOnly = true`. Similarly, a name starting with `save` does not prove that a custom implementation participates in the right transaction.

This lesson uses **Java 17, Spring Data JPA 3.5, and Spring Framework 6.2** for concrete illustrations. Conclusions about the JPA implementation have their scope noted explicitly; do not apply them by default to every Commons repository.

After this lesson, you will be able to:

- Identify whether a method is executed by the base implementation, query infrastructure, or a fragment.
- Declare transactions for query methods and custom methods.
- Distinguish repository-level configuration from an enclosing transaction around the call.
- Choose a service-layer boundary when multiple operations must succeed or fail together.

## 2. Identify the Configuration Source Before Reading Annotations

With default JPA, `SimpleJpaRepository` provides the implementation for CRUD operations. That class carries read configuration; write methods have their own configuration. This is behavior of the JPA implementation, not a contract that every `CrudRepository` implementation behaves the same way. See [SimpleJpaRepository 3.5 API](https://docs.spring.io/spring-data/jpa/docs/3.5.x/api/org/springframework/data/jpa/repository/support/SimpleJpaRepository.html).

| Method kind | Example | What to inspect |
| --- | --- | --- |
| Inherited CRUD | `findById`, `save`, `deleteById` | Defaults of the base implementation in the module being used |
| Redeclared CRUD | `findAll` with `@Override` | Annotation on the new declaration and remaining effective defaults |
| Derived query | `findByActiveFalse` | Application-declared configuration or outer transaction |
| Declared query | Method with `@Query` | Query execution and transaction configuration are two separate concerns |
| Default method | Method with a body in the interface | Configuration for the entire method, in addition to that of inner calls |
| Custom fragment | `renameInactive` | Actual implementation, annotations, and resources used by the fragment |

A useful reasoning flow:

~~~text
Call from application
        |
        v
Does it pass through an appropriate proxy?
        |
        v
Which implementation is the method routed to?
        |
        v
Is there transaction metadata applied to the call?
        |
        v
Which transaction manager is selected?
        |
        v
Start a new transaction or join an existing one?
        |
        v
Execute -> complete / mark rollback-only / roll back
~~~

Not having auto-start transaction metadata on a query method does not mean the query is guaranteed to run outside all transactions. When a service has already opened an appropriate transaction, the query can still use the resource bound to that transaction.

## 3. Distinguishing Inherited CRUD and Application-Declared Query Methods

### 3.1. JPA Defaults

In standard JPA configuration:

- Inherited read CRUD methods are configured with `readOnly = true`.
- Inherited write CRUD methods use `@Transactional` with standard defaults.
- Application-declared query methods, including default methods, do not automatically inherit transaction configuration simply by residing in a repository interface.

These rules are described in [Spring Data JPA 3.5 Transactionality](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/transactions.html).

An example distinction:

~~~java
public interface AccountLookup
        extends CrudRepository<Account, Long> {

    List<Account> findByDisplayName(String displayName);
}
~~~

Here, the inherited `findById` goes through the CRUD path. `findByDisplayName` is a new query method. Returning `List<Account>` from the query does not automatically provide a transaction boundary enclosing subsequent processing steps.

If the caller reads the list and then updates each account, you must decide on a transaction for the entire job. The configuration of the initial read does not automatically cover a loop executing after that method has returned.

### 3.2. Declaring Explicitly for Read Queries

Configuration can be placed on individual methods:

~~~java
import java.util.List;
import org.springframework.data.repository.CrudRepository;
import org.springframework.transaction.annotation.Transactional;

public interface AccountLookup
        extends CrudRepository<Account, Long> {

    @Transactional(readOnly = true)
    List<Account> findByDisplayName(String displayName);
}
~~~

The two `AccountLookup` snippets are before-and-after versions of the same example, not two interfaces to register simultaneously.

If using interface-level defaults, review write methods to ensure they have an appropriate policy. This lesson places annotations on individual query methods to make intent clear at the declaration site.

Pagination, sorting, projections, or Query by Example describe how data is selected and shaped. They do not replace decisions about the transaction boundary of the work consuming that data.

## 4. Model Used for the Practical Example

The public types below reside in separate Java files in the same `example.accounts` package. They illustrate a JPA application already configured with entity scanning, repositories, backend connectivity, and an appropriate transaction manager.

~~~java
package example.accounts;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "account_records")
public class Account {

    @Id
    @GeneratedValue
    private Long id;

    @Column(nullable = false)
    private String displayName;

    private boolean active;

    @Version
    private Long version;

    protected Account() {
    }

    public Account(String displayName, boolean active) {
        rename(displayName);
        this.active = active;
    }

    public Long getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public boolean isActive() {
        return active;
    }

    public void rename(String displayName) {
        if (displayName == null || displayName.isBlank()) {
            throw new IllegalArgumentException(
                    "Display name must not be blank");
        }
        this.displayName = displayName;
    }

    public void activate() {
        this.active = true;
    }
}
~~~

`@Version` serves concurrent update control in the JPA example. It does not automatically create a transaction for a sequence of repository calls.

You do not need to add auditing just to observe transactions. If the application already uses auditing, callback timing and auditor information remain things that must be configured separately.

## 5. One Repository Can Have Multiple Valid Configurations

### 5.1. Complete Repository

`AccountMaintenance` in the example is defined in section 7.

~~~java
package example.accounts;

import java.util.List;

import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.query.Param;
import org.springframework.transaction.annotation.Transactional;

public interface AccountRepository
        extends CrudRepository<Account, Long>, AccountMaintenance {

    @Override
    @Transactional(readOnly = true, timeout = 5)
    Iterable<Account> findAll();

    @Transactional(readOnly = true)
    List<Account> findByActiveFalse();

    @Transactional(readOnly = true)
    long countByActiveFalse();

    @Modifying(
            flushAutomatically = true,
            clearAutomatically = true)
    @Transactional
    @Query("""
            update Account a
               set a.active = false
             where a.id = :id
            """)
    int deactivateById(@Param("id") Long id);

    @Transactional
    default boolean activateIfPresent(Long id) {
        var result = findById(id);

        if (result.isEmpty()) {
            return false;
        }

        Account account = result.get();
        account.activate();
        save(account);
        return true;
    }
}
~~~

The methods illustrate different choices:

| Method | Intent of the declared configuration |
| --- | --- |
| `findAll` | Read, with a 5-second timeout when starting a new transaction per supporting policy |
| `findByActiveFalse` | Read query with an explicit transaction boundary |
| `countByActiveFalse` | Read query returning a count |
| `deactivateById` | Update query, using a write transaction |
| `activateIfPresent` | Encloses both lookup and save inside a default method |
| `renameInactive` | Executed by a fragment with its own policy in section 7 |

`timeout` is a transaction configuration, not a guarantee that a timer will interrupt arbitrary Java code at the exact fifth second. Actual enforcement depends on the transaction manager and resources. See [@Transactional 6.2 API](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/transaction/annotation/Transactional.html).

### 5.2. Redeclaring CRUD Must State Full Intent

A misleading variation is:

~~~java
@Override
@Transactional(timeout = 5)
Iterable<Account> findAll();
~~~

Do not read this annotation as "keep all old attributes and add timeout." `readOnly` on the new annotation defaults to `false`.

If the goal is still a read transaction with a timeout, declare it explicitly:

~~~java
@Override
@Transactional(readOnly = true, timeout = 5)
Iterable<Account> findAll();
~~~

Preserving the exact CRUD signature is also important. A new overload such as `findAll(String category)` does not automatically become a CRUD method just because it shares the name.

## 6. Modifying Queries and Default Methods Need Dedicated Boundaries

### 6.1. @Modifying Does Not Replace @Transactional

In `deactivateById`, each annotation has one responsibility:

- `@Query`: the JPQL expression to execute.
- `@Modifying`: instructs the JPA query infrastructure to execute the query as a data-modifying operation.
- `@Transactional`: metadata for the transaction infrastructure to apply transaction policy.

`@Modifying` alone does not automatically create a write transaction. If there is no suitable transaction from the method or caller, the operation can fail at execution time.

The flush/clear flags in the example manage the relationship with the persistence context: flush before the query and clear after the query. Clearing detaches currently managed entities; do not continue assuming they reflect the new state.

Bulk JPQL also differs from looping and operating on each entity individually. Do not assume it executes callbacks or updates versions like the standard entity-saving path. See [Spring Data JPA Modifying Queries](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/query-methods.html#jpa.modifying-queries).

### 6.2. The Name delete Does Not Make All Mechanisms Identical

A derived delete such as:

~~~java
@Transactional
long deleteByActiveFalse();
~~~

differs from a method with `@Modifying` and a JPQL bulk delete. You must examine both transaction metadata and how the module performs deletion. Do not add `@Modifying` out of habit to every method named `delete...`.

In the main practical example, deactivation only flips the `active` flag without deleting the account.

### 6.3. Sub-Method Transactions Do Not Automatically Merge Into One Unit of Work

The default method `activateIfPresent` consists of:

~~~text
findById -> check existence -> modify state -> save
~~~

Relying solely on the individual transactions of each CRUD method does not imply that the sequence above shares one common transaction. The annotation on the default method expresses a boundary for the entire operation when called through the repository proxy.

This is only a small illustrative operation. When logic involves multiple repositories, permission checks, or business rules, placing the boundary at the service layer lets callers clearly see the work being protected.

## 7. Custom Fragments Can Supply Different Configurations

### 7.1. Declaring the Fragment

~~~java
package example.accounts;

public interface AccountMaintenance {

    int renameInactive(String suffix);
}
~~~

Implementation following the `Impl` suffix convention:

~~~java
package example.accounts;

import java.util.List;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

import org.springframework.transaction.annotation.Transactional;

public class AccountMaintenanceImpl
        implements AccountMaintenance {

    @PersistenceContext
    private EntityManager entityManager;

    @Override
    @Transactional(timeout = 15)
    public int renameInactive(String suffix) {
        if (suffix == null || suffix.isBlank()) {
            throw new IllegalArgumentException(
                    "Suffix must not be blank");
        }

        List<Account> accounts = entityManager.createQuery(
                "select a from Account a where a.active = false",
                Account.class)
                .getResultList();

        for (Account account : accounts) {
            account.rename(account.getDisplayName() + suffix);
        }

        entityManager.flush();
        return accounts.size();
    }
}
~~~

The fragment is discovered according to repository configuration and composed into `AccountRepository`. Default conventions and fragment composition mechanisms are described in [Commons Custom Repository Implementations](https://docs.spring.io/spring-data/commons/reference/3.5/repositories/custom-implementations.html).

The example uses entities queried by `EntityManager` inside a JPA transaction, then updates via dirty checking. This is a JPA choice for this implementation. When writing a fragment for another store, use its corresponding persistence API and update model.

`flush()` requests synchronizing pending changes with the backend within the transaction; it does not end or commit the transaction.

### 7.2. Calling Through the Managed Path

Callers use:

~~~java
int changed = accountRepository.renameInactive(" - reviewed");
~~~

Do not manually call `new AccountMaintenanceImpl()` and expect the `EntityManager` field to be injected and the transaction annotation to take effect.

Also do not infer from the fragment being part of the repository that every resource it uses automatically participates in the same transaction. If the implementation also calls an HTTP API, that HTTP call does not automatically roll back with the JPA changes.

### 7.3. Replacing an Implementation Can Also Change the Policy

A fragment can contribute a signature matching a base repository method. When customizing this way, review both the persistence behavior and the transaction metadata; do not just keep the name `save` and assume the old policy is still preserved.

Avoid conflicting configurations in multiple places that rely on guessing precedence order. Choose a clear place to express the policy and observe actual calls through the repository.

## 8. Service Transactions Govern the Enclosing Work

### 8.1. Enclosing Both Reads and Multiple Saves

~~~java
package example.accounts;

import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AccountService {

    private final AccountRepository repository;

    public AccountService(AccountRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public int activateAllInactive() {
        List<Account> accounts = repository.findByActiveFalse();

        for (Account account : accounts) {
            account.activate();
            repository.save(account);
        }

        return accounts.size();
    }

    @Transactional(readOnly = true)
    public long countInactive() {
        return repository.countByActiveFalse();
    }
}
~~~

With the same transaction manager and JPA resource, the calls inside `activateAllInactive` participate in the work opened at the service. If an error matching the rollback rules escapes this boundary, the goal is to roll back the changes belonging to that transaction.

If you omit the transaction at the service, do not assume independent `save` calls still form an atomic operation for the entire list. An earlier save can finish before a later save hits an error.

The example uses a small dataset. With large volumes, design appropriate chunking, transaction duration, and update strategies rather than extending an unbounded loop.

### 8.2. REQUIRED Usually Joins an Existing Transaction

`@Transactional` uses `REQUIRED` propagation unless configured otherwise. When a compatible transaction already exists, an inner call usually joins that transaction; it does not automatically open a new physical transaction just because another annotation is present.

| Outer caller | Inner method | Interpretation in the same-manager example |
| --- | --- | --- |
| No transaction yet | Query annotated `readOnly = true` | May create a new read transaction |
| Service has an active write transaction | Read query using `REQUIRED` | Joins the existing write transaction |
| Service has an active read transaction | Write method using `REQUIRED` | Does not automatically upgrade the outer transaction to a write transaction |
| Service has an active transaction | Fragment has its own timeout, using `REQUIRED` | Does not automatically change the timeout of the already-started physical transaction |

Joining details, compatibility checks, and other propagation options are described in [Spring Framework 6.2 Transaction Propagation](https://docs.spring.io/spring-framework/reference/6.2/data-access/transaction/declarative/tx-propagation.html).

A mistake-prone example:

~~~java
@Transactional(readOnly = true)
public void deactivateFromReadFlow(Long id) {
    repository.deactivateById(id);
}
~~~

The write annotation on `deactivateById` is not a switch that changes the mode of the outer transaction. Place an appropriate write boundary for the work instead of expecting an inner method to alter an already-opened transaction.

`REQUIRES_NEW` has different independent semantics and should be chosen based on business requirements. Do not add it just to make a configuration conflict disappear.

### 8.3. readOnly Is Not a Universal Write-Prevention Barrier

The `readOnly` flag can be passed down to the infrastructure as a hint and affect optimization mechanisms. Depending on the backend, configuration, or provider, writing inside a read transaction may be rejected or produce unexpected results.

Applications should separate read and write flows in design. Do not use this flag as an authorization mechanism or a substitute for business validation.

## 9. Conditions That Determine Whether Annotations Take Effect

### 9.1. Transaction Infrastructure Must Be Present

The examples assume the application has a transaction manager for the right resource and has annotation processing enabled for services, either via platform configuration or `@EnableTransactionManagement`.

An annotation sitting in source code is not enough to prove actual calls are intercepted. In standard proxy mode, external calls through the proxy are what matter. For example, a service calling `this.activateAllInactive()` does not automatically trigger new interception for the target method.

This rule must be distinguished from how repository proxies route default methods and fragments; do not apply a conclusion about service self-invocation to every internal repository call path. See [Framework 6.2 Using @Transactional](https://docs.spring.io/spring-framework/reference/6.2/data-access/transaction/declarative/annotations.html).

### 9.2. Check Whether Default Repository Configuration Was Disabled

JPA has an `enableDefaultTransactions` option on `@EnableJpaRepositories`. If the application has disabled it, do not continue relying on the CRUD defaults described for standard configuration.

An example configuration to spot when reading a project:

~~~java
@EnableJpaRepositories(
        basePackageClasses = AccountRepository.class,
        enableDefaultTransactions = false)
~~~

This illustrates an option, not a recommendation to disable defaults for the practical example. When disabled, the application must provide appropriate boundaries elsewhere or declare transactions explicitly. See [EnableJpaRepositories API](https://docs.spring.io/spring-data/jpa/docs/3.5.x/api/org/springframework/data/jpa/repository/config/EnableJpaRepositories.html).

### 9.3. Selecting the Right Manager with Multiple Data Sources

A system may have managers for two persistence units or for JPA and MongoDB. Reconcile the manager used by the repository with the manager on the service.

A declaration like `@Transactional("accountsTransactionManager")` selects a manager by name/qualifier. It does not automatically turn two backends into a distributed transaction.

If two repositories belong to different resources, clearly determine the scope of atomicity the infrastructure actually supports.

### 9.4. Rollback Rules Are Also Part of Configuration

Without rollback customization, the standard default is rollback on `RuntimeException` or `Error`, while checked exceptions do not automatically follow the same rule.

When business logic requires checked exceptions to also trigger rollback, declare `rollbackFor` with the appropriate exception type. Consider the application's global configuration as well, not just an annotation on a single method.

An error caught and ignored before exiting the boundary must also be analyzed separately. Do not use "the method has a transaction" to infer that every error branch rolls back the same way.

## 10. Limits When Switching to Another Storage Module

| Module or model | What to reconcile |
| --- | --- |
| Spring Data JPA | Base repository, persistence context, transaction manager, and query configuration |
| Spring Data JDBC | JDBC CRUD and query method defaults; do not assume JPA dirty checking |
| Spring Data MongoDB | MongoDB deployment's transaction capability, sessions, and corresponding manager |
| Reactive repositories | Reactive transaction manager and execution scope within the reactive pipeline |
| Fragment calling external resources | Whether that resource participates in the selected transaction |

Spring Data JDBC also has its own documentation on CRUD defaults and configuring query transactions. Surface similarities with JPA do not make the two persistence models identical. See [Spring Data JDBC 3.5 Transactionality](https://docs.spring.io/spring-data/relational/reference/3.5/jdbc/transactions.html).

With MongoDB, appropriate transaction/session configuration is required; having a session also does not mean every operation is in a multi-document transaction. See [Spring Data MongoDB 4.5 Sessions & Transactions](https://docs.spring.io/spring-data/mongodb/reference/4.5/mongodb/client-session-transactions.html).

In a reactive model, do not carry thread-bound JPA transaction assumptions directly onto the pipeline. Identify the manager and execution scope appropriate to the backend in use.

For auditing or domain callbacks, check the actual execution path. A bulk update in a fragment, a `save` call, and a read query may go through different callbacks even when invoked from the same repository.

## 11. Practice Observing Real Configuration

Use a small dataset with a few active and inactive accounts. Call through Spring beans from an external caller; avoid creating repositories or services with `new`.

| Scenario | What to observe |
| --- | --- |
| Calling `findById` directly | CRUD path and default transaction in JPA |
| Calling an annotated read query | Read transaction established when no outer transaction exists |
| Calling `activateIfPresent` | Boundary enclosing both lookup and save |
| Calling `renameInactive` | Fragment composed properly and using the managed JPA resource |
| Calling `activateAllInactive` | Reads/saves participating together in the service's unit of work |
| Triggering a runtime error during writes | Data state after the service boundary exits |
| Calling a write from a read-only service | Do not assume the repository method changes the outer mode |
| Using `deactivateById` after loading an entity | Impact of flush/clear on the persistence context |
| Disabling default transactions in a test config | Distinction between base repository defaults and explicit declarations |

You can enable transaction and SQL logging in a learning environment, then correlate begin/commit/rollback timing with the final data. Seeing a SQL UPDATE statement does not by itself prove the transaction committed.

If observing via integration tests that wrap the entire test in a transaction, that transaction can mask whether the repository opens a transaction on its own. When you need to evaluate individual boundaries, design callers and verification reads so they do not inadvertently share an outer transaction.

Additionally, a successful rollback does not prove all concurrent updates are handled. Contention still requires constraints, versions, locking, or isolation according to actual requirements.

## 12. Common Mistakes and How to Fix Your Reasoning

| Claim or symptom | What to inspect |
| --- | --- |
| "Every method in CrudRepository has the same transaction" | Distinguish the Commons API from the module's implementation |
| "A method named find is automatically read-only" | Check whether it is inherited CRUD or a new query method |
| "Having @Query means it already has a transaction" | Separate query definition from transaction metadata |
| "@Modifying is enough for UPDATE" | Check for a write transaction on the method or caller |
| "Adding timeout keeps the old readOnly setting" | Declare all attributes you want to keep explicitly |
| "Each save has a transaction so the whole loop is atomic" | Define a boundary enclosing the entire unit of work |
| "readOnly guarantees writes are impossible" | Check how the manager, provider, and backend handle it |
| "A fragment named save behaves like the standard implementation" | Check which implementation is routed to and its configuration |
| "An annotation on a service is guaranteed to take effect" | Check bean management, proxy, call path, and manager |
| "Once flush finishes, it has committed" | Distinguish persistence context synchronization from transaction completion |
| "One @Transactional covers every backend" | Check resources and the manager's coordination capabilities |

When reading a repository, determine each method's implementation, the applied metadata, and the transaction enclosing the call. When designing work composed of multiple operations, place a boundary wide enough to protect that work, then verify it against the capabilities of the storage module in use.
