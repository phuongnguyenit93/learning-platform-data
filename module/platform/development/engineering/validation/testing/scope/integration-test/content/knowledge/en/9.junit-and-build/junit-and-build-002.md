# Tags and Selection Rules for Integration Test Suites

## 1. Why Do We Need Explicit Test Selection Rules?

In the **JUnit and Build** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, the goal is verifying real interactions across APIs, services, databases, messaging, and external dependencies. JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation help build a stable integration test suite in CI. As the suite grows, the challenge is not only **which tests to write**, but also **when, where, and under what conditions each test runs**.

Suppose a project has:

- Fast unit tests that do not boot a Spring context.
- Integration tests with PostgreSQL Testcontainers verifying schemas, repositories, and transactions.
- Tests with Kafka/Redis verifying publishing, consumption, caching, and state isolation.
- Tests calling a payment partner sandbox that require credentials and may face rate limits.
- Critical integration scenarios that must run on every pull request; other scenarios that are expensive or environment-dependent.

Running **everything** on every commit can make feedback slow and unstable due to external dependencies. Running only unit tests lets Spring wiring errors, migrations, real SQL, protocol issues, and event serialization bugs slip through. You need a grouping policy that can be **read, executed, and verified through CI reports**.

**JUnit 5 `@Tag`** provides metadata to classify tests. **JUnit Platform** performs tag filtering; Gradle, Maven, or CI tools decide which filters apply. Tags **do not** alter test logic, do not start Docker automatically, and do not prove a test actually ran.

> A good policy answers three questions: **Which group does a test belong to? Which job must run that group? Which report proves the selected group executed?**

## 2. Distinguishing Classification, Selection, and Execution Preconditions

These three layers relate to each other without replacing each other:

| Layer | Tools / Information | Question It Answers |
| --- | --- | --- |
| **Classification** | `@Tag("integration")`, `@Tag("db")`, `@Tag("smoke")` | Which type/risk/dependency does this test belong to? |
| **Selection** | JUnit Platform tag expressions; Gradle/Maven test tasks | Which tests will a given run select? |
| **Environment Conditions** | Docker, Testcontainers, secrets, profiles, migrations, fixtures | Do the selected tests have what they need to run reliably? |

```mermaid
flowchart TD
    S["Test set in repository"] --> M["Metadata: JUnit @Tag + test name"]
    M --> P{"Pipeline policy"}
    P --> U["PR: unit + integration smoke"]
    P --> F["Main: full integration in isolated environment"]
    P --> N["Nightly / release: external, resilience, expensive scenarios"]
    U --> E["JUnit Platform executes filter"]
    F --> E
    N --> E
    E --> D["Provision dependencies, fixtures, Docker/credentials"]
    D --> R["JUnit report, executed test count, and failure evidence"]
```

Tags are **intentional labels**, whereas filters are **selection rules**. For example, `@Tag("db")` states that the scenario involves a database; it does not force the test to use real PostgreSQL. Integration scope must be verified from configuration and test behavior, such as using PostgreSQL Testcontainers and reading real DB state.

## 3. Designing a Right-Sized Tag Taxonomy

There is no need to invent dozens of labels upfront. Choose a small set of tags, each with a clear definition and at least one concrete execution decision.

| Suggested Tag | Meaning | What Is It Used to Select? |
| --- | --- | --- |
| `integration` | Verifies communication between real components within a defined scope | Excluded from fast unit tasks; included in integration suites. |
| `smoke` | Represents a critical integration contract that runs fast/reliably under PR conditions | Selects essential integration tests for fast feedback. |
| `db` | Requires a real database where schema/transactions/SQL are part of the check | Routes jobs needing a database and aids diagnostics. |
| `messaging` | Verifies real broker/producer/consumer or message contracts | Selects jobs with a real broker. |
| `cache` | Verifies a real cache backend, TTL, serialization, or invalidation | Selects jobs with Redis or the corresponding backend. |
| `external` | Requires external sandboxes/services not fully controlled by the team | Runs only in jobs with appropriate credentials and environment limits. |
| `slow` | Time/resource cost exceeds the agreed normal suite budget | Deferred to full suites or scheduled runs. |
| `quarantine` | Test currently has intermittent failures being tracked within a fix window | Runs and reports separately; never silently treated as active protection. |

These are **suggested label names**, not a fixed JUnit tag set. Teams may use `postgres`/`kafka` instead of `db`/`messaging` if that makes job selection clearer. Publish a concise tag dictionary, stay consistent, and avoid synonymous names like `it`, `integration-test`, and `integrationTest` without good reason.

### 3.1. Do Not Mix All Criteria into One Label

`@Tag("slowKafkaDbProductionOnly")` mixes speed, technology, and environment into one label. That label is hard to reuse in selection policies. Split into `integration`, `messaging`, `slow`, or `external` along dimensions that are genuinely useful.

Conversely, you do not have to attach every conceivable label. If no job filters by `repository`, `service`, or `controller`, those labels easily become maintenance overhead. For a small suite, just `integration` and `smoke` may suffice.

### 3.2. Keep Tags Aligned with **Actual Scope** Rather Than Class Names

A `@SpringBootTest` using `@MockitoBean` to mock every adapter does not automatically validate real PostgreSQL or Kafka. Do not attach `db` just because a Spring context is present. Likewise, a `@DataJpaTest` against H2 may test JPA integration with H2, but it provides no compatibility evidence for production PostgreSQL. Tags, names, and scope descriptions must match the dependencies actually exercised.

## 4. Applying `@Tag` at Class and Method Level with JUnit Jupiter

The example below assumes a Spring Boot application has an `orders` table created by migrations and a datasource configured via Testcontainers. The test focuses on verifying a real write/read operation in PostgreSQL; it illustrates how tags are applied rather than covering every business condition.

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Tag;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@SpringBootTest
@Testcontainers
@Tag("integration")
@Tag("db")
class OrderPersistenceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    JdbcTemplate jdbc;

    @Test
    @Tag("smoke")
    void storesOnePendingOrder() {
        String requestId = UUID.randomUUID().toString();
        try {
            jdbc.update(
                    "insert into orders(request_id, status) values (?, ?)",
                    requestId, "PENDING"
            );

            String actual = jdbc.queryForObject(
                    "select status from orders where request_id = ?",
                    String.class,
                    requestId
            );

            assertThat(actual).isEqualTo("PENDING");
        } finally {
            jdbc.update(
                    "delete from orders where request_id = ?",
                    requestId
            );
        }
    }

    @Test
    void rejectsDuplicateRequestIdAtDatabaseBoundary() {
        // Requires a unique constraint on the request_id column.
        String requestId = UUID.randomUUID().toString();
        try {
            jdbc.update(
                    "insert into orders(request_id, status) values (?, ?)",
                    requestId, "PENDING"
            );
            assertThatThrownBy(() -> jdbc.update(
                    "insert into orders(request_id, status) values (?, ?)",
                    requestId, "PENDING"
            )).isInstanceOf(DataIntegrityViolationException.class);

            Integer count = jdbc.queryForObject(
                    "select count(*) from orders where request_id = ?",
                    Integer.class,
                    requestId
            );
            assertThat(count).isEqualTo(1);
        } finally {
            jdbc.update(
                    "delete from orders where request_id = ?",
                    requestId
            );
        }
    }
}
```

The example assumes table `orders(request_id, status)` exists with a unique constraint on `request_id`, `@SpringBootTest` loads the context, Docker is running, and the project includes the necessary test dependencies (Spring Boot Test, JDBC, PostgreSQL driver, Testcontainers JUnit Jupiter/PostgreSQL). The first test uses JDBC directly, so it proves the JDBC → PostgreSQL path and **does not yet** prove a controller, service, or JPA adapter executes a use case properly. The second test confirms the database rejects duplicate ID inserts; it does not by itself prove the API returns the contracted error code or message. When testing a use case, invoke the real service/API and assert its side effects.

Effective labels on the first test:

```text
Class:  integration, db
Method: smoke
=> storesOnePendingOrder: integration + db + smoke

Class:  integration, db
Method: (no extra tag)
=> rejectsDuplicateRequestIdAtDatabaseBoundary: integration + db
```

Place `smoke` at the **method** level when only a few scenarios in a class belong to the smoke suite. Putting `@Tag("smoke")` on the whole class causes every test method in the class to be selected by a `smoke` filter, including slow ones or ones unsuitable for PRs.

### 4.1. Custom Meta-Annotations to Avoid Missing Base Tags

If there are many integration tests, a shared annotation helps keep labels consistent:

```java
import org.junit.jupiter.api.Tag;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target({ElementType.TYPE, ElementType.METHOD})
@Retention(RetentionPolicy.RUNTIME)
@Tag("integration")
public @interface IntegrationTest {
}
```

Usage:

```java
@IntegrationTest
@Tag("messaging")
class OrderEventPublisherIT {

    @Test
    @Tag("smoke")
    void publishesOrderCreatedWithCorrectKey() {
        // Publish to a real broker and assert message key/payload.
    }
}
```

`@IntegrationTest` is a **project-defined** annotation. It only adds the `integration` metadata. Test methods still need `@Test` (or another Jupiter test annotation), and broker/Spring fixtures must still be configured as needed. Avoid catchy custom annotations that secretly spin up environments or unexpected mocks hidden from the reader.

## 5. JUnit Platform Tag Filter Expressions

JUnit Platform supports logical expressions to combine tags. Common operators:

- `!`: negates a label/expression.
- `&`: intersection, requiring both.
- `|`: union, accepting either.
- `(...)`: groups terms and clarifies evaluation order.

| Expression | Meaning | Example Selected Tests |
| --- | --- | --- |
| `integration` | All tests carrying the `integration` tag | DB, messaging, cache, integration smoke. |
| `integration & smoke` | Both `integration` and `smoke` | Core scenarios run on PRs. |
| `integration & !external` | Integration tests not needing external services | Isolated integration suite in CI. |
| `integration & (db \| messaging)` | Integration tests involving DB or broker | Job group provisioning DB and/or broker. |
| `integration & !slow & !external` | Integration tests not tagged `slow` or `external` | Fast, self-contained subset. |
| `integration & external` | Integration tests calling external environments | Sandbox contract tests with proper secrets. |
| `integration & quarantine` | Tests marked `quarantine` | Separate failure-tracking job reporting status. |

In Markdown tables, `\|` is escaped so it does not create a new column; the actual expression is `integration & (db | messaging)`.

**Important note:** in the `includeTags("integration", "smoke")` API, multiple arguments act as **OR** acceptance conditions; that syntax does not require each test to have both tags. To select the **intersection** of two labels, pass a single expression: `includeTags("integration & smoke")`.

When a filter specifies both include and exclude, the exclude condition can drop a test even if it matches include. For example, including `integration` while excluding `external` means tests carrying both `integration` and `external` **will not run**. Therefore, inspect filter results carefully in CI and do not treat one "PASS" job as proof that the entire integration suite ran.

### 5.1. What Happens to Untagged Tests?

If a job only uses `includeTags("integration")`, a test missing `integration` will not be selected, even if its class name is `OrderRepositoryIT`. This is why the rule "every integration test must have the base tag" needs code review or automated checks.

Conversely, a test method with `@Tag("smoke")` but **without** `integration` will not be part of `integration & smoke`. Placing the base tag on the class and level tags on specific methods as needed is usually easier to maintain.

A test with multiple tags does not automatically run multiple times within **the same** test plan; however, it may be run again across **different tasks or jobs** if their filters both select it. That is fine as long as costs, data, and reports are intentionally designed.

## 6. Gradle: Separating Unit and Integration Tasks via JUnit Platform

Example using **Gradle Groovy DSL**, JUnit 5, and a shared `test` source set. Each task selects a subset of test classes from the same classpath; there is no need to move files immediately when adopting tags:

```groovy
plugins {
    id 'java'
}

tasks.named('test', Test) {
    useJUnitPlatform {
        excludeTags 'integration'
    }
}

tasks.register('integrationTest', Test) {
    group = 'verification'
    description = 'Run integration tests in isolated dependencies'

    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform {
        includeTags 'integration'
        excludeTags 'external', 'quarantine'
    }
    shouldRunAfter tasks.named('test')
}

tasks.register('integrationSmokeTest', Test) {
    group = 'verification'
    description = 'Run the essential integration smoke scenarios'

    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform {
        includeTags 'integration & smoke'
        excludeTags 'external', 'quarantine'
    }
    shouldRunAfter tasks.named('test')
}
```

This is an **illustrative, adaptable configuration**; real build scripts must declare JUnit Platform/Jupiter dependencies and test libraries. Projects using Kotlin DSL must write the corresponding syntax. Related commands:

```bash
# Unit/non-integration group only:
./gradlew test

# Integration smoke set in isolated environment:
./gradlew integrationSmokeTest

# Integration set (excluding external/quarantine):
./gradlew integrationTest
```

In this sample, `integrationSmokeTest` and `integrationTest` share **the same compiled test classes**, so smoke tests also run again in the full suite. That is not a bug; it is an intentional overlap between the PR gate and the main gate. To optimize cost, you can arrange pipelines so main runs the full suite once instead of running both smoke and full.

**Common pitfall:** `shouldRunAfter` is an **ordering rule when both tasks are scheduled**, not a dependency relationship. If you want `check` to always run integration tests, declare `dependsOn` intentionally:

```groovy
// Only enable when project policy requires full integration as part of check:
tasks.named('check') {
    dependsOn tasks.named('integrationTest')
}
```

When added to `check`, `./gradlew build` can pull in `integrationTest` through the verification lifecycle. Before enabling this, ensure runners have Docker, resources, and proper migrations/fixtures; otherwise a change in the build graph will slow down or break everyday builds due to missing infrastructure.

### 6.1. When Should You Separate an `integrationTest` Source Set?

A dedicated source set is appropriate when you need:

- Integration-only dependencies: Testcontainers, drivers, broker clients.
- Clear path and classpath separation from unit tests.
- Distinct resources/fixtures, timeouts, and reports per group.
- Avoidance of forgetting `@Tag("integration")` across hundreds of test classes.

However, a source set is a **compilation and organization mechanism**; tags remain valuable for selecting `smoke`, `db`, `messaging`, or `external` **inside** the source set. You do not have to use both from day one if the suite is small. With a dedicated source set, configure `testClassesDirs`, `classpath`, and dependencies properly; simply creating a directory does not make Gradle run tests in it.

### 6.2. Do Not Infer Speed from a Label

A `smoke` test can still be slow if each method starts multiple containers or loads huge fixtures. Measure CI duration and flakiness before treating `smoke` as a fast feedback gate. Leverage Spring TestContext caching and appropriate container sharing when helpful, while always isolating data; sharing a container must never turn into test order coupling.

## 7. Maven: Coordinating Surefire and Failsafe to Avoid Duplicates or Gaps

In Maven, two plugins typically handle two distinct stages:

- **Surefire** runs tests during the `test` phase; typically used for unit tests.
- **Failsafe** typically runs integration tests during the `integration-test` phase and checks results during the `verify` phase.

**Tags do not replace class discovery rules.** If Failsafe only picks up `*IT` classes, a class named `PaymentSandboxTest`—even with `@Tag("integration")`—may **not be discovered** in a Failsafe run. Conversely, if Surefire discovery is too broad, integration tests may execute unexpectedly before infrastructure is ready.

Example `pom.xml` showing how to combine **`*IT` class names** and **`integration` tags**:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-surefire-plugin</artifactId>
      <configuration>
        <excludedGroups>integration</excludedGroups>
      </configuration>
    </plugin>

    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-failsafe-plugin</artifactId>
      <executions>
        <execution>
          <goals>
            <goal>integration-test</goal>
            <goal>verify</goal>
          </goals>
        </execution>
      </executions>
      <configuration>
        <includes>
          <include>**/*IT.java</include>
        </includes>
        <groups>integration</groups>
        <excludedGroups>external | quarantine</excludedGroups>
      </configuration>
    </plugin>
  </plugins>
</build>
```

Real projects must **pin Surefire/Failsafe versions compatible with JUnit Platform** in the POM or `pluginManagement`. The snippet omits `<version>` to focus on selection mechanics, so integrate it into a build with plugin version management. If your project uses another naming convention (such as `*IntegrationTest`), update `includes` and verify real discovery.

```bash
# Surefire: unit/non-integration group.
mvn test

# Run full required lifecycle, including Failsafe integration and verify.
mvn verify
```

**Do not stop at `mvn integration-test` to conclude integration passed**, because Failsafe checks/reports failures at the `verify` goal in standard lifecycle setups. `mvn verify` is the right endpoint for this example.

For Maven, check classes that do not match the pattern, untagged tests, per-plugin includes/excludes, and actual executed test counts. When applying both patterns and tags, the result is the **intersection** of both filters: a class must be discovered **and** satisfy the tag filter.

### 7.1. Do Maven and Gradle Need the Same Task/Tag Names?

Task names can vary by build tool, but **taxonomy and policy** should stay unified. For example, both can use `integration`, `smoke`, `db`, and `external`; tasks/jobs decide what to apply:

```text
PR:      integration & smoke & !external & !quarantine
Main:    integration & !external & !quarantine
Nightly: integration & external
Audit:   integration & quarantine
```

This expresses **logical policy**, not directly runnable Maven/Gradle commands. Configure plugins or runners to evaluate those expressions in each environment.

## 8. Designing CI Policy Around Risk and Budget

A practical strategy defines **acceptance conditions** for each pipeline tier rather than creating tags without clear ownership of what runs where.

| Trigger / Tier | Target Test Set | Environment Conditions | Meaning of Green Result |
| --- | --- | --- | --- |
| **Every pull request** | Unit + `integration & smoke & !external` | Docker and DB/broker needed for smoke; isolated fixtures | Core integration flows pass on new changes. |
| **Main branch / pre-merge per policy** | `integration & !external & !quarantine` | Internal environment with baseline PostgreSQL/Kafka/Redis | Team-controlled integration suite is fully exercised. |
| **Nightly or release candidate** | Slow/resilience integration, external dependencies where valid | Larger runners; authorized credentials/sandboxes | Additional evidence for costly/specialized scenarios. |
| **External contract** | `integration & external` | Authorized sandbox; rate limits, credentials | Client communicates properly with provider at run time. |
| **Quarantine monitoring** | `integration & quarantine` | Environment sufficient to reproduce tests | Shows failure/flaky status; **does not** count as an official pass gate. |

These rows are examples for teams to pick an appropriate budget. Never assume `slow` or `external` can be ignored indefinitely. If a payment contract is critical, establish a schedule and pre-release gate commensurate with the risk. A test in nightly is not "less important"; it may simply require environments or resources that PR jobs lack.

### 8.1. Sample Test Selection Flow

```mermaid
flowchart TD
    A["CI triggered"] --> B{"Pipeline type?"}
    B -->|Pull request| C["Unit + integration smoke"]
    B -->|Main/release| D["Full internal integration"]
    B -->|Scheduled/special| E["Separate external / slow / quarantine"]
    C --> F["Provision version-matched dependencies"]
    D --> F
    E --> F
    F --> G["Run JUnit Platform with tag filter"]
    G --> H{"Did tests actually execute?"}
    H -->|No| I["Report discovery/tag error; do not treat as verified"]
    H -->|Yes| J["Analyze pass/fail, save reports and logs"]
```

**Why check selected test counts?** A task returning exit code 0 while discovering zero tests can create a false green feeling in CI. Every critical job should emit discovered/executed counts, skipped counts, active filters, and results; if the smoke set is expected to have tests yet executed count is 0, policy should treat that as a configuration error. You can verify this via JUnit Platform tooling or by inspecting XML/Gradle/Maven reports in a project-appropriate way.

### 8.2. Do Not Confuse Missing Infrastructure with Passing or Failing Tests

If a PR job lacks access to a payment sandbox, select `!external` directly in policy and run external tests in a dedicated job. Do not write tests that detect missing credentials and `return` as if they verified anything. If a mandatory execution precondition is missing in a job **responsible** for checking it, fail setup or report disabled tests transparently.

For Docker/Testcontainers, when container startup fails, preserve the error and infrastructure logs; do not tag a test `quarantine` just because CI lacked Docker once. `Quarantine` should have an expiration date, an owner, and clear evidence of flakiness.

## 9. Avoiding Grouping Traps That Let Critical Tests Slip Through

### 9.1. Trap: Class Named `*IT` Without `@Tag("integration")`

Suppose Gradle `integrationTest` only uses `includeTags 'integration'`. A class named `OrderRepositoryIT` without the tag is skipped. Fix: standardize on a custom `@IntegrationTest` annotation for classes, enforce in code review, or add a convention-checking rule. Do not rely on class names as proof a test ran.

### 9.2. Trap: `@Tag("smoke")` on the Entire Class

Putting `smoke` on `PaymentGatewayIT` when only one method checks a basic request can accidentally pull timeout/retry/rate-limit tests into PRs. Keep `smoke` on the core method; keep `integration` and `external` on the class if all methods share those external dependencies.

### 9.3. Trap: Passing Multiple `include` Arguments to Express Intersection

```java
// Selects tests with "integration" OR "smoke".
TagFilter.includeTags("integration", "smoke");

// Selects tests carrying BOTH tags.
TagFilter.includeTags("integration & smoke");
```

This is a **JUnit Platform API** example; the same applies in launchers or test tasks supporting tag expressions. A mistaken OR filter can cause unit tests tagged `smoke` to run in the integration job, or the entire integration suite to run in the smoke job.

### 9.4. Trap: Test Tagged `integration` That Mocks the Critical Boundary

If the goal is verifying repository–PostgreSQL or Kafka producer–broker interactions, use real dependencies. `@Tag("integration")` does not verify boundaries. Assert on database/event state or output behavior; document clearly which dependencies are stubbed to avoid overclaiming beyond the evidence.

### 9.5. Trap: Treating `@Disabled` Like a Selection Tag

`@Disabled` stops a test from executing in every job regardless of tag filters. `@Tag("quarantine")` is metadata usable to select a separate tracking suite. The two serve different purposes. For flaky tests, record the reason, issue link, and review date; never leave critical tests `@Disabled` indefinitely without substitute evidence.

### 9.6. Trap: Filter Configured in Build Script but Unused in CI

Having an `integrationTest` task in Gradle does not mean `./gradlew test` runs it. Having Failsafe in Maven does not mean `mvn test` reaches `verify`. Check the real pipeline commands and execution reports, and ensure mandatory gates are configured as required checks under your branch policy.

## 10. Test Selection Must Pair with Fixture and Resource Management

Selecting subsets of integration tests can expose hidden coupling: the smoke subset passes alone, while running the full suite in parallel exposes duplicate keys, fixture ordering, and resource contention.

| Risk | Impact Under Tag Filtering | Fix |
| --- | --- | --- |
| Shared DB data | A test only passes if another test seeded data earlier | Use isolated fixtures, unique IDs, clear setup/cleanup. |
| Container reuse without reset | Running smoke after full suite reads stale state | Reset schema/keys/topics or isolate containers/namespaces intentionally. |
| `@Transactional` test vs. real HTTP transaction | Reads inside test do not reflect server commits | Inspect DB after request; clean up specifically by test ID. |
| Async broker and fixed sleeps | Selecting fewer/more tests alters timing | Await conditions with timeouts, correlation IDs, and useful logs. |
| One tag pulls many heavy containers | PR job slows down from multiple Spring context/container startups | Keep smoke genuinely representative; optimize setup while preserving data isolation. |
| Job lacks Docker/credentials | Tests fail immediately at startup or skip erroneously | Assign proper dependencies and runners per job, report setup failures clearly. |

**Key rule:** the same test must be able to run standalone (once its environment is provisioned), within a suite, and under tag selection with the same result under equivalent conditions. A test that only passes after another test is a fixture/isolation bug, not a tag filter issue.

### 10.1. Should Containers Be Split by `db` and `messaging` Tags?

Splitting jobs can help manage resources, but do not assume every tag equals one container or every test class equals one pipeline. For example, a `createOrderAndPublishEvent` scenario carries both `db` and `messaging`: if independent jobs only provision a single dependency per tag, it will lack half its environment.

Tags describe **required dependencies**; orchestration must ensure the **union of dependencies** used by the selected tests. When combining filters like `db | messaging`, a job may run tests needing only DB, only Kafka, or both. Provision resources for the entire selected set, not based on a single label.

## 11. A Reviewable and Verifiable Tag Policy

Document the policy in plain words and in configuration:

1. **Every integration test carries the base `integration` tag**, directly or via a custom annotation; when using Maven, class names also match the published discovery pattern.
2. **Smoke is reserved for core, stable behavior**, with business assertions and dependencies available in PRs; do not equate `smoke` with "small test."
3. **Technology tags describe real required dependencies**, such as `db`, `messaging`, `cache`. If a test needs multiple dependencies, attach every label useful for job orchestration.
4. **External tests are separated from default PRs** when sandboxes/credentials are needed; dedicated jobs still run on a schedule or release gate commensurate with risk.
5. **Quarantine has an owner and deadline**; monitoring suites do not count as release protection while tests remain flaky.
6. **Build tools and CI must align**: tasks invoked properly, includes/excludes accurate, Docker/resources available, and reports recording executed test counts.
7. **Empty selected test sets must be caught** when policy expects tests. A green job with 0 integration tests must not serve as integration verification proof.

### 11.1. Pull Request Review Checklist Sample

- [ ] New test has a name and tags matching the **real integration boundary**.
- [ ] Carries `integration` on class/method or the corresponding custom annotation.
- [ ] If marked `smoke`, test fits the PR budget with independent fixtures.
- [ ] If marked `external`, dedicated job has appropriate sandbox conditions and access rights.
- [ ] Slow tests are not accidentally pulled into smoke via a class-level tag.
- [ ] No conflict between class names/discovery patterns and tag filters.
- [ ] Gradle/Maven commands used in CI actually run the intended group.
- [ ] Reports include executed/skipped counts and diagnosable failure logs.
- [ ] Passing does not depend on test order, shared DB state, or fixed sleeps.

## 12. Practice Exercise

Suppose a repository contains these tests:

| Test | Current Tags | Real Dependencies | Primary Contract |
| --- | --- | --- | --- |
| `PriceCalculatorTest` | None | None | In-memory price calculation. |
| `OrderRepositoryIT` | `integration`, `db`, `smoke` | PostgreSQL Testcontainers | Write/read order. |
| `OrderRollbackIT` | `integration`, `db`, `slow` | PostgreSQL Testcontainers | Rollback when step two fails. |
| `OrderEventIT` | `integration`, `messaging` | Kafka Testcontainers | Message has right key/payload. |
| `PaymentSandboxIT` | `integration`, `external` | Real payment sandbox | Client matches API at run time. |
| `OrderValidationTest` | `smoke` | None | In-memory input validation. |

**Question A:** which tests does the filter `integration & smoke` select?

**Answer:** `OrderRepositoryIT`. `OrderValidationTest` has `smoke` but lacks `integration`; `OrderRollbackIT` has `integration` but lacks `smoke`.

**Question B:** which tests does `integration & !external & !slow` select?

**Answer:** `OrderRepositoryIT` and `OrderEventIT`. The rollback test is excluded due to `slow`; payment is excluded due to `external`. Note that `OrderEventIT` is not `smoke`, so it runs in internal full integration but not in PR smoke.

**Question C:** the project uses Maven Failsafe matching only `*IT`, yet a new class named `InventorySyncTest` has `@Tag("integration")`. Will it run in Failsafe?

**Answer:** you cannot conclude it will from the tag alone; with a discovery pattern matching only `*IT`, that class **is not selected** despite having the right tag. Rename per convention or update the pattern, then verify the execution report.

**Question D:** why cannot `includeTags("integration", "smoke")` replace `includeTags("integration & smoke")`?

**Answer:** the two-argument variant selects by **OR**; the single-string expression requires **AND**. They produce different test sets and impact CI budget and reliability.

**Extension exercise:** divide the tests in the table into three jobs: fast PR, full internal, and external sandbox. For each job, write the tag expression, list of dependencies to provision, conditions for the job to count as passing, and how to detect 0 executed tests. Then add a new test `OrderEventSmokeIT` needing both PostgreSQL and Kafka, tagged `integration`, `smoke`, `db`, `messaging`; identify which jobs must provision **both** dependencies.

## Conclusion

JUnit tags are a **classification language** enabling build tools and CI to choose the right integration checks at each stage. A reliable strategy starts with a small taxonomy, applies `@Tag` to real boundaries, respects `&`/`|`/`!` expression semantics, aligns with Gradle or Maven discovery, and explicitly publishes PR/main/nightly gates. Most importantly, verify **which tests actually ran**, with which dependencies/fixtures, and what evidence they produced. That way, suites deliver fast PR feedback while preserving deep CI verification across APIs, services, databases, messaging, and external dependencies.
