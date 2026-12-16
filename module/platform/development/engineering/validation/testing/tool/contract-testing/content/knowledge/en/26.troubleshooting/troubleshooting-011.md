# Spring Cloud Contract Tests Fail to Generate or Use the Wrong Base Class

Spring Cloud Contract (SCC) turns Groovy/YAML contracts into outputs usable across the contract testing workflow: **provider verification tests** and **stub mappings**. When test generation fails, the fault can occur at several stages: plugin fails to load, contracts are not discovered, DSL fails to parse, generator produces no sources, generated sources fail to compile, or generated tests cannot resolve a matching base class.

A common failure group is misconfigured **`baseClassForTests`** or **`baseClassMappings`** not matching the package/class expected by the generator. As a result, generated tests may extend a nonexistent class, use the wrong test framework, skip starting a Spring context, or invoke the wrong HTTP test mode. Adding a similarly named class to the project does not necessarily resolve it: package, access modifiers, test lifecycle, test driver, and generator configuration must all align.

This lesson belongs to the **Troubleshooting** chapter in the practical Java/Spring contract testing module using Pact, Pact Broker, and Spring Cloud Contract. It focuses on ordered diagnosis, separating discovery/parse/generate/compile/runtime errors, identifying which class generated tests extend, fixing Gradle/Maven configuration, and building appropriate Spring MVC base classes. The goal is restoring the provider verification flow without masking defects by skipping generated tests or editing generator output manually.

## 1. Test generation pipeline and failure points

SCC does not jump straight from a Groovy/YAML file to an executed test. The process has multiple stages:

```mermaid
flowchart TD
    A[Contract files] --> B[Plugin discovers contracts]
    B --> C[Parse Groovy/YAML DSL]
    C --> D[Build contract model]
    D --> E[Generate provider test source]
    E --> F[Resolve base class and test framework]
    F --> G[Compile generated source]
    G --> H[Start Spring test context]
    H --> I[Execute generated request/assertions]
    I --> J[Provider verification result]
```

Errors can be classified by stage:

| Stage | Symptom | Meaning |
|---|---|---|
| Plugin loading | Plugin/task/extension unrecognized | Build does not configure SCC properly |
| Discovery | No contracts found or 0 tests generated | Wrong folder, filter, or source input |
| Parse | Groovy/YAML syntax error | Contract invalid for DSL/parser |
| Generate | Task runs yet produces no expected sources | Misconfigured generator, format, or version |
| Base class resolution | Generated test extends nonexistent class | Wrong `baseClassForTests`/`baseClassMappings`/package |
| Compile | Missing import, annotation, test API, or dependency | Incompatible test framework/driver/classpath |
| Runtime setup | Spring context fails to start or fixture fails | Wrong base class/configuration/environment |
| Verification | Request runs yet status/header/body differs | Provider implementation or contract mismatch |

Do not edit controllers when the error occurs at discovery; do not tweak contract matchers when the compiler reports a missing base class. Pinpoint the stage before modifying configuration.

## 2. Distinguishing "tests not generated" from "tests did not run"

Two situations look alike in CI yet have different causes:

- **Tests not generated:** no generated Java test source exists for the contract.
- **Tests generated yet did not run:** sources exist or compile, yet the test runner fails to discover them, filters them out, skips them, or the task is never invoked.

A green build does not prove contract verification ran. Example:

```text
Contracts discovered: 0
Generated provider tests: 0
Unit tests: 128 passed
Build: SUCCESS
```

This build can pass green because unit tests run normally while the entire contract suite never executes. For modules requiring contract tests, zero contracts/tests must be investigated or blocked by CI policy.

Track separately:

1. Number of contract files discovered.
2. Number of interactions processed.
3. Number of generated test classes/methods.
4. Number of tests actually executed.
5. Number of tests failed/skipped/ignored.

Contract file count does not always equal test method count; one file can contain multiple interactions or be converted depending on format/plugin rules. Track inventory by critical scenarios rather than forcing a strict one-to-one ratio.

## 3. Inspect contract inputs before checking the base class

By default, SCC typically searches for contracts in test resources following project conventions, commonly:

```text
src/
  test/
    resources/
      contracts/
        reservations/
          createReservation.groovy
          reservationNotFound.groovy
```

Projects may configure a different folder. Check the exact path the plugin reads.

Minimal Groovy contract:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Read an existing reservation'

    request {
        method GET()
        url '/api/reservations/res-test-801'
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            reservationId: 'res-test-801',
            status: 'RESERVED'
        )
    }
}
```

A YAML contract with the same basic meaning:

```yaml
description: Read an existing reservation

request:
  method: GET
  url: /api/reservations/res-test-801

response:
  status: 200
  headers:
    Content-Type: application/json
  body:
    reservationId: res-test-801
    status: RESERVED
```

If contracts are not discovered, verify:

- Do files sit under the contract root configured on the plugin?
- Is the extension/format supported by the plugin version?
- Are files excluded by include/exclude patterns?
- Were contracts mistakenly placed under main resources instead of test resources?
- Is the plugin running on the right module/provider project?
- Does the build run from the right working directory/module?
- Are contract sources stored in an external repository not yet checked out/resolved?

Do not recreate files or rename them en masse before confirming which source the plugin reads.

## 4. Groovy/YAML parse errors are not base class errors

If the generator halts before emitting Java source, read the first DSL error in logs. Common causes:

| Error | Possible cause | Remedy |
|---|---|---|
| `unable to resolve class Contract` | Missing import or contract DSL dependency | Check imports and plugin classpath |
| DSL method does not exist | Using helper absent in this SCC version | Cross-check API/DSL version |
| YAML parse error | Indentation, quoting, or scalar type | Fix YAML structure |
| Unsupported matcher | Matcher syntax differs by version/format | Use supported matchers |
| Contract file ignored | Wrong extension/path/filter | Check contract discovery |
| Duplicate/invalid contract metadata | Two sources generate colliding names/packages | Check naming and source roots |

YAML example:

```yaml
response:
  status: 200
  headers:
    Content-Type: application/json
  body:
    active: true
    quantity: 2
```

`true` is a boolean, `2` is a number. If the consumer requires strings, quote values according to real semantics. However, parse errors appear before generated tests ever need a base class. Never treat a parser error by editing `baseClassForTests`.

## 5. Confirm the SCC plugin is applied to the right module

In multi-module Gradle/Maven projects, a plugin may be declared at root while contract sources and the provider application live in a submodule. If the plugin is not applied to the module owning the provider, tasks may not run or may read the wrong resources.

Example layout:

```text
platform/
  build.gradle
  inventory-service/
    build.gradle
    src/main/java/
    src/test/java/
    src/test/resources/contracts/
  order-service/
    build.gradle
    src/test/java/
```

Inventory Service's provider contracts belong to the provider module. Order Service's consumer tests are a separate flow; do not run the provider verifier in the consumer module expecting it to find the provider implementation.

Check:

- SCC plugin is applied to the exact provider module.
- Plugin version resolves inside that module.
- Verifier dependency sits on that module's test classpath.
- Contract directory resolves relative to the exact project/module.
- Base class sits in the same module's test source set or an appropriate test dependency.
- Generated test task is wired into that module's lifecycle.
- CI invokes the exact Gradle project/Maven module.

Similarly in a Maven reactor, plugin execution and contract sources belong in the provider module; do not assume declaring the plugin in a parent POM automatically generates tests for every child module.

## 6. Gradle configuration: plugin, verifier dependency, and contracts block

Illustrative Gradle Groovy DSL setup:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot'
    id 'org.springframework.cloud.contract'
}

dependencies {
    testImplementation(
        'org.springframework.cloud:spring-cloud-starter-contract-verifier'
    )
}

contracts {
    baseClassForTests =
        'com.example.inventory.contracts.ContractTestBase'
}
```

This is an illustrative structure, not a complete build file. Pin the plugin version and use Spring Cloud dependency management compatible with your project's Spring Boot and JDK versions.

Settings configurable in the `contracts` block depend on SCC version, such as:

- Contract source directory.
- `baseClassForTests`.
- `baseClassMappings`.
- `testFramework`.
- `testMode`.
- Generated test package/output behavior.
- Stub generation/publication.

Never copy a configuration from another version without checking the DSL/plugin in use. A renamed or unsupported property may be silently ignored or fail the build.

### 6.1. Ensure generated tests use the right JUnit engine

If the project uses JUnit 5, Gradle configuration typically needs JUnit Jupiter dependencies and test tasks configured for JUnit Platform:

```groovy
tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

The SCC plugin must also be configured to generate tests for the framework matching your version. Adding `useJUnitPlatform()` alone does not convert generated JUnit 4 tests into JUnit 5 tests; conversely, picking the JUnit 5 generator without Jupiter engine/API on classpath breaks compilation or discovery.

For JUnit 4 projects, provide matching runners/dependencies. Never mix JUnit 4 `@RunWith`/`@Before` annotations with JUnit 5 `@BeforeEach`/extensions inside one base class without compatible design.

## 7. Maven configuration: plugin and base class

Illustrative Maven plugin configuration:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-contract-maven-plugin</artifactId>
      <extensions>true</extensions>
      <configuration>
        <baseClassForTests>
          com.example.inventory.contracts.ContractTestBase
        </baseClassForTests>
      </configuration>
    </plugin>
  </plugins>
</build>
```

Provider modules also normally require the verifier dependency in test scope:

```xml
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-starter-contract-verifier</artifactId>
  <scope>test</scope>
</dependency>
```

The snippet above requires versions managed via Spring Cloud BOM/parent or explicit compatible plugin version declarations. Test framework, contract directory, package/base class mappings, and plugin executions can be configured per SCC version.

### 7.1. Checking the Maven lifecycle

Plugin goals/executions and bound phases can vary across versions and configurations. Verify:

- Plugin resolves in the provider module.
- Test-generation goal executes.
- Generated test sources are added to test compile source roots.
- Test compiler sees the base class and dependencies.
- Surefire/Failsafe runs the generated tests.
- No CI profile skips the verifier.
- Skip flags do not disable test generation/execution.

Do not conclude "Maven build succeeded" means generated provider tests executed. Inspect test reports and plugin execution logs for that exact module.

## 8. What role does baseClassForTests play?

Generated provider tests need a base class bridging generated code to the provider's test environment. That class typically takes responsibility for:

- Starting the Spring application/test context or setting up the HTTP test driver.
- Supplying `MockMvc`, `WebApplicationContext`, `WebTestClient`, or appropriate test configuration.
- Preparing required provider states/fixtures.
- Initializing message verifiers/binders if contracts cover messaging.
- Providing helpers/triggers referenced by contracts.
- Configuring test authentication/identity when endpoints require it.

The `baseClassForTests` setting is a **fully qualified class name including package**, e.g.:

```text
com.example.inventory.contracts.ContractTestBase
```

It is not merely the filename `ContractTestBase.java`. If the generated test declares:

```java
package contracts.reservations;

public class CreateReservationTest
        extends com.example.inventory.contracts.ContractTestBase {
}
```

then the class must exist at that exact package/FQCN on the test compile classpath.

A class with the same simple name in a different package does not satisfy the reference.

## 9. Common base class errors

| Symptom | Cause | How to check |
|---|---|---|
| `cannot find symbol: ContractTestBase` | Wrong FQCN or source set | Read `extends` in generated source |
| `package ... does not exist` | Package declaration mismatches folder/source root | Check package and file path |
| Generated class extends old base | Config not applied or another mapping matched | Check plugin config/module |
| Class not public | Generated test in different package cannot access it | Check access modifier |
| Base class is `final` | Cannot be subclassed | Remove `final` if generator extends it |
| Missing test framework annotations | Base class does not start matching lifecycle | Check JUnit version/setup |
| `@BeforeEach` never runs | Generated test uses JUnit 4 or class misses Jupiter | Check test framework and engine |
| `RestAssuredMockMvc` uninitialized | Missing `MockMvc`/`WebApplicationContext` wiring | Check setup method |
| `NoSuchBeanDefinitionException` | Spring context lacks dependency/bean | Check component scan/configuration |
| Messaging trigger method missing | `triggeredBy` name mismatches base class method | Compare contract trigger and base class |
| Context load fails | Profile/config/DB/secrets unavailable | Read root cause in Spring test logs |

Read the generated test source directly to see which class is actually extended. Do not infer from intended config; config might be ignored by the plugin or overridden by a specific mapping.

## 10. How to read generated source to inspect the base class

Once sources are generated, open the top of the generated test file and inspect:

- `package` declaration.
- `import` list.
- Class declaration.
- `extends ...`
- JUnit annotations.
- `MockMvc`/RestAssured/`WebTestClient` calls.
- Generated methods for requests/responses.

Example:

```java
package com.example.inventory.contracts.reservations;

import org.junit.jupiter.api.Test;

public class CreateReservationTest extends ContractTestBase {
    // Generated request and assertions
}
```

If the referenced class is unqualified in generated source, the compiler resolves it via package/import rules. In that case, the base class may need to live in the same package or be imported as generated.

If generated source uses an FQCN, compare it verbatim against `baseClassForTests`. If generated source has no `extends`, the test mode/framework may use a different initialization pattern; never insert a base class manually before understanding generator output.

**Generated source is the strongest evidence of which config was actually applied.** Use it for diagnosis, never hand-edit generated files.

## 11. How baseClassForTests and baseClassMappings differ

`baseClassForTests` usually specifies the default base class for generated tests.

`baseClassMappings` is used when contract groups need distinct base classes, such as:

- HTTP contracts using `MockMvc`.
- Messaging contracts needing a message verifier/binder.
- Admin API groups needing dedicated security test configuration.
- Different contract packages requiring distinct fixtures or application contexts.

The mapping concept is: based on contract pattern/package, the generator picks the corresponding base class. Exact declaration syntax depends on plugin version and build tool.

Example desired logic:

| Contract package/path | Desired base class |
|---|---|
| `...contracts.reservations...` | `ReservationHttpContractBase` |
| `...contracts.stock...` | `StockHttpContractBase` |
| `...contracts.messaging...` | `MessagingContractBase` |

Conceptual mapping configuration:

```groovy
contracts {
    baseClassForTests =
        'com.example.inventory.contracts.DefaultContractBase'

    baseClassMappings {
        baseClassMapping(
            '.*contracts\\.messaging.*',
            'com.example.inventory.contracts.MessagingContractBase'
        )
    }
}
```

This illustrates the concept and must be checked against the Gradle plugin API of your SCC version. Do not copy verbatim to Maven or another plugin version if the DSL/config schema differs.

### 11.1. Regex mappings miss because generated packages differ from expectations

Suppose a contract lives under:

```text
src/test/resources/contracts/messaging/reservationCreated.groovy
```

The generator derives packages according to project conventions/config, so do not guess that the package is definitely `contracts.messaging`. Inspect the actual package in the generated test first, then write a regex matching that exact string.

A regex can be too narrow, too broad, or escape dots wrongly. When multiple mappings match, precedence depends on the plugin. Check your version's docs and logs, then verify the result in generated sources.

## 12. Contract package vs. base class package

Distinguish three concepts:

1. **Contract file path:** location of the Groovy/YAML file in resources.
2. **Generated test package:** Java package emitted by the generator into source.
3. **Base class package:** package declared inside the Java base class.

They do not have to be identical.

Example:

```text
Contract source:
src/test/resources/contracts/reservations/createReservation.groovy

Generated test:
com.example.inventory.contracts.reservations.CreateReservationTest

Base class:
com.example.inventory.contracts.ContractTestBase
```

Generated tests may import the base class or use a qualified name depending on the generator. If the base class sits in the wrong source root, the compiler will miss it even if its package matches.

In Java projects, test base classes normally sit under `src/test/java/...`. Placing one under `src/main/java` can drag test-only dependencies into main code or create layering problems. Placing it outside source sets without registering it leaves the file on disk yet invisible to the compiler.

## 13. Spring MVC base class using MockMvc

Illustrative base class for Spring Boot + Spring MVC + `MockMvc` + `RestAssuredMockMvc`:

```java
package com.example.inventory.contracts;

import io.restassured.module.mockmvc.RestAssuredMockMvc;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
public abstract class ContractTestBase {

    @Autowired
    private MockMvc mockMvc;

    @BeforeEach
    void configureMockMvc() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
```

This base class requires:

- Saving under the provider's test source root.
- Package `com.example.inventory.contracts`.
- Class name `ContractTestBase`.
- Appropriate RestAssured MockMvc and Spring Test dependencies.
- Generated tests emitted for a compatible test mode.
- Discoverable Spring Boot application configuration.

Some SCC setups generate tests calling `RestAssuredMockMvc` with `webAppContextSetup(...)` rather than injecting `MockMvc`. Those are distinct setups; align with generated code and framework version.

### 13.1. When using WebApplicationContext

Alternative example:

```java
@SpringBootTest
public abstract class ContractTestBase {

    @Autowired
    private WebApplicationContext context;

    @BeforeEach
    void setUp() {
        RestAssuredMockMvc.webAppContextSetup(context);
    }
}
```

Do not call both `mockMvc(...)` and `webAppContextSetup(...)` if one setup suffices. Pick one consistent approach and avoid leaking global static state across tests.

## 14. Test mode mismatch with base class

SCC supports different ways to execute provider tests depending on version, such as `MockMvc`, `WebTestClient`, or explicit HTTP setup. Test mode shapes generated sources and the APIs the base class must provide.

| Test mode/driver | Base setup usually needed | Risk when mismatched |
|---|---|---|
| `MockMvc` | Spring MVC context, `MockMvc`/`RestAssuredMockMvc` | Generated calls lack an initialized driver |
| `WebTestClient` | WebFlux/`WebTestClient` context | `MockMvc` injected by mistake or missing WebFlux test support |
| Explicit/HTTP test | Server/port/client setup per generator | Base class does not start or expose endpoint |
| Messaging verifier | Message verifier, binder/trigger setup | Generated tests fail to capture messages |

Enum/property names and test mode selection vary across SCC versions. Check actual DSL docs instead of guessing property names.

A common mistake: generated tests are configured for `MockMvc` while the base class builds only `WebTestClient`, or vice versa. The compiler may fail on missing symbols, or tests may compile yet fail at runtime because the static test driver was never initialized.

## 15. JUnit 4 and JUnit 5 cannot be mixed arbitrarily

The generated test framework must align with the base class and test runtime.

JUnit 4 typically uses:

```java
@RunWith(SpringRunner.class)
@Before
@Test
```

JUnit 5 uses:

```java
@ExtendWith(...)
@BeforeEach
@Test
```

If the generator emits JUnit 4 while the base class puts setup inside `@BeforeEach`, setup may never run. If the generator emits JUnit 5 while the build only has a JUnit 4 runner/engine, tests may never be discovered.

Verify simultaneously:

- SCC plugin `testFramework` setting.
- JUnit API version.
- JUnit engine/runtime dependencies.
- Gradle `useJUnitPlatform()` if using Jupiter.
- Maven Surefire/Failsafe versions/configurations.
- Generated imports and annotations.
- Base class lifecycle annotations.

Do not patch a base class by mechanically adding both annotation sets; that masks misconfiguration and can trigger setup twice.

## 16. Base class for WebFlux/WebTestClient

For providers using Spring WebFlux, tests may need `WebTestClient` instead of `MockMvc`. Conceptual base class:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
public abstract class ReactiveContractTestBase {

    @Autowired
    WebTestClient webTestClient;

    // Generated tests/driver must be configured
    // to use WebTestClient per SCC version.
}
```

This is not a universal setup for all SCC `WebTestClient` modes. Generated sources and plugin version must support the matching driver/API. If generated tests use `RestAssuredMockMvc` while the base class only injects `WebTestClient`, changing a single field is not enough; align test mode or move the base class to the right test driver.

## 17. Base class for messaging contracts

Messaging contracts do not use HTTP `MockMvc`. The base class must trigger the producer and configure the message verifier/binder.

Example contract:

```groovy
Contract.make {
    description 'Publish ReservationCreated event'
    label 'reservation-created'

    input {
        triggeredBy('publishReservationCreated()')
    }

    outputMessage {
        sentTo('inventory.reservations')
        headers {
            header('eventType', 'ReservationCreated')
            header('schemaVersion', '1')
        }
        body(
            eventId: 'evt-test-801',
            eventType: 'ReservationCreated',
            reservationId: 'res-test-801'
        )
    }
}
```

The base class must supply the matching trigger:

```java
@SpringBootTest
public abstract class MessagingContractBase {

    @Autowired
    ReservationPublisher publisher;

    public void publishReservationCreated() {
        publisher.publish(
            new ReservationCreated(
                "evt-test-801",
                "res-test-801",
                "ord-test-801"
            )
        );
    }
}
```

The method name referenced in `triggeredBy` must exist and be accessible the way the generated test invokes it. Additionally, the messaging verifier/binder must be configured to capture output messages. An HTTP base class using `MockMvc` cannot substitute for a messaging base class merely by renaming it.

## 18. Compile-time base class errors

Common compiler errors:

### 18.1. Cannot find symbol / package does not exist

Causes:

- Wrong `baseClassForTests` FQCN.
- File not in a test source root.
- Java package declaration mismatch.
- Base class lives in another module without a test dependency declared.
- Generated test uses a different package/import than expected.
- Build compiling the wrong module.

How to handle: open the generated source, copy the exact class name after `extends`, and verify the base class file and package declaration. Do not create duplicate classes of the same name in another package.

### 18.2. Missing method/constructor

Generated tests may call helpers expected by the test mode or messaging triggers. If you wrote a base class missing that method, the compiler reports it missing.

Cross-check:

- `triggeredBy` in the contract.
- Helper method on the base class.
- Signature/arguments.
- Visibility.
- Static/instance requirement per generated call.
- Package/accessibility.

Do not rename triggers in contracts or methods arbitrarily; keep them consistent.

### 18.3. Incompatible types / missing test API

If generated code uses `RestAssuredMockMvc` APIs while dependencies include only RestAssured HTTP, or uses JUnit 5 annotations with only JUnit 4 present, the compiler reports incompatible types/imports.

Fix dependencies/test framework/test mode instead of adding random imports or casts to force compilation.

## 19. Runtime base class errors

Generated tests may compile yet fail Spring context startup:

| Runtime error | Common cause | How to investigate |
|---|---|---|
| `NoSuchBeanDefinitionException` | Bean dependency not scanned/configured | Check component scan and test configuration |
| `Unable to find SpringBootConfiguration` | Test package/context cannot locate application config | Declare `classes`/config explicitly |
| `Database connection refused` | Test profile still points to external DB | Check profile/properties/test containers |
| Security returns 401/403 | Missing test principal/token/authority | Configure test security at the right boundary |
| `RestAssuredMockMvc` not initialized | Base setup did not run or wrong lifecycle | Check JUnit/test mode |
| `Port already in use` | Multiple test servers bind a fixed port | Use random/dynamic ports |
| Message verifier missing | Messaging test infrastructure unconfigured | Check binder/verifier beans |
| Trigger method throws | Fixture or producer state not ready | Read root cause of trigger exception |

Read the first exception with a concrete cause, not only the last stack trace. Many context failures are cascades from one bad property near the top of the log.

## 20. Test base must prepare provider state without faking the provider

For GET on an existing reservation, tests need a record in the test database. The base class or provider state handler can seed that record before the interaction.

Reasonable practices:

- Use a dedicated/disposable database.
- Seed synthetic data.
- Invoke required service/repository setup.
- Reset state cleanly.
- Keep the real controller/serialization/business path under test intact.

Unreasonable practices when the goal is provider verification:

- Mocking the controller to return the contract's response directly.
- Mocking the entire service boundary to return static JSON.
- Sending sample messages straight from the test base instead of producer code.
- Running generated tests against a stub built from the same contract.
- Bypassing security/validation when consumers rely on that behavior.

The base class is a **test harness**, not a place to rewrite implementations so assertions always stay green.

## 21. Configuring package mappings with multiple base classes

Suppose a project has HTTP and messaging contracts:

```text
src/test/resources/contracts/
  reservations/
    createReservation.groovy
  messaging/
    reservationCreated.groovy
```

You may want HTTP tests to extend `HttpContractBase`, and messaging tests to extend `MessagingContractBase`.

Diagnostic sequence:

1. Generate sources to inspect each generated test's package.
2. Identify which mapping applied.
3. Match regexes against actual generated packages, not just resource file paths.
4. Confirm the base class FQCN exists.
5. Confirm mappings are declared in the right plugin/module.
6. Check precedence when multiple mappings match.
7. Regenerate and inspect the new `extends` clause to verify.

Never assume a `messaging` folder always generates package `...messaging`. Package naming can be shaped by converters, contract package settings, and plugin version.

## 22. Classpath errors: file exists on disk yet compiler cannot see it

A base class can sit on disk yet remain absent from the compile classpath of generated tests.

In Gradle:

- The file must reside in a source set compiled by the test compile task.
- Test-only dependencies must be declared on the right module.
- If the base class sits in a test-fixtures module, consumers need appropriate dependency/test-fixture wiring.
- Generated source directories must be added to the test source set by the plugin/version config.

In Maven:

- Base classes normally live in `src/test/java`.
- Generated test sources must be added to test compile roots.
- Any module holding the base class must compile beforehand or carry an appropriate test dependency.
- Profiles/plugin executions must not skip generated-source registration.

If a base class sits in `src/main/java`, it may compile while leaking test dependencies onto the production classpath; that usually signals misplaced files.

## 23. Generated source paths and task names change across plugin versions

Paths like `build/generated-test-sources/contracts` or `target/generated-test-sources/contracts` are common, yet should not be treated as constants across every SCC version and build tool.

How to determine accurately:

- Read the output of the generate task.
- Locate generated test sources inside the module's build output.
- Check task logs for counts of contracts/tests processed.
- Inspect test source roots after plugin execution.
- Open generated files to confirm package, class name, and base class.
- Confirm the test/verification task compiles and executes those sources.

Similarly, task names vary between Gradle plugin, Maven plugin, and versions. Use the tasks/goals provided by your current plugin rather than guessing names and adding redundant custom tasks.

## 24. Version incompatibility across Spring Boot, Spring Cloud, and SCC

SCC depends tightly on the Spring ecosystem and test libraries. When plugin, verifier dependency, Spring Boot, and Spring Cloud Release Train are mismatched, failures appear as:

- Unresolved plugin/dependency artifacts.
- Missing classes/methods in the generator.
- Generated code importing changed APIs.
- Incompatible JUnit integration.
- Spring test context failing to start.
- RestAssured/`MockMvc` API mismatches.

Principles:

1. Pick a Spring Cloud release train compatible with your Spring Boot version.
2. Keep SCC plugin and verifier dependencies aligned on the same supported release line.
3. Pin JDK/toolchains.
4. Avoid overriding individual transitive SCC dependencies without understanding impact.
5. When upgrading versions, inspect generated source diffs and test reports.
6. Never work around version mismatches by copying old classes into the project.

A build file may compile the contract DSL cleanly yet fail when generated sources target a different test framework API. Therefore, inspect both plugin runtime and test runtime.

## 25. Distinguishing generation errors from compile errors using evidence

Use the following table:

| Evidence | Appropriate conclusion |
|---|---|
| No generated files and log reports parse error | DSL parse failed |
| No generated files yet task reports 0 contracts | Discovery/filter/source root |
| Generated file exists yet lacks base class | Config/generator/base class mapping |
| Generated file has `extends X`, compiler cannot find `X` | FQCN/source set/classpath |
| Compiler reports missing `org.junit.jupiter` | Test framework dependency |
| Compile PASSES yet test class absent from report | Test discovery/lifecycle |
| Tests run, Spring context fails | Base class/runtime setup |
| Tests send requests and assertions fail | Provider/contract mismatch |
| Provider tests PASS yet stub packaging fails | Separate packaging/artifact task |

Never infer from a later-stage failure that earlier stages succeeded completely. For example, an existing generated source proves the generator processed at least one contract, not that all contract files were discovered.

## 26. Checklist for fixing baseClassForTests errors

When encountering missing or wrong base class errors:

- [ ] Locate the actual generated test file.
- [ ] Read its `package` declaration.
- [ ] Read its `extends` and `import` lines verbatim.
- [ ] Confirm which module received the plugin configuration.
- [ ] Verify `baseClassForTests` is an FQCN, not a simple name.
- [ ] Verify the Java base class's `package` declaration.
- [ ] Verify the file sits in a test source root.
- [ ] Verify the class is not `final`.
- [ ] Verify class/constructor/method visibility is accessible.
- [ ] Verify JUnit version and lifecycle annotations.
- [ ] Verify test mode/driver compatibility.
- [ ] Verify RestAssured/`MockMvc`/`WebTestClient` dependencies.
- [ ] Verify Spring Boot application configuration.
- [ ] Verify fixture/provider state setup.
- [ ] If using `baseClassMappings`, test regexes against generated packages.
- [ ] If multiple mappings exist, check precedence.
- [ ] Regenerate and re-read `extends` after fixing.
- [ ] Never hand-edit generated sources.

## 27. Checklist when provider tests fail to generate

- [ ] SCC plugin applied to the right provider module.
- [ ] Plugin version pinned and resolved cleanly.
- [ ] Verifier dependency present on test classpath.
- [ ] Contract root accurate and exists.
- [ ] Contract files have supported extensions/formats.
- [ ] Contract sources not excluded.
- [ ] Groovy/YAML DSL parses cleanly.
- [ ] No unsupported helpers/matchers used.
- [ ] Generator task/goal invoked during build.
- [ ] Generated sources created.
- [ ] Generated sources added to test source sets.
- [ ] Base class config applied.
- [ ] JUnit/test framework/driver aligned.
- [ ] Generated tests compile.
- [ ] Test runner discovers and executes generated tests.
- [ ] Test reports belong to the right module/commit.
- [ ] CI does not skip/exclude contract tests.
- [ ] Interaction/test count is not unexpectedly zero.

## 28. Hands-on exercise: diagnosing a project failing to generate tests

Suppose Inventory Service has contract:

```text
src/test/resources/contracts/reservations/createReservation.groovy
```

Yet CI reports a green build with no provider test report.

### Step 1 — Check the plugin

Confirm the SCC plugin is applied inside the `inventory-service` module, not merely the root project or `order-service`.

### Step 2 — Check discovery

Inspect generator logs to see whether the contract file was detected. If contract count is 0, check source directory/filters/module path.

### Step 3 — Inspect generated source

If files were generated, open the top of the file and inspect `package`, class declaration, `imports`, and `extends`.

### Step 4 — Check base class

Suppose the generated test contains:

```java
package com.example.inventory.contracts.reservations;

public class CreateReservationTest
        extends com.example.inventory.contracts.HttpContractBase {
}
```

Confirm class `com.example.inventory.contracts.HttpContractBase` exists in `src/test/java` of the provider module and compiles.

### Step 5 — Check test framework

If generated sources use JUnit 5, confirm Jupiter API/engine and test runner match. If the base class uses JUnit 4 `@Before`, migrate setup to the chosen framework or adjust the generator.

### Step 6 — Check driver

If generated tests use `RestAssuredMockMvc`, the base class must set up `MockMvc`/`WebApplicationContext`. If generated tests use `WebTestClient`, the base class needs the matching driver.

### Step 7 — Check runtime

Initialize Spring context, profiles, test DB, and provider state. Never mock out entire controllers/services just to return responses written in the contract.

### Step 8 — Check reports

Confirm generated tests actually executed and produced outcomes. Do not check only whether source files exist.

### Passing criteria

- Contracts discovered and parsed.
- Generated test sources have right package/class/base class.
- Sources compile.
- Spring context and test driver initialize.
- Generated tests execute requests to the provider boundary.
- Responses asserted against the contract.
- CI fails when provider fails to comply or when expected tests are undiscovered.

## 29. Never edit generated code to hide generator errors

Generated test sources are outputs of contracts and plugin configuration. Never hand-edit:

- `extends` in generated classes.
- Imports/JUnit annotations.
- Request/response assertions.
- Generated method bodies.
- `package` declarations.

Generated sources get overwritten on the next generation run and never reflect back into contract sources. Fix the right layer:

| Issue | Where to fix |
|---|---|
| Wrong request/response expectation | Groovy/YAML contract |
| Wrong default base class | `baseClassForTests` |
| One contract group needs separate base | `baseClassMappings` |
| Wrong Spring context/fixture | Base class/test configuration |
| Wrong test framework | Plugin/test framework config and dependencies |
| Wrong test mode | SCC plugin config |
| Wrong source root | Contract directory/source set |
| Incompatible plugin/API | Version management |

After fixing, regenerate and re-read fresh sources to confirm changes actually took effect.

## 30. CI/CD must fail when contract tests fail to generate or run

A pipeline can go false-green if:

- Generator finds zero contracts yet does not treat 0 as an error.
- Generated sources are not added to test compilation.
- Test task is skipped.
- JUnit engine fails to discover generated classes.
- CI runs a profile disabling the SCC plugin.
- Test failures are ignored.
- Release jobs package stub mappings without running provider verification.

A practical policy:

```text
1. Resolve pinned SCC/Spring/JDK toolchain.
2. Discover contracts and validate expected scenario inventory.
3. Generate provider tests.
4. Fail if required contracts/tests are missing.
5. Compile generated tests and base classes.
6. Execute generated provider tests.
7. Fail on unexpected skipped/ignored tests.
8. Preserve reports with provider commit and contract revision.
9. Only then package/publish stub artifact according to release policy.
```

Do not require every project to have the same fixed test count. Instead, track required scenarios and require review whenever inventory drops unexpectedly.

## 31. Relationship to Pact: SCC base classes are not Pact verifiers

Pact JVM typically runs consumer tests via the Pact mock server and provider verification via integrated verifiers/runners. SCC generates provider tests from Groovy/YAML DSLs and normally uses a base class to connect generated tests to the Spring provider context.

| Aspect | Spring Cloud Contract | Pact |
|---|---|---|
| Contract input | Groovy/YAML source | Pact JSON from consumer tests |
| Provider verification | Generated tests | Provider verifier |
| Base class | Usually configured for generated tests | Depends on provider test integration; never uses SCC `baseClassForTests` |
| Consumer stub | Generated mappings/JAR, Stub Runner | Pact mock server/workflow |
| Version/evidence | Source control, artifact repo, CI policy | Pact Broker versions/verification/deployment metadata |

If a provider uses both, manage two separate pipelines and never blame Pact verifier errors on SCC base classes. Pact provider verification can PASS while SCC generated tests fail to compile; conversely, SCC provider tests PASSING do not update Pact Broker verification results.

## 32. Conclusion

When Spring Cloud Contract provider tests fail to generate or generated tests use the wrong base class, diagnose strictly in order: **plugin/module → contract discovery → DSL parsing → source generation → base class/package mapping → compile/test framework → Spring runtime → provider verification**.

`baseClassForTests` must point to the exact fully qualified class name on the test classpath. `baseClassMappings` should be used only when contract groups truly need different test harnesses; regexes must match generated packages, not merely contract folders. Base classes must align with the configured JUnit lifecycle, `MockMvc`/`WebTestClient`/explicit mode, or messaging verifier.

Never edit generated sources and never skip generated tests to obtain a green build. Fix contracts, plugin configs, base classes, or test environments at the exact failing layer; then verify fresh generated sources extend the right class and test runners actually execute provider verification. **A generated test file is not proof the provider was tested; only generated tests executing successfully across the provider boundary create verification evidence for that interaction.**
