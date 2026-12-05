# Process Execution Privileges Are Different from Business Authorization

A Spring Shell application runs inside an operating system Java process. Users can invoke multiple commands within that same process: reading files, exporting reports, creating orders, issuing refunds, or launching an external program. These commands all execute under the operating system identity and privileges of the Java process, unless the application actively uses a special mechanism to perform an operation under a different identity.

Process privileges answer the question: **Which operating system resources is the JVM allowed to access?** For example, whether the process can read a file, write to a directory, open a socket, or launch an executable. Business authorization answers a different question: **Which actions is the current application user allowed to perform on which data?** For example, whether that user is allowed to refund this order, view data for this tenant, or export a payroll report.

Both layers of permissions must be checked independently. A process may be permitted by the operating system to connect to the database, while the current user still lacks permission to issue a refund. Conversely, a user may have business authorization to view a report, while the JVM still cannot write the file to the destination directory because the OS account lacks write permission.

This lesson helps you:

- Distinguish process identity and privileges from application user identity and permissions.
- Understand why commands in the same JVM typically share OS privileges.
- Use Spring Security Method Security to check permissions in business services.
- Distinguish command availability from authorization.
- Enforce permissions per resource and per record, not just by general roles.
- Launch child processes with `ProcessBuilder` using an allowlist of permitted executables.
- Reduce privileges, restrict the environment, and record audit logs.
- Test both operating system permissions and business authorization.

> Examples in this lesson use Spring Shell 3.3.x, Spring Security 6.x, and Java 21 as references. A local CLI application does not automatically have a business login mechanism simply because it runs under a Windows or Unix account.

## 1. Two permission layers solve two different questions

Consider the command `report export --month 2026-10`. To export a report, the application needs to read data from the database and write a file to the destination directory. The operating system checks access to the database socket, configuration files, directories, and output file based on the process identity. The application must also check whether the current user is allowed to view reports for that department or tenant.

| Permission layer | Identity evaluated | Resource or action | Example |
|---|---|---|---|
| Operating system privileges | Account running the JVM | Files, directories, sockets, devices, executables, processes | The `spring-shell` account can write to `/var/app/exports` |
| Business permissions | Authenticated user in the application | Business commands, data, tenants, records, limits | The user holds the `REPORT_EXPORT` authority for the current tenant |
| Authentication | Calling person or service | Proven identity | Successful login with an application account |
| Authorization | Authenticated identity and relevant attributes | Specific action on a specific resource | The user is allowed to refund an order they manage |

Authentication answers “who are you?”. Authorization answers “what are you allowed to do?”. Operating system privileges are a separate control layer enforced by the operating system on the process.

~~~mermaid
flowchart TD
    A[User invokes a Spring Shell command] --> B{Authenticated in the application?}
    B -->|No| C[Deny / prompt for login]
    B -->|Yes| D[Command calls service bean]
    D --> E{Has business permission?}
    E -->|No| F[AccessDeniedException]
    E -->|Yes| G[Service executes business logic]
    G --> H{Does OS allow resource access?}
    H -->|No| I[IOException / Access denied]
    H -->|Yes| J[Complete and write audit log]
~~~

In practice, an operation may encounter OS permission checks before or after certain business steps. The key is never to treat one control layer as proof of the other.

## 2. Commands in the same JVM share the process identity

Spring Shell 3.x registers commands from Spring beans, such as classes annotated with `@ShellComponent` and methods annotated with `@ShellMethod`. When a user invokes a command, Spring Shell calls the method inside the same JVM process. Naming a command `admin`, `backup`, or `orders refund` does not change the operating system account running the JVM.

Example:

~~~java
@ShellComponent
public class FileCommands {

    @ShellMethod(key = "file read", value = "Read a file.")
    public String read(@ShellOption("--path") String path) throws IOException {
        return Files.readString(Path.of(path));
    }

    @ShellMethod(key = "file write", value = "Write a file.")
    public String write(
            @ShellOption("--path") String path,
            @ShellOption("--content") String content) throws IOException {
        Files.writeString(Path.of(path), content);
        return "File written.";
    }
}
~~~

Both commands above execute under the operating system identity of the Spring Shell process. If the JVM runs under an account with write access to system directories, both methods can exercise that access whenever the code allows it. The operating system does not inherently know that `file write` is an operation requiring business administrative privileges.

This snippet only illustrates shared process identity; you should not expose an arbitrary user-supplied file write command in production. A real command must restrict allowed directories, validate paths after normalization, and handle symbolic links according to application policy. Simple string checks with `Path.normalize()` alone do not eliminate all risks from symlinks or path changes between check time and file open time.

If you run the entire application as Administrator or `root` to resolve a file write error, all code in the JVM may gain broader privileges than necessary. A bug in a parser, command, library, or plugin can then cause far greater damage.

### Where are operating system privileges enforced?

Depending on the operating system and deployment setup, a process is typically governed by:

- UID/GID and permission bits on Unix-like systems, and ACLs on Windows.
- Read, write, and execute permissions on files and directory access permissions.
- Permissions to connect to sockets, ports, pipes, or devices.
- Process tokens, groups, capabilities, and sandbox policies.
- Application control, container, or deployment environment policies.

These privileges belong to the process and operating system resources. They do not inherently represent a role like `ORDER_REFUND` or a data scope like `tenant-42`.

## 3. Why should Administrator/root privileges not replace authorization?

Suppose a command needs to write an export file to `/srv/reports`. The account running the JVM currently lacks write permission. Running the entire application as `root` might make the error disappear, but it also grants the whole application read/write access to many other system resources.

Identify the specific resources that need access and grant narrow permissions:

- Create a dedicated export directory and grant write permission only to the service account running the CLI.
- Grant read-only permission to the required configuration directory.
- Use a database account with least-privilege permissions on only the schemas/tables the application needs.
- Use containers, sandboxes, or OS policies to restrict filesystem and network access.
- Isolate operations requiring elevated privileges into a specialized service/helper with a small interface and dedicated checks.

If an operation genuinely needs elevated privileges, define the exact operation, who is allowed to request it, and which resources can be affected. Never expose a general-purpose administrative shell that lets users pass arbitrary command strings.

## 4. Spring Shell availability is not authorization

Spring Shell provides a command availability mechanism to indicate whether a command is currently usable given the application's state. For example, a `download` command may only become available after the user has connected to a server; the shell can report that the command exists but is currently unavailable and explain why. With legacy annotations, `@ShellMethodAvailability` links a command to a method returning `Availability`.

Availability helps the UI explain why a command cannot be used yet. It can reflect connection state, loaded configuration, or preconditions before an operation. However, you should not rely on availability as a security boundary:

- It primarily communicates availability state and reasons to the shell user.
- It does not replace permission checks on services that other callers might invoke.
- Availability state can change between display time and execution time.
- Hiding a command does not prevent other code from calling the business service directly.

For example, you may mark `orders refund` as unavailable when the user lacks the refund authority for a better user experience. Yet the service must still verify the authority and order-level permissions every time the method is called.

## 5. Configuring business authorization at the service layer

Spring Security supports Method Security to protect method calls on Spring-managed beans. In Spring Security 6, enable this mechanism with `@EnableMethodSecurity` on a configuration class:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfiguration {
}
~~~

Once enabled, you can use `@PreAuthorize` to check permissions before the method runs:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orderRepository;
    private final OrderAuthorization orderAuthorization;

    public OrderService(
            OrderRepository orderRepository,
            OrderAuthorization orderAuthorization) {
        this.orderRepository = orderRepository;
        this.orderAuthorization = orderAuthorization;
    }

    @PreAuthorize("hasAuthority('ORDER_REFUND')")
    @Transactional
    public void refund(long orderId) {
        Order order = orderRepository.findById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));

        orderAuthorization.assertCanRefund(order);
        order.refund();
        orderRepository.save(order);
    }
}
~~~

`@PreAuthorize` checks the authority before invoking the method. Inside the method, `orderAuthorization.assertCanRefund(order)` checks additional resource-level conditions, such as whether the order belongs to the user's tenant, has been paid, or has already been refunded. Checking a general role does not replace per-record permission checks.

The command calls the service through an injected bean:

~~~java
@ShellComponent
public class OrderCommands {

    private final OrderService orderService;

    public OrderCommands(OrderService orderService) {
        this.orderService = orderService;
    }

    @ShellMethod(key = "orders refund", value = "Refund an order.")
    public String refund(@ShellOption("--id") long orderId) {
        orderService.refund(orderId);
        return "Refund request submitted for order " + orderId + ".";
    }
}
~~~

Spring injects the `OrderService` bean from the application context. When Method Security creates a proxy for the bean, calls from the command pass through the interceptor and permissions are checked before the refund logic runs.

### Configuring Spring Security does not automatically create a CLI user identity

Adding the Spring Security dependency or enabling `@EnableMethodSecurity` does not automatically identify the person sitting at the terminal. The Spring Boot Security starter also does not automatically enable method-level authorization. The application needs an appropriate authentication mechanism, such as logging in with an application account, a token issued by an identity provider, or a managed credential provider.

In a local CLI, the OS account running the JVM does not automatically become an `Authentication` with business authorities in Spring Security. If the application does not establish authentication, method security may deny calls that require permissions. Never derive roles from an option like `--role ADMIN`, a user-controlled environment variable, or a self-declared username string and treat it as an authenticated identity.

Once authenticated, Spring Security stores the caller's details in `SecurityContext`. You can read the current principal for audit logging or business rules:

~~~java
Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();

String username = authentication.getName();
~~~

For a CLI that supports multiple logins and logouts within the same process, you must set and clear `SecurityContext` according to the session lifecycle. If a task runs on another thread, do not assume the context automatically propagates to that thread; use controlled context propagation or re-authenticate by design.

## 6. Protecting individual resources and records

An authority like `ORDER_REFUND` only states what kind of permission a user holds. It does not state which specific orders that user is allowed to refund. Rules to verify may include:

- The order belongs to a tenant or organization the user is permitted to access.
- The user has an appropriate relationship with the customer or order.
- The current state allows performing the action.
- The transaction amount falls within the granted limit.
- The operation requires additional approval or second-person confirmation.

For example, a user holds `ORDER_REFUND` but is only allowed to refund orders within their own tenant. The service should load the order and verify the data scope on the server/service side, rather than trusting a `tenantId` passed by the user.

~~~java
public void assertCanRefund(Order order) {
    String currentTenant = currentUser.tenantId();

    if (!order.getTenantId().equals(currentTenant)) {
        throw new AccessDeniedException(
                "You do not have permission to act on this order.");
    }

    if (!order.isRefundable()) {
        throw new OrderStateException(
                "The order is not currently in a refundable state.");
    }
}
~~~

Distinguish authorization errors from business state errors. A user might have permission to issue refunds, yet the order has already been refunded; that is an invalid state for the current action, not necessarily a missing authority.

## 7. Launching child processes with ProcessBuilder

A command may need to invoke an operating system program, such as a backup tool, file archiver, or administrative utility. `ProcessBuilder` accepts the executable and each argument as separate elements, then calls `start()` to ask the operating system to create a child process.

~~~java
import java.io.IOException;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

public int runBackup(
        String databaseName,
        Path workingDirectory,
        Path outputFile,
        Path errorFile) throws IOException, InterruptedException {

    validateDatabaseName(databaseName);

    ProcessBuilder builder = new ProcessBuilder(
            "/usr/bin/pg_dump",
            "--format=custom",
            "--dbname", databaseName);

    builder.directory(workingDirectory.toFile());
    builder.redirectOutput(outputFile.toFile());
    builder.redirectError(errorFile.toFile());

    Process process = builder.start();
    boolean finished = process.waitFor(2, TimeUnit.MINUTES);

    if (!finished) {
        process.destroy();
        if (!process.waitFor(5, TimeUnit.SECONDS)) {
            process.destroyForcibly();
            process.waitFor(5, TimeUnit.SECONDS);
        }
        throw new IllegalStateException("Backup process exceeded the allowed timeout.");
    }

    return process.exitValue();
}
~~~

This is an example for a POSIX environment with the executable `/usr/bin/pg_dump`; paths and options must fit the deployment environment. In a real application, the executable should come from trusted configuration or an allowlist, the working directory and output file must be controlled, and the error file must be protected because it may contain sensitive information.

### ProcessBuilder does not grant business permissions

`ProcessBuilder.start()` asks the operating system to create a process. If successful, the child process usually runs with the same security account/token and OS privileges as the parent JVM, unless the platform or a special launch mechanism alters that identity. `ProcessBuilder` has no knowledge of whether the application user is authorized to export reports.

Before calling `ProcessBuilder`, the service must still verify whether the user is allowed to request a backup. Then the operating system checks whether the account running the JVM has permission to execute the program binary, access the working directory, and create the output file.

### Do not concatenate input into a shell command string

Do not do this:

~~~java
String command = "pg_dump --dbname " + databaseName + " > " + outputPath;
new ProcessBuilder("sh", "-c", command).start();
~~~

If `databaseName` or `outputPath` is influenced by untrusted input, that data can alter the command's meaning when interpreted by a shell. Using `sh -c`, `cmd /c`, or `powershell -Command` with dynamically concatenated strings introduces an extra command-interpretation layer.

Pass the executable and each argument separately:

~~~java
new ProcessBuilder(
        "/usr/bin/pg_dump",
        "--dbname",
        validatedDatabaseName);
~~~

Separating arguments avoids concatenating data into shell syntax, but it is not enough on its own to prevent all forms of argument injection. A value could still be interpreted by the target program as a dangerous option. Therefore:

- Use a fixed executable or an allowlist; do not let users pick arbitrary programs.
- Validate each argument against the syntax and range accepted by the target program.
- For programs that support it, use `--` to end option parsing before user-supplied operands.
- Never pass input to command interpreters such as `sh -c`, `cmd.exe /c`, or `powershell -Command`.
- Prefer Java APIs or specialized libraries whenever they can replace invoking an external executable.

## 8. Child process environment and privileges

By default, `ProcessBuilder` initializes the child process environment with a copy of the current Java process's environment. The child process may inherit variables such as `PATH`, proxy settings, configuration, or secrets held by the JVM. The default working directory is also based on the JVM's working directory.

Therefore, when launching a process:

- Choose a fixed working directory with appropriate access permissions.
- Retain only the required environment variables; remove unrelated secrets whenever possible.
- Never pass passwords, tokens, or private keys in command arguments because they can be exposed via process inspection, logs, or history.
- Use a credential store, a permission-restricted configuration file, or a managed secret injection mechanism.
- Enforce execution timeouts and handle the child process's exit code.
- Redirect stdout/stderr to controlled locations; prevent logs from containing credentials.
- Clean up the child process if the command is cancelled or the application shuts down.

Clearing an environment variable does not automatically scrub every secret already passed via files, arguments, logs, or memory. You must identify exactly what data the child program genuinely needs.

## 9. Command authorization and audit logging

An administrative command should have an explicit policy: who can invoke it, which resources it affects, what confirmation is required, and where the outcome is recorded. Do not rely on placing a command in an `admin` group or hiding it from help as business protection.

A secure workflow for a `backup run` command might include:

1. Authenticate the application user.
2. Verify an authority such as `BACKUP_RUN`.
3. Verify the database/tenant scope the user is allowed to back up.
4. Verify that the configured executable and destination directory are allowlisted.
5. Require confirmation if the operation has broad impact or high resource cost.
6. Launch the child process under a least-privilege operating system account.
7. Check timeout, exit code, and output file result.
8. Write an audit log entry.

An audit log should record:

- The authenticated identity (subject/principal).
- The command or business action.
- The relevant resource ID, tenant, or scope.
- Timestamp and correlation/request ID.
- Outcome: success, denied, OS error, or process failure.
- Denial reason at a diagnostic level without exposing sensitive data.

Never log passwords, access tokens, private keys, or sensitive argument contents in audit logs. Logs must be protected against unauthorized modification or deletion and have an appropriate retention policy.

## 10. Common mistakes

| Symptom | Possible cause | Resolution |
|---|---|---|
| Command works as Administrator but fails under a normal account | JVM lacks required OS permissions | Grant narrow ACLs/permissions on the required directories or resources |
| Unauthorized user can still invoke the service | Command was only hidden or checked in the UI | Protect business methods with method security and resource checks |
| `@PreAuthorize` does not block the call | Method Security is not enabled, bean is not Spring-managed, or call bypasses proxy | Enable `@EnableMethodSecurity`, inject bean from context, and verify the call path |
| CLI runs without an application principal | No authentication provider or login flow configured | Set up authentication; do not infer roles from options or user-controlled env vars |
| User with a role can read another tenant's data | Only role checked, missing object-level/tenant authorization | Check per-resource permissions in the service |
| Command availability reports unavailable, yet service still executes | Availability only serves command UI state | Protect service methods independently of availability |
| ProcessBuilder throws Access denied | JVM account lacks execute/read/write permissions | Inspect executable, directory, file ACLs, and the account running the app |
| ProcessBuilder runs an unexpected command | Executable or arguments controlled by input | Allowlist executables, pass separate arguments, and validate for the target program |
| Child process reads unnecessary secrets | Default environment inherited from JVM | Review environment and strip unneeded variables |
| Command writes a file even though user is not allowed to export data | Relied solely on OS permissions | Add authorization in the service before exporting data |
| Audit log cannot identify who ran the action | Only logged command name or PID | Log principal, action, resource, outcome, and correlation ID |

## 11. Access control checklist

- Identify the operating system account used to run the JVM.
- Grant minimal filesystem, network, and executable permissions to that account.
- Never run the entire CLI as Administrator/root just to fix a permission error.
- Define the authentication mechanism for application users.
- Enable Method Security when using `@PreAuthorize` or equivalent annotations.
- Enforce business permissions in Spring-managed services.
- Verify tenant, ownership, state, and limits on every resource.
- Never treat command availability, help text, or group names as security mechanisms.
- Never trust roles or tenants passed directly by the user in options.
- Allowlist executables and validate every argument when using `ProcessBuilder`.
- Never concatenate input into `sh -c`, `cmd /c`, or PowerShell command strings.
- Review the child process environment, working directory, output/error streams, and timeout.
- Write audit logs sufficient for traceability without recording secrets.
- Test authorized cases, denied cases, and OS-blocked cases.

## 12. Hands-on exercise

Build the commands `orders refund --id <id>` and `backup run --database <name>`:

1. Run the application under a dedicated operating system account without machine-wide administrative privileges.
2. Create a dedicated export directory and grant write permission only to the service account.
3. Implement an authentication provider or login flow for CLI users.
4. Enable `@EnableMethodSecurity` and place `@PreAuthorize("hasAuthority('ORDER_REFUND')")` on the refund service.
5. Add tenant, order state, and limit checks before issuing a refund.
6. Call the service from the command via constructor injection; call the service directly in a test to confirm method security still blocks callers without sufficient permissions.
7. Configure command availability for `orders refund`, then confirm the service still rejects users lacking the authority.
8. Create a backup service that allows only a preconfigured executable and destination directory.
9. Use `ProcessBuilder` with separate executable and arguments; test database names containing spaces, special characters, and strings starting with a hyphen.
10. Review the child process environment, timeout, and exit code handling.
11. Test a user who holds the backup authority while the OS account lacks write permission: the operation must fail at the OS layer.
12. Test an OS account with write permission while the user lacks the business authority: the operation must be denied before creating any file.
13. Write audit logs for successes, denials, and process launch failures; verify that logs contain no credentials.

When finished, explain why having permission to run `pg_dump` does not prove a user is allowed to export data, and why `ORDER_REFUND` does not automatically grant the JVM process permission to write files.

## References

- [Spring Shell 3.3 – Legacy Annotation](https://docs.spring.io/spring-shell/reference/3.3/commands/registration/legacyannotation.html): registering commands with `@ShellComponent` and `@ShellMethod`.
- [Spring Shell 3.3 – ShellMethodAvailability API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/standard/ShellMethodAvailability.html): controlling command availability.
- [Spring Security 6.3 – Method Security](https://docs.spring.io/spring-security/reference/6.3/servlet/authorization/method-security.html): enabling `@EnableMethodSecurity`, using `@PreAuthorize`, and protecting service calls.
- [Spring Security – Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): `SecurityContext`, `Authentication`, and how Spring Security stores caller identity.
- [Java SE 21 – ProcessBuilder API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ProcessBuilder.html): executable, arguments, environment, working directory, and launching child processes.
- [OWASP – Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, authorization by user, resource, and action.
- [OWASP – OS Command Injection Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html): allowlisting executables, separating command/arguments, validating input, and restricting process privileges.
