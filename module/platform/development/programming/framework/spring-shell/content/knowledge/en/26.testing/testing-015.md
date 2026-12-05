# Closing Sessions, Cleaning Up Contexts, and Preventing Input-Wait Hangs

A Spring Shell application can run either as a short-lived command or as a long-lived interactive REPL. In tests, these two execution styles follow different lifecycles: a non-interactive command typically finishes after processing its input, whereas an interactive session keeps waiting for the next command. If a test launches the REPL without sending an exit command, fails to answer a prompt, or leaves terminal resources unclosed, the test process can hang and hold the Spring context open indefinitely.

To keep tests reliable, manage the lifecycles of shell sessions, `ShellTestClient`, `ShellContext`, the Spring `ApplicationContext`, and application-created resources separately. This article uses Spring Shell 3.3 as its API baseline, focusing on closing sessions, cleaning up contexts, and supplying controlled inputs so tests always finish within a predictable window.

## 1. Distinguishing Session and Context Types

A Spring Shell application involves several objects named session or context, each with a distinct lifecycle:

| Component | Role | How to Terminate / Clean Up |
|---|---|---|
| Interactive shell session | Continuous command-reading loop | Send `quit`/`exit` or terminate the terminal session |
| `ShellTestClient` | Test client communicating with the emulated terminal | Call `close()` when manually constructed; if Spring-managed, close the context so Spring destroys the bean |
| `BaseShellSession` | Running session inside `ShellTestClient` | Track via `isComplete()`; the 3.3 API has no separate `close()` on the session |
| `ShellContext` | Shared shell metadata such as interaction mode and PTY | Not a Spring container and has no `close()` |
| Spring `ApplicationContext` | Container managing beans, listeners, executors, and resources | Spring TestContext, Spring Boot, or owning code calls `close()` |
| Application-created resources | Files, sockets, executors, HTTP clients, or subscriptions | `try-with-resources`, `@PreDestroy`, `DisposableBean`, or appropriate lifecycle callbacks |

Avoid saying "close the context" loosely for all of these objects. For example, closing `ShellTestClient` releases the test client's terminal resources; closing the Spring `ApplicationContext` destroys singleton beans and the resources they manage. `ShellContext` only exposes information about the shell session—it is not a closeable container.

## 2. Why Can Spring Shell Tests Hang?

Common causes:

- A test starts the interactive runner without sending `quit` or `exit`.
- A command triggers an input prompt, yet the test supplies no response.
- Code calls `Scanner(System.in)` or `System.in.read()` directly while the test runner supplies no stdin input.
- A test waits for a prompt or output that never arrives.
- An executor, scheduler, listener, or non-daemon thread keeps the JVM alive after the command finishes.
- A manually created `ShellTestClient` or terminal session is never closed.
- A singleton bean retains state from an earlier test, creating order-dependent failures.

A telltale symptom is `mvn test` or `gradle test` printing test results while the Java process refuses to exit. When that happens, inspect active shell runners, background threads, and open terminal resources rather than blindly bumping build timeouts.

## 3. Choosing the Right Test Mode

Spring Shell 3.3 provides separate runners for interactive, non-interactive, and script execution. Starting in 3.3, only `NonInteractiveShellRunner` is enabled by default; interactive and script runners can be enabled via configuration. If your application or test profile enables the interactive runner, starting the Spring context can launch the REPL and block waiting for commands.

Pick your testing approach by goal:

| Goal | Testing Approach |
|---|---|
| Test commands, parser, and output | `@ShellTest` with non-interactive `ShellTestClient` |
| Test menus, prompts, and interactive input | Interactive session, supplying full key sequences and an exit command |
| Test full Spring Boot integration | `@SpringBootTest`, disable interactive runner in tests, and pass explicit commands if needed |
| Test business services | Service unit tests, without starting a shell or terminal |
| Test scripts | Supply a finite test script file and verify the runner terminates |

You do not need to boot a REPL just to test data-processing services. Keep most tests at the service or non-interactive command layer; reserve interactive tests for behavior that depends on prompts, keystrokes, or terminal UI.

## 4. Using `@ShellTest` to Test Commands Without Booting the REPL

Spring Shell provides `spring-shell-test` and `spring-shell-test-autoconfigure`. The `@ShellTest` annotation builds a test context focused on shell components and supplies `ShellTestClient`.

Example testing the `project list` command:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.ContextConfiguration;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

import static java.util.concurrent.TimeUnit.SECONDS;
import static org.awaitility.Awaitility.await;

@ShellTest
@ContextConfiguration(classes = ProjectShellApplication.class)
class ProjectCommandTests {

    @Autowired
    ShellTestClient client;

    @Test
    void listsProjects() {
        ShellTestClient.NonInteractiveShellSession session =
                client.nonInterative("project", "list").run();

        await().atMost(2, SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("AVAILABLE PROJECTS"));
    }
}
```

In Spring Shell 3.3, the non-interactive method name is `nonInterative(...)` (the API spelling omits a `c` and has an extra `a`). In newer versions, verify the exact version's API; starting in Spring Shell 3.4.2, the corrected `nonInteractive(...)` method was added and the older name was deprecated.

`@ShellTest` does not require tests to launch an interactive REPL themselves. `ShellTestClient` executes commands with known input and returns `ShellScreen` to verify output. This is usually the cleanest option for standard commands.

## 5. Closing Interactive Sessions in Tests

An interactive session keeps running after a command completes. Once you verify the command, send `quit` or `exit`, then wait until the session reports completion.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.ContextConfiguration;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

import static java.util.concurrent.TimeUnit.SECONDS;
import static org.awaitility.Awaitility.await;

@ShellTest
@ContextConfiguration(classes = ProjectShellApplication.class)
class InteractiveShellTests {

    @Autowired
    ShellTestClient client;

    @Test
    void executesCommandAndExits() {
        ShellTestClient.InteractiveShellSession session =
                client.interactive().run();

        session.write(session.writeSequence()
                .text("project list")
                .carriageReturn()
                .build());

        await().atMost(2, SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("AVAILABLE PROJECTS"));

        session.write(session.writeSequence()
                .text("quit")
                .carriageReturn()
                .build());

        await().atMost(2, SECONDS).until(session::isComplete);
    }
}
```

`BaseShellSession` in the Spring Shell 3.3 API provides `run()`, `write(...)`, `writeSequence()`, `screen()`, and `isComplete()`. It does not provide its own `close()` method. Therefore, tests must exit the REPL with an exit command and manage the `ShellTestClient`/test context owning the terminal.

Do not simply send `quit` and assume the session has stopped. Wait on `isComplete()` with a bounded timeout to verify termination. If your shell registers a custom exit command, send the exact command your application uses.

## 6. Supplying Explicit Input to Prompts

When a command opens a confirmation or input prompt, the test must send an answer after the prompt appears. Never let a command block waiting for input while the test sits waiting for final output.

Example command asking for confirmation before deleting a workspace:

```java
@Test
void confirmsWorkspaceDeletion() {
    var session = client.interactive().run();

    session.write(session.writeSequence()
            .text("workspace delete demo")
            .carriageReturn()
            .build());

    await().atMost(2, SECONDS).untilAsserted(() ->
            ShellAssertions.assertThat(session.screen())
                    .containsText("Delete workspace demo?"));

    session.write(session.writeSequence()
            .text("y")
            .carriageReturn()
            .build());

    await().atMost(2, SECONDS).untilAsserted(() ->
            ShellAssertions.assertThat(session.screen())
                    .containsText("Workspace deleted"));

    session.write(session.writeSequence()
            .text("quit")
            .carriageReturn()
            .build());
    await().atMost(2, SECONDS).until(session::isComplete);
}
```

Follow this sequence:

1. Send the command.
2. Wait for the prompt to appear using a bounded assertion.
3. Send the input matching the prompt.
4. Wait for the expected output or business state.
5. Send the exit command and wait for session completion.

For multi-step prompts, supply one answer at a time and assert on each prompt before sending the next response. That lets tests catch altered prompts or unexpected flow branches.

## 7. Do Not Read `System.in` Directly Inside Commands

`Scanner(System.in)`, `BufferedReader(new InputStreamReader(System.in))`, or `System.console().readPassword()` can read from the process's real stdin instead of the emulated terminal managed by `ShellTestClient`. In CI, stdin has no interactive user, causing tests to hang.

Prefer Spring Shell input components such as `StringInput`, `ConfirmationInput`, or `ComponentFlow`, or decouple input collection from business logic behind a test-replaceable abstraction.

Example extracting an input interface:

```java
public interface ConfirmationPrompt {
    boolean confirm(String question);
}
```

Interactive adapter backed by a Spring Shell component:

```java
import org.jline.terminal.Terminal;
import org.springframework.core.io.ResourceLoader;
import org.springframework.shell.component.ConfirmationInput;
import org.springframework.shell.style.TemplateExecutor;
import org.springframework.stereotype.Component;

@Component
public class ShellConfirmationPrompt implements ConfirmationPrompt {

    private final Terminal terminal;
    private final ResourceLoader resourceLoader;
    private final TemplateExecutor templateExecutor;

    public ShellConfirmationPrompt(
            Terminal terminal,
            ResourceLoader resourceLoader,
            TemplateExecutor templateExecutor) {
        this.terminal = terminal;
        this.resourceLoader = resourceLoader;
        this.templateExecutor = templateExecutor;
    }

    @Override
    public boolean confirm(String question) {
        ConfirmationInput input = new ConfirmationInput(terminal, question, false);
        input.setResourceLoader(resourceLoader);
        input.setTemplateExecutor(templateExecutor);
        Boolean result = input.run(ConfirmationInput.ConfirmationInputContext.empty())
                .getResultValue();
        return Boolean.TRUE.equals(result);
    }
}
```

In service unit tests, replace `ConfirmationPrompt` with a stub or mock returning `true` or `false`. For prompt integration tests, use the test terminal and send keys through `InteractiveShellSession`. There is never a need to read the test runner's real stdin.

If you build a custom input API, ensure it accepts an injected input stream or reader instead of grabbing global `System.in`. That allows tests to supply deterministic data without depending on a real terminal.

## 8. Checking for a PTY Before Running Interactive Flows

Spring Shell 3.3 exposes `ShellContext` for shared shell state. Two methods are particularly useful:

- `getInteractionMode()` indicates whether the shell is running in interactive or non-interactive mode.
- `hasPty()` indicates whether the terminal has an attached pseudo-terminal (PTY). When output is piped to a file or run in headless CI without an interactive user, a PTY may be absent.

For commands that only make sense with an attached terminal, inspect the interaction mode and PTY before opening prompts. When no PTY is available, return a clear error guiding users to pass options or file inputs instead. Never silently fall back to reading plaintext from stdin if doing so could expose secrets or hang automated scripts.

`ShellContext` is not a Spring `ApplicationContext`. In the 3.3 API, it has no `close()` method and is not meant for storing arbitrary per-test state. Treat it as shared shell metadata, and keep transient command data scoped to the invocation or dedicated business objects.

## 9. Disabling the Interactive Runner in SpringBootTest

If the application enables the interactive runner in `application.yml`, `@SpringBootTest` can boot the REPL as soon as the context loads. When the test provides no terminal input, the runner sits waiting indefinitely.

In test contexts that do not need a REPL, disable unused runners:

```java
@SpringBootTest(properties = {
        "spring.shell.interactive.enabled=false",
        "spring.shell.noninteractive.enabled=false",
        "spring.shell.script.enabled=false"
})
class ApplicationContextTests {
    // Verify beans, configuration, or services.
}
```

In Spring Shell 3.3, `NonInteractiveShellRunner` is enabled by default, while `InteractiveShellRunner` and `ScriptShellRunner` can be toggled via their properties. Setting these properties explicitly in tests prevents profiles or external files from accidentally starting a runner. If a test intentionally verifies non-interactive command execution through the application's runner, enable only the required runner and supply explicit command arguments.

When you only need to test commands, prefer `@ShellTest` and `ShellTestClient`. When you need to test full `SpringApplication` startup, use `@SpringBootTest` with runners and arguments explicitly controlled as shown above.

## 10. Cleaning Up ShellTestClient and Terminal Resources

Spring Shell 3.3's `ShellTestClient` implements `Closeable`/`AutoCloseable` and exposes `close()`. This method releases client and terminal resources created for testing.

There are two cases:

**Test-created clients:** close them using `try-with-resources` or `finally`.

```java
try (ShellTestClient client = createShellTestClient()) {
    var session = client.nonInterative("help").run();
    assertThat(session.screen()).containsText("AVAILABLE COMMANDS");
}
```

`createShellTestClient()` represents a builder setup configured with the test's terminal, shell, and line reader. When a test creates the client manually, the test owns its lifecycle and must call `close()` whether assertions pass or fail.

**Spring-injected clients:** let Spring manage the bean lifecycle. Never call `client.close()` inside each `@Test` when the context will be reused by the next test method; a closed client can break subsequent tests. Whenever you need to close the client and all test context resources, apply `@DirtiesContext` at the appropriate scope.

Never close Spring-managed `Terminal`, `LineReader`, or singleton beans after individual commands while the shell still uses them. Only close resources that your own code created and owns.

## 11. Using `@DirtiesContext` at the Right Scope

Spring TestContext caches `ApplicationContext` instances to speed up test runs. `@DirtiesContext` marks a context as modified or unsafe to reuse; the framework evicts it from the cache and closes it. When a later test needs that configuration, a fresh context is created.

Example cleaning up the context after each interactive test method:

```java
@ShellTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)
@ContextConfiguration(classes = ProjectShellApplication.class)
class InteractiveSessionTests {
    // Each test gets a fresh shell context/client.
}
```

`AFTER_EACH_TEST_METHOD` helps when tests leave behind interactive sessions, mutate singleton state, or allocate hard-to-reset resources. The trade-off is slower suite execution since Spring rebuilds the context per method.

If tests do not dirty the context and clients/sessions terminate cleanly, let Spring reuse the cached context. If cleanup is only needed once after the entire class finishes, use `@DirtiesContext` with `AFTER_CLASS` (which is also the default class mode). Avoid adding `@DirtiesContext` to every test out of habit; reserve it for tests with state or resources that genuinely require a reset.

## 12. Cleaning Up Bean Resources on ApplicationContext Shutdown

Beans creating executors, schedulers, sockets, or external clients must implement lifecycle cleanup. Use `@PreDestroy`, `DisposableBean`, or `SmartLifecycle` depending on how the resource is managed.

Example shutting down an executor:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;

@Component
public class ImportWorker {

    private final ExecutorService executor =
            java.util.concurrent.Executors.newFixedThreadPool(2);

    public void submit(Runnable task) {
        executor.submit(task);
    }

    @PreDestroy
    void stop() {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
        catch (InterruptedException ex) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

When Spring closes the context, the `@PreDestroy` callback runs to stop the executor. If threads fail to terminate, they can keep the JVM alive after commands finish. Never spawn background threads with `new Thread(...)` without keeping a handle and shutting them down cleanly.

For per-command resources, prefer `try-with-resources` directly inside the command method:

```java
try (var reader = Files.newBufferedReader(inputPath)) {
    return importService.importFrom(reader);
}
```

Never rely on Spring context shutdown to close a file stream or response body scoped to a completed command. Short-lived resources should be closed within that short scope.

## 13. `spring.shell.context.close` for One-Shot Commands

In a Spring Shell application that runs one non-interactive command and exits, once all `ApplicationRunner` beans finish and no non-daemon threads remain, the JVM can exit; Spring Boot's shutdown hook then closes the `ApplicationContext`. If schedulers or background threads keep the application running, Spring Shell provides the property:

```yaml
spring:
  shell:
    context:
      close: true
```

The `spring.shell.context.close` property registers a listener on `ApplicationReadyEvent` requesting context closure once the shell finishes its execution logic. This property is disabled by default.

Enable it only when the application model is single-command execution followed by exit. Do not enable it for interactive REPLs that must keep the context alive across multiple commands. If an application uses background workers after a command finishes, define clearly whether those workers belong to the application lifecycle or must stop after the command; never close the context while resources are still actively in use.

In tests, let Spring TestContext manage the context instead of manually calling `applicationContext.close()` on a framework-cached context. Manually closing a shared context can leave subsequent test methods with destroyed beans.

## 14. Bounding Wait Times and Avoiding Thread.sleep

Interactive tests are asynchronous: writing keystrokes to the terminal does not guarantee the final output appears on the very next statement. Use Awaitility or a bounded wait mechanism to check a specific condition.

```java
await().atMost(2, SECONDS).untilAsserted(() ->
        ShellAssertions.assertThat(session.screen())
                .containsText("Import completed"));
```

Avoid:

```java
Thread.sleep(5000);
```

`Thread.sleep` always waits the full duration even when output arrives immediately, yet can still fall short on slow CI machines. Condition-based waits with timeouts keep passing tests fast and fail clearly when commands stall.

It is also wise to add test-level timeouts:

```java
@Timeout(value = 10, unit = TimeUnit.SECONDS)
@Test
void interactiveCommandTerminates() {
    // Start session, send all required input, send quit and assert completion.
}
```

A test-level timeout is a final safety net—not a substitute for feeding prompts properly and closing sessions cleanly.

## 15. Testing Context Isolation and Cross-Command State

`ShellContext` exists to share shell-level metadata across commands within a shell. Meanwhile, Spring singleton beans also persist across multiple command invocations and across test methods when the context is cached.

To prevent order-dependent tests:

- Avoid storing test data in mutable fields of singleton command beans unless strictly needed.
- When the shell holds workspace or session state, expose an explicit reset operation or create fresh contexts between tests.
- Never let one test mutate interaction modes or terminal configuration without restoring them.
- Use `@DirtiesContext` when singleton state cannot be reset safely.
- Run tests both individually and as part of the full suite.
- Never use static mutable state to pass data between commands or tests.

Example verifying no state leaks between invocations:

```java
@Test
void newCommandDoesNotReusePreviousImportSelection() {
    importSession.select("customers.csv");
    importSession.clear();

    assertThat(importSession.selectedFile()).isNull();
}
```

When state persistence within a shell session is intentional, tests must verify both that state persists within the same session and that it does not leak into a new context.

## 16. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| `mvn test` hangs after context startup | Interactive runner waiting for commands | Disable `spring.shell.interactive.enabled` in test context |
| Interactive test never terminates | Missing `quit`/`exit` command | Send exit command and wait for `session.isComplete()` |
| Prompt test hangs | Prompt unanswered or code reads `System.in` | Feed input via test terminal or inject an input abstraction |
| Test waits forever for output | Output never arrives or wrong wait condition | Use Awaitility with a short timeout and clear assertions |
| JVM stays alive after tests finish | Unstopped executor, scheduler, or thread | Clean up resources via `@PreDestroy`/`SmartLifecycle` |
| Later test fails due to closed terminal | Closed injected `ShellTestClient` prematurely | Let Spring manage injected clients and scope context cleanup properly |
| Fresh context still sees stale data | State stored in static fields or external stores | Reset external state or isolate resources; `@DirtiesContext` does not clear external state |
| `@DirtiesContext` slows down the suite | Unnecessarily tearing down and rebuilding context per test | Use only when a test genuinely dirties the context |
| Script test hangs | Script waits for a prompt or command never finishes | Supply non-interactive input and avoid prompts in scripts |
| Tests depend on execution order | Unreset mutable singleton state | Use isolated fixtures, reset state, or request fresh contexts |

## 17. Pre-Completion Checklist for Spring Shell Tests

- [ ] Selected `@ShellTest`, `@SpringBootTest`, or unit tests matching the goal.
- [ ] Test context does not unintentionally enable the interactive runner.
- [ ] Every interactive session receives all required prompt inputs.
- [ ] Every interactive session sends `quit`/`exit` or terminates cleanly.
- [ ] Waited on `isComplete()` with a timeout whenever verifying session termination.
- [ ] Manually constructed `ShellTestClient` instances are closed via `close()` or `try-with-resources`.
- [ ] Spring-injected `ShellTestClient` instances remain managed by the Spring context and are not closed prematurely.
- [ ] Tested commands never read `System.in` directly.
- [ ] Prompts have a clear non-interactive path or reject execution when no PTY is present.
- [ ] Used Awaitility and JUnit timeouts instead of `Thread.sleep`.
- [ ] Executors, schedulers, and external clients implement proper lifecycle cleanup.
- [ ] `@DirtiesContext` is scoped appropriately and not overused.
- [ ] Never manually closing a Spring context cached and managed by the TestContext framework.
- [ ] Verified tests run cleanly both in isolation and across the full suite.

## References

1. [Spring Shell 3.3 – Testing Basics](https://docs.spring.io/spring-shell/reference/3.3/testing/basics.html) – interactive and non-interactive testing with `ShellTestClient` and `@ShellTest`.
2. [Spring Shell 3.3 – `ShellTestClient` API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/test/ShellTestClient.html) – terminal client and its `close()` method.
3. [Spring Shell 3.3 – `BaseShellSession` API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/test/ShellTestClient.BaseShellSession.html) – `run`, `write`, `screen`, and `isComplete`.
4. [Spring Shell 3.3 – `ShellContext` API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/context/ShellContext.html) – interaction modes and PTY checks.
5. [Spring Shell 3.3 – Execution](https://docs.spring.io/spring-shell/reference/3.3/execution.html) – shell runners and enable/disable properties.
6. [Spring Shell 3.3 – Context Close](https://docs.spring.io/spring-shell/reference/3.3/customization/contextclose.html) – `spring.shell.context.close` and lifecycle after command completion.
7. [Spring Framework – `@DirtiesContext`](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-dirtiescontext.html) – marking contexts to be closed and evicted from the test cache.

A reliable shell test has a clear start and end: pick the right runner, supply explicit inputs, wait on output with bounded conditions, close interactive sessions cleanly, and let the rightful owner shut down clients and contexts. Keeping `ShellContext`, `ShellTestClient`, and the Spring `ApplicationContext` distinct prevents hanging tests and stops one session's resources from leaking into the next.
