# ConfirmationInput for Confirmation Prompts

When a command is about to perform an operation with significant impact, the application can ask the user for confirmation before proceeding. Spring Shell 3.x provides `ConfirmationInput`, a simple interactive component with a yes or no choice. The result is a Boolean value so the command can decide whether to invoke the business logic or cancel the operation.

Suitable examples include deleting an environment, overwriting a file, revoking permissions, cancelling an order, or applying configuration to a live system. For actions that could cause data loss, you should set the default to `false` so the user must actively confirm.

## 1. What is ConfirmationInput?

`ConfirmationInput` belongs to the `org.springframework.shell.component` package. This component asks a yes/no confirmation question and returns a `Boolean`. It fits when a command needs to ask for a binary decision right inside an interactive shell session.

| Component | Role |
|---|---|
| `ConfirmationInput` | Displays the prompt and receives the confirmation choice |
| `Terminal` | Provides the terminal for reading and rendering interaction |
| `name` | Name or identifying prompt text displayed to the user |
| `defaultValue` | Default selection: `true` or `false` |
| `ConfirmationInputContext` | Context passed in when running and holding the result |
| `getResultValue()` | Retrieves the Boolean result after the component finishes |

This component only answers whether the user agrees or not. It does not delete data itself, check permissions, validate environment names, or call services. The command remains responsible for handling the result and executing business logic in the proper order.

## 2. Obtaining the required dependencies

In Spring Shell 3.1.x's legacy annotation model, the command class can extend `AbstractShellComponent`. This base class provides the components that `ConfirmationInput` needs:

- `getTerminal()` returns the shell's terminal.
- `getResourceLoader()` provides the resource loader for templates.
- `getTemplateExecutor()` provides the template execution engine.

Main imports:

~~~java
import org.springframework.shell.component.ConfirmationInput;
import org.springframework.shell.component.ConfirmationInput.ConfirmationInputContext;
import org.springframework.shell.standard.AbstractShellComponent;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;
~~~

`ConfirmationInput` needs a terminal to receive user input. After creating the component, the official Spring Shell examples also attach `ResourceLoader` and `TemplateExecutor` before calling `run(...)`, so the component can load and build its UI from built-in templates.

## 3. Creating a confirmation prompt

The common constructor accepts the terminal, prompt text, and default value:

~~~java
ConfirmationInput confirmation = new ConfirmationInput(
        getTerminal(),
        "Do you want to continue?",
        false);
~~~

The last parameter is `defaultValue`:

- `true`: the default choice is yes/agree.
- `false`: the default choice is no/disagree.

For delete or overwrite operations, use `false`. For low-risk and reversible actions, the application may choose another default if appropriate for the workflow.

After creating the component, configure the resource loader and template executor, then run it:

~~~java
confirmation.setResourceLoader(getResourceLoader());
confirmation.setTemplateExecutor(getTemplateExecutor());

ConfirmationInputContext context =
        confirmation.run(ConfirmationInputContext.empty());

Boolean accepted = context.getResultValue();
~~~

`run(...)` starts the interactive loop, displays the prompt status, and returns `ConfirmationInputContext` once finished. `getResultValue()` returns the Boolean choice. The context also provides `defaultValue` and `model` so templates or renderers can read the state.

## 4. Using the result to guard a delete operation

The following example asks for confirmation before deleting an environment. The service is only invoked when the result is `true`:

~~~java
@ShellComponent
public class EnvironmentCommands extends AbstractShellComponent {

    private final EnvironmentService environmentService;

    public EnvironmentCommands(EnvironmentService environmentService) {
        this.environmentService = environmentService;
    }

    @ShellMethod(
            key = "environment delete",
            value = "Delete an environment after confirmation.")
    public String delete(
            @ShellOption(value = "--name") String environmentName) {

        ConfirmationInput confirmation = new ConfirmationInput(
                getTerminal(),
                "Confirm deleting environment " + environmentName + "?",
                false);

        confirmation.setResourceLoader(getResourceLoader());
        confirmation.setTemplateExecutor(getTemplateExecutor());

        ConfirmationInputContext context =
                confirmation.run(ConfirmationInputContext.empty());

        if (!Boolean.TRUE.equals(context.getResultValue())) {
            return "Cancelled deleting environment " + environmentName + ".";
        }

        environmentService.delete(environmentName);
        return "Deleted environment " + environmentName + ".";
    }
}
~~~

Execution flow:

1. The parser reads `--name` and passes the environment name into the command.
2. The command displays the confirmation prompt defaulting to `false`.
3. The user chooses yes or no.
4. If the result is not `true`, the command returns a cancellation message and does not call the service.
5. Only if the result is `true` does the command call `environmentService.delete(...)`.

`Boolean.TRUE.equals(...)` keeps the decision branch safe when the returned value might be `null`: only `true` allows the operation to proceed. This is appropriate for operations with hard-to-reverse side effects.

## 5. Choosing an appropriate default value

The default value directly affects how users confirm actions. Choose it based on the risk level of the action:

| Operation | Suggested Default | Reason |
|---|---|---|
| Delete environment | `false` | Can cause loss of resources or data |
| Overwrite config file | `false` | Can replace existing contents |
| Revoke access | `false` | Can disrupt users or services |
| Cancel confirmed order | `false` | Can impact business workflows |
| Open help page or preview | `true` may be suitable | Action does not modify data |

Do not choose a default of `true` merely to save a keystroke. Users may accept the default without carefully reading the prompt; for dangerous actions, defaulting to decline reduces the risk of accidental execution.

## 6. Using ConfirmationInput in ComponentFlow

When multiple interactive steps are needed, confirmation can be combined with other components using `ComponentFlow`. Spring Shell 3.1.3 demonstrates `withConfirmationInput(id)` in the builder alongside string input, path input, and selector components.

~~~java
ComponentFlow flow = componentFlowBuilder.clone()
        .reset()
        .withStringInput("environment")
            .name("Environment name")
            .and()
        .withConfirmationInput("confirmDelete")
            .name("Confirm deleting environment?")
            .and()
        .build();

ComponentFlow.ComponentFlowResult result = flow.run();
~~~

Each component has an ID for the flow to identify it. Declaration order is the normal execution order; you can use `next(...)` on components supporting navigation to pick the next step based on the prior result. `flow.run()` returns `ComponentFlowResult` so the command can process the results of the entire flow.

For a single simple question, creating `ConfirmationInput` directly is usually more concise. Use `ComponentFlow` when you need to combine multiple input steps or branch between steps.

## 7. Distinguishing confirmation prompts from Boolean options

A Boolean option such as `--yes` and `ConfirmationInput` serve two different scenarios:

| Input Mechanism | Suitable When |
|---|---|
| `ConfirmationInput` | The user is in an interactive terminal and needs to answer when the command runs |
| `--yes` option | A script, CI/CD pipeline, or caller has already decided up front and needs non-interactive execution |

`ConfirmationInput` opens the terminal's input-reading loop. Do not invoke it in a non-interactive task or automated script because there is no user to answer and the process may hang waiting for input. For automated workflows, design commands to require an explicit confirmation flag such as `--yes`, check the flag before performing side effects, and return a helpful error if the flag was not supplied.

Do not automatically treat missing input as agreement. If there is no valid answer, the operation must stop.

## 8. Considerations when designing prompts

**State the action and target clearly.** Asking `Are you sure?` does not tell the user what will happen. Asking `Confirm deleting environment staging?` is much more specific.

**Ask immediately before the side effect.** Do not ask for confirmation too early and then perform many other steps before deleting; state can change during that interval.

**Check business preconditions before prompting.** Validate the environment name, user permissions, and current state before requesting confirmation. A confirmation prompt does not replace validation or authorization.

**Do not retry the operation after rejection.** The rejection branch should return a clear message and finish the command without invoking the service.

**Do not treat confirmation as a security mechanism.** `ConfirmationInput` only records the choice of whoever is using the terminal. It does not prove identity, access rights, or the intent of a specific person.

## 9. Testing commands with confirmation

You should test both decision branches and verify that the service is not called when the user declines:

| Scenario | Expected Result |
|---|---|
| User confirms `true` | Service is called exactly once with the expected target |
| User selects `false` | Command returns cancellation message; service is not called |
| Result value is `null` | Command performs no side effects |
| Default is `false` | Prompt starts with decline selected by default |
| Invalid target name | Validation rejects before performing the operation |
| Non-interactive run without `--yes` | Command stops and requires explicit confirmation; does not wait for terminal input |

You can extract the decision logic into a small method to unit-test without a terminal. Afterward, test interactively in a terminal or using Spring Shell's test support to confirm the component renders and routes results into the right branch.

## 10. Common mistakes

| Symptom | Possible Cause | How to Fix |
|---|---|---|
| Component does not render template properly | `ResourceLoader` or `TemplateExecutor` not set | Configure both before `run(...)` |
| Cannot read the selection | `run(...)` not called or `getResultValue()` not read | Run the component and read the result from context |
| Operation still occurs when user declines | Service called before checking Boolean | Only call service inside the `true` confirmation branch |
| Dangerous action accepted immediately | Default value is `true` | Set default to `false` |
| Automated script hangs indefinitely | Command invokes interactive component when nobody is answering | Use an explicit confirmation option like `--yes` for non-interactive runs |
| Prompt is confusing | Prompt only asks generically | Explicitly state the action and target that will be affected |
| Using confirmation instead of permission checks | Confusing consent with authorization | Check permissions in the service or security layer before side effects |

## 11. Package differences when upgrading to Spring Shell 4.x

This lesson uses the Spring Shell 3.x interactive component API:

~~~java
import org.springframework.shell.component.ConfirmationInput;
~~~

In Spring Shell 4.x, JLine components moved to the `org.springframework.shell.jline.tui.component` package and the JLine module was split from `spring-shell-core`. Applications must use the correct JLine dependency and 4.x package:

~~~java
import org.springframework.shell.jline.tui.component.ConfirmationInput;
~~~

Do not mix 3.x `ConfirmationInput` with 4.x component contexts or support classes. When upgrading, update imports, dependencies, and re-run interactive tests against the exact terminal runner the application uses.

## 12. Implementation workflow

1. Identify the operation requiring user confirmation and check whether it is reversible.
2. Choose a prompt that clearly states both the action and the affected target.
3. Create `ConfirmationInput` with `Terminal`, prompt message, and default value.
4. Attach `ResourceLoader` and `TemplateExecutor`.
5. Call `run(ConfirmationInputContext.empty())` and read `getResultValue()`.
6. Invoke the service only when the result is `true`; if declined, return a cancellation message.
7. For scripts and CI/CD, use an explicit confirmation option instead of opening an interactive prompt.
8. Test yes, no, default, and non-interactive environment scenarios.

## 13. Summary

`ConfirmationInput` is Spring Shell 3.x's yes/no component. It accepts a terminal, prompt text, and default value, then runs with `ConfirmationInputContext` to return a Boolean value. The command must configure the resource loader and template executor, read the result via `getResultValue()`, and then decide whether to run the business logic.

For destructive or hard-to-reverse operations, default to `false`, check `Boolean.TRUE` before side effects, and return a clear message when the user declines. This component is meant for terminal interaction; automated scripts should use an explicit confirmation option such as `--yes`. When upgrading to Spring Shell 4.x, update component packages to the corresponding JLine module.

## References

- [Spring Shell 3.1.3 Reference Documentation — Confirmation](https://docs.spring.io/spring-shell/docs/3.1.3/docs/index.html) — section 8.2.5 Confirmation, examples for creating the component, running the context, and retrieving results.
- [Spring Shell 3.1.x ConfirmationInput API](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/component/package-summary.html) — package containing `ConfirmationInput` and `ConfirmationInputContext`.
- [Spring Shell 3.1.x AbstractShellComponent API](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/standard/AbstractShellComponent.html) — accessing `Terminal`, `ResourceLoader`, and `TemplateExecutor`.
- [Spring Shell 3.1.3 Reference Documentation — Component Flow](https://docs.spring.io/spring-shell/docs/3.1.3/docs/index.html) — section 8.1 Flow, `withConfirmationInput(...)` examples in interactive flows.
- [Spring Shell 4.0.2 Confirmation Documentation](https://docs.spring.io/spring-shell/reference/components/ui/confirmation.html) — usage of the confirmation component in the 4.x branch.
- [Spring Shell 4.x Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide) — JLine module and dependency changes when upgrading from 3.x to 4.x.
