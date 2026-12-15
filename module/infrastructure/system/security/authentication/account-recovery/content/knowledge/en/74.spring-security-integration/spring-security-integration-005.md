# Remember-Me Treatment During Account Recovery

## 1. Why Must Recovery Handle Remember-Me?

A user just reset their password after suspecting account compromise. The system reports recovery succeeded and closes the active session. However, the attacker's browser still holds a valid remember-me cookie. On the next visit, that cookie recreates a logged-in session without requiring the new password.

In this situation, updating the password succeeded, yet closing off paths back into the account remained incomplete. Remember-me is a form of credential with its own lifetime that can outlive the current session.

For `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, remember-me handling must tie into flows for lost passwords, MFA, passkeys, or authentication devices. The goal is letting the account owner recover access while restricting old credentials from continuing to be used to retake the account.

A complete design must answer four questions:

- Should remember-me participate in identifying who is requesting recovery?
- When are the target account's remember-me credentials revoked?
- How are previously created sessions handled?
- After recovery, under what conditions may a new remember-me credential be issued?

This lesson uses Spring Security Servlet with `SecurityFilterChain` and `jakarta.servlet` APIs. Implementation details are cross-checked against the Spring Security `7.0.x` branch source code; when applying to a project, verify the actual dependency version. Paths, lifetimes, account IDs, epochs, and event names in the examples are illustrative designs, not default configurations or evidence about a running system.

## 2. Distinguish Kinds of Authentication State

Do not use the word "token" generically for every object. Revocation capabilities and verification points differ per type.

| Object | Role | What to Watch During Recovery |
| --- | --- | --- |
| Recovery token or recovery grant | Authorizes performing a specific recovery action after required checks | Must bind account, purpose, lifetime, and single-use constraints |
| Remember-me cookie | Allows automatic restoration of logged-in state | Must be evaluated for revocation separately; never treat as fresh verification proof |
| Session cookie | References an already-created session | Can remain usable even after the originating remember-me token is revoked |
| Persistent login record | Server-side state for persistent remember-me | Must be deleted or invalidated by exact account and scope |
| Refresh token | Re-issues access tokens in its corresponding token mechanism | Is not automatically revoked merely by deleting the remember-me table |
| Device trust marker | Records a device granted special policy treatment | May be a separate product mechanism, not identical to remember-me |
| MFA or passkey credential | Authenticator proving access rights | Replacing or removing a credential does not implicitly define how other cookies are handled |

For example, a session started via remember-me may already be stored in the session store. Deleting only the persistent login record blocks new auto-logins using that record, yet the already-created session may still work per the application's session policy.

Conversely, merely calling `session.invalidate()` in the current browser can leave the remember-me cookie intact. A still-valid cookie can create a new session right after the old session closes.

Therefore, model three distinct actions: **revoking remember-me credentials server-side, invalidating sessions within the protected scope, and clearing cookies in the current browser**.

## 3. Spring Security's Two Remember-Me Implementations

Spring Security provides a signed-data remember-me approach and a persistent token repository approach. Both integrate through `RememberMeServices` and require a `UserDetailsService`. The auto-login flow uses `RememberMeAuthenticationFilter`. See [Spring Security — Remember-Me Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/rememberme.html).

### 3.1. TokenBasedRememberMeServices

This implementation validates cookies using data comprising the user identifier, expiration, the password value from `UserDetails`, and the service key. The raw password is not sent in the cookie.

When the password value provided by `UserDetailsService` changes, cookies generated from the old value stop matching. That can aid revocation after password reset, but only when nodes actually read the fresh data and do not keep accepting stale values from caches or another verification path. See [TokenBasedRememberMeServices source](https://github.com/spring-projects/spring-security/blob/7.0.x/web/src/main/java/org/springframework/security/web/authentication/rememberme/TokenBasedRememberMeServices.java).

Do not infer that MFA or passkey recovery has the same effect. If that flow does not alter the password value, the cookie's password binding does not change automatically.

For per-account revocation without changing passwords, the design may need an explicitly checked security version, denylist, or a different implementation. Simply adding a `security_epoch` column to the database does not make the default implementation read it automatically.

### 3.2. PersistentTokenBasedRememberMeServices

The persistent implementation uses a cookie holding series/token data alongside a server-side repository. Upon successful verification, the token may be rotated within the same series. Managing passwords, user status, and persistent tokens must be coordinated at the application level. See [PersistentTokenBasedRememberMeServices Javadoc](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/authentication/rememberme/PersistentTokenBasedRememberMeServices.html).

**Changing a password does not automatically delete persistent login records.** The recovery flow must perform appropriate revocation, such as calling `PersistentTokenRepository.removeUserTokens(...)` with the verified target account's principal.

Do not treat token rotation as proof that the user performed fresh verification. The browser merely presented a pre-existing credential; rotating that credential after use does not turn it into MFA or a new interactive login.

### 3.3. The Key's Role Differs Between the Two Approaches

In token-based remember-me, the key participates in verifying cookie values. In persistent remember-me, cookies are checked against repository records; the key is also used to coordinate `RememberMeAuthenticationToken` with its provider during internal authentication.

If you rotate the key on both the persistent service and provider while leaving valid records in the repository, you must not conclude old cookies were revoked. This observation follows from the persistent service's repository-lookup path and how the provider checks the authentication object's key. See [RememberMeAuthenticationProvider](https://github.com/spring-projects/spring-security/blob/7.0.x/core/src/main/java/org/springframework/security/authentication/RememberMeAuthenticationProvider.java) and [PersistentTokenBasedRememberMeServices](https://github.com/spring-projects/spring-security/blob/7.0.x/web/src/main/java/org/springframework/security/web/authentication/rememberme/PersistentTokenBasedRememberMeServices.java).

System-wide key rotation also does not replace invalidating already-created sessions. Identify the exact mechanism in use and revocation target rather than applying a single action blindly to all token types.

## 4. Remember-Me Is Not Sufficient Proof for Account Recovery

A remember-me cookie may help suggest an account or inform risk evaluation. It does not prove the person holding the browser is the account owner at the time an authenticator change is requested.

In recovery design, separate:

- **Candidate identification:** finding accounts potentially related to the request.
- **Execution authorization verification:** checking proof matching the recovery action.
- **Scoped grant issuance:** permitting the exact operation, with defined lifetime and usage limits.

For instance, remember-me identifying account A does not mean that browser may remove A's MFA. If the cookie was stolen, allowing MFA changes from the cookie alone turns a credential incident into long-term account takeover.

In particular, a recovery request may target account B while the browser carries a session or cookie for account A. The target account must be determined from the verified recovery request/grant, never from the current browser's `Authentication.getName()` and never from an unverified username in the request body.

### Three Levels to Separate When Authorizing

| State | Permitted by Product Design | Required Before Sensitive Recovery Actions |
| --- | --- | --- |
| Not signed in | Start request, view guidance screens | Independent proof and valid recovery grant |
| Recognized via remember-me | Normal low-risk experience | Fresh verification or appropriate recovery policy |
| Signed in interactively | Operations per account permissions | Freshness check, required factors, security state, and operation purpose |

"Authenticated" does not mean "satisfied all recovery conditions." Nor does every non-remember-me authentication imply MFA or sufficient freshness to remove an authenticator.

## 5. Revocation Timing: Avoid Turning Recovery into a Disruption Tool

Do not delete all remember-me tokens merely because someone enters an email on the "forgot password" screen. That initiation endpoint is usually public; using it as a signal for full revocation allows attackers to spam requests and continuously disrupt legitimate users.

An illustrative policy:

| Stage or Scenario | Illustrative Handling |
| --- | --- |
| Requesting a reset link only | Keep existing credentials; apply abuse controls and appropriate response |
| Verified one step without full recovery privilege | Retain state per policy; do not grant credential management from remember-me alone |
| Password reset succeeded | Revoke target account's remember-me within decided scope; handle sessions separately |
| MFA/passkey recovery after device loss | Evaluate revoking old credentials even if password did not change |
| Credible evidence of account compromise | Early blocking measures may apply per authorized incident workflow |
| Recovery rejected or expired | Do not automatically delete tokens of an account whose manipulation right was not verified |

Choices depend on the risk model. A verified compromise alert differs from an unverified public request. Triggers for blocking measures must be defined and verified, never driven by a client-supplied flag like `compromised=true`.

For recovery after lost MFA or devices, specifically check "trusted device" or MFA-bypass markers if the product has them. They may reside in a different table or service from persistent remember-me tokens.

## 6. Configuring Persistent Remember-Me in a Manageable Way

The following example shows basic wiring for a Servlet application using form login. It requires the project to already have a suitable `DataSource` and `UserDetailsService`. The persistent login table is created via database migrations, not auto-created on every startup.

`security.remember-me.key` must be supplied from the environment's secret configuration. Never put real keys into source code or documentation. The seven-day validity below is illustrative only.

```java
import javax.sql.DataSource;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.rememberme.JdbcTokenRepositoryImpl;
import org.springframework.security.web.authentication.rememberme.PersistentTokenBasedRememberMeServices;
import org.springframework.security.web.authentication.rememberme.PersistentTokenRepository;
import org.springframework.security.web.context.DelegatingSecurityContextRepository;
import org.springframework.security.web.context.HttpSessionSecurityContextRepository;
import org.springframework.security.web.context.RequestAttributeSecurityContextRepository;
import org.springframework.security.web.context.SecurityContextRepository;

@Configuration
@EnableWebSecurity
public class RememberMeSecurityConfig {
    @Bean
    PersistentTokenRepository persistentTokenRepository(DataSource dataSource) {
        JdbcTokenRepositoryImpl repository = new JdbcTokenRepositoryImpl();
        repository.setDataSource(dataSource);
        return repository;
    }

    @Bean
    PersistentTokenBasedRememberMeServices rememberMeServices(
            @Value("${security.remember-me.key}") String key,
            UserDetailsService users,
            PersistentTokenRepository repository) {

        PersistentTokenBasedRememberMeServices services =
                new PersistentTokenBasedRememberMeServices(key, users, repository);
        services.setCookieName("remember-me");
        services.setParameter("remember-me");
        services.setAlwaysRemember(false);
        services.setUseSecureCookie(true);
        services.setTokenValiditySeconds(7 * 24 * 60 * 60);
        services.setCookieCustomizer(cookie -> cookie.setAttribute("SameSite", "Lax"));
        return services;
    }

    @Bean
    SecurityContextRepository securityContextRepository() {
        return new DelegatingSecurityContextRepository(
                new RequestAttributeSecurityContextRepository(),
                new HttpSessionSecurityContextRepository());
    }

    @Bean
    SecurityFilterChain webSecurity(
            HttpSecurity http,
            PersistentTokenBasedRememberMeServices rememberMeServices,
            SecurityContextRepository contextRepository) throws Exception {

        http
            .securityContext(context ->
                    context.securityContextRepository(contextRepository))
            .authorizeHttpRequests(authorize -> authorize
                    .requestMatchers("/login", "/assets/**").permitAll()
                    .requestMatchers("/recovery/**").permitAll()
                    .requestMatchers("/account/security/**").fullyAuthenticated()
                    .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .rememberMe(remember -> remember
                    .key(rememberMeServices.getKey())
                    .rememberMeServices(rememberMeServices))
            .logout(Customizer.withDefaults());

        return http.build();
    }
}
```

This is a baseline configuration for the example, not a complete recovery system. `/recovery/**` endpoints must still verify grants, proof, purpose, authority over the target account, and abuse protections at the domain layer. Applications with recovery administration need dedicated matchers and authorities for admin endpoints, never placing them under a broad public area and relying on path naming.

`permitAll()` does not bypass the entire filter chain. Authentication filters and protective controls can still execute before the authorization decision permits the request. See [Spring Security — Authorize HttpServletRequests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html). Consequently, the domain layer must properly handle cases where a public recovery request carries an old login cookie.

`fullyAuthenticated()` excludes remember-me from a group of endpoints, but does not automatically check recent verification time, MFA, or recovery epoch. The layer processing credential changes still needs policy for fresh verification and permission for the exact action.

The example does not disable CSRF. In cookie-based applications, state-changing requests need appropriate CSRF protection; `permitAll()` does not mean skipping CSRF checks. See [Spring Security — CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html). If designing another flow with specialized protections, evaluate it on its own merits rather than disabling CSRF application-wide.

Registration of `RememberMeServices` and its provider must stay consistent. When passing a custom service, configure its properties directly on that service; do not assume other DSL setters will reconfigure the provided instance. Service and key selection behavior is visible in [RememberMeConfigurer](https://github.com/spring-projects/spring-security/blob/7.0.x/config/src/main/java/org/springframework/security/config/annotation/web/configurers/RememberMeConfigurer.java).

## 7. Server-Side Token Revocation for the Right Account

`PersistentTokenRepository` provides `removeUserTokens(String username)` to remove persistent logins belonging to the matching principal. This is a repository API keyed by username, not by the current request's session. See [PersistentTokenRepository](https://github.com/spring-projects/spring-security/blob/7.0.x/web/src/main/java/org/springframework/security/web/authentication/rememberme/PersistentTokenRepository.java).

A call once the exact account has been verified may look like:

```java
// target is loaded from the server-verified recovery request/grant.
// rememberMePrincipal must match the identifier used by UserDetailsService/repository.
persistentTokenRepository.removeUserTokens(target.rememberMePrincipal());
```

This is an integration snippet, not a complete endpoint. `target` must come from domain loading and verification; never let the client directly choose which principal to purge.

In multi-tenant applications, the same login name may exist across multiple tenants. Default repositories have no built-in knowledge of the product's tenant domain model. Use a principal unique across the entire repository scope or a custom repository with explicit tenant/account constraints.

`JdbcTokenRepositoryImpl` deletes by the `username` column. It does not automatically append tenant filters or map emails to account IDs. See [JdbcTokenRepositoryImpl source](https://github.com/spring-projects/spring-security/blob/7.0.x/web/src/main/java/org/springframework/security/web/authentication/rememberme/JdbcTokenRepositoryImpl.java).

Establish a stable rule for principals. If email addresses can change, inconsistent mapping can leave tokens behind under the old identifier. Custom designs may prefer stable account IDs with explicitly managed mappings, ensuring issuance, lookup, and revocation all share the same contract.

### Coordinating with the Recovery Transaction

If credential updates, recovery grant consumption, and persistent token deletion share the same database, they can run inside an appropriate transaction. This avoids returning success after updating only part of the state.

The following pseudocode depicts the business order; function names are product abstractions, not built-in Spring Security APIs:

```text
completeRecovery(command):
    begin transaction
    load and lock recovery request by verified grant
    verify purpose, expiry, subject, tenant, proof, and unused state
    load and lock target account
    apply authorized credential change
    increment security epoch if policy requires revoking pre-recovery state
    delete target account's persistent remember-me tokens
    mark grant consumed
    write outbox event for related session/cache cleanup
    commit

    clean up current browser's cookies and context per policy
    return completion result
```

If token repositories or services use separate data sources, a local transaction annotation does not create a distributed transaction. You need coordination with retry support, status tracking, and blocking of stale credentials while cleanup is unfinished.

Do not return "logged out of all devices" merely because an intended deletion event was written. An outbox event guarantees work is recorded atomically with the transaction when implemented properly; it does not prove every destination has finished revoking yet.

## 8. Clearing Remember-Me Cookies and Context in the Current Browser

Deleting server-side state is the security boundary. Clearing cookies stops the browser from sending now-invalid credentials and reduces auto-login/retry error loops. The two complement each other.

You cannot directly delete cookies in another browser via the current browser's response. Stolen cookie copies must lose validity via server-side checks, not by expecting clients to honor a delete header.

### 8.1. Use the Right Instance and Cookie Scope

Cookies must be handled with name, domain, and path matching the issued cookie. When changing cookie names or scopes across releases, plan cleanup for older variants still in circulation.

In the cross-checked branch source code, `AbstractRememberMeServices.logout(...)` expires the cookie according to service configuration. Cookie creation invokes the cookie customizer, whereas expiration does not invoke that same customizer. Therefore, never alter path/domain only inside the customizer and assume cancellation will share that scope. See [AbstractRememberMeServices](https://github.com/spring-projects/spring-security/blob/7.0.x/web/src/main/java/org/springframework/security/web/authentication/rememberme/AbstractRememberMeServices.java).

The configuration example above uses the customizer only for `SameSite`, never changing name, domain, or path inside the customizer. In production, verify the actual `Set-Cookie` headers, including behind proxies or under non-`/` context paths.

### 8.2. Do Not Confuse the Browser's Account with the Recovered Account

The default persistent service may delete tokens for `authentication.getName()` when logout receives a non-null authentication. Therefore, never pass an authentication that happens to sit on the request in place of the recovered target account. This behavior is visible in [PersistentTokenBasedRememberMeServices.logout](https://github.com/spring-projects/spring-security/blob/7.0.x/web/src/main/java/org/springframework/security/web/authentication/rememberme/PersistentTokenBasedRememberMeServices.java).

Once the domain layer has explicitly revoked tokens for the target account, browser cleanup can be separated like this:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.security.web.authentication.logout.SecurityContextLogoutHandler;
import org.springframework.security.web.authentication.rememberme.PersistentTokenBasedRememberMeServices;
import org.springframework.security.web.context.SecurityContextRepository;

public final class RecoveryBrowserCleanup {
    private final PersistentTokenBasedRememberMeServices rememberMeServices;
    private final SecurityContextLogoutHandler contextLogout;

    public RecoveryBrowserCleanup(
            PersistentTokenBasedRememberMeServices rememberMeServices,
            SecurityContextRepository contextRepository) {
        this.rememberMeServices = rememberMeServices;
        this.contextLogout = new SecurityContextLogoutHandler();
        this.contextLogout.setSecurityContextRepository(contextRepository);
    }

    public void clearCurrentBrowser(
            HttpServletRequest request, HttpServletResponse response) {
        // null: only ask this service to clear cookies in the response;
        // target account token revocation has already been handled separately.
        this.rememberMeServices.logout(request, response, null);

        // Clear current context/session through the same configured repository.
        this.contextLogout.logout(request, response, null);
    }
}
```

Register this class in the application using the exact `rememberMeServices` and `SecurityContextRepository` used by the filter chain. Invoke it only after recovery domain logic is authorized to complete; this is neither a grant-verification function nor a full-session revocation function.

In the illustrative policy, this operation closes the session of the browser performing recovery, even if that browser was previously signed into another account. That must be an intentional, user-explained product behavior; never accidentally treat the browser's account as the account needing system-wide revocation.

`SecurityContextLogoutHandler` invalidates the current session, clears the context, and saves an empty context through the configured repository. It does not locate sessions across other nodes. See [SecurityContextLogoutHandler](https://github.com/spring-projects/spring-security/blob/7.0.x/web/src/main/java/org/springframework/security/web/authentication/logout/SecurityContextLogoutHandler.java).

If the product also clears the session cookie from the browser, use the actual session cookie name/scope. Never hardcode `JSESSIONID` everywhere, as Spring Session or custom setups may use another name. Even if cookie-deletion headers never reach the client, invalidated server-side sessions must still be rejected.

### 8.3. Distinguish Custom Recovery Cleanup from Standard Logout

Spring Security's standard logout coordinates multiple handlers, potentially covering context, remember-me, and CSRF. A custom controller manually calling the two components above does not automatically replicate the application's entire logout chain, events, and success handlers. See [Spring Security — Handling Logouts](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html).

Therefore, define what recovery cleanup aims to achieve and coordinate the appropriate handlers. To reuse the full logout workflow, verify the right account, scope, and side effects of each handler; never simply hit a logout URL instead of recovery domain logic.

## 9. Block Old Sessions from Continuing After Recovery

Revoking persistent tokens blocks one future authentication path. Already-created sessions are separate state and need their own policy.

Common application-level designs include deleting sessions by account in the session store, marking sessions expired, or using a security epoch to reject old-generation sessions. When using a local session registry, understand its multi-node limits and how filters enforce expiration.

`SecurityContextHolder.clearContext()` affects only the context managed in the current execution. Persisted state for subsequent requests lives in the corresponding `SecurityContextRepository`/session store. Persistence mechanics are explained in [Spring Security — Persisting Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/persistence.html).

Do not equate these actions:

```text
clearing the current context
    differs from clearing persisted context in one session
    differs from invalidating all sessions of an account
    differs from revoking remember-me credentials
```

A recovery flow after suspected account takeover may require all four. Another flow may have narrower scope per policy, but must explicitly document which states remain valid and for how long.

If the application uses refresh tokens or access tokens outside web sessions, go through their own revocation mechanisms. Never claim deleting persistent login records blocks all API tokens.

## 10. Race Condition: Old Tokens Can Mint Sessions During Revocation

Checking "the persistent login table is empty" does not prove an in-flight auto-login request cannot complete.

Consider a hypothetical execution schedule:

```text
T1: Auto-login reads a valid persistent token for account A.
T2: A's recovery commits: updates credential and deletes persistent tokens.
T1: Continues processing already-read data, possibly creating Authentication/session.
```

A transaction wrapping changes at T2 does not automatically lock all execution paths of T1. Evaluate read order, locking, isolation, caching, and when sessions become usable.

The cross-checked persistent service and JDBC repository sources read the token then update, load the user, and create authentication across components. Repository update APIs do not inherently carry compare-and-set contracts against an application's security epoch. Never infer concurrency safety solely from the name `PersistentTokenRepository`; design and test the system's revocation mechanism.

### 10.1. Security Epoch Is an Additional Design

A custom design can attach a security generation to credentials and sessions:

```text
Account A: security_epoch = 8

Remember-me record R:
    account_id = A
    issued_epoch = 8

Session S created from R:
    account_id = A
    authenticated_epoch = 8

Recovery completes:
    A's security_epoch increments to 9

Upon continuing to use R or S:
    credential/session epoch mismatches account -> reject
```

`issued_epoch` must travel with the credential verified from the authoritative source. Never take an old cookie, read the current epoch 9, and stamp 9 onto the new session. That "relabels" an old credential to the new state and defeats revocation.

A sound mechanism must ensure:

- Credentials issued under an epoch are verified against that epoch.
- Sessions inherit the authentication's exact epoch, never upgrading epochs merely upon reloading user details.
- Epoch increments commit alongside the protected recovery changes.
- Authentication points and sensitive-operation gates compare sufficiently fresh account state.
- Caches and nodes maintain latency contracts or fail-closed checks when current state is unavailable.

This is a product extension design. Default schemas and `PersistentRememberMeToken` do not carry these epoch fields automatically; applying them requires matching repositories/services, session metadata, and enforcement. Never simply add a filter reading the current user and claim all race conditions are solved.

### 10.2. Limits When Requests Have Already Started Running

Even if every new request checks the epoch, an already-authorized request producing side effects may need re-verification at sensitive commit points. Running side effects cannot be described as "instantly cancelled" simply by incrementing a counter on the account.

For credential or sensitive data changes, bind final decisions to current security state, such as version-conditioned updates or designed synchronization. Revocation guarantees should be stated in terms of provable enforcement boundaries.

## 11. Trust-Level Checks and Fresh Verification Requirements

`Authentication.isAuthenticated()` is insufficient to determine whether a request just re-entered a password or completed MFA. A remember-me authentication can be valid while still failing requirements for sensitive operations.

Spring Security provides `AuthenticationTrustResolver` to distinguish anonymous, remember-me, and fully authenticated under its trust model. Example using the default implementation:

```java
import org.springframework.security.authentication.AuthenticationTrustResolver;
import org.springframework.security.authentication.AuthenticationTrustResolverImpl;
import org.springframework.security.core.Authentication;

public final class RememberMeTrustGate {
    private final AuthenticationTrustResolver trustResolver =
            new AuthenticationTrustResolverImpl();

    public boolean isInteractiveCandidate(Authentication authentication) {
        return this.trustResolver.isFullyAuthenticated(authentication);
    }
}
```

The name `isInteractiveCandidate` emphasizes that this is only an input precondition for policy. By API definition, fully authenticated excludes anonymous and remember-me; it does not represent recency, MFA, or authorized recovery subject. See [AuthenticationTrustResolver](https://github.com/spring-projects/spring-security/blob/7.0.x/core/src/main/java/org/springframework/security/authentication/AuthenticationTrustResolver.java).

If the application uses custom authentication types or bespoke assurance elevation, verify the actual trust resolver and authorization logic. Replacing a `RememberMeAuthenticationToken` with a self-constructed "fully authenticated" token in a controller is not verification.

A policy for removing MFA may simultaneously require: subject matching target account, proof from an allowed method, sufficiently recent verification time, bound purpose, current account state, and unused grant. That belongs to the product's recovery domain and step-up mechanisms.

### Do Not Infer Fresh Verification from the Authentication Event Name Alone

In the cross-checked source branch, `RememberMeAuthenticationFilter` can publish `InteractiveAuthenticationSuccessEvent` after a successful auto-login. Consequently, a listener observing that event name and recording `lastFreshAuthenticationAt = now` in all cases can accidentally treat remember-me as fresh verification. See [RememberMeAuthenticationFilter](https://github.com/spring-projects/spring-security/blob/7.0.x/web/src/main/java/org/springframework/security/web/authentication/rememberme/RememberMeAuthenticationFilter.java).

When recording assurance levels or verification timestamps, inspect authentication type, authentication source, and completed proofs. Events are integration signals; security semantics must be defined explicitly.

## 12. Should Recovery Auto-Login or Issue a New Cookie?

An easily controlled option is ending recovery by clearing browser state, directing the user to sign in again through the normal workflow, and issuing remember-me only after issuance conditions are met.

If the product allows continuing in a limited recovery session, that session must reflect only the granted privileges. For instance, a grant allowing registration of a new passkey does not automatically grant access to all account APIs or issue long-lived login credentials.

Never call `rememberMeServices.loginSuccess(...)` directly from a reset endpoint simply because the password was changed. Before issuing a new remember-me credential, determine exactly which flow completed, which factors were verified, and whether the user opted into persistent login.

In MFA applications, inspect when cookie-issuance hooks fire. If form login treats password checking as success and issues remember-me before the second factor completes, the cookie may be issued prematurely relative to product policy. Multi-step authentication flows must coordinate issuance with the true completion point.

Illustrative issuance conditions:

```text
New remember-me may be issued when:
    a policy-allowed authentication flow completed
    + required factors were verified
    + account/security epoch remains valid
    + not in a restricted recovery state
    + persistent login opted in per product design
```

The plus signs denote a conjunction of required conditions, not additive risk scoring. Proof sources and timestamps must live server-side, not rely solely on frontend checkboxes or flags.

After the user signs back in, previously revoked sessions or tokens must never be restored to "sync the experience." Fresh state must be issued under current policy.

## 13. Multi-Node Systems, Repository Failures, and Retries

### 13.1. Shared State Sources

In multi-node clusters, the persistent token repository and security state sources require an appropriate consistency contract. Using an isolated in-memory store per node does not create cluster-wide revocation.

A node reading stale user or token caches can keep accepting revoked credentials if checks lack safeguards. Therefore, design cache invalidation, version checks, and behavior when the state source is unavailable.

### 13.2. No Fallback Reviving Old Cookies

When the repository is unreachable, never fall back to "trust the cookie because it is unexpired" if doing so bypasses designed security checks. Operational failures must never create a weaker auto-login path.

Users can be directed to sign in via an active method, retry later, or contact support per policy. Messaging must avoid disclosing account details or credential specifics.

### 13.3. Retries Must Preserve the Revocation Target

Cleanup jobs can use event ID, stable account ID, and target version for idempotent retries. However, distinguish "repeatedly delete all tokens" from "revoke old-generation tokens."

For example, recovery at epoch 8 incremented the account to epoch 9. The user then signs in legitimately and receives a new remember-me at epoch 9. A slow retry consumer calling `removeUserTokens(username)` without checking generation can delete that brand-new token too.

If product requirements call for preserving new credentials, use conditional revocation by generation or trustworthy issuance time, paired with race synchronization. Standard repository APIs only delete by user; epoch-aware revocation is an explicit extension to implement.

Another option is deferring issuance of new remember-me credentials until cleanup reaches the required state. That is a UX and availability decision to express explicitly in policy.

### 13.4. Completion Status Must Reflect Reality

Distinguish at least these milestones: credential updated, grant consumed, old-credential invalidation enforced, and data cleanup finished. If lag exists, events, dashboards, and messages must use semantics matching the milestone actually reached.

## 14. Required Test Scenarios

Testing remember-me in recovery must verify actual authentication behavior, not just that a token-deletion method was invoked.

| Scenario | Outcome to Prove per Policy |
| --- | --- |
| Remember-me used prior to recovery | Standard endpoints work at the permitted privilege level |
| Remember-me accessing MFA-removal action | Cookie cannot serve as sole proof to complete |
| Public forgot-password request sent | Does not automatically revoke credentials of an unverified account |
| Password recovery succeeds | Old credentials are rejected per active mechanism |
| MFA/passkey recovery without password change | Old tokens are still revoked per policy; do not rely on password hash changing |
| Token-based after password update | No node continues accepting old password value |
| Persistent token after password change | Business flow actually revokes records for the target account |
| Persistent token deleted while session exists | Surviving sessions are checked and handled separately |
| Browser A logged in, recovery targets B | Does not mistakenly delete A's system-wide credentials instead of B's |
| Identical username in two tenants | Affects only the right account/tenant scope |
| Cookie with legacy path or name | Response clears the exact cookie variants needing cleanup |
| Cookie-clearing response lost | Old cookie still fails authentication via server-side revocation |
| Auto-login concurrent with recovery | Cannot grant privileges past the committed revocation boundary |
| Cleanup event duplicated or delayed | Neither revives old credentials nor mistakenly revokes new ones |
| Repository failure during recovery | Does not report revocation complete before completion conditions hold |
| Sign in again after recovery | Issues new remember-me only at policy-allowed milestones |

### 14.1. Do Not Let Mocks Hide the Auto-Login Path

`@WithMockUser` or the `user(...)` request post-processor injects a pre-built authentication for tests. They are helpful for certain authorization checks, but they do not prove a remember-me cookie was decoded, looked up in the repository, and handled correctly. Spring supports passing custom authentications when testing specific trust levels. See [Spring Security — Testing Authentication in MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/authentication.html).

To test auto-login, send a fresh request without an already-loaded session/authentication, carrying a real cookie issued by the test flow or a valid fixture matching the implementation. Run through the application's filter chain, then inspect results and repository/session state.

If a request already carries an authenticated session, the filter may skip the remember-me branch. A passing test in that situation does not prove the cookie was either accepted or rejected.

### 14.2. Concurrency Tests Must Control Execution Schedules

Do not merely spawn two random threads and hope to hit a race. Use synchronization in tests to pause auto-login right after token lookup, commit recovery, and then resume auto-login. The verifiable outcome is that old credentials/sessions cannot produce side effects past the revocation policy.

With epoch designs, test cases where sessions are mislabeled with the current epoch, caches retain stale epochs, and cleanup consumers arrive after a fresh login. These boundaries are commonly missed when checking only deleted row counts.

## 15. Audit and Operational Observability

Auditing should describe revocation decisions and outcomes without logging tokens or cookies. Data may include recovery request reference, properly protected account reference, scope, policy revision, before/after epoch, and per-task-group outcomes.

Example product-defined domain event:

```json
{
  "eventId": "REC-REVOCATION-0045",
  "eventType": "RECOVERY_CREDENTIAL_REVOCATION_COMMITTED",
  "recoveryRequestRef": "RECOVERY-REQUEST-0045",
  "subjectRef": "ACCOUNT-0045",
  "scopeRef": "TENANT-SCOPE-A",
  "policyRevision": "recovery-policy-r12",
  "rememberMeAction": "REVOKE_PREVIOUS_CREDENTIALS",
  "securityEpochBefore": 8,
  "securityEpochAfter": 9,
  "sessionCleanup": "OUTBOX_PENDING",
  "occurredAt": "2030-04-10T09:30:00Z"
}
```

This example is appropriate only if the product actually implements an epoch mechanism and has committed the corresponding revocation. Never emit an event with such semantics simply because a controller endpoint was called.

Never log `remember-me` cookie values, recovery tokens, OTPs, passwords, or raw `Cookie`/`Set-Cookie` headers. Correlation identifiers also need proper access control because they can link back to user records.

Useful design signals to monitor include repository errors, rejected auto-logins after recovery, cleanup lag, requests carrying stale epochs, premature remember-me issuance rates, and cross-node divergence.

A token mismatch should be handled per implementation and incident workflow, without jumping to the conclusion that every mismatch proves cookie theft. Concurrent requests, stale tabs, or state-distribution glitches may need investigation. Alerts and messages should distinguish observed technical events from root-cause conclusions.

## 16. Integration Pitfalls to Avoid

| Practice | Problem | Better Design Direction |
| --- | --- | --- |
| Changing only the password | Does not guarantee persistent tokens were revoked | Manage remember-me credentials per implementation and policy |
| Clearing cookie only in current browser | Copies on other devices can still be replayed | Require server-side revocation checks |
| Deleting only persistent login records | Already-created sessions may stay valid | Handle sessions and other tokens per recovery scope |
| Using current principal to identify recovery account | May confuse browser account with grant subject | Load target account from verified recovery request |
| Rotating persistent service key to revoke one user | Not a per-user persistent record deletion mechanism | Use targeted revocation operations |
| Treating `authenticated()` as fresh verification | Remember-me can satisfy authenticated status | Separate trust, freshness, factors, and operation authority |
| Self-elevating authentication after reset | Can grant full privileges without sufficient proof | Use proper authentication flows or scoped grants per policy |
| Deleting tokens as soon as someone requests reset email | Creates unverified account disruption vector | Define proper revocation trigger and abuse controls |
| Trusting `@Transactional` to block in-flight auto-logins | Auth paths may not share the same synchronization | Design revocation boundaries and test races |
| Retrying full token deletion without epoch checks | May delete valid newly issued credentials | Scope revocation or coordinate new-issuance milestones |

Remember-me must be treated as a login credential with its own lifecycle. Whenever recovery alters an account's trust foundation, the system must decide explicitly which credentials lose validity, which sessions are restricted, and the conditions for issuing new state. Spring Security supplies the integration points; end-to-end correctness depends on coordinating them with recovery proof, account identity, and the product's revocation mechanisms.
