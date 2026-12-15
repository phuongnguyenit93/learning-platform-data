# Session Fixation in IAM: Session Fixation and How to Prevent It

> **Chapter:** Session management  
> **Lesson:** Session fixation  
> **Module:** SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE  
> **Context:** Identity lifecycle management in IAM following the **Joiner–Mover–Leaver** model, connecting identity proofing, IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and revoking residual access.

## 1. What Is Session Fixation?

A user opens an administrative application before logging in. The server has already created an **anonymous session** to store UI preferences, a shopping cart, or login initiation state. An attacker knows that session's ID in advance and tricks the victim's browser into using that exact ID. After the victim logs in, the application **does not replace the session ID**, merely attaching authenticated state to the old session. The attacker then keeps sending the pre-known ID and gets recognized by the server as the victim's session.

That is **session fixation**: an attacker sets, controls, or knows a session identifier before the victim authenticates; if the application keeps using that same identifier after authentication, the authenticated session's privileges can be exercised through the pre-known ID.

Session fixation commonly occurs at **trust-level transition boundaries**, especially from anonymous to authenticated. The flaw is not necessarily a weak session ID generator: even a cryptographically strong random ID is dangerous if an attacker already knows it beforehand and the server reuses it after login.

### 1.1. Elements Required in a Typical Scenario

- The application maintains sessions or a mechanism tracking consecutive requests.
- The attacker knows or can impose a session ID that the server accepts.
- The victim uses that session ID prior to authentication.
- After the victim authenticates, the server fails to separate the authenticated session from the attacker-known ID.
- That session remains valid and no additional controls block reusing it.

Seeing a cookie named `JSESSIONID` or `SESSION` does not by itself mean a system is vulnerable. You must examine **the ID before and after authentication, server-side mappings, and whether the old ID remains usable**.

### 1.2. Why Is This an IAM Concern?

IAM governs identities and sessions to enforce permissions. If an attacker hijacks an **authenticated session**, RBAC/ABAC checks usually see the victim's identity even though the requests come from the attacker. Session fixation can turn apparently legitimate requests into unauthorized actions under the victim's privileges.

The impact is severe when the victim holds high entitlements, such as payment approver, IdP administrator, or cloud roles. Therefore preventing session fixation is part of **authentication, authorization, privileged session management, and JML deprovisioning**.

## 2. Session ID, Session Object, and Cookie Are Three Distinct Concepts

| Concept | Role | Example |
|---|---|---|
| **Session object** | Session state data stored or mapped by the server | Identity, MFA level, CSRF state |
| **Session ID** | Opaque value enabling the server to locate the session | Random string carrying no business meaning |
| **Session cookie** | Browser transport carrying the session ID | `SESSION` or `JSESSIONID` cookie |
| **Authenticated session** | Session bound to a principal and assurance level | Employee's post-login session |
| **Anonymous session** | Session not yet bound to an authenticated user | Pre-login |
| **Access token** | Token accessing resources under an OAuth profile | API bearer token, not by default a session cookie |
| **SSO session** | Login state at the IdP or federation layer | Central login session |
| **Application session** | Session specific to one application/RP/SP | ERP session after OIDC/SAML login |

Systems may store sessions server-side in memory, Redis, or databases, or use signed/encrypted state-carrying cookies. In the **server-side session ID** model, the server looks up the ID and session data; preventing fixation typically requires **swapping the ID at the authentication boundary**.

### 2.1. The ID Is a Form of Bearer Secret

When the server treats possession of the ID as proof of the session, the session ID functions as a **bearer credential**. Protect the value from leakage, enforce sufficient entropy, secure cookie transport, appropriate lifetimes, and rotate the ID upon granting login privileges.

### 2.2. Principal Differs from Session

A principal may be employee An with an immutable ID. A session is just one way An currently accesses the system. When the session is destroyed, An's identity persists; when An becomes a Leaver, multiple sessions and tokens across many systems may need simultaneous revocation.

### 2.3. Logging In Does Not Mean Keeping the Old Session

Applications may carry over non-sensitive data such as language preference or a pre-login shopping cart, yet **must never keep using the old attacker-known session identifier** to represent authenticated state.

## 3. Conceptual Session Fixation Attack Flow

The diagram below depicts a **simulated scenario for recognition and defense**, without using real accounts, domains, or tokens.

~~~mermaid
sequenceDiagram
    participant A as Attacker
    participant B as Victim Browser
    participant App as Application
    participant Store as Session Store
    A->>App: Create a valid anonymous session
    App-->>A: Session ID S0
    Note over A,B: Attacker gets victim browser to use S0
    B->>App: Pre-login request with S0
    App->>Store: Lookup anonymous session S0
    B->>App: Submit valid credentials
    App->>Store: Attach victim principal to S0 (flaw)
    App-->>B: Keep the same cookie S0
    A->>App: Send request reusing S0
    App->>Store: Lookup authenticated S0
    App-->>A: Response with victim's permissions
~~~

**The decisive defect:** ID `S0` remains the key to the session after the victim authenticates. If the application issues a new ID `S1` and ensures `S0` no longer references the authenticated session, this attack chain breaks.

### 3.1. How Might an Attacker Know `S0`?

Modeling reveals several possibilities:

- The attacker creates a valid anonymous session and tricks the victim into using that ID.
- An app/proxy layer trusts a client-supplied session ID before authentication.
- A less trusted component or subdomain can influence cookies on a shared domain.
- Legacy systems accept session IDs in URLs or query parameters.
- Injection or client-side script vulnerabilities tamper with pre-login state.

Not every vector exists in every application. Cookie-setting capabilities are constrained by browser rules around domain, path, prefixes, `Secure`, and origin; assess each environment accurately rather than assuming attackers can always plant cookies.

### 3.2. No Need to Know the Victim's Password

The victim may authenticate legitimately via IdP and MFA. If the RP/application retains the pre-auth fixated ID, the attacker may still exploit the post-auth session. **MFA increases login assurance, yet does not fix session ID reuse.**

### 3.3. Not Every Request Reusing a Cookie Is an Attack

Browsers routinely send the same anonymous cookie across multiple page loads. What matters is the **authentication boundary** and **whether the old ID can still access authenticated state**.

## 4. Distinguishing Session Fixation, Session Hijacking, and CSRF

| Concept | What Happens | Key Difference |
|---|---|---|
| **Session fixation** | Attacker knows/imposes an ID before victim logs in and ID keeps post-login access | Failure to **rotate/separate ID at auth boundary** |
| **Session hijacking** | Attacker uses someone else's authenticated session | Broad term; may result from fixation or stolen tokens |
| **Session theft** | Authenticated ID/cookie stolen via XSS, logs, network, malware | Attacker **steals** an existing secret |
| **CSRF** | Victim's browser is tricked into sending unwanted actions in their own session | Attacker usually **does not need to know the session ID** |
| **Login CSRF** | Victim's browser is logged into an attacker-chosen account | May not involve a pre-known shared session ID |
| **Session replay** | A session token/cookie is reused | Form of token reuse; source varies |
| **Session prediction** | Attacker guesses IDs due to weak entropy/patterns | ID generation flaw leading to session takeover |

### 4.1. CSRF Tokens Do Not Solve Fixation Alone

CSRF tokens defend against forged state-changing requests under their threat model. Once a session ID has been fixated and becomes authenticated, storing a CSRF token inside that session does not necessarily stop an attacker who already holds access to the session. Proper **session ID rotation** is required rather than relying on CSRF tokens.

### 4.2. `SameSite` Is Not a Complete Solution

`SameSite` cookies mitigate certain cross-site request scenarios. They **do not guarantee** a browser cannot be led into a known session, do not rotate IDs at login, and do not defend against all same-site/subdomain cases. Fixation prevention requires session lifecycle control.

### 4.3. `HttpOnly` Alone Is Insufficient

`HttpOnly` stops JavaScript from reading session cookies, yet changes nothing if the server preserves a pre-auth known ID. Other cookie manipulation paths or sources can still affect which session ID the browser sends. Defense-in-depth is needed, especially **rotating the ID at authentication**.

### 4.4. Session Fixation Differs from Full Account Takeover

Using one victim session does not mean the attacker knows the password, receives refresh tokens, or owns the identity permanently. Still, within that session's scope, the attacker can execute actions under the victim's privileges absent extra controls.

## 5. Where Applications Commonly Introduce Fixation

### 5.1. Creating Sessions Before Login

Applications store locale, cart, flash messages, OAuth state, or preferences in an anonymous session. After login, code merely adds a principal ID to that same session without rotating the ID.

### 5.2. Trusting Client-Chosen Session IDs

Legacy frameworks or custom code accept an ID missing from the session store and initialize a new session under that caller-supplied ID. That differs from accepting only server-generated IDs; never trust arbitrary strings as session identifiers.

### 5.3. URL-Based Session Tracking

If session IDs appear in URLs, queries, path parameters, bookmarks, logs, or `Referer` headers, accidental leakage and ID imposition become much easier. Eliminate session IDs in URLs; use secure cookies and proper `state`/`nonce` redirects.

### 5.4. Overly Broad Cookie Domains

Cookies issued with a `Domain` spanning many subdomains create exposure from less trusted sibling subdomains. Where possible, use host-only cookies and prefixes to curb cookie injection/collisions.

### 5.5. Unprotected HTTP Connections

If requests or responses carrying session cookies traverse plain HTTP, on-path attackers can observe or tamper under specific conditions. HTTPS, `Secure` cookies, and HSTS reduce this risk, yet **do not replace session rotation**.

### 5.6. XSS and Client-Side Bugs

XSS lets attackers manipulate browser behavior, alter state, or directly abuse victim privileges. Even though `HttpOnly` reduces cookie reading, XSS remains severe; apply output encoding, appropriate CSP, and minimize injection surfaces.

### 5.7. Hand-Rolled IdP/SSO Integrations

Applications implementing custom OIDC callbacks or SAML responses sometimes forget to establish a fresh application session post-authentication. The IdP may authenticate cleanly while the RP retains session fixation in its own layer.

## 6. Core Defense: Rotate the Session Identifier on Authentication

A foundational rule:

> When an anonymous session transitions to an authenticated session, the application must generate a **new, unpredictable session identifier** and ensure **the old ID can no longer look up authenticated state**.

Safe pre-auth data may be carried over, never the old session key. Exact implementation depends on the servlet container, framework, and session store design.

### 6.1. Correct Protection Flow

~~~mermaid
sequenceDiagram
    participant B as Victim Browser
    participant App as Application
    participant Store as Session Store
    B->>App: Pre-login access, cookie S0
    App->>Store: Anonymous state under S0
    B->>App: Login succeeds
    App->>App: Verify authentication succeeded
    App->>Store: Rotate session ID from S0 to S1
    Store-->>App: S0 no longer references auth state
    App->>Store: Bind principal and assurance level to S1
    App-->>B: Set-Cookie new session S1
    B->>App: Request protected resource with S1
    App->>Store: Validate S1 and authorization
    App-->>B: PERMIT/DENY per principal and resource
    Note over Store: S0 cannot access S1 auth state
~~~

### 6.2. Order Matters

Sessions must transition using the framework's safe semantics, leaving no gap where both old and new IDs point to authenticated state. Prefer built-in, well-tested framework session fixation protections rather than writing custom copy-session logic or non-transactional store edits.

### 6.3. Changing Only the Cookie Name Is Insufficient

Renaming `SESSION` to `MYSESSION` does not rotate the ID. The new value must be server-generated securely, the old mapping stripped of authenticated access, and the client sent the fresh cookie.

### 6.4. Never Keep the Old ID as an Alias

If the server lets both `S0` and `S1` resolve the authenticated principal for backward compatibility, an attacker holding `S0` still succeeds. Tests must verify **the old ID is rejected or resolves only an unprivileged anonymous state**.

## 7. Rotation at Trust-Elevation Boundaries

The primary boundary is **successful login**. Several other transitions may require swapping identifiers, spawning separate sessions, or re-verifying per threat model:

| Event | What to Consider |
|---|---|
| Anonymous → authenticated | Rotate ID; sever from pre-auth session |
| Switching to another account | Never reuse the previous user's authenticated session |
| Reauthentication after timeout | Rebind/rotate per framework and risk policy |
| MFA step-up | Swap or elevate session per policy; never just flip a flag |
| Role/privilege transition | Evaluate session lifecycle and authorization freshness |
| Impersonation/delegation | Clearly distinguish source identity, actor, and target |
| Entering PAM/admin areas | May require separate privileged session, JIT, and time bounds |
| Logout | Invalidate server session and clear matching cookies |
| Leaver/incident revocation | Terminate sessions and block other token paths per SLA |

### 7.1. Do Not Treat Every Role Change as a Fresh Login

A user switching teams may remain in a valid session. Rotating the ID alone fails if stale role/entitlement caches persist. Coordinate authorization updates, session revocation, or step-up as needed.

### 7.2. MFA Step-Up Does Not Automatically Extend All Privileges

Elevating authentication assurance does not automatically grant higher roles or extend expiring entitlements. Authorization must still check RBAC/ABAC, grant validity, and resource scope.

### 7.3. Preserving Needed Pre-Auth Data Safely

Items like a shopping cart may migrate to the new session once validated. Never copy untrusted session attributes such as `roleFlag`, `accountId`, or authorization decisions influenced by client/anonymous state.

## 8. Cookie Hardening: Reducing Fixation Exposure

Cookie attributes shrink the attack surface yet **never replace rotating the session ID at authentication boundaries**.

| Attribute | Purpose | Limitation |
|---|---|---|
| **Secure** | Browser transmits cookie only over secure channels per rules | Does not change an already-fixated ID |
| **HttpOnly** | Prevents JavaScript from reading cookie directly | Does not stop all XSS abuse |
| **SameSite** | Restricts certain cross-site requests | Primarily aids CSRF; does not replace rotation |
| **Path** | Defines URL paths where browser sends cookie | Not a security boundary across same-origin apps |
| **Domain** | Controls host/domain scope | Wide domains expose sibling subdomains |
| **Max-Age/Expires** | Browser cookie retention limit | Does not replace server-side expiry/revocation |
| **Cookie prefixes** | Browser enforces cookie-setting constraints | Helpful only when properly configured and supported |

### 8.1. Host-Only Cookies

Omitting the `Domain` attribute scopes the cookie to the issuing host. This limits interference from other subdomains compared to sharing a parent domain.

~~~text
portal.example.test          Main application
files.example.test           Another subdomain
legacy.example.test          Weaker-security subdomain
~~~

A less trusted subdomain can introduce risks if session cookies span the parent domain or servers handle cookie collisions poorly. Exact exploitability depends on browser cookie rules, prefixes, and server cookie parsing.

### 8.2. The `__Host-` Prefix

In browsers supporting cookie prefixes, a cookie starting with **`__Host-`** must satisfy:

- **`Secure`** attribute set.
- **No `Domain`** attribute.
- **`Path=/`** set.
- Set from an appropriate secure-connection context.

~~~http
Set-Cookie: __Host-SESSION=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

`HttpOnly` is an added safeguard, **not a condition specific to the `__Host-` prefix itself**.

### 8.3. The `__Secure-` Prefix

The **`__Secure-`** prefix requires `Secure` in supporting browsers, without enforcing host-only or `Path=/` like `__Host-`. When cross-subdomain sharing is unnecessary, `__Host-` usually reduces scope/collision risks better when used properly.

### 8.4. `SameSite` Policy

- **`Lax`:** permits certain top-level navigations and typically causes less UX friction than `Strict`.
- **`Strict`:** tighter restriction, yet can break SSO redirect flows.
- **`None`:** permits cross-site transmission under cookie rules, requiring `Secure` in modern browsers and still subject to other browser policies.

Choose based on OIDC/SAML flows, frontend design, and threat models. `SameSite` **never replaces CSRF tokens** or session ID rotation.

### 8.5. Browser Expiry Differs from Server Limits

Browser cookie expiration limits client retention, yet the server still needs inactivity/absolute session timeouts and invalidation. If an attacker still holds `S0` and the server still accepts `S0`, clearing the victim's browser cookie is insufficient.

### 8.6. Cookie Collisions

Browsers can transmit multiple cookies sharing the same name with different scopes. Never rely on cookie ordering for security; avoid overlapping cookie names/scopes and verify how your container resolves duplicate cookie names.

## 9. Rotation Must Be Enforced Server-Side Too

Issuing a fresh `Set-Cookie` is only half the job. The session store must ensure **the pre-auth ID can no longer resolve authenticated state post-login**.

### 9.1. Implementation Approaches

Depending on framework/session store:

1. Safely swap the identifier of the existing session.
2. Create a new session and migrate only validated attributes.
3. Invalidate the anonymous session, then create an authenticated session.
4. Use the framework's built-in session fixation protection.

Prefer officially supported, tested mechanisms. Never write custom copy routines leaving two IDs pointing to the same authenticated principal.

### 9.2. Handle Pre-Auth Data Carefully

You may preserve locale or cart items post-login, while avoiding blindly carrying over fields like `userId`, `roleFlag`, `isAdmin`, `authzCache`, `resetToken`, or anonymous-influenced data. **Rotation stops ID fixation; it does not sanitize untrusted session attributes.**

### 9.3. New IDs Must Be Unpredictable

Frameworks must use an appropriate secure random generator. Never build session IDs from usernames, emails, timestamps, or sequential counters.

### 9.4. Distributed Session Stores

When Redis/databases back multiple nodes, confirm the old ID loses validity across every node. Swapping IDs on node A while node B still accepts the old ID leaves protection incomplete.

### 9.5. Define Explicitly How Old IDs Are Handled

By design, requests carrying the old ID may get a fresh anonymous session or be rejected. What is mandatory is **never accessing an authenticated principal via the old ID**.

## 10. Spring Security and Java Servlets

Spring Security includes session fixation protection; on supporting servlet containers, it swaps IDs via its session-fixation strategy instead of requiring custom code.

### 10.1. Illustrative Spring Security Configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class WebSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {

        http.authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/public/**").permitAll()
                .anyRequest().authenticated()
        );

        http.formLogin(Customizer.withDefaults());

        http.sessionManagement(session -> session
                .sessionFixation(fixation -> fixation.changeSessionId())
        );

        http.logout(logout -> logout
                .invalidateHttpSession(true)
                .clearAuthentication(true)
        );

        return http.build();
    }
}
~~~

**Note:** This configuration illustrates servlet sessions and Spring Security API syntax for supporting versions. It is not a complete production config. SSO/OIDC, Spring Session, custom authentication handlers, and varying versions require individual testing; never assume every flow passes through this strategy automatically.

### 10.2. Servlet API `changeSessionId`

~~~java
String newSessionId = request.changeSessionId();
~~~

On supporting containers, this rotates the current HTTP session ID. Never invoke it arbitrarily on every request; let the security framework call it at exact authentication boundaries to avoid breaking CSRF/correlation state.

### 10.3. Spring Boot Servlet Cookie Properties

~~~properties
server.servlet.session.cookie.name=__Host-SESSION
server.servlet.session.cookie.secure=true
server.servlet.session.cookie.http-only=true
server.servlet.session.cookie.path=/
server.servlet.session.cookie.same-site=lax
server.servlet.session.tracking-modes=cookie
server.servlet.session.timeout=30m
~~~

Ensure `__Host-SESSION` **sets no `Domain`**, HTTPS is active, and actual `Set-Cookie` headers match. Property support/semantics depend on Spring Boot, servlet container, and Spring Session versions. The 30-minute timeout is illustrative only.

### 10.4. Custom Login Logic

If an app populates `SecurityContext` manually or uses a custom OIDC callback, verify the session authentication strategy still executes. Never trust config presence alone without testing IDs before and after login.

### 10.5. Stateless APIs

If an API is genuinely stateless, there is no server-side authenticated HTTP session to rotate in this sense. Still, bearer tokens face theft/replay, and token cookies face scope/expiry risks. Stateless **does not remove the need to manage tokens and permissions**.

## 11. Proxies, TLS, and Multiple Nodes

### 11.1. HTTPS, `Secure`, and HSTS

HTTPS protects cookies in transit; `Secure` restricts sending cookies over insecure channels; HSTS reduces downgrades where configured. These complement yet never replace rotation.

### 11.2. Trusted Reverse Proxy Headers

When TLS terminates at a reverse proxy, the app must know the trusted external scheme/host to issue cookies properly. Never trust arbitrary client-sent `X-Forwarded-Proto` or `Forwarded` headers; configure a trusted proxy boundary.

### 11.3. Never Expose Session IDs in Logs

Never record raw `Cookie`, `Set-Cookie`, `Authorization` headers, or session IDs in URLs, APM spans, or crash logs. Use a separate correlation ID for debugging; never repurpose session bearer secrets as public tracking IDs.

### 11.4. Load Balancer Stickiness

Sticky-routing cookies usually pick a backend node, not a session credential. Still, never confuse them with session authentication cookies. With distributed session stores, test both old and new IDs across nodes after failover.

### 11.5. Rotation Must Stay Consistent Under Replication Lag

If node A replaces `S0` with `S1` yet node B still sees `S0` bound to a principal, tune session store semantics or invalidation accordingly. Test concurrency and replica lag across login boundaries.

## 12. IdP/SSO and Application Sessions: Two Layers to Protect

When an app uses Single Sign-On, two sessions coexist:

1. **IdP session:** user authenticated at the Identity Provider.
2. **Relying Party / Service Provider session:** the application's local session created after validating the authentication response.

A well-protected IdP does not guarantee the RP prevents session fixation automatically.

### 12.1. OIDC Callbacks and Pre-Auth Sessions

Apps often open an anonymous session to save `state`, `nonce`, or PKCE `code_verifier` before redirecting to the IdP. After a successful callback:

1. Validate authorization response/correlation state per OIDC.
2. Validate token issuer, audience, signature, and profile rules.
3. Consume correlation state to block replay.
4. **Rotate the local session ID or create a fresh authenticated session.**
5. Bind the principal to the new session, never the known old ID.
6. Verify the old ID cannot access the new permissions.

### 12.2. `state` and `nonce` Serve Distinct Purposes

| Mechanism | Goal |
|---|---|
| **OIDC `state`** | Binds response to authorization request; helps stop login CSRF |
| **OIDC `nonce`** | Binds ID token to authentication request in applicable flows |
| **PKCE** | Binds authorization code to the client holding the verifier |
| **Session ID rotation** | Separates authenticated RP session from pre-auth ID |
| **CSRF token** | Stops forged state-changing requests under CSRF threat models |

These layers complement rather than replace each other. An app validating OIDC `state` properly can still carry an old session ID across callbacks if poorly coded.

### 12.3. SAML Also Needs RP/SP Session Governance

SAML has assertions, `InResponseTo`, `RelayState`, and its own replay protections. Yet after validating the assertion, the SP must still **never keep an attacker-known anonymous session ID as its authenticated session ID**.

### 12.4. SSO Logout Does Not Automatically Clear All Apps

A user logging out or disabled at the IdP does not mean every RP cleared its session. Require session invalidation, front/back-channel logout where supported, expirations, and resource-side permission checks. Never equate RP fixation protection at login with SSO single logout at session end.

### 12.5. SSO May Involve Multiple Separate Cookies

RP cookies, IdP cookies, proxy auth cookies, and LB cookies each have distinct issuers and lifetimes. When investigating session fixation, identify **which cookie actually establishes the authenticated principal** rather than grabbing the first cookie named `SESSION`.

## 13. RBAC, ABAC, Assurance, and Permission Lifetimes

Even with session fixation resolved, apps must enforce authorization by **principal, action, resource, context, and time**.

### 13.1. RBAC

For example, an employee holds `finance.viewer` without `finance.export`. A valid session does not grant export permissions.

~~~text
Principal: employee-1042
Session: authenticated with ID S1
Role: finance.viewer
Request: finance.report.export
Decision: DENY
~~~

If an attacker hijacks a session, narrower privileges reduce blast radius yet remain a security defect; never use RBAC as an excuse to skip rotation.

### 13.2. ABAC

A logical policy:

~~~text
PERMIT when:
    session.authenticated == true
    AND principal.status == ACTIVE
    AND session.principalId == principal.id
    AND principal.tenantId == resource.tenantId
    AND action IN effectiveGrants(principal, resource)
    AND now < session.absoluteExpiry
    AND now < applicableGrant.validUntil
    AND session.assurance >= requiredAssurance(action)
~~~

Session/principal attributes must bind to trusted authentication; resources/tenants and current entitlements must never come directly from client-controlled anonymous state.

### 13.3. MFA Step-Up Can Introduce a New Trust Boundary

When accessing money transfers or admin roles, systems may require reauthentication/MFA. Bind step-up results to the exact session and actor; evaluate rotating IDs or isolating privileged sessions per framework and risk level.

**MFA does not cure session fixation** if a pre-known ID keeps working after stronger authentication.

### 13.4. Session Role Caches Can Go Stale

A user Moves out of Finance while the session keeps stale Finance roles. Even with clean ID rotation at login, access persists unless authorization refreshes/revokes. Pair entitlement versioning, fresh policy lookups, and action-level checks.

### 13.5. Switching Tenants Is More Than Swapping a Cookie

A user may have rights in tenant A but not tenant B. Never trust a pre-login chosen `tenantId` as authority post-login. On tenant switch, validate membership and resource policies; sensitive tasks may need session binding/step-up.

## 14. How Does Joiner–Mover–Leaver Relate to Session Fixation?

The identity lifecycle governs more than accounts and roles. **Existing sessions** are live access channels that can keep permitting actions after policies or employment relationships change.

### 14.1. Joiner

When a new employee gets an identity and logs in the first time:

- The account must be verified from an authoritative HR source.
- Pre-login sessions must never carry another person's entitlements or identity.
- Rotate the session identifier upon successful authentication.
- Each app/RP must set proper principal, scope, and session policies.
- If provisioned before start date, never unlock sensitive access before policy permits.

### 14.2. Mover

An employee transfers teams, projects, tenants, or privilege tiers:

- Revoke old entitlements as of effective time.
- Update groups/roles via IdP, SCIM, or target APIs.
- Re-evaluate live sessions: revoke/re-login/refresh authz per risk.
- For admin roles, consider isolated privileged sessions and JIT.
- Never let an active session ID keep using cached Finance roles after moving to Operations.

Rotation never replaces actual target revocations/grants.

### 14.3. Leaver

Once HRIS defines Leaver `effectiveAt`:

1. Block new authentication at the IdP per policy.
2. Revoke target accounts/entitlements.
3. Invalidate active application sessions within SLA.
4. Handle OAuth access/refresh tokens and SSO sessions per provider mechanisms.
5. Check local logins, service principals, delegations, and shared links.
6. Log timestamps for requested revoke, enforced revoke, and verification.
7. Mark PARTIAL if targets remain unverified or residual access persists.

**Disabling a user at the IdP does not necessarily kill RP sessions immediately**; systems need logout propagation or resource-side status checks.

### 14.4. Users With Sessions Across Multiple Devices

A user holds sessions on a laptop, phone, and another browser. Logging out on one device does not automatically close the rest. For Leavers/compromises, support revoke-all-sessions or target-specific controls per policy.

### 14.5. JML for Service Accounts

Workloads/service accounts typically use tokens, mTLS, API keys, or workload federation rather than browser sessions. Classic anonymous-browser session fixation **may not directly apply** to every M2M flow. Still, binding identity, token issuance, principal/credential lifetimes, and revocation remain vital. Never label every service-account credential replay as Session Fixation.

## 15. Session Fixation and Privileged Accounts

An admin console might create an anonymous session pre-login just to render its form. Retaining that same ID after an administrator authenticates gives attackers massive leverage because the session carries high-impact entitlements.

### 15.1. Supporting Control Layers

- Rotate IDs after login and authentication step-up.
- Host-only, `Secure`, `HttpOnly`, and appropriate `SameSite` cookies.
- Reauthentication for risky operations.
- PAM sessions with access approvals, JIT, and timeouts.
- Server-side RBAC/ABAC checking actions/resources.
- Device/risk signals where available and compliant with privacy policy.
- Alerts on anomalous session principal/assurance transitions.
- Rapid revocation capability when compromise is suspected.

### 15.2. MFA Does Not Guarantee Session Safety

An attacker may never know the OTP yet still hold a session ID reused past MFA. That is why trust transitions must be protected even when MFA is enabled.

### 15.3. Shared Admin Accounts Hurt Auditing

If multiple people share an admin account, the server cannot tell who initiated a session; forensics and SoD weaken. Use individual named admin identities, JIT, and separate privileged sessions wherever possible.

## 16. Logout, Idle Timeout, and Absolute Lifetime

Session fixation focuses on login, yet **closing sessions** is equally critical to shrink how long old IDs stay valid.

| Control | Effect | Notes |
|---|---|---|
| **Explicit logout** | Ends session when user signs out | Invalidate on server, not just clear client cookie |
| **Idle timeout** | Expires after inactivity window | Measure activity from trusted sources |
| **Absolute timeout** | Caps total session lifetime | Never reset endlessly by activity |
| **Reauthentication** | Re-verifies identity when risk shifts | Consider rotating session ID/binding |
| **Revoke all sessions** | Cuts off all devices on Leaver/incident | Requires knowing all RPs/targets |
| **Session binding signals** | Detects anomalies | Watch for false positives when IP/device changes |
| **Authorization freshness** | Blocks revoked cached roles | Requires entitlement versioning and policy |

### 16.1. Clearing Browser Cookies Alone Is Insufficient

If the server keeps mapping `S0` and the attacker knows `S0`, another client can keep sending that ID. Logout must invalidate the server-side session object/token while clearing the matching cookie on the client.

### 16.2. Cookie Deletion Must Match Scope

Deleting a cookie generally requires matching the original **name, path, and domain semantics**. Otherwise, the browser keeps the old cookie. For host-only cookies, omit `Domain` when deleting.

### 16.3. Idle Timeout Does Not Replace Proactive Revocation

If a user becomes a Leaver at 14:00 while their session expires at 18:00, never wait four hours when policy requires immediate cutoff. Timeouts are one layer; lifecycle revocation is another.

### 16.4. Tokens and Sessions Expire Independently

OAuth access tokens, refresh tokens, IdP sessions, RP sessions, and PAM sessions have different lifetimes and authorities. Maintain an inventory and contract-based revocation rather than assuming logging out one cookie blocks every path.

## 17. Session Fixation in Redis/Database Session Stores

A multi-pod app may store session maps in Redis. If any node can still read the old ID post-login, exposure remains.

### 17.1. Items to Verify

- Post-login, does a brand-new ID appear?
- Does the old ID still have a key in the store?
- If the old ID lingers briefly, does it ever point to an authenticated principal?
- Under replication/latency, can another node accept the old ID?
- Are there distinct TTLs for anonymous vs. authenticated sessions?
- Does session serialization/migration copy untrusted attributes?
- On logout, are session entries genuinely invalidated in the store?

### 17.2. Race Conditions at the Login Boundary

Two concurrent requests carrying `S0` at login can land on two nodes. One completes authentication while the other still reads `S0`. Design session-transition semantics so `S0` can never observe authenticated state. Never rely solely on client cookie updates during parallel requests.

### 17.3. Session Store Failover

If the session store disconnects, never grant access based on an unverifiable cookie ID. Choose policy-aligned fail-safe behavior; sensitive resources must not fail open just because sessions cannot be fetched.

### 17.4. Session Serialization and Distributed Caches

Never write session IDs or principal credentials into debug logs. In distributed caches, verify TTLs and serialization metadata; stale authorization caches must invalidate whenever RBAC/ABAC changes.

## 18. Multiple Logins and Account Switching in the Same Browser

A user might log out of account A and log into account B in the same browser.

### 18.1. Prevent Session Identity Confusion

If an app reuses session A and merely swaps a `userId` field on B's login, stale data like `authzCache`, `selectedTenant`, or `delegatedApprovals` can bleed from A. Create/rotate a clean authenticated session at the boundary and wipe prior account-specific attributes.

### 18.2. Multiple Tabs

Two tabs share cookies within the same origin. If one tab logs in/out, the other tab may send requests with old or new IDs depending on timing. The server must handle this safely so stale requests never access fresh privileges via session aliases.

### 18.3. Account Switching Must Not Share One Principal Context

Every principal change requires checking identity binding, MFA/step-up, and tenant—not just swapping avatars/usernames in the UI. APIs must verify session and resource authorization independently.

## 19. Detection via Behavioral Observation

You cannot conclude safety solely by inspecting HTML or cookie flags. Measure **session IDs before and after auth** alongside old-ID access outcomes.

### 19.1. Minimum Evidence

1. Before login, observe session ID `S0` (if the app issues anonymous sessions).
2. Log in with a valid test identity.
3. Post-login, confirm the server issues/accepts a new session ID `S1 != S0`.
4. Confirm `S1` authenticates as the test identity.
5. Confirm requests carrying `S0` do NOT authenticate as the test identity.
6. Test across all relevant backend nodes and SSO callbacks.
7. After logout, confirm `S1` no longer accesses protected resources.
8. After Mover/Leaver, verify effective roles/sessions obey policy.

### 19.2. Safe ID Comparison in Tests

Never record raw session IDs in shared reports. Use placeholders `S0`/`S1` or compare directly in memory inside the test runner then discard; keep session bearer secrets out of CI logs.

### 19.3. Never Test Using Others' Accounts

Use test accounts only in authorized environments without disrupting production. Fixation checks require proper authorization and safe execution; never paste live session IDs in tickets or chat.

## 20. Session Fixation Testing Matrix

This matrix applies to test accounts in authorized environments. Every case must verify **old ID, new ID, authentication status, and protected resource response**.

| Scenario | Expected Outcome |
|---|---|
| Anonymous session `S0` pre-login | No authenticated principal |
| Successful login starting with `S0` | Issues new ID `S1 != S0` |
| Valid request with `S1` | Accesses test user's authorized resources |
| Protected resource request with `S0` post-login | Not authenticated as test user |
| `S0` absent from store | No privileges created for `S0` |
| `S0` client-chosen, never server-issued | Not accepted as authenticated session |
| Wrong-password login attempt | Never binds authenticated principal to `S0` |
| Login after MFA | Never keeps attacker-known ID across auth boundary |
| Step-up to sensitive privilege | Session/assurance binding complies with policy |
| Login via OIDC callback | Rotates local RP session ID |
| Login via SAML callback | Rotates or safely creates local authenticated session |
| Valid OIDC `state`, yet old `S0` re-sent | `S0` holds no authenticated RP state |
| Invalid/expired OIDC `state` | Callback rejected |
| Logout from `S1` | `S1` can no longer access protected resources |
| SSO logout with lingering RP session | Matches contract; never assumes auto-kill |
| Cookie missing `Secure` on production HTTPS | Flag weak configuration |
| Cookie missing `HttpOnly` | Flag script cookie-read risk |
| `__Host-` cookie sets `Domain` | Browser rejects non-compliant prefix cookie |
| `__Host-` cookie lacks `Path=/` | Browser rejects non-compliant prefix cookie |
| Cookie uses overly broad `Domain` | Assess subdomain trust and collisions |
| URL contains session ID | Flag and plan removal |
| Duplicate cookies sharing same name | Safe session selection, not ambiguous order |
| Session idle timeout elapsed | Protected resources unreachable after timeout |
| Session absolute timeout elapsed | Never extended endlessly by activity |
| Redis failover after login | `S0` still holds no authenticated principal |
| Concurrent requests with `S0`/`S1` | Zero window where `S0` receives privileges |
| User switches account A → B | Never retains A's authz state/tenant |
| User switches tenant A → B | Membership and resource authorization verified |
| Mover loses Finance role | Old session denies Finance actions |
| Leaver disabled at IdP | RP/session/token handled per SLA |
| Unexpired JWT access token after grant revoke | Access blocked per architecture/policy |
| Service principal M2M | Do not misclassify every token issue as browser session fixation |
| Direct API request bypassing gateway | Proper resource-side authz enforced |
| Old ID appears in access logs | Never leak bearer secrets |
| Cookie cleared yet server mapping stays | Test catches incomplete revocation |

### 20.1. Cover All Auth Paths

Do not test form login alone; inspect OIDC, SAML, account switching, password resets, reauthentication, MFA step-up, and custom login routes. A framework config may protect form login while a custom callback skips rotation.

### 20.2. Before/After Fixture Test Pattern

`S0` and `S1` are **internal test variables**. Assert inequality without printing them to logs:

~~~text
testSessionFixationDefense():
    browser = newIsolatedTestClient()
    anonymous = browser.get("/public/session-start")
    S0 = browser.sessionCookie()

    loginResult = browser.loginWithApprovedTestUser()
    assert loginResult.authenticated

    S1 = browser.sessionCookie()
    assert S1 exists
    assert S1 != S0

    assert protectedRequest(cookie=S1).authorizedForTestUser
    assert not protectedRequest(cookie=S0).authorizedForTestUser

    browser.logout()
    assert not protectedRequest(cookie=S1).authorizedForTestUser
~~~

If an application **creates no anonymous session** pre-login, tests should not artificially demand `S0`. Instead test that an unknown client-supplied ID is never promoted to an authenticated identity and login always mints a safe session per contract.

### 20.3. Testing Pre-Auth State Migration Boundaries

When anonymous sessions hold carts, locales, or OAuth state, verify:

- Valid carry-over data is not needlessly lost.
- Account/role/`authzCache` fields are never copied improperly.
- OIDC `state`/`nonce` cannot be replayed post-callback.
- `S0` gains zero post-login rights despite data migration.
- High-risk roles still enforce policy-mandated step-up/reauthentication.

### 20.4. Pass/Fail Must Be Server-Verified

Seeing a new browser cookie alone is insufficient. If the old ID still resolves the principal on the backend, the test must fail. Conversely, creating a new server session object that the browser never receives/sends breaks login functionality.

## 21. Audit Evidence and Anomaly Monitoring

Auditing aims to prove **the authentication boundary safely transitioned the session** and detect reuse/risk without saving raw bearer secrets.

### 21.1. Useful Events

- Anonymous session created when needed, with no principal attached.
- Authentication succeeded/failed.
- Session rotated: correlation between old session record and new authenticated state without raw IDs.
- MFA/step-up completed and assurance level.
- Principal/tenant switch.
- Session expired/invalidated/logged out.
- Leaver/incident revocation events.
- Protected resource access denied on revoked/stale IDs.
- Session store errors/replica lag potentially impacting verification.

### 21.2. Illustrative Log Without Session Tokens

~~~json
{
  "eventType": "SESSION_ROTATED_AFTER_AUTH",
  "principalRef": "employee-1042",
  "application": "finance-portal",
  "authMethod": "OIDC",
  "reason": "ANONYMOUS_TO_AUTHENTICATED",
  "oldSessionInvalidated": true,
  "policyVersion": "session-policy-v7",
  "timestamp": "2026-11-23T09:15:00+07:00",
  "correlationId": "auth-flow-2841"
}
~~~

Synthetic example. Fields like `oldSessionInvalidated` must only log `TRUE` when the system has real proof from the session store/strategy, never hardcoded for cleaner dashboards.

### 21.3. Helpful Metrics

| Metric | Signal |
|---|---|
| Share of successful logins with ID rotation | Fixation control coverage |
| Post-login old-ID request count | Identifies parallel requests or anomalies |
| Authenticated old-ID request count | Indicator of a critical defect |
| Custom auth flows bypassing strategy | Framework blind spots |
| Share of sessions with compliant cookie flags | Cookie hardening quality |
| RP sessions still active post-Leaver | Residual access |
| Revoke-to-enforced latency | Session termination SLO |
| Session invalidation failures | Server store / termination bugs |
| Redis replication lag near auth boundary | Race risk |
| Step-ups missing required MFA bypassed | Privileged access risk |
| Login successes paired with session anomalies | Investigation priority |
| Token/cookie data spotted in logs | Credential leakage risk |

### 21.4. Handling False Positives

Users opening multiple tabs, network retries, proxy caches, or requests dispatched mid-login can trigger old-ID traffic. Those requests **must never access authenticated state**, yet seeing an old ID alone does not prove an attack occurred. Analyze source, timing, and outcomes.

### 21.5. Keep Audits Minimal

Log correlation IDs, actor references, policy versions, and timestamps. Never record raw session IDs, raw `Cookie` headers, CSRF tokens, refresh tokens, passwords, or unnecessary PII. Restrict log read access too.

## 22. Responding When Session Fixation Is Discovered

Evidence that a known-before-login session ID remains usable post-authentication indicates an unauthorized access incident or severe vulnerability requiring remediation.

### 22.1. Risk Mitigation Steps

1. Reproduce in an authorized environment without spreading real session tokens.
2. Scope affected systems, endpoints, and login flows.
3. Invalidate or revoke affected sessions per incident runbooks.
4. Consider forcing reauthentication for impacted users.
5. Patch authentication boundaries to rotate IDs cleanly.
6. Audit IdP/RP settings, cookie config, and distributed session stores.
7. Review audit logs for session reuse and sensitive actions.
8. If compromise is plausible, evaluate notifications and incident response per policy.
9. Run regression tests across every auth path and cluster node.
10. Monitor for residual sessions post-deployment.

### 22.2. Renaming the Cookie Is Not a Fix

If code keeps binding the authenticated principal to the pre-auth session identifier, renaming `JSESSIONID` to `APP_SESSION` solves nothing.

### 22.3. Caution Before Invalidating All Sessions

Mass invalidation logs everyone out, affecting operations. Still, for severe flaws, containment may require it. Decide based on severity, exposure, and session privileges, with rollback and user communication plans.

### 22.4. Post-Patch Verification

Prove with old `S0`: zero privileges; with new `S1`: exact intended privileges; post-logout: `S1` loses access; post-Mover/Leaver: effective rights stay within policy. Never close incidents based on deployment alone.

## 23. Case Study: Finance Portal with SSO and MFA

### 23.1. Context

An enterprise runs Finance Portal behind an OIDC IdP. Employee An logs in via SSO, with MFA required for data exports. The app creates an anonymous session to store state prior to redirect.

Design objectives:

- Protect victims from pre-login fixated session IDs.
- RP validates OIDC `state` and tokens per contract.
- Fresh app session created post-authentication.
- `finance.viewer`/`finance.export` enforced per resource.
- Post-Leaver, RP sessions terminate within SLA.
- Audits trace actions without logging session secrets.

### 23.2. Flawed Flow

~~~text
09:00  Browser visits /finance, gets anonymous session S0
09:01  SSO redirects to IdP
09:02  User authenticates and completes MFA
09:03  RP callback validates ID token
09:03  RP keeps session ID S0 and sets principal=An   <-- BUG
09:04  Another client uses S0 to access /reports/export
~~~

If another client already knew `S0` and the server treats it as An, a session fixation exploit path exists.

### 23.3. Correct Flow

~~~text
09:00  Anonymous session S0
09:02  IdP authenticates user
09:03  RP verifies state, issuer, audience, token profile
09:03  RP rotates/creates session S1 and binds principal
09:03  Old S0 no longer references authenticated principal
09:04  Client sending S0 receives unauthenticated/denied
09:04  Browser sending S1 undergoes RBAC/ABAC for exact report
~~~

### 23.4. Incident A: Employee Changes Departments

The next day An loses `finance.export`. Even while `S1` stays active, the API must deny export under current roles/entitlements. Login-time ID rotation never replaces Mover authorization refreshes.

### 23.5. Incident B: Account Leaver

HRIS records Leaver `effectiveAt` 17:00. Disabling the IdP blocks new logins, yet the portal still holds an internal session. IAM must enforce revocation/logout propagation or entitlement/status checks meeting SLA.

### 23.6. Incident C: Multi-Node Portal

Pre-login `S0` was written on node A. Node B handles the callback and creates `S1`. Tests confirm old `S0` across both A and B holds no authenticated state, even under Redis replication lag or simultaneous browser requests.

### 23.7. Final Verification Points

- Post-auth ID differs from pre-auth ID.
- OIDC `state`/`nonce`/callback validation holds.
- Old session ID blocked at resource APIs.
- Cookies carry proper scopes and flags.
- MFA level and roles cannot be hijacked via old IDs.
- Logout, Mover, Leaver, and incident revocations have evidence.

## 24. Common Misconceptions

**"An unpredictable session ID prevents fixation."** An attacker can know a valid server-issued ID beforehand without guessing it.

**"HTTPS is enough."** HTTPS curbs eavesdropping/in-transit tampering, yet never rotates IDs at login.

**"`HttpOnly` is enough."** `HttpOnly` curbs script cookie reads, without changing authenticated ID mappings.

**"`SameSite=Strict` solves fixation."** `SameSite` helps control cross-site requests; it never replaces session ID rotation.

**"Having a CSRF token prevents fixation."** CSRF tokens defend a different threat model.

**"MFA blocks all session hijacking."** If a pre-known ID keeps working post-MFA, exposure stays.

**"OIDC `state` is verified so the RP session is safe."** `state` and ID rotation defend two different things.

**"The browser getting a new cookie is enough."** Verify the old ID cannot access server auth state.

**"Changing the cookie name changes the session ID."** Cookie names are not the rotated identifier.

**"Copying all anonymous session attributes is harmless."** Pre-auth attributes may hold attacker-influenced values.

**"Logging out means clearing the cookie."** The server must invalidate or revoke matching sessions/tokens.

**"Disabling the IdP kills every SaaS session instantly."** Not by default; handle sessions at each RP.

**"Strong RBAC means fixation doesn't matter."** Using the victim's session gives the attacker the victim's permissions.

**"Only web form logins suffer from fixation."** Custom OIDC/SAML callbacks or account switches can mishandle sessions too.

**"Stateless APIs never face session hijacking."** Lacking traditional server session fixation does not mean token theft/replay is solved.

**"An old ID reappearing always means an attacker."** It may be multiple tabs or retries; examine old-ID permissions and context.

**"Rotating IDs on every request is even safer."** Arbitrary per-request rotation triggers races, dropped state, and app bugs; rotate at proper boundaries.

## 25. Guide to Assessing a Real System

When reviewing an application, never start by assuming "having a `SESSION` cookie means fixation exists." Instead inspect the **anonymous → authenticated → authorized → logout** flow within authorized boundaries.

### 25.1. Step A — Identify Session Mechanisms

Questions:

- Are sessions stored in servlet sessions, Redis, databases, or state-carrying cookies?
- Does the app use form login, OAuth/OIDC, SAML, reverse-proxy auth, or several?
- Is an anonymous session created pre-login?
- Which cookie actually determines the authenticated principal?
- Is there URL rewriting or session tokens in queries/URLs?
- Does the app run on one node or many?

**Output:** diagram of session authorities and where IDs are generated, rotated, and invalidated.

### 25.2. Step B — Map Trust Transitions

Document every transition:

~~~text
Anonymous --> Password authenticated
Password authenticated --> MFA completed
Normal user --> Privileged admin session
User A --> User B
Tenant A --> Tenant B
Authenticated --> Logged out
Active employee --> Mover / Leaver
~~~

Each transition has distinct needs: some require ID rotation, some reauthentication, and others authorization refreshes, revocation, or new sessions. Never use one rotation call as a substitute for full lifecycle policy.

### 25.3. Step C — Measure Old-ID Behavior

In authorized tests:

1. Observe the pre-auth ID (if any).
2. Log in via every major auth flow.
3. Observe the post-auth ID.
4. Confirm the pre-auth ID maps to no logged-in principal.
5. Verify across all nodes and session stores.
6. Log out and confirm the post-auth ID is invalidated.
7. Test permissions after Mover/Leaver or grant revocation.

Do not persist raw IDs outside test-runner memory. Reports should state PASS/FAIL and non-sensitive correlation IDs.

### 25.4. Step D — Check Cookies and Network Boundaries

Inspect real `Set-Cookie` headers over HTTPS:

- Are `Secure` and `HttpOnly` present?
- Does `SameSite` fit SSO flows?
- Is `Domain` overly broad?
- If using `__Host-`, are `Secure`, `Path=/`, and no `Domain` satisfied?
- Does cookie deletion match name/path/host scope?
- Do session IDs appear in URLs, logs, or analytics?
- Do proxies mis-issue cookies by trusting client-sent forwarded headers?

### 25.5. Step E — Test Authorization After Session Transitions

After confirming rotation:

- Requests to the right tenant carry exact permissions.
- Requests to another tenant are rejected.
- Users with revoked roles cannot exercise cached permissions.
- MFA step-up never elevates an old session ID.
- RP sessions terminate per Leaver policy.
- Audits suffice to prove old IDs retained no permissions.

### 25.6. Write Specific Findings

A useful finding includes:

| Component | Example Content |
|---|---|
| Title | Authenticated session reuses pre-auth ID |
| Affected flow | Finance Portal OIDC callback |
| Precondition | Browser holds a valid anonymous session |
| Observed behavior | Old ID still maps to principal post-login |
| Expected behavior | ID changes; old ID holds no auth state |
| Business impact | Risk of unauthorized actions under victim's privileges |
| Severity factors | Admin scope, exploitability, session lifetime |
| Remediation | Session fixation protection + regression tests |
| Verification | Old/new ID checks across all nodes |
| Evidence handling | Never save raw session cookies in tickets |

Never record real user IDs or production session tokens in reports unnecessarily.

## 26. Scenario Exercises

### Exercise A — Shopping Cart Must Survive Login

An app creates a pre-login session to hold a cart. A developer fears losing the cart so they keep the same session ID after login.

**Analysis:** Cart data can be validated and migrated to a new session; there is no need to retain the old ID. Use framework-safe migration, allowlist pre-auth attributes, and verify `S0` is no longer authenticated.

### Exercise B — SSO Uses MFA Yet App Remains Vulnerable

The IdP enforces MFA and the OIDC callback validates ID token and `state`. However, the RP keeps the anonymous session ID.

**Analysis:** MFA and OIDC `state` handle authentication/correlation, not RP session fixation defense. Rotate the local session ID after the callback; `S0` must lose authenticated state.

### Exercise C — App Uses Domain-Wide Cookies

Finance portal and a legacy upload app share cookies on the parent domain. The upload app has weaker protections.

**Analysis:** Review cookie `Domain`/`Path`, how browsers handle duplicate names, and switching to host-only and `__Host-`; inspect session parsers. Still rotate IDs on login.

### Exercise D — Spring Security Configured Yet Custom Callback Unsafe

The team sees `sessionFixation changeSessionId` configured, yet login via a custom SSO callback never triggers the strategy.

**Analysis:** Never conclude from config text alone. Write tests against the real callback checking `S0`/`S1` and old-ID behavior. Route through framework-supported authentication flows rather than setting principals manually outside the security lifecycle.

### Exercise E — User Moves from Finance to Ops

The user logged in before Mover. Session ID rotated cleanly at login, yet cached Finance roles survived Mover.

**Analysis:** This is **authorization freshness / residual access** beyond session fixation. Revoke entitlements, refresh policies/sessions, or terminate affected sessions within SLA—rotation alone is not enough.

### Exercise F — Logout Only Deletes Cookie

The app returns an expired cookie while the session store keeps the authenticated mapping.

**Analysis:** The victim's browser stops sending the cookie, yet an attacker knowing the ID can still use it from another client. Logout must invalidate server-side and verify target/session controls.

### Exercise G — Two Concurrent Requests at Login

Requests A and B both carry `S0`. A finishes login and creates `S1`; B hits another node moments later.

**Analysis:** The server/store must ensure `S0` can never observe authenticated state. Test concurrency, shared stores, and consistency—not just that `Set-Cookie S1` was returned.

### Exercise H — M2M API Uses Access Tokens

A service sends OAuth access tokens to an API with no anonymous browser session.

**Analysis:** Do not label every token replay as Session Fixation. Enforce token verification, audience, issuer, scope, credential protection, and revocation, recognizing the defenses differ from pre-auth session ID retention.

### Exercise I — `SameSite=Strict` Breaks SSO

The team switches all cookies to `Strict`, breaking cross-site login redirects that lose state.

**Analysis:** Never trade away core functionality via blind cookie settings. Inspect each flow, pick valid `SameSite` settings paired with CSRF/correlation protections, and still rotate IDs once authentication succeeds.

### Exercise J — Switching Accounts in the Same Browser

User A logs out, then B logs in. The server updates display name while keeping A's authorization cache/tenant.

**Analysis:** Principal/authorization confusion risk. Invalidate or isolate session state by identity, rotate session ID, purge account-specific attributes, and reauthorize all resources.

## 27. Session Fixation Defense Implementation Checklist

1. **Inventory:** Does the app use server-side sessions, RP sessions, IdP sessions, or bearer tokens?
2. **Anonymous:** Are pre-login sessions created, and which attributes do they store?
3. **Trust:** Does the server reject client-chosen session IDs?
4. **Rotation:** Does the ID rotate when anonymous → authenticated?
5. **Invalidation:** Does the old ID lose all mapping to authenticated principals?
6. **Framework:** Are official framework session fixation protections enabled?
7. **Custom authentication:** Do custom callbacks/form logins still execute the strategy?
8. **ID entropy:** Are IDs unpredictable and free of meaningful user/tenant/timestamp data?
9. **Cookie scope:** Are wide `Domain` attributes avoided unless strictly needed?
10. **Prefix:** When using `__Host-`, are `Secure`, `Path=/`, and no `Domain` met?
11. **Secure:** Are session cookies transmitted only over secure channels?
12. **HttpOnly:** Are cookies shielded from script reading where appropriate?
13. **SameSite:** Is it SSO-compatible and paired with standalone CSRF protection?
14. **No URL tracking:** Are session IDs absent from URLs, bookmarks, and `Referer`?
15. **Proxies:** Are trusted Forwarded headers and canonical HTTPS origins enforced?
16. **Store:** Are old/new session transitions consistent across all backend nodes?
17. **Races:** Do concurrent requests around login never grant privileges to `S0`?
18. **Attributes:** Is untrusted authz/identity data prevented from migrating out of pre-auth state?
19. **SSO:** Is RP rotation after OIDC/SAML callbacks tested?
20. **OIDC:** Are `state`/`nonce`/PKCE performing their roles without replacing rotation?
21. **MFA:** Is step-up bound to the exact principal/session/assurance?
22. **Roles:** Is RBAC/ABAC enforced on resources, not just UI?
23. **Tenants:** Are sessions blocked from crossing tenant A into tenant B improperly?
24. **Timeouts:** Are policy-aligned idle and absolute lifetimes enforced?
25. **Logout:** Does server invalidation pair with properly scoped browser cookie deletion?
26. **JML Joiner:** Are privileges blocked from activating before start dates?
27. **JML Mover:** Are role caches refreshed/revoked within SLA?
28. **JML Leaver:** Are IdP and RP sessions terminated across systems?
29. **PAM:** Do admin/privileged sessions enforce step-up, JIT, and time bounds?
30. **Audit:** Is rotation/invalidation evidence captured without logging raw IDs?
31. **Monitoring:** Is authenticated reuse of old IDs detected/alerted?
32. **Incidents:** Can affected/all sessions be revoked per policy?
33. **Tests:** Are `S0`/`S1`, OIDC, SAML, account switches, multi-node, and logout tested?
34. **Recovery:** Do failovers/session-store outages avoid failing open?
35. **Documentation:** Are owners, policy versions, session lifecycles, and expected behavior documented?
36. **Governance:** Do login flow changes require mandatory regression tests?

## 28. Summary

**Session fixation** occurs when a session identifier known to or imposed by an attacker **before authentication** continues to be used by the server to identify an **authenticated session**. The flaw sits at the **trust-state transition boundary**, not merely in cookie flags or password strength.

Prevention requires coordination:

- **Rotate/create a new authenticated session ID** upon successful login.
- **Invalidate the pre-auth ID** for authenticated state across all backend nodes.
- Apply **cookie hardening** (`Secure`, `HttpOnly`, context-appropriate `SameSite`, host-only, and `__Host-` where supported).
- Control **SSO/OIDC/SAML callbacks, MFA step-up, account switching, and session attributes**.
- Verify **RBAC/ABAC, tenant boundaries, and grant freshness**, not just authenticated state.
- **Invalidate sessions on logout, Mover/Leaver, and incidents** per SLA and IdP/RP capabilities.
- Verify via **old/new-ID tests and server-side evidence**, avoiding logging raw bearer secrets.

In **Joiner–Mover–Leaver** IAM, even a properly proofed and entitled identity faces risk if session lifecycles break. **IdP, SSO, SCIM, RBAC/ABAC, PAM, and auditing** must work together so access stays effective for the right person, within the right scope, leaving no residual access after role changes or departures.

**Key takeaway:** Saying "login succeeded" is not enough. You must ensure **post-login sessions never retain a previously knowable identifier**, **the old ID cannot access authenticated state**, and sessions/tokens/grants are properly revoked once their basis ends.
