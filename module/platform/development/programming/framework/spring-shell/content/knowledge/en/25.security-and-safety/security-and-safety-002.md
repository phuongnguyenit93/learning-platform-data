# Enforcing Authorization at the Authoritative Execution Layer

A command can hide options, check roles, or reject an operation right at the terminal. However, a command is only one entry point for receiving requests. The same business operation may be invoked from another command, a REST API, a background task, or another Spring bean. If permissions are checked only in the command, the remaining call paths can bypass that rule.

With Spring Shell, the authoritative execution layer should be the service or application service that performs the protected operation. Spring Security Method Security lets you place rules directly on Spring bean methods using `@PreAuthorize`. Every time any component calls the method through the Spring proxy, the rule is evaluated before the business logic runs.

This lesson belongs to the **Security and Safety** chapter. It explains how to place authorization in the service layer, distinguish authentication from authorization, verify permissions by authority and resource, ensure method security is genuinely active, and test both command-based calls and direct service calls.

After this lesson, you will be able to:

- Explain why checking permissions in the command alone is insufficient.
- Define authorization rules on service methods using `@PreAuthorize`.
- Enable Spring Security Method Security with `@EnableMethodSecurity`.
- Distinguish roles, authorities, and per-resource permissions.
- Use the current principal instead of trusting a caller-supplied username or role.
- Recognize the limitations of Spring AOP proxies and self-invocation.
- Handle `AccessDeniedException` in a CLI application without an HTTP request.
- Test authorized callers, denied callers, and resource ownership.

## A command is an entry point; the service is where authorization decisions belong

A CLI application can have multiple commands and multiple ways to invoke the same business operation. For example, a deployment operation might be triggered from:

- The `deploy start` command in Spring Shell.
- An automated command running in a script.
- A REST API or another integration adapter.
- An internal task invoked by the Spring scheduler.

If the permission rule lives only in the command, another caller can invoke the service directly without going through that check. Place the rule on the method that executes the impactful operation, such as `DeploymentService.deploy(...)`.

```mermaid
flowchart TD
    A[Spring Shell command] --> D[DeploymentService proxy]
    B[REST controller] --> D
    C[Background job] --> D
    D --> E{Method Security checks permission}
    E -->|Allowed| F[Execute business logic]
    E -->|Denied| G[AccessDeniedException]
    F --> H[Repository / API / resource]
```

A command can still validate input or hide operations the user cannot run to improve the user experience. Checks in the command do not replace checks in the service. Every call path to a protected operation must pass through a bean that enforces authorization.

## Distinguishing authentication and authorization

These two concepts answer two different questions:

| Concept | Question | Example |
| --- | --- | --- |
| Authentication | Who is performing the operation? | User `alice` has authenticated via the application's login mechanism. |
| Authorization | Which operations on which resources is that person allowed to perform? | `alice` holds the `deployment:execute` authority and is a member of `project-42`. |

Spring Security stores the authenticated identity in `SecurityContext`, accessed via `SecurityContextHolder`. The `Authentication` object contains the principal and the `GrantedAuthority` instances granted to that principal.

A `GrantedAuthority` can represent a role or a permission. For example:

- `ROLE_ADMIN`: an administrative role.
- `deployment:execute`: permission to execute deployments.
- `project:read`: permission to read project information.

By default convention, `hasRole('ADMIN')` looks for the authority `ROLE_ADMIN`. `hasAuthority('deployment:execute')` checks the exact specified authority without automatically prepending `ROLE_`.

Never read identity or permissions from caller-supplied options such as `--username admin` or `--role ADMIN` and treat them as authentication proof. Those values are merely input. Permissions must come from an `Authentication` created after a trusted authentication mechanism.

## Enabling Spring Security Method Security

Add Spring Security to the application, for example using the Spring Boot starter:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
</dependency>
```

Then enable method security on a configuration class:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfiguration {
}
```

`@EnableMethodSecurity` registers interceptors for `@PreAuthorize`, `@PostAuthorize`, `@PreFilter`, and `@PostFilter` by default. Adding `spring-boot-starter-security` alone is not enough to enable method-level authorization; the application must explicitly enable method security.

Method Security does not automatically protect every method in the application. Methods without security annotations can still be called normally. Review sensitive operations and place rules on each appropriate method or method group; do not treat enabling `@EnableMethodSecurity` as a deny-all policy.

For older applications using `@EnableGlobalMethodSecurity`, migrate to `@EnableMethodSecurity`. The newer annotation uses `AuthorizationManager` and enables pre/post authorization annotations by default.

## Protecting service methods by authority

For example, a service only allows principals with the `deployment:execute` authority to start a deployment:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class DeploymentService {

    @PreAuthorize("hasAuthority('deployment:execute')")
    public void deploy(String projectId, String environment) {
        // Check project state and perform deployment.
    }
}
```

Spring Security evaluates the authority before invoking the method body. If the user lacks permission, the method is not executed and Spring Security throws `AccessDeniedException`.

A Spring Shell 4.x command simply calls the injected service:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class DeploymentCommands {

    private final DeploymentService deploymentService;

    public DeploymentCommands(DeploymentService deploymentService) {
        this.deploymentService = deploymentService;
    }

    @Command(name = "deploy start", description = "Start a deployment")
    public String deploy(
            @Option(longName = "project-id") String projectId,
            @Option(longName = "environment") String environment) {

        deploymentService.deploy(projectId, environment);
        return "Deployment request submitted";
    }
}
```

The command does not decide on its own whether the caller is authorized. When `deploymentService.deploy(...)` is called, the call passes through the Spring proxy and the `@PreAuthorize` rule on the service is enforced. If a REST controller or another job calls the same service bean, the same rule still applies.

## Enforcing permissions per resource

A general authority like `deployment:execute` may not be enough. A user might be allowed to deploy certain projects but not another team's projects. In that case, the decision must combine general permissions with the relationship between the principal and the resource.

Spring Security allows calling a permission-checking bean from a `@PreAuthorize` SpEL expression. For example:

```java
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

@Component("deploymentAuthorization")
public class DeploymentAuthorization {

    private final ProjectMembershipRepository memberships;

    public DeploymentAuthorization(ProjectMembershipRepository memberships) {
        this.memberships = memberships;
    }

    public boolean canDeploy(Authentication authentication, String projectId) {
        return memberships.existsByProjectIdAndUsernameAndPermission(
            projectId,
            authentication.getName(),
            "DEPLOY");
    }
}
```

The service uses both the authority and the membership check:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.parameters.P;
import org.springframework.stereotype.Service;

@Service
public class DeploymentService {

    @PreAuthorize("hasAuthority('deployment:execute') "
        + "and @deploymentAuthorization.canDeploy(authentication, #projectId)")
    public void deploy(@P("projectId") String projectId, String environment) {
        // Execute deployment after both conditions are satisfied.
    }
}
```

In this example, both conditions must hold:

1. The principal has the `deployment:execute` authority.
2. The current principal has the `DEPLOY` permission on the exact `projectId`.

`@P("projectId")` explicitly names the parameter used in the `#projectId` expression. Another option is compiling the application with parameter name metadata using the `-parameters` compiler flag and relying on discovered parameter names.

`ProjectMembershipRepository` is an application-defined data access interface. It must query the relationship from an authoritative data source, such as a project membership table or policy store. Do not accept `ownerId`, `tenantId`, or `isAdmin` from the command and trust those values; retrieve the principal from `Authentication` and verify resource relationships on the server side.

For multi-tenant data, tenant/resource checks should be performed together with the read or write operation inside the service. Avoid loading a resource by a user-supplied ID and executing side effects before checking whether the user has permission on that resource.

## @PreAuthorize and @PostAuthorize

These two annotations differ in when they evaluate:

| Annotation | Timing | Best suited for |
| --- | --- | --- |
| `@PreAuthorize` | Before the method runs | Blocking writes, deployments, deletions, or reading restricted resources. |
| `@PostAuthorize` | After the method returns | Inspecting the returned result, such as an object's owner. |

Example of `@PostAuthorize`:

```java
@PostAuthorize("returnObject.ownerUsername == authentication.name")
public ProjectDetails getProjectDetails(String projectId) {
    return projectRepository.getDetails(projectId);
}
```

If the result does not belong to the current user, Spring Security refuses to return the result to the caller. However, the method has already run and may have produced side effects. Therefore, do not use `@PostAuthorize` as the sole protection for write or deployment operations. For those operations, check permissions beforehand with `@PreAuthorize` and enforce domain checks in the service.

## The command layer does not establish identity on its own

Spring Shell is a command-line interface. Having a command registered or visible to a user in `help` does not mean that user is authenticated.

In a standalone Spring Shell application, you must explicitly define how `Authentication` is created, for example:

- A login command using a configured `AuthenticationManager` and `AuthenticationProvider`.
- A token provided by an identity system or secret store.
- An authenticated service account identity when running automated tasks.
- An external authentication mechanism integrated into the application.

After successful authentication, the application places the `Authentication` into `SecurityContextHolder` for the appropriate execution scope. Spring Security uses this context to evaluate `@PreAuthorize`.

General example of establishing the context after authentication:

```java
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

Authentication authenticated = authenticationManager.authenticate(
    UsernamePasswordAuthenticationToken.unauthenticated(username, password));

SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(authenticated);
SecurityContextHolder.setContext(context);

try {
    deploymentService.deploy(projectId, environment);
}
finally {
    SecurityContextHolder.clearContext();
}
```

This snippet illustrates a non-interactive run: it only calls the service after `AuthenticationManager` verifies credentials through a real provider, then clears the context in `finally`. Never manually construct a `TestingAuthenticationToken` or a `UsernamePasswordAuthenticationToken` with arbitrary authorities in production flows to simulate a logged-in user.

For interactive CLIs, never pass passwords or secret tokens via command arguments that easily appear in shell history or process lists. Use a secure prompt or an appropriate credential source. For one-shot commands, authenticate before calling the service and clean up `SecurityContext` afterward. For a REPL with session-based login, clearly define login, logout, expiration, and context cleanup boundaries.

By default, `SecurityContextHolder` uses `ThreadLocal`. The context is available on the same thread, but does not automatically propagate to every background thread. If a service submits work to an executor or scheduler, use an appropriate `SecurityContext` propagation mechanism such as `DelegatingSecurityContextExecutor`, or design tasks to receive identity explicitly. Never share contexts across user sessions.

## The Spring AOP proxy must be traversed

Method Security relies on Spring AOP. Spring creates a proxy around the bean and attaches the authorization interceptor to method calls. You must therefore ensure:

- The service is created and managed by Spring, e.g., via `@Service`.
- Callers inject the bean from the Spring container rather than instantiating it with `new`.
- Protected methods are invoked through the proxy.
- Methods have visibility and signatures compatible with the active proxy type.

### Avoid self-invocation

The following example can bypass the method security interceptor:

```java
@Service
public class DeploymentService {

    public void deployForProject(String projectId) {
        this.deploy(projectId);
    }

    @PreAuthorize("hasAuthority('deployment:execute')")
    public void deploy(String projectId) {
        // Deployment operation.
    }
}
```

`this.deploy(...)` is an internal call on the target object and does not pass through the proxy. As a result, the `@PreAuthorize` advice may not run. A cleaner design is to move the protected method into a separate service bean and inject that bean:

```java
@Service
public class DeploymentExecutionService {

    @PreAuthorize("hasAuthority('deployment:execute')")
    public void deploy(String projectId) {
        // Deployment operation.
    }
}

@Service
public class DeploymentWorkflowService {

    private final DeploymentExecutionService executionService;

    public DeploymentWorkflowService(DeploymentExecutionService executionService) {
        this.executionService = executionService;
    }

    public void run(String projectId) {
        executionService.deploy(projectId);
    }
}
```

Calls between the two beans pass through the proxy of `DeploymentExecutionService`, so method security is enforced. Avoid calling the proxy via `AopContext.currentProxy()` unless strictly necessary, as it couples the class directly to Spring AOP.

With class-based CGLIB proxies, `final` classes cannot be subclassed to create a proxy; `final` or `private` methods cannot be overridden to attach advice. Use public, proxiable methods and invoke them through the Spring bean. When using JDK dynamic proxies, callers should depend on the proxied interface.

## Handling authorization denial in a CLI

When method security denies a call, Spring throws `AccessDeniedException`. In an HTTP request, Spring Security filters catch the exception and translate it into a 403 response. However, Spring Shell commands do not execute inside an HTTP request, so there is no `ExceptionTranslationFilter` automatically converting the exception into an HTTP page or status.

A CLI application must handle the error at the command boundary or shell exception handler to:

- Display a concise message without leaking policy details or internal data.
- Prevent any subsequent business logic from running after denial.
- Return an appropriate failure status for scripts/CI when running non-interactively.
- Log enough audit information without logging passwords, tokens, or secrets.

Never catch `AccessDeniedException` and then print “success” or continue the task. If a generic message is needed, you can return a message such as “You do not have permission to perform this operation” at the command layer while keeping the execution result in a failure state.

## Testing authorization at the service layer

Tests must invoke the service bean obtained from the Spring context so calls pass through the proxy. If a test manually instantiates `new DeploymentService(...)`, the method security interceptor will not apply.

Add Spring Security Test to test scope:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

Example authority test:

```java
import static org.assertj.core.api.Assertions.assertThatCode;
import static org.assertj.core.api.Assertions.assertThatExceptionOfType;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;

@SpringBootTest
class DeploymentAuthorizationTests {

    @Autowired
    DeploymentService deploymentService;

    @Test
    @WithMockUser(authorities = "deployment:execute")
    void operatorCanInvokeDeployment() {
        assertThatCode(() -> deploymentService.deploy("project-42", "staging"))
            .doesNotThrowAnyException();
    }

    @Test
    @WithMockUser(authorities = "deployment:read")
    void readOnlyUserCannotDeploy() {
        assertThatExceptionOfType(AccessDeniedException.class)
            .isThrownBy(() -> deploymentService.deploy("project-42", "staging"));
    }
}
```

In real tests, repositories and collaborating services should be configured or mocked so tests focus solely on authorization. If the method checks project membership, add tests for an authorized member, a non-member user, and a non-existent project ID.

`@WithMockUser(authorities = ...)` creates a mock `Authentication` in `SecurityContext` for testing. `roles = "ADMIN"` creates the `ROLE_ADMIN` authority, whereas `authorities` uses the exact strings provided. This is test support, not a way to create production identities.

Cases you should test:

1. Unauthenticated caller: operation is denied.
2. Authenticated caller missing the required authority: operation is denied.
3. Caller has the authority but lacks permission on the specific project/tenant: operation is denied.
4. Caller has both the authority and resource permission: operation is allowed.
5. Direct call to the Spring service bean: rule still applies.
6. Call via the Spring Shell command: the command cannot bypass the service rule.
7. Call from another bean or job: rule still applies through the same service proxy.
8. Verify that when denied, the repository writes no data and the service produces no side effects.

## Common mistakes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `@PreAuthorize` has no effect | `@EnableMethodSecurity` is not enabled. | Add the method security configuration and inspect the application context. |
| Only the command checks permissions; direct service calls still run | Rule was placed at the entry point instead of the service method. | Move authorization to the authoritative service/application service. |
| User passes `--role ADMIN` and gains access | Application trusted caller input instead of `Authentication`. | Read principal and authorities from `SecurityContext`. |
| `hasRole('ADMIN')` does not match authority | Actual authority lacks `ROLE_` prefix or role name is mismatched. | Use `hasAuthority(...)` for exact permissions or grant `ROLE_ADMIN`. |
| Method security works in controllers but not in the CLI | CLI has no HTTP filter or no authentication context. | Authenticate the user for the CLI session and enable method security on services. |
| `AccessDeniedException` appears instead of HTTP 403 | Method was called outside an HTTP request. | Handle the exception at the command/CLI boundary and preserve failure status. |
| Annotation is present but not enforced when called within the same class | Self-invocation via `this` bypasses the proxy. | Move the secured method to another bean and call it via dependency injection. |
| Tests do not detect permission denial | Test instantiated the service with `new` or did not enable method security. | Use Spring context, inject the proxied bean, and add `@WithMockUser`. |
| User with a role can access another tenant's project | Checked only a general role without resource checks. | Combine authorities with ownership/membership/tenant checks. |
| Background tasks do not see the principal | `SecurityContextHolder` defaults to `ThreadLocal`, which does not auto-propagate across threads. | Use context propagation for executors or pass identity explicitly. |
| Protected method is not proxied | Manually constructed bean, private/final method, or final class under CGLIB. | Invoke Spring beans through proxies and use adviseable methods. |

## Pre-release checklist for impactful commands

- [ ] Identify the service method that executes the impactful operation.
- [ ] Enable method security with `@EnableMethodSecurity`.
- [ ] Place permission rules at the service/application layer.
- [ ] Read principal and authorities from `Authentication`, never from self-declared options.
- [ ] Distinguish roles from permission authorities.
- [ ] Verify permissions per specific resource and tenant.
- [ ] Invoke secured methods through Spring proxies, without self-invocation bypasses.
- [ ] Give the CLI a clear authentication mechanism and manage the SecurityContext lifecycle.
- [ ] Provide appropriate SecurityContext propagation for async tasks.
- [ ] Handle `AccessDeniedException` safely outside HTTP requests.
- [ ] Include tests for allowed, missing-permission, wrong-owner, and direct service call cases.
- [ ] Ensure denials produce no side effects and scripts receive a failure status.

## Key takeaways

Commands are input entry points; service methods are where protected business logic executes. Enable `@EnableMethodSecurity` and place `@PreAuthorize` on Spring bean methods. Use `hasAuthority` for specific permissions and add membership/ownership checks when resources belong to individual users or tenants. Authorization relies on `Authentication` in `SecurityContext`, not on caller-supplied roles or usernames. Because Method Security uses Spring AOP proxies, invoke beans through their proxies, avoid self-invocation, and test with service beans from the application context. For CLIs without HTTP requests, the application must manage its own authentication context and handle `AccessDeniedException` at the command boundary.

## References

- [Spring Security 7.2 — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`, `@PostAuthorize`, proxies, and service-layer authorization.
- [Spring Security 7.2 — Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html): `GrantedAuthority`, `AuthorizationManager`, and how access decisions are made.
- [Spring Security 7.2 — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): `SecurityContextHolder`, `Authentication`, principals, and authorities.
- [Spring Security 7.1 — Testing Method Security](https://docs.spring.io/spring-security/reference/7.1/servlet/test/method.html): `@WithMockUser` and testing method authorization.
- [Spring Framework 7.1 — Proxying Mechanisms](https://docs.spring.io/spring-framework/reference/core/aop/proxying.html): JDK/CGLIB proxies, self-invocation, and limitations with final/private methods.
- [Spring Shell 4.0.4 — Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html): command annotations on `@Component` and programmatic command beans.
