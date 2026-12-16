# `@DirtiesContext` and When a Context Needs Resetting

> **Chapter:** Spring TestContext  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Context:** Designing integration tests that verify real interactions across API, service, database, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for stable CI suites.

## Learning Objectives

After this lesson, you will be able to:

1. Explain how the **Spring TestContext Framework** caches and reuses **ApplicationContext** instances across tests.
2. Understand what **@DirtiesContext** does and choose **methodMode**, **classMode**, and **hierarchyMode** appropriately.
3. Distinguish **resetting the Spring context** from **transaction rollbacks**, **fixture deletion**, **mock resets**, **restarting Testcontainers**, and **cleaning Kafka messages**.
4. Identify cases where a context is genuinely mutated or holds state that cannot be isolated more lightly.
5. Design JUnit/Spring integration tests with real dependencies, compatible context/container lifecycles, and CI-appropriate performance and stability.

## 1. The Problem: Contexts Are Reused, Yet Test State Can Change

An integration test with **@SpringBootTest** often loads configuration, creates beans, initializes a datasource, runs application startup hooks, and sets up components like HTTP controllers, repositories, or message listeners. That work is significantly slower than plain unit tests.

Accordingly, Spring TestContext **caches ApplicationContext** instances: tests with equivalent configurations can reuse an existing context instead of booting the entire application per test method.

Caching improves speed, yet raises a critical question:

> **If one test mutates a singleton bean, dynamic configuration, or internal context component, will subsequent tests reusing that context still run against the right initial state?**

Consider a Spring bean holding an in-memory flag:

~~~java
@Component
class LocalFeatureSwitch {
    private boolean enabled;

    void enable() {
        enabled = true;
    }

    boolean isEnabled() {
        return enabled;
    }
}
~~~

If test A calls **enable()**, and test B receives the **same bean instance** from the context cache, B sees **enabled=true** instead of the default **false**. Running alone, B passes; running alongside A, B fails. This is **in-context state leakage**.

However, not every shared-data failure is a context failure. If test A inserts a row into real PostgreSQL without cleaning up, reloading the ApplicationContext **will not delete that row**. Identify accurately **which resource is dirty** before reaching for **@DirtiesContext**.

## 2. How Does ApplicationContext Caching Work?

### 2.1. Cached by Configuration, Not Simply by Test Name

TestContext uses a **context configuration key** to decide whether an existing ApplicationContext can be reused. Contributing factors include:

- Loaded configuration locations/classes, context loaders, and initializers.
- **@SpringBootTest**, **@ContextConfiguration**, and context hierarchy setup.
- **@ActiveProfiles**, test property sources, and properties declared directly on test annotations.
- Context customizers, such as bean override/mock configs and dynamic property mechanisms.
- Parent context configuration in hierarchical setups.

Two tests in separate classes **can share one context** if their keys match. Conversely, differing profiles, properties, or bean setups create separate cache entries even for the same application.

Note: the cache is managed within **Spring TestContext execution in the same JVM test process**. If Gradle forks a new JVM test worker, the old JVM's cache is not shared with the new JVM; similarly, there is no shared Spring cache across two independent CI jobs.

~~~mermaid
flowchart TD
    T1[Test class A] --> K[Context cache key]
    T2[Test class B with equivalent config] --> K
    T3[Test class C with different profile] --> K2[Different context cache key]
    K --> C1[Cached ApplicationContext 1]
    K2 --> C2[Cached ApplicationContext 2]
    C1 --> B[Singleton beans / datasource / listeners]
    B --> DB[(Real PostgreSQL)]
    B --> MQ[(Real Kafka if present)]
~~~

Caching exists to save startup time. It is not responsible for snapshotting and restoring every singleton's state between methods.

### 2.2. What Can Persist After a Test?

| State | Where does it usually live? | Can context reuse affect it? |
|---|---|---|
| Mutable field of a singleton bean | Inside ApplicationContext | **Yes**: the bean instance can be reused |
| Cache inside a bean or local in-memory repository | Inside app/test context | **Yes**, if state resides in a reused bean |
| Programmatically registered or modified bean/listener | In context structure/lifecycle | **Yes**, consider resetting the context |
| Committed PostgreSQL records | Database outside context | **Do not disappear automatically** on context reload |
| Published Kafka messages | Broker outside context | **Do not disappear automatically** on context reload |
| Written Redis keys | Redis outside context | **Do not disappear automatically** on context reload |
| JVM static fields or environment variables | Outside ApplicationContext | **Not reset** merely by @DirtiesContext |
| Spring-managed test transactions | Test transaction | Typically rolled back per config, independent of @DirtiesContext |
| Mocks or spies in context | Bean overrides or test infra | Must understand separate mock-reset mechanisms and bean lifecycles |

**Conclusion:** **ApplicationContext** is one specific resource scope. Do not use a context-replacement tool to fix a problem that actually lives in a database, broker, or JVM-wide static singleton.

## 3. What Does `@DirtiesContext` Actually Do?

**@DirtiesContext** is a Spring TestContext annotation that marks the ApplicationContext used by a test as **"dirty"**. At the point specified by the annotation, the framework removes that context from the cache and **closes** it. The next time that configuration is needed, Spring must create a new ApplicationContext.

This can:

- Destroy Spring beans whose lifecycles are tied to the context and construct fresh instances on the next load.
- Recreate singleton beans whose state was modified by an earlier test.
- Reinitialize wiring/configuration when a test altered internal context structure or state.
- Reduce the risk of one test reusing beans/contexts mutated by another.

However, it does **not automatically**:

- Roll back transactions committed by a separate HTTP server or Kafka consumer.
- Truncate databases, clear Kafka topics/messages, delete Redis keys, or reset external sandboxes.
- Start/stop Testcontainers in a way that guarantees a clean database.
- Reset static fields, global clocks, system properties, or files modified by tests.
- Make parallel tests safe while another test is still using a context marked dirty.

**The cost:** evicted contexts must reboot on next use. With full Spring Boot, migrations, web context, security, Kafka listeners, and many beans, that cost can be substantial. Therefore, **@DirtiesContext is a selective isolation tool**, not a default setting for every integration test.

## 4. Modes of `@DirtiesContext`

Spring provides two primary timing scopes: per **test method** and per **test class**.

### 4.1. `methodMode`: Before or After Method

| Syntax | Timing | Appropriate scenario |
|---|---|---|
| **@DirtiesContext(methodMode = BEFORE_METHOD)** | Before the annotated test method | The test requires starting with a fresh context because prior cached state is untrusted |
| **@DirtiesContext(methodMode = AFTER_METHOD)** | After the annotated test method | That method itself dirties the context; subsequent tests must not inherit its state |
| **@DirtiesContext** on method, omitting mode | Defaults to **AFTER_METHOD** | Test mutates context state and wants eviction afterward |

Example:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.test.annotation.DirtiesContext;

@Test
@DirtiesContext(methodMode =
        DirtiesContext.MethodMode.AFTER_METHOD)
void changesSingletonState() {
    // This test intentionally mutates a bean in the context.
    // Afterward, the context is marked dirty.
}
~~~

**BEFORE_METHOD** is especially handy when a method requires a fresh context from scratch (e.g., startup/lifecycle tests), though it is no substitute for identifying **which test dirtied** the context earlier. Whenever the mutating test is known, placing **AFTER_METHOD** directly on that test is usually clearer.

### 4.2. `classMode`: Before/After Class, or Around Each Method

| ClassMode | Meaning | Reference scenario |
|---|---|---|
| **BEFORE_CLASS** | Marks context dirty before running the test class | The entire class must begin with a fresh context |
| **AFTER_CLASS** | Marks context dirty after the whole class completes | The class uses/mutates a context subsequent classes must not reuse |
| **BEFORE_EACH_TEST_METHOD** | Marks dirty before each method in the class | Every method needs a fresh context at start |
| **AFTER_EACH_TEST_METHOD** | Marks dirty after each method in the class | Every method may alter context state |

When placed on a class without specifying **classMode**, the default is **AFTER_CLASS**.

~~~java
import org.springframework.test.annotation.DirtiesContext;

@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS
)
class IntegrationTestsUsingClassScopedContainer {
    // Some test classes need to release the context when the class ends.
}
~~~

Comparing two easily confused options:

- **AFTER_CLASS**: methods inside the same class **can share a context**; it is evicted only after the entire class completes.
- **AFTER_EACH_TEST_METHOD**: the context is evicted **after each method**, forcing subsequent methods to reinitialize contexts.

If methods in the same class mutate a singleton bean and expect its initial default, **AFTER_CLASS does not protect them from interfering with each other inside the class**. In that case, prefer explicit bean/fixture resets or use **AFTER_METHOD/AFTER_EACH_TEST_METHOD** if the whole context must reset.

### 4.3. Choosing Timing by Dirtying Source

~~~mermaid
flowchart TD
    A[Test or class has state issue] --> B{Does state live in Spring context?}
    B -->|No| C[Clean DB/broker/static/fixtures at the right resource]
    B -->|Yes| D{Can the specific bean be reset reliably?}
    D -->|Yes| E[Reset bean/fixture, no context eviction needed]
    D -->|No| F{Does one method or whole class alter context?}
    F -->|One method| G[AFTER_METHOD; or BEFORE_METHOD when clean start needed]
    F -->|Whole class| H[AFTER_CLASS; if methods need isolation: AFTER_EACH]
    G --> I[Review assertions and startup cost]
    H --> I
~~~

Prioritize the **specific root cause** rather than adding annotations by trial and error just to reduce red builds.

## 5. JUnit Example: Singleton Mutated Between Methods

This is a **self-contained test illustrating context mechanics**, assuming a Spring Boot project with JUnit Jupiter and Spring Boot Test. The **LocalSwitch** bean exists only in test configuration, not as a production API. The goal is observing why a context needs resetting when a singleton bean changes state.

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.test.annotation.DirtiesContext;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest
class SingletonContextIsolationTest {

    static final class LocalSwitch {
        private final AtomicBoolean enabled = new AtomicBoolean(false);

        boolean isEnabled() {
            return enabled.get();
        }

        void enable() {
            enabled.set(true);
        }
    }

    @TestConfiguration
    static class TestBeans {
        @Bean
        LocalSwitch localSwitch() {
            return new LocalSwitch();
        }
    }

    @Autowired LocalSwitch localSwitch;

    @Test
    @DirtiesContext(
        methodMode = DirtiesContext.MethodMode.AFTER_METHOD
    )
    void enablingLocalSwitchDirtiesContext() {
        assertFalse(localSwitch.isEnabled());
        localSwitch.enable();
        assertTrue(localSwitch.isEnabled());
        // Context is marked dirty after the method.
    }

    @Test
    void defaultSwitchMustBeOff() {
        assertFalse(localSwitch.isEnabled());
    }
}
~~~

**Interpreting the results:**

1. **LocalSwitch** is a Spring-managed singleton bean with initial state **false**.
2. Test **enablingLocalSwitchDirtiesContext** intentionally flips the bean to **true**.
3. **AFTER_METHOD** makes Spring evict the context from cache when that test ends.
4. Test **defaultSwitchMustBeOff** receives a fresh context instance when needed, so it never inherits **true** from the prior method.

The example does not depend on fixed test order: if the default-check method runs first, it sees the untouched state; if it runs afterward, the dirtying method was marked so its context is not reused.

**Do not over-interpret:** under **parallel execution**, if two tests share the same context concurrently, one method may observe mutations while the other is mid-run. **@DirtiesContext is not a synchronization primitive or lock** protecting a singleton used simultaneously by two tests. When intentionally mutating shared beans, avoid running those tests in parallel on the same state or isolate them properly.

### Preferred Alternative for Simple State

For a bean with a clean reset method, `@DirtiesContext` may be unnecessary:

~~~java
@AfterEach
void resetLocalSwitch() {
    localSwitch.disable();
}
~~~

This is an illustrative pattern: compiling requires adding a **disable()** method to the bean and importing **@AfterEach**. This approach is usually far faster than reloading the entire Spring context. Apply it only when **all** mutated state can be reset without unexpected callbacks or lifecycle side effects.

## 6. PostgreSQL Integration Test Example: Context and Database Have Different Lifecycles

A classic failure arises when a test class uses a **static @Container** scoped to the JUnit class lifecycle, while Spring TestContext **can cache ApplicationContext across multiple test classes**.

### 6.1. Connection-Details Leakage Scenario

Suppose:

1. Test class A starts PostgreSQL container **DB-A** and supplies its JDBC URL via **@DynamicPropertySource**.
2. Spring creates an ApplicationContext whose datasource points to **DB-A**; once class A finishes, JUnit/Testcontainers stops DB-A.
3. Test class B has an equivalent context configuration; Spring reuses the cached ApplicationContext whose datasource still points to the stopped **DB-A**.
4. Class B starts **DB-B**, yet the context cache does not rebuild merely because the **value** returned by the JDBC URL supplier changed.

The result can be **connection refused**, migrations/fixtures running against the wrong datasource, or tests passing individually while failing in the full suite.

**Preferred approach:** align container and context lifecycles so containers backing datasources stay alive at least as long as the context using them. For instance, use a shared container started and managed at a scope matching the test classes sharing the cache, while still isolating fixtures inside the database.

If the context must remain tied to a per-class container, mark it dirty after the class, provided all classes of that style are designed consistently:

~~~java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS
)
class ReservationWithClassScopedDatabaseIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    // Real tests need @Autowired controller/repository/JdbcTemplate,
    // per-method fixtures, and assertions on PostgreSQL data.
}
~~~

This snippet is a **configuration skeleton**, not a complete integration test with assertions. **AFTER_CLASS** prevents this class's context from lingering in cache after the class ends before subsequent classes reuse the config. This carries reload overhead; avoid applying it indiscriminately when a shared container has the right lifecycle and the context is safe to reuse.

### 6.2. Nuance of `@DynamicPropertySource`

**@DynamicPropertySource** provides suppliers for properties (such as **spring.datasource.url**). Caching inspects context configuration and customizers; never assume Spring detects **every runtime change** in values returned by suppliers.

This matters especially when multiple test classes **extend a base test class** declaring the same **@DynamicPropertySource** method, while suppliers point to different containers per subclass. Subclasses with equivalent cache keys can reuse the context even when actual endpoints differ.

Approaches:

- Share a container whose lifecycle aligns with the cached context.
- Make configurations clearly distinct across test groups when they genuinely need separate contexts.
- Use **@DirtiesContext** deliberately to force matching contexts to reload; when placed on subclasses with varying dynamic properties, control before/after class timing carefully.
- Consider connection-details integrations like **@ServiceConnection** in supporting Spring Boot versions, while still managing container/context lifecycles consistently.

**@DirtiesContext does not restart or reset containers**. Once a new context boots, if its datasource still points to a dead container, connection failures persist. Thus, this annotation cannot substitute for sound lifecycle design.

## 7. When to Use and When Not to Use `@DirtiesContext`

### 7.1. Cases with a Clear Rationale

**Case A — Test mutates singleton state with no reliable reset mechanism.** For example, a bean holding an internal registry or scheduler is deeply modified and hard to restore cleanly via cleanup. Mark **AFTER_METHOD** on the mutating test.

**Case B — Test alters context structure or lifecycle.** For instance, a test directly manipulates registries, closes/alters context-managed components, or intentionally leaves the context unsafe for reuse. Evict the context after the test.

**Case C — Need to prove fresh context initialization.** A test checks startup, initialization, or bean creation occurring only when a new ApplicationContext loads. **BEFORE_METHOD** or **BEFORE_CLASS** establishes a fresh-context precondition, though external data and environment must still be clean.

**Case D — Context binds to dependencies shorter-lived than the cache.** For example, integration classes use per-class containers whose connection details become invalid afterward. Use **AFTER_CLASS**, while improving lifecycles so contexts never point to stopped dependencies.

**Case E — Subclasses inherit dynamic configuration requiring genuinely distinct runtime values.** When the Spring cache cannot distinguish runtime shifts, targeted dirtying forces context reload. Better yet, design explicit context configurations and avoid silently mutating static state.

### 7.2. Cases Where It Should Generally Not Be Used

| Problem | Why @DirtiesContext is the wrong fix | Preferred approach |
|---|---|---|
| Test inserts reservation without deleting it | Database lives outside the Spring context | Clean up by test ID, separate schema/database, appropriate transactions |
| Kafka consumer re-receives old messages | Broker, group offsets, and messages live outside context | Unique topics/groups/namespaces, consumer readiness, dedup and cleanup |
| Mock misconfigured between tests | Mock/test-double state has its own reset mechanism | Use framework reset hooks or test-scoped mocks |
| Test mutates System properties or mutable static fields | Static/global state lives outside Spring context | Restore precisely in `finally`/`@AfterEach`; remove mutable globals |
| Spring context loads slowly | Evicting cache causes even more reloads | Reduce config variants, use slices/smaller contexts where suitable |
| Test fails due to missing migration | A fresh context still has wrong config/schema | Fix migrations, datasource, and startup order |
| Tests race on the same DB row | A fresh context does not add business locks | Isolated data, real locking/transactions, and proper concurrency tests |
| Partner HTTP service returns 500 | Dependency/contract or environment issue | Contract tests, sandboxes, logs, and real service health |

**Pragmatic rule:** if a test only changed **data** in PostgreSQL or Kafka, clean **the data**. Only consider resetting the **context** when the test altered **the context or singleton beans** beyond safe reuse.

## 8. `@DirtiesContext` and Spring TestContext Transactions

Spring TestContext provides **test-managed transactions** (typically via **@Transactional**) that can roll back database operations after a test. That differs from `@DirtiesContext`:

| Aspect | `@Transactional` in tests | `@DirtiesContext` |
|---|---|---|
| Primary target | Test-framework-managed transaction | `ApplicationContext` in the test context cache |
| Typical effect | Rolls back data within the matching transaction | Closes and evicts context from cache, reloading when needed |
| Effect on singleton bean state | None by default | Fresh bean instances when the new context loads |
| Effect on DB commits from another server/process | Does not automatically roll back | Does not automatically roll back |
| Effect on published Kafka messages | Does not automatically retract | Does not automatically retract |
| Main cost | Transaction setup and database work | Restarting Spring context/beans/config |

Consider a stock-reservation flow:

1. Controller receives **POST /v1/reservations**.
2. Service decrements stock in PostgreSQL.
3. Service inserts reservation and commits.
4. An event may be published via Kafka or transactional outbox.

If an integration test verifies **real commits**, putting **@Transactional** on the test method may cause same-thread calls to join the test transaction and roll back afterward. Assertions might observe temporary state without proving an **independent commit**.

With **@SpringBootTest(webEnvironment = RANDOM_PORT)**, requests run on a server thread/transaction separate from the test client; rolling back the test transaction does not undo server commits. With Kafka consumers, async effects have their own transactions and commit timing.

Therefore, when verifying real API, service, database, and messaging behavior, define **transaction boundaries** and assert on matching committed state. `@DirtiesContext` neither rolls back transactions nor cleans up cross-dependency side effects.

### 8.1. Example of Choosing the Right Cleanup

**Scenario:** a test sends a reservation request successfully, sees one reservation in PostgreSQL, and the next method hits a duplicate key from reusing the same `orderId`.

**Cause:** fixtures/DB were not cleaned up or tests shared business keys. **Not** a dirty singleton. Fix:

~~~java
@BeforeEach
void setup() {
    // Use orderId and sku independent of other tests.
    jdbc.update(
        "insert into stock(sku, available) values (?, ?)",
        sku, 3
    );
}

@AfterEach
void cleanup() {
    // Delete test-created data in foreign-key order.
    jdbc.update(
        "delete from reservations where order_id = ?",
        orderId
    );
    jdbc.update("delete from stock where sku = ?", sku);
}
~~~

This is an abbreviated illustrative snippet assuming **jdbc**, **orderId**, and **sku** are declared and match the schema. Never add `@DirtiesContext` merely to mask cleanup bugs. If tests also produce outbox/inbox rows, multi-table records, or async events, extend cleanup to cover those resources too.

### 8.2. Can `@Sql` or Automated Cleanup Replace `@DirtiesContext`?

**@Sql** runs setup/cleanup scripts at designated test phases; **@BeforeEach/@AfterEach** can drive fixture stores, or per-run schemas/databases can be reset. These manage **data state**, not reinitializing singleton beans.

Match the tool to the goal:

- Data needs seeding/cleaning → fixture setup/cleanup, **@Sql**, or dedicated DB.
- Stateful bean needs resetting → call reliable reset method, scope the bean appropriately, or use **@DirtiesContext** if truly necessary.
- Out-of-process dependencies → clean up via API/broker/schema or reset test-owned environments.

## 9. Context Hierarchy: `hierarchyMode` and Reset Scope

Some systems use **@ContextHierarchy**, with a shared parent context and child contexts for web layers or individual modules.

~~~mermaid
flowchart TD
    P[Parent ApplicationContext: shared services] --> C1[Child context A: web layer]
    P --> C2[Child context B: admin layer]
    T[Test mutates child A] --> C1
~~~

Here, the question is not only **when** to evict a context from cache, but also **which levels** in the hierarchy to evict.

Two options:

| HierarchyMode | General meaning | Considerations |
|---|---|---|
| **EXHAUSTIVE** (default) | Evicts hierarchies sharing a common ancestor context per Spring TestContext's algorithm | Safer if parent/shared state also changed, though it can force multiple contexts to rebuild |
| **CURRENT_LEVEL** | Evicts only the current-level context rather than traversing shared ancestors | Reduces cache churn when parent/shared context is guaranteed untouched |

Configuration example:

~~~java
import org.springframework.test.annotation.DirtiesContext;

@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS,
    hierarchyMode = DirtiesContext.HierarchyMode.CURRENT_LEVEL
)
class ChildWebContextTest {
    // Use only when mutations are genuinely confined to this child level.
}
~~~

This illustrates annotation usage; real context hierarchies must be configured in your project's test setup. **CURRENT_LEVEL** is conditional: if a test mutated a singleton bean in the **parent**, resetting only the child leaves dirty state affecting other children.

**EXHAUSTIVE** is the default to handle shared-ancestor hierarchies safely, despite higher context-rebuild costs. Never pick `CURRENT_LEVEL` purely because startup feels slow without knowing which level actually holds dirty state.

## 10. Context Caching and CI Performance

### 10.1. Cost of Context Eviction

A Spring Boot integration context may include:

- Configuration/component scanning and auto-configuration condition evaluation.
- Creating datasources and connection pools.
- Initializing Hibernate/JPA, repositories, and validators.
- Starting the web layer, security filters, and related beans.
- Activating listeners, schedulers, caches, or integration infrastructure when configured.
- Running application startup logic; database migrations may also verify/re-run depending on config.

If **@DirtiesContext(AFTER_EACH_TEST_METHOD)** sits on a class with dozens of methods, the application reboots repeatedly. This **slows CI** and increases contention on CPU, RAM, containers, and DB connections.

Use **AFTER_CLASS** when eviction is needed only after a group, or **AFTER_METHOD** strictly on the mutating method. When state can be explicitly reset in **@AfterEach**, prefer doing so.

### 10.2. Avoid Creating Unnecessary Cache Keys

Even without `@DirtiesContext`, differently configured tests cannot share contexts:

- Each class sets **@SpringBootTest(properties=...)** to a different value.
- Each class adds different bean overrides/mocks.
- Each class picks its own profile despite equivalent test goals.
- Classes use different initializers or dynamic properties.

Standardizing **profiles and configs per test group** improves context reuse, provided you **never alter configuration in ways that compromise test fidelity** just to save runtime.

### 10.3. Cache Logs for Pinpointing Slowdowns

In test-specific logging config, enable DEBUG for:

~~~properties
logging.level.org.springframework.test.context.cache=DEBUG
~~~

Then inspect **cache hit**, **cache miss**, created context counts, and eviction/close events. Statistics distinguish:

- Contexts rebuilt because test configurations differed.
- Contexts rebuilt because a method/class marked them dirty.
- Contexts evicted by cache limits or JVM test worker lifecycle shifts.

Do not assume every slow Spring boot is caused by `@DirtiesContext`. If Gradle forks multiple JVMs or the pipeline runs each class in a separate process, cross-process cache sharing disappears anyway.

## 11. Organizing Tests to Prevent `@DirtiesContext` Chain Reactions

### 11.1. Avoid Running Parallel Tests Against a Mutated Context

The Spring TestContext cache can be accessed by multiple test classes in the same process. If one test marks a context dirty while another test is actively using it, the other test risks running against a closing context or torn-down resources.

For tests intentionally mutating context/singletons:

- Avoid running them in parallel with tests sharing that context unless isolation is guaranteed.
- Separate them into their own suite or run that group sequentially when necessary.
- Prefer genuinely distinct configurations creating separate contexts if tests need total isolation.
- Never treat `@DirtiesContext` as a lock or synchronization primitive between test threads.

### 11.2. Use Proper Beans Instead of Static State

If tests frequently dirty contexts simply because a singleton holds a variable, revisit the design:

- Does that state genuinely need to be singleton-scoped?
- Can state be scoped per request, tenant, or transaction instead of shared memory?
- Can a cleanly resettable test double be used solely for that test case?
- Can data be seeded per test from fixtures instead of keeping mutable caches in services?

A suite that constantly reboots the entire Spring context often signals **hidden state** in application architecture or test setup that needs clarification.

### 11.3. Do Not Turn Context Resets into a Fix for Flaky Tests

Symptoms to investigate:

| Symptom | Check before reaching for `@DirtiesContext` |
|---|---|
| Class A before B makes B fail | Was a singleton bean mutated, or are DB fixtures left over? |
| Passes alone, full suite throws connection refused | Did a container stop while the context cache kept its datasource? |
| JUnit rolls back, yet Kafka still has the event | Did the event occur outside the test transaction? |
| Async tests intermittently time out | Consumer readiness, topics/groups, polling, offsets, retries |
| Parallel runs hit duplicate keys | Are business IDs/schemas isolated? |
| Adding `@DirtiesContext` makes tests pass, yet suite drags | Is the annotation masking cleanup or lifecycle bugs? |
| Every class boots a fresh Spring context | Differing cache keys, too many overrides/profiles, or separate processes per test? |

Read logs, locate **where dirty state actually lives**, and apply a right-scoped fix instead of annotating classes en masse.

## 12. Full Integration Scenario: Order, Inventory, and Kafka

Suppose Order Service accepts order creation, writes **Order DB**, calls Inventory or emits **reservation.requested** to Kafka. Inventory consumer reads the event, reserves stock, and writes **Inventory DB**. A cross-system integration test verifies state on both sides.

~~~mermaid
flowchart LR
    T[JUnit Test + Spring context] --> A[Order API]
    A --> OD[(Order PostgreSQL)]
    A --> K[(Kafka)]
    K --> I[Inventory Consumer]
    I --> ID[(Inventory PostgreSQL)]
    T -. Check order .-> OD
    T -. Await eventual state .-> ID
~~~

**Given:** both databases hold isolated fixtures, Kafka topics/groups use matching namespaces, and no duplicate reservation or inbox marker exists for `eventId`. **When:** sending a request to Order API. **Then:** observe Order status and final reservation in Inventory.

Here:

- **@DirtiesContext** concerns only whether **Spring beans/contexts** of the test/app may be reused.
- **Testcontainers** runs real databases and brokers, yet still requires container lifecycle management.
- **Fixture cleanup** must remove test-owned data across Order DB, Inventory DB, inbox/outbox tables, and messaging resources.
- **Transactions** are typically scoped per service; never treat Kafka and two databases as one ACID transaction.
- **Awaitility** or bounded polling verifies eventual state after consumer processing; never substitute fixed **Thread.sleep** for convergence conditions.

If a test fails because the consumer still holds an unprocessed event and writes to the DB after cleanup, **resetting ApplicationContext will not erase that message**. Fix event/consumer lifecycles and isolation. Only if a test fails because a fake policy Spring singleton mutated between cases will **@DirtiesContext** or a bean reset help at the right spot.

### Decision Table for the Example

| Issue in the flow | Affected resource | Primary fix |
|---|---|---|
| Test mutates singleton state in Order context | Spring ApplicationContext | Reset bean or `@DirtiesContext` on the right method/class |
| Inventory DB holds reservation from prior test | PostgreSQL | Clean up by `orderId`/schema or separate database |
| Old Kafka event re-consumed | Kafka/topic/group + consumer state | Unique event IDs, dedup, and offset/topic control |
| Spring datasource points to stopped container | Context cache + container lifecycle | Fix lifecycle, potentially paired with `AFTER_CLASS` |
| Retry deducts stock twice | Business logic/transaction/idempotency | Test behavior with real DB/broker and fix production code |
| Two tests share one global SKU | Fixture data | Dedicated identifiers for independent tests; share only for intentional race tests |

## 13. Common `@DirtiesContext` Mistakes

| Anti-pattern | Consequence | Right alternative |
|---|---|---|
| Putting **@DirtiesContext** on every test class | Destroys context cache, very slow startups | Mark only where context is dirtied, or reset fixtures/beans |
| Using **AFTER_CLASS** when each method dirties a singleton | Later methods in the same class still see prior state | Reset state per method or use `AFTER_EACH` |
| Using **BEFORE_METHOD** to fix stale DB rows | Fresh context still points to database containing old rows | Clean up DB/schemas |
| Expecting annotation to restart Docker containers | Actual container lifecycle is unchanged | Configure Testcontainers lifecycles properly |
| Expecting annotation to purge Kafka messages | Brokers/topics/offsets live outside Spring cache | Use test namespaces, consumer setup, and cleanup |
| Expecting `@DirtiesContext` to reset static fields | Statics live outside the context | Restore globals in `finally` or remove mutable statics |
| Using **CURRENT_LEVEL** when parent singletons changed | Parent context remains dirty | Choose `EXHAUSTIVE` or redesign state |
| Running dirtying test in parallel with context-sharing tests | Can close an active context mid-test | Isolate or run dependent groups sequentially |
| Using `@DirtiesContext` instead of fixing broken migrations | Fresh context still fails schema initialization | Fix migrations and test datasources |
| Ignoring context reload cost in CI | Slow/flaky runs under resource pressure | Measure cache hits/misses and optimize root cause |

## 14. Practice Exercises

### Exercise A — Picking the Right Reset Scope

For each scenario, pick **@DirtiesContext**, **fixture cleanup**, **transaction rollback**, **container lifecycle**, or a combination:

1. Test A calls **featureFlagBean.enable()**; Test B reuses the context and expects default **false**.
2. A test creates a reservation in PostgreSQL, and the next test hits a **duplicate key**.
3. Class A finishes and its static PostgreSQL Testcontainer stops; Class B shares an equivalent Spring cache config and hits **connection refused**.
4. A test publishes a Kafka event, rolls back the DB test transaction, and the consumer still processes the event.
5. Two integration tests share **SKU-TEST** and contend for stock in parallel.

**Answer hints:** (1) reset the bean, or `AFTER_METHOD` if no reliable reset exists; (2) DB cleanup, appropriate transactions, or separate databases; (3) align context/container lifecycles, where `AFTER_CLASS` may help; (4) handle message/consumer and transaction boundaries, not just the context; (5) isolate business keys/namespaces unless testing intentional races.

### Exercise B — Fixing the Wrong Mode

Suppose a test class has two methods:

~~~java
@SpringBootTest
@DirtiesContext(classMode =
        DirtiesContext.ClassMode.AFTER_CLASS)
class StatefulSwitchIT {
    @Test void modifiesSingleton() {
        // Mutates singleton away from default state.
    }

    @Test void assumesDefaultState() {
        // Expects singleton in default state.
    }
}
~~~

Explain why **AFTER_CLASS** is insufficient to keep the two methods independent when run in the same class. Propose one fix using **AFTER_METHOD** on the mutating method and one fix resetting state in **@AfterEach**. Compare the benefits and costs of each approach.

### Exercise C — Investigating Spring Context Caching in CI

A project has 60 integration test classes. Run individually, every test passes; in the full suite, stopped-datasource errors appear, and Spring Boot startups spike after a developer adds `@DirtiesContext` to the base test class.

Design an investigation plan:

1. Enable DEBUG for **org.springframework.test.context.cache** and inspect cache hits/misses.
2. Check lifecycles of **static @Container** instances vs. the context cache across classes.
3. Verify which classes inherit **@DirtiesContext** and with which mode.
4. Separate contexts genuinely needing reloads from database/fixture state needing cleanup.
5. Propose a matching container lifecycle and retain the annotation only where contexts truly cannot be reused.

**Acceptance criteria:** do not just say "use `@DirtiesContext` to make tests pass"—identify **which context or dependency was dirtied**, its root cause, and its impact on CI duration.

## 15. Code Review Checklist

- [ ] Identified whether the mutated state resides inside **Spring ApplicationContext** or an external resource.
- [ ] Understands that context caching shares contexts across equivalently configured test classes.
- [ ] Does not use `@DirtiesContext` to mask PostgreSQL/Kafka fixture leaks, transaction issues, or static/global state bugs.
- [ ] When a method intentionally dirties the context, considers **AFTER_METHOD** or an explicit bean reset.
- [ ] When an entire class prevents other classes from reusing the context, weighs **AFTER_CLASS** and startup cost.
- [ ] When every method requires a fresh context, considers **BEFORE_EACH/AFTER_EACH** rather than only `AFTER_CLASS`.
- [ ] When using **BEFORE_METHOD/BEFORE_CLASS**, documents why a fresh context is required immediately prior to execution.
- [ ] With **@ContextHierarchy**, checks whether dirty state sits in child or parent before picking `CURRENT_LEVEL`/`EXHAUSTIVE`.
- [ ] Testcontainers lifecycles align with Spring TestContext caching; contexts never retain datasources pointing to stopped containers.
- [ ] Dynamic properties, Spring profiles, and bean overrides do not silently drift outside expected cache keys.
- [ ] Tests with `@DirtiesContext` do not run unsafely in parallel over the same shared context.
- [ ] Fixtures have unique identifiers, with cleanup/transactions scoped to real data and dependencies.
- [ ] Positive/negative integration tests verify **HTTP/events** and **real state**, not just mock bean calls.
- [ ] Context startup/cache-miss costs are measured; the annotation is not placed indiscriminately on base classes.
- [ ] CI reports include logs and correlation/test IDs to separate context failures from data/broker errors.

**Key takeaway:** **@DirtiesContext is a tool instructing Spring TestContext to evict an ApplicationContext from cache and rebuild it when needed**. It is not a universal "reset system" command. Use it only when **the context itself or context-managed beans are no longer safe to reuse**; for PostgreSQL, Kafka, transactions, fixtures, and external resources, choose matching isolation and cleanup mechanisms. Designing proper boundaries keeps integration tests both trustworthy and fast enough for CI.
