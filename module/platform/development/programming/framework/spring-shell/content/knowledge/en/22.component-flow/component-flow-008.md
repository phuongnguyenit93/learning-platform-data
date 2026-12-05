# Validating All Data Before Applying Changes

## 1. Data collection and applying changes are two separate phases

A wizard often asks the user for multiple interrelated pieces of information. For example, when creating a deployment project, the user might enter a project name, owner email, deployment region, start date, and end date.

Each component only knows about the data of the current step. `StringInput` can receive a string, a selector can return a choice, and a confirmation component receives yes/no. However, business rules frequently depend on multiple fields at once. For example:

- The project name must match the required format and not already be in use.
- The owner email must be valid.
- The deployment region must be enabled for the selected project type.
- The start date must precede the end date.
- The combined fields must satisfy current deployment policy.

Therefore, do not call a create or update service right after an individual component returns a result. Collect all data, validate the entire draft, display all fixable errors, and only then ask for confirmation and apply the changes.

## 2. Safe processing flow

In Spring Shell 3.x, `ComponentFlow.run()` returns `ComponentFlowResult`. This result provides an aggregated `ComponentContext`, which stores component data by ID if `storeResult` is enabled (the default is `true`).

Recommended flow:

~~~mermaid
flowchart TD
    A[User starts wizard] --> B[ComponentFlow collects all fields]
    B --> C[Read ComponentFlowResult.getContext]
    C --> D[Create immutable draft]
    D --> E[Validate each field and cross-field rules]
    E --> F{Any errors?}
    F -->|Yes| G[Display all errors]
    G --> H[Allow re-entering data]
    H --> B
    F -->|No| I[Display summary and ask confirmation]
    I --> J{User confirms?}
    J -->|No| K[Exit without changing data]
    J -->|Yes| L[Service re-validates authoritative rules]
    L --> M[Transaction applies changes]
    M --> N[Report result]
~~~

The critical control point is that the write service is invoked only after all data is valid and the user has confirmed. Earlier validation steps should have no side effects.

## 3. ComponentFlow only collects data; the application is responsible for holistic validation

The `ComponentFlow` builder supports components such as:

- `withStringInput(id)` for text input.
- `withPathInput(id)` for path input.
- `withConfirmationInput(id)` for confirmation.
- `withSingleItemSelector(id)` for single-item selection.
- `withMultiItemSelector(id)` for multi-item selection.

Each component can store its result in the shared context under the ID passed when creating the component. For instance, `withStringInput("projectName")` stores the result under key `projectName`; once the flow completes, it can be read via `result.getContext().get("projectName", String.class)`.

Each component's `preHandler` and `postHandler` receive that component's own context. They are suited for setting messages, adjusting display state, or recording lightweight events. If you need to validate multiple fields together, retrieve the aggregated context after `flow.run()`; do not attempt to validate cross-field rules inside an individual input's post-handler.

## 4. Declaring a flow to collect a draft

The example below collects five fields for a project creation request. Region choices are provided as a `Map`, where keys are display labels and values are region codes stored in the context.

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.shell.component.flow.ComponentFlow;

private ComponentFlow buildProjectFlow(ProjectDraft previous) {
    Map<String, String> regions = new LinkedHashMap<>();
    regions.put("Singapore", "ap-southeast-1");
    regions.put("Tokyo", "ap-northeast-1");
    regions.put("Sydney", "ap-southeast-2");

    return componentFlowBuilder.clone()
            .reset()
            .withStringInput("projectName")
                .name("Project name")
                .defaultValue(previous == null ? "" : previous.projectName())
                .and()
            .withStringInput("ownerEmail")
                .name("Owner email")
                .defaultValue(previous == null ? "" : previous.ownerEmail())
                .and()
            .withSingleItemSelector("region")
                .name("Deployment region")
                .selectItems(regions)
                .and()
            .withStringInput("startsOn")
                .name("Start date (yyyy-MM-dd)")
                .defaultValue(previous == null ? "" : previous.startsOn())
                .and()
            .withStringInput("endsOn")
                .name("End date (yyyy-MM-dd)")
                .defaultValue(previous == null ? "" : previous.endsOn())
                .and()
            .build();
}
~~~

`componentFlowBuilder` is a `ComponentFlow.Builder` injected from Spring. Call `clone().reset()` to create a separate builder for the current run. When the user needs to re-enter data after validation fails, you can pass the previous draft into `buildProjectFlow(...)`; text fields will display the prior values as defaults for the user to edit. The region selector is shown again for the user to confirm their choice.

The example uses `selectItems(Map<String, String>)`, an API available in Spring Shell 3.4. You can use `SelectItem.of(name, item)` if you want to construct item lists explicitly.

## 5. Reading the entire context and creating a draft object

After the flow finishes, convert the context into a strongly typed data structure. Do not pass `ComponentContext` deep into the business layer, as doing so couples the service to the terminal UI.

~~~java
import org.springframework.shell.component.context.ComponentContext;
import org.springframework.shell.component.flow.ComponentFlow.ComponentFlowResult;

private ProjectDraft readDraft(ComponentFlow flow) {
    ComponentFlowResult result = flow.run();
    ComponentContext<?> context = result.getContext();

    return new ProjectDraft(
            context.get("projectName", String.class),
            context.get("ownerEmail", String.class),
            context.get("region", String.class),
            context.get("startsOn", String.class),
            context.get("endsOn", String.class));
}

private record ProjectDraft(
        String projectName,
        String ownerEmail,
        String region,
        String startsOn,
        String endsOn) {
}
~~~

`ProjectDraft` is a draft used in the UI layer. It preserves the raw user input so validation can report errors per field. Once valid, the application converts the draft into a business request with proper date types.

## 6. Validating all fields and cross-field rules

The validation function should collect multiple errors in a single pass instead of stopping at the first error. This allows the user to fix multiple fields in the same round.

~~~java
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

private static final Set<String> ALLOWED_REGIONS = Set.of(
        "ap-southeast-1",
        "ap-northeast-1",
        "ap-southeast-2");

private List<String> validate(ProjectDraft draft) {
    List<String> errors = new ArrayList<>();

    String projectName = clean(draft.projectName());
    String ownerEmail = clean(draft.ownerEmail());
    String region = clean(draft.region());
    String startsOn = clean(draft.startsOn());
    String endsOn = clean(draft.endsOn());

    if (!projectName.matches("[a-z][a-z0-9-]{2,29}")) {
        errors.add("Project name must be 3-30 characters, start with a lowercase letter, and contain only lowercase letters, digits, or hyphens.");
    }

    if (!ownerEmail.matches("^[^\\s@]+@[^\\s@]+\\.[^\\s@]+$")) {
        errors.add("Owner email format is invalid.");
    }

    if (!ALLOWED_REGIONS.contains(region)) {
        errors.add("Deployment region is not supported.");
    }

    LocalDate start = parseDate(startsOn, "Start date", errors);
    LocalDate end = parseDate(endsOn, "End date", errors);

    if (start != null && end != null && !start.isBefore(end)) {
        errors.add("Start date must be before end date.");
    }

    return errors;
}

private LocalDate parseDate(String value, String field, List<String> errors) {
    try {
        return LocalDate.parse(value);
    }
    catch (DateTimeParseException | NullPointerException ex) {
        errors.add(field + " must be in yyyy-MM-dd format.");
        return null;
    }
}

private String clean(String value) {
    return value == null ? "" : value.trim();
}
~~~

Validation consists of two groups:

- **Per-field validation:** project name, email, region, and date format.
- **Cross-field validation:** start date must be before end date.

`validate(...)` only reads the draft and returns a list of errors. It does not save the project, reserve resources, send emails, or change configuration. In a real application, you can add read-only checks such as whether the project name already exists or whether the region currently permits project creation; these checks still do not replace re-validation inside the write service.

## 7. Displaying all errors and letting the user re-enter

When errors exist, print the full list, retain the previous draft as default values, and re-run the flow. Do not call the service to apply changes in this branch.

~~~java
private ProjectDraft collectValidDraft() {
    ProjectDraft previous = null;

    while (true) {
        ProjectDraft draft = readDraft(buildProjectFlow(previous));
        List<String> errors = validate(draft);

        if (errors.isEmpty()) {
            return draft;
        }

        terminal.writer().println("Invalid data:");
        errors.forEach(error -> terminal.writer().println(" - " + error));
        terminal.writer().println("Please re-enter the fields that need correction.");
        terminal.flush();

        previous = draft;
    }
}
~~~

`terminal` is the JLine `Terminal` injected into the command. If the user enters both an invalid email and an invalid date, they receive both messages in the same pass. When re-running, text fields are pre-filled from the previous draft so the user only has to fix incorrect values.

This loop continues until the draft is valid. If you want to support cancelling the wizard, add a cancel option step or handle an exit signal according to your application's conventions; never treat an empty default value as valid data.

## 8. Asking confirmation only after validation succeeds

Confirmation should appear after all input checks have passed. At that point, the user can review the final data before the system changes state.

~~~java
private boolean confirm(ProjectDraft draft) {
    terminal.writer().println("Project details to be created:");
    terminal.writer().println("Name: " + clean(draft.projectName()));
    terminal.writer().println("Owner: " + clean(draft.ownerEmail()));
    terminal.writer().println("Region: " + clean(draft.region()));
    terminal.writer().println("Start: " + clean(draft.startsOn()));
    terminal.writer().println("End: " + clean(draft.endsOn()));
    terminal.flush();

    ComponentFlow confirmationFlow = componentFlowBuilder.clone()
            .reset()
            .withConfirmationInput("confirm")
                .name("Apply these changes?")
                .defaultValue(false)
                .and()
            .build();

    return Boolean.TRUE.equals(confirmationFlow.run()
            .getContext().get("confirm", Boolean.class));
}
~~~

Default to `false` so the operation is safe if the user merely presses Enter. If they decline, the command exits without calling the write service.

Do not place confirmation before validation and treat a “yes” answer as proof that data is valid. Confirmation only expresses user intent; the application must still validate the data beforehand.

## 9. Converting the draft to a business request and applying changes

Once the draft is valid and confirmed, convert it into a business data type. Example:

~~~java
import java.time.LocalDate;

private ProjectRequest toRequest(ProjectDraft draft) {
    return new ProjectRequest(
            clean(draft.projectName()),
            clean(draft.ownerEmail()),
            clean(draft.region()),
            LocalDate.parse(clean(draft.startsOn())),
            LocalDate.parse(clean(draft.endsOn())));
}

public record ProjectRequest(
        String projectName,
        String ownerEmail,
        String region,
        LocalDate startsOn,
        LocalDate endsOn) {
}
~~~

The command method can connect the stages as follows:

~~~java
@ShellMethod(key = "project provision", value = "Create project after validating all data")
public String provision() {
    ProjectDraft draft = collectValidDraft();

    if (!confirm(draft)) {
        return "Cancelled. No changes were applied.";
    }

    ProjectRequest request = toRequest(draft);
    ProjectReceipt receipt = projectProvisioningService.provision(request);

    return "Created project " + receipt.projectId();
}
~~~

`ProjectProvisioningService` and `ProjectReceipt` are business types of the example application. The key point is that there is only one call site for `provision(...)`, located after the data is validated and confirmed.

## 10. Re-checking rules in the write service

Validation in the command improves user experience, but it is not the final line of defense. Between the time the flow validates data and the time the service saves it, system state can change. For instance, another user may have just created the project name, or an administrator may have just disabled the deployment region.

The service must re-check authoritative rules within a transaction before writing:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProjectProvisioningService {

    private final ProjectRepository projectRepository;
    private final RegionPolicy regionPolicy;

    public ProjectProvisioningService(
            ProjectRepository projectRepository,
            RegionPolicy regionPolicy) {
        this.projectRepository = projectRepository;
        this.regionPolicy = regionPolicy;
    }

    @Transactional
    public ProjectReceipt provision(ProjectRequest request) {
        if (projectRepository.existsByProjectName(request.projectName())) {
            throw new ProjectAlreadyExistsException(request.projectName());
        }

        if (!regionPolicy.isEnabled(request.region())) {
            throw new RegionUnavailableException(request.region());
        }

        if (!request.startsOn().isBefore(request.endsOn())) {
            throw new InvalidProjectPeriodException();
        }

        Project project = Project.create(request);
        Project saved = projectRepository.save(project);
        return new ProjectReceipt(saved.getId());
    }
}
~~~

The repository, policy, entity, and exceptions are components of the example application. For uniqueness rules like project name, also add a unique constraint in the database to guard against race conditions between concurrent requests. Transactions group related writes together; they do not enforce business rules automatically unless the service checks them.

## 11. Distinguishing input errors from write-time business errors

Not every error can be detected inside the wizard:

| Error type | Detection time | Handling |
|---|---|---|
| Missing name or invalid email format | After collecting flow | Display per-field errors and allow re-entry. |
| Start date after end date | After collecting flow | Display cross-field error and allow re-entry. |
| Project already exists | Can be pre-checked, but must be re-checked on write | Service rejects and command displays business message. |
| Region was just disabled | At service execution time | Service rejects; no changes applied. |
| Database or infrastructure error | Inside transaction | Roll back per transaction and report error appropriately. |

If the service rejects because system state just changed, do not silently ignore it or reuse old validation results. Report the reason and ask the user to re-run the wizard if needed.

## 12. Common design mistakes

**Writing data in a component's postHandler:** a post-handler only receives that component's context. If you write data there, subsequent fields have not yet been collected and validated. Let handlers manage messages or UI state; perform mutations after the flow completes.

**Using `next(...)` to replace cross-field validation:** `next(...)` decides the next component based on the current component's context. It is suitable for routing wizard branches, but does not replace full validation of the aggregated context after `run()`.

**Stopping at the first error:** the user would have to run the wizard multiple times to discover each error. Collect errors into a list and show all identifiable errors at once.

**Treating confirmation as validation:** users can confirm an invalid draft. Always validate first, confirm later.

**Validating only in the command:** the command might be bypassed by another entry point, or system state may change after validation. The service must enforce business rules at the write point.

**Passing `ComponentContext` into the service:** the service becomes coupled to Spring Shell and UI structures. Convert the context into a plain record/request before calling the service.

**Causing side effects inside the validate function:** validation can run multiple times. This function should be pure or perform read-only queries only; do not send emails, create resources, reserve slots, or write to the database.

## 13. Testing the validate-before-mutation workflow

Verify the call sequence and ensure the service is never invoked when errors exist:

1. All fields valid: flow produces the right request and service is called only after confirmation.
2. One invalid field: error is displayed and service is not called.
3. Multiple invalid fields: all errors are displayed in the same pass and service is not called.
4. Cross-field error: start date equal to or after end date is rejected.
5. Re-entry: previous values are suggested for editing, and validation re-runs on the new draft.
6. User declines confirmation: service is not called.
7. Valid data but service detects existing project: mutation is rejected and business error is displayed.
8. Two concurrent requests with the same name: database unique constraint protects data.
9. Save error: transaction rolls back and command does not report success.

In unit tests, use a mock service to verify `provision(...)` is not called on any error or cancellation branch. In integration tests, verify the final state in the database and concurrency constraints.

## 14. Checklist before applying changes

- [ ] All required fields have been collected.
- [ ] Flow results are converted into a strongly typed request or draft.
- [ ] Format and value of each field have been validated.
- [ ] Multi-field rules have been validated.
- [ ] All fixable errors are displayed at once.
- [ ] Validation steps produce no side effects.
- [ ] The user has reviewed and confirmed valid data.
- [ ] The service re-checks authoritative rules right before writing.
- [ ] Related changes execute within an appropriate transaction.
- [ ] Database constraints protect invariants against concurrent requests.

## Conclusion

`ComponentFlow` helps collect data across multiple steps and aggregate results into `ComponentContext`. To apply changes safely, wait for `flow.run()` to finish, convert the context into a typed draft, validate all fields along with cross-field rules, display all errors, and allow re-entry. Only after the draft is valid should you display confirmation and call the write service. The service must still re-validate authoritative invariants inside a transaction because system state can change after UI validation.

## References

- [Spring Shell 3.4 – Component Flow](https://docs.spring.io/spring-shell/reference/3.4/components/flow/index.html)
- [Spring Shell 3.4 API – ComponentFlow](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/ComponentFlow.html)
- [Spring Shell 3.4 API – ComponentFlow.Builder](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/ComponentFlow.Builder.html)
- [Spring Shell 3.4 API – ComponentFlowResult](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/ComponentFlow.ComponentFlowResult.html)
- [Spring Shell 3.4 API – ComponentContext](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/context/ComponentContext.html)
- [Spring Shell 3.4 API – StringInputSpec](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/StringInputSpec.html)
- [Spring Shell 3.4 API – SingleItemSelectorSpec](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/SingleItemSelectorSpec.html)
- [Spring Shell 3.4 API – ConfirmationInputSpec](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/ConfirmationInputSpec.html)
