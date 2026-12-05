# Separating Data Collection, Confirmation, and Business Execution

A command may need to ask the user for several pieces of information before performing an important operation. If you read input, validate business rules, and write data directly inside each input callback, the command becomes hard to test and prone to producing side effects before the user has finished.

Spring Shell 3.x's **ComponentFlow** groups multiple input components into an interactive flow. The command can collect values, extract them from the flow result, validate the data, present a preview, ask for confirmation, and only then call the business service.

ComponentFlow is responsible for orchestrating the UI and holding step results. The business service remains responsible for authorization checks, rule validation, transaction management, and executing the operation. Separating these two concerns gives the user an opportunity to review and cancel the request before any data is changed.

## 1. Dividing a command into stages

An interactive command can be organized into four stages:

1. **Collection:** ask for needed values such as version, environment, path, or selections.
2. **Validation:** convert data into a request object and check format, completeness, and pre-checkable business rules.
3. **Confirmation:** present what will be executed and ask whether the user wants to continue.
4. **Execution:** call the service only when the user confirms; the service performs final checks and the business operation.

~~~mermaid
flowchart TD
    A["User invokes command"] --> B["ComponentFlow collects data"]
    B --> C["ComponentContext holds results"]
    C --> D["Create request object"]
    D --> E{"Data valid?"}
    E -->|No| F["Return error message"]
    E -->|Yes| G["Display preview"]
    G --> H["ComponentFlow asks confirmation"]
    H --> I{"User agrees?"}
    I -->|No| J["Exit without calling service"]
    I -->|Yes| K["Call application service"]
    K --> L["Service performs final checks and executes"]
    L --> M["Return command result"]
~~~

The key point is not calling a write service while the user is still entering data. If the user changes their mind at the confirmation step, the command exits without triggering any business operation.

## 2. What components does ComponentFlow provide?

In Spring Shell 3.x, **ComponentFlow** can combine common input components:

| Builder method | Component | Commonly used result data |
|---|---|---|
| **withStringInput(id)** | Enter a string | String |
| **withPathInput(id)** | Enter a path | String containing the path |
| **withConfirmationInput(id)** | Yes/no question | Boolean |
| **withSingleItemSelector(id)** | Select one item | String value of the selected item |
| **withMultiItemSelector(id)** | Select multiple items | List of Strings |

Each component is identified by an **id**. This ID is used to retrieve results from the shared context after the flow runs.

A component can configure display name, default value, selection items, renderer, and handlers. Example:

~~~java
ComponentFlow flow = componentFlowBuilder.clone()
        .reset()
        .withStringInput("projectName")
            .name("Project name")
            .defaultValue("demo")
            .and()
        .withConfirmationInput("continue")
            .name("Continue?")
            .defaultValue(false)
            .and()
        .build();
~~~

**name()** is the display label shown to the user; the string passed into **withStringInput()** or **withConfirmationInput()** is the ID used to retrieve the result. These two values serve different roles and should not be confused.

## 3. Creating a flow with the builder

Spring Shell Boot auto-configures a **ComponentFlow.Builder** bean. You can inject the builder into a command component via constructor. The builder is configured with prototype scope; when creating a flow, the documentation recommends calling **clone().reset()** to start a fresh configuration.

~~~java
import org.springframework.shell.component.flow.ComponentFlow;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class SetupCommands {

    private final ComponentFlow.Builder componentFlowBuilder;

    public SetupCommands(ComponentFlow.Builder componentFlowBuilder) {
        this.componentFlowBuilder = componentFlowBuilder;
    }

    @ShellMethod(key = "setup wizard", value = "Collect configuration details.")
    public String setup() {
        ComponentFlow flow = componentFlowBuilder.clone()
                .reset()
                .withStringInput("projectName")
                    .name("Project name")
                    .defaultValue("demo")
                    .and()
                .withConfirmationInput("confirm")
                    .name("Confirm configuration?")
                    .defaultValue(false)
                    .and()
                .build();

        ComponentFlow.ComponentFlowResult result = flow.run();
        String projectName =
                result.getContext().get("projectName", String.class);
        Boolean confirmed =
                result.getContext().get("confirm", Boolean.class);

        if (!Boolean.TRUE.equals(confirmed)) {
            return "Configuration cancelled.";
        }

        return "Confirmed project " + projectName;
    }
}
~~~

Steps execute in the order added to the builder. **build()** creates the flow; **run()** begins rendering components and waiting for input. The returned result is a **ComponentFlowResult**, from which **ComponentContext** can be obtained via **getContext()**.

The example above only illustrates creating a flow and reading results. In a real application, validate data before confirmation and call the service only after receiving a Boolean **true**.

## 4. Collecting data and converting it into a request object

Do not make the application service depend directly on **ComponentContext**. Context is a UI-facing data structure; a request object is the input contract of the business layer.

Example: a deployment command requires version, environment, and notes:

~~~java
public record DeploymentRequest(
        String version,
        String environment,
        String changeNote) {
}
~~~

Flow collecting the fields:

~~~java
import java.util.List;

import org.springframework.shell.component.context.ComponentContext;
import org.springframework.shell.component.flow.ComponentFlow;
import org.springframework.shell.component.flow.SelectItem;

List<SelectItem> environments = List.of(
        SelectItem.of("Staging", "staging"),
        SelectItem.of("Production", "production")
);

ComponentFlow collectionFlow = componentFlowBuilder.clone()
        .reset()
        .withStringInput("version")
            .name("Version")
            .and()
        .withSingleItemSelector("environment")
            .name("Environment")
            .selectItems(environments)
            .and()
        .withStringInput("changeNote")
            .name("Change note")
            .and()
        .build();

ComponentContext<?> values = collectionFlow.run().getContext();

String version = values.get("version", String.class);
String environment = values.get("environment", String.class);
String changeNote = values.get("changeNote", String.class);
~~~

**SelectItem.of(name, item)** separates the display label from the value the application receives. The user sees **Production**, while the request receives the stable value **production**. Do not use translated labels or display text as business identifiers.

After retrieving values, the command builds the request:

~~~java
if (version == null || version.isBlank() || environment == null) {
    return "Missing version or deployment environment.";
}

DeploymentRequest request = new DeploymentRequest(
        version.strip(),
        environment,
        changeNote == null ? "" : changeNote.strip()
);
~~~

Spring Shell 3.3's **StringInputSpec** does not provide a **required()** method on the builder. Therefore, do not assume a string input field is automatically mandatory merely because it is declared in the flow. Validate values after collection and return a clear error if data is missing.

## 5. Validating data before asking for confirmation

Input validation can be split into two layers:

- **Input data checks:** empty strings, version format, non-existent paths, unsupported selections.
- **Pre-checkable business rules:** whether deployment to the environment is allowed, whether the version is valid, whether the user is permitted to request the operation.

For example, the command invokes a policy validator before opening the confirmation step:

~~~java
List<String> problems = deploymentPolicy.validate(request);
if (!problems.isEmpty()) {
    return "Cannot proceed: " + String.join("; ", problems);
}
~~~

This validator does not perform the deployment. It simply returns issues that must be resolved so the command can stop before asking for confirmation.

Do not treat pre-confirmation checks as a final guarantee. System state can change between the moment the user views the preview and the moment the service executes. The service must still verify permissions, current conditions, and business rules inside the transaction or at execution time.

## 6. Displaying a preview and asking confirmation separately

After collecting and validating, the command can display what will be executed. For commands extending **AbstractShellComponent**, you can use the shell's current terminal:

~~~java
getTerminal().writer().println("Deployment request:");
getTerminal().writer().println("  Version: " + request.version());
getTerminal().writer().println("  Environment: " + request.environment());
getTerminal().writer().println("  Note: " + request.changeNote());
getTerminal().writer().flush();
~~~

Then create a separate confirmation flow:

~~~java
ComponentFlow confirmationFlow = componentFlowBuilder.clone()
        .reset()
        .withConfirmationInput("confirmed")
            .name("Do you want to start the deployment?")
            .defaultValue(false)
            .and()
        .build();

ComponentContext<?> confirmation =
        confirmationFlow.run().getContext();
Boolean confirmed = confirmation.get("confirmed", Boolean.class);

if (!Boolean.TRUE.equals(confirmed)) {
    return "Deployment request cancelled.";
}
~~~

Set **defaultValue(false)** so pressing Enter does not accidentally approve an impactful operation. Proceed only when the confirmation value is **Boolean.TRUE**; checking with **Boolean.TRUE.equals()** also safely handles null values.

The confirmation flow does not invoke the service. It only captures the user's decision and returns the result to the command.

## 7. Executing business logic after confirmation

Only after the user agrees does the command invoke the application service:

~~~java
deploymentService.deploy(request);
return "Deployment request submitted.";
~~~

The service receives **DeploymentRequest**, not **ComponentFlow**, **ComponentContext**, or the builder. As a result, the service can be reused from a REST API, background job, message consumer, or another interface.

The service should be responsible for:

- Checking permission to perform the operation.
- Verifying resource state at execution time.
- Enforcing business rules and transactions.
- Handling errors, retries, and idempotency if the operation may be resubmitted.
- Returning business results for the command to present to the user.

Confirmation is only confirmation of intent at interaction time. It does not replace authorization, transactions, or state verification inside the service.

## 8. Complete example: collect, confirm, deploy

The example below combines these stages into one command. **DeploymentPolicy** and **DeploymentService** are application-defined components.

The business contracts can be declared as follows:

~~~java
import java.util.List;

public record DeploymentRequest(
        String version,
        String environment,
        String changeNote) {
}

public interface DeploymentPolicy {
    List<String> validate(DeploymentRequest request);
}

public interface DeploymentService {
    void deploy(DeploymentRequest request);
}
~~~

~~~java
import java.util.List;

import org.springframework.shell.component.context.ComponentContext;
import org.springframework.shell.component.flow.ComponentFlow;
import org.springframework.shell.component.flow.SelectItem;
import org.springframework.shell.standard.AbstractShellComponent;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class DeploymentCommands extends AbstractShellComponent {

    private final ComponentFlow.Builder componentFlowBuilder;
    private final DeploymentPolicy deploymentPolicy;
    private final DeploymentService deploymentService;

    public DeploymentCommands(
            ComponentFlow.Builder componentFlowBuilder,
            DeploymentPolicy deploymentPolicy,
            DeploymentService deploymentService) {
        this.componentFlowBuilder = componentFlowBuilder;
        this.deploymentPolicy = deploymentPolicy;
        this.deploymentService = deploymentService;
    }

    @ShellMethod(
            key = "deploy wizard",
            value = "Collect and confirm a deployment request."
    )
    public String deployWizard() {
        List<SelectItem> environments = List.of(
                SelectItem.of("Staging", "staging"),
                SelectItem.of("Production", "production")
        );

        ComponentFlow collectionFlow = componentFlowBuilder.clone()
                .reset()
                .withStringInput("version")
                    .name("Version")
                    .and()
                .withSingleItemSelector("environment")
                    .name("Environment")
                    .selectItems(environments)
                    .and()
                .withStringInput("changeNote")
                    .name("Change note")
                    .and()
                .build();

        ComponentContext<?> values = collectionFlow.run().getContext();
        String version = values.get("version", String.class);
        String environment = values.get("environment", String.class);
        String changeNote = values.get("changeNote", String.class);

        if (version == null || version.isBlank() || environment == null) {
            return "Missing version or deployment environment.";
        }

        DeploymentRequest request = new DeploymentRequest(
                version.strip(),
                environment,
                changeNote == null ? "" : changeNote.strip()
        );

        List<String> problems = deploymentPolicy.validate(request);
        if (!problems.isEmpty()) {
            return "Cannot proceed: " + String.join("; ", problems);
        }

        getTerminal().writer().println("Deployment request:");
        getTerminal().writer().println("  Version: " + request.version());
        getTerminal().writer().println("  Environment: " + request.environment());
        getTerminal().writer().println("  Note: " + request.changeNote());
        getTerminal().writer().flush();

        ComponentFlow confirmationFlow = componentFlowBuilder.clone()
                .reset()
                .withConfirmationInput("confirmed")
                    .name("Do you want to start the deployment?")
                    .defaultValue(false)
                    .and()
                .build();

        ComponentContext<?> confirmation =
                confirmationFlow.run().getContext();
        Boolean confirmed = confirmation.get("confirmed", Boolean.class);

        if (!Boolean.TRUE.equals(confirmed)) {
            return "Deployment request cancelled.";
        }

        deploymentService.deploy(request);
        return "Deployment request submitted.";
    }
}
~~~

This flow has a clear boundary: the first flow only collects data; the policy validates the request; the command presents a preview; the second flow captures confirmation; the service runs only after the user agrees.

If the user selects Production but cancels at the final step, **deploymentService.deploy()** is not called. This is an important behavior to verify with tests.

## 9. Storing results in ComponentContext

Each builder method takes an ID. By default, the component saves its result into **ComponentContext** under that ID. Example:

~~~java
ComponentContext<?> context = flow.run().getContext();

String projectName = context.get("projectName", String.class);
Boolean confirmed = context.get("confirm", Boolean.class);
~~~

Related methods:

| API | Role |
|---|---|
| **ComponentFlow.run()** | Run the flow and return the result |
| **ComponentFlowResult.getContext()** | Get the shared context after execution |
| **ComponentContext.get(id, type)** | Retrieve value by ID and cast to type |
| **ComponentContext.containsKey(id)** | Check whether a component has stored a result |
| **storeResult(false)** | Do not automatically put component result into shared context |

**storeResult()** defaults to **true**. If **storeResult(false)** is set, you cannot assume the result is still present in the shared context. In that case, use a handler or retrieve the component's own context as appropriate.

If a flow has branches, some components may not execute. When reading results, check **containsKey()** or handle null rather than assuming every ID has a value.

## 10. Sequential execution and branching with next()

By default, components run in the order added to the builder. When you need to skip or jump to another step, use **next()** to return the ID of the next component.

Example where the user chooses to use the default configuration or enter a custom configuration:

~~~java
import java.util.List;

ComponentFlow flow = componentFlowBuilder.clone()
        .reset()
        .withSingleItemSelector("source")
            .name("Configuration source")
            .selectItems(List.of(
                    SelectItem.of("Use default", "review"),
                    SelectItem.of("Enter custom", "customValue")
            ))
            .next(context -> context.getResultItem()
                    .map(item -> item.getItem())
                    .orElse(null))
            .and()
        .withStringInput("customValue")
            .name("Custom value")
            .next(context -> "review")
            .and()
        .withConfirmationInput("review")
            .name("Confirm configuration?")
            .defaultValue(false)
            .and()
        .build();
~~~

If the user chooses **Use default**, the selector returns ID **review** and skips the custom input step. If they choose **Enter custom**, the flow moves to **customValue**, and from there transitions to **review**.

A **next()** function returning null or a non-existent ID ends the flow at the current step. It only controls component navigation; do not call write services inside `next`.

## 11. Using preHandler, postHandler, and renderer for their intended purpose

Specs support handlers and renderers to customize a component:

- **preHandler()** registers logic before the component runs.
- **postHandler()** registers logic after the component finishes.
- **renderer()** provides custom rendering of the component's state.
- **template()** selects a display template.

These hooks are suitable for preparing component state, processing data specific to the input step, or customizing the UI. They should not become the place where core business operations are invoked.

For instance, do not call **deploymentService.deploy()** inside the postHandler of the environment selection step. The flow may still have subsequent steps, and the user might cancel at the confirmation step. Let the command control when to call the service after the entire flow has returned its result.

For sensitive fields, the renderer must use the masked value provided by the context. Do not render raw values yourself just to customize the prompt.

## 12. resultValue and ResultMode

Specs can accept **resultValue()** and **resultMode()** to define how a pre-known value is handled.

| ResultMode | Behavior |
|---|---|
| **ACCEPT** | Automatically accepts resultValue, skips the input step, and stores the value as the result |
| **VERIFY** | Displays the component for the user to verify resultValue; typically uses this value as the default |

For example, VERIFY can be used when the application pre-suggests an environment based on the current configuration while still wanting the user to review it. ACCEPT fits when the value is already determined and there is no need to ask the user.

Do not use **ACCEPT** for confirming an impactful operation such as deleting, deploying, or overwriting data. When operator approval is needed, let the confirmation component actually run with a safe default like **false**.

## 13. Do not mix ComponentFlow with business logic and transactions

ComponentFlow is not a workflow engine or transaction manager. It does not guarantee that input steps and business steps run inside the same transaction.

A clean design maintains these boundaries:

| Component | Responsibility |
|---|---|
| **ShellMethod** | Orchestrate the flow, read results, display preview, and decide whether to call the service |
| **ComponentFlow** | Collect inputs, selections, confirmations, and store results by ID |
| **Request object** | Carry collected data to the business layer |
| **Validator/Policy** | Check data and pre-checkable conditions |
| **Application service** | Check final permissions and state, manage transactions, execute business logic |

Do not open a database transaction while the user is reading prompts or thinking. Interaction time can be long; keeping a transaction open during that time holds connections and locks unnecessarily.

If the operation can be resubmitted, the service needs an idempotency key or duplicate-execution guard. A user pressing Enter twice or re-running the command must not produce two unintended side effects.

## 14. ComponentFlow is only for interactive flows

ComponentFlow requires the user to answer prompts. It suits a REPL or a terminal with interactive input.

| Execution mode | How to handle |
|---|---|
| Operator opens REPL | Use ComponentFlow to collect and confirm |
| CI or script without a TTY | Pass data via options/arguments or a validated config file |
| Background job | Call the application service directly with a request built from automated data sources |
| Automated test | Use a terminal test client with simulated input |

Do not invoke a flow inside a non-interactive command assuming someone is always there to type. Automated tasks need an explicit input contract and rules for handling missing data.

## 15. Testing each stage

Testing should verify both the UI flow and the timing of business execution.

| Scenario | Outcome to verify |
|---|---|
| Complete data collected | Context has the right values under each ID |
| Empty string entered | Validation rejects the request and service is not called |
| Valid environment selected | Request receives the item value, not the display label |
| Policy rejects | Command stops before confirmation or execution |
| User selects No | Service is not called |
| User selects Yes | Service is called exactly once with the validated request |
| Default branch | Custom input step is skipped |
| Custom branch | Custom input step runs then transitions to the next step |
| storeResult(false) | Command does not assume value exists in context |
| Input cancelled or missing | Command exits safely with no side effects |
| Running in CI without TTY | Command does not hang waiting on prompts |

Spring Shell provides **@ShellTest** and **ShellTestClient** to simulate shell sessions, send input, and inspect screen output. Mock the application service and verify:

- When confirmation is declined, service invocation count is 0.
- When accepted, the service is called exactly once.
- The request passed to the service matches the collected data.
- Validation errors stop the flow before execution.

In addition to testing ComponentFlow, test validators and services independently. Service unit tests should verify permissions, transactions, and business rules that the UI cannot guarantee.

## 16. Common errors

| Symptom | Cause | Resolution |
|---|---|---|
| Cannot retrieve result from context | Wrong ID used or component did not store result | Check ID and storeResult |
| Unexpected selector value | Confused name with item in SelectItem | Use item as the business code |
| Components run in wrong order | Misunderstood builder order or misused order/next | Check order and target IDs |
| Optional step still appears | Missing next configuration to skip it | Return the target component ID |
| Flow stops too early | next returns null or a non-existent ID | Check all IDs in branches |
| Service runs even though user cancelled | Service called in handler or before confirmation | Call service only after checking Boolean.TRUE |
| Pressing Enter accidentally confirms | Default confirmation set to true | Set defaultValue(false) for critical operations |
| Invalid data still proceeds | Assumed StringInput is required automatically or validated too late in service | Validate request before confirmation |
| Transaction held during prompts | Transaction opened before flow runs | Open transactions only in the application service |
| Flow hangs in scripts | Using interactive prompts in a non-TTY environment | Use options/arguments or automated data sources |
| Builder retains old configuration | Reusing modified builder without resetting | Use clone().reset() when building a new flow |

## 17. ComponentFlow design checklist

- [ ] Every component has a unique, clear, and stable ID.
- [ ] Display names are separated from values used in business logic.
- [ ] Builder is created with clone().reset().
- [ ] Component order and next branches are verified.
- [ ] Results are read from ComponentContext with the right types.
- [ ] Missing result IDs or null values are handled.
- [ ] Data is converted into a request object before calling the service.
- [ ] Validation completes before asking for confirmation.
- [ ] The user sees enough of a preview to understand the impact.
- [ ] Confirmation defaults to false for critical operations.
- [ ] Service is called only after receiving Boolean.TRUE.
- [ ] Service still checks permissions and state at execution time.
- [ ] Transactions are not held open while waiting for input.
- [ ] Write business logic is not called inside preHandler, postHandler, or next.
- [ ] Tests cover Yes/No branches, validation, cancellation, and missing input.
- [ ] A separate path exists for CI, scripts, and non-TTY environments.

ComponentFlow helps commands organize input experiences into a clear workflow. When the command only collects and confirms while the application service handles execution, users can review and cancel operations without unintended side effects, and business logic remains easy to reuse and test independently.

## References

- [Spring Shell 3.3.4 — Flow](https://docs.spring.io/spring-shell/reference/3.3/components/flow/index.html) — building flows from multiple components, execution order, and navigation with next.
- [Spring Shell 3.3.4 — Flow Components](https://docs.spring.io/spring-shell/reference/3.3/components/ui/index.html) — input component model and how components work.
- [Spring Shell 3.3.0 API — ComponentFlow](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/ComponentFlow.html) — building and running flows.
- [Spring Shell 3.3.0 API — ComponentFlow.Builder](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/ComponentFlow.Builder.html) — clone, reset, with...Input methods, and build.
- [Spring Shell 3.3.0 API — StringInputSpec](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/StringInputSpec.html) — default value, mask, handlers, next, and storeResult.
- [Spring Shell 3.3.0 API — ConfirmationInputSpec](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/ConfirmationInputSpec.html) — defaultValue, resultMode, next, and storeResult.
- [Spring Shell 3.3.0 API — SingleItemSelectorSpec](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/SingleItemSelectorSpec.html) — selectItems, defaultSelect, and next branch.
- [Spring Shell 3.3.0 API — MultiItemSelectorSpec](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/MultiItemSelectorSpec.html) — multi-item selection and storing results.
- [Spring Shell 3.3.0 API — ComponentContext](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/context/ComponentContext.html) — accessing results by ID and type.
- [Spring Shell 3.3.0 API — ResultMode](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/ResultMode.html) — ACCEPT and VERIFY behavior.
- [Spring Shell 3.3.0 API — ComponentFlowAutoConfiguration](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/boot/ComponentFlowAutoConfiguration.html) — auto-configuring ComponentFlow.Builder.
- [Spring Shell 3.3.0 API — ShellTestClient](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/test/ShellTestClient.html) — simulating shell sessions and user input in tests.
- [Spring Shell 3.3.0 API — AbstractShellComponent](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/standard/AbstractShellComponent.html) — accessing terminal, resource loader, and template executor.
