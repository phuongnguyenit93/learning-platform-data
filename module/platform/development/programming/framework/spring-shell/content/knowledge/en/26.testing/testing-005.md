# `@ShellTest` and Context Scope Across Generations

`@ShellTest` lets you test Spring Shell commands without launching a real terminal. However, how this annotation builds a test context changed significantly between Spring Shell 3.3 and 4.0. If you keep the annotation and copy test code blindly when upgrading, you can unintentionally run with a different bean scope, omit application configuration, or spin up extra `ApplicationContext` instances that slow down your test suite.

The first thing to decide before writing a test is the context scope: do you want a shell test slice containing only commands and relevant dependencies, or do you want to boot nearly the entire application? Only then should you choose the annotation, configuration, and `ShellTestClient` interaction style matching your Spring Shell generation.

This lesson compares Spring Shell 3.3.x with 4.0.4, focusing on `@ShellTest`, `ApplicationContext`, context caching, and test lifecycle.

## 1. What Is Context Scope?

A Spring test context is the `ApplicationContext` created to execute tests. It holds beans, configurations, auto-configurations, the environment, profiles, and required infrastructure components.

For Spring Shell, the context may include:

- Command beans and the command registry.
- Services, repositories, and command dependencies.
- Parsers, result handlers, conversion services, and test clients.
- Beans configuring the terminal, input, and output.
- Other application auto-configurations if loaded by the test.

Two tests sharing `@ShellTest` do not necessarily share the same context scope. Configuration classes, profiles, property sources, mock beans, and context customizers also shape the resulting context.

Distinguish three test levels:

| Test Level | Context | Goal |
|---|---|---|
| Command/service unit test | No Spring context or mocks only | Verify pure business or mapping logic |
| Shell-focused test | Loads only shell infrastructure, commands, and required dependencies | Verify parsing, binding, command execution, and output |
| Full application integration test | Loads an application context close to production | Verify wiring, auto-configuration, persistence, and integration |

`@ShellTest` does not replace service unit tests. It shines when you need to confirm commands behave properly within the Spring Shell environment.

## 2. Key Differences Between Spring Shell 3.3 and 4.0

The annotation name and package for `@ShellTest` remain `org.springframework.shell.test.autoconfigure.ShellTest`, yet its metadata and context construction changed.

| Aspect | Spring Shell 3.3.x | Spring Shell 4.0.4 |
|---|---|---|
| Role of `@ShellTest` | Shell test slice built on Spring Boot's test bootstrapper | Enables Spring Test extension and imports `ShellTestClient` configuration |
| Test context creation | `ShellTestContextBootstrapper` extending `SpringBootTestContextBootstrapper` | Context determined by `@ContextConfiguration`, `@SpringBootTest`, or other Spring Test annotations |
| Bean filtering | Includes `ShellTypeExcludeFilter`, include/exclude filters, and default filters | `@ShellTest` no longer declares a shell type-exclude filter itself |
| Shell auto-configuration | Includes `@AutoConfigureShell` and `@AutoConfigureShellTestClient` | Imports `ShellTestClientAutoConfiguration`; application config must provide shell infrastructure |
| Terminal size configuration | Has `terminalWidth`, `terminalHeight`, and test properties | `SpringShellTestProperties` and these annotation attributes were removed |
| Test client | Interface with interactive/non-interactive sessions | Class with `sendCommand(...)` |

This is a shift in test scoping, not just a method rename. When upgrading, re-select your context configuration before migrating tests.

## 3. Preparing Test Dependencies

Test support is split into a core module and an auto-configuration module. Use the same generation/version as your application's Spring Shell dependency, managed via BOM or project dependency management.

Gradle example:

```groovy
dependencies {
    testImplementation("org.springframework.shell:spring-shell-test")
    testImplementation("org.springframework.shell:spring-shell-test-autoconfigure")
    testImplementation("org.awaitility:awaitility") // used for interactive 3.3 examples
}
```

`spring-shell-test` contains APIs such as `ShellTestClient`, `ShellScreen`, and `ShellAssertions`. `spring-shell-test-autoconfigure` provides `@ShellTest` and related test configuration.

Never mix 3.3 test modules with a 4.0 runtime or vice versa. If you use Spring Boot dependency management, verify the compatibility matrix for your chosen Spring Shell and Spring Boot versions.

## 4. `@ShellTest` in Spring Shell 3.3 as a Test Slice

In Spring Shell 3.3, `@ShellTest` carries metadata similar to a Spring Boot test slice. The annotation uses `ShellTestContextBootstrapper`, disables default auto-configuration, applies `ShellTypeExcludeFilter`, and imports shell auto-configuration alongside test client auto-configuration.

This keeps the context focused on shell components and explicitly included beans. The annotation provides attributes such as:

- `includeFilters` and `excludeFilters` to tune component-scanned beans.
- `useDefaultFilters` to adjust default component scan filters.
- `excludeAutoConfiguration` to exclude specific auto-configurations.
- `properties` to add properties to the Spring `Environment`.
- `terminalWidth` and `terminalHeight` to configure emulated terminal dimensions.

Example command using the 3.3 annotation API:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
class GreetingCommands {

    @ShellMethod(key = "greet", value = "Display a greeting")
    String greet() {
        return "Hello from Spring Shell 3.3";
    }
}
```

So that the Spring Boot test bootstrapper locates application configuration, place a `@SpringBootApplication` class in a package covering the commands and tests:

```java
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
class GreetingShellApplication {
}
```

Test slice:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;
import org.springframework.test.annotation.DirtiesContext;

import static org.springframework.test.annotation.DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD;

@ShellTest
@DirtiesContext(classMode = AFTER_EACH_TEST_METHOD)
class GreetingCommandsTests {

    @Autowired
    ShellTestClient client;

    @Test
    void executesGreetingCommand() {
        var session = client.nonInterative("greet").run();

        ShellAssertions.assertThat(session.screen())
                .containsText("Hello from Spring Shell 3.3");
    }
}
```

In the 3.3 example, the API method is spelled `nonInterative(...)`, matching the exact name in that generation's API. That method name intentionally lacks the letter `c`; do not change it to `nonInteractive` when targeting the 3.3 API.

`@ShellTest` 3.3 discovers Spring Boot configuration using Spring Boot's test bootstrapper rules. Command beans must fall under component scan or be pulled in via include filters, imports, or test configuration.

If you need a full application context instead of a shell slice, use `@SpringBootTest` and enable the test client explicitly:

```java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.shell.test.autoconfigure.AutoConfigureShellTestClient;

@SpringBootTest(classes = GreetingShellApplication.class)
@AutoConfigureShellTestClient
class FullApplicationShellTests33 {
    // ShellTestClient is injected from test client auto-configuration.
}
```

## 5. Using ShellTestClient 3.3 for Interactive Sessions

In 3.3, `ShellTestClient` is an interface. It offers two session modes:

- `interactive()` creates an `InteractiveShellSession` to send keystrokes to the REPL.
- `nonInterative(String... args)` creates a `NonInteractiveShellSession` to execute a single command.

Example sending the `help` command to an interactive session:

```java
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.ShellTestClient.InteractiveShellSession;
import org.springframework.shell.test.autoconfigure.ShellTest;
import org.springframework.test.annotation.DirtiesContext;

import static org.awaitility.Awaitility.await;
import static org.springframework.test.annotation.DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD;

@ShellTest
@DirtiesContext(classMode = AFTER_EACH_TEST_METHOD)
class InteractiveShellTests {

    @Autowired
    ShellTestClient client;

    @Test
    void typesHelpIntoInteractiveShell() {
        InteractiveShellSession session = client.interactive().run();

        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("shell"));

        session.write(session.writeSequence()
                .text("help")
                .carriageReturn()
                .build());

        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("AVAILABLE COMMANDS"));
    }
}
```

Terminal sessions operate asynchronously. After writing keystrokes, do not assume output has completed on the very next statement. Use Awaitility or a bounded wait mechanism until the expected content appears.

## 6. Using `@ShellTest` in Spring Shell 4.0.4

In 4.0.4, the metadata of `@ShellTest` is simpler. The annotation binds `SpringExtension` and imports `ShellTestClientAutoConfiguration`. It no longer automatically applies `ShellTestContextBootstrapper`, `ShellTypeExcludeFilter`, `@AutoConfigureShell`, or `@AutoConfigureShellTestClient` as in 3.3.

Consequently, tests must declare the context they need. For a Spring Boot application configuration, you can use `@ContextConfiguration`:

```java
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.SpringApplication;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.CommandContext;

@SpringBootApplication
class DemoShellApplication {

    public static void main(String[] args) {
        SpringApplication.run(DemoShellApplication.class, args);
    }

    @Command(name = "greet", description = "Display a greeting")
    String greet() {
        return "Hello from Spring Shell 4";
    }

    @Command(name = "ask", description = "Read an additional input line")
    String ask(CommandContext context) throws Exception {
        return "You said: " + context.inputReader().readInput();
    }
}
```

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellScreen;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;
import org.springframework.test.context.ContextConfiguration;

@ShellTest
@ContextConfiguration(classes = DemoShellApplication.class)
class GreetingCommandsTests {

    @Autowired
    ShellTestClient client;

    @Test
    void executesGreetingCommand() throws Exception {
        ShellScreen screen = client.sendCommand("greet");

        ShellAssertions.assertThat(screen)
                .containsText("Hello from Spring Shell 4");
    }
}
```

In this example, `@ContextConfiguration` specifies the configuration class. `@SpringBootApplication` provides component scanning and Boot auto-configuration; `@ShellTest` adds the test client for sending commands and reading the screen.

Do not reuse a 3.3 `@ShellTest` example while omitting `@ContextConfiguration` in 4.0.4. `@ShellTest` in 4.0.4 no longer bootstraps a shell test slice that auto-discovers the application class like the 3.3 annotation did.

## 7. Choosing `@ContextConfiguration` vs `@SpringBootTest` in 4.0

In 4.0, Spring Test annotations themselves determine the context scope. Two common choices are:

| Annotation | When to Use | Scope |
|---|---|---|
| `@ContextConfiguration(classes = ...)` | When explicitly specifying test configuration | Declared configuration classes and beans they import/scan |
| `@SpringBootTest(classes = ...)` | When loading the Spring Boot application as an integration test | Boot application context with matching auto-configurations |

For a narrow shell test, create a test configuration importing only the required commands and dependencies. For full application wiring verification, combine `@SpringBootTest` with `@ShellTest`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
@SpringBootTest(
        classes = DemoShellApplication.class,
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
class FullApplicationShellTests {

    @Autowired
    ShellTestClient client;

    @Test
    void commandUsesApplicationServices() throws Exception {
        var screen = client.sendCommand("greet");

        ShellAssertions.assertThat(screen)
                .containsText("Hello from Spring Shell 4");
    }
}
```

Here, `@SpringBootTest` constructs the full application context while `@ShellTest` contributes the test client. If the application includes databases, message brokers, or external services, supply a test database, mock beans, or Testcontainers as needed. Do not expect `@ShellTest` to filter out those beans automatically in 4.0.

## 8. Comparing ShellTestClient Across Generations

`ShellTestClient` shows the most visible API difference:

| Task | Spring Shell 3.3 | Spring Shell 4.0.4 |
|---|---|---|
| API kind | Interface | Class |
| Run a single command | `client.nonInterative("help").run()` | `client.sendCommand("help")` |
| Open REPL session | `client.interactive().run()` | Legacy session API is not used in 4.0 `ShellTestClient` |
| Send key sequences | `session.write(session.writeSequence()...)` | `ShellWriteSequence` is removed from 4.0 test API |
| Receive output | `session.screen()` or `client.screen()` | `ShellScreen` returned directly from `sendCommand(...)` |
| Supply input/password | Via 3.3 session/input mechanisms | `ShellInputProvider` and `sendCommand(provider)` |

4.0 example providing input to a command that reads extra data:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellInputProvider;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;
import org.springframework.test.context.ContextConfiguration;

@ShellTest
@ContextConfiguration(classes = DemoShellApplication.class)
class InputCommandTests {

    @Autowired
    ShellTestClient client;

    @Test
    void suppliesInputToCommand() throws Exception {
        ShellInputProvider input = ShellInputProvider
                .providerFor("ask")
                .withInput("hello")
                .build();

        var screen = client.sendCommand(input);

        ShellAssertions.assertThat(screen)
                .containsText("You said: hello");
    }
}
```

`ShellInputProvider` can hold regular inputs and passwords separately. Use it to test commands that read supplementary data without real terminal interaction. This API was introduced in Spring Shell 4.0.2.

## 9. Preserving Equivalent Context Scope During Migration

To keep 3.3 and 4.0 tests aligned on the same bean scope, identify which beans the test genuinely needs and build an equivalent context in each generation.

For instance, a command calling `CustomerService` and a repository:

```text
Shell-focused test
  ├── Shell command infrastructure
  ├── CustomerCommands
  ├── CustomerService
  └── Mock CustomerRepository
```

In 3.3, `@ShellTest` creates a slice; you can bring in services or test beans via `@Import`, include filters, or test configurations. In 4.0, declare the context via `@ContextConfiguration` using a test configuration that imports only those beans while providing the shell auto-configuration required by commands.

If you need to test real repositories and transactions, use a full application context in both generations. Never compare a 3.3 slice test against a 4.0 full context and conclude that upgrading altered command behavior.

A practical convention is encoding test scope in the class name or base test configuration, such as `CustomerCommandSliceTests` vs `CustomerCommandIntegrationTests`. Clear naming lets reviewers immediately recognize differing scopes and intents.

## 10. Context Caching and Sharing Across Tests

The Spring TestContext framework caches an `ApplicationContext` once created. Tests declaring identical context configurations in the same test suite reuse that cached context instead of restarting Spring.

Factors typically contributing to the cache key include:

- Classes or resources in `@ContextConfiguration`.
- Context loaders, initializers, and resource base paths, if present.
- Active profiles.
- Property sources and property values.
- Context customizers, dynamic property sources, and bean overrides.
- Parent context when a hierarchy is present.

For example, two test classes sharing `@ContextConfiguration(classes = DemoShellApplication.class)`, the same profiles, and the same properties can reuse one context. If one class adds a different profile or property, Spring may construct a separate context.

The context cache lives inside the test suite's JVM. If your build tool forks a separate process per test class, separate processes do not share a static cache, so contexts are rebuilt.

Reusing a context means singleton beans inside it are also reused. If a command calls a service holding mutable state, an earlier test's outcome can leak into a later test. Handle this test isolation concern by resetting fixtures/state or requesting a fresh context when strictly necessary.

## 11. Using `@DirtiesContext` Appropriately

`@DirtiesContext` marks a context as modified to the point that it should no longer be reused. Spring evicts that context from the cache and closes it; the next test needing that configuration constructs a new context.

Example:

```java
@ShellTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)
class InteractiveShellTests {
    // After each test method completes, the context is evicted from the cache.
}
```

In the 3.3 documentation, interactive and non-interactive test examples use `AFTER_EACH_TEST_METHOD`. This helps when a shell session or context state affects subsequent tests.

However, do not annotate every shell test with `@DirtiesContext` out of habit. Every cache eviction adds Spring startup overhead. Prefer cleaning up test data, resetting mocks, terminating terminal sessions, and keeping services stateless across invocations. Only dirty the context when a test genuinely mutates container state or cannot reliably clean up.

You can select a scope matching your needs:

| Configuration | When the Context Is Marked Dirty |
|---|---|
| `AFTER_EACH_TEST_METHOD` | After each test method |
| `AFTER_CLASS` | After the entire test class finishes |
| `BEFORE_EACH_TEST_METHOD` | Before each test method |
| `BEFORE_CLASS` | Before the test class runs |

Never use `@DirtiesContext` to mask race conditions or unmanaged shared state in commands or services. Fix resource lifecycles first.

## 12. Terminal Size Configuration and Test Properties

Spring Shell 3.3 provides a terminal emulator defaulting to 80 columns by 24 rows. You can override this via annotation attributes:

```java
@ShellTest(terminalWidth = 120, terminalHeight = 40)
class WideTerminalTests {
}
```

Or using `properties`:

```java
@ShellTest(properties = {
        "spring.shell.test.terminal-width=120",
        "spring.shell.test.terminal-height=40"
})
class WideTerminalTests {
}
```

In Spring Shell 4.0, `terminalWidth`, `terminalHeight`, and `SpringShellTestProperties` were removed. Do not copy those two 3.3 annotation attributes into 4.0.4 tests. If layout depends on terminal dimensions, test with a terminal harness or emulator aligned with the current API, or move pure layout logic into component unit tests.

Other business properties can still be configured via `@TestPropertySource` or `@SpringBootTest` attributes; that does not imply the legacy terminal test properties remain supported.

## 13. When Do You Need Full End-to-End Tests?

`ShellTestClient` is well suited for testing commands through the test client inside a Spring context. When you need to verify JAR startup, runner mode selection, process arguments, exit codes, or stdout/stderr behavior, run the application in a separate process test.

In Spring Shell 4, the documentation shows using `@SpringBootTest` with:

- `webEnvironment = WebEnvironment.NONE` for CLI applications.
- `useMainMethod = ALWAYS` when execution must go through the main method.
- `spring.shell.interactive.enabled=false` so commands run non-interactively.
- `OutputCaptureExtension` to assert on console output.

Example:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE,
        useMainMethod = SpringBootTest.UseMainMethod.ALWAYS,
        classes = DemoShellApplication.class,
        properties = "spring.shell.interactive.enabled=false",
        args = "greet")
@ExtendWith(OutputCaptureExtension.class)
class ShellProcessTests {

    @Test
    void writesGreeting(CapturedOutput output) {
        assertThat(output).contains("Hello from Spring Shell 4");
    }
}
```

This is a black-box test for application startup. Because the command is supplied in `@SpringBootTest`'s `args`, this style is awkward when invoking many different commands in the same test class. Use `ShellTestClient` for running multiple commands within a shared context.

## 14. Common Pitfalls When Migrating from 3.3 to 4.0

| Symptom | Common Cause | Resolution |
|---|---|---|
| `ShellTestClient` bean not found | Missing `@ShellTest` or test client auto-configuration not imported | Use `@ShellTest` and configure the context matching the version |
| Command bean not found | 4.0 context loads only specified configs; command outside component scan/import | Add command bean to test config or reference the application class |
| 4.0 test misses services/repositories | `@ShellTest` 4.0 no longer creates a 3.3-style Boot slice automatically | Use `@ContextConfiguration` or `@SpringBootTest` appropriately |
| `client.interactive()` fails to compile | 3.3 `ShellTestClient` session API changed | Use `sendCommand(...)` in 4.0; use process tests to verify runner/REPL |
| `terminalWidth` fails to compile | 3.3 `@ShellTest` attributes were removed | Use terminal test mechanisms suited to the 4.0 line |
| Test suite creates many contexts | Tests vary configs/profiles/properties or `@DirtiesContext` evicts caches | Standardize test configurations and dirty only when needed |
| Tests depend on execution order | Singleton beans or commands retain mutable state | Reset state after each test, use isolated fixtures, or intentionally isolate context |

The following 3.3 APIs were removed in 4.0: `ShellWriteSequence`, `ShellTypeExcludeFilter`, `SpringShellTestProperties`, `@AutoConfigureShell`, and `@AutoConfigureShellTestClient`. `@ShellTest` automatically imports test client auto-configuration in 4.0.

## 15. Workflow for Choosing a Test Suite's Context

Before adding annotations, answer these questions in order:

1. Is the test verifying parser/command output or full application wiring?
2. Which services or repositories does the command need to run?
3. Can external dependencies be mocked, or is a real database required?
4. Can multiple test classes share the same profiles, properties, and context configuration?
5. Does the test open an interactive session or mutate singleton state?
6. Do you need to verify terminal dimensions, process args, or exit codes?
7. Can state be cleaned up after the test, or is `@DirtiesContext` necessary?

Choose a shell-focused context for fast command tests, a full context for wiring/integration tests, and a process-level test for startup, runners, and exit codes. You do not need one context style for every kind of verification.

## 16. Practice Exercise

Suppose you have a `customer list` command that invokes `CustomerService`, prints a customer table, and can read an additional filter value from an input provider.

Build two separate test suites:

**Suite A — Spring Shell 3.3.x**

1. Use `@ShellTest` to create a shell test slice.
2. Bring `CustomerService` into the context or mock the command's dependencies.
3. Run the command using `ShellTestClient.nonInterative(...)`.
4. Use `interactive()` to send a key sequence into the REPL.
5. Try `terminalWidth=120` and verify the table does not wrap unexpectedly.
6. Try `@DirtiesContext(AFTER_EACH_TEST_METHOD)` and compare runtime against resetting state manually.

**Suite B — Spring Shell 4.0.4**

1. Use `@ShellTest` with `@ContextConfiguration` to specify the test context explicitly.
2. Create a full-context test using `@SpringBootTest` and `@ShellTest`.
3. Invoke the command using `ShellTestClient.sendCommand(...)`.
4. Use `ShellInputProvider` to supply additional input.
5. Verify that 3.3 APIs such as `interactive()`, `nonInterative()`, and `terminalWidth` are not copied into 4.0.
6. Use a process-level test if you need to verify the main method and exit code.

**Deliverables:** both test suites, a bean/context diagram for each generation, an API comparison table, context cache observations, and an explanation of when to use `@DirtiesContext`.

## 17. Pre-Upgrade Test Checklist

- [ ] Determined whether each test needs a shell slice or a full application context.
- [ ] Verified compatible Spring Shell and Spring Boot versions.
- [ ] 3.3 tests use `@ShellTest` slice semantics properly.
- [ ] 4.0 tests declare context explicitly via `@ContextConfiguration` or `@SpringBootTest`.
- [ ] Command beans and required dependencies are actually present in the context.
- [ ] Not treating `@ShellTest` in 4.0 as if it still auto-applies `ShellTestContextBootstrapper`.
- [ ] Migrated `ShellTestClient` API calls to match the target generation.
- [ ] Removed `ShellWriteSequence` and terminal dimension attributes dropped in 4.0.
- [ ] Context caching is leveraged by keeping test configurations consistent.
- [ ] Singleton/service state is reset between tests.
- [ ] `@DirtiesContext` is used only when context eviction is genuinely required.
- [ ] Interactive/async output waits with proper timeouts in 3.3.
- [ ] Process startup, args, and exit codes are tested at the end-to-end layer.

## References

- [Spring Shell 3.3 — Testing Basics](https://docs.spring.io/spring-shell/reference/3.3/testing/basics.html)
- [Spring Shell 3.3 — Testing Settings](https://docs.spring.io/spring-shell/reference/3.3/testing/settings.html)
- [Spring Shell 3.3 API — `@ShellTest`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/test/autoconfigure/ShellTest.html)
- [Spring Shell 3.3 API — `ShellTestContextBootstrapper`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/test/autoconfigure/ShellTestContextBootstrapper.html)
- [Spring Shell 3.3 API — `ShellTestClient`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/test/ShellTestClient.html)
- [Spring Shell 4.0.4 — Testing](https://docs.spring.io/spring-shell/reference/testing.html)
- [Spring Shell 4.0.4 API — `@ShellTest`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/autoconfigure/ShellTest.html)
- [Spring Shell 4.0.4 API — `ShellTestClient`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/ShellTestClient.html)
- [Spring Shell 4.0.4 API — `ShellInputProvider`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/ShellInputProvider.html)
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
- [Spring Framework — Context Caching](https://docs.spring.io/spring/reference/7.0/testing/testcontext-framework/ctx-management/caching.html)
