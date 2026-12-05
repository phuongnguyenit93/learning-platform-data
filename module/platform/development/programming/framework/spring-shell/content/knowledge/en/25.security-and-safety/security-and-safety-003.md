# Limitations of Command Availability and Hidden Commands

Spring Shell provides two mechanisms commonly used to control how users see and invoke commands: **availability** and **hidden commands**. Availability indicates whether a registered command can execute in the current state. Hidden commands restrict a command from appearing on discovery surfaces such as help and completion.

These two mechanisms improve the CLI experience and help organize commands by state or intended usage. However, they are not security boundaries. A hidden command can still be invoked if the user knows its name and options; an available command can still be invoked while permissions or business state have just changed. Access rights must be verified at the service or domain layer at the moment the action executes.

## Learning objectives

After this lesson, you will be able to:

- Distinguish unavailable commands, hidden commands, and unregistered commands.
- Explain the scope of Availability's impact on command execution.
- Declare hidden commands using the annotation model and programmatic model appropriate for your version.
- Know where hidden commands do not appear: help, completion, and supported discovery surfaces.
- Explain why hiding a command does not protect it from someone who knows its name.
- Recognize the timing gap between an availability check and execution.
- Place authorization and business checks in the proper layer.
- Write safe availability messages that do not leak sensitive information.
- Test discoverability, executability, and access permissions separately.

## 1. Three states to distinguish

A command can be in one of three states:

| State | Meaning | Typical outcome |
|---|---|---|
| Unregistered | The runtime has no corresponding command | Command not found |
| Registered but unavailable | The command exists, but current state conditions are not met | When invoked, the shell rejects it and states a reason |
| Registered and hidden | The command exists but is excluded from discovery surfaces | Does not appear in help/completion per hidden behavior; can still be invoked if its name is known |

Availability answers the question “can this command run right now?”. The hidden attribute answers the question “should this command be advertised in listings and suggestions?”. Whether a command is unregistered is a different matter: the runtime has no registration to resolve.

For example, an operations tool has:

- server connect: establishes a connection.
- server download: works only once connected.
- internal cache-reset: an internal support command that should not appear in public help.

When disconnected, server download can still appear in help along with the reason it is unavailable. internal cache-reset can be hidden from help and completion. Both commands remain registered in the application.

## 2. Limitations of command availability

Spring Shell provides Availability.available() and Availability.unavailable(reason). An availability provider evaluates command state at the time it is called:

~~~java
Availability availability = connected
        ? Availability.available()
        : Availability.unavailable("you are not connected; run connect first");
~~~

If a command is unavailable, Spring Shell prevents it from continuing execution and reports the reason. Availability information is also used in built-in help, letting users see that the command exists and which prerequisites are required before running it. [Command Availability — Spring Shell 3.4](https://docs.spring.io/spring-shell/reference/3.4-SNAPSHOT/commands/availability.html).

Availability is useful for conditions that depend on general application state:

- No active server connection session exists.
- No workspace or deployment environment has been selected.
- An exclusive task is currently running.
- Required configuration data has not been loaded yet.
- A dependent service is temporarily unavailable.

However, availability is only a decision at check time. It does not guarantee that the state remains unchanged when the command begins executing.

## 3. Availability is not authorization

Do not use availability as an authorization mechanism. A provider may return unavailable when a user has not signed in, but that does not replace permission checks inside the service. A command can be invoked from multiple sources, or state can change between check time and execution time.

For example, an availability provider checks whether the user is signed in:

~~~java
@Bean
AvailabilityProvider deleteAvailability(SessionState session) {
    return () -> session.isAuthenticated()
            ? Availability.available()
            : Availability.unavailable("you must sign in first");
}
~~~

This provides helpful feedback for the CLI. Yet the customer deletion service must still verify that the user has permission to delete that specific customer:

~~~java
@Service
public class CustomerService {

    private final AuthorizationService authorization;
    private final CustomerRepository customers;

    public CustomerService(
            AuthorizationService authorization,
            CustomerRepository customers) {
        this.authorization = authorization;
        this.customers = customers;
    }

    public void delete(CustomerId customerId, UserIdentity actor) {
        if (!authorization.canDeleteCustomer(actor, customerId)) {
            throw new AccessDeniedException("Not permitted to delete this customer");
        }

        customers.deleteById(customerId);
    }
}
~~~

AuthorizationService represents the application's authorization mechanism. In a real system, the check must rely on the authenticated identity, roles, resource scope, and active policies.

Even when availability already checked permissions, the service must verify them again at execution time. This principle protects all callers: CLI, REST APIs, schedulers, or internal components must all go through the same business rules.

## 4. The time gap between checking and executing

An important limitation is that state can change after the provider returns available. This scenario is commonly known as *time-of-check to time-of-use* (TOCTOU).

~~~mermaid
sequenceDiagram
    participant CLI as Spring Shell
    participant Provider as Availability provider
    participant Service as Business service
    participant State as System state
    CLI->>Provider: Check command
    Provider->>State: Read state
    State-->>Provider: Available
    Provider-->>CLI: Availability.available()
    Note over State: State or permissions change
    CLI->>Service: Execute command
    Service->>State: Re-check permissions and preconditions
    State-->>Service: No longer valid
    Service-->>CLI: Reject operation
~~~

For example, deploy is evaluated as available while the environment is unlocked. Immediately afterward, an administrator locks the environment. If the command only trusts the stale availability result, it could deploy into a locked environment.

To handle this properly:

1. Use availability to give the user early feedback.
2. Re-check permissions and state in the service immediately before the action.
3. Use transactions, locks, or appropriate synchronization if multiple processes can contend for the same resource.
4. Handle state changes as a business error with a safe message.

For sensitive operations such as deleting data, changing permissions, deploying, or processing payments, service-layer checks are mandatory. Availability cannot guarantee atomicity for an action.

## 5. Availability should not execute business logic

An availability provider may be called repeatedly while the shell inspects command status or builds help output. Therefore, the provider must be fast, idempotent, and free of side effects.

Do:

- Read state from a session manager or state service.
- Use tracked/cached data if remote checks are expensive.
- Return a short reason, just enough for the user to know the next step.
- Set a timeout if an external system must be queried.
- Handle errors gracefully when state cannot be determined.

Do not:

- Connect to a server inside an availability provider.
- Start or cancel a job.
- Modify configuration or write to the database.
- Perform operations that could repeat every time the shell checks availability.
- Let unbounded network queries slow down help or the CLI experience.

Example of a read-only state provider:

~~~java
@Bean
AvailabilityProvider exportAvailability(ExportState state) {
    return () -> state.isRunning()
            ? Availability.unavailable("another export is already running")
            : Availability.available();
}
~~~

The service performing the export must still lock or verify state inside a safe execution boundary. Two processes could both observe isRunning() == false before one starts; a provider alone cannot solve that race condition.

## 6. Unavailable reasons can leak information

The reason is displayed to the user when a command is unavailable and may also appear in help. Therefore, never put sensitive data or internal operational details into this string.

Do not return:

~~~text
tenant acme is blocked by fraud rule FR-9281 for account 004812
~~~

Safer message:

~~~text
this operation is currently unavailable; contact an administrator
~~~

If the user can resolve it themselves, state the appropriate action:

~~~text
you must select an environment first
~~~

If detailed diagnostics are needed, record them in controlled logs protected by log access policies. Never expose tokens, passwords, session identifiers, connection strings, or security rule details to every CLI user.

With Spring Shell 3.x default messages, the reason is appended after the word “because”. Write the reason as a phrase starting with a lowercase letter and without a trailing period so the sentence reads naturally. [Availability documentation](https://docs.spring.io/spring-shell/reference/3.4-SNAPSHOT/commands/availability.html).

## 7. What does a hidden command do?

A hidden command is a registered command that is not advertised on discovery surfaces. Spring Shell 3.x documentation states that a hidden command is excluded from:

- Listings in help.
- Detailed command help pages; looking up a hidden command is treated like an unknown command.
- Interactive completion.
- Bash completion.

However, users can still execute the command if they know the command name and required options. This is the most important limitation: **hiding a command does not mean disabling the command**. [Hidden Command — Spring Shell 3.2](https://docs.spring.io/spring-shell/reference/3.2-SNAPSHOT/commands/hidden.html).

Hidden is appropriate when:

- A command is for internal diagnostics and should not appear in regular help.
- A command supports migration or maintenance and is only used in separately documented runbooks.
- A command is not ready to be advertised yet but still needs to remain in an experimental build.
- An auxiliary command is invoked by scripts or another process that already knows its name.

Hidden is not appropriate for protecting administrative operations, private data, or features meant only for a subset of users. If a user can submit the command name directly, the command can still be invoked.

## 8. Declaring hidden commands in Spring Shell 3.x

### 8.1. New annotation model

In the new annotation model of Spring Shell 3.4, @Command has a hidden attribute. This attribute can be placed at the class level or method level; class-level configuration is inherited by command methods inside the class and can be overridden at the method level.

Example:

~~~java
import org.springframework.shell.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
@Command(hidden = true)
public class InternalCommands {

    @Command(command = "cache inspect")
    public String inspectCache() {
        return "Cache diagnostics";
    }

    @Command(command = "cache reset", hidden = false)
    public String resetCache() {
        return "Cache reset requested";
    }
}
~~~

In this example, commands in this class are marked hidden by default. cache reset sets hidden = false to become visible again via method-level metadata. Verify the actual behavior using help and completion in the version you are running.

### 8.2. Programmatic model

With CommandRegistration, use .hidden() or .hidden(boolean):

~~~java
@Bean
CommandRegistration internalStatus(
        CommandRegistration.BuilderSupplier builders) {
    return builders.get()
            .command("internal status")
            .hidden()
            .withTarget()
                .function(context -> "Internal status: ready")
                .and()
            .build();
}
~~~

A boolean flag can be passed:

~~~java
.hidden(true)
~~~

or:

~~~java
.hidden(false)
~~~

Spring Shell 3.4's CommandRegistration.Builder API provides both hidden() and hidden(boolean). [CommandRegistration.Builder API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandRegistration.Builder.html).

### 8.3. Legacy annotation model

Do not assume that every version and every annotation model supports declaring hidden in the same way. The hidden command documentation for Spring Shell 3.0–3.2 notes that this feature was not supported in annotation-based configuration under the model described there. When using legacy @ShellMethod/@ShellOption, verify the API for your exact minor version; if the corresponding attribute does not exist, use programmatic registration or organize commands appropriately.

## 9. Hidden commands in Spring Shell 4.x

Spring Shell 4.x continues to support hidden metadata. The org.springframework.shell.core.command.annotation.Command annotation has a hidden attribute, and the Command interface provides isHidden(). The programmatic builder also supports .hidden(boolean).

Example 4.x annotation model:

~~~java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class InternalCommandsV4 {

    @Command(name = "internal diagnostics", hidden = true)
    public String diagnostics() {
        return "Diagnostics complete";
    }
}
~~~

Example 4.x programmatic model:

~~~java
@Bean
Command internalDiagnostics() {
    return Command.builder()
            .name("internal diagnostics")
            .description("Internal diagnostics")
            .hidden(true)
            .execute(context -> {
                context.outputWriter().println("Diagnostics complete");
                return ExitStatus.OK;
            })
            .build();
}
~~~

The 4.x API confirms hidden metadata through @Command(hidden = true) and Command.isHidden(). Because filtering details in help, completion, or adapters may vary across minor versions, test each surface on your actual runtime version instead of relying solely on behavior documented for 3.x. [Spring Shell 4.0.3 @Command API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html), [Spring Shell 4.0.3 Command API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/Command.html).

## 10. Availability and hidden can be combined but do not replace each other

These two attributes represent two different dimensions:

| Configuration | Discoverability | Executability |
|---|---|---|
| Visible + available | Can appear in help/completion | Can run if other checks allow |
| Visible + unavailable | Can appear with the reason it is unavailable | Rejected by availability |
| Hidden + available | Excluded from supported discovery surfaces | Can run if its name is known and other checks pass |
| Hidden + unavailable | Hidden from discovery; availability remains an execution condition | Rejected when state conditions are not met |

For example, an internal rebuild-index command may be hidden because it is meant only for internal runbooks. It can also be unavailable when the system is already running another indexing batch. Hiding a command does not turn unavailable state into an authorization mechanism; conversely, availability does not remove a command from discovery listings.

If you combine both attributes, test both that the command is filtered out of help/completion and that direct invocation is rejected by availability. Never infer execution protection solely from a command's absence in help.

## 11. When to hide, when to return unavailable, and when not to register?

Choose the mechanism based on the actual requirement:

| Requirement | Appropriate mechanism | Reason |
|---|---|---|
| Users need to know the command exists but must connect first | Availability | Help can explain the missing prerequisite |
| Command is for internal procedures and should not be advertised | Hidden | Excludes it from discovery surfaces |
| Feature does not exist in this deployment | Do not register the command | The runtime does not provide the functionality |
| Only administrators may perform the operation | Authorization in the service | Verifies identity and permissions at execution time |
| Feature is toggled by deployment configuration | Conditional registration or feature configuration | Does not register the feature when the deployment does not support it |
| Command depends on mutable data/state | Availability combined with service checks | Provides early feedback and re-verifies at execution time |

Do not use hidden as a substitute for a feature flag if the goal is to completely remove functionality from a deployment. Do not use unavailable as a substitute for authorization. Do not rely on skipping command registration as per-user authorization if the underlying operation can still be invoked through a service or another API.

## 12. Risks of treating hidden as a security measure

Hiding a command only reduces the chance that users accidentally discover a feature. It does not protect against the following situations:

- A user learns the command name from internal docs, logs, scripts, or source code.
- A user probes common command names such as admin, debug, internal, or reset.
- A command alias is exposed in another document or wrapper script.
- The command is invoked directly via process arguments rather than typed into an interactive prompt.
- Another version or adapter does not filter hidden commands the same way.

Do not embed secrets in command names assuming an unguessable name will protect the operation. Likewise, do not use hidden to conceal a command capable of reading or deleting data without authorization.

If a command is genuinely dangerous:

1. Authenticate the caller's identity.
2. Check permissions by action and resource.
3. Re-check business state at execution time.
4. Record appropriate audit events.
5. Limit impact and require additional confirmation if the workflow calls for it.

Hidden can be added on top to keep help tidy, but it never replaces these safeguards.

## 13. Testing availability

You should test the provider independently as well as through the command runtime.

**Provider unit tests** should verify:

- When conditions are met, the provider returns Availability.available().
- When conditions are not met, the provider returns Availability.unavailable(reason) with a safe reason.
- After state changes, the next provider call reflects the new state.
- The provider does not mutate state or trigger side effects.

**Integration tests** should verify:

- An available command can proceed with execution.
- An unavailable command is rejected before the target/service runs.
- The error message includes the appropriate reason.
- Help reflects the unavailable state according to the template.
- When state changes, the command becomes available.
- The service still rejects an unauthorized caller even if the provider previously returned available.

Example test matrix:

| State | Command | Expected outcome |
|---|---|---|
| Disconnected | download | Rejected with disconnected reason |
| Connected | download | Proceeds into the command |
| Disconnected after availability check | download | Service re-checks and rejects safely |
| Unauthorized user | customer delete | Service rejects even though command is available |
| Provider cannot read state | State-dependent command | Applies defined fail-closed or fallback policy |

For sensitive actions, also test two concurrent invocations to verify that transactions or business locks prevent duplicate operations and race conditions.

## 14. Testing hidden commands

Do not only verify that the command disappears from help. Test direct invocation as well to confirm you understand the exact limits of hidden metadata.

| Check | Expected outcome under 3.x hidden behavior |
|---|---|
| help | Does not list the hidden command |
| help <hidden-command> | Treated as an unknown command |
| Pressing Tab at command prefix | Does not suggest the hidden command |
| Bash completion | Does not suggest the hidden command |
| Typing the exact command name with valid options | The command can still execute |
| Invoking the hidden command without required input | Parser/validation still enforces the input contract |
| Invoking a command that is both hidden and unavailable | Direct invocation checks availability; do not rely on the command being hidden |

With Spring Shell 4.x, the API still provides hidden/isHidden metadata, but you must run the checks above against your application's exact version, runner, and completion adapters.

If a hidden command is used in a runbook, test the exact command in the runbook and the permissions of the operator account. Never treat a command's absence from help as proof that users cannot invoke it.

## 15. Common mistakes

### Using Availability for authorization

The provider may return available before permissions change or when another caller invokes the service directly. Place authorization in the service/domain layer and re-check at execution time.

### Hiding a command and assuming nobody can call it

Hidden only affects discovery. Anyone who knows the command name and options can still invoke it. Protect operations with authentication, authorization, and business checks.

### Assuming an unavailable command disappears from help

Unavailable and hidden are separate attributes. Spring Shell 3.4 includes unavailable information in help so users see the command along with why it cannot run yet.

### Including internal details in the unavailable reason

The reason can be displayed to users. Provide only the necessary cause; log detailed diagnostics under separate log policies.

### Querying slow systems in a provider on every evaluation

Availability can be evaluated many times. Use tracked state or an appropriate cache, enforce timeouts, and keep providers lightweight.

### Testing only help without testing direct invocation

A hidden command may not appear in help yet still execute. Test direct invocation paths and verify authorization.

### Assuming all annotation models support hidden identically

Support for declaring hidden differs between the legacy annotation model and the new annotation model, as well as across minor versions. Check the actual API or use programmatic registration when appropriate.

### Using availability state as a concurrency lock

Two processes can both receive available before one mutates state. Use transactions, locks, or synchronization in the business layer to protect operations.

## 16. Security and safety checklist

- [ ] Decided whether each command should be visible, hidden, unavailable, or unregistered.
- [ ] Do not use hidden as a mechanism to protect data or administrative operations.
- [ ] Do not use availability as a substitute for authorization.
- [ ] Service/domain layer verifies identity and permissions at execution time.
- [ ] State-dependent preconditions are re-checked inside the service.
- [ ] Concurrent operations use transactions, locks, or proper synchronization.
- [ ] Availability providers are fast, repeatable, and side-effect-free.
- [ ] Reasons never expose tokens, passwords, sessions, or sensitive data.
- [ ] Help and completion are tested to confirm hidden behavior.
- [ ] Direct invocation of hidden commands by exact name has been tested.
- [ ] Combined hidden and unavailable behavior has been tested if both are used.
- [ ] Hidden API support has been verified for the exact major/minor version.
- [ ] Appropriate audit logging exists for administrative or sensitive actions.

## 17. Self-check

**Question 1.** How does an unavailable command differ from a hidden command?

**Suggested answer:** Unavailable means the command is registered, but current conditions do not allow execution; hidden means the command is not advertised on discovery surfaces such as help or completion.

**Question 2.** Can a user invoke a hidden command if they know its name?

**Suggested answer:** Yes. Hidden does not disable the command; users who know the name and options can still invoke it if other execution checks permit.

**Question 3.** Why does availability not replace authorization?

**Suggested answer:** State can change after the check, and the service may be called from multiple entry points. Permissions must be verified in the service/domain layer when the action executes.

**Question 4.** Which surfaces exclude hidden commands in Spring Shell 3.x?

**Suggested answer:** According to 3.x documentation, hidden commands are excluded from the help listing, detailed help pages, interactive completion, and Bash completion.

**Question 5.** If a provider returns available but permissions are revoked immediately afterward, what must the service do?

**Suggested answer:** The service must re-check authorization at execution time and reject the action if the caller no longer has permission.

**Question 6.** Should an availability provider call a remote API without a timeout?

**Suggested answer:** No. The provider can be invoked repeatedly and slow down the shell. Prefer tracked/cached state, enforce timeouts, and avoid side effects.

## Conclusion

Availability and hidden solve two different needs. Availability communicates whether a registered command can run in the current state and provides a reason when blocked. Hidden reduces command discoverability by removing it from help and completion according to version behavior. Hidden commands can still be invoked if a user knows the command name and options.

Do not use these two mechanisms to replace authentication or authorization. State can change after availability is checked; commands can be invoked from different paths; users can learn hidden command names. Verify permissions and business rules in the service at execution time, protect concurrent actions with proper locking, and keep availability reasons safe. Done properly, Spring Shell metadata improves the CLI experience without creating a false sense of security.

## References

- [Spring Shell 3.4 — Command Availability](https://docs.spring.io/spring-shell/reference/3.4-SNAPSHOT/commands/availability.html)
- [Spring Shell 3.2 — Hidden Command](https://docs.spring.io/spring-shell/reference/3.2-SNAPSHOT/commands/hidden.html)
- [Spring Shell 3.4 — Command API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/annotation/Command.html)
- [Spring Shell 3.4 — CommandRegistration.Builder API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandRegistration.Builder.html)
- [Spring Shell 4.0.3 — Command annotation API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html)
- [Spring Shell 4.0.3 — Command API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/Command.html)
