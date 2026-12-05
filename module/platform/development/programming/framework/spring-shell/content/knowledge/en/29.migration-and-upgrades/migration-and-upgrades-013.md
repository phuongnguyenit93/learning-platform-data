# Evaluating Alternatives for UI Components Unsupported in the New Branch

When upgrading a Spring Shell application to a new branch, a UI component may no longer compile because its package moved, its module was split, or the terminal dependency is no longer pulled in automatically. Other components still exist yet only work when the right runner and module are chosen. There are also cases where the new API replaces an old interface with a different model, or a new feature is still in experimental status.

Do not conclude a UI component was deleted merely because old imports can no longer be found. Spring Shell 4 separates core from JLine, moves the table module into the JLine module, and introduces a new Terminal UI framework. Flow Components such as string input, number input, path selection, confirmation, single/multi-item selection, and ComponentFlow still exist in the v4 documentation. Therefore, evaluation should start by accurately classifying each component's status.

This lesson guides you through inspecting APIs after upgrading, comparing alternatives, and selecting solutions based on real requirements. Options include Spring Shell Flow Components, JLine, the Terminal UI framework, plain command-line interfaces, external TUI libraries, and web UIs.

After this lesson, you will be able to:

- Distinguish components that were removed, relocated to another package, moved to another module, or require an optional dependency.
- Identify which UI components remain supported in Spring Shell 4.
- Choose between Flow Components, JLine, and the Terminal UI framework.
- Use command arguments/options instead of prompts for automated runs.
- Evaluate external TUI libraries such as Lanterna.
- Recognize when a workflow should move to a web UI.
- Compare migration cost, stability, testability, and terminal support.
- Design business layers independently so UI layers can change without rewriting logic.
- Plan prototyping, testing, and incremental migration by component group.

> Examples are based on Spring Shell 4.0.4 and current Spring Shell 4.x documentation. Spring Shell's Terminal UI framework is marked experimental in official docs; verify its status and APIs in the exact patch release before using it in production.

## 1. Identify Exactly What Changed

A post-upgrade compilation error can stem from several causes:

1. The class's package changed.
2. The module containing the class was merged or moved into another dependency.
3. Core no longer transitively pulls in the terminal library as before.
4. The old API was removed and replaced by a new API.
5. The component still exists but only works with an interactive runner or capable terminal.
6. The replacement feature is not yet stable or does not yet cover all old behavior.

Check the migration guide, Javadoc, and dependency tree before selecting a replacement library. In particular, distinguish a class no longer residing in the core module from a feature actually no longer being supported.

### Notable Changes in Spring Shell 4

| Area | Change | Impact on UI |
|---|---|---|
| Core and JLine | `spring-shell-core` no longer depends on JLine | Core-only apps do not automatically get advanced terminal features |
| Runners | Includes `SystemShellRunner`, `JLineShellRunner`, and `NonInteractiveShellRunner` | Must select a runner matching UI capabilities |
| Table | `spring-shell-table` module merged into `spring-shell-jline` | Must update dependency and package imports |
| Flow Components | Input and selector components remain in v4, but APIs live under the JLine/TUI branch | Check new packages and dependencies |
| Terminal UI | Provides views like input, list, menu, dialog, and progress | Fits full-screen interfaces, though the framework is still experimental |
| Completion command | Built-in `completion` command removed | Configure completion per user shell such as Bash or Zsh |

### Distinguish Old and New Packages

Some UI APIs previously lived in general Spring Shell packages. In v4, JLine-dependent APIs are placed under the JLine namespace:

| Component | Common old package | v4 package |
|---|---|---|
| Flow Components | `org.springframework.shell.component.flow` | `org.springframework.shell.jline.tui.component.flow` |
| Table API | `org.springframework.shell.table` | `org.springframework.shell.jline.tui.table` |
| TUI controls/views | No identical view model in old APIs | `org.springframework.shell.jline.tui.component.view.control` |

If the compiler reports missing `ComponentFlow`, `StringInput`, or `Table`, inspect imports and modules before rewriting components. For Flow Components and Table API, migration may simply require switching to the new package and adding the appropriate JLine dependency.

## 2. Inventory Components Used by the Application

Before choosing a solution, list the actual user interactions. Do not list only Java class names; record the behavior users need to perform.

Example:

| User behavior | Component or feature likely in use |
|---|---|
| Enter name, email, or token | String input |
| Enter quantity or limit | Number input |
| Select file or directory | Path input / path search |
| Confirm deletion or overwrite | Confirmation input |
| Select one environment | Single select |
| Select multiple modules | Multi select |
| Step through configuration screens | ComponentFlow |
| View column-aligned list | Table |
| View continuous progress or status | Progress indicator / spinner |
| Navigate multi-level menus | Menu / list / dialog |
| Enter commands with history and tab completion | JLine REPL |

For each behavior, also record:

- Is an interactive keyboard strictly required?
- Are mouse input, arrow keys, or full-screen updates required?
- Does it run in scripts, CI, or non-TTY environments?
- Are history, completion, colors, or Unicode needed?
- Must it work across Windows Terminal, Linux terminals over SSH, and constrained terminals?
- Do users need screen readers or a color-free option?
- Is the component automatically tested with a simulated terminal?

This inventory prevents picking a heavy TUI framework for a simple yes/no prompt, or picking a single-line prompt for a workflow needing multiple screens and rich navigation.

## 3. Classify the Status of UI Components in Spring Shell 4

Components generally fall into four groups:

| Status | Meaning | Direction |
|---|---|---|
| Supported, package changed | Feature still exists but old imports are invalid | Update package and inspect API |
| Supported, optional module | Core no longer pulls terminal dependencies automatically | Add `spring-shell-jline` or matching starter |
| New API available, experimental | Usable, though APIs and behavior may change | Prototype, isolate behind adapter, accept upgrade cost |
| No direct equivalent API | Feature removed or model changed | Use command options, shell completion, another library, or web UI |

### Flow Components Still Exist in v4

Spring Shell 4 documentation still covers these components:

- `StringInput`: string input with optional masking for sensitive content.
- `NumberInput`: numeric input.
- `PathInput` and `PathSearch`: path input or search.
- `ConfirmationInput`: yes/no question.
- `SingleItemSelector`: select one item from a list.
- `MultiItemSelector`: select multiple items.
- `ComponentFlow`: chain multiple components into a wizard, optionally with conditional branching.

These components fit step-by-step interactions. If your application uses them, inspect the v4 packages and ensure JLine is present. There is no need to jump immediately to another TUI framework just because old-version imports fail to compile.

### Table API Moved Modules

The `spring-shell-table` module was merged into `spring-shell-jline`. The new Table API resides under `org.springframework.shell.jline.tui.table`. The table API can format data, constrain column widths, wrap text, and align cells.

If the application only needs to display a few columns in command output, the Table API remains a good fit. If output must be consumed by scripts or other tools, consider CSV or JSON rather than only generating ASCII tables.

### Terminal UI Framework Is a New Option, Yet Experimental

Spring Shell 4 provides a Terminal UI framework with views:

- `AppView`, `BoxView`, and `GridView` for layout organization.
- `ButtonView` and `DialogView` for actions or dialogs.
- `InputView` for text entry and editing.
- `ListView`, `MenuView`, and `MenuBarView` for navigation.
- `ProgressView` and `StatusBarView` for displaying progress and status.

The framework uses an event loop, views, and terminal rendering. Official documentation warns that this feature is experimental and subject to breaking changes. It works well for experimenting with rich console UIs, but should not be treated as a long-term stable API unless the application has corresponding maintenance and testing budget.

## 4. Alternatives and Evaluation Criteria

No single option fits every component. Choose according to the level of interaction required:

| Option | Best suited for | Strengths | Costs or limits |
|---|---|---|---|
| Spring Shell Flow Components | Prompts, confirmation, path entry, selectors, wizards | Integrates with Spring Shell, includes builder and context | Requires JLine; primarily sequential interaction |
| Direct JLine | Line editor, prompts, history, completion, terminal control | Fine-grained terminal control and Spring Shell integration | Must manage many behaviors and terminal tests yourself |
| Spring Shell Terminal UI | Menus, dialogs, lists, progress, and full-screen UI | Built-in views, event loop, and Spring Shell integration | Experimental; may require rework when APIs change |
| SystemShellRunner and Java Console | Simple prompts or apps needing no advanced UI | Minimal dependencies, simple deployment | No history, tab completion, or rich text |
| External TUI library like Lanterna | Apps needing custom windows, widgets, and screen buffers | Independent TUI toolkit with multiple abstraction layers | Must manage terminal lifecycle and integration separately |
| Command options/arguments | Scripts, CI, automation, and parameterizable operations | Easy to test, repeatable, no TTY needed | Less convenient for users exploring choices |
| Web UI | Complex forms, multi-user access, remote access, or high accessibility needs | Rich browser, form, and accessibility ecosystem | Requires web app, security, and web operations |

### Criteria to Use When Comparing

**Functional coverage:** does the new option support the exact old behavior? For instance, a single-selection menu cannot replace a multi-select control with preselected states.

**API stability:** is the API marked stable or experimental? Does it have a history of major changes? Can framework-dependent code be isolated in an adapter?

**Non-interactive capability:** can the component skip prompts and accept values via options? If run in CI, could the application hang waiting indefinitely for a user?

**Terminal compatibility:** which ANSI features, cursor addressing, mouse support, Unicode, or native terminal providers are required? Emulated IDE terminals can differ from SSH or Windows terminals.

**Testability:** can deterministic input be supplied and screen/output asserted? Are manual tests required across multiple terminals?

**Accessibility:** can users operate exclusively with a keyboard? Is information still understandable with colors disabled? Does a full-screen TUI meet screen reader users' needs?

**Operational cost:** does the dependency pull native providers, JLine, or external libraries into the artifact? Does it affect native images or packaging?

**Terminal ownership:** only one library should manage the input reader, raw mode, cursor, and screen buffer at a time. Two frameworks controlling the terminal simultaneously can drop keystrokes, misplace the cursor, or fail to restore the terminal after errors.

## 5. Option 1: Keep Flow Components and Update Dependencies

This is usually the first choice if the application only needs data entry, confirmation, or item selection. Flow Components still exist in Spring Shell 4 and can be composed into wizards using `ComponentFlow`.

### Add the JLine Module

If the application uses Spring Shell core without JLine, add the module:

~~~xml
<dependency>
    <groupId>org.springframework.shell</groupId>
    <artifactId>spring-shell-jline</artifactId>
</dependency>
~~~

Let the Spring Boot BOM or Spring Shell dependency management control the version. Spring Shell also offers starters choosing JLine terminal providers such as `spring-shell-starter-jansi`, `spring-shell-starter-jni`, and `spring-shell-starter-jna`. Pick a starter matching your packaging environment and deployment platform.

### Use ComponentFlow for Wizards

The example below asks for a deployment environment and dry-run confirmation. The builder is injected by Spring:

~~~java
import org.springframework.shell.jline.tui.component.context.ComponentContext;
import org.springframework.shell.jline.tui.component.flow.ComponentFlow;
import org.springframework.stereotype.Component;
import org.springframework.shell.core.command.annotation.Command;

@Component
public class SetupCommands {

    private final ComponentFlow.Builder flowBuilder;

    public SetupCommands(ComponentFlow.Builder flowBuilder) {
        this.flowBuilder = flowBuilder;
    }

    @Command(name = "setup")
    public String setup() {
        ComponentFlow.ComponentFlowResult result = flowBuilder.clone()
                .reset()
                .withStringInput("environment")
                    .name("Environment")
                    .defaultValue("staging")
                    .and()
                .withConfirmationInput("dryRun")
                    .name("Dry run first?")
                    .and()
                .build()
                .run();

        ComponentContext<?> context = result.getContext();
        String environment = context.get("environment", String.class);
        Boolean dryRun = context.get("dryRun", Boolean.class);

        return "Environment: " + environment + ", dry run: " + dryRun;
    }
}
~~~

This example demonstrates the Flow Components v4 builder pattern. In real applications, check flow cancellation state, null values, and unprovided results before using data. Do not treat UI confirmation as a substitute for business authorization checks.

### When to Keep Flow Components?

- The workflow only has a few sequential questions.
- Users need to enter text, numbers, paths, or select items.
- The interface does not need complex full-screen layouts.
- An equivalent non-interactive execution path can be provided.
- You want to retain Spring Shell's built-in integration and test support.

If you only need delete confirmation, there is no need to build a custom dialog. A `ConfirmationInput` suffices in interactive mode; in scripts, use an explicit confirmation option.

## 6. Option 2: Use the New Table API for Tabular Data

If a migration error comes from package `org.springframework.shell.table`, check dependencies first. In v4, the table module is merged into `spring-shell-jline`; the new package is `org.springframework.shell.jline.tui.table`.

The Table API takes a `TableModel`, then applies formatters, column size limits, wrapping, and alignment. `Table.render(totalAvailableWidth)` produces a string sized to the given terminal width.

~~~java
import org.springframework.shell.jline.tui.table.Table;
import org.springframework.shell.jline.tui.table.TableModel;

// Build a TableModel from business data using TableModelBuilder.
// Create a Table from the model and configure required formatters/alignment.
String rendered = table.render(terminalWidth);
~~~

The snippet above illustrates the render call site; constructing `TableModel` and configuring `TableBuilder` should follow the API of the exact Spring Shell patch you use.

If simpler alternatives are needed:

- Use `String.format` or a custom formatter for tables with few columns.
- Return CSV when data must pass to spreadsheets or scripts.
- Return JSON when other systems need structured reading.
- Cap column and row counts so tables do not overflow small terminals.

Avoid using ASCII tables as a machine-readable format when callers process data automatically. Tables are human-facing UIs; CSV/JSON are data interchange formats.

## 7. Option 3: Use the Terminal UI Framework for Full-Screen Interfaces

When commands require menus, dialogs, lists, progress indicators, and multiple simultaneous display regions, Flow Components may fall short. Spring Shell 4 includes `TerminalUI` to run an event-loop and view-based interface.

A minimal skeleton:

~~~java
TerminalUI ui = terminalUIBuilder.build();
BoxView root = new BoxView();

ui.configure(root);
ui.setRoot(root, true);
ui.run();
~~~

`TerminalUI.run()` is a blocking operation. The application must provide a way to stop the event loop, such as registering Ctrl-Q and dispatching an interrupt message. Dialogs can be set as modal views to capture input until dismissed.

Available views include:

| View | Purpose |
|---|---|
| `BoxView` | Content region with border/title |
| `GridView` | Multi-region layout |
| `InputView` | Text input and editing |
| `ListView` | Selectable list |
| `MenuView` / `MenuBarView` | Menu navigation |
| `DialogView` | Dialog box and action buttons |
| `ProgressView` | Progress, spinner, and percentage |
| `StatusBarView` | Status in a dedicated bar |

### Why Be Cautious?

Official documentation marks the Terminal UI framework experimental and subject to breaking API changes. This impacts:

- How views are constructed and the event loop is configured.
- How input, mouse events, and key bindings are handled.
- How screens are redrawn and frames optimized.
- How screens and events are tested.
- How the terminal is closed when a command errors or the user exits.

If choosing this option, place TUI code in a dedicated adapter, keep business logic in independent services, and write tests for navigation behavior. When framework APIs change, only the adapter and presentation layer need updating.

Do not pick Terminal UI merely because an old prompt fails to compile. Use it when the application genuinely requires a full-screen interface.

## 8. Option 4: Use JLine Directly for Low-Level Interaction

JLine fits cases requiring control over line editing, history, completion, key bindings, or terminal capabilities without needing a full view framework.

Good fits:

- Custom prompts or input masking.
- Command entry history.
- Context-aware completion.
- Special key handling.
- Terminal size and colors.
- Cursor control or updating progress lines.

Spring Shell 4 separates JLine from core. `JLineShellRunner` requires `spring-shell-jline`. If an application chooses only `SystemShellRunner`, advanced features such as history, tab completion, and rich text are unavailable as noted in the migration guide.

When using JLine directly, you must manage:

- Reader/writer and terminal lifecycle.
- Raw/cooked mode and restoring the terminal.
- Cancellation/interruption and closing resources.
- Behavior when standard input is not a TTY.
- Testing with simulated and real terminals.

JLine is a good choice for targeted terminal capabilities. If you need an application with multiple windows, layouts, and widgets, compare it against Terminal UI or a full TUI library.

## 9. Option 5: Use a Plain Command-Line Interface for Automation

Interactive UI components are generally unsuitable when commands are invoked from CI, cron, containers, or scripts. In those environments, commands should accept all required data through arguments and options.

For example, instead of showing a confirmation dialog during deploy:

~~~java
@Command(name = "deploy")
public String deploy(
        @Option(longName = "environment") String environment,
        @Option(longName = "yes") boolean confirmed) {

    if (!confirmed) {
        return "Operation must be confirmed with --yes.";
    }

    deploymentService.deploy(environment);
    return "Deployed to " + environment;
}
~~~

Interactive users can run:

~~~text
deploy --environment staging --yes
~~~

Pipelines can also invoke the exact same command without an interactive terminal. For destructive operations, option confirmation is just one step in the workflow; services must still verify permissions and business preconditions.

If using `SystemShellRunner`, Java Console can handle simple prompts. However, do not assume Java Console provides history, tab completion, rich text, or selectors like JLine does.

### When to Choose a Plain CLI?

- Commands must run in CI/CD or cron.
- Input values are known upfront.
- Output must be processed by scripts.
- Arrow-key or mouse navigation is unnecessary.
- You want to minimize dependencies and terminal risks.

A useful rule is that every important interactive workflow should have an equivalent non-interactive invocation. Humans can use prompts for convenience, while automation passes values explicitly.

## 10. Option 6: Use an External TUI Library

If Spring Shell's Terminal UI does not meet requirements or experimental risk is unacceptable, evaluate an independent TUI library such as Lanterna.

Lanterna is a Java library for text-mode interfaces supporting xterm-compatible terminals and providing three layers:

1. Low-level Terminal API for controlling cursor and characters.
2. Screen buffer for composing screens and flushing updates.
3. GUI toolkit with windows, buttons, labels, and widgets.

Pros:

- UI can be built independently of Spring Shell.
- Provides terminal, screen, and GUI layers to choose an abstraction level.
- Runs in pure Java, without requiring native libraries per project docs.
- Suitable if you need a TUI with its own lifecycle.

Costs:

- Must integrate with Spring Shell commands and services via an adapter.
- Must decide which framework owns terminal input, cursor, and screen buffer.
- Must test on target terminals and handle encoding, resizing, and key mapping.
- Must review LGPL-3.0 license terms when distributing products.

Never let JLine and Lanterna control the same terminal at the same time. If choosing Lanterna, design a dedicated execution mode or an adapter that clearly manages terminal ownership.

## 11. Option 7: Move the Workflow to a Web UI

Some workflows exceed what is reasonable for a terminal UI. Examples:

- Multi-step forms with many fields and complex validation.
- Data tables requiring sorting, filtering, pagination, and editing.
- Multiple concurrent users collaborating.
- Remote browser-based access requirements.
- Strong accessibility, screen-reader, and rich mouse-interaction requirements.
- File uploads/downloads or chart visualizations.

In such cases, keep existing business services and build a web UI as a new adapter. Spring Shell can still remain an operations or automation tool.

Do not move business logic into controllers or commands. Keep a shared service/domain layer so the two interfaces do not diverge into two sets of business rules.

## 12. Solution Selection Matrix by Component Type

| Old need | First choice in v4 | Fallback option |
|---|---|---|
| Text/number/path input | Flow Components | CLI options or Java Console |
| Yes/no confirmation | ConfirmationInput | `--yes` in non-interactive mode |
| Single/multi-item selection | Single/Multi Item Selector | Ordinal index via option or list-based TUI |
| Multi-step wizard | ComponentFlow | Terminal UI if rich layout is required |
| ASCII tables | Table API in `spring-shell-jline` | Custom formatter, CSV, or JSON |
| History/completion | JLineShellRunner | CLI options and external shell completion |
| Full-screen dialogs/menus | Terminal UI if experimental is acceptable | Lanterna or web UI |
| Progress bar/spinner | ProgressView in Terminal UI | Milestone progress lines or logs |
| Rich text/colors | JLine | Plain text when terminal lacks support |
| Removed completion command | Bash/Zsh completion scripts | Option docs and command examples |

This matrix is a starting point. Before deciding, confirm which API, package, and dependency the component belongs to in your source version.

## 13. Component-by-Component Evaluation and Migration Process

### Step 1: Document Current Behavior

Capture or describe inputs, outputs, key bindings, default values, validation, cancellation behavior, and return values. If a wizard has multiple branches, record branching conditions.

### Step 2: Verify API Status

Look up:

- Spring Shell v4 migration guide.
- Javadoc of the target version.
- Version-exact reference documentation.
- Application dependency tree.
- Release notes of the active patch release.

Classify each component as retained, relocated, optional dependency, experimental, or removed.

### Step 3: Pick at Most Two Options to Prototype

Examples:

- Flow Components vs. Terminal UI for a wizard.
- New Table API vs. CSV for data listings.
- JLine vs. plain CLI for pipeline inputs.

Do not implement full migrations across multiple frameworks before seeing prototype results.

### Step 4: Measure Real Behavior

Prototypes should verify:

- Number of steps and user interactions.
- Response latency.
- Behavior on Esc, Ctrl-C, or Enter.
- Narrow terminals, wide terminals, and resizing.
- Unicode, Vietnamese text, emojis, and colors.
- Behavior without a TTY or with redirected stdin.
- Mid-command errors.
- User workflow cancellation.

### Step 5: Assess Long-Term Cost

Record new dependencies, artifact size, JDK requirements, native libraries, test support, API stability, and future upgrade paths. A nicer-looking component requiring a complex event loop may not be worth maintaining for a command run only a few times a day.

### Step 6: Migrate in Small Groups

Migrate one component group at a time, keeping business behavior and command contracts stable. After each group, run tests, smoke tests, and verify on target terminals.

### Step 7: Keep an Automation Fallback

If a workflow needs an interactive UI, still provide command options or file inputs for non-interactive runs. Do not force pipelines to simulate keystrokes against a TUI when data can be passed directly.

## 14. Testing After Replacing a UI Component

UI migration requires more than compilation tests. Verify both terminal behavior and returned data:

| Test group | Content |
|---|---|
| Unit tests | Validation, default values, branching conditions, and data conversions |
| Component tests | Input, selectors, confirmations, and returned results |
| Shell integration tests | Command registration, terminal output, and flow execution |
| Non-interactive tests | Commands run without prompts or TTY |
| Terminal compatibility tests | Width, height, Unicode, colors, cursor, and key handling |
| Failure/cancel tests | User cancellation, invalid input, closed terminal, or service exceptions |
| Packaging tests | JLine or external library dependencies present in the artifact |

For experimental Terminal UI, additionally test:

- Event loop terminates properly.
- Terminal is restored after Ctrl-C or exceptions.
- Modal views close cleanly.
- No leftover threads keep the app alive after user exit.
- Redraws do not flicker or drop content.

For external libraries, also test behavior when terminals lack cursor addressing or color support. A TUI should offer a plain-text mode or a clear message when environment requirements are unmet.

## 15. Common Pitfalls

| Symptom | Possible cause | Fix |
|---|---|---|
| `ComponentFlow` not found | Old import or missing JLine module | Use v4 package and add `spring-shell-jline` |
| `Table` not found | Using v3 module/package | Switch to `org.springframework.shell.jline.tui.table` |
| No history or tab completion | Running on `SystemShellRunner` | Choose `JLineShellRunner` and matching dependency |
| Rich text not rendered | Core runner does not use JLine | Use JLine or output plain text |
| New TUI behaves unstably | Using experimental framework without thorough tests | Prototype separately, isolate adapter, and pin version |
| Command hangs in CI | Flow waiting for interactive input | Provide options and a non-interactive execution path |
| Terminal corrupted after exit | Failed to restore raw mode or event loop | Manage lifecycle and cleanup in finally blocks |
| Dropped keys or jumping cursor | Two libraries reading/writing terminal concurrently | Let only one framework own the terminal at a time |
| ASCII table hard for scripts to parse | Output designed for humans | Provide dedicated CSV/JSON formats |
| New UI changes business behavior | Logic placed in component instead of service | Move rules to service/domain layer and test independently |
| Unusable with screen readers | Relies solely on color or full-screen layout | Provide plain-text mode or web UI |

## 16. Alternative Evaluation Checklist

- Document old component behavior before replacing it.
- Verify whether the API was removed or merely moved to another package/module.
- Check whether `spring-shell-jline` needs to be added.
- Confirm the runner supports the required UI capabilities.
- Prefer Flow Components for simple inputs, confirmations, and selectors.
- Use Terminal UI only when multi-region or full-screen interfaces are needed.
- Assess experimental risk and future upgrade costs.
- Consider direct JLine when only a low-level terminal capability is needed.
- Use CLI options for automation and non-interactive mode.
- Evaluate Lanterna or another TUI library if an independent toolkit is needed.
- Move to a web UI when workflows need accessibility and rich interaction.
- Never allow multiple frameworks to own the terminal simultaneously.
- Test cancel, errors, resize, Unicode, color, and no-TTY cases.
- Keep business services independent of the UI layer.
- Record technical decisions and rationale for chosen alternatives.

## 17. Practice Exercise

An administrative application currently uses Spring Shell 3.4 with `ComponentFlow`, `SingleItemSelector`, `spring-shell-table`, and a custom progress screen. The goal is upgrading to Spring Shell 4.

1. List the behaviors users perform in each component.
2. Cross-reference the v4 migration guide and Javadoc to identify which components remain supported, changed packages, or changed modules.
3. Add `spring-shell-jline` to a prototype and migrate `ComponentFlow` to v4 packages.
4. Use Flow Components to ask for environment, confirm dry-run, and pick a resource group.
5. Migrate the Table API to the new package; render the table with a specified terminal width.
6. Build a `ProgressView` prototype in Terminal UI and document risks from the experimental framework.
7. Compare progress view against printing plain-text progress milestones.
8. Create a non-interactive path accepting environment and confirmation via options.
9. Test the same workflow on an interactive terminal, in scripts, and in CI without a TTY.
10. Write tests for invalid input, cancellation, terminal resize, and Unicode output.
11. Compare dependencies, complexity, maintainability, and testability across options.
12. Write a migration decision: which components to keep, which to replace, why, and acceptance criteria.

Upon completion, explain why `ComponentFlow` should not be assumed deleted just because its old package no longer exists, and why the Terminal UI framework must be evaluated separately for stability.

## References

- [Spring Shell 4 – v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide): module changes, JLine dependency, table migration, and API changes.
- [Spring Shell 4 – Building](https://docs.spring.io/spring-shell/reference/building.html): JLine starters and terminal providers.
- [Spring Shell 4 – Flow Components](https://docs.spring.io/spring-shell/reference/components/ui/index.html): inputs, selectors, and interactive components.
- [Spring Shell 4 – Flow](https://docs.spring.io/spring-shell/reference/components/flow/index.html): chaining components into wizards and conditional navigation.
- [Spring Shell 4 – Terminal UI](https://docs.spring.io/spring-shell/reference/tui/index.html): experimental status and framework overview.
- [Spring Shell 4 – TerminalUI](https://docs.spring.io/spring-shell/reference/tui/intro/terminalui.html): creating UI, configuring views, event loop, and modal views.
- [Spring Shell 4 – Views](https://docs.spring.io/spring-shell/reference/tui/views/index.html): list of available views.
- [Spring Shell 4 – ProgressView](https://docs.spring.io/spring-shell/reference/tui/views/progress.html): progress state, spinner, and percentage.
- [Spring Shell 4 – Table API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/Table.html): rendering tables to available width.
- [Spring Shell – Releases](https://github.com/spring-projects/spring-shell/releases): check patch releases and new changes.
- [Lanterna – GitHub](https://github.com/mabe02/lanterna): Java library for text-mode UIs, terminals, screen buffers, and GUI toolkit.
