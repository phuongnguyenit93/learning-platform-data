# Shared State Between Commands Within the Same Script Session

A Spring Shell script often consists of multiple commands where later commands need the results of earlier ones. For example, a script selects a workspace, builds the project in that workspace, and then deploys the newly created build. For this sequence of operations to work, commands must read and update shared state while the script is running.

Spring Shell executes lines in a script sequentially within the same application. If commands share a default Spring bean with `singleton` scope, they access the same instance of that bean within the same application context. This is the foundation for sharing data between commands. In-memory state exists only in the current application context; it is not automatically carried over to another process or startup.

## 1. A Script Is a Sequence of Commands Within the Same Application

A Spring Shell script is a file containing application commands. Each line is parsed and executed as a command; a later line can use data that an earlier line wrote to a shared service.

Example:

```text
workflow reset
workspace select --name storefront
project build
project deploy
workflow status
```

This flow has dependencies:

1. `workflow reset` clears any state left over from a previous run.
2. `workspace select` stores the active workspace.
3. `project build` reads the workspace to build the right project and records the build ID.
4. `project deploy` reads both the workspace and the recorded build ID to deploy the right artifact.
5. `workflow status` displays the state after completion.

Scripts do not automatically create a Java variable per line. Data that needs to be passed between commands must be stored in a place accessible to all commands, such as a Spring bean, a database, or a dedicated state store.

## 2. Sharing Scope Within the Application Context

Spring beans default to `singleton` scope: one bean definition corresponds to one instance per Spring IoC container. When multiple commands are injected with the same state holder bean, they receive that same instance.

```mermaid
flowchart TD
    A[Script file] --> B[Spring Shell]
    B --> C[workspace select]
    B --> D[project build]
    B --> E[project deploy]
    C --> F[WorkflowState singleton]
    D --> F
    E --> F
```

This means:

- Lines within the same script execution can share state via a singleton bean.
- Commands invoked manually in the same interactive session also use that state holder.
- If you run `script --file ...` from an interactive session, the state remains after the script ends until another command changes or resets it.
- If you launch a new process, that process creates a new application context and in-memory state starts fresh at its initial values.

For example, these two invocations are two independent processes:

```bash
java -jar app.jar workspace select --name storefront
java -jar app.jar project build
```

The second command cannot read the workspace selected in the first process if the application only stores state in a bean. To share across multiple processes, you must persist the workspace to a file, a database, or an external service.

Do not confuse a state holder with `CommandContext`. `CommandContext` provides data for the current command such as parsed input, registry, and output writer. It is not a shared state store across command invocations.

## 3. Running Scripts by Spring Shell Version

### Spring Shell 3.x

In Spring Shell 3.x, `ScriptShellRunner` can accept an argument starting with `@` to read a script file at startup:

```bash
java -jar app.jar @deploy.txt
```

The application reads and executes the script inside the started process. The built-in `script` command can also read a local file and replay commands line by line inside the shell. The 3.4 documentation states that file contents are read just like interactive shell input: lines starting with `//` are comments, and lines ending with `\` can continue onto the next line.

Example:

```text
// Build and deploy storefront
workflow reset
workspace select --name storefront
project build
project deploy
```

Starting in Spring Shell 3.3, only `NonInteractiveShellRunner` is enabled by default. When using `@file`, ensure the script runner is enabled according to your 3.x version's configuration:

```yaml
spring:
  shell:
    script:
      enabled: true
```

### Spring Shell 4.x

In Spring Shell 4.x, `NonInteractiveShellRunner` supports running a single command or a script by prefixing the file path with `@`:

```bash
java -jar app.jar @deploy.txt
```

4.x also provides the built-in `script` command to run a file from the shell:

```text
script --file /absolute/path/to/deploy.txt
script --file classpath:scripts/deploy.txt
script --file file:/absolute/path/to/deploy.txt
```

The 4.0.4 documentation specifies that each script line contains one command; commands run in order from the file and comments start with `//`. When running a script via `script --file` in the interactive shell, the application context remains alive after the script completes.

Runner differences between 3.x and 4.x do not change the state-sharing principle: commands only observe the same state within the scope of the application context executing them. In 4.x, `NonInteractiveShellRunner` handles both single commands and scripts; there is no longer a separate `ScriptShellRunner` as in 3.x.

## 4. Storing Shared State in a Spring Bean

Do not store workflow data in fields of individual command classes if multiple commands need to read and update it together. Create a state holder bean with clear responsibilities.

The example below uses Spring Shell 4.x. The state holder tracks the currently selected workspace and the most recent build ID:

```java
import org.springframework.stereotype.Component;

@Component
public class WorkflowState {

    private String activeWorkspace;
    private String lastBuildId;

    public synchronized void selectWorkspace(String workspace) {
        if (workspace == null || workspace.isBlank()) {
            throw new IllegalArgumentException("Workspace must not be blank");
        }
        this.activeWorkspace = workspace;
        this.lastBuildId = null;
    }

    public synchronized String requireWorkspace() {
        if (activeWorkspace == null) {
            throw new IllegalStateException(
                    "No workspace selected; run workspace select first"
            );
        }
        return activeWorkspace;
    }

    public synchronized void recordBuild(String buildId) {
        if (activeWorkspace == null) {
            throw new IllegalStateException("No workspace selected");
        }
        this.lastBuildId = buildId;
    }

    public synchronized Snapshot snapshot() {
        return new Snapshot(activeWorkspace, lastBuildId);
    }

    public synchronized void reset() {
        activeWorkspace = null;
        lastBuildId = null;
    }

    public record Snapshot(String workspace, String buildId) {
    }
}
```

`@Component` registers the state holder in the application context. Because the default scope is singleton, commands that inject `WorkflowState` all use the same instance. The `synchronized` methods protect reads and writes across state fields under concurrent calls.

When switching workspaces, clearing `lastBuildId` is intentional: the previous build ID belonged to the old workspace and must not be used to deploy the new workspace. Identify dependencies between state fields and clear stale data whenever a foundational value changes.

## 5. Commands Reading and Updating Shared State

The workspace selection command writes state:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class WorkspaceCommands {

    private final WorkflowState state;

    public WorkspaceCommands(WorkflowState state) {
        this.state = state;
    }

    @Command(name = "workspace select", description = "Select the current workspace.")
    public String select(
            @Option(longName = "name", required = true) String name) {
        state.selectWorkspace(name);
        return "Selected workspace " + name;
    }

    @Command(name = "workspace show", description = "Display the current workspace.")
    public String show() {
        WorkflowState.Snapshot snapshot = state.snapshot();
        return snapshot.workspace() == null
                ? "No workspace selected"
                : "Current workspace: " + snapshot.workspace();
    }
}
```

The build command reads the workspace and records the build ID after the service completes:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class ProjectCommands {

    private final WorkflowState state;
    private final BuildService buildService;
    private final DeploymentService deploymentService;

    public ProjectCommands(
            WorkflowState state,
            BuildService buildService,
            DeploymentService deploymentService) {
        this.state = state;
        this.buildService = buildService;
        this.deploymentService = deploymentService;
    }

    @Command(name = "project build", description = "Build the current workspace.")
    public String build() {
        String workspace = state.requireWorkspace();
        BuildResult result = buildService.build(workspace);
        state.recordBuild(result.id());
        return "Build succeeded: " + result.id();
    }

    @Command(name = "project deploy", description = "Deploy the latest build.")
    public String deploy() {
        WorkflowState.Snapshot snapshot = state.snapshot();
        if (snapshot.workspace() == null || snapshot.buildId() == null) {
            throw new IllegalStateException(
                    "Workspace must be selected and built successfully before deploying"
            );
        }
        deploymentService.deploy(snapshot.workspace(), snapshot.buildId());
        return "Deployed build " + snapshot.buildId()
                + " for " + snapshot.workspace();
    }
}
```

`BuildService`, `DeploymentService`, and `BuildResult` represent the application's business components. Commands only coordinate the required inputs and state; build/deploy logic stays in services so it can be reused outside Spring Shell.

Call `recordBuild` only after the build succeeds. If the build fails, the previous build ID should not be replaced by a bogus success ID. If you want to track failed builds, store a separate `lastBuildFailure` instead of overwriting `lastBuildId`.

## 6. A Complete Script Using Shared State

Create `deploy.txt`:

```text
// Start a new workflow
workflow reset
workspace select --name storefront
workspace show
project build
project deploy
workflow status
```

During execution, the commands read and update the same `WorkflowState`:

| Order | Command | State after execution |
| --- | --- | --- |
| 1 | `workflow reset` | `activeWorkspace = null`, `lastBuildId = null` |
| 2 | `workspace select --name storefront` | `activeWorkspace = storefront` |
| 3 | `workspace show` | Reads and displays `storefront` |
| 4 | `project build` | Reads `storefront`, builds, and stores `lastBuildId` |
| 5 | `project deploy` | Reads `storefront` and `lastBuildId`, then deploys |
| 6 | `workflow status` | Reads current state snapshot |

To run with the non-interactive runner:

```bash
java -jar app.jar @deploy.txt
```

Or in Spring Shell 4.x interactive mode:

```text
script --file deploy.txt
```

If a user runs `project deploy` before `workspace select` or before `project build`, the state holder rejects the operation with a specific message. This protects execution dependencies even when users invoke commands manually instead of running the full script.

## 7. Initializing and Resetting State per Run

State in a singleton bean does not automatically know when a new script starts or a previous script ends. If an application runs multiple scripts within the same interactive session, state from the previous run may still remain.

A simple convention is:

- Call `workflow reset` on the first line of the script to start with clean state.
- Subsequent commands create and consume the current workflow's state.
- Call `workflow status` on the last line to confirm results; if state must be cleared immediately upon completion, call `workflow reset` again.

The reset command can be declared as follows:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class WorkflowCommands {

    private final WorkflowState state;

    public WorkflowCommands(WorkflowState state) {
        this.state = state;
    }

    @Command(name = "workflow reset", description = "Clear the current workflow state.")
    public String reset() {
        state.reset();
        return "Workflow state reset";
    }

    @Command(name = "workflow status", description = "Display workflow state.")
    public String status() {
        WorkflowState.Snapshot snapshot = state.snapshot();
        return "workspace=" + snapshot.workspace()
                + ", buildId=" + snapshot.buildId();
    }
}
```

If a script fails before the final reset line, state may remain in the interactive session. The `workflow reset` line at the start of the next run clears stale data. For workflows that require guaranteed cleanup even when a command throws an exception, orchestrate the script through a layer with `try/finally`, or store state keyed by run ID so it can expire and be reconciled.

Do not clear workflow state inside the `finally` block of each individual command. If `project build` clears state as soon as it finishes, `project deploy` will no longer have the build ID to use. `finally` is suitable for temporary per-command resources; state shared across multiple commands needs the workflow's own lifecycle.

## 8. Shared State Is Not a Script-Wide Transaction

Having commands share state does not turn the entire script into a single transaction. If `workspace select` and `project build` succeed and `project deploy` then fails, side effects from the first two commands are not automatically rolled back.

Design each step according to these principles:

- Record successful state only after the corresponding operation completes.
- Use explicit identifiers or results so later commands know which data they are consuming.
- If an operation may be re-run, make it idempotent or use an idempotency key.
- If a step fails, record the failing step and retain enough information to resume or reconcile.
- Do not assume the script will automatically undo commands that already ran earlier.

For example, if `project build` succeeds but `project deploy` fails due to a timeout, do not erase `lastBuildId`. Operators can inspect deployment status and retry that exact build. If it is unclear whether the deployment succeeded on the server side, query status before re-submitting to avoid duplicate deployments.

The script documentation describes command execution order, but you should not infer that every version or configuration shares the exact same stop-or-continue policy after an error. Test error behavior in your target runner and implement checkpoints, retries, or recovery steps yourself when the workflow requires them.

## 9. Limitations with Multiple Scripts or Multiple Processes

A singleton state holder shares data across all commands that use it within the same application context. This works well for a single-user CLI session, but requires care when multiple workflows run concurrently:

| Scenario | In-memory singleton state | Appropriate design |
| --- | --- | --- |
| Multiple lines in one sequential script | Shared properly | One state holder for the workflow |
| User runs follow-up commands in the same interactive shell | Shared properly | Retain state until reset or context shutdown |
| Two scripts run concurrently in the same context | Can overwrite each other's state | Store state per `runId`/`sessionId` or serialize execution |
| Two separate `java -jar` processes | Not shared | Database, file, or external state service |
| Application restarts | In-memory state is lost | Persist data needed for recovery to durable storage |

`synchronized` methods or `AtomicReference` only protect concurrent access to data; they do not isolate state per script. If two scripts share one singleton, they can still overwrite each other's workspace or build ID even when each write operation is synchronized.

For parallel workflows, assign a distinct `runId` to each run and use it as a key:

```text
workflow start --run-id deploy-2026-11-26-001
workspace select --run-id deploy-2026-11-26-001 --name storefront
project build --run-id deploy-2026-11-26-001
project deploy --run-id deploy-2026-11-26-001
```

The state holder must then store a `Map<RunId, WorkflowSnapshot>` or access a data store keyed by `runId`. Across multiple processes or multiple machines, use an external store instead of an in-memory `Map`.

## 10. Choosing What Data Belongs in Shared State

Store only data that subsequent commands need and that has a clear lifecycle:

| Data | Store in session state? | Reason |
| --- | --- | --- |
| Selected workspace | Yes | Later commands need the working context |
| Latest successful build ID | Yes | Deploy needs to identify the specific artifact |
| Temporary file path | Only while needed | Must be cleaned up when no longer used |
| Passwords or access tokens | Should not be stored in plain state | Requires a credential store or proper security mechanism |
| Entire contents of large files | No | Keep a reference/path or stream data as needed |
| Results needed after JVM exit | Do not keep only in memory | Write to a database or file |
| Running flag for a command | Yes, with proper lifecycle cleanup | Prevents conflicting operations from running simultaneously |

State should store IDs or references rather than copying entire domain objects. For example, storing `buildId` and letting the service reload the build from a repository keeps state lightweight, easy to inspect, and avoids holding stale objects in memory longer than necessary.

## 11. Testing Shared State Between Commands

Tests must prove that a later command actually observes changes made by an earlier command.

**Integration tests within the same application context:**

1. Reset state.
2. Invoke `workspace select --name storefront`.
3. Invoke `workspace show` and assert it returns `storefront`.
4. Invoke `project build` and assert the build ID is stored.
5. Invoke `project deploy` and assert the service receives the expected workspace and build ID.
6. Reset state, invoke `project deploy`, and assert the command is rejected because no workspace/build is present.

**Script tests:**

- Run a script containing multiple interdependent commands.
- Verify commands execute in the exact order.
- Re-run the script in the same interactive context to verify the reset at the start of the script.
- Force a mid-script command to fail and verify remaining state can still be diagnosed or recovered.
- Run the same script via `@file` in a new process and verify state starts at initial values.
- If parallel execution is supported, test that two `runId` values do not read or overwrite each other's state.

With Spring Shell, you can use the shell testing utilities of your version to run commands through the same command infrastructure. In addition to testing individual commands, include at least one test that runs a sequence of commands in the same context; creating a fresh state holder per test will not catch bugs where commands use the wrong instance or fail to share state.

## 12. Common Errors

| Symptom | Cause | How to resolve |
| --- | --- | --- |
| Second command does not see the selected workspace | Each command creates a new state holder or multiple bean instances exist | Inject the same singleton bean from the application context |
| Script runs, but the next command has no build ID | Build ID is only printed to output and not saved to state | Write the ID to state after a successful build |
| Next script run uses the old workspace | State is not reset when starting a new workflow | Add `workflow reset` at the beginning of the script |
| State disappears on the next `java -jar` invocation | Each run creates a new process and context | Persist data needed across processes to durable storage |
| Two scripts overwrite each other's workspace | Sharing one singleton across concurrent workflows | Isolate state by `runId` or serialize execution |
| State is cleared before the next command reads it | Clearing shared state in each command's `finally` | Only clean up per-command temporary data; reset shared state per workflow lifecycle |
| Failed deploy erases the previous successful build ID | Combining build and deploy state into one overwritten field | Store build ID and deploy status separately |
| Script fails and progress is unknown | No checkpoints or per-step status | Save current step, result, and error code for reconciliation |

## 13. Checklist for Designing Shared State in Scripts

- Identify which data needs to be passed between commands.
- Place shared data in a Spring bean injected into the relevant commands.
- Keep in mind that singletons are shared only within a single application context.
- Confirm the script executes lines in the same process/context and in the expected order.
- Reset state at the start of each workflow if multiple scripts may run in the same context.
- Update success state only after the service completes.
- Do not clear shared state in individual commands' `finally` blocks.
- Design error steps, retries, checkpoints, and reconciliation for multi-step workflows.
- Use `runId` or isolated state when multiple workflows run concurrently.
- Persist to a database, file, or external service when sharing across processes or restarts.
- Do not store secrets or large objects in session state.
- Test the full command sequence within the same context as well as script failure cases.

## References

- [Spring Shell 3.4 — Script](https://docs.spring.io/spring-shell/reference/3.4/commands/builtin/script.html)
- [Spring Shell 3.4 — ScriptShellRunner API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/jline/ScriptShellRunner.html)
- [Spring Shell 4.0.4 — Script](https://docs.spring.io/spring-shell/reference/commands/builtin/script.html)
- [Spring Shell 4.0.4 — NonInteractiveShellRunner API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/NonInteractiveShellRunner.html)
- [Spring Framework — Bean Scopes and Singleton Scope](https://docs.spring.io/spring-framework/reference/core/beans/factory-scopes.html)
