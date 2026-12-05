# ComponentFlowResult and Passing Data to the Business Layer

`ComponentFlow` groups multiple input steps into an interactive workflow. After the user completes the steps, `flow.run()` returns `ComponentFlowResult`. This result provides a `ComponentContext` so the command can retrieve data using the ID declared for each component.

The command should act as an orchestrator: build the flow, read the results, verify the user confirmed, and map the data into a request object. The service/use case receives the request object to enforce business rules and perform the operation. This organization keeps the terminal UI separate from business logic and enables the service to be called from REST APIs, batch jobs, or other entry points.

This lesson uses the Spring Shell 3.1.x ComponentFlow API, with examples compatible with the legacy `@ShellMethod` model. The main topics are reading `ComponentFlowResult`, retrieving typed data, and passing data to the service.

## 1. Data flow from terminal to service

An environment creation flow might ask for the environment name, deployment region, and confirmation before creating:

~~~text
User
   |
   v
ComponentFlow
   |
   +--> StringInput: environmentName
   |
   +--> SingleItemSelector: region
   |
   +--> ConfirmationInput: confirm
   |
   v
flow.run()
   |
   v
ComponentFlowResult
   |
   v
result.getContext()
   |
   v
Command reads values by ID
   |
   v
CreateEnvironmentRequest
   |
   v
EnvironmentService.create(request)
   |
   v
Domain / Repository
~~~

`ComponentFlow` manages interaction and navigation between components. `ComponentFlowResult` carries the results after the flow finishes. The command converts those values into meaningful business input before invoking the service.

## 2. Declaring ComponentFlow and step IDs

In Spring Shell 3.1.x, you can inject `ComponentFlow.Builder` from the Spring context. Clone and reset the builder before declaring a new flow:

~~~java
ComponentFlow flow = componentFlowBuilder.clone()
        .reset()
        .withStringInput("environmentName")
            .name("Environment name")
            .defaultValue("staging")
            .and()
        .withSingleItemSelector("region")
            .name("Deployment region")
            .selectItems(regionOptions)
            .and()
        .withConfirmationInput("confirm")
            .name("Create environment with the above details?")
            .and()
        .build();
~~~

The string passed to `withStringInput(...)`, `withSingleItemSelector(...)`, or `withConfirmationInput(...)` is the component's ID. This ID both identifies the step in the flow and acts as the default key for storing the result in `ComponentContext`.

Examples:

| Declaration | ID used to retrieve result |
|---|---|
| `withStringInput("environmentName")` | `"environmentName"` |
| `withSingleItemSelector("region")` | `"region"` |
| `withConfirmationInput("confirm")` | `"confirm"` |
| `withMultiItemSelector("roles")` | `"roles"` |

IDs should be unique within a flow, stable, and descriptive of the data the component collects. Do not use a display label like `"Environment name"` as the key when a concise ID like `"environmentName"` is already clear.

`clone().reset()` creates a separate builder from the injected configuration and clears steps from any previous flow. This prevents command invocations from appending components onto a shared configuration.

## 3. Running the flow and receiving ComponentFlowResult

`ComponentFlow.run()` returns `ComponentFlow.ComponentFlowResult`. Call `getContext()` to retrieve the context holding saved results:

~~~java
ComponentFlow.ComponentFlowResult result = flow.run();
ComponentContext<?> values = result.getContext();
~~~

`ComponentFlowResult` provides `getContext()`; components do not return a full business request object directly. `ComponentContext` is a key/value structure supporting:

- `get(key)`: retrieve value by key.
- `get(key, Class<T>)`: retrieve value and cast to the desired type.
- `containsKey(key)`: check whether a key exists.
- `put(key, value)`: add or replace a value in the context.
- `stream()`: iterate over key/value pairs.

Example reading three results:

~~~java
String environmentName =
        values.get("environmentName", String.class);
String regionCode =
        values.get("region", String.class);
Boolean confirmed =
        values.get("confirm", Boolean.class);
~~~

`get(key, Class<T>)` only retrieves the value with type checking. It does not replace data validation. Values can be `null` if a component did not run, the key was not stored, or the result is empty; check before creating a request.

## 4. Why are results stored by ID?

ComponentFlow specs have `storeResult(boolean)`. By default `storeResult(true)` is active, meaning the result from the component is stored in `ComponentContext` under the key equal to the ID passed into the builder.

Example:

~~~java
.withStringInput("environmentName")
    .name("Environment name")
    .storeResult(true)
    .and()
~~~

With the default configuration, `.storeResult(true)` can be omitted:

~~~java
.withStringInput("environmentName")
    .name("Environment name")
    .and()
~~~

If `.storeResult(false)` is set, the component still runs and creates its own context, but the flow does not automatically put that result into the shared context. The command cannot read this result via `result.getContext()`; if custom handling is needed, use the component's handler. When the command needs to read the result with `result.getContext().get("environmentName", String.class)`, keep `storeResult(true)`.

| Configuration | Result |
|---|---|
| `storeResult(...)` not called | Defaults to saving result in shared context |
| `.storeResult(true)` | Saves result under component ID |
| `.storeResult(false)` | Does not automatically save result under ID |

Do not confuse a component ID with a property name on the request object. For example, `"environmentName"` is the communication key between the flow and the command; after reading it, the command can map it to `request.name()`.

## 5. Retrieving results with key and type checks

When a flow has conditional navigation, not every component is guaranteed to run. Check the key before reading:

~~~java
ComponentContext<?> values = result.getContext();

if (!values.containsKey("environmentName")) {
    return "Environment name was not received.";
}

String environmentName =
        values.get("environmentName", String.class);

if (environmentName == null || environmentName.isBlank()) {
    return "Environment name cannot be blank.";
}
~~~

Use constants for IDs if the flow is large or referenced in multiple places:

~~~java
private static final String ENVIRONMENT_NAME = "environmentName";
private static final String REGION = "region";
private static final String CONFIRM = "confirm";
~~~

Constants help avoid key typos between declaration and result reading. When refactoring a flow, you can update an ID in a single place.

## 6. Complete example: extracting data and calling a service

Suppose a command needs to create a deployment environment. The flow asks for name, region, and confirmation. The service is invoked only when the user confirms.

### 6.1. Request object

Define a request object representing the use case's input data:

~~~java
public record CreateEnvironmentRequest(
        String name,
        String regionCode) {
}
~~~

The request object does not need to depend on `ComponentFlow`, `ComponentContext`, or JLine. It only holds the business data the service needs.

### 6.2. Command building the flow and mapping data

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.shell.component.context.ComponentContext;
import org.springframework.shell.component.flow.ComponentFlow;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class EnvironmentCommands {

    private static final String ENVIRONMENT_NAME = "environmentName";
    private static final String REGION = "region";
    private static final String CONFIRM = "confirm";

    private final ComponentFlow.Builder componentFlowBuilder;
    private final EnvironmentService environmentService;

    public EnvironmentCommands(
            ComponentFlow.Builder componentFlowBuilder,
            EnvironmentService environmentService) {
        this.componentFlowBuilder = componentFlowBuilder;
        this.environmentService = environmentService;
    }

    @ShellMethod(
            key = "environment create",
            value = "Create an environment using interactive steps.")
    public String create() {

        Map<String, String> regionOptions = new LinkedHashMap<>();
        regionOptions.put("Vietnam - Hanoi", "VN-HAN");
        regionOptions.put("Vietnam - Ho Chi Minh City", "VN-SGN");
        regionOptions.put("Singapore", "SG");

        ComponentFlow flow = componentFlowBuilder.clone()
                .reset()
                .withStringInput(ENVIRONMENT_NAME)
                    .name("Environment name")
                    .defaultValue("staging")
                    .and()
                .withSingleItemSelector(REGION)
                    .name("Deployment region")
                    .selectItems(regionOptions)
                    .and()
                .withConfirmationInput(CONFIRM)
                    .name("Confirm creating environment?")
                    .and()
                .build();

        ComponentFlow.ComponentFlowResult result = flow.run();
        ComponentContext<?> values = result.getContext();

        Boolean confirmed = values.get(CONFIRM, Boolean.class);
        if (!Boolean.TRUE.equals(confirmed)) {
            return "Environment creation cancelled.";
        }

        String name = values.get(ENVIRONMENT_NAME, String.class);
        String regionCode = values.get(REGION, String.class);

        if (name == null || name.isBlank()) {
            return "Environment name cannot be blank.";
        }
        if (regionCode == null || regionCode.isBlank()) {
            return "You have not selected a deployment region.";
        }

        CreateEnvironmentRequest request =
                new CreateEnvironmentRequest(name.trim(), regionCode);

        Environment created = environmentService.create(request);
        return "Created environment " + created.getName()
                + " in region " + created.getRegionCode() + ".";
    }
}
~~~

In this example, `regionOptions` is a map with display keys and region code values. When reading the `"region"` key from context, the command receives the selected value to place into the request. If you want to process the full selection object in a callback, you can use `SingleItemSelectorContext.getResultItem()` or `getValue()`.

### 6.3. Service receiving the request and executing business logic

~~~java
import java.util.Set;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class EnvironmentService {

    private final EnvironmentRepository environmentRepository;

    public EnvironmentService(EnvironmentRepository environmentRepository) {
        this.environmentRepository = environmentRepository;
    }

    @Transactional
    public Environment create(CreateEnvironmentRequest request) {
        if (request == null || request.name() == null || request.name().isBlank()) {
            throw new IllegalArgumentException(
                    "Environment name cannot be blank.");
        }
        String normalizedName = request.name().trim();

        if (request.regionCode() == null
                || !Set.of("VN-HAN", "VN-SGN", "SG").contains(request.regionCode())) {
            throw new IllegalArgumentException("Invalid deployment region.");
        }
        if (environmentRepository.existsByName(normalizedName)) {
            throw new IllegalStateException(
                    "Environment already exists: " + normalizedName);
        }

        Environment environment = new Environment(
                normalizedName, request.regionCode());
        return environmentRepository.save(environment);
    }
}
~~~

The example service also checks for duplicate names and persists data within a transaction. These rules should be enforced in the service so other callers receive the same behavior. The command only collects input and turns it into a request.

## 7. Results from single and multi selectors

### 7.1. SingleItemSelector

`withSingleItemSelector(id)` displays a list for the user to select one item. With `selectItems(Map<String, String>)`, the key is the display label and the value is the selected value:

~~~java
Map<String, String> options = new LinkedHashMap<>();
options.put("Administrator", "ADMIN");
options.put("Operator", "OPERATOR");
options.put("Viewer", "VIEWER");

ComponentFlow flow = componentFlowBuilder.clone().reset()
        .withSingleItemSelector("role")
            .name("Select role")
            .selectItems(options)
            .and()
        .build();
~~~

Read the saved result:

~~~java
ComponentContext<?> values = flow.run().getContext();
String roleCode = values.get("role", String.class);
~~~

In a `next(...)` callback, the selector's context has `getResultItem()` returning an `Optional` of the selected item. The Spring Shell documentation example uses `ctx.getResultItem().get().getItem()` to retrieve the item and use that value as the next step ID. Check the `Optional` before calling `get()` if a selection might not exist.

### 7.2. MultiItemSelector

`withMultiItemSelector(id)` allows selecting multiple items. The list of choices is supplied using `List<SelectItem>`:

~~~java
import java.util.List;
import org.springframework.shell.component.flow.SelectItem;

List<SelectItem> roleOptions = List.of(
        SelectItem.of("Administrator", "ADMIN"),
        SelectItem.of("Operator", "OPERATOR"),
        SelectItem.of("Viewer", "VIEWER"));

ComponentFlow flow = componentFlowBuilder.clone().reset()
        .withMultiItemSelector("roles")
            .name("Select roles")
            .selectItems(roleOptions)
            .max(3)
            .and()
        .build();
~~~

The multi selector's context provides `getResultValues()` to retrieve the list of selected values. When using flow storage, the component's result is stored under ID `"roles"` in the shared context:

~~~java
ComponentContext<?> values = flow.run().getContext();
List<?> selected = values.get("roles", List.class);
List<String> roleCodes = selected.stream()
        .map(String.class::cast)
        .toList();
~~~

Because `List.class` does not preserve the generic type at runtime, the snippet casts each element to `String`. You can then pass `roleCodes` into the request object. Handle the empty list case according to the application's business rules.

## 8. Using next for conditional navigation

The default order of components is their declaration order in the builder. You can use `next(...)` to pick the next component by returning its ID. Returning `null` or a non-existent ID stops the flow at the current step.

For example, ask for advanced settings only if the user confirms:

~~~java
ComponentFlow flow = componentFlowBuilder.clone().reset()
        .withConfirmationInput("advanced")
            .name("Configure advanced settings?")
            .next(context ->
                    Boolean.TRUE.equals(context.getResultValue())
                            ? "advancedOptions"
                            : "summary")
            .and()
        .withStringInput("advancedOptions")
            .name("Advanced options")
            .and()
        .withStringInput("summary")
            .name("Final notes")
            .and()
        .build();
~~~

`next(...)` only controls the next interactive step. It does not decide on its own whether the business operation is permitted to run. After `flow.run()`, the command must still read confirmation results and apply rules before calling the service.

In particular, an early-stopping flow does not mean the user confirmed the business operation. Use a separate Boolean value such as `"confirm"` when you need to capture that decision.

## 9. Confirming before passing data to the service

For write operations or actions with hard-to-reverse impact, add a `ConfirmationInput` at the end of the flow and default it to declined:

~~~java
.withConfirmationInput("confirm")
    .name("Confirm applying configuration?")
    .defaultValue(false)
    .and()
~~~

After the flow runs:

~~~java
Boolean confirmed = result.getContext()
        .get("confirm", Boolean.class);

if (!Boolean.TRUE.equals(confirmed)) {
    return "No changes applied.";
}

configurationService.apply(request);
~~~

Only `Boolean.TRUE` authorizes calling the service. If the key does not exist or the value is `null`, the command stops. Never treat flow completion, missing input, or a missing key as agreement.

## 10. Handling missing data and validation

`ComponentFlow` collects interactive data; it does not replace business validation. After reading the context:

1. Check required keys using `containsKey`.
2. Check for `null` values, blank strings, and empty lists.
3. Normalize data at the command boundary if appropriate, such as trimming whitespace.
4. Construct a strongly typed request object.
5. Call the service to validate business rules and data state.

Example:

~~~java
import java.util.Set;

if (!values.containsKey("environmentName")
        || !values.containsKey("region")) {
    return "Environment creation information is incomplete.";
}

String name = values.get("environmentName", String.class);
String region = values.get("region", String.class);

if (name == null || name.isBlank()) {
    return "Invalid environment name.";
}
if (!Set.of("VN-HAN", "VN-SGN", "SG").contains(region)) {
    return "Invalid deployment region.";
}
~~~

Checking in the command provides early, user-friendly feedback. The service must still validate the data because other callers might bypass ComponentFlow.

## 11. Do not put business logic inside flow callbacks

Callbacks `next(...)`, `preHandler(...)`, and `postHandler(...)` serve navigation or component state handling. Do not turn them into places that create records, send emails, or invoke external services.

For example, use a callback to decide the next step:

~~~java
.withConfirmationInput("includeDetails")
    .name("Enter detailed information?")
    .next(context ->
            Boolean.TRUE.equals(context.getResultValue())
                    ? "details"
                    : "confirm")
    .and()
~~~

After the flow completes, the command assembles the data into a request and calls the service once:

~~~java
CreateEnvironmentRequest request =
        new CreateEnvironmentRequest(name, regionCode);

environmentService.create(request);
~~~

This keeps the UI flow easy to change without scattering transactions or business rules across callbacks.

## 12. Using ComponentFlow.Builder in Spring

Spring Shell Boot auto-configures `ComponentFlow.Builder` for applications using interactive components. You can inject the builder via constructor:

~~~java
private final ComponentFlow.Builder componentFlowBuilder;

public EnvironmentCommands(
        ComponentFlow.Builder componentFlowBuilder) {
    this.componentFlowBuilder = componentFlowBuilder;
}
~~~

The builder has methods to configure the terminal, resource loader, and template executor. When using the builder provided by auto-configuration, these dependencies are wired to the shell environment. If you create a builder manually or configure a standalone flow, provide the appropriate `Terminal`, `ResourceLoader`, and `TemplateExecutor` before calling build.

The builder API also includes `clone()`, `reset()`, and `build()`:

| Method | Purpose |
|---|---|
| `clone()` | Create a copy of the current builder |
| `reset()` | Clear steps declared in the builder |
| `withStringInput(id)` | Add a string input step |
| `withPathInput(id)` | Add a path input step |
| `withConfirmationInput(id)` | Add a confirmation step |
| `withSingleItemSelector(id)` | Add a single-item selection step |
| `withMultiItemSelector(id)` | Add a multi-item selection step |
| `build()` | Build the ComponentFlow |

## 13. Testing data transfer to the service

Test both the data read from context and the service's behavior:

| Scenario | Expected result |
|---|---|
| User enters valid name and selects valid region | Request has the right name and region code |
| User confirms | Service is called with the created request |
| User declines | Service is not called |
| Component skipped by `next(...)` | That step's key is not assumed to hold data |
| `storeResult(false)` | Key does not automatically appear in shared context |
| Blank string value | Command or service rejects per validation |
| Selector has no selection | Command handles missing value without calling service with empty data |
| Multi selector selects no items | Request receives an empty list or command rejects per rules |

You can extract context mapping into a pure method:

~~~java
CreateEnvironmentRequest toRequest(ComponentContext<?> values) {
    String name = values.get("environmentName", String.class);
    String region = values.get("region", String.class);

    if (name == null || name.isBlank()) {
        throw new IllegalArgumentException("Environment name is required.");
    }
    if (region == null || region.isBlank()) {
        throw new IllegalArgumentException("Region is required.");
    }

    return new CreateEnvironmentRequest(name.trim(), region);
}
~~~

Unit tests for this method do not require a terminal. Integration tests for the command verify that the flow runs, data is read under the right keys, and the service is called only upon valid confirmation.

## 14. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| `getContext().get("name")` returns `null` | Builder ID differs from key read, or `storeResult(false)` | Use the same ID and keep `storeResult(true)` |
| Final step data is missing | Flow stopped before that step via `next(...)` | Check navigation branches and `containsKey` |
| Wrong data type retrieved | Reading selector or confirmation as `String` | Use the actual stored type, such as `Boolean.class` or `String.class` |
| Displayed data differs from value service receives | Confused display label with selector item/value | Use the selected value from context rather than inferring from label |
| Each command run appends old steps | Reusing builder without clone/reset | Use `componentFlowBuilder.clone().reset()` |
| Service called even though user declined | Only checking flow completion, not Boolean value | Call service only when `Boolean.TRUE.equals(confirmed)` |
| Validation only lives in the command | Other callers bypass ComponentFlow | Put business rules in the service/domain |
| Callback causes repeated side effects | Putting data writes in `next` or handlers | Keep callbacks for navigation; call service after `run()` |
| Flow waits for input in automated scripts | Using interactive components when no terminal input is present | Provide command options for non-interactive or batch mode |

## 15. Implementation workflow

1. Identify the data fields to collect and the suitable component for each field.
2. Choose a unique ID for each step; use the same ID when retrieving data.
3. Clone and reset `ComponentFlow.Builder`, then declare components in order.
4. Use `next(...)` if branching is needed; return `null` to end the flow when appropriate.
5. Run `flow.run()` and obtain `ComponentFlowResult.getContext()`.
6. Check keys, read data with `get(key, Class<T>)`, and handle missing values.
7. Verify confirmation before any operation with side effects.
8. Map values into a request object independent of Spring Shell.
9. Call the service for validation, business rule enforcement, and transaction execution.
10. Test completion, decline, missing data, and early-termination branches.

## 16. Summary

`ComponentFlow.run()` returns `ComponentFlowResult`; call `getContext()` to obtain the `ComponentContext` containing results keyed by each component's ID. Specs store results into the shared context under their ID by default unless `storeResult(false)` is configured. Use `containsKey` and `get(key, Class<T>)` to check and read strongly typed values.

After reading the results, the command should validate data, check user confirmation, and map the values into a request object. The service accepts the request to enforce business rules and execute the operation. Keep flow callbacks for navigation, without placing business side effects inside them. This separation lets ComponentFlow focus on terminal interaction while keeping the business layer independent of the input UI.

## References

- [Spring Shell 3.1.6 Reference Documentation — Flow](https://docs.spring.io/spring-shell/docs/3.1.6/docs/index.html) — section 8.1 Flow, component order, navigation with `next`, and `ComponentFlowResult`.
- [ComponentFlow API 3.1.x](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/component/flow/ComponentFlow.html) — `builder()` and `run()`.
- [ComponentFlowResult API 3.1.x](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/component/flow/ComponentFlow.ComponentFlowResult.html) — `getContext()`.
- [ComponentContext API 3.1.x](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/component/context/ComponentContext.html) — `get`, `containsKey`, `put`, `stream`, and `toTemplateModel`.
- [ComponentFlow.Builder API 3.1.x](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/component/flow/ComponentFlow.Builder.html) — clone, reset, input steps, and build.
- [StringInputSpec API 3.1.x](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/component/flow/StringInputSpec.html) — `defaultValue`, `storeResult`, and `next`.
- [SingleItemSelectorSpec API 3.1.x](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/component/flow/SingleItemSelectorSpec.html) — item list, `storeResult`, and navigation.
- [MultiItemSelectorSpec API 3.1.x](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/component/flow/MultiItemSelectorSpec.html) — multi-select list, item limit, and results.
- [ConfirmationInputSpec API 3.1.x](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/component/flow/ConfirmationInputSpec.html) — default value, `storeResult`, and post-confirmation navigation.
