# Spring Security Recovery Boundary

## 1. Recovery May Be Public at the HTTP Layer, Yet Authorization Must Still Be Enforced

Users who have lost their password, MFA, passkey, or device typically cannot log in through the normal flow. Therefore, some recovery endpoints must accept requests from unauthenticated users.

This creates a boundary that is easy to misunderstand:

> Allowing a request to enter the recovery flow does not mean allowing that request to modify the account.

Spring Security controls requests and the application's authentication state. The account recovery domain must control proof, purpose, grant scope, single-use tokens, abuse prevention, and the consequences of replacing credentials.

If you configure `permitAll()` and then have the controller update the password based solely on an account ID from the request, the system has opened the door to unauthorized credential replacement. Conversely, if every recovery endpoint requires `authenticated()`, users who genuinely lost their authentication method may not be able to start recovery.

This lesson explains how to place the boundary between these two concerns in a **Spring Security Servlet** application, using the DSL and reference documentation from the **6.5** release line. The examples do not specify the dependency version used in a particular repository and are not a complete recovery implementation. When using a different release line, verify the corresponding APIs, matchers, and default behaviors.

## 2. Four Privilege States That Must Not Be Mixed

This can be modeled as follows:

~~~mermaid
flowchart LR
    A[Unauthenticated] --> B[Proving recovery conditions]
    B --> C[Scoped recovery privilege]
    C --> D[Permitted change and post-change controls]
    D --> E[Standard sign-in mechanism]
    E --> F[Application session and authorities]
~~~

Each step has a distinct meaning:

| State | What is known | What is not automatically granted |
|---|---|---|
| Unauthenticated | A request wants to initiate recovery | Permission to replace credentials |
| Proving | An attempt exists and is collecting proof | Permission to access account data |
| Has recovery grant | A specific operation has been conditionally authorized | A full application session |
| Change completed | A credential or authenticator has been processed according to policy | All sensitive permissions without re-authentication |
| Standard sign-in | Has passed the authentication mechanism applied to the application | Permissions beyond the account's authorization |

A password reset token must not automatically turn into `ROLE_USER`. Verifying one challenge also does not automatically authorize replacing MFA, adding a passkey, and changing the email address.

If the application needs a post-recovery flow with temporary limited privileges, explicitly define the scope, lifetime, and allowed actions. Do not use a "partially logged-in" state where every endpoint only checks `authenticated()`.

## 3. What Does Spring Security Do, and What Does the Recovery Service Do?

### 3.1. Boundary of Responsibilities

| Component | Typical Responsibility |
|---|---|
| Servlet container and filter chain | Receives requests, applies filters |
| Spring Security | Selects the chain, applies configured request controls, CSRF, authentication, and authorization |
| Recovery application service | Orchestrates attempts, policy, verifiers, and recovery operations |
| Authoritative state store | Enforces version checks, expiration, token consumption, and atomic updates |
| Credential/authenticator service | Executes the exact type of authorized change |
| Session/token control plane | Enforces post-recovery revocation or privilege restrictions |
| Notification and audit | Records events, sends notifications, and provides appropriate operational telemetry |

Spring Security can provide extension points for integration, but it cannot infer the product's recovery policy from a URL alone.

For example, `PasswordEncoder` handles transforming and verifying passwords in an appropriate storage format. It does not verify which account the caller is authorized to set a password for, does not prevent recovery token replay, and does not automatically revoke all sessions.

### 3.2. The Filter Chain Is the Entry Gate, Not the Entire Business Decision

According to [Spring Security Servlet Architecture](https://docs.spring.io/spring-security/reference/6.5/servlet/architecture.html), requests are processed through the filter mechanism, with `FilterChainProxy` selecting the matching `SecurityFilterChain`. Filter order and configuration determine which controls actually run.

For recovery, two separate questions must be answered:

1. Is this request allowed to reach the endpoint?
2. Is the holder of this proof/grant allowed to perform the specific operation?

The first question can be answered by URL authorization. The second requires authoritative domain checks and cannot be inferred from the request having passed through the chain.

## 4. Choose the Right Chain Before Choosing Rules

### 4.1. Two Levels of Matchers

In Java configuration:

- `securityMatcher(...)` restricts which requests a chain can handle.
- `requestMatchers(...)` inside `authorizeHttpRequests` selects authorization rules within that chain.

Once a higher-priority chain matches, the request does not continue through every other chain to accumulate policies. A rule in a later chain might never apply to that request.

The [Java Configuration](https://docs.spring.io/spring-security/reference/6.5/servlet/configuration/java.html#_choosing_securitymatcher_or_requestmatchers) documentation explains the two matcher levels and notes that a request matching no chain will not be protected by Spring Security. Therefore, a chain covering the rest of the application is necessary.

### 4.2. `anyRequest()` Only Applies Within the Current Chain

For example, if a chain only matches `/account-recovery/**`, then `anyRequest().denyAll()` inside it only blocks remaining requests within that chain's scope.

It does not block the entire application. Conversely, a catch-all chain with too high a precedence can intercept recovery requests before the dedicated chain has a chance to handle them.

For sensitive endpoints, specify both HTTP method and path. Permitting POST to complete recovery does not mean permitting GET, PUT, or every route added later under the same namespace.

### 4.3. Verify Paths Against Deployment Reality

Context path, servlet path, proxy rewrites, and multiple servlets can cause matching to behave differently from what a developer assumes.

Do not assume a controller annotation and a matcher string necessarily refer to the same URL behind every proxy layer. The boundary must be verified against actual requests and the deployment environment configuration.

Administrative or support routes must not accidentally fall under a broad public wildcard such as `/account-recovery/**` without an explicit blocking rule.

## 5. `permitAll()` Is Different from Bypassing Spring Security

### 5.1. `permitAll()` Only Solves Authorization at the HTTP Gate

A permitted request can still be rejected by other controls, such as CSRF. It also still traverses the filters configured in the chain.

According to [Authorize HttpServletRequests](https://docs.spring.io/spring-security/reference/6.5/servlet/authorization/authorize-http-requests.html), authorization rules are evaluated in order, and `permitAll` allows access to an endpoint without requiring an authority at that rule.

In recovery, the proper usage is:

~~~text
HTTP layer:
    Allow calling the recovery initiation/completion endpoints.

Domain layer:
    Modify the account only if the proof, grant, and state are all valid.
~~~

The label "public endpoint" does not turn the operation inside into an unverified operation.

### 5.2. Do Not Use `web.ignoring()` to Fix Recovery Errors

Bypassing the recovery namespace at the web security level can also skip protective filters the application relies on. It is not equivalent to permitting specific required endpoints inside the chain.

If you encounter a 403, determine whether it comes from CSRF, authorization, or a domain check. Pulling the entire namespace out of Spring Security only removes controls without addressing the root cause.

Similarly, adding `permitAll()` will not automatically fix a custom filter that still enforces login tokens on every path. That filter's scope and ordering must be adjusted according to the design.

## 6. A Boundary-Separating Configuration for Browser Recovery

Suppose an application uses the same origin, with recovery endpoints as follows:

| Endpoint | Role |
|---|---|
| GET `/account-recovery/csrf` | Issues CSRF data for unauthenticated clients |
| POST `/account-recovery/requests` | Accepts requests to initiate recovery |
| POST `/account-recovery/password/complete` | Receives proof/grant and the new password |
| Other recovery routes | Denied until explicitly designed |

The illustrative design chooses to:

- Keep CSRF enabled for browser flows.
- Not load/save application authentication via session in the recovery chain.
- Not turn recovery into form login or HTTP Basic.
- Not store recovery requests as saved requests to be replayed after login.
- Place another chain to cover the rest of the application.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.context.NullSecurityContextRepository;

@Configuration
@EnableWebSecurity
public class RecoveryBoundaryConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain recoveryChain(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/account-recovery/**")
            .securityContext(context -> context
                .securityContextRepository(
                    new NullSecurityContextRepository()
                )
            )
            .requestCache(cache -> cache.disable())
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(
                    HttpMethod.GET,
                    "/account-recovery/csrf"
                ).permitAll()
                .requestMatchers(
                    HttpMethod.POST,
                    "/account-recovery/requests",
                    "/account-recovery/password/complete"
                ).permitAll()
                .anyRequest().denyAll()
            )
            .csrf(Customizer.withDefaults())
            .formLogin(AbstractHttpConfigurer::disable)
            .httpBasic(AbstractHttpConfigurer::disable)
            .logout(AbstractHttpConfigurer::disable);

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain applicationChain(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/error").permitAll()
                .anyRequest().authenticated()
            )
            .csrf(Customizer.withDefaults())
            .formLogin(form -> form.permitAll());

        return http.build();
    }
}
~~~

This is the boundary configuration; it assumes standard login is configured in the application. No demo accounts, recovery providers, or MFA policies are automatically created by this snippet.

### 6.1. Why Use `NullSecurityContextRepository`?

This repository does not persist authentication for subsequent requests. In the configuration above, recovery is designed as a flow using dedicated proof, rather than treating an old application session as implicit proof.

How repositories work is described in [Persisting Authentication](https://docs.spring.io/spring-security/reference/6.5/servlet/authentication/persistence.html). Where the context is stored must be distinguished from where recovery proof is verified.

This choice does not mean:

- Every application must split chains in this exact way.
- Existing application sessions have been revoked.
- No component can still create an `HttpSession`.
- Downstream code cannot write authentication through another mechanism.

In particular, the default CSRF repository may use the session. **Not persisting authentication across sessions** and **not using a session for any purpose** are two different things.

If policy requires leveraging an active authenticator for re-authentication, there should be a flow explicitly designed for that case. For example, separate anonymous recovery from authenticated credential management rather than quietly reading an old session inside the service.

### 6.2. Why Disable Request Cache on the Recovery Chain?

A saved request is appropriate for flows where a user accesses a protected page and then signs in. For recovery, subsequent sign-in must not accidentally replay a request containing sensitive information or conflate a recovery target with an application destination.

Disabling the request cache on the recovery chain does not disable caching in every component, nor does it replace `Cache-Control` on responses. The two mechanisms serve different purposes.

### 6.3. This Chain Does Not Automatically Cover All Entry Points

If GraphQL, RPC, message consumers, or internal services perform the same credential replacement operation, they must also invoke the appropriate authorization logic.

Likewise, filters registered directly with the servlet container may run outside the expectations of the two chains above. You must understand the actual runtime configuration, not just look at two `SecurityFilterChain` beans.

## 7. Keep CSRF Properly Configured for Browser Flows

### 7.1. Anonymous Does Not Mean No CSRF

CSRF involves the browser automatically sending ambient context such as cookies when triggered by another site. An unauthenticated user may still have a session used for CSRF or recovery state.

Therefore, do not conclude that a `permitAll` endpoint does not need CSRF. Also do not disable CSRF globally simply because a recovery token is passed in JSON.

A recovery token is domain proof; a CSRF token is a request origin/context control per the application's design. Some bearer-only APIs require a different model, but that must be evaluated based on the actual credential transport mechanism.

[Spring Security CSRF](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/csrf.html) describes default protection for unsafe methods and how a client obtains a token via an endpoint prior to authentication.

### 7.2. Endpoint to Obtain the CSRF Token

A small controller for the configuration above:

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/account-recovery")
public class RecoveryCsrfController {

    @GetMapping("/csrf")
    public ResponseEntity<CsrfView> csrf(CsrfToken token) {
        CsrfView view = new CsrfView(
            token.getHeaderName(),
            token.getParameterName(),
            token.getToken()
        );

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(view);
    }

    public record CsrfView(
        String headerName,
        String parameterName,
        String token
    ) {
    }
}
~~~

The client must retain the corresponding cookie and send the token under the returned header name. With the default CSRF handling in the reference release line, use the token provided by the endpoint instead of assuming a cookie can be read and sent back under all configurations.

~~~javascript
const csrfResponse = await fetch("/account-recovery/csrf", {
  credentials: "same-origin",
  cache: "no-store"
});

if (!csrfResponse.ok) {
  throw new Error("Unable to prepare recovery request");
}

const csrf = await csrfResponse.json();

const response = await fetch(
  "/account-recovery/password/complete",
  {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      [csrf.headerName]: csrf.token
    },
    body: JSON.stringify({
      token: recoveryTokenFromSafeInput,
      newPassword: passwordFromForm
    })
  }
);
~~~

The final variables represent values from a properly designed UI flow, not hardcoded strings. Do not log them to the console, analytics, or error reports.

Do not allow an arbitrary origin with credentials to read the CSRF endpoint. In cross-origin deployments, CORS, cookies, trusted origins, and CSRF must be designed as a unified system.

### 7.3. CORS, SameSite, and CSRF Do Not Replace Each Other

CORS controls certain browser cross-origin interactions; it is not a recovery verifier. SameSite is a cookie attribute that helps mitigate certain attack paths; it does not by itself eliminate all unwanted request sources.

If a recovery cookie is used, the browser automatically attaches that cookie under the configured conditions. CSRF must be re-evaluated even when authentication is not stored in a session.

GET requests must not consume tokens or update credentials. Email scanners, browser prefetchers, and proxies can open links. A landing page may serve the presentation step, while state-changing actions require appropriate requests and verification.

## 8. The Controller Only Dispatches a Clearly Scoped Command

A password recovery completion controller can invoke an application service:

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/account-recovery")
public class CompletePasswordRecoveryController {

    private final TrustedRecoveryTenantResolver tenantResolver;
    private final CompletePasswordRecoveryService recoveryService;

    public CompletePasswordRecoveryController(
            TrustedRecoveryTenantResolver tenantResolver,
            CompletePasswordRecoveryService recoveryService) {
        this.tenantResolver = tenantResolver;
        this.recoveryService = recoveryService;
    }

    @PostMapping("/password/complete")
    public ResponseEntity<Void> complete(
            HttpServletRequest request,
            @Valid @RequestBody CompletePasswordBody body) {

        var tenant = tenantResolver.resolveForRecovery(request);

        recoveryService.complete(
            tenant,
            body.token(),
            body.newPassword()
        );

        return ResponseEntity.noContent()
            .cacheControl(CacheControl.noStore())
            .build();
    }

    public record CompletePasswordBody(
        @NotBlank
        @JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
        String token,

        @NotBlank
        @JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
        String newPassword
    ) {
        @Override
        public String toString() {
            return "CompletePasswordBody[REDACTED]";
        }
    }
}
~~~

`TrustedRecoveryTenantResolver` and `CompletePasswordRecoveryService` are domain components that must be implemented; this snippet only illustrates the controller boundary. Bean Validation, JSON, and Spring MVC must be configured in the application using the example.

Points to preserve:

- Do not accept an account ID and trust that the caller is authorized for that account.
- Do not pick the subject from a session unrelated to the grant.
- Do not set `SecurityContextHolder` simply because the service returned successfully.
- Do not echo the token or password back in the response.
- Do not use `@NotBlank` as a substitute for token verification and password policy checks.

The record containing secrets overrides `toString` to prevent a common leak path. `WRITE_ONLY` prevents Jackson from serializing these properties into JSON under the corresponding configuration, but it does not prevent HTTP body loggers, APM agents, or debuggers from capturing them.

The application still needs to enforce request size limits and field length limits according to a valid profile, and control logging across all layers.

### 8.1. Tenant Must Be Resolved from Grounded Context

The resolver must rely on the application's tenant model: verified host, mapped route with trusted configuration, or an equivalent mechanism.

A client-supplied `X-Tenant-ID` header does not by itself prove scope. When looking up the token and attempt, the service must still verify that they belong to the right tenant and subject.

If the same browser holds a session for account A while a valid token belongs to account B, the operation must follow policy and the verified proof's subject, never silently mixing the two identities.

### 8.2. The Initiation Endpoint Needs an Appropriate Public Response

POST requests may accept an account hint and return a generic message according to policy. The backend still needs to handle rate limiting, ambiguous identities, method selection, and risk.

An "accepted" response must not be interpreted as a grant having been issued. Do not rely on the HTTP status of the initiation step to treat the caller as the account owner.
