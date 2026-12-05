# Availability Does Not Replace Business Authorization Checks

In a Spring Shell application, some commands only make sense when the application is in a specific state. For example, `download` can only run after connecting to a remote server; `deploy` can only run when an environment has been selected; or `report-export` can only run when report data is ready. Spring Shell provides **command availability** to indicate this status and explain why a command cannot currently run.

However, an available command does not mean the current user is permitted to perform the business operation. Availability describes operational preconditions or context; authorization determines which principal is allowed to perform which action on which resource. This article clarifies both concepts, shows how to declare `AvailabilityProvider` in Spring Shell 4.x, how to protect services with Spring Security, and how to test both layers.

## 1. Distinguishing availability from authorization

Consider a CLI for managing remote documents. The `download` command only makes sense once connected to the server. After connecting, a user with the `document:read` permission can download a document; another user might lack permission for that document.

Two separate questions must be answered:

- **Availability:** is the application currently in a state that allows executing the command right now? For example: is it connected to the server, has configuration been loaded, is the remote service ready?
- **Authorization:** does the authenticated user have permission to perform this action on the requested resource? For example: do they have the `document:download` authority, and does the document belong to the user's access scope?

| Concept | Question | Example | Appropriate component |
|---|---|---|---|
| Authentication | Who is calling? | Which account is the user signed in with? | Login mechanism and `SecurityContext` |
| Availability | Can the command run in the current state? | Not connected to server so file cannot be downloaded yet | Spring Shell `AvailabilityProvider` |
| Authorization | Does this principal have permission to do that? | User lacks permission to download document A | Spring Security or business policy in the service |
| Validation | Is the input valid? | Empty document ID or malformed format | Binding, Bean Validation, and business rules |
| Feature flag | Is the feature enabled for this release/user group? | Export feature is turned off during rollout | Feature-flag/configuration service |

A command can be available yet the user is still denied due to missing permissions. Conversely, a user may have permission to download a document yet the command is unavailable because no connection session is established. The two statuses do not substitute for one another.

## 2. How does Spring Shell represent availability?

Spring Shell 4 uses `Availability` to represent command status:

- `Availability.available()` indicates the command is currently available.
- `Availability.unavailable(reason)` indicates the command is currently unavailable and supplies a reason.

`AvailabilityProvider` is a functional interface extending `Supplier<Availability>`. Therefore, it can be implemented with a lambda or method reference. For commands declared with annotations, the `availabilityProvider` attribute of `@Command` takes the name of the bean providing the status.

Minimal example:

```java
import org.springframework.shell.core.command.availability.Availability;
import org.springframework.shell.core.command.availability.AvailabilityProvider;

AvailabilityProvider downloadAvailability = () ->
        connected
                ? Availability.available()
                : Availability.unavailable("you are not connected to the remote server");
```

If the command is unavailable, Spring Shell still knows the command exists and can explain why. Example message:

```text
shell:>download
Command 'download' exists but is not currently available because you are not connected to the remote server
```

The `reason` part is appended after the word “because”. Therefore, the Spring Shell documentation recommends writing the reason in lowercase without a trailing period, such as `you are not connected`.

## 3. Declaring availability for annotation-based commands

Suppose an application has a shared connection state:

```java
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.stereotype.Component;

@Component
public class RemoteConnectionState {

    private final AtomicBoolean connected = new AtomicBoolean(false);

    public boolean isConnected() {
        return connected.get();
    }

    public void markConnected() {
        connected.set(true);
    }

    public void markDisconnected() {
        connected.set(false);
    }
}
```

The `connect` command updates state; the `download` command references the provider by bean name:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class RemoteCommands {

    private final RemoteConnectionService connectionService;
    private final DocumentDownloadService downloadService;

    public RemoteCommands(
            RemoteConnectionService connectionService,
            DocumentDownloadService downloadService) {
        this.connectionService = connectionService;
        this.downloadService = downloadService;
    }

    @Command(name = "connect", description = "Connect to the remote server")
    public String connect() {
        connectionService.connect();
        return "Connected";
    }

    @Command(
            name = "download",
            description = "Download a document",
            availabilityProvider = "downloadAvailability")
    public String download(@Option(longName = "document-id") String documentId) {
        return downloadService.download(documentId);
    }
}
```

Registering the provider:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.availability.Availability;
import org.springframework.shell.core.command.availability.AvailabilityProvider;

@Configuration
public class CommandAvailabilityConfiguration {

    @Bean
    AvailabilityProvider downloadAvailability(RemoteConnectionState state) {
        return () -> state.isConnected()
                ? Availability.available()
                : Availability.unavailable("you are not connected to the remote server");
    }
}
```

The default bean name of the `downloadAvailability` method is `downloadAvailability`, matching the `availabilityProvider` attribute on `@Command`. When connecting succeeds, `RemoteConnectionState` becomes connected and the command can be used. On disconnect, the provider returns the unavailability reason.

In a real application, `RemoteConnectionService.connect()` and `disconnect()` must update the exact same state source that the provider reads. If there are multiple connection types or multiple accounts, store state per session/connection rather than using a single global Boolean for all users.

## 4. What should an availability provider check?

Providers are suited for checking operational preconditions or context needed for the command to make sense right now.

| Condition | Example unavailable reason |
|---|---|
| Not connected | `you are not connected to the remote server` |
| No environment selected | `you have not selected a deployment environment` |
| Configuration not loaded | `the application configuration has not been loaded` |
| Background task running | `another import operation is still running` |
| Dependent service under maintenance | `the reporting service is under maintenance` |
| Session expired | `your remote session has expired` |

Providers are frequently invoked to determine command status in the shell. Therefore, keep check logic fast, repeatable, and side-effect-free. Avoid loading full datasets, writing files, changing connection state, or running lengthy business logic inside a provider.

The unavailability reason should be short and point toward the user's next action. For instance, `you need to connect first` tells the user what to do; a message like `state=false` does not explain the problem.

## 5. Availability is not access control

Suppose the `download` command is only available after connecting. The provider can return `Availability.available()` for every user once the connection is ready. That only indicates the infrastructure allows attempting to download files; it does not confirm the user is authorized to download the requested document.

Avoid using the following as business protection mechanisms:

- Merely marking a command unavailable when a user lacks a role.
- Setting `hidden = true` on `@Command` and treating the command as protected.
- Hiding options or omitting commands from help to stop users from invoking them.
- Checking permissions in the availability provider while skipping checks in the service.
- Relying on a command not appearing in suggestion lists to assume users cannot invoke the business logic.

`@Command(hidden = true)` controls command visibility in help. It does not create an authorization policy. Availability lets Spring Shell notify and block command invocation when operational conditions are unmet in the shell; it does not guard other entry points to services or data.

A user might invoke the same service from another command, a scheduler, a REST endpoint, a test, or another bean. Therefore, permissions must be checked at the business execution boundary, through which every call path passes.

## 6. Protecting services with Spring Security Method Security

Spring Security supports method-level permission checks. With Spring Boot, add the appropriate Spring Security dependency, enable method security with `@EnableMethodSecurity`, and place `@PreAuthorize` on service methods.

Configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfiguration {
}
```

Service executing business logic:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class DocumentDownloadService {

    @PreAuthorize("hasAuthority('document:download')")
    public String download(String documentId) {
        // Load the document and perform the download.
        return "Downloaded document " + documentId;
    }
}
```

When method security is enabled, Spring Security checks the authority before executing the service method. If the principal lacks `document:download`, Spring Security rejects the invocation with `AccessDeniedException`.

Note: `spring-boot-starter-security` does not enable method-level authorization automatically. You must declare `@EnableMethodSecurity` or the corresponding XML configuration. `@PreAuthorize`, `@PostAuthorize`, `@PreFilter`, and `@PostFilter` are enabled by the default method security configuration.

If permissions depend on the resource, also check permissions on the specific target object. For example, a user may have permission to download documents in general yet only be allowed to download documents belonging to their group. You can use a policy bean inside `@PreAuthorize` expressions or call an `AuthorizationService` from the service before reading data.

## 7. Authentication in a CLI and SecurityContext

Authorization needs to know which principal is executing the command. In a CLI application, there is no default HTTP request to populate `SecurityContext` as in a web app. The application needs an appropriate authentication flow, such as logging into an identity service, using tokens, or authenticating via a credential provider.

After authentication succeeds, Spring Security needs an `Authentication` in `SecurityContextHolder` so `@PreAuthorize` can evaluate authorities:

```java
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Service;

@Service
public class CliLoginService {

    private final AuthenticationManager authenticationManager;

    public CliLoginService(AuthenticationManager authenticationManager) {
        this.authenticationManager = authenticationManager;
    }

    public void login(String username, char[] password) {
        Authentication authentication = authenticationManager.authenticate(
                UsernamePasswordAuthenticationToken.unauthenticated(
                        username, password));

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        SecurityContextHolder.setContext(context);
    }

    public void logout() {
        SecurityContextHolder.clearContext();
    }
}
```

This snippet illustrates setting `Authentication` after `AuthenticationManager` authenticates successfully; configuring `AuthenticationManager` and providers depends on your application's identity system. In multi-user interactive apps or concurrent command execution, manage context according to session and thread lifecycles, avoiding sharing a `SecurityContext` across users.

Do not use a `loggedIn = true` flag as proof that the user has permissions. That flag can let an availability provider know the session is signed in so it can expose the command; actual permissions still come from `Authentication` and policies enforced in the service.

## 8. Combining availability and authorization in the same flow

A well-structured execution flow for the document download command can look like this:

```text
User invokes `download --document-id=...`
                 |
                 v
Spring Shell queries AvailabilityProvider
                 |
          +------+------+
          |             |
      unavailable     available
          |             |
    Display reason      v
    and stop cmd   Invoke command method
                        |
                        v
                Call DocumentDownloadService
                        |
                        v
                Spring Security checks permissions
                        |
                 +------+------+
                 |             |
               denied        granted
                 |             |
           AccessDenied        v
             Exception   Download the file
```

Both steps play distinct roles:

1. Availability checks operational preconditions such as connection, environment, or service status.
2. Authorization checks the principal's identity and permissions right at the business call.

Example outcome matrix:

| Connected? | Has `document:download` authority? | Outcome |
|---|---|---|
| No | No | Command unavailable because not connected |
| No | Yes | Command unavailable because not connected |
| Yes | No | Command reaches service but is rejected by authorization |
| Yes | Yes | Service is permitted to execute business logic, provided other conditions are valid |

If a provider also checks permissions to improve the help experience, keep the check in the service as well. A provider may reflect permissions so users understand the state, but that result is never the final security decision.

## 9. Re-checking state at execution time to avoid race conditions

Availability is usually read before the command method runs. State can change between those two moments: connection drops, token expires, permission is revoked, or a resource becomes locked.

Example:

1. The provider checks connection and returns `available`.
2. The connection drops immediately afterward.
3. The command proceeds to call the service.

If the service assumes the connection is still active just because the provider returned `available`, the command may fail obscurely or partially complete work. Therefore, the service must re-verify mandatory operational preconditions when using the resource. For data-mutating operations, state checks and writes should be guarded by transactions, locks, or appropriate synchronization mechanisms.

Authorization must also be evaluated within the actual execution flow. Never check permissions once in an availability provider and rely on the stale result for later operations. If resource permissions can change concurrently, policy and transaction design must ensure operations never rely on outdated decisions.

## 10. Distinguishing availability from feature flags and business state

Some conditions can be surfaced in availability to help users see whether a command is currently usable. However, identify the authoritative owner for each rule:

| Condition | Appropriate place to surface | Where it must be checked at execution |
|---|---|---|
| Not connected to server | Availability provider | Service/client verifies connection before use |
| No environment selected | Availability provider | Use case confirms valid environment |
| Feature flag turns off feature | Availability can reflect it to improve UX | Service/use case checks flag if mandatory |
| User lacks permission | Can be reflected in UI/help if appropriate | Authorization in service or business policy |
| Document is locked | Availability only suits if it is a command-wide state | Check document status right before the operation |
| Option data has invalid format | Parser/conversion/validation | Block before entering business logic |

Feature flags typically control feature rollout, configuration, or licensing. They can influence availability so commands do not surprise users, but if the toggle is a mandatory constraint, the use case must enforce that rule too. Authorization remains a decision based on principal and permissions, not a feature toggle.

## 11. Handling authorization errors in a CLI application

In web applications, `ExceptionTranslationFilter` can translate certain `AccessDeniedException` instances into HTTP 403. When a service is called from the command line, there is usually no HTTP request for this filter to handle. The Spring Security documentation notes that non-HTTP invocations may need to handle `AccessDeniedException` themselves.

At the command boundary, the application should:

- Display a concise message such as `you do not have permission to download this document`.
- Never display tokens, passwords, internal policies, or sensitive details in the message.
- Map the error to an appropriate status/exit code so scripts and CI know the operation was denied.
- Preserve the original exception in controlled security logs if investigation is needed.

Do not turn an `AccessDeniedException` into a success result just to avoid showing a stack trace. Automation needs to know clearly that the operation was denied so it does not proceed with dependent steps.

## 12. Testing availability and authorization independently

Testing the two mechanisms separately reveals cases where the provider works properly yet the service is unprotected, or where the service is protected yet the command experience fails to explain the state.

| Test case | Connection state | Authentication/authority | Expectation |
|---|---|---|---|
| 1 | Disconnected | Not logged in | `download` unavailable with appropriate reason |
| 2 | Connected | Has `document:download` | Service permits downloading allowed documents |
| 3 | Connected | Lacks authority | Service throws `AccessDeniedException`; no file downloaded |
| 4 | Connected | Has authority but lacks permission on specific document | Resource policy denies; no data returned |
| 5 | Provider returns available, then connection drops | Has authority | Service/client detects new state and stops safely |
| 6 | Command is hidden from help | Lacks authority | Calling service directly is still denied |
| 7 | Logout | SecurityContext cleared | Subsequent invocation no longer uses old Authentication |

Tests should include:

1. Unit tests of `AvailabilityProvider` for both `available()` and `unavailable(reason)`.
2. Command tests confirming an unavailable command does not execute the command method and displays the right reason.
3. Unit/integration tests of the service using `@WithMockUser` or appropriate `SecurityContext` setup to verify authorities.
4. Resource access tests ensuring users cannot download objects outside their permitted scope.
5. Direct service tests—bypassing Spring Shell—proving authorization is enforced at the proper boundary.
6. Race condition tests changing connection state or permissions between when the provider returns and when the service executes.

## 13. Common design mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Using availability as the sole role check | Service can be invoked via another path bypassing the provider | Protect the service with an authorization policy |
| Using `hidden = true` to hide sensitive commands | Hidden from help but business logic remains unprotected | Use method security or policy in the service |
| Checking permissions only in the command method | Another caller can call the service directly | Place checks at the service/use-case boundary |
| Assuming `spring-boot-starter-security` enables `@PreAuthorize` automatically | Method security may remain inactive | Declare `@EnableMethodSecurity` |
| Sharing a Boolean `connected` across multiple users | One session affects another session's availability | Store state per session/principal |
| Provider calls APIs or heavy queries on every check | Help/completion/command invocation becomes slow | Keep providers fast, reading managed state |
| Failing to re-check connection in the service | State can change after provider returns available | Verify operational preconditions right before the operation |
| Treating `AccessDeniedException` as success | Scripts continue even though the action was denied | Return an error state and proper exit code |
| Not clearing SecurityContext on logout | Subsequent commands retain the old identity | Call `SecurityContextHolder.clearContext()` |

## 14. Secure command design checklist

- [ ] Identified which operational preconditions govern command availability.
- [ ] Availability provider returns `Availability.available()` or `Availability.unavailable(reason)` matching state.
- [ ] Unavailability reason is short, actionable, and suited to how Spring Shell renders it.
- [ ] Provider performs no business operations or side effects.
- [ ] Neither `hidden` nor availability is used as an authorization mechanism.
- [ ] Users are authenticated and `SecurityContext` is managed appropriately per session.
- [ ] Method security is enabled via `@EnableMethodSecurity` when using `@PreAuthorize`.
- [ ] Permissions are checked at the service/use-case boundary, including per-resource permissions.
- [ ] Service re-verifies mutable operational preconditions before using resources.
- [ ] `AccessDeniedException` is handled appropriately for a CLI environment without relying on HTTP filters.
- [ ] Separate tests exist for unavailable, authorization denied, and success cases.
- [ ] Scripts/CI receive a failure status when the user lacks permission.

## References

1. [Spring Shell 4 – Command Availability](https://docs.spring.io/spring-shell/reference/commands/availability.html) – `Availability`, `AvailabilityProvider`, and declaring `availabilityProvider` for commands.
2. [Spring Shell 4 – `@Command` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html) – `availabilityProvider` and `hidden` attributes.
3. [Spring Shell 4 – `Availability` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/availability/Availability.html) and [`AvailabilityProvider` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/availability/AvailabilityProvider.html) – data type and functional interface.
4. [Spring Security 7 – Method Security](https://docs.spring.io/spring-security/reference/7.0/servlet/authorization/method-security.html) – `@EnableMethodSecurity`, `@PreAuthorize`, and protecting methods at the service layer.
5. [Spring Shell – v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide) – configuring availability via `@Command`'s `availabilityProvider` attribute in Spring Shell 4.

Availability lets a CLI explain when a command can run in the current state. Authorization protects business logic by verifying that the principal has permission to perform the action on the resource. Use availability to improve the command experience and enforce permission decisions at the service/use-case boundary so every call path follows the same policy.
