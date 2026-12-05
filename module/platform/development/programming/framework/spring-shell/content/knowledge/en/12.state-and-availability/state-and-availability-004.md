# @ShellMethodAvailability in the Legacy 3.x Model

In a Spring Shell application, some commands are only valid when the application is in a specific state. For example, a user can only download data after connecting to a server, only deploy once an environment has been selected, or only close a session while that session is open.

In Spring Shell 3.x's legacy annotation model, `@ShellMethodAvailability` links a command declared with `@ShellMethod` to a method returning `Availability`. This method tells Spring Shell whether the command can currently be invoked and provides a reason when the command is unavailable.

This lesson focuses on the three supported declaration styles: using the `commandNameAvailability` naming convention, specifying the check method name on the command via `@ShellMethodAvailability`, and using a shared method to control multiple commands. It also explains how to organize state, write unavailability reasons, write tests, and distinguish the legacy API from the new annotation model.

## 1. A command exists, yet may not be available

Two states must be distinguished:

- **Unregistered command:** Spring Shell does not know that command name, so it cannot resolve the invocation.
- **Registered but unavailable command:** Spring Shell recognizes the command, but current execution preconditions are not met.

For example, an application has a `download` command. This command always exists in the shell, but can only be invoked after the user connects:

~~~text
shell:> download
Command 'download' exists but is not currently available because you are not connected.

shell:> connect
Connected

shell:> download
Download completed
~~~

Availability helps users understand which step must be completed before performing an action. Unavailable commands remain part of the shell interface, and this status is also used in built-in help.

Some conditions commonly represented with availability:

| Command | Precondition for availability |
|---|---|
| `download` | Connected to the server |
| `disconnect` | An active connection session exists |
| `deploy` | Deployment environment has been selected |
| `commit` | An open transaction exists |
| `report export` | A report to export has been selected |
| `project delete` | A project is selected and the session meets required conditions |

Availability is suited for state preconditions that can be checked before a command starts. It does not replace input validation or permission checks in business logic.

## 2. Availability and API classes in Spring Shell 3.x

In the legacy model, Spring Shell uses two primary components:

- `@ShellMethod` marks a method that can be invoked as a command.
- `Availability` represents the current status of a command.

`Availability` belongs to the `org.springframework.shell` package:

~~~java
import org.springframework.shell.Availability;
~~~

This class provides two factory methods:

~~~java
Availability.available()
Availability.unavailable("you are not connected")
~~~

`Availability.available()` indicates that the command can execute. `Availability.unavailable(reason)` indicates that the command cannot execute yet and carries an explanatory reason.

The result can be inspected via:

~~~java
availability.isAvailable();
availability.getReason();
~~~

The method providing availability must take no parameters and return `Availability`. It usually reads application-managed state, such as connection state, project state, or transaction state.

## 3. Requirements for Spring Shell to recognize an availability method

The legacy model requires the command class to be annotated with `@ShellComponent`, and command methods to be annotated with `@ShellMethod`.

Basic structure example:

~~~java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class RemoteCommands {

    @ShellMethod("Connect to the remote server.")
    public void connect() {
        // Establish connection.
    }

    @ShellMethod("Download data from the remote server.")
    public void download() {
        // Download data.
    }
}
~~~

Spring Shell registers both methods as commands. To control availability for `download`, we add a method returning `Availability`.

An availability method is not a command. Do not annotate it with `@ShellMethod`; Spring Shell uses it as a state checker for registered commands.

The `@ShellMethodAvailability` annotation belongs to package:

~~~java
import org.springframework.shell.standard.ShellMethodAvailability;
~~~

This annotation can be placed on a command method or on an availability method, depending on the chosen linking approach.

## 4. Approach 1: using the `commandNameAvailability` naming convention

This is the simplest approach. If the command method is named `download`, Spring Shell automatically looks for a method named `downloadAvailability` in the same class.

~~~java
@ShellComponent
public class RemoteCommands {

    private boolean connected;

    @ShellMethod("Connect to the remote server.")
    public String connect() {
        // In a real application, only set connected after the connection succeeds.
        connected = true;
        return "Connected";
    }

    @ShellMethod("Download data from the remote server.")
    public String download() {
        return "Download completed";
    }

    public Availability downloadAvailability() {
        return connected
                ? Availability.available()
                : Availability.unavailable("you are not connected");
    }
}
~~~

When the application starts, Spring Shell recognizes `download` as a command and detects `downloadAvailability()` via the naming convention.

Before connecting:

~~~text
shell:> download
Command 'download' exists but is not currently available because you are not connected.
~~~

After `connect()` updates the state successfully, `downloadAvailability()` returns `Availability.available()` and the command can be invoked.

### 4.1. Naming rules

If the command method is:

~~~java
@ShellMethod
public void download() {
}
~~~

then the convention-based check method is:

~~~java
public Availability downloadAvailability() {
    // ...
}
~~~

The name is formed from the **Java method name of the command** plus the `Availability` suffix. Even if the command has a custom `key` or multiple aliases, the convention still relies on the Java method name. Therefore, when the external command name differs significantly from the method name, consider using the explicit linking approach in the next section.

### 4.2. When to use the naming convention?

This approach fits well when:

- Each command has its own availability condition.
- The command method name and availability method name are easy to associate.
- The command class does not have many complex state rules.
- You want to keep the code short and easy to read.

If multiple commands depend on the same state, you can use a shared method to avoid duplicating the condition.

## 5. Approach 2: specifying the availability method with `@ShellMethodAvailability`

If you do not want to use the default naming convention, you can place `@ShellMethodAvailability` directly on the command method. The annotation's value is the name of the availability method to call.

~~~java
@ShellComponent
public class RemoteCommands {

    private boolean connected;

    @ShellMethod("Download data from the remote server.")
    @ShellMethodAvailability("remoteSessionAvailability")
    public String download() {
        return "Download completed";
    }

    public Availability remoteSessionAvailability() {
        return connected
                ? Availability.available()
                : Availability.unavailable("you are not connected");
    }
}
~~~

In this example:

- `download()` is the command execution method.
- `remoteSessionAvailability()` is the check method.
- The string `"remoteSessionAvailability"` in the annotation must match the check method name.

`value` in this position is the availability method name, not the command name or alias.

This explicit declaration helps readers immediately recognize which condition a command depends on. It is also useful when a check method has a domain-oriented name, such as `isRemoteSessionReady()` or `canExportCurrentReport()`.

### 5.1. Do not confuse method name with command key

Suppose a command has the key `remote download`, while the Java method is named `download`:

~~~java
@ShellMethod(
    value = "Download data from the remote server.",
    key = "remote download"
)
public String download() {
    return "Download completed";
}
~~~

Under the automatic convention, the availability method is still named `downloadAvailability()`, because the convention is based on the Java method name.

If using explicit linking, the annotation specifies the check method name:

~~~java
@ShellMethodAvailability("canDownload")
~~~

Do not put `remote download` into `@ShellMethodAvailability` on a command method. That string is the command name invoked by the user, whereas `value` in this position requires the name of the method returning `Availability`.

## 6. Approach 3: using one availability method for multiple commands

Multiple commands can depend on the same state. For example, both `download` and `disconnect` only make sense when a connection session is active.

Instead of placing the annotation on each command method, you can place `@ShellMethodAvailability` directly on the method returning `Availability` and list the commands that method controls.

~~~java
@ShellComponent
public class RemoteCommands {

    private boolean connected;

    @ShellMethod("Connect to the remote server.")
    public String connect() {
        connected = true;
        return "Connected";
    }

    @ShellMethod("Download data from the remote server.")
    public String download() {
        return "Download completed";
    }

    @ShellMethod("Disconnect from the remote server.")
    public String disconnect() {
        connected = false;
        return "Disconnected";
    }

    @ShellMethod("Show the current connection status.")
    public String status() {
        return connected ? "Connected" : "Disconnected";
    }

    @ShellMethodAvailability({"download", "disconnect"})
    public Availability connectedSessionAvailability() {
        return connected
                ? Availability.available()
                : Availability.unavailable("you are not connected");
    }
}
~~~

In this example:

- `download` and `disconnect` share `connectedSessionAvailability()`.
- `status` is not in the list, so it can still be invoked to inspect the state.
- When `connected` is `false`, both commands in the list are unavailable.
- When `connected` is `true`, both commands become available.

The value of `@ShellMethodAvailability` on an availability method is the command names or aliases that the method controls. This differs from when the annotation is placed on a command method.

### 6.1. One method controlling all commands in a class

If you place the annotation on an availability method without passing any value:

~~~java
@ShellMethodAvailability
public Availability availabilityOnWeekdays() {
    return isWeekday()
            ? Availability.available()
            : Availability.unavailable("today is not a working day");
}
~~~

The default value of `@ShellMethodAvailability.value()` is `{"*"}`. The `*` wildcard means the method applies to all commands implemented in the same class.

This is convenient when an entire command class operates only under one shared condition. However, be cautious if the class also contains commands that always need to work, such as `status`, business `help`, or `connect`. A wildcard method can unintentionally make those commands unavailable.

If only certain commands should be affected, explicitly list the command names or separate them into different `@ShellComponent` classes.

### 6.2. Command names and aliases in the list

If a command declares multiple keys, the control list can reference the corresponding command name or alias.

~~~java
@ShellMethod(
    value = "Download data from the remote server.",
    key = {"download", "remote download"}
)
public String download() {
    return "Download completed";
}

@ShellMethodAvailability({"download", "remote download"})
public Availability remoteSessionAvailability() {
    return connected
            ? Availability.available()
            : Availability.unavailable("you are not connected");
}
~~~

Use the exact declared keys. If a command has multiple aliases and you want every invocation name to reflect the same state, inspect the alias list so none are missed.

## 7. Comparing the three linking approaches

| Declaration style | Placed where? | Linking value | Best suited when |
|---|---|---|---|
| Naming convention | No annotation needed | `download` → `downloadAvailability()` | A single command has its own check method |
| Explicit link | On the `@ShellMethod` method | Availability method name | You want to choose an explicit check method name |
| Shared across commands | On the method returning `Availability` | Command names or aliases | Multiple commands share the same state |

Choose the approach that fits the class structure. Avoid declaring multiple mechanisms for the same command without a clear reason, as it makes it harder for maintainers to see which method controls availability.

## 8. How to write unavailability reasons

When a command is not yet available, Spring Shell needs a reason to explain why to the user:

~~~java
return Availability.unavailable("you are not connected");
~~~

The message is assembled so that it reads naturally, for example:

~~~text
Command 'download' exists but is not currently available because you are not connected.
~~~

Because the shell prepends the explanatory clause, the reason should follow these rules:

- Start with a lowercase letter.
- Do not add a trailing period.
- State the missing condition in language the user understands.
- Avoid technical details such as variable names, exceptions, or internal codes.

Examples:

| Internal reason | Reason to display |
|---|---|
| Not connected to server | `you are not connected` |
| No project selected | `no project is selected` |
| No report available | `no report is available for export` |
| Transaction already closed | `the transaction is already closed` |
| Not signed in | `you are not signed in` |

There is no need to pass a complete sentence to `unavailable(reason)`, as Spring Shell merges the reason into its message.

## 9. Availability is used in help and at command invocation

Availability is not checked only when the user enters a command. Unavailable command status is also used in built-in help.

Users can view the command list using:

~~~text
shell:> help
~~~

If a command is unavailable, this status is reflected in help according to the behavior of the Spring Shell version in use. When a user invokes an unavailable command, the shell reports that the command exists but cannot currently execute and prints the reason.

This helps users distinguish between:

- Mistyping a command name or invoking an unregistered command.
- A command that exists but whose current preconditions are not met.
- A command that ran and encountered an error during execution.

Do not use availability to hide a command from help if the real goal is to remove the command from the interface. Availability represents execution state; hiding or registering/unregistering commands is a separate mechanism.

## 10. Managing the state that availability reads

An availability method needs to read a reliable source of state. In a small example, state might be a boolean. Real applications should usually separate session state from the command class so components share a single rule.

Example of a bean managing a connection session:

~~~java
@Component
public class RemoteSession {

    private volatile boolean connected;

    public boolean isConnected() {
        return connected;
    }

    public void markConnected() {
        connected = true;
    }

    public void markDisconnected() {
        connected = false;
    }
}
~~~

Both the command and the availability method use this bean:

~~~java
@ShellComponent
public class RemoteCommands {

    private final RemoteSession session;

    public RemoteCommands(RemoteSession session) {
        this.session = session;
    }

    @ShellMethod("Connect to the remote server.")
    public String connect() {
        // Perform the real connection first; only update state on success.
        session.markConnected();
        return "Connected";
    }

    @ShellMethod("Download data from the remote server.")
    public String download() {
        return "Download completed";
    }

    public Availability downloadAvailability() {
        return session.isConnected()
                ? Availability.available()
                : Availability.unavailable("you are not connected");
    }
}
~~~

In a real application, `connect()` must call the remote client first before marking connected. If the connection operation fails, the state must remain disconnected.

Similarly, only mark disconnected after the disconnect procedure completes according to application rules. If the connection drops unexpectedly, the session management component must update the state so availability reflects the new condition.

### 10.1. Avoid heavy I/O inside availability methods

An availability method can be called by Spring Shell whenever it needs to determine command status, including in help contexts. Therefore, the method should be fast and produce no side effects.

Avoid:

- Opening a new network connection on every availability check.
- Running heavy database queries just to determine whether a command can be invoked.
- Mutating application state inside an availability method.
- Writing data or executing business operations.
- Holding long locks or waiting on tasks without timeouts.

Read state already managed in memory or a health state updated in a controlled manner. Connecting, authenticating, or recovering services belongs in commands or dedicated services.

### 10.2. Scope of state

A singleton bean holding `connected` fits a local CLI application with a single session. If the application serves multiple users or multiple concurrent sessions, connection state must be tied to the proper session or user context.

Do not use one shared singleton variable to represent independent state for multiple users, as one user's command would alter availability for everyone else.

## 11. Availability does not replace validation, authorization, or error handling

Availability only helps the shell determine current preconditions before calling a command. It does not guarantee the business operation will succeed.

For example, `download` may be available while the connection is active. Yet immediately after the shell checks availability, the connection might drop. The command still needs to handle errors from the remote client.

Distinguish clearly:

| Mechanism | Question answered | Example |
|---|---|---|
| Availability | Can the command start right now? | Are we connected yet? |
| Validation | Are the input values valid? | Is the filename format valid? |
| Authorization | Does the user have permission to execute? | Allowed to download this report? |
| Exception handling | What happens when execution encounters an error? | Server disconnects mid-download |

Do not treat an unavailable command as a security layer. The service must still check permissions where the action is performed. If a critical rule can change between the moment availability is evaluated and the moment the command runs, the service must re-check that condition.

## 12. Testing availability methods

You can test availability methods directly with JUnit to verify both the available and unavailable branches.

Example for a command class with `downloadAvailability()`:

~~~java
class RemoteCommandsTests {

    private final RemoteSession session = new RemoteSession();
    private final RemoteCommands commands = new RemoteCommands(session);

    @Test
    void downloadIsUnavailableBeforeConnection() {
        Availability availability = commands.downloadAvailability();

        assertThat(availability.isAvailable()).isFalse();
        assertThat(availability.getReason())
                .isEqualTo("you are not connected");
    }

    @Test
    void downloadBecomesAvailableAfterConnection() {
        session.markConnected();

        Availability availability = commands.downloadAvailability();

        assertThat(availability.isAvailable()).isTrue();
    }

    @Test
    void downloadBecomesUnavailableAfterDisconnect() {
        session.markConnected();
        session.markDisconnected();

        Availability availability = commands.downloadAvailability();

        assertThat(availability.isAvailable()).isFalse();
    }
}
~~~

These tests verify state logic and reason text. They do not yet prove that Spring Shell wired the availability method to the command.

### 12.1. Testing the wiring in Spring Shell

Supplement unit tests with integration tests using Spring Shell 3.x test support, such as `@ShellTest` and `ShellTestClient`, to verify:

1. The `@ShellComponent` bean is discovered.
2. `@ShellMethod` methods are registered as commands.
3. The `downloadAvailability()` convention is recognized, or the name declared in `@ShellMethodAvailability` is properly linked.
4. The command is rejected when availability returns unavailable.
5. The reason is displayed to the user.
6. The command executes once the state transitions to available.
7. Help reflects the command status as configured.

When placing the annotation on an availability method to control multiple commands, test both commands in the list and commands not in the list. When using the `*` wildcard, check other commands in the same class to avoid accidentally locking them.

### 12.2. Manual testing in the shell

You can run a simple scenario:

~~~text
shell:> status
Disconnected

shell:> download
Command 'download' exists but is not currently available because you are not connected.

shell:> connect
Connected

shell:> download
Download completed
~~~

Then inspect `help` before and after connecting to observe availability info in help output.

## 13. Common pitfalls

| Error | Cause | Resolution |
|---|---|---|
| Command always available | Method returns `Availability.available()` unconditionally | Read actual state |
| Command always unavailable | State is not updated after operation succeeds | Update state after connection or preparation completes |
| Availability method not found | Name does not follow convention or annotation name is wrong | Check Java method name and `value` |
| Availability method has parameters | Violates the zero-argument check method contract | Use a no-arg method returning `Availability` |
| Awkwardly phrased reason message | Reason starts with uppercase or ends with a period | Write reason in lowercase without a trailing period |
| Command uses aliases but group check misses one | Annotation list omits the alias to control | List exact command keys and aliases |
| Unrelated command also becomes unavailable | Using `*` wildcard on a shared method | Specify explicit commands or split classes |
| Help does not reflect true status | Availability link not recognized or state not updated | Check mapping and state source |
| Connection drops after availability returns available | State changed between check and execution | Service/client must still handle errors |
| Using availability as authorization | Assuming a locked command suffices to protect business logic | Enforce authorization in the service |

## 14. Distinguishing legacy `@ShellMethodAvailability` from the new annotation model

Spring Shell 3.1.x supports both the legacy annotation model and the new annotation model. The legacy model uses `@ShellComponent`, `@ShellMethod`, and `@ShellOption`; the new model uses `@Command`, `@Option`, and `@Argument`.

`@ShellMethodAvailability` belongs to the legacy model. In the new annotation model, availability is configured via an `AvailabilityProvider` bean and the `availabilityProvider` attribute of `@Command`.

Comparison illustrating the differences:

| Model | Command declaration | How availability is attached |
|---|---|---|
| Legacy annotation 3.x | `@ShellComponent` + `@ShellMethod` | `@ShellMethodAvailability` or `methodNameAvailability()` convention |
| New annotation | `@Command` | `availabilityProvider` attribute pointing to an `AvailabilityProvider` bean |
| Programmatic | `CommandRegistration` | Configure availability provider on registration |

Do not mix `@ShellMethodAvailability` into `@Command` examples. When migrating a project from legacy to the new model, move state check logic into an `AvailabilityProvider` and verify command registration again.

## 15. Implementation checklist

- [ ] Command class is annotated with `@ShellComponent`.
- [ ] Controlled methods are annotated with `@ShellMethod`.
- [ ] Availability method takes no parameters and returns `Availability`.
- [ ] If using the naming convention, method name is `<commandMethodName>Availability`.
- [ ] If using the annotation on a command, `value` matches the availability method name.
- [ ] If using the annotation on an availability method, `value` lists exact command names or aliases.
- [ ] Understood that the default `*` wildcard applies to all commands in the same class.
- [ ] Reason is concise, lowercase, and has no trailing period.
- [ ] State is updated after the actual operation succeeds.
- [ ] Availability method is fast, side-effect-free, and performs no heavy I/O.
- [ ] Service still checks permissions and handles state changes during execution.
- [ ] Tested both available and unavailable states.
- [ ] Tested annotation wiring and behavior in help.
- [ ] Do not use `@ShellMethodAvailability` in place of the `AvailabilityProvider` API from the new annotation model.

## 16. Conclusion

In the legacy annotation model of Spring Shell 3.x, `@ShellMethodAvailability` connects a command to a zero-argument method returning `Availability`. You can use the `<commandMethod>Availability()` naming convention, specify the check method name right on the command, or bind a shared method to a list of controlled commands.

Choose the linking approach that matches the number of commands and shared state. Manage state from a clear source, update it only after operations succeed, write understandable reasons, and keep availability methods lightweight. Availability helps the shell guide users before invoking a command; validation, authorization, and error handling must still be guaranteed in their respective layers.

## References

- [Spring Shell 3.1.1 Reference: Dynamic Command Availability](https://docs.spring.io/spring-shell/docs/3.1.1/docs/#dynamic-command-availability)
- [Spring Shell 3.1.6 Reference: Dynamic Command Availability](https://docs.spring.io/spring-shell/docs/3.1.6/docs/index.html)
- [Spring Shell 3.1 API: `@ShellMethodAvailability`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/standard/ShellMethodAvailability.html)
- [Spring Shell 3.1 API: `Availability`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/Availability.html)
- [Spring Shell 3.1 API: `@ShellMethod`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/standard/ShellMethod.html)
- [Spring Shell 3.1.1 Reference: Testing](https://docs.spring.io/spring-shell/docs/3.1.1/docs/#testing)
- [Spring Shell Reference: Command Availability in the new annotation model](https://docs.spring.io/spring-shell/reference/commands/availability.html)
