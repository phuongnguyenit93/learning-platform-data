# Identity Authentication and Passing User Context

In an MVC application, the Controller needs to know who sent the current request in order to invoke the appropriate use case, restrict visible data, and record who performed an action. That information must come from a trusted authentication mechanism, such as a server-verified session or a validly signed access token. The Controller must never treat `userId`, `role`, or `isAdmin` sent by the client in a form, query string, or arbitrary header as an authenticated identity.

Authentication answers the question **"who does this request belong to?"**. Next, authorization answers **"is that person allowed to perform this action on this resource?"**. The two steps work together and do not replace each other. A user who logs in successfully may still lack permission to edit someone else's task or perform an action incompatible with the business state.

In web MVC, the security mechanism typically authenticates the request before it reaches the Controller. The framework creates a security context holding the principal and authorities; the Controller retrieves the verified identity from that context and passes a minimal identifier or actor context into the application service. This keeps the Controller at the HTTP boundary, while the Model and business services can check resource permissions and enforce rules without depending directly on sessions or tokens.

## Authentication, Authorization, and User Context

Three concepts commonly appear together:

| Concept | Question | Example |
|---|---|---|
| Authentication | Who is sending the request? | User identified from a valid session or access token |
| Authorization | What is that subject allowed to do? | Holds authority `task:write` or manages the project containing the task |
| User context | What subject details are needed in the request/use case? | `UserId`, active tenant, authorities, and correlation ID |

User context is contextual data used by the application after identity has been verified. It may include the user identifier, active organization or tenant, granted permissions, and audit metadata. Do not pass the entire session object, access token, or raw credentials through every layer of the application. Pass only the minimal data the use case requires.

A trusted `UserId` still does not prove the user has permission on every resource. For instance, knowing the actor is `user-42` does not mean they may complete `task-99`. The business service must check the relationship between the actor and the resource according to system policy.

## Authentication Flow in a Web MVC Application

In a Spring Security application using form login, requests typically pass through the security filter chain before reaching `DispatcherServlet` and the Controller. Filters inspect credentials, invoke the appropriate authentication mechanism, and store the resulting `Authentication` in `SecurityContext`. When the request is allowed to proceed, the Controller can receive the authenticated principal.

```mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant Filter as Spring Security Filter Chain
    participant Manager as AuthenticationManager
    participant Provider as AuthenticationProvider
    participant Users as UserDetailsService
    participant Context as SecurityContext
    participant Dispatcher as DispatcherServlet
    participant Controller

    User->>Browser: Submit login credentials
    Browser->>Filter: POST /login
    Filter->>Manager: Authenticate credentials
    Manager->>Provider: Delegate to matching provider
    Provider->>Users: Load account by username
    Users-->>Provider: UserDetails + password hash + authorities
    Provider->>Provider: Verify password via PasswordEncoder
    alt Authentication failed
        Provider-->>Filter: AuthenticationException
        Filter-->>Browser: Report login error
    else Authentication succeeded
        Provider-->>Manager: Authenticated Authentication
        Manager-->>Filter: Authentication
        Filter->>Context: Persist SecurityContext per configured strategy
        Filter-->>Browser: Session cookie or appropriate response
        Browser->>Filter: GET /tasks with session info
        Filter->>Context: Restore authentication context
        Filter->>Dispatcher: Allow request to continue
        Dispatcher->>Controller: Invoke handler
        Controller-->>Browser: View or HTTP response
    end
```

The diagram depicts the main roles; not every request sends a username/password. After session-based login, the browser usually sends a session cookie; for bearer-token APIs, a filter or resource server verifies the token on each request. Specific filters and how `SecurityContext` is stored depend on the application type and Spring Security configuration.

### Common Authentication Components

- **Security filter chain:** intercepts requests at the web boundary, enforces security policies, and triggers authentication when required.
- **AuthenticationManager:** coordinates authentication across one or more `AuthenticationProvider` instances.
- **AuthenticationProvider:** validates a specific credential type, such as username/password or token.
- **UserDetailsService:** commonly used to load account details for username/password authentication via `DaoAuthenticationProvider`.
- **PasswordEncoder:** verifies the user-entered password against the stored password hash.
- **SecurityContext:** holds the `Authentication` object for the current request.
- **SecurityContextHolder:** provides access to the `SecurityContext` in the current execution thread; by default Spring Security typically uses a `ThreadLocal` strategy.

Not every application needs to write all of these components from scratch. Spring Security provides many implementations; applications primarily configure the authentication mechanism, account source, access policies, and context storage strategy.

## Configuring Endpoint Protection with Spring Security

For a web app using form login, public routes and login-required routes can be declared in `SecurityFilterChain`:

```java
@Configuration
@EnableWebSecurity
public class SecurityConfiguration {

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/login", "/assets/**").permitAll()
                        .requestMatchers("/admin/**").hasRole("ADMIN")
                        .anyRequest().authenticated())
                .formLogin(Customizer.withDefaults())
                .build();
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }
}
```

The example assumes the corresponding Spring Security dependencies are present. `hasRole("ADMIN")` typically checks for authority `ROLE_ADMIN`; `hasAuthority("task:write")` checks the exact configured authority string. Role and authority conventions must align with loaded user data.

Spring Security enables CSRF protection by default for standard web configurations. Never disable CSRF just to make a POST request work; integrate the CSRF token into forms or choose a configuration suited to the client type and credential delivery mechanism.

### Storing Passwords Safely

Never store plaintext passwords or use reversible encryption for passwords. Use an adaptive password hashing algorithm such as bcrypt, Argon2, or PBKDF2 via a `PasswordEncoder` appropriate for the platform and operational policy.

Upon registration or password change, the application calls `passwordEncoder.encode(rawPassword)` and stores only the hash. Upon login, the provider uses `matches(rawPassword, storedHash)` to verify. Never compare password strings manually and never log passwords or hashes. Maintain a hash upgrade policy when algorithms or cost parameters change.

Hash generation example:

```java
String passwordHash = passwordEncoder.encode(request.password());
accountRepository.save(Account.register(request.email(), passwordHash));
```

Raw passwords should exist only for the brief scope needed to authenticate or hash. After authentication, sensitive credentials should be cleared from the `Authentication` object where supported by the framework; do not place them in the principal or user context.

## Principal and SecurityContext

After successful authentication, Spring Security represents identity via `Authentication`. This object typically contains:

- **Principal:** represents the authenticated user or subject, usually `UserDetails`, a custom principal, or username.
- **Authorities:** the set of permissions/authorities granted to the subject in the authentication context.
- **Credentials:** information used to authenticate; usually erased after successful authentication.
- **Authenticated flag:** indicates whether authentication succeeded.

`SecurityContext` holds the current `Authentication`. `SecurityContextHolder` allows the framework and application code to access that context in the processing flow. In Spring MVC applications, the filter chain manages loading and clearing the context per request lifecycle; never store `Authentication` in a field of a Controller or singleton service.

### Using a Minimal Custom Principal

The principal should provide only the information needed by the application, such as internal ID, username, and authorities. Do not place an entire ORM entity or unnecessary personal data into the principal.

```java
public record AppPrincipal(
        UserId userId,
        String username,
        Set<String> authorities) {
}
```

In practice, a custom principal may implement `UserDetails` or be produced by a dedicated `AuthenticationProvider`. The example above merely illustrates the data the application wants to read after authentication; mapping from stored account records to a principal belongs in the authentication adapter.

## Passing Identity from Controller into Use Cases

The Controller can receive the principal via `@AuthenticationPrincipal` or `Principal`, then extract the internal identifier to pass explicitly into the application service.

```java
@Controller
@RequestMapping("/tasks")
public class TaskController {
    private final CompleteTaskUseCase completeTask;

    public TaskController(CompleteTaskUseCase completeTask) {
        this.completeTask = completeTask;
    }

    @PostMapping("/{id}/complete")
    public String complete(
            @PathVariable long id,
            @AuthenticationPrincipal AppPrincipal principal,
            RedirectAttributes redirectAttributes) {

        completeTask.handle(new CompleteTaskCommand(
                new TaskId(id), principal.userId()));

        redirectAttributes.addFlashAttribute(
                "message", "Task completed");
        return "redirect:/tasks/" + id;
    }
}
```

The command explicitly represents who requested the action:

```java
public record CompleteTaskCommand(
        TaskId taskId,
        UserId actorId) {
}
```

The application service loads the resource and checks authorization against trusted data:

```java
@Service
public class CompleteTaskService implements CompleteTaskUseCase {
    private final TaskRepository taskRepository;
    private final TaskAccessPolicy accessPolicy;

    public CompleteTaskService(
            TaskRepository taskRepository,
            TaskAccessPolicy accessPolicy) {
        this.taskRepository = taskRepository;
        this.accessPolicy = accessPolicy;
    }

    @Override
    @Transactional
    public void handle(CompleteTaskCommand command) {
        Task task = taskRepository.findById(command.taskId())
                .orElseThrow(TaskNotFoundException::new);

        accessPolicy.ensureCanComplete(command.actorId(), task);
        task.complete();
        taskRepository.save(task);
    }
}
```

The Controller turns the authenticated identity into `actorId`; the service checks authorization on the exact task; the Model enforces state transitions via `task.complete()`. Having permission to complete and the state allowing completion are two separate conditions. Both must be verified on the server.

### Why Pass an Explicit ID or Actor Context?

Passing `UserId` or a small `ActorContext` via the command offers several benefits:

- the use case clearly shows it needs to know who the actor is;
- unit tests can construct a specific actor without setting up `SecurityContextHolder`;
- business logic does not depend on Spring Security, the Servlet API, or HTTP sessions;
- the same use case can be invoked from a REST Controller, message consumer, or background job;
- auditing can record the actor under a clear contract.

If multiple use cases need the same set of fields, define an immutable type:

```java
public record ActorContext(
        UserId userId,
        TenantId tenantId,
        Set<String> authorities,
        String correlationId) {
}
```

Include only genuinely needed fields in `ActorContext`. Never pass access tokens, passwords, cookies, or the full `Authentication` down to the domain model. Authorities may assist decisions in the application layer, while resource-level rules still need to be checked against current state and trusted policy.

## Accessing SecurityContext Directly vs. Passing Context

Spring allows reading authentication from `SecurityContextHolder`:

```java
Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();
```

This can be appropriate in adapters or components tightly integrated with Spring Security. However, if entities or domain services call `SecurityContextHolder` directly, business logic becomes coupled to the framework and harder to run in tests, background jobs, or other entry points.

Prefer:

- using `@AuthenticationPrincipal` or `Principal` in the Controller;
- converting the principal to a `UserId` or `ActorContext`;
- passing the context through commands or use-case parameters;
- keeping Spring Security APIs at the web/security adapter boundary.

If the application has many Controllers and needs an abstraction for obtaining the current user, you can define a port like `CurrentActorProvider` in the application layer with its implementation in the web adapter. Still, avoid hiding the identity dependency when the use case explicitly needs to know the actor; explicit parameters are generally clearer and easier to test.

## Session-Based vs. Token-Based Authentication

These two common approaches have different context lifecycles.

| Criterion | Session-based | Bearer token / JWT |
|---|---|---|
| What does the client send? | Cookie containing session identifier | Token in `Authorization: Bearer ...` or specified header |
| Authentication state | Typically stored server-side in a session/security context repository | Token verified on each request; context constructed for that request |
| Revocation | Session can be invalidated server-side | Issued JWTs are hard to revoke immediately without a denylist or extra state checks |
| Best suited for | Server-rendered web apps, session login | APIs, mobile clients, OAuth2/OIDC service-to-service |
| Key concerns | Cookies, session fixation, CSRF, timeouts | Signature, issuer, audience, expiration, key rotation, replay, and token storage |

### Session-Based Authentication

After successful login, the server creates or rotates a session and sends a cookie containing the session ID to the browser. On subsequent requests, the browser sends the cookie; the server looks up the session and restores the corresponding `SecurityContext`.

Session cookies should have appropriate attributes like `Secure`, `HttpOnly`, and `SameSite` matching the deployment model. `Secure` restricts the cookie to HTTPS; `HttpOnly` prevents JavaScript from reading the cookie directly; `SameSite` helps control certain cross-site requests. These attributes do not replace CSRF tokens when state-changing requests must be protected.

After login, protect the session from session fixation using proper session ID rotation; on logout, invalidate the session and clear the cookie as configured. Set expiration times according to risk and usage needs to avoid sessions living indefinitely.

### Bearer Tokens and JWTs

For APIs acting as an OAuth2 Resource Server, the client sends an access token in the `Authorization` header. The server verifies the token and builds an `Authentication` for the request. If the token is a JWT, verification must check the signature with a trusted key along with key claims such as issuer, audience, expiration, and not-before per policy.

Never merely decode a JWT and trust its payload. The signature must be verified; algorithms and keys must be securely configured. JWTs are normally Base64URL-encoded rather than encrypted by default, so never put passwords, secrets, or unnecessary personal data in claims.

With Spring Security, configure a resource server instead of writing custom token verification filters:

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                    .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
            .build();
}
```

The example requires configuring an appropriate `JwtDecoder` or issuer/JWK and may need a dedicated `SecurityFilterChain` for the API. Do not copy this configuration mechanically into a session-based app; CSRF, CORS, and token storage depend on where the client keeps credentials. JWTs stored in cookies are still exposed to CSRF because the browser sends cookies automatically.

## Propagating Context Across Multiple Requests

In web applications, requests are generally independent. A session or token lets the server recognize the same subject on the next request, but it does not mean entire Java objects from a previous request remain around.

Each request must:

1. verify the cookie or token;
2. create/restore `Authentication` and `SecurityContext`;
3. check endpoint access permissions;
4. in the Controller, extract the principal and build a command/query with the appropriate actor;
5. in the application service, load the latest state and check resource permissions;
6. after handling, let the framework clear the context per request lifecycle.

Do not cache user permissions in a singleton field and reuse them across requests. Permissions can change; resource ownership or access can be transferred or revoked between two requests. Load or check permissions at the time the action is executed when needed.

## Propagating Context to Asynchronous Tasks

`SecurityContextHolder` binds context to the executing thread by default. When using `@Async`, custom executors, or message queues, work may run on a different thread and will not automatically inherit the same context as synchronous code.

Distinguish two needs:

- **Continuing security checks within a short internal task:** Spring Security provides mechanisms such as `DelegatingSecurityContextExecutor` or equivalent executors to propagate context in a controlled way.
- **Recording who initiated a background job:** store `actorId`, use case code, and correlation ID as job data; the worker explicitly determines whether it runs under user identity or system identity.

For example, when a user requests report generation, the app can store `requestedBy=UserId` with the job. The worker does not need to hold the user's raw access token or session. When the worker performs privileged actions, establish the policy: whether permissions are evaluated at request time or execution time, and which service identity the worker uses.

Do not pass full `Authentication` objects or tokens through a message broker without a clear need and protection policy. Tokens can expire, be revoked, or contain sensitive data. For scheduled tasks, use a least-privilege system identity rather than impersonating an arbitrary user.

### Do Not Store User Context in Singleton Fields

Spring services are typically singletons. The following code is unsafe:

```java
@Service
public class UnsafeTaskService {
    private UserId currentActor;

    public void complete(TaskId taskId, UserId actorId) {
        currentActor = actorId;
        // A concurrent request could overwrite currentActor.
        // Subsequent steps might use the wrong actor.
    }
}
```

Pass the actor via parameters or commands:

```java
@Service
public class TaskService {
    public void complete(TaskId taskId, UserId actorId) {
        // Each invocation uses the actor for this specific use case.
    }
}
```

Do not roll your own `ThreadLocal` to store identity without cleanup logic. If threads are reused in a thread pool and context is not cleared in time, data from an earlier request can leak into a later request.

## Tenant and Organization Context

In multi-tenant systems, user context may include `TenantId` or an organization ID. However, never trust a header such as `X-Tenant-ID` solely because the client sent it. If a user can choose an active tenant, the server must verify the user is actually a member and has permissions within that tenant.

A safe workflow is typically:

1. authenticate the user from session or token;
2. read the requested tenant from the route/header if the contract allows selection;
3. verify membership and tenant access rights from a trusted data source;
4. build `ActorContext` with the verified `UserId` and `TenantId`;
5. scope all data queries and mutations to the appropriate tenant.

Do not filter tenants only in the View. Repositories/queries must enforce tenant boundaries to prevent cross-tenant access. If `tenantId` is a claim in a token, you still need to verify the token, issuer/audience, and tenant selection policy; stale claims might not reflect recently revoked memberships.

## Authentication vs. Authorization Errors

Responses should distinguish unauthenticated users from authenticated users lacking permissions:

| Situation | Typical HTTP/API | Typical Web Form |
|---|---|---|
| Not logged in or invalid token | `401 Unauthorized` | Redirect to login page or show login error |
| Logged in but lacking permission | `403 Forbidden` | Access denied page |
| Resource does not exist | `404 Not Found` | Not found page; sometimes resource-hiding policies also return 404 |
| Incorrect login credentials | Typically avoid revealing whether the username exists | Generic message to prevent account enumeration |

For bearer-token APIs, `401` usually includes an appropriate `WWW-Authenticate` challenge. For form login, the framework may redirect to the login page instead of returning JSON. Avoid revealing overly specific reasons like "this email exists but the password is wrong" if that aids account enumeration.

## Related Safeguards

Authentication is only one part of MVC security. Combine it with:

- **CSRF:** with cookies/sessions, protect state-changing requests using tokens or equivalent mechanisms. Do not treat `SameSite` as the sole defense for every system.
- **CORS:** configure allowed origins, methods, and headers for browser clients. CORS is neither an authentication nor an authorization mechanism.
- **Session fixation:** rotate session IDs after login or privilege escalation using framework mechanisms.
- **Cookies:** use HTTPS and appropriate `Secure`, `HttpOnly`, and `SameSite` attributes.
- **MFA:** require an additional factor for high-risk accounts or actions when policy demands.
- **Rate limiting:** throttle login attempts and sensitive endpoints; avoid account lockouts easily abused for denial of service.
- **Audit:** record actor, action, resource, outcome, and timestamp per policy; never log passwords, session IDs, bearer tokens, or secrets.
- **Logout and revocation:** invalidate sessions; for tokens, apply short lifetimes, rotation, and revocation strategies suited to the risk level.

## Testing Authentication and User Context

Tests should verify that identity is constructed accurately, propagated properly, and cannot be forged.

### Endpoint Tests

- unauthenticated requests are blocked at endpoints requiring authentication;
- requests with a valid principal reach the Controller;
- insufficient authorities are rejected;
- roles/authorities map properly;
- public endpoints remain accessible as configured.

Spring Security Test supports `@WithMockUser` for testing permissions with a mocked user:

```java
@Test
@WithMockUser(username = "alice", roles = "ADMIN")
void adminCanOpenAdminPage() throws Exception {
    mockMvc.perform(get("/admin"))
            .andExpect(status().isOk());
}
```

With a custom principal, you can use `@WithUserDetails` if the test context configures a `UserDetailsService`, or inject an appropriate `Authentication` into the test request. `@WithMockUser` creates a standard `UserDetails` principal by default, so it does not automatically produce a custom `AppPrincipal`.

### Testing Actor Propagation to Use Cases

When the Controller receives a principal, verify the command is constructed with the exact `UserId` from the principal. Sending an extra fake `userId` in the body or query must not alter the actor. This verifies identity comes from the security context rather than client-declared data.

### Testing Resource Authorization

- user A cannot view or edit resources belonging solely to user B unless policy allows;
- a user with a general role but no tenant membership cannot access that tenant;
- revoked permissions take effect under the active checking policy;
- invalid business states are still rejected even if the user is authorized to call the endpoint.

### Testing Sessions, Tokens, and Background Jobs

- expired or logged-out sessions are no longer accepted;
- tokens with invalid signatures, wrong issuer/audience, or expiration are rejected;
- concurrent requests do not mix up actor contexts;
- async tasks receive the correct actor or system identity as designed;
- workers do not depend on an expired session or token from the originating request.

Do not check status codes alone. For state-changing operations, re-read persisted state to ensure a user cannot overwrite owner, tenant, role, or sensitive status by forging request payloads.

## Common Mistakes

- **Trusting `userId` from the request:** clients can impersonate others. Extract identity from the verified principal.
- **Confusing authentication with authorization:** logging in successfully does not grant access to every resource. Check permissions at both endpoints and objects.
- **Using username as a business identifier:** usernames can change or lack uniqueness across tenants. Use stable internal IDs.
- **Putting Spring Security into the domain model:** entities become tied to `SecurityContextHolder` and hard to reuse. Pass the actor explicitly through use cases.
- **Storing actor in a singleton field:** concurrent requests can overwrite context. Use immutable parameters/commands.
- **Putting the entire User entity into the principal:** increases sensitive data exposure, introduces stale state, and couples to persistence. Use a minimal principal.
- **Decoding a JWT and trusting claims directly:** the payload has not had its signature or issuer verified. Use a properly configured resource server or library.
- **Sending raw tokens into a queue:** tokens can expire or leak. Pass actor ID plus minimal metadata, and use a service identity when appropriate.
- **Relying on CORS to protect APIs:** CORS is only a browser policy. Authentication and authorization are still required.
- **Disabling CSRF for all endpoints:** can open forged requests when the browser sends credentials automatically. Choose settings based on actual authentication mechanisms.
- **Logging tokens/sessions:** exposes credentials allowing session hijacking. Log only correlation IDs and sanitized metadata.

## Process for Designing User Context for a Use Case

When adding a feature that needs to know the actor, follow these steps:

1. **Identify the authentication mechanism:** session, OAuth2/OIDC bearer token, or another appropriate method.
2. **Define a minimal principal:** stable ID, authorities, and tenant context if genuinely needed.
3. **Protect endpoints:** specify public routes, authenticated routes, and required authorities.
4. **Extract actor at the boundary:** the Controller gets the principal from the framework; never take identity from forms or queries.
5. **Pass actor into the use case:** use `UserId` or an immutable `ActorContext` in the command.
6. **Check resource permissions:** the application service/policy loads data and verifies whether the actor may perform the action.
7. **Protect domain rules:** the Model checks state and invariants before mutating.
8. **Define context lifecycle:** request, session, or async job; specify propagation and cleanup rules.
9. **Write safe audit logs:** record actor and necessary action without logging credentials.
10. **Test forgery and cross-access:** swap IDs, tenants, and roles in requests and verify they cannot bypass protections.

## Self-Review Questions

When reviewing authentication and context propagation flows, ask:

1. Which session or token verifies identity?
2. Does the principal contain just the needed data and no credentials?
3. Does the Controller read the actor from the security context or from client-supplied data?
4. Does the use case receive the actor explicitly for authorization and auditing?
5. Is endpoint authorization distinguished from resource authorization?
6. Is tenant context verified against trusted membership?
7. Is context ever stored in a singleton field or passed across threads without control?
8. Are sessions, tokens, CSRF, logout, and revocation handled consistently with the chosen authentication mechanism?
9. Do tests cover forged actor requests and cross-resource access?

In MVC, the security mechanism authenticates the request before the Controller executes; the Controller extracts the authenticated principal and passes the actor's identifier into the use case; the application service enforces resource permissions; and the Model protects state rules. When user context is passed explicitly with clear scope, the application avoids relying on client data for security, improves testability, and keeps identity consistent across interaction channels.
