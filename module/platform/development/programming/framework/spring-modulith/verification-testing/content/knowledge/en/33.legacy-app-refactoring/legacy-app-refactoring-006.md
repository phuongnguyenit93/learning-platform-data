# Writing Public API Tests Before Refactoring

During **Refactoring an existing app**, changing package structures, splitting repositories, or migrating calls to events can leave an application compiling cleanly while altering behaviors other modules depend on. Before moving implementations, place a test layer over **the module's public API**: identical inputs and business conditions must produce the agreed outcomes, errors, and events.

This lesson belongs to **SPRING_MODULITH_VERIFICATION_TESTING**. We use **`@ApplicationModuleTest` with JUnit** to pin down behavior; use data, event, and integration tests when behavior spans transactions; and then use **`ApplicationModules.verify()`** to guard dependency boundaries and wire appropriate tests into CI quality gates. The focus here is **measuring first and refactoring second**, not optimizing every module or testing every internal line.

The running example is the `members` module of a membership management application. Its public API supports registering members, looking up members, and publishing an event on registration. All illustrative code assumes the application currently exhibits the behavior confirmed in section 3; adjust class names, rules, and fixtures to your actual system.

## 1. Lock the contract before changing internal code

**Public API** in this lesson means the set of types and operations other modules are permitted to use: public interfaces/services, parameters, return types, business exceptions, and public events. With Spring Modulith and default module detection, types in an application module's root package typically form its API; sub-packages such as `internal` are reserved for implementation unless explicitly exposed as a named interface.

A test guarding the public API must answer observable questions:

- **Success:** what does calling the API return, and what state can subsequently be queried through the API?
- **Failure:** what exception or result value does invalid input or duplicate data produce? Is any unexpected data written?
- **Events:** when are they published, and do the event type and public payload stay intact?
- **Transactions:** do results persist after commit, or are they visible only inside an open persistence context?
- **Dependencies:** do callers need to import entities, repositories, or services from `internal`?

Characterization tests normally need to **pass on the old code** to establish a behavioral baseline before refactoring. If you uncover unclear or buggy legacy behavior, confirm it against business requirements before setting expectations. Never accidentally "freeze" a bug merely because running the old system happened to behave that way.

For example, if requirements already agree that member emails are normalized to lowercase, assert the normalized email. If no rule has been decided yet, record the open question; never change normalization rules at the same time as refactoring packages.

## 2. Isolate the right public API entry points

Suppose the original system has a large service holding registration, SQL, and notifications together:

```text
com.example.club
├── ClubApplication.java
├── members
│   ├── MemberDirectory.java       ← API callers are allowed to use
│   ├── MemberView.java
│   ├── MemberRegistered.java
│   └── internal
│       ├── LegacyMemberService.java
│       ├── MemberEntity.java
│       └── MemberRepository.java
└── subscriptions
    └── ...
```

If the legacy app does not yet have `MemberDirectory`, you can introduce **a thin façade simply forwarding to the old code**, preserving exact behavior; then write tests against that façade before moving logic. That is a small change to create a stable entry point.

Target graph:

```mermaid
flowchart LR
    S["subscriptions"] --> A["members: public API"]
    A --> I["members.internal"]
    I --> D[("member data")]
```

From `subscriptions`, using `MemberDirectory` and `MemberView` aligns with the target design. Importing `members.internal.MemberRepository` or `MemberEntity` couples callers to persistence details and makes them fragile during refactoring.

To know which APIs to lock first, locate actual callers of the module and list the signatures they rely on. Prioritize entry points with critical transactions or events; you do not need to put every internal helper under contract tests. If external HTTP endpoints serve as the system's outer API, add request/response contract tests for those endpoints, without treating them as a substitute for application module boundary tests underneath.

## 3. Lock a verifiable behavior matrix

For the illustrative `members` module, the team confirmed the following business expectations:

| Case | Input / condition | Public API expectation |
| --- | --- | --- |
| New registration | Email with spaces and uppercase | Returns new ID, stores trimmed lowercase email |
| Existing lookup | Newly registered ID | Returns `MemberView` with ID, normalized email, `active=true` |
| Missing lookup | Non-existent ID | Returns `Optional.empty()` |
| Duplicate registration | Already registered email | Throws `DuplicateMemberException`, creates no second member |
| Event publication | Successful registration | Emits `MemberRegistered` with right ID and normalized email |
| Data durability | Registration committed | A new transaction can read the member back via the API |

This is an **illustrative example contract**, not a mandatory standard for every Spring Modulith app. On a real project, replace each row with approved conditions and outputs, flag any undecided cases, and pick minimal reproducible fixture data.

Split tests into two groups:

1. **Contract tests:** invoke through the public API and assert only publicly exposed outcomes; remain unchanged as implementation migrates from legacy services to new repositories or adapters.
2. **Data/integration tests:** verify commits, schemas, event consumers, and cross-module interactions; prove assumptions that single-transaction contract tests cannot establish.

A test packed with dozens of assertions against internal tables or private methods is easily shattered by the very refactoring it is meant to support. Measure **guaranteed behavior**, not incidental implementation details.

## 4. Define a minimal and stable Java contract

In `com.example.club.members`, the example's public API files can be:

**`MemberDirectory.java`**

```java
package com.example.club.members;

import java.util.Optional;
import java.util.UUID;

public interface MemberDirectory {

    UUID register(String email);

    Optional<MemberView> find(UUID memberId);
}
```

**`MemberView.java`**

```java
package com.example.club.members;

import java.util.UUID;

public record MemberView(
        UUID id,
        String email,
        boolean active
) {
}
```

**`MemberRegistered.java`**

```java
package com.example.club.members;

import java.util.UUID;

public record MemberRegistered(
        UUID memberId,
        String email
) {
}
```

**`DuplicateMemberException.java`**

```java
package com.example.club.members;

public class DuplicateMemberException extends RuntimeException {

    public DuplicateMemberException(String email) {
        super("Member already exists: " + email);
    }
}
```

The example assumes the module already has a Spring bean implementing `MemberDirectory` that currently delegates to `LegacyMemberService` logic. **The four types above are the contract; do not write a brand-new implementation just to make tests pass.** During refactoring, you modify the implementation class inside `internal`, while types already consumed by callers stay stable unless an intentional API change is decided.

Note that `MemberView` is a module DTO, not a JPA entity; leaking entities into API signatures propagates persistence migrations to consumers. `DuplicateMemberException` is also part of the contract if callers catch it; assert exception types rather than exact message strings unless messages are guaranteed API.

## 5. Write JUnit tests against the API while the implementation is untouched

Create the test at `src/test/java/com/example/club/members/MemberDirectoryContractTests.java`. Placing it in the module's package lets Spring Modulith identify which module to bootstrap.

```java
package com.example.club.members;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.Locale;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class MemberDirectoryContractTests {

    @Autowired MemberDirectory members;

    @Test
    void registerReturnsPublicViewWithCanonicalEmail() {
        String email = freshEmail();

        UUID id = members.register(
                "  " + email.toUpperCase(Locale.ROOT) + "  ");

        assertThat(id).isNotNull();
        assertThat(members.find(id))
                .contains(new MemberView(id, email, true));
    }

    @Test
    void cannotRegisterSameEmailTwice() {
        String email = freshEmail();
        members.register(email);

        assertThatThrownBy(() -> members.register(email))
                .isInstanceOf(DuplicateMemberException.class);
    }

    @Test
    void unknownMemberIsAbsent() {
        assertThat(members.find(UUID.randomUUID())).isEmpty();
    }

    private static String freshEmail() {
        return "member-" + UUID.randomUUID() + "@example.test";
    }
}
```

These tests interact strictly through `MemberDirectory`, `MemberView`, and `DuplicateMemberException`. They never call `MemberRepository`, assert table names, or mock internal methods. Emails include a random UUID to reduce collisions if the test DB holds stale data; in shared test environments, still ensure proper data isolation or cleanup.

`@ApplicationModuleTest` starts a Spring context scoped to the application module; in default mode, it targets the isolated module without bootstrapping all dependent modules. It still uses necessary auto-configuration such as datasource/JPA, and **is not a Spring-free unit test**.

If legacy code fails to boot at this scope because it directly injects services from other modules, document the failing dependency. You can temporarily declare fake adapters in test configuration or deliberately expand test scope, treating that as debt to settle during refactoring; avoid booting the entire application just to mask root causes.

A characterization test provides pre-refactoring value only once it has **passed at least once on the old implementation**. A freshly written test that has never run is not evidence of preserved behavior.

## 6. Verify persisted data across transaction boundaries

A test that calls `register` and then `find` inside the same transaction might only read state cached in an open persistence context. To protect the contract "a successful registration can be read back after commit," execute two separate transactions and call **the same public API**.

```java
package com.example.club.members;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.Optional;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@ApplicationModuleTest
class MemberPersistenceContractTests {

    @Autowired MemberDirectory members;
    @Autowired PlatformTransactionManager transactionManager;

    @Test
    void committedRegistrationIsReadableInAnotherTransaction() {
        String email = "persist-" + UUID.randomUUID()
                + "@example.test";
        TransactionTemplate transactions =
                new TransactionTemplate(transactionManager);

        UUID id = transactions.execute(
                status -> members.register(email));

        assertThat(id).isNotNull();

        Optional<MemberView> observed = transactions.execute(
                status -> members.find(id));

        assertThat(observed)
                .contains(new MemberView(id, email, true));
    }
}
```

This test **places no `@Transactional` on the class or test method**, because an outer test-framework transaction would cause `TransactionTemplate` to join the same uncommitted transaction. With the code above and a standard transaction manager, each `execute` runs a separate transaction that commits before the next begins.

Running this test requires a dedicated test datasource, schema/migrations, and the module's real repository; with JPA, use a test database via Testcontainers or compatible configuration. This test proves readability **through the API across a transaction boundary**; it does not prove all concurrency scenarios, isolation levels, or retry policies.

If business rules state duplicate registration **must not insert extra records**, add a dedicated test asserting stability at the data/aggregate level owned by the module rather than inferring it solely from the exception. Checks tied to SQL row counts or table names belong in internal persistence tests, which may need updates when schemas intentionally evolve.

## 7. Lock the event contract without confusing it with after-commit effects

A legacy system may publish an event synchronously within a transaction while another module consumes it after commit. Those two behaviors require two distinct checks.

**Verify published events** with `PublishedEvents`:

```java
package com.example.club.members;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class MemberEventsContractTests {

    @Autowired MemberDirectory members;

    @Test
    void registerPublishesStableEventPayload(
            PublishedEvents publishedEvents
    ) {
        String email = "event-" + UUID.randomUUID()
                + "@example.test";

        UUID id = members.register(email);

        assertThat(publishedEvents.ofType(MemberRegistered.class))
                .anySatisfy(event -> {
                    assertThat(event.memberId()).isEqualTo(id);
                    assertThat(event.email()).isEqualTo(email);
                });
    }
}
```

`PublishedEvents` is Spring Modulith's test utility for observing application events published during a test. The assertion above proves only that **an event of the expected type and payload was published**. It does not prove an `@ApplicationModuleListener` in another module processed it successfully, or that the event traversed a broker to an external system.

If after-commit listeners exist in practice, integration tests should:

1. Bootstrap both the publisher and the consumer being verified.
2. Invoke the operation through the API inside a transaction that **genuinely commits**.
3. Observe final state in the consumer's API or DB.
4. Wait with bounded timeouts if asynchronous, then assert error/retry paths where needed.

Never rely on fixed `Thread.sleep(...)` as proof. Auto-rolling-back `@Transactional` tests can prevent after-commit listeners from firing; use explicit transactions or an appropriate test context. For stable listener testing, use Awaitility or Spring Modulith's scenario support depending on your project version.

## 8. Refactor in thin slices, always re-running baseline tests

Once contract tests pass on the legacy code, refactor in small slices. For example:

| Refactoring slice | Permitted change | Must preserve |
| --- | --- | --- |
| 1. Extract façade | Route current call path behind `MemberDirectory` | Return values and exceptions |
| 2. Isolate persistence | Move SQL/JPA into `members.internal` | Data durability and state via API |
| 3. Remove bad dependencies | Migrate callers to DTOs/contract API | Callers do not import `internal` |
| 4. Standardize events | Centralize publishing `MemberRegistered` | Business timing, payload, and emission count per requirements |
| 5. Clean up legacy code | Delete unused classes/call paths | Contract tests and integration tests remain green |

Per-slice workflow:

```mermaid
flowchart LR
    G["Contract tests green on old code"]
    R["Refactor one slice"]
    T{"Re-run tests"}
    F["Find regression and fix"]
    N["Verify and move to next slice"]
    G --> R --> T
    T -->|"Red"| F --> T
    T -->|"Green"| N
```

When a test fails, distinguish:

- **Unintended regression:** fix the implementation to restore the contract.
- **Intentional business change:** confirm requirements, update contracts/tests with justification, and inspect affected consumers.
- **Overly coupled test:** adjust the test if it asserted a detail outside the public API, while keeping assertions on business outcomes.

Never alter assertions just to make a build green. Equally, never widen public API signatures based on incidental details of a new JPA class when callers have no need for them.

## 9. Pair behavioral tests with architectural verification

The tests in sections 5–7 verify **the module does the right work**. Spring Modulith asks a second question: **do modules call each other only across valid boundaries?**

Create a JUnit 5 test in the application's root package:

```java
package com.example.club;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesApplicationModuleBoundaries() {
        ApplicationModules.of(ClubApplication.class).verify();
    }
}
```

`ClubApplication` is the example's `@SpringBootApplication` class. `ApplicationModules.verify()` validates Spring Modulith rules across the **detected application modules**, including cycles, module API usage, and declared dependency restrictions. This test does not boot a full Spring context to run business logic.

Suppose `subscriptions` imports `members.internal.MemberRepository`: public API contract tests may stay green, yet the architecture test must catch the boundary violation. Conversely, if a refactoring drops email normalization without changing dependency directions, the architecture test stays green while contract tests catch the behavioral regression.

In legacy apps, `verify()` may fail due to unrelated cycles in other modules. Save a baseline and fix violations incrementally; never treat passing isolated module tests as proof that whole-system architecture is clean. `@ApplicationModule(allowedDependencies = ...)` constrains allowed dependencies; **it does not break cycles or replace behavioral testing**.

## 10. Wire tests into CI by feedback speed

To keep pull request feedback fast, run module contract tests first. Example for a project using Maven Wrapper and the exact class names above:

```bash
./mvnw -B \
  -Dtest=MemberDirectoryContractTests,MemberPersistenceContractTests,MemberEventsContractTests \
  test
```

The corresponding GitHub Actions step can be written as:

```yaml
- name: Members public API contract
  run: >
    ./mvnw -B
    -Dtest=MemberDirectoryContractTests,MemberPersistenceContractTests,MemberEventsContractTests
    test
```

With Gradle, specify the classes to run:

```bash
./gradlew test --tests "*MemberDirectoryContractTests" \
  --tests "*MemberPersistenceContractTests" \
  --tests "*MemberEventsContractTests"
```

Once existing architectural violations are resolved, add the architecture gate:

```bash
./mvnw -B -Dtest=ModuleArchitectureTests test
```

While legacy cycles remain, you can run the architecture test to **track existing violations**, then turn it into a merge-blocking gate once fixed and baseline green. Never report an architecture gate as passing merely because the test was temporarily removed from the pipeline.

For modules connecting to brokers, external DBs, or after-commit listeners, add an integration test group running in a test environment with full dependencies. An ideal pull request demonstrates both **preserving the public API contract** and **introducing zero new boundary violations**.

## 11. Practice checklist and acceptance criteria

Before changing implementations, verify:

- [ ] Identified actual callers of the module and the public API signatures, exceptions, and events they rely on.
- [ ] Confirmed the behavior matrix with business stakeholders; open questions documented rather than guessed.
- [ ] `MemberDirectory` or equivalent API has either an existing implementation or a thin forwarding façade; business logic untouched so far.
- [ ] `@ApplicationModuleTest` placed in the exact module package and bootstrapped with justified scope.
- [ ] Contract tests cover success, missing lookup, and at least one critical error branch.
- [ ] A test verifies persisted data can be read in a new transaction after commit when persistence is part of the contract.
- [ ] `PublishedEvents` verifies events if promised by the module; post-commit consumers have separate integration tests when needed.
- [ ] The test suite ran **green on the legacy implementation** before refactoring.
- [ ] After each refactoring slice, re-run tests; deliberate contract changes are reviewed separately.
- [ ] `ApplicationModules.verify()` executes and related architectural violations are resolved; CI enforces matching gates.

**40–60 minute exercise:** Pick a public method already used by another module. Document 3 scenarios (success, not found, business error), build an `@ApplicationModuleTest` calling only that API, and run it against the legacy code. If the method writes data, add a second-transaction test; if it emits an event, assert the payload via `PublishedEvents`. Next, move a query or internal handler to a new class inside `internal`, then re-run all tests and `ApplicationModules.verify()`.

**Completion criteria:** you have evidence of tests **passing before and after refactoring** for the same public API, one failure case preserved intact, and module boundaries unbroken. The outcome is not just reorganized source files, but behavior protected by repeatable tests integrated into CI.
