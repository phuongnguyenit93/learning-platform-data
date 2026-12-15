# SecurityContext After Account Recovery

## 1. What Authentication State Should Successful Recovery Lead To?

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, letting a user reset a password, replace MFA, or re-register a passkey solves only part of regaining account control. The system must also decide which sessions may continue to be used, which proofs are now invalid, and who the next request is recognized as.

Consider a user who loses their phone and recovers their account from a public laptop. Before recovery, the browser might hold an anonymous session, a session belonging to that same user, or even a session belonging to someone else. Meanwhile, the lost phone still holds a refresh token; an attacker's browser still holds an authenticated session. Merely updating the password and returning a success message does not address any of those states.

`SecurityContext` is the junction between verification outcomes and Spring Security's authorization mechanism. This lesson focuses on how to handle that junction in a Servlet application: clearing the current context, preventing old contexts from being restored, establishing a new context when eligible, and coordinating revocation of remaining sessions.

After this lesson, you should be able to explain and design four things:

- What operations a recovery proof authorizes, and whether it is sufficient for sign-in.
- Where the current request's context and subsequent requests' authentication state are managed.
- Through what mechanism old sessions and tokens are rejected when credentials change.
- How a new request receives only the authorities matching the authentication factors actually completed.

The Java examples use the Servlet model with `jakarta.servlet` and the explicit-save integration approach described in Spring Security 6.5 documentation. These are integration-boundary examples, not a complete recovery application. Components such as token verification, credential storage, MFA, and token revocation must be implemented by the application according to its policy.

## 2. Separate Four Kinds of State Before Writing Code

### 2.1. The Context Currently Used in the Request

`SecurityContextHolder` provides the `SecurityContext`; the context holds an `Authentication`, and the authentication carries the principal and authorities. In typical Servlet configurations, the holder is bound to the processing thread. When an authentication is placed here, downstream code may use it for authorization decisions. Assigning the context is therefore a privilege-granting action, not merely updating display data. See [Spring Security Servlet Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html).

For example, a service enforcing permission checks observes the context established prior to calling that service. If a recovery controller grants `ROLE_USER` merely because an email code was received, any check requiring only that role may allow the recovering user to access business resources.

### 2.2. The Source for Restoring Context on the Next Request

The context in the holder is not the session database. `SecurityContextRepository` is responsible for saving and restoring the context according to the chosen mechanism. In applications using HTTP sessions, the repository usually associates the context with the session; a subsequent request can reload authentication from it.

An important consequence: clearing the current holder does not prove the next request will be anonymous. If the persisted copy still exists, the next request can reload it. The converse is also true: setting a new context in the holder does not prove the next request is logged in. When the mechanism requires explicit save, the application must save the context if it wants it persisted across requests. See [Persisting Authentication, Spring Security 6.5](https://docs.spring.io/spring-security/reference/6.5/servlet/authentication/persistence.html).

### 2.3. Durable Account Security State

An account also has a password hash, active credentials, lock status, MFA requirements, existing sessions, and an account security version. None of this data disappears when calling `SecurityContextHolder.clearContext()`.

A design may store an account's `securityVersion`. A session or token issued at version 12 is accepted only while the current version remains 12. After recovery, incrementing it to 13 causes proofs from version 12 to be rejected wherever version checks are enforced. This is an application-designed mechanism; Spring Security does not automatically perform this comparison just because a field exists on the principal.

### 2.4. Recovery Transaction State

Recovery typically has states such as challenge sent, proof verified, awaiting credential replacement, awaiting new MFA enrollment, and completed. This is the state of the security business workflow.

Do not infer the entire workflow solely from whether an `Authentication` exists. Someone may have proven the right to reset a password without being eligible to transfer funds. Someone already logged in may also be required to re-authenticate before replacing a passkey.

| State Type | Example | Scope to Handle Post-Recovery |
|---|---|---|
| Current context | Authentication used by the in-flight request | Clear or replace in a controlled manner |
| Persisted context | Authentication bound to the HTTP session | Clear, invalidate, or save the new session |
| Account state | Credentials, MFA state, securityVersion | Update durably and use to block old proofs |
| Recovery transaction | Used challenge, next step, expiration | Finalize or transition to the right state |

## 3. Define Post-Recovery Policy Before Choosing APIs

### 3.1. Baseline Flow: Complete Recovery Then Sign In Again

For password reset flows, an easily controlled policy is to complete the change, revoke old access according to the chosen scope, clear the current browser's authentication state, and require sign-in through the normal mechanism. OWASP also recommends not automatically logging users in after a password reset to avoid increasing authentication and session management complexity. See [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

Signing in again has a specific meaning: the user uses currently valid credentials, completes MFA if required by the account, passes risk checks, and is issued a session under current policy. The recovery flow does not have to re-implement all of those behaviors inside a separate controller.

### 3.2. Restricted Continuation Flow

If a user is recovering MFA or a passkey, the application may need an intermediate step to register a new factor. That continuation privilege must be restricted to the verified recovery transaction: right account, right tenant, right purpose, within lifetime, and within usage count.

One option is to keep the business context anonymous while verifying continuation permission via a server-stored recovery grant. The factor registration endpoint checks this grant directly. Another option is to use a dedicated authentication for recovery, but every business area must check the corresponding assurance level and reject this authentication.

Do not treat `.authenticated()` as a strong enough barrier between recovery and full sign-in if the application itself constructs a recovery authentication with its authenticated flag set. That technical flag does not indicate whether MFA has been completed.

### 3.3. Flow Issuing a New Session After Recovery

A product may intentionally design a flow that issues a new session immediately after a recovery process that satisfies the full authentication policy. In that case, the design must prove full sign-in eligibility rather than treating a "reset succeeded" outcome as the sole proof.

For example, an administrative account requires two independent factors. An email code allows changing the password but does not necessarily satisfy the second requirement. If a lost passkey was the remaining factor, the account must go through the recovery and re-enrollment workflow per policy; never attach an "MFA complete" label to the new session merely to keep the UI flowing.

| Achieved Outcome | Appropriate Access Privilege State | Next Action |
|---|---|---|
| Challenge not yet verified | No account privileges | Continue verification with attempt limits |
| Authorized to replace password | Only permitted to perform the corresponding reset | Consume grant and update credential |
| Password changed, not yet signed in | Empty business context | Sign in with currently valid credentials |
| New MFA being enrolled | Only permitted to continue authorized enrollment | Prove possession and complete binding |
| All sign-in conditions satisfied | May create a new session | Apply session strategy and save context |
| Account suspended by risk policy | Do not issue business session | Route through appropriate remediation workflow |

## 4. Recommended Processing Flow and Commit Boundary

```mermaid
sequenceDiagram
    participant B as Browser
    participant C as Recovery controller
    participant R as Recovery service
    participant D as Security state store
    participant L as Browser state cleanup
    B->>C: POST complete with recovery proof
    C->>R: Complete verified transaction
    R->>D: Consume proof and update credential
    R->>D: Increment securityVersion, record revocation state
    D-->>R: Commit succeeded
    R-->>C: Committed outcome
    C->>L: Clear current context and session
    L-->>C: Local cleanup complete
    C-->>B: Require re-authentication
    B->>C: Sign in under current policy
```

The diagram depicts a design where credentials, recovery tokens, and the security version live in the same transactional domain. If they reside in separate systems, clearly define the authoritative state source governing access acceptance, retry mechanisms, and revocation propagation delay; disjoint network calls cannot be treated as a single atomic transaction.

A recovery completion service should be responsible for the following domain invariants:

1. Identify the target account from server-verified proof.
2. Check purpose, expiration, tenant, state, and proof usage conditions.
3. Prevent two requests from both successfully consuming the same proof using conditional updates or appropriate locking.
4. Persist the new credential and disable credentials within the decided recovery scope.
5. Update revocation state or version used to reject old proofs.
6. Record required durable security events without storing secrets in logs.

The controller handles request- and response-bound side effects after the service returns a committed result. If the controller method itself remains inside an uncommitted transaction, clearing the session and returning a "success" response before the database commits creates the wrong ordering.

Do not hold a database transaction open while sending emails, calling batches of devices, or waiting for session deletion across multiple nodes. An outbox record can be written inside the transaction to handle side effects. However, if session revocation relies solely on an asynchronous consumer, the design must acknowledge that delay window. Checking the security version on incoming requests can act as a barrier before physical cleanup finishes.

## 5. Why `clearContext()` Alone Is Not Enough

The following snippet only represents clearing the context bound to the current holder:

```java
SecurityContextHolder.clearContext();
```

It does not express revoking all account sessions, deleting refresh tokens, invalidating remember-me tokens, terminating sessions at an identity provider, or cancelling an in-flight request on another thread.

A real failure can unfold like this:

```text
Request 1 loads context C from session S.
Recovery completes and clears Request 1's holder.
Session S still retains the persisted context.
Request 2 sends S's cookie again.
The repository reloads context from S.
The user still has access.
```

On the other hand, merely calling `session.invalidate()` and continuing to run sensitive logic within the same request is also insufficient: running code may still observe the already-loaded authentication. Use a cleanup mechanism consistent with the application's repository and holder, and terminate the business processing flow after the recovery result.

`SecurityContextLogoutHandler` is the Spring Security component used to handle the request's context and HTTP session. In a custom endpoint that needs to terminate authentication state, it is an important integration point. Concerns like remember-me, CSRF, and account-wide revocation must still be coordinated according to the actual configuration. See [Handling Logouts](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html).

## 6. Integrating Cleanup into an HTTP Session Application

### 6.1. Share the Same Repository for Loading, Saving, and Clearing

The following example declares components for a session-backed Servlet application. This application does not use remember-me; if the real system uses remember-me, add the corresponding handler and revocation mechanism as described in section 10.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.authentication.logout.CompositeLogoutHandler;
import org.springframework.security.web.authentication.logout.LogoutHandler;
import org.springframework.security.web.authentication.logout.SecurityContextLogoutHandler;
import org.springframework.security.web.context.DelegatingSecurityContextRepository;
import org.springframework.security.web.context.HttpSessionSecurityContextRepository;
import org.springframework.security.web.context.RequestAttributeSecurityContextRepository;
import org.springframework.security.web.context.SecurityContextRepository;
import org.springframework.security.web.csrf.CsrfLogoutHandler;
import org.springframework.security.web.csrf.CsrfTokenRepository;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;

@Configuration
class RecoveryContextComponents {

    @Bean
    SecurityContextRepository securityContextRepository() {
        return new DelegatingSecurityContextRepository(
                new RequestAttributeSecurityContextRepository(),
                new HttpSessionSecurityContextRepository());
    }

    @Bean
    CsrfTokenRepository csrfTokenRepository() {
        return new HttpSessionCsrfTokenRepository();
    }

    @Bean
    LogoutHandler recoveryBrowserLogout(
            SecurityContextRepository contextRepository,
            CsrfTokenRepository csrfRepository) {

        SecurityContextLogoutHandler contextLogout =
                new SecurityContextLogoutHandler();
        contextLogout.setSecurityContextRepository(contextRepository);
        contextLogout.setInvalidateHttpSession(true);
        contextLogout.setClearAuthentication(true);

        return new CompositeLogoutHandler(
                new CsrfLogoutHandler(csrfRepository),
                contextLogout);
    }
}
```

In the existing `SecurityFilterChain`, use these exact repositories. The snippet below is configuration to merge into the application's chain, not a replacement chain that bypasses existing MFA or authorization rules:

```java
http.securityContext(context -> context
        .requireExplicitSave(true)
        .securityContextRepository(contextRepository));

http.csrf(csrf -> csrf
        .csrfTokenRepository(csrfRepository));
```

If the application uses a custom `SecurityContextHolderStrategy`, the handler and authentication components must use the corresponding strategy as well. With multiple chains, verify which chain catches recovery endpoints, login, and business resources. The mere existence of a repository bean does not mean every chain is using it.

The examples deliberately choose `HttpSessionCsrfTokenRepository`. Do not swap it for a cookie repository in one place while forgetting to update the rest of the configuration. The loading source, verification source, and cleanup target for the same type of state must match.

### 6.2. The Controller Only Executes the Post-Commit Branch

In the example below, `RecoveryApplicationService` is an application component, not a built-in Spring API. The `complete` contract requires verifying proof, processing security changes, and returning only after a successful commit. `RecoveryCommand` must be designed so it does not expose proofs or passwords in `toString()`, tracing, or request-body logging.

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.authentication.logout.LogoutHandler;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
final class RecoveryCompletionController {

    private final RecoveryApplicationService recoveryService;
    private final LogoutHandler recoveryBrowserLogout;

    RecoveryCompletionController(
            RecoveryApplicationService recoveryService,
            LogoutHandler recoveryBrowserLogout) {
        this.recoveryService = recoveryService;
        this.recoveryBrowserLogout = recoveryBrowserLogout;
    }

    @PostMapping("/recovery/complete")
    ResponseEntity<RecoveryCompletionView> complete(
            @RequestBody RecoveryCommand command,
            HttpServletRequest request,
            HttpServletResponse response) {

        // Verify the command and commit changes before returning.
        recoveryService.complete(command);

        Authentication browserAuthentication =
                SecurityContextHolder.getContext().getAuthentication();

        recoveryBrowserLogout.logout(
                request, response, browserAuthentication);

        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(new RecoveryCompletionView("SIGN_IN_REQUIRED"));
    }

    record RecoveryCompletionView(String nextAction) {
    }
}
```

The authentication retrieved in the controller is only used to clean up the current browser's state. The target account for recovery must be determined by the service from the proof and server-side state. Never pass `browserAuthentication.getName()` as the account to reset simply because the browser happens to be signed in.

If the browser is signed into account A while the proof belongs to account B, the system needs an explicit policy. The example above deliberately terminates the browser session after recovery and requires signing in again, even when that session belonged to A. The UI must inform the user of this behavior before confirmation; the system must never silently switch principal A to B. Account-wide access revocation still targets B based on verification results, not based on session A.

This is not a login endpoint. It does not create a new authentication, does not accept authorities from the client, and does not place recovery proof into a business session. In cookie-based applications, the endpoint still goes through appropriate CSRF protection. `permitAll` on a recovery endpoint does not replace proof verification inside the service.

## 7. When Should a New SecurityContext Be Created and Saved?

### 7.1. Setting the Holder and Saving to the Repository Are Two Different Things

When using `SecurityContextHolderFilter` with explicit save, the filter loads the context but does not automatically save every mutation a controller performs. Therefore, a custom authentication flow must explicitly determine when to call `saveContext` if it wants to create a session that persists across requests.

That does not mean every recovery controller needs `saveContext` to log the user in. The re-authentication branch in section 6 terminates the current context. A new-session branch only appears after the authentication mechanism returns an outcome satisfying the full policy.

### 7.2. Ordering for a Custom Login Mechanism

The following example illustrates the processing order in an application's post-authentication branch. Variables such as `fullLoginPolicy`, `sessionStrategy`, `authenticationManager`, `successHandler`, and `contextLogout` are components configured to match the chain. This snippet is not an endpoint accepting a client-submitted `Authentication` object.

```java
Authentication verified = authenticationManager.authenticate(loginRequest);

// Application policy: right subject, tenant, account status,
// current securityVersion, and all required factors.
fullLoginPolicy.requireCompleteAuthentication(verified);

// The strategy must be invoked explicitly for this custom mechanism.
sessionStrategy.onAuthentication(verified, request, response);

SecurityContext freshContext = SecurityContextHolder.createEmptyContext();
freshContext.setAuthentication(verified);
SecurityContextHolder.setContext(freshContext);

try {
    contextRepository.saveContext(freshContext, request, response);
} catch (RuntimeException saveFailure) {
    contextLogout.logout(request, response, verified);
    throw saveFailure;
}

successHandler.onAuthenticationSuccess(request, response, verified);
```

`fullLoginPolicy` cannot merely check `verified.isAuthenticated()`. It must distinguish a full login result from anonymous, remember-me, or intermediate-step authentications according to the application's model. If the current `AuthenticationManager` only verifies a password, its result does not prove MFA has been completed.

In the example, `contextLogout` is a handler pointing to the correct repository. The error branch illustrates discarding the newly set state if saving fails; a real system must also handle cleanup failures and avoid returning a login success response if the save outcome is undetermined.

Creating a fresh `SecurityContext` avoids mutating a context concurrently observed by multiple requests. Updates to credentials, authorities, or authentication factors also must not be performed by mutating a shared mutable principal across sessions.

### 7.3. Do Not Turn a Recovery Token into a Login Token

The following is an incorrect trust-boundary example:

```java
// Wrong: authorities fabricated from data that bypassed full login.
Authentication elevated =
        UsernamePasswordAuthenticationToken.authenticated(
                requestEmail,
                resetToken,
                List.of(new SimpleGrantedAuthority("ROLE_USER")));
```

A constructor or factory creating an authenticated token does not itself verify passwords, MFA, single-use tokens, or email ownership. If application code invokes it directly, the application assumes full responsibility for proving all required conditions.

A recovery token also must not become the `credentials` of a long-lived authentication. The new session's principal should hold stable identifiers and information needed for authorization checks; secrets must be handled and cleared according to the authentication mechanism's lifecycle.

## 8. Session Fixation and Session Authentication Strategies

Creating a new session after meeting authentication conditions must go through the corresponding session protection mechanism. Rotating the session ID or creating a new session prevents a previously known session ID from becoming a privileged logged-in session.

For custom authentication mechanisms, do not assume merely setting the holder will cause another filter to automatically invoke `SessionAuthenticationStrategy`. Spring Security 6 documentation explains that the authentication mechanism itself must proactively invoke the strategy under the new default model. See [Authentication Persistence and Session Management](https://docs.spring.io/spring-security/reference/6.5/servlet/authentication/session-management.html).

A real strategy may need to coordinate anti-fixation, concurrent session limits, session registration, and CSRF state refresh. The ordering and components must match the application configuration. Simply calling `request.changeSessionId()` does not automatically perform all of those responsibilities.

Example of an unsatisfactory flow:

```text
Browser has session S prior to recovery.
Controller attaches ROLE_USER to the context loaded from S.
Controller does not call the session strategy.
Controller returns a success redirect.
S becomes a privileged session without crossing the designed session-creation boundary.
```

In a re-authentication flow, the old recovery session is terminated; the standard login mechanism is responsible for creating or rotating the session properly. In a restricted continuation flow, required state must be stored intentionally. Do not copy all attributes from the old session to the new session purely for UI convenience: values such as the account being recovered, saved requests, or an "MFA passed" flag may no longer be valid.

## 9. Account-Wide Session Revocation and Concurrent Requests

### 9.1. Browser Cleanup Does Not Represent All Devices

`SecurityContextLogoutHandler` acts on the current request. It does not enumerate all browsers, mobile apps, or refresh-token families belonging to the account. Account-wide revocation scope must be implemented using the corresponding session and token stores.

For server-side sessions, you can look up by account ID to delete or mark sessions invalid. When sessions span multiple nodes, a single-JVM in-memory store does not provide a complete view. When using a session registry, understand where expiration marking is enforced; never assume a flag in the registry immediately purges data on every node.

For refresh tokens, revoke the tokens or families within the chosen scope. For a lost credential, disable that credential at the authentication source. Deleting sessions does not replace disabling a passkey or authenticator known to be compromised.

### 9.2. The Window Between Credential Replacement and Physical Revocation

Suppose an account currently has `securityVersion = 21`:

```text
T0: Request A loads context for version 21.
T1: Recovery B commits new credential and securityVersion = 22.
T2: Cleanup job begins deleting old sessions.
T3: Request A attempts to perform a sensitive operation.
```

If relying only on cleanup at T2, Request A may already hold the old authentication from T0. Deleting session data cannot turn back time to undo decisions another thread has already made.

A design with a version barrier enforces the following conditions at access enforcement points:

```text
session.accountId must match the accessed target
session.tenantId must match the operation's tenant
session.securityVersion must equal current account.securityVersion
account must be in a state allowing access
```

For high-consequence operations, re-check the version inside the business transaction or use a version-conditioned update. If strict ordering is required between recovery and sensitive actions, both flows must coordinate using appropriate locking or transaction conditions. A check read much earlier does not eliminate the race.

Caches directly affect the guarantee level. If a node trusts version 21 for 30 seconds, claiming "all old sessions lose privileges the instant recovery commits" is inaccurate. Explicitly decide on acceptable lag, authoritative check paths for sensitive operations, and behavior when the state source is unreachable.

### 9.3. Race When Saving the Context Back

Another request may have loaded a context before recovery and then executed a branch saving the context back afterward. Specific possibilities depend on the repository, filters, and application, but by design you must prevent an old copy from being accepted simply because it was just saved back.

Attaching a security version to the authentication does not solve this alone. Loading or permission-checking points must reject the old version, and the branch issuing new sessions must read current account state. If a service creates a context from a user object cached before recovery, that service is also subject to this constraint.

Physical cleanup reduces clutter and prevents session reuse; validity checks at the point of use decide actual access. The two complement each other.

## 10. Remember-Me, CSRF, Cookies, and Saved Requests

### 10.1. Remember-Me Can Restore Privileges After Session Deletion

A valid remember-me cookie can cause a new request to be re-authenticated via the remember-me mechanism. Therefore, a test asserting only that "the old session was invalidated" is insufficient for applications with this feature.

Distinguish cookie cleanup on the recovering browser from account-level remember-me revocation. A lost or compromised browser will not receive a cookie-deletion header from the current response. Persistent remember-me requires a server-side token revocation mechanism. With self-contained tokens, verify how tokens are validated and what evidence invalidates them after recovery.

Do not assume changing the password hash always invalidates every remember-me implementation. That depends on the specific mechanism. If adding remember-me to the section 6 example, coordinate that mechanism's handler in local cleanup and revoke the corresponding state in the security service.

### 10.2. CSRF Still Needs Handling on Public Endpoints

An endpoint accessible to unauthenticated users can still receive browser cookies and mutate state. `permitAll` is an authorization decision for the endpoint, not proof that the user intentionally submitted the request.

In session-cookie applications, keep appropriate CSRF protection for the recovery completion action. A recovery proof proves recovery authority; a CSRF token protects a different boundary. Do not disable CSRF application-wide simply because the frontend hit a 403 after the old session ended.

When authentication or logout invalidates the old CSRF token, the frontend must obtain a fresh token before the next state-changing request. How the token is obtained depends on the repository and request handler used, especially with SPAs. See [CSRF in Spring Security](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html).

### 10.3. Browser Cookies and Server-Side Validity

Deleting cookies on a response must match the name, domain, and path of the issued cookie. Session cookie names may be `JSESSIONID`, `SESSION`, or a custom name depending on infrastructure; do not hardcode one name and assume all sessions were revoked.

A cookie deleted in the current browser does not prove a stolen copy will no longer be accepted. The decisive boundary is the server rejecting old sessions/tokens. Session cookies should be configured with protective attributes appropriate to the deployment context, and session information or recovery proofs must never be placed in redirect URLs.

### 10.4. A Saved Request Is Not Always a Safe Redirect Target

Before recovery, the user might have requested a sensitive page and been redirected to login. Continuing to use that old saved request after an identity-changing flow can route the user into the wrong context or create a confusing experience regarding current privileges.

Policy may redirect to a fixed completion page or a fixed login page. If a return URL is allowed, validate the target under open-redirect prevention policy. In the new-session branch, retain only verified redirect targets; never use a client-submitted URL as a basis for granting extra privileges.

## 11. MFA, Passkeys, and When New Privileges Take Effect

### 11.1. Do Not Reuse MFA Artifacts from the Previous Session

An old context may hold authorities, authentication timestamps, or authentication evidence tied to the device that was just lost. Copying the old authentication after recovery risks preserving conclusions whose basis is gone.

For example, a user loses a TOTP phone. The workflow allows using a recovery code to start enrolling a new TOTP device. If the system preserves an "MFA completed" flag from the old session and then allows changing recovery contact addresses, someone holding the old session could traverse a sequence of actions no longer permitted by policy.

When establishing a new session, the provenance of each claim must be explicit: which factor was just proven, when, by what method, and for which actions it remains valid. Do not set `auth_time` or equivalent fields to "now" simply because the database was updated; it must reflect a real authentication event under the system's model.

### 11.2. Enrollment Does Not Imply Business Privileges

A recovery grant allowing passkey enrollment must be bound to the registration challenge, account, tenant, and recovery transaction. Completion of the passkey addition step must be verified server-side according to the chosen protocol and policy.

While waiting for completion, block non-recovery actions such as reading private data, changing roles, creating API keys, or replacing all contact addresses. If an intermediate authentication is used, resources checking only "authenticated" must be redesigned so they do not misinterpret that authentication type.

### 11.3. Principals and Authorities Must Be Built from Current State

Privileges from an old session may no longer be accurate after an account is suspended, switches tenants, changes roles, or receives post-recovery restrictions. The new-session branch must load information from current authoritative sources and enforce the corresponding policy.

Do not accept client-declared `accountId`, `tenantId`, role lists, or "MFA passed" flags to construct authentication. If a recovery token carries claims, those claims must still be checked for format, signature if applicable, purpose, and server-side workflow state. A structurally valid token does not by itself prove it has not been used or revoked.

## 12. Stateless Applications, JWTs, and Identity Providers

In a resource server authenticating via bearer tokens, authentication may be reconstructed on every request from the token. Spring Security provides mechanisms to verify JWTs and convert the result into an authentication; this is a separate authentication path from HTTP sessions. See [OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html).

Consequently, clearing the holder in a recovery request or invalidating an HTTP session does not automatically invalidate the signature of an issued JWT. If the system checks only signature and expiration, old access tokens can continue to be accepted until expiry.

Design options include short-lived access tokens, security version checks, denylists, introspection, or session-state checks at an authoritative component. Choose based on revocation requirements and operational characteristics; do not describe a revoked-token list on an authorization server as if every resource server automatically knows about it.

Refresh tokens must be revoked where they are issued. If token rotation is used, define family scope and reuse handling. Changing a password in a local service does not by itself prove the authorization server revoked tokens, especially when the two systems have independent identity sources.

With OIDC or SAML, local logout and identity provider sessions are separate scopes. A cleared local session can be recreated if the user still has a valid SSO session and policy permits it. When recovery addresses account compromise risk, coordinate with the identity source that actually controls credentials and sign-in assurance.

Do not choose `SessionCreationPolicy.STATELESS` just to avoid handling session cleanup in an application that still authenticates via session cookies. Context persistence policy must match the authentication mechanism, while revocation requirements remain at the system's token or session layer.

## 13. Error Handling So Old Data Never Restores Privileges

### 13.1. Recovery Not Yet Committed

If the proof is expired, already used, or ineligible, the service must not return a completion result. The controller must not create a context for a client-declared account. Policy toward any existing browser session must be explicit: the existing session may be kept when a recovery attempt is invalid, but privileges must never be elevated because of that attempt.

### 13.2. Recovery Committed but Local Cleanup Failed

These are two distinct outcomes: the credential may have been successfully rotated while response or session-store cleanup failed. Do not revert the credential by writing the old password hash back from the controller. Keep the committed state as the source of truth and ensure old sessions are blocked by the designed revocation mechanism.

The response and UI should communicate the possibility that state changed even though the user did not receive confirmation. A safe status-check or continuation flow may require appropriate proof without granting additional privileges. Do not put a consumed token back into a usable state just so a retry request "succeeds."

### 13.3. Saving the New Context Failed

If the new-login branch fails to persist the context, do not return "logged in" and hope the next request fixes it. Clean up the request context and newly created session state as far as infrastructure allows. Failure to determine the save outcome must surface as a session-level failure, while the earlier recovery outcome continues to be governed by its committed state.

### 13.4. A Timeout Does Not Prove the Transaction Failed

Client disconnection can occur after commit. Idempotency or server-side operation status helps distinguish a retry from a new recovery request. This mechanism must restrict subjects and returned data, never turning an operation ID into a public account lookup mechanism.

In all error branches, avoid using a `finally` block to save back the context loaded at the start of the request. A "always restore the old authentication just in case" pattern can undo the very revocation decision the recovery flow just committed.

## 14. Async and Background Work

Thread-bound contexts do not automatically share the lifecycle of all asynchronous work. Spring Security provides wrappers such as `DelegatingSecurityContextRunnable` to propagate and clear context after execution; propagating context must be deliberate. See [Concurrency Support](https://docs.spring.io/spring-security/reference/servlet/integrations/concurrency.html).

In recovery, a notification task typically only needs an event containing the internal account ID, operation ID, and change type. It does not need to carry the recovering user's full authentication or a valid recovery token.

For jobs performing sensitive follow-up actions, a context captured prior to recovery does not automatically remain valid proof at execution time. The job must re-check account state, version, and appropriate permissions at execution time, or run under a service identity with specifically scoped permissions.

Do not use `MODE_INHERITABLETHREADLOCAL` as a general solution for executor pools. Threads can be reused and inheritance timing does not align per request. When using context-propagating wrappers, verify context provenance, cleanup, and actual business necessity.

## 15. Designing Tests Based on Subsequent Requests

A unit test verifying `clearContext()` was called only proves a technical call happened. The critical evidence is how the system handles old sessions, cookies, or tokens after recovery completes.

The scenarios below are test criteria for an application implementing this lesson; they do not mean every mechanism is already implemented by the illustrative snippets alone.

| Scenario | What to Observe |
|---|---|
| Complete reset with valid proof | Credential is updated and proof cannot be reused |
| Access resource with old session cookie | No longer accepted as a valid session |
| Browser holds another account's session | Principal does not switch to the recovered account |
| Re-authentication branch | Completion response does not grant new business authentication |
| Old remember-me present | Does not restore privileges contrary to revocation policy |
| Session on another device | Rejected according to committed revocation scope and latency |
| Old unexpired JWT | Outcome matches actual resource server revocation policy |
| MFA not completed | Cannot access areas requiring full assurance |
| New session created via custom flow | Session strategy runs and context is saved before success response |
| Missing or invalid CSRF token in cookie flow | State-changing request is blocked per configuration |
| Two concurrent requests using same proof | Only one request performs the permitted change |
| Old request running concurrently with recovery | Does not bypass version barrier on protected operations |
| Session store or state source failure | Does not grant access from an unverified assumption |
| Async task holding pre-recovery context | Cannot perform sensitive action using revoked authority |

An integration test flow should traverse the real filter chain:

```text
1. Sign in via the application's real mechanism and obtain an old session or token.
2. Call a protected resource to prove the old proof works.
3. Perform recovery with valid proof and CSRF token if required.
4. Send an independent request using the old cookie/token.
5. Verify the server rejects it or requires re-authentication per policy.
6. Sign in again using current credentials and complete required MFA.
7. Verify new session privileges and rejection of invalidated credentials.
```

When using MockMvc, do not attach `.with(user(...))` to the request in step 4: that can inject a new authentication and mask session-reloading bugs. Do not assert a single HTTP code for every application; browsers may receive a login redirect, while APIs may receive 401 or 403 depending on mechanism and rejection reason. What must be proven is that the old proof can no longer execute protected operations.

If using a mock invalidated session, the test may stop inside the mock before exercising real container behavior. Choose the appropriate test level: test the repository and filter chain, or run over HTTP with old cookies in an integration environment. Do not turn a test-double error into proof that the server revoked all sessions.

## 16. Operational Observability and End-to-End Example

### 16.1. Log Decisions Without Logging Secrets

A post-recovery event may include operation ID, internal account identifier per logging policy, credential type changed, before/after security version, revocation scope, local cleanup result, and the decision `SIGN_IN_REQUIRED` or `ENROLLMENT_REQUIRED`.

Do not log recovery tokens, recovery codes, passwords, full session IDs, bearer tokens, or cookies. Distinguish "cleanup dispatched" from "enforcement source blocked access." If a session deletion job is still retrying while version checks already block old privileges, the system should observe those two states separately.

Useful signals include proof reuse attempts, old-version rejections, revocation latency, context save failures, and cleanup errors. Metrics must not use account ID as a high-cardinality label; account-level tracing requires dedicated access-controlled mechanisms.

### 16.2. User Loses Phone Holding a Passkey

Suppose account U in tenant T has session S1 on a laptop, refresh-token family F1 on a phone, and passkey P1 determined to be lost. Policy requires revoking old sessions after recovery completes.

The flow is designed as follows:

1. The user completes accepted recovery proof. The outcome only authorizes continuing the recovery transaction for U in T.
2. The system disables P1, updates recovery state, and increments the security version. Changes requiring a shared invariant are committed within the defined transaction boundary.
3. Refresh-token family F1 is revoked at the issuer; resources using access tokens enforce the chosen revocation policy.
4. Old sessions such as S1 are rejected by the validity barrier and cleaned up in their corresponding store.
5. The recovery browser terminates its old context or keeps only a narrowly scoped enrollment grant. It does not yet receive full business privileges.
6. The user registers and proves possession of a new passkey according to the workflow. The system grants a business session only once current authentication policy is satisfied.
7. Subsequent requests verify account, tenant, version, and appropriate assurance level. Never restore authentication from a pre-recovery copy.

If the user only needed a password reset and all other factors remain valid, the next step may simply be signing in again via the normal mechanism. Policy varies by incident type, but the boundary between recovery privileges and business privileges must stay explicit.

## 17. Questions to Answer During Implementation

- What operations does the current recovery proof allow, and where is full sign-in eligibility actually confirmed?
- Which component clears the current request's context; which repository could reload context on the next request?
- Do recovery and login endpoints run through chains using the right repository, CSRF, and session strategy?
- Is the target account derived from verified proof rather than a session or client-declared account ID?
- Where are sessions, remember-me tokens, and refresh tokens on other devices rejected?
- Through what paths could unexpired JWTs and SSO sessions recreate access?
- What blocks concurrent in-flight requests or stale contexts from being saved back after recovery?
- Does the new session reflect the authentication factors just completed, or could it accidentally retain proof from a lost device?
- If commit succeeds but response or cleanup fails, how does the user continue safely?
- Have tests sent independent requests with old proof rather than only inspecting the holder in the same thread?

A design meets requirements when every authentication recovery path is governed by the same post-recovery security decision. Clearing context, saving new context, and revoking other sessions then become purposeful actions within a consistent access-control flow.
