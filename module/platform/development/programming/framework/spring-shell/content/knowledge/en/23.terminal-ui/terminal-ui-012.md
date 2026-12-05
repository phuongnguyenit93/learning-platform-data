# Compatibility Matrix Before Migrating UI to the Next Generation

Spring Shell 3.x provides a JLine-based Terminal UI toolkit for building console screens with layouts, nested views, keyboard/mouse events, dialogs, lists, and status bars. Spring Shell 4.x retains these concepts, but moves them to new modules and packages, changes how JLine dependencies are pulled in, and marks Terminal UI as an experimental feature.

Therefore, migrating from 3.x to 4.x is more than changing imports. Before migrating, inspect which UI layers, APIs, terminal providers, dependencies, and testing approaches your application currently uses. A compatibility audit reveals what can stay behaviorally intact, what requires code changes, and what must be re-verified on real terminals.

## Distinguishing UI Layers in Spring Shell

Spring Shell offers several interactive APIs that solve different problems:

| API | Purpose | Example |
|---|---|---|
| Command line and output writer | Accept commands/options, print line-oriented output | `customer-list`, `CommandContext.outputWriter()` |
| Single component | Prompt for one value or pick one item | `StringInput`, `PathInput`, `ConfirmationInput`, `SingleItemSelector` |
| `ComponentFlow` | Combine components into a sequential or branching wizard | Deployment form with environment, version, and confirmation |
| `TerminalUI` and `View` | Build TUI screens with layouts, focus, event loop, modals, and redraws | Dashboards, navigation menus, resource management screens |
| Table API | Render data in rows and columns | Customer lists or service statuses |

`ComponentFlow` is a step-by-step data prompt wizard. `TerminalUI` coordinates a view-based UI with an event loop and screen drawing region. An application may use both, but do not treat them as the same API. When inventorying before migration, search separately for `ComponentFlow`, `TerminalUI`, `ViewComponent`, `View`, `EventLoop`, `Screen`, and table classes.

## Support Matrix by Generation

| Item | Spring Shell 3.3.x/3.4.x | Spring Shell 4.0.x |
|---|---|---|
| Terminal UI framework | Provides `TerminalUI`, `TerminalUIBuilder`, `View`, `EventLoop`, `Screen`, and built-in views | Corresponding concepts remain; packages moved to `org.springframework.shell.jline.tui.*` |
| Built-in views | `AppView`, `BoxView`, `ButtonView`, `DialogView`, `GridView`, `InputView`, `ListView`, `MenuBarView`, `MenuView`, `ProgressView`, `StatusBarView`, `WindowView` | 4.0.x API still lists these views |
| Events | Key, mouse, signal, system, task, user, and view events | Still provides `EventLoop`, `keyEvents()`, `mouseEvents()`, `signalEvents()`, and `viewEvents()` |
| ComponentFlow | String, path, confirmation, single selector, and multi selector | Components remain; 4.0.x adds `NumberInput`/`NumberInputSpec` |
| Table | `spring-shell-table` module, package `org.springframework.shell.table` | Table API merged into `spring-shell-jline`, package `org.springframework.shell.jline.tui.table` |
| JLine dependency | Included in 3.x shell dependency model | No longer a dependency of `spring-shell-core`; add `spring-shell-jline` if JLine/TUI is needed |
| Documented stability | 3.4.3 docs describe the UI framework and APIs | 4.0.4 docs mark Terminal UI as experimental, subject to breaking changes |

This matrix describes API-level availability. It does not guarantee that every rendering detail, key binding, resize behavior, or terminal provider behaves identically across both versions. Re-verify against your application's actual terminals and dependencies.

## Checking Baseline Prerequisites Before Migrating

Spring Shell 4.x builds on Spring Framework 7 and requires Spring Boot 4 or newer when integrated with Spring Boot. Upgrade your application to the latest Spring Shell 3.4.x release before starting the migration, then upgrade the underlying Spring Boot/Framework and Spring Shell versions.

Key dependency changes:

| Component | 3.x | 4.x |
|---|---|---|
| Spring Boot integration | `spring-shell-autoconfigure` and versioned starters | `spring-shell-core-autoconfigure` or Spring Shell starters |
| JLine | Pulled in by 3.x configuration/modules | `spring-shell-core` does not depend on JLine; add `spring-shell-jline` for JLine shell and TUI |
| Table | `spring-shell-table` module | Merged into `spring-shell-jline` |
| Standard commands | `spring-shell-standard`/`spring-shell-standard-commands` modules | Merged into `spring-shell-core` |
| Framework baseline | Spring Framework 6 in the corresponding Boot 3 line | Spring Framework 7, Spring Boot 4+ |

If the application uses a Spring Boot starter, inspect the dependency tree to see which runner and JLine provider the starter pulls in. If the application configures the context manually or uses core modules directly, declare the Boot and JLine support modules explicitly. `TerminalUI` takes `org.jline.terminal.Terminal`; without the JLine module, upgrading `spring-shell-core` alone will not suffice to compile or run JLine-based UIs.

Example dependency for a Spring Boot 4 application choosing the Jansi JLine provider starter:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.shell</groupId>
        <artifactId>spring-shell-starter-jansi</artifactId>
    </dependency>
</dependencies>
```

If assembling modules manually, use `spring-shell-core-autoconfigure` together with `spring-shell-jline` and the required Boot dependencies. The `spring-shell-starter-jansi`, `spring-shell-starter-jni`, `spring-shell-starter-jna`, and `spring-shell-starter-ffm` starters select the respective JLine terminal provider; `ffm` requires JDK 22+. This is an example of starter selection, not a complete BOM. Use the Spring Shell BOM or matching dependency management to keep module versions aligned. Verify actual dependencies with `mvn dependency:tree` or `gradle dependencies`.

## API Package Mapping

Familiar UI classes still exist in the 4.x API, but their packages moved under `org.springframework.shell.jline.tui`. The table below maps imports to update:

| Component | 3.x Package | 4.x Package |
|---|---|---|
| `TerminalUI`, `TerminalUIBuilder`, `TerminalUICustomizer` | `org.springframework.shell.component.view` | `org.springframework.shell.jline.tui.component.view` |
| `View`, `AbstractView`, `BoxView`, `DialogView`, `GridView`, `ListView`, `AppView` | `org.springframework.shell.component.view.control` | `org.springframework.shell.jline.tui.component.view.control` |
| `EventLoop`, `KeyEvent`, `MouseEvent`, `ViewEvent` | `org.springframework.shell.component.view.event` | `org.springframework.shell.jline.tui.component.view.event` |
| `Screen`, `DefaultScreen`, `ScreenItem` | `org.springframework.shell.component.view.screen` | `org.springframework.shell.jline.tui.component.view.screen` |
| `ViewComponent`, `ViewComponentBuilder`, `ViewComponentExecutor` | `org.springframework.shell.component` | `org.springframework.shell.jline.tui.component` |
| `ComponentFlow`, `ComponentFlow.Builder`, input specs | `org.springframework.shell.component.flow` | `org.springframework.shell.jline.tui.component.flow` |
| `ComponentContext` | `org.springframework.shell.component.context` | `org.springframework.shell.jline.tui.component.context` |
| `Table`, `TableModel`, `TableBuilder` | `org.springframework.shell.table` | `org.springframework.shell.jline.tui.table` |

Do not blindly replace every `org.springframework.shell.component` string with `org.springframework.shell.jline.tui.component`. First verify in the 4.x Javadoc that the class belongs to the TUI/JLine API. Command/core APIs follow separate package moves, such as `org.springframework.shell.core.*`.

### Example Import Update for TerminalUI

In 3.x:

```java
import org.springframework.shell.component.view.TerminalUI;
import org.springframework.shell.component.view.TerminalUIBuilder;
import org.springframework.shell.component.view.control.BoxView;
```

In 4.x:

```java
import org.springframework.shell.jline.tui.component.view.TerminalUI;
import org.springframework.shell.jline.tui.component.view.TerminalUIBuilder;
import org.springframework.shell.jline.tui.component.view.control.BoxView;
```

The initialization pattern remains similar: obtain `TerminalUIBuilder`, create `TerminalUI`, configure views, set the root view, and run the event loop. Example using an auto-configured builder:

```java
@Autowired
TerminalUIBuilder builder;

void showDashboard() {
    TerminalUI ui = builder.build();
    BoxView root = new BoxView();
    ui.configure(root);
    ui.setRoot(root, true);
    ui.run();
}
```

Adjust package imports to the version you are building against. `ui.run()` is blocking; design a clear exit path such as handling a shortcut key and dispatching an interrupt event. Do not start the event loop on a thread the application still needs for background tasks or serving other commands.

### Example Import Update for ComponentFlow

In 3.x:

```java
import org.springframework.shell.component.context.ComponentContext;
import org.springframework.shell.component.flow.ComponentFlow;
```

In 4.x:

```java
import org.springframework.shell.jline.tui.component.context.ComponentContext;
import org.springframework.shell.jline.tui.component.flow.ComponentFlow;
```

Builder steps such as `clone()`, `reset()`, `withStringInput()`, `withPathInput()`, `withConfirmationInput()`, and `withSingleItemSelector()` remain in the 4.x API. The 4.0.x API also adds `withNumberInput()`. Verify result types, nullability, and validators for each component after updating imports; do not rely solely on method names still existing.

## Comparing View and Event Capabilities

Before migrating, inventory the UI features currently in use and verify their counterparts in the 4.x Javadoc:

| Feature in Use | 3.x API | 4.x Counterpart |
|---|---|---|
| Root screen and display bounds | `TerminalUI.setRoot(view, fullScreen)` | `TerminalUI.setRoot(...)` still exists |
| Configuring view integrations | `TerminalUI.configure(view)` | `configure(View)` still exists |
| Event loop | `TerminalUI.getEventLoop()` | `getEventLoop()` still exists |
| Keyboard events | `EventLoop.keyEvents()` | `keyEvents()` still exists |
| Mouse events | `EventLoop.mouseEvents()` | `mouseEvents()` still exists |
| Modals | `setModal(view)`/`setModal(null)` | Modal views and `ViewService` remain |
| Focus | `setFocus(view)` | `setFocus(View)` remains |
| Screen redraw | `TerminalUI.redraw()` | `redraw()` remains |
| Content rendering | `Screen`, `Screen.Writer`, `writerBuilder()` | Concepts remain in the new screen package |
| Non-fullscreen view execution | `ViewComponent.runBlocking()`/`runAsync()` in the corresponding 3.x APIs | `ViewComponent` and builder moved packages; recheck lifecycle and executor |

Built-in views such as `AppView`, `BoxView`, `ButtonView`, `DialogView`, `GridView`, `InputView`, `ListView`, `MenuBarView`, `MenuView`, `ProgressView`, `StatusBarView`, and `WindowView` still appear in the 4.x API. If your application uses custom views extending `AbstractView`, inspect drawing methods, key/mouse handling, focus, event registration, and any overridden protected methods.

## Differences Beyond Package Moves

### Nullability and JSpecify

Spring Shell 4 introduces null-safety annotations. Several 4.x APIs declare nullable return values more explicitly. For example, `Screen.clip(x, y, width, height)` in 3.x is declared as returning `Screen`, whereas 4.x declares `@Nullable Screen`. Migrated code must handle cases where no valid clip region exists:

```java
Screen clipped = screen.clip(x, y, width, height);
if (clipped != null) {
    drawContent(clipped);
}
```

Do not apply `@SuppressWarnings` to silence all nullability warnings. Check each API invoked by custom views, especially `Screen`, modals, focus, theme resolvers, view services, and values retrieved from component contexts.

### ComponentFlow Adds NumberInput

In the Spring Shell 3.4.3 `ComponentFlow.Builder` Javadoc, listed builders include string, path, confirmation, single selector, and multi selector. The 4.0.x API adds `NumberInputSpec` and `withNumberInput()`. If existing forms use `StringInput` for numeric entry, consider migrating to number input afterward; check `numberClass`, default value, required state, parsing, and validation to avoid altering the data contract.

### Terminal UI Maturity

Spring Shell 4.0.4 documentation marks Terminal UI as experimental and explicitly notes that breaking changes may occur as the platform evolves. Accordingly:

- Do not treat a package's presence in Javadoc as a long-term API stability guarantee.
- Pin Spring Shell and JLine versions in dependency management.
- Review release notes before upgrading patch/minor versions.
- Maintain tests for custom views and event handling to catch behavioral changes.
- If the UI is a critical product path, consider an internal adapter layer to minimize direct coupling to TUI APIs.

## Choosing the Right Shell Runner for TUI

In Spring Shell 4, `spring-shell-core` defaults to Java `Console` and does not pull in JLine. `SystemShellRunner` provides basic shell capabilities, but lacks advanced features like history, Tab completion, and rich text formatting. `JLineShellRunner` requires `spring-shell-jline` and fits applications using the JLine-based Terminal UI.

| Runner | Dependency | Capabilities |
|---|---|---|
| `SystemShellRunner` | Java Console, no JLine required | Basic shell; lacks history, completion, and rich text enhancements |
| `JLineShellRunner` | `spring-shell-jline` | JLine input, history, completion, rich terminal features, and TUI |
| `NonInteractiveShellRunner` | No interactive REPL required | Executes commands from process arguments and exits |

Spring Shell 4 requires selecting the shell mode at startup; interactive is enabled by default and can be disabled with `spring.shell.interactive.enabled=false`. Commands no longer carry `InteractionMode`; the 3.x `InteractionMode` enum has been removed. If your application relies on `@ShellMethod(interactionMode=...)` or checks `InteractionMode` to decide whether to launch a TUI, redesign around the shell mode and terminal capability at the appropriate entry point.

If TUI-launching commands use legacy `@ShellComponent`, `@ShellMethod`, or `@ShellOption` annotations, migrate to the new command annotations `@Command`, `@Option`, and `@Argument` in `org.springframework.shell.core.command.annotation`; legacy annotations were removed in 4.x.

Do not launch a full-screen TUI when the application is running in non-interactive mode or when output is piped. For automated paths, provide command options, configuration files, or machine-readable output instead of calling `TerminalUI.run()`.

## Verifying Tables and Output Alongside TUI

If screens use the table renderer, update both module and package together:

```java
// 3.x
import org.springframework.shell.table.Table;
import org.springframework.shell.table.TableModel;
```

```java
// 4.x
import org.springframework.shell.jline.tui.table.Table;
import org.springframework.shell.jline.tui.table.TableModel;
```

In 4.x, the table module is merged into `spring-shell-jline`. Verify formatters, sizing, wrapping, Unicode display width, and colors on real terminals. A table that renders cleanly on a mocked `Screen` is not guaranteed to look identical on Windows Terminal, macOS Terminal, SSH, or a Docker PTY.

## Post-Migration Testing

The 4.x migration guide lists several legacy test APIs that were removed, including `ShellWriteSequence`, `ShellTypeExcludeFilter`, `SpringShellTestProperties`, `@AutoConfigureShell`, and `@AutoConfigureShellTestClient`. Review current 4.x test support and replace removed test harnesses; do not retain 3.x imports merely because production code compiles.

Minimum test matrix:

| Area | Test Coverage | Pass Criterion |
|---|---|---|
| Dependencies | Build with Spring Boot 4/Framework 7 and dependency tree | No missing or mismatched core/JLine versions |
| Initialization | `TerminalUIBuilder.build()` and `configure(view)` | Views receive event loop, theme, and view service |
| Layout | Fullscreen and non-fullscreen root views | No layout breakage on narrow/wide terminals |
| Navigation | Key bindings, focus, menus, list selection | Navigation keys and focus move accurately |
| Modals | Opening/closing `DialogView` or modal views | Modal receives input and restores focus to the right view on close |
| Event loop | Key, mouse, signal, redraw, and interrupt | No dropped events and no hang on exit |
| Rendering | Screen writer, borders, text, theme, and colors | No leaked escape sequences and no misaligned Unicode |
| Resize | Shrinking/expanding terminal while running | Views lay out cleanly again |
| ComponentFlow | Every input type, defaults, required flags, validation, result context | Returned values preserve expected types and semantics |
| Table | Sorting, sizing, wrapping, empty/null values | Table renders accurately at target terminal widths |
| Non-interactive | Running commands with non-TTY stdin/stdout | Does not start event loop or wait for keystrokes |
| Exit/lifecycle | Exiting via shortcut, signal, and exception | Terminal is restored; threads/event loop terminate |

Beyond automated tests, run acceptance tests on real terminals. Test at least one Windows environment and one POSIX environment if your product supports both; test SSH/Docker when users run the CLI inside containers or remote sessions.

## Migration Decision Workflow

1. Identify whether the application uses `ComponentFlow`, `TerminalUI`/`ViewComponent`, tables, or plain command output.
2. Inventory packages/imports and custom classes extending `AbstractView` or using `EventLoop`.
3. Confirm the target Spring Boot 4+, Spring Framework 7, and Java baseline.
4. Upgrade to the latest Spring Shell 3.4.x release and re-run existing tests for a baseline.
5. Choose 4.x dependencies: core/autoconfigure or starter, adding `spring-shell-jline` if JLine/TUI is needed.
6. Update packages per the mapping table; inspect ComponentFlow, ComponentContext, ViewComponent, and Table separately.
7. Fix nullability, lifecycle handling, shell runners, and any `InteractionMode` dependencies.
8. Replace removed test harnesses and add tests for event loop, resize, modals, key/mouse input, and non-interactive mode.
9. Run acceptance tests on real terminals, verifying output and process exit behavior.
10. Release only once dependencies, TUI behavior, and non-interactive fallbacks all pass.

## Go / No-Go Criteria

| Condition | Decision |
|---|---|
| Application needs full-screen views, an event loop, or JLine rich terminal features | Justifies adopting `spring-shell-jline` and evaluating 4.x TUI |
| Uses only commands, output writers, and simple tables | Can migrate core/commands first; full-screen TUI is unnecessary |
| Cannot yet upgrade Spring Boot to 4/Framework 7 | Cannot migrate to Spring Shell 4 yet; stay on a compatible 3.x release |
| Heavy use of custom views with no terminal tests | Hold migration release until terminal tests are added |
| Requires strictly stable TUI APIs with zero tolerance for breaking changes | Assess experimental risk of 4.x TUI before committing |
| Dependency tree lacks `spring-shell-jline` while code uses `TerminalUI`/JLine | Not ready; add the appropriate module or switch runners |

There is no need to convert every command into a full-screen interface simply because you upgraded the framework. Keep the level of UI users actually need and migrate only capabilities that deliver clear value. If adopting Terminal UI 4.x, treat it as an area requiring explicit version, dependency, and testing risk management.

## Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `TerminalUI` not found after upgrade | Imports still use 3.x packages | Switch to `org.springframework.shell.jline.tui.component.view` |
| `ComponentFlow` or `ComponentContext` not found | Flow/context packages moved | Use `org.springframework.shell.jline.tui.component.flow` and `.context` |
| `Table` not found | Table module/package changed | Add `spring-shell-jline` and update imports to `.jline.tui.table` |
| Missing `TerminalUIBuilder` bean or JLine Terminal | Core no longer pulls JLine | Inspect dependency tree and add `spring-shell-jline` |
| History/completion disappeared | Application is running `SystemShellRunner` | Select `JLineShellRunner` and include the JLine module |
| Compile error referencing `InteractionMode` | Enum was removed in 4.x | Configure shell mode at startup and redesign commands around it |
| Nullability warning or error on `Screen.clip()` | 4.x API returns nullable | Check for `null` before using the clipped screen |
| ComponentFlow number input fails to compile on 3.4.3 | `withNumberInput()` does not exist in 3.4.3 builder | Use existing inputs or adopt `NumberInput` only after upgrading to 4.x |
| TUI renders differently on user terminals | Differences in capabilities, fonts, Unicode, width, or JLine version | Test on real terminals and adjust fallbacks/layouts |
| Tests fail to compile after upgrade | 3.x test APIs were removed | Use 4.x test support and rewrite sequence/session tests |
| TUI fails to exit or leaves terminal in a broken state | Event loop was not interrupted/cleaned up | Handle exit paths, signals, and view/event-loop lifecycles |

## References

- [Spring Shell 3.4.3 — Terminal UI Appendix](https://docs.spring.io/spring-shell/reference/3.4/appendices/tui/index.html): introduction to the UI framework and view development in the 3.4.x line.
- [Spring Shell 3.3.0 API — TerminalUI](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/TerminalUI.html): event loop, root view, modals, focus, redraw, and running the UI.
- [Spring Shell 3.3.0 API — View](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/control/View.html): view contract and handlers.
- [Spring Shell 3.3.0 API — EventLoop](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/event/EventLoop.html): key, mouse, signal, system, and view events.
- [Spring Shell 3.4.3 API — ComponentFlow.Builder](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/ComponentFlow.Builder.html): input builders in 3.4.3.
- [Spring Shell 4.0.4 — Terminal UI](https://docs.spring.io/spring-shell/reference/tui/index.html): TUI framework and experimental status.
- [Spring Shell 4.0.3 API — TerminalUI](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/component/view/TerminalUI.html): API coordinating terminal, event loop, and views in 4.x.
- [Spring Shell 4.0.3 API — TerminalUIBuilder](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/component/view/TerminalUIBuilder.html): building/configuring TerminalUI and applying customizers/themes.
- [Spring Shell 4.0.3 API — EventLoop](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/component/view/event/EventLoop.html): event API in the new package.
- [Spring Shell 4.0.3 API — Screen](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/component/view/screen/Screen.html): screen, cursor, resize, clip, and writer.
- [Spring Shell 4.0.3 API — ComponentFlow.Builder](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/component/flow/ComponentFlow.BaseBuilder.html): input builders and `NumberInput` in 4.x.
- [Spring Shell 4.0.3 API — View package](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/component/view/control/package-summary.html): list of built-in views in 4.x.
- [Spring Shell 4.0.3 — Building](https://docs.spring.io/spring-shell/reference/building.html): list of starters and JLine terminal providers (`jansi`, `jni`, `jna`, `ffm`).
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide): Boot/Framework baseline, module split, JLine dependency, runners, command interactivity, test API, and package migration.
