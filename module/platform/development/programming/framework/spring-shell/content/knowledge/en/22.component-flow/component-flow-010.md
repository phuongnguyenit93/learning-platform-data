# Testing Branches, Cancellation, and Default Values

`ComponentFlow` in Spring Shell 3.x chains multiple input components into an interactive workflow. When a flow has branches, confirmations, and default values, merely verifying that the wizard renders is not enough. You must verify that the right component runs, results are stored, declined operations produce no side effects, and default values do not cause users to accidentally confirm an important action.

This lesson uses the Spring Shell 3.3.x `ComponentFlow` API. The focus includes `next(...)`, `defaultValue(...)`, `resultValue(...)`, `ResultMode`, `ComponentFlowResult`, as well as the `@ShellTest` and `ShellTestClient` test suite.

## 1. Structure of a ComponentFlow

A flow is constructed using `ComponentFlow.Builder`. Each component has a unique ID; the builder adds components in their default order. You can change the execution path using `next(...)`.

Commonly used components:

| Builder method | Input type | Return value |
|---|---|---|
| `withStringInput(id)` | Text input | `String` |
| `withPathInput(id)` | Path input | `String` |
| `withConfirmationInput(id)` | Yes/no confirmation | `Boolean` |
| `withSingleItemSelector(id)` | Single-item selection | A single selected item |
| `withMultiItemSelector(id)` | Multi-item selection | List of selected items |

Simple example:

```java
import org.springframework.shell.component.flow.ComponentFlow;
import org.springframework.stereotype.Component;

@Component
public class SetupWizard {

    private final ComponentFlow.Builder componentFlowBuilder;

    public SetupWizard(ComponentFlow.Builder componentFlowBuilder) {
        this.componentFlowBuilder = componentFlowBuilder;
    }

    public ComponentFlow.ComponentFlowResult run() {
        ComponentFlow flow = componentFlowBuilder.clone()
            .reset()
            .withStringInput("projectName")
                .name("Project name")
                .defaultValue("demo")
                .and()
            .withConfirmationInput("create")
                .name("Create project?")
                .defaultValue(false)
                .and()
            .build();

        return flow.run();
    }
}
```

`clone().reset()` creates a fresh builder configuration from the injected builder and clears previously configured components. This ensures each wizard run starts from the same definition, avoiding accumulating components if the builder is reused.

`build()` creates the `ComponentFlow`; `run()` executes the flow and returns `ComponentFlowResult`.

## 2. Default order and navigation with next

Without declaring `next(...)`, components run in the order they were added to the builder.

When branching is needed, `next(...)` receives the context of the component that just completed and returns the ID of the next component. This ID must match the ID passed into `withStringInput`, `withConfirmationInput`, or the corresponding builder method.

Example:

```java
import java.util.LinkedHashMap;
import java.util.Map;

Map<String, String> modes = new LinkedHashMap<>();
modes.put("Basic", "basic");
modes.put("Advanced", "advanced");

ComponentFlow flow = componentFlowBuilder.clone()
    .reset()
    .withSingleItemSelector("mode")
        .name("Select configuration mode")
        .selectItems(modes)
        .next(ctx -> ctx.getResultItem().get().getItem())
        .and()
    .withStringInput("basic")
        .name("Project name")
        .defaultValue("demo")
        .and()
    .withStringInput("advanced")
        .name("Project name")
        .defaultValue("demo")
        .and()
    .build();
```

In this example, the selector returns ID `basic` or `advanced`, matching the component with that ID. The unselected component is skipped.

Important rules of `next(...)`:

- Returns a valid ID: the flow jumps to the component with that ID.
- Returns `null`: the flow stops at the current component.
- Returns a non-existent ID: the flow also stops.

Use `null` to represent an intentional stopping point. Do not return a fake ID just to force the flow to stop, as doing so obscures navigation intent.

## 3. Extracting branching decisions into a pure function

When a flow branch depends on a Boolean value or selection, extract the decision into a small function. This function does not read the terminal, call services, or mutate data.

Example decision after confirmation:

```java
static String nextAfterConfirmation(Boolean approved) {
    return Boolean.TRUE.equals(approved) ? "releaseVersion" : null;
}
```

Using it in the builder:

```java
.withConfirmationInput("confirm")
    .name("Confirm deployment?")
    .defaultValue(false)
    .next(ctx -> nextAfterConfirmation(ctx.getResultValue()))
    .and()
.withStringInput("releaseVersion")
    .name("Release version")
    .defaultValue("latest")
    .and()
```

The function uses `Boolean.TRUE.equals(...)` to safely handle `null` values as well. Only `true` proceeds; `false` or `null` both stop the flow.

Extracting the function allows testing branches without setting up a terminal or simulating keystrokes.

## 4. Using confirmation to cancel operations safely

Suppose a wizard collects environment and version before deploying. The user must confirm before calling the service to perform the operation.

```java
import org.springframework.shell.component.context.ComponentContext;
import org.springframework.shell.component.flow.ComponentFlow;
import org.springframework.stereotype.Service;

@Service
public class ReleaseWizard {

    private final ComponentFlow.Builder componentFlowBuilder;
    private final ReleaseService releaseService;

    public ReleaseWizard(
            ComponentFlow.Builder componentFlowBuilder,
            ReleaseService releaseService) {
        this.componentFlowBuilder = componentFlowBuilder;
        this.releaseService = releaseService;
    }

    public String run() {
        ComponentFlow flow = componentFlowBuilder.clone()
            .reset()
            .withStringInput("environment")
                .name("Environment")
                .defaultValue("staging")
                .and()
            .withConfirmationInput("confirm")
                .name("Confirm deployment?")
                .defaultValue(false)
                .next(ctx -> nextAfterConfirmation(ctx.getResultValue()))
                .and()
            .withStringInput("releaseVersion")
                .name("Version")
                .defaultValue("latest")
                .and()
            .build();

        ComponentFlow.ComponentFlowResult result = flow.run();
        ComponentContext<?> values = result.getContext();

        Boolean approved = values.get("confirm", Boolean.class);
        if (!Boolean.TRUE.equals(approved)) {
            return "Deployment operation cancelled.";
        }

        String environment = values.get("environment", String.class);
        String version = values.get("releaseVersion", String.class);

        releaseService.deploy(environment, version);
        return "Deployed " + version + " to " + environment;
    }

    static String nextAfterConfirmation(Boolean approved) {
        return Boolean.TRUE.equals(approved) ? "releaseVersion" : null;
    }
}
```

When the user chooses `No`, `nextAfterConfirmation` returns `null`, so the `releaseVersion` component does not run. After `flow.run()` completes, the code reads the `confirm` result; if the value is not `true`, the method returns immediately and does not call `releaseService.deploy(...)`.

This is how cancellation is represented at the business level:

1. The user declines confirmation.
2. The flow stops before the version input step.
3. The result `confirm=false` is read from the context.
4. The application returns a cancellation message.
5. The service performing the operation is not called.

`ComponentFlowResult` provides `getContext()` to obtain the final flow context. By default, inputs save their results into the context under the component's ID; `storeResult` defaults to `true`. If `storeResult(false)` is set, the component will not automatically store its result in the context, so that value cannot be read in this way.

### 4.1. Stopping a flow does not automatically roll back side effects

`next(null)` only stops subsequent components. It does not roll back operations already executed earlier.

Therefore, do not send emails, write data, create resources, or perform actual deployments inside `preHandler`, `postHandler`, or directly inside `next(...)` if confirmation steps still lie ahead.

Let components collect and confirm data. Invoke the business service only after `flow.run()` finishes and the application verifies that the confirmation result is `true`.

`ComponentFlowResult` has `getContext()`; this API does not provide a separate `isCancelled()` flag. If the application needs to distinguish cancellation, store an explicit confirmation choice or business status in the flow context.

Pressing Ctrl+C or closing the terminal is an interruption at the terminal layer. Do not treat it automatically as a `false` confirmation result; test and handle interruption behavior separately according to how the application launches the shell.

## 5. Default values with defaultValue

`defaultValue(...)` sets the default value for an input component.

Example with a string:

```java
.withStringInput("environment")
    .name("Environment")
    .defaultValue("staging")
    .and()
```

If the user accepts the default value without changing the input, the stored result is `staging`.

With confirmation:

```java
.withConfirmationInput("confirm")
    .name("Confirm data deletion?")
    .defaultValue(false)
    .and()
```

A default value of `false` requires the user to actively choose yes to continue. This is the safe choice for delete, overwrite, release, or environment-change operations.

| Input | Suggested default value | Reason |
|---|---|---|
| Development environment | `dev` | Commonly used value during trials |
| Report format | `json` | Clear output contract |
| New project name | `demo` | Easily recognizable example value |
| Delete confirmation | `false` | Does not execute if user just presses Enter |
| Overwrite confirmation | `false` | Prevents unintended overwrites |
| Production deployment confirmation | `false` | Requires explicit agreement |

Default values should reflect safe, common choices. Do not use `true` as the default for high-impact operations merely to reduce user keystrokes.

## 6. Distinguishing defaultValue, resultValue, and ResultMode

These three APIs have related but distinct roles:

| API | Role |
|---|---|
| `defaultValue(value)` | Sets the default value for the input |
| `resultValue(value)` | Pre-supplies a result value for the component |
| `resultMode(mode)` | Decides how the component handles the `resultValue` |

`ResultMode` has two values:

- `VERIFY`: passes `resultValue` into the component for the user to verify. Typically the value is set as the default, and the user can proceed or modify it.
- `ACCEPT`: automatically accepts `resultValue`, skips running the component, and stores the value as the result.

Example asking the user to verify a default environment:

```java
import org.springframework.shell.component.flow.ResultMode;

.withStringInput("environment")
    .name("Deployment environment")
    .resultValue("staging")
    .resultMode(ResultMode.VERIFY)
    .and()
```

Example automatically accepting a system-determined environment:

```java
.withStringInput("environment")
    .name("Deployment environment")
    .resultValue("staging")
    .resultMode(ResultMode.ACCEPT)
    .and()
```

With `ACCEPT`, the component is skipped and `staging` is placed into the result. With `VERIFY`, the component still runs so the user can inspect the pre-filled value.

Do not use `ACCEPT` on a destructive operation's confirmation step if the goal is to require user consent. When user review is needed, run the confirmation component with a `false` default and verify the result before executing business logic.

## 7. Reading and checking flow results

`ComponentFlow.run()` returns `ComponentFlow.ComponentFlowResult`. The result provides `getContext()` to retrieve values stored by component ID.

Example:

```java
ComponentFlow.ComponentFlowResult result = flow.run();
ComponentContext<?> context = result.getContext();

String environment = context.get("environment", String.class);
Boolean approved = context.get("confirm", Boolean.class);

if (!Boolean.TRUE.equals(approved)) {
    // Stop business execution because the user did not confirm.
    return;
}

// Use only confirmed values.
releaseService.deploy(environment);
```

You can read values in the desired type via `get(key, type)`. This avoids manual casting and clarifies the data type the application expects.

A few notes:

- The ID in `get(...)` must match the ID passed to the builder.
- Results are auto-stored only if `storeResult` is enabled; the default is `true`.
- If a branch was skipped, do not assume the component in that branch produced a value.
- Always check values that might be `null` before using them.
- Never execute business logic simply because the flow finished; always verify confirmation status and required data.

## 8. Unit testing navigation functions

Because `nextAfterConfirmation` does not depend on a terminal or Spring context, it can be tested directly with JUnit.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import org.junit.jupiter.api.Test;

class ReleaseWizardTests {

    @Test
    void approvedMovesToVersionInput() {
        assertEquals(
            "releaseVersion",
            ReleaseWizard.nextAfterConfirmation(true)
        );
    }

    @Test
    void declinedStopsFlow() {
        assertNull(
            ReleaseWizard.nextAfterConfirmation(false)
        );
    }

    @Test
    void missingConfirmationAlsoStopsFlow() {
        assertNull(
            ReleaseWizard.nextAfterConfirmation(null)
        );
    }
}
```

Three required cases:

1. `true`: proceeds to the version input component.
2. `false`: stops the flow.
3. `null`: safely stops the flow.

If a flow has more branches, extract each decision into a small function and test all possible input values. You do not need a terminal to test a pure navigation function.

## 9. Testing interactive flows with ShellTestClient

Spring Shell 3.3 provides `@ShellTest` and `ShellTestClient` to simulate terminal sessions.

Example testing a flow:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.autoconfigure.ShellTest;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.ContextConfiguration;
import java.time.Duration;

import static org.awaitility.Awaitility.await;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.ArgumentMatchers.anyString;

@ShellTest
@ContextConfiguration(classes = ReleaseWizardApplication.class)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)
class ReleaseWizardInteractiveTests {

    @Autowired
    private ShellTestClient client;

    @MockBean
    private ReleaseService releaseService;

    @Test
    void defaultNoCancelsRelease() {
        ShellTestClient.InteractiveShellSession session =
            client.interactive().run();

        session.write(
            session.writeSequence()
                .command("release wizard")
                .build()
        );

        await().atMost(Duration.ofSeconds(2)).untilAsserted(() ->
            ShellAssertions.assertThat(session.screen())
                .containsText("Environment")
        );

        // Accept the default value "staging".
        session.write(
            session.writeSequence()
                .carriageReturn()
                .build()
        );

        await().atMost(Duration.ofSeconds(2)).untilAsserted(() ->
            ShellAssertions.assertThat(session.screen())
                .containsText("Confirm deployment?")
        );

        // Accept the default confirmation value false.
        session.write(
            session.writeSequence()
                .carriageReturn()
                .build()
        );

        await().atMost(Duration.ofSeconds(2)).untilAsserted(() ->
            ShellAssertions.assertThat(session.screen())
                .containsText("Deployment operation cancelled.")
        );

        verify(releaseService, never())
            .deploy(anyString(), anyString());
    }
}
```

The example assumes `releaseService` is provided as a mock in the test context and the `release wizard` command calls `ReleaseWizard.run()`.

`ShellTestClient` provides an interactive session and input writing methods. `ShellWriteSequence` can construct keystroke sequences with `text(...)`, `carriageReturn()`, or `command(...)`. `ShellAssertions` checks the content displayed on `ShellScreen`.

Terminal interaction can be asynchronous. In asynchronous tests, wait for the prompt to appear before sending the next keystroke and use a finite timeout rather than reading the screen immediately after writing.

### 9.1. Cases to cover in integration testing

| Case | Simulated input | Result to verify |
|---|---|---|
| Use default environment | Press Enter at environment input | Context contains `staging` |
| Decline confirmation | Press Enter when default is `false` | Flow stops, service is not called |
| Accept confirmation | Choose `true` | Version input component appears |
| Advanced branch | Choose `advanced` | Only the `advanced` component runs |
| Verified default value | Use `ResultMode.VERIFY` | Component displays pre-filled value |
| Auto-accepted value | Use `ResultMode.ACCEPT` | Component is skipped and value is stored |
| Missing data | Required result is absent | Service is not called with `null` values |

Verify both output and side effects. A “Cancelled” message alone is not enough to prove the operation was blocked; verify that the service was not called or that the repository was not modified.

## 10. Testing each branch of a selector

For flows with multiple choices, each choice should be tested individually.

Example selector navigating to `basic` or `advanced`:

```java
import java.util.LinkedHashMap;
import java.util.Map;

Map<String, String> modes = new LinkedHashMap<>();
modes.put("Basic", "basic");
modes.put("Advanced", "advanced");

ComponentFlow flow = componentFlowBuilder.clone()
    .reset()
    .withSingleItemSelector("mode")
        .name("Configuration mode")
        .selectItems(modes)
        .next(ctx -> ctx.getResultItem().get().getItem())
        .and()
    .withStringInput("basic")
        .name("Project name")
        .defaultValue("demo")
        .and()
    .withStringInput("advanced")
        .name("Project name")
        .defaultValue("demo")
        .and()
    .build();
```

You can extract the selection mapping into a pure function if it needs standalone testing. For interactive tests, simulate each selection on `ShellTestClient`, then verify that the chosen component's prompt appears and the other branch's prompt does not.

Do not only test the selected branch. Verify that the other branch is genuinely skipped, especially when branches can lead to different write operations.

## 11. Common pitfalls when testing ComponentFlow

**Returning the wrong ID in `next(...)`.** An ID that does not match a component ID causes the flow to stop. Choose short, clear IDs and use constants if multiple places reference them.

**Treating `next(null)` as a rollback.** It only stops subsequent components. Any side effects already executed remain. Only call services after confirmation succeeds.

**Setting `defaultValue(true)` for dangerous confirmations.** Users may accept the default without reading carefully. Use `false` for deletions, overwrites, or deployments.

**Confusing `defaultValue` with `ResultMode.ACCEPT`.** `defaultValue` sets the default input value; `ACCEPT` skips the component and automatically accepts `resultValue`.

**Disabling `storeResult` while still reading context.** When `storeResult(false)` is set, the result is not automatically saved into `ComponentContext`. Do not expect `getContext().get(id, type)` to return that value.

**Reading values from an unexecuted branch.** A skipped component does not necessarily have a result. Check the branch and `null` values before using them.

**Sharing a builder that accumulated components.** When creating multiple flows from a reused builder, call `clone().reset()` before declaring a new flow.

**Testing only the navigation function.** Unit tests do not catch prompt bugs, input order issues, or component misconfiguration. Add interactive tests using `ShellTestClient`.

**Not waiting for terminal updates.** Shell tests are asynchronous. Wait for prompts or output with a finite timeout before sending the next input or asserting.

**Asserting only messages.** Verify side effects with mocks or data state to be sure the operation was actually cancelled.

## 12. Checklist before finalizing a flow

- [ ] Each component has a unique and recognizable ID.
- [ ] Default builder order matches the intended flow.
- [ ] Every `next(...)` returns only a valid ID or intentional `null`.
- [ ] Branches have separate tests for each outcome.
- [ ] Navigation functions do not call services or produce side effects.
- [ ] Confirmations for dangerous operations have `defaultValue(false)`.
- [ ] `defaultValue`, `resultValue`, and `ResultMode` are properly distinguished.
- [ ] `ResultMode.ACCEPT` is used only when genuinely intending to skip input.
- [ ] `storeResult` is enabled when the application needs to read values from the flow context.
- [ ] The `confirm` result is checked before calling the service.
- [ ] Skipped branches are not assumed to have results.
- [ ] Unit tests exist for navigation functions.
- [ ] Interactive tests exist using `@ShellTest` and `ShellTestClient`.
- [ ] Tests verify both messages and side effects.
- [ ] Asynchronous terminal tests use finite timeouts.
- [ ] Every new flow starts from a reset builder.

## 13. Official references

- [Spring Shell 3.3.3 — Flow](https://www.spring-doc.cn/spring-shell/3.3.3/components_flow_index.en.html): component execution order, navigation with `next(...)`, and `ComponentFlowResult` results.
- [Spring Shell 3.3 API — ComponentFlow.Builder](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/ComponentFlow.Builder.html): creating, cloning, resetting, and adding components to a flow.
- [Spring Shell 3.3 API — ComponentFlowResult](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/ComponentFlow.ComponentFlowResult.html): retrieving context after a flow runs.
- [Spring Shell 3.3 API — StringInputSpec](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/StringInputSpec.html): `defaultValue`, `resultValue`, `resultMode`, `storeResult`, and `next`.
- [Spring Shell 3.3 API — ConfirmationInputSpec](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/ConfirmationInputSpec.html): default value, result storage, and post-confirmation navigation.
- [Spring Shell 3.3 API — ResultMode](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/ResultMode.html): difference between `ACCEPT` and `VERIFY`.
- [Spring Shell 3.3 API — ComponentContext](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/context/BaseComponentContext.html): reading and writing results in context.
- [Spring Shell 3.3 API — ShellTest](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/test/autoconfigure/ShellTest.html), [ShellTestClient](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/test/ShellTestClient.html), and [ShellWriteSequence](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/test/ShellWriteSequence.html): simulating terminal sessions and input in tests.
- [Spring Shell 3.3 API — ShellAssertions](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/test/ShellAssertions.html): verifying content displayed on the shell screen.

When testing `ComponentFlow`, verify path traversal, stored data, and business side effects simultaneously. `next(...)` determines whether the flow continues or stops; `defaultValue(...)` shapes initial choices; `ResultMode` decides whether a value requires user verification or is accepted automatically. An operation should execute only after the flow finishes with a valid confirmation result.
