# Checking Spring Security Conditions When Business Services Are Protected

A Spring Shell command may call services to view invoices, approve requests, update accounts, or perform administrative operations. When a service is protected with Spring Security, the command must invoke the service under the proper authentication context and let the service's authorization rules execute.

The key point is that a terminal does not automatically create a Spring Security user. Someone opening a terminal window is not an `Authentication` by default. The CLI application must authenticate the user or load an identity from a trusted mechanism, populate `SecurityContext` before calling the service, and handle unauthenticated or unauthorized cases cleanly.

## 1. Distinguishing authentication and authorization

These two steps answer different questions:

| Concept | Question | Example |
|---|---|---|
| Authentication | Who is executing the command? | User `linh` is logged in |
| Authorization | What is that person allowed to do? | `linh` has `invoice:read` authority but not `invoice:approve` |

Spring Security represents the logged-in identity with `Authentication`. This object contains the principal, credentials, and `GrantedAuthority` instances granted to the user. `SecurityContext` holds the current `Authentication` and is accessed via `SecurityContextHolder`.

A command is only an interface entry point. It does not replace the authentication process and must never decide business permissions based on a username or role string passed in by the caller.

## 2. Enabling method security in the application

To protect services with `@PreAuthorize`, enable method security on a configuration class:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
~~~

`@EnableMethodSecurity` registers interceptors used to enforce permission checks when Spring bean methods are invoked. Once enabled, the application can use `@PreAuthorize`, `@PostAuthorize`, `@PreFilter`, and `@PostFilter`.

Do not assume simply adding `spring-boot-starter-security` enables method security. Spring Boot Starter Security does not automatically enable method-level authorization; the application must declare `@EnableMethodSecurity`.

By default, `prePostEnabled` is `true`. If you want to use `@Secured`, enable it explicitly:

~~~java
@Configuration
@EnableMethodSecurity(securedEnabled = true)
class MethodSecurityConfiguration {
}
~~~

If using JSR-250 annotations such as `@RolesAllowed`, enable `jsr250Enabled = true`. For new code, `@PreAuthorize` is generally more flexible and is the recommended choice.

## 3. Placing protection rules on business services

The service is the right place for authorization rules because multiple interface types may invoke the same business operation: Spring Shell, REST controllers, schedulers, or internal tasks.

Example invoice management service:

~~~java
import java.util.List;

import org.springframework.security.access.prepost.PostAuthorize;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class InvoiceService {

    private final InvoiceRepository invoiceRepository;

    InvoiceService(InvoiceRepository invoiceRepository) {
        this.invoiceRepository = invoiceRepository;
    }

    @PreAuthorize("hasAuthority('invoice:read')")
    public List<Invoice> findAll() {
        // Query invoices.
        return List.of();
    }

    @PreAuthorize("hasAuthority('invoice:approve')")
    public void approve(long invoiceId) {
        // Approve invoice.
    }

    @PostAuthorize("returnObject.owner == authentication.name")
    public Invoice findOne(long invoiceId) {
        // Load one invoice and return it only if owned by the logged-in user.
        return invoiceRepository.findById(invoiceId).orElseThrow();
    }
}
~~~

In this example:

- `findAll()` runs only when the user holds the `invoice:read` authority.
- `approve()` runs only when the user holds `invoice:approve`.
- `findOne()` verifies ownership of the returned object after the method returns.

`@PostAuthorize` is useful for read operations that need ownership checks on the returned object. Never use it to guard write operations with side effects: the method has already executed before the post-condition is evaluated. For updates or deletes, verify permissions before modifying data.

## 4. Distinguishing roles and authorities

Spring Security supports checking roles or authorities:

~~~java
@PreAuthorize("hasRole('ADMIN')")
public void rebuildIndex() {
    // Only for ROLE_ADMIN.
}

@PreAuthorize("hasAuthority('invoice:approve')")
public void approve(long invoiceId) {
    // Only for invoice:approve authority.
}
~~~

`hasRole('ADMIN')` automatically prepends `ROLE_` by default, so it checks the `ROLE_ADMIN` authority. `hasAuthority('invoice:approve')` compares the exact granted authority string.

| Expression | Checked authority |
|---|---|
| `hasRole('ADMIN')` | `ROLE_ADMIN` |
| `hasAuthority('ROLE_ADMIN')` | `ROLE_ADMIN` |
| `hasAuthority('invoice:read')` | `invoice:read` |
| `hasAnyAuthority('invoice:read', 'invoice:admin')` | Either authority |

Prefer action-oriented business authorities such as `invoice:read` and `invoice:approve` when fine-grained authorization is needed. Use roles when permissions are grouped by user role.

## 5. Commands calling protected services

Commands should receive input from the terminal, invoke the injected Spring service, and present the result:

~~~java
import java.util.List;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class InvoiceCommands {

    private final InvoiceService invoiceService;

    InvoiceCommands(InvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @Command(name = "invoice list", description = "List invoices")
    public List<Invoice> list() {
        return invoiceService.findAll();
    }
}
~~~

When `list()` calls `invoiceService.findAll()`, Spring Security checks `invoice:read` before executing the service body. The command does not need to inspect roles manually to decide whether to call the service.

This example uses Spring Shell 4.x's `@Command(name = ...)` annotation. In Spring Shell 3.4, the command naming attribute is `command` instead of `name`; some 3.4 apps also still use the legacy `@ShellMethod` annotation. Spring Security's method security mechanism does not depend on how commands are registered.

## 6. Why must services be invoked through Spring beans?

Method security relies on Spring AOP. Spring creates a proxy for the protected bean; calls passing through the proxy trigger the authorization interceptor.

Therefore:

- The service must be a Spring-managed bean.
- The command must inject the service via constructor or dependency injection.
- Protected methods should be callable through the proxy, typically `public` methods.
- Do not call a protected method via `this.otherMethod()` on the same object and expect the proxy to check permissions.

Example of self-invocation bypassing the proxy:

~~~java
@Service
class ReportService {

    public void exportForCurrentUser() {
        this.exportAll(); // Internal call does not pass through the Spring proxy.
    }

    @PreAuthorize("hasAuthority('report:admin')")
    public void exportAll() {
        // ...
    }
}
~~~

If `exportAll()` needs protection, call it from another bean through an injected dependency or move the protected portion to a separate service. Never place security annotations on a method and invoke it internally via `this`.

## 7. Spring Shell does not authenticate terminal users automatically

In web applications, Spring Security typically extracts authentication from HTTP requests through the filter chain. A Spring Shell command is not an HTTP request, so there is no browser session or automatic form login.

If services require permissions, the CLI application must establish identity using an appropriate mechanism:

- Username/password authentication via `AuthenticationManager` and `AuthenticationProvider`.
- Token or workload identity provided by the deployment platform.
- An organization-specific login flow, such as OIDC device flow or a credential store.

Never treat a username, role, or permission passed as a command argument as proof of authentication. Users can supply arbitrary values for those options.

## 8. Creating Authentication with AuthenticationManager

If your application uses username/password, pass credentials to `AuthenticationManager`. The configured provider validates the credentials and returns an authenticated `Authentication` with authorities:

~~~java
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

class CliLoginService {

    private final AuthenticationManager authenticationManager;

    CliLoginService(AuthenticationManager authenticationManager) {
        this.authenticationManager = authenticationManager;
    }

    public void login(String username, String password) {
        Authentication request =
                UsernamePasswordAuthenticationToken.unauthenticated(
                        username, password);

        Authentication authenticated =
                authenticationManager.authenticate(request);

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authenticated);
        SecurityContextHolder.setContext(context);
    }

    public void logout() {
        SecurityContextHolder.clearContext();
    }
}
~~~

Processing flow:

1. Build an unauthenticated token from the received credentials.
2. Call `AuthenticationManager.authenticate(...)`.
3. If authentication succeeds, receive an `Authentication` containing the principal and authorities granted by the provider.
4. Create a new `SecurityContext`, attach the authentication, and store the context in `SecurityContextHolder`.
5. On logout, call `SecurityContextHolder.clearContext()`.

`AuthenticationManager` must be configured with an appropriate provider, such as `DaoAuthenticationProvider` and `UserDetailsService`, or your system's token authentication provider. If no provider handles the submitted token type, authentication fails.

Never construct an already-authenticated `UsernamePasswordAuthenticationToken` using a user-supplied role. Let `AuthenticationManager` verify credentials and grant authorities.

## 9. Collecting secrets safely in the CLI

Never accept passwords as ordinary command-line arguments:

~~~text
login admin --password=secret123
~~~

Command lines can be saved in shell history, logs, scripts, or process listings depending on the environment. Instead:

- Use a masked password prompt.
- Read tokens or credentials from the operating system's secret store.
- In CI, fetch credentials from a secret manager or workload identity mechanism.
- Never print passwords, tokens, or the entire `Authentication` object to output or logs.
- Never store credentials in history files.

For non-interactive commands, do not wait for a user to type a password at a prompt. Obtain credentials from a trusted source configured for the execution environment.

## 10. SecurityContextHolder and CLI session lifecycle

By default, `SecurityContextHolder` stores context in a `ThreadLocal`. Methods invoked on the same thread can read the current authentication without passing it through every parameter.

In an interactive CLI, the application may maintain a logged-in session across commands. In that case, clearly define:

- When login populates the context.
- When logout clears the context.
- What happens when authentication expires or is revoked.
- How context is re-established if a command executes on another thread.
- Clearing the context when the application exits.

Never allow one user's context to leak into a subsequent command run on a pooled thread. If commands execute through an executor or background task, propagate the security context using Spring Security's supported mechanisms.

## 11. Propagating SecurityContext to background tasks

Because `SecurityContextHolder` uses `ThreadLocal` by default, offloading work to a new thread does not automatically carry the context over. You can wrap the executor with `DelegatingSecurityContextExecutor`:

~~~java
import java.util.concurrent.Executor;
import org.springframework.security.concurrent.DelegatingSecurityContextExecutor;

Executor securedExecutor =
        new DelegatingSecurityContextExecutor(delegateExecutor);

securedExecutor.execute(() -> invoiceService.findAll());
~~~

`DelegatingSecurityContextExecutor` captures the current context when the task is submitted, sets it for the task execution, and cleans up after the task completes.

If using Reactor with reactive security, context lives in the Reactor Context and requires corresponding reactive APIs such as `ReactiveSecurityContextHolder`. Never assume `ThreadLocal` automatically works across Reactor schedulers.

## 12. Handling authentication and access-denied errors at the command boundary

When method security denies a call that did not originate from an HTTP request, the application must handle the exception itself. `ExceptionTranslationFilter` does not sit in front of a Spring Shell command the way it handles web requests.

The command can catch security exceptions to show clear messages:

~~~java
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.authentication.AuthenticationCredentialsNotFoundException;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class InvoiceCommands {

    private final InvoiceService invoiceService;

    InvoiceCommands(InvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @Command(name = "invoice list", description = "List invoices")
    public String list() {
        try {
            return invoiceService.findAll().toString();
        }
        catch (AuthenticationCredentialsNotFoundException ex) {
            return "You must log in before viewing invoices.";
        }
        catch (AccessDeniedException ex) {
            return "The current account does not have permission to view invoices.";
        }
    }
}
~~~

User-facing messages should state clearly that the action was denied without revealing sensitive data or internal authorization system details.

If the command runs in a script or CI and must signal failure with a non-`0` exit code, do not catch the exception and return a plain string as if the command succeeded. Let the error reach the application's exception/exit-status handler or map authorization errors to a documented error exit code.

## 13. AvailabilityProvider does not replace authorization

Spring Shell provides `AvailabilityProvider` to mark whether a command is currently available along with an explanatory reason. You can use it to improve UX, such as showing `invoice approve` as unavailable when not logged in.

However, availability only assists the UI and command discovery. A user might still reach the service through another command or another entry point. Therefore:

- Use `AvailabilityProvider` to explain upfront that a command cannot run yet.
- Use `@PreAuthorize` on the service to actually protect business logic.
- Never rely on hidden or unavailable commands as a security measure.

A command hidden from `help` can still be reached via another entry point if the underlying service is unprotected.

## 14. Testing protected services

Test both authorized and unauthorized cases at the service layer. Spring Security Test provides `@WithMockUser` to populate `SecurityContext` for tests.

Example:

~~~java
import static org.assertj.core.api.Assertions.assertThatCode;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;

@SpringBootTest
class InvoiceServiceSecurityTests {

    @Autowired
    InvoiceService invoiceService;

    @Test
    @WithMockUser(authorities = "invoice:read")
    void readerCanListInvoices() {
        assertThatCode(() -> invoiceService.findAll())
                .doesNotThrowAnyException();
    }

    @Test
    @WithMockUser(authorities = "invoice:read")
    void readerCannotApproveInvoice() {
        assertThatThrownBy(() -> invoiceService.approve(42L))
                .isInstanceOf(AccessDeniedException.class);
    }
}
~~~

This test requires the `spring-security-test` dependency in test scope. `@WithMockUser(authorities = ...)` creates a mock principal with the specified authorities to verify method security; it does not test the real login flow.

In addition to service tests, write command adapter tests verifying that:

- Unauthenticated users receive an appropriate message.
- Authenticated users lacking the required authority are rejected.
- Users with the required authority can invoke the service.
- Commands do not leak exception stack traces or secret details.
- Scripts receive a non-`0` exit code when operations are denied if that is part of the CLI contract.

## 15. Common mistakes

| Symptom | Cause | Solution |
|---|---|---|
| `@PreAuthorize` has no effect | `@EnableMethodSecurity` is not enabled | Add method security configuration |
| Service always denies even though command ran | No `Authentication` in `SecurityContext` | Authenticate the user and set context before calling service |
| Command reads role directly from an option | Trusting caller-controlled input | Obtain authorities from provider-verified authentication |
| Web endpoints protected yet CLI calls pass through | Only configured URLs in `HttpSecurity` | Protect services with method security |
| Annotation present yet internal call still runs | Self-invocation bypasses Spring proxy | Call through another bean or extract a service |
| Background task loses caller permissions | `SecurityContext` does not propagate across threads | Use `DelegatingSecurityContextExecutor` or equivalent |
| CLI does not redirect to login page | Command is not running inside an HTTP request | Handle authentication exceptions directly and guide login |
| `hasRole('ADMIN')` fails to match | Actual authority lacks `ROLE_` prefix | Use proper role naming or check with `hasAuthority` |
| `@Secured` is not enforced | `securedEnabled` is not enabled | Use `@EnableMethodSecurity(securedEnabled = true)` |
| Script reports success after rejection | Command caught exception and returned normal text | Propagate or map errors to a non-`0` exit status |
| Command unavailable yet service callable elsewhere | Confused availability with authorization | Keep `@PreAuthorize` on the service |

## 16. Checklist for integrating Spring Shell with Spring Security

Before releasing a CLI with protected services, verify:

1. The application has `@EnableMethodSecurity` enabled.
2. Authorization rules live on business services, not solely on commands.
3. Commands inject services through Spring dependency injection.
4. Authentication is verified by `AuthenticationManager` or a trusted identity mechanism.
5. `SecurityContext` is populated before calling services and cleared on logout/session end.
6. Roles or authorities are never accepted directly from user-supplied arguments.
7. Credentials are never exposed in command history, process arguments, or logs.
8. Background tasks propagate the security context properly.
9. Commands handle unauthenticated and unauthorized cases separately.
10. Scripts/CI receive a failing exit code when operations are denied.
11. Tests cover authorized, insufficient-permission, and unauthenticated users.
12. Availability is used only to improve UX; services remain independently protected.

## 17. Hands-on exercise

Create invoice management commands with three operations:

- `invoice list`: requires the `invoice:read` authority.
- `invoice show`: lets users view only invoices they own.
- `invoice approve`: requires the `invoice:approve` authority.

Steps:

1. Enable method security with `@EnableMethodSecurity`.
2. Add `@PreAuthorize` to `findAll()` and `approve()`.
3. Use `@PostAuthorize` or a policy bean to verify ownership when reading a single invoice.
4. Create a Spring Shell command adapter calling the service methods via dependency injection.
5. Establish authentication via `AuthenticationManager` in the CLI login flow.
6. Add logout to call `SecurityContextHolder.clearContext()`.
7. Display distinct messages when unauthenticated versus when lacking permissions.
8. Write tests with `@WithMockUser(authorities = ...)` for each case.
9. Run the command in non-interactive mode and verify authorization errors return a failure exit code.

After the exercise, explain why permissions must be enforced in the service, why commands must never fabricate roles from input, and why `SecurityContext` must be propagated explicitly when running background tasks.

## References

- [Spring Security – Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security – Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html)
- [Spring Security – Concurrency Support](https://docs.spring.io/spring-security/reference/features/integrations/concurrency.html)
- [Spring Security – Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security API – EnableMethodSecurity](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/annotation/method/configuration/EnableMethodSecurity.html)
- [Spring Shell 4.0.3 – Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html)
- [Spring Shell 4.0.3 – Command Availability](https://docs.spring.io/spring-shell/reference/commands/availability.html)
- [Spring Shell 4.0.3 API – Command Annotation](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html)
