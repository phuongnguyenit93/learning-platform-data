# SingleSignOn Valve in Appropriate Deployment Scopes

When an organization runs multiple Java web applications under the same Apache Tomcat virtual Host, users may otherwise have to log in again each time they switch from one application to another. Tomcat's **SingleSignOn Valve** allows reusing **Servlet container-managed authentication** results across web applications within an appropriate scope, letting users access protected areas without repeatedly re-entering credentials.

Most importantly, this is a **Tomcat Host-level SSO mechanism**, not a centralized identity system that automatically spans arbitrary domains, servers, or frameworks. It does not replace a Realm, does not replace per-application authorization, does not automatically share `HttpSession`, and is not equivalent to an Identity Provider using OpenID Connect (OIDC) or SAML.

This lesson focuses on applicability scope, authentication flows, Valve, Realm, and web application configuration, cookies, logout, reverse proxies, clustering, and verifying real behavior before production rollout.

## 1. The problem and fundamental limits

Suppose two applications are deployed under the same virtual Host:

```text
https://apps.example.test/hr/       -> hr.war
https://apps.example.test/reports/  -> reports.war
```

Both use **container-managed authentication** and a consistent Realm configuration. A user logs in to view `/hr/private/home`, then navigates to `/reports/private/dashboard`. When the SingleSignOn Valve works as designed, Tomcat recognizes that the user has already authenticated and does not prompt for a password again when accessing protected resources in the second application.

What you **must not** infer from this example:

- `hr.war` and `reports.war` do not automatically share session attributes.
- A user permitted to view HR data is not automatically authorized to view financial reports; each app still enforces its own security constraints and role checks.
- Two apps at `hr.example.test` and `reports.example.test` do not automatically share the same Valve SSO cache, even if a cookie can be scoped across domains.
- Two independent Tomcat instances behind a load balancer do not automatically synchronize SSO state just by deploying the same WAR and sharing a Host name.
- An app storing `session.setAttribute("user", ...)` on its own does not become container-managed authentication recognized by the SSO Valve.

### 1.1. Appropriate scope

| Scenario | Does default SingleSignOn Valve fit? | Reason |
|---|---|---|
| Multiple WARs under context paths of the **same Tomcat Host** | **Potentially suitable** | Host-level Valve shares container authentication results within that Host |
| WARs sharing a Realm and Servlet security constraints | **Key prerequisite** | Identity/role lookup must be consistent, and apps must participate in container auth |
| Each app keeps its own `HttpSession` | **Still suitable** | SSO does not require session attributes to match |
| Multiple virtual Hosts on one Tomcat | **Not automatic** | Each Host has its own Valve/cache scope |
| Multiple Tomcat nodes behind a load balancer | **Requires extra design** | Must account for state replication/cluster SSO, cookies, routing, and failover |
| Spring Security app handling its own login/bearer tokens | **Not automatic** | Authentication is not necessarily registered with Tomcat's Authenticator |
| Microservices, multiple domains, multiple languages | **Usually not a general fit** | Consider OIDC/OAuth 2.0 or SAML via an Identity Provider |

Deciding to use the SSO Valve must start from deployment architecture and current authentication mechanics, not merely a requirement for "single sign-on."

## 2. How Valve, Realm, Authenticator, and HttpSession work together

To understand Tomcat SSO, distinguish four components:

| Component | Role | What it does not do |
|---|---|---|
| **Realm** | Authenticates identity, provides `Principal` and user roles | Does not manage SSO across all Hosts or applications |
| Webapp **Authenticator** | Executes BASIC, DIGEST, FORM, CLIENT-CERT, or container-supported flows | Does not grant access outside the app's security constraints |
| Host **SingleSignOn Valve** | Links/reuses container authentication results across Contexts on that Host | Not a user directory, IdP, or shared session store |
| Per-Context **HttpSession** | Stores session state inside that specific application | Not shared across other webapps by default |

In Tomcat, Valves sit in the container pipeline. `SingleSignOn` is typically configured under `<Host>` so Contexts on that Host pass through SSO recognition. Upon successful authentication, the container links the identity to an SSO identifier and a browser cookie. On subsequent access to another application, that application's Authenticator can reuse the known identity per Tomcat and Realm rules.

```mermaid
flowchart TD
    C[Browser] --> H[Tomcat Host: apps.example.test]
    H --> V[SingleSignOn Valve]
    V --> A[Context /hr: Authenticator + security constraints]
    V --> B[Context /reports: Authenticator + security constraints]
    A --> R[Shared / consistent Realm]
    B --> R
    A --> SA[Separate HttpSession for /hr]
    B --> SB[Separate HttpSession for /reports]
    V --> SSO[Host-level SSO state]
```

The diagram intentionally keeps the two webapps' `HttpSession` instances separate. The Valve shares **authentication** information; each Context retains its own session lifecycle, permissions, and application data.

## 3. Login and accessing the second application

Example using container FORM authentication:

```mermaid
sequenceDiagram
    participant B as Browser
    participant H as Host SingleSignOn Valve
    participant A as /hr Authenticator
    participant R as Realm
    participant C as /reports Authenticator
    B->>A: GET /hr/private/home (unauthenticated)
    A-->>B: /hr login form
    B->>A: POST j_security_check
    A->>R: Authenticate account
    R-->>A: Principal and roles
    A->>H: Register identity in SSO
    H-->>B: SSO cookie + app session cookie
    B->>C: GET /reports/private/dashboard (with valid cookie)
    C->>H: Look up SSO entry
    H-->>C: Known container identity
    C->>C: Check /reports roles/constraints
    C-->>B: 200 if permitted; 403 if insufficient permissions
```

This is a conceptual flow. Exact internal exchanges vary by Authenticator and Tomcat version. Core points:

1. Application A defines a protected resource; when the client is unauthenticated, the Authenticator initiates login.
2. The Realm verifies credentials and establishes the `Principal` and roles.
3. `SingleSignOn` Valve binds the authentication result to Host-level SSO state.
4. The browser sends the appropriate cookie when calling Application B within the same scope.
5. Application B must configure compatible container-managed authentication to leverage SSO; once it receives the `Principal`, B still checks its own roles and constraints.

If the Realm identifies the user yet does not grant a role B requires, B can return `403 Forbidden` even though the user **did not have to log in again**. That properly separates *authentication* (who you are) from *authorization* (what you may do).

## 4. Configuring SingleSignOn Valve at the Host level

Illustrative `conf/server.xml` snippet showing an Engine with a shared Realm and a Host with the SSO Valve:

```xml
<Engine name="Catalina" defaultHost="apps.example.test">
    <Realm className="org.apache.catalina.realm.LockOutRealm">
        <Realm className="org.apache.catalina.realm.UserDatabaseRealm"
               resourceName="UserDatabase" />
    </Realm>

    <Host name="apps.example.test"
          appBase="webapps"
          unpackWARs="true">
        <Valve className="org.apache.catalina.authenticator.SingleSignOn" />
    </Host>
</Engine>
```

**This is a structural illustration, not a complete `server.xml` file.** The `UserDatabaseRealm` example relies on a properly declared global JNDI `UserDatabase` resource. It suits explanation or controlled testing; production deployments should select a Realm and identity store satisfying organizational password hashing, lifecycle, monitoring, and governance policies. Never put plaintext passwords or production accounts into illustrative files.

Placement notes:

- Place `<Valve className="org.apache.catalina.authenticator.SingleSignOn" />` inside the `<Host>` containing the Contexts participating in SSO.
- Configure the shared Realm on the Engine or an appropriate container level so Contexts resolve identities consistently. Never let one Context silently override with an incompatible Realm while still expecting uniform SSO.
- Do not create two independent Valves on two Hosts expecting them to share a cache.
- Edit the `server.xml` of the **actually running Tomcat instance**, typically `$CATALINA_BASE/conf/server.xml` when `CATALINA_BASE` is separated from the install directory.
- After modifying Valve/Realm, apply the restart or deployment workflow supported by your Tomcat version without taking all backends down simultaneously.

Attributes of `SingleSignOn` Valve (such as cookie domain settings or reauthentication behavior) must be checked against documentation for your **exact Tomcat version**. Never copy attributes from another release or assume defaults never change.

### 4.1. Why not place SingleSignOn Valve inside each Context?

This Valve exists to coordinate multiple Contexts under one virtual Host. If each webapp kept an isolated Context-level SSO cache, they could not share authentication state as intended. Host-level configuration lets a single Valve observe requests across all Contexts on that Host.

### 4.2. Shared Realm is a critical requirement

Suppose `/hr` checks accounts in a `UserDatabase` while `/reports` queries a separate LDAP directory with incompatible Principal names or roles. Knowing an authenticated identity in SSO does not ensure the second app interprets that identity under the same policy. Misaligned authorization or unexpected access can result.

The organization should define:

- Which identity source is authoritative (Engine/Host Realm or consistently controlled configuration).
- How Principal names and roles map across webapps.
- Whether disabled accounts or changed roles update existing logged-in sessions.
- Which applications require reauthentication/MFA or stronger auth before sensitive actions.

The SSO Valve does not implement real-time permission revocation on its own; immediate revocation or step-up authentication must be designed at the appropriate security layer.

## 5. Configuring container-managed authentication in each WAR

Adding the Valve to the Host alone is insufficient. Applications must actively use container-managed authentication. Example in `/hr`'s `WEB-INF/web.xml`:

```xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>HR private pages</web-resource-name>
        <url-pattern>/private/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>employee</role-name>
    </auth-constraint>
    <user-data-constraint>
        <transport-guarantee>CONFIDENTIAL</transport-guarantee>
    </user-data-constraint>
</security-constraint>

<login-config>
    <auth-method>FORM</auth-method>
    <form-login-config>
        <form-login-page>/login.jsp</form-login-page>
        <form-error-page>/login-error.jsp</form-error-page>
    </form-login-config>
</login-config>

<security-role>
    <role-name>employee</role-name>
</security-role>
```

For `/reports`, use a similar setup with its own role, such as `report_viewer`. SSO propagates the authenticated identity; **each WAR continues to enforce access** using its own constraints and Realm roles.

For Servlet container FORM authentication, the login page submits to `j_security_check`:

```jsp
<form method="post"
      action="${pageContext.request.contextPath}/j_security_check">
    <label for="user">Username</label>
    <input id="user" name="j_username" autocomplete="username" required>

    <label for="pass">Password</label>
    <input id="pass" name="j_password" type="password"
           autocomplete="current-password" required>

    <button type="submit">Sign In</button>
</form>
```

This illustrates FORM field names and endpoint conventions, not a complete production login page. Production UIs must enforce HTTPS, prevent XSS, rate-limit attempts, avoid leaking account existence in error messages, and apply CSRF controls fitting the auth architecture. Start from a protected URL so the container can save the original request and restore navigation post-login.

### 5.1. BASIC, FORM, and other mechanisms

`SingleSignOn` Valve is designed to work with Tomcat Authenticators and container-supported authentication schemes, including BASIC, DIGEST, FORM, and CLIENT-CERT depending on version capabilities.

However, if apps roll custom login logic—such as writing `userId` into `HttpSession` and rendering menus manually—the SSO Valve has no knowledge of that authentication. Likewise, a `Bearer` token validated inside a framework Filter is not automatically registered as a Tomcat container Principal/SSO entry. Having a `JSESSIONID` cookie does not prove the user passed through container authentication.

With Spring Security, Jakarta Security/JASPIC, or gateway auth, verify the actual integration point. Never add the Valve and claim SSO works unless the container Authenticator participates in the flow.

## 6. How does the SSO cookie differ from HttpSession cookies?

Tomcat normally uses an SSO cookie named **`JSESSIONIDSSO`** when `SingleSignOn` Valve operates in cookie mode. Meanwhile, each application retains its own **`JSESSIONID`** session cookie bound to its own Context (or a configured custom cookie name).

| Cookie or state | Scope and responsibility | Holds all user session data? |
|---|---|---|
| SSO identifier, typically `JSESSIONIDSSO` | Lets Host/Valve recognize linked container authentication state | Not a session attribute store for WARs |
| `JSESSIONID` of `/hr` | Binds requests to the HR app's `HttpSession` | No; session data lives server-side/in Manager per config |
| `JSESSIONID` of `/reports` | Binds requests to the Reports app's `HttpSession` | No; separate session for the Reports Context |

A browser can hold multiple cookies named `JSESSIONID` with different `Path` values—one scoped to `/hr`, another to `/reports`. The SSO cookie may carry a broader Host-level path. **Never guess exact `Path`, `Secure`, `SameSite`, or `Domain` solely from cookie names**; inspect actual `Set-Cookie` headers and Tomcat/Context settings.

```text
Browser
  ├── SSO cookie             -> Host-level container identity
  ├── /hr JSESSIONID         -> HR-specific session
  └── /reports JSESSIONID    -> Reports-specific session
```

SSO does not synchronize `cart`, `preferences`, `csrfToken`, or Java objects in `HttpSession` across two WARs. If apps must share business data, use properly authorized APIs, databases, or shared stores rather than treating SSO cookies as a data channel.

### 6.1. `cookieDomain` does not equal cross-host SSO

Some versions/configs allow setting the SSO cookie domain. Broadening `Domain` only affects **which hostnames the browser sends the cookie to**. It **does not** make distinct Hosts or JVMs share an SSO cache, Realm, linked sessions, or logout state.

For example, `hr.example.test` and `reports.example.test` are typically treated by Tomcat as two separate virtual Hosts when configured independently. Even if the browser sends a broad-domain cookie to both, the second Host still needs visibility into that SSO identifier and matching auth policy. Never widen cookie domains just to try "getting SSO working": wider cookie scope exposes the credential to more apps and subdomains.

## 7. Shared authentication is not shared authorization

At the Servlet layer, an application can read the container-authenticated identity:

```java
Principal principal = request.getUserPrincipal();
String username = principal == null ? null : principal.getName();

boolean canViewReports = request.isUserInRole("report_viewer");
```

`getUserPrincipal()` reflects the identity attached to the request by the container. `isUserInRole()` depends on Role/Realm mapping and security configuration. Two applications can share a `Principal` yet enforce distinct constraints:

- `/hr` allows `employee` to view the staff directory.
- `/reports` restricts summary reports to `report_viewer`.
- `/admin` demands `administrator` and stronger authentication controls.

Logging in once does not automatically grant all three roles. Protect every sensitive endpoint with security constraints/authorization at the right layer, even when the user already holds a valid SSO cookie. On every endpoint, distinguish `401`/login redirect when unauthenticated from `403 Forbidden` when authenticated without permission.

### 7.1. Permissions changing after login

SSO may retain the authentication result/`Principal` for some duration. If an administrator revokes a role or disables an account, existing sessions may not immediately reflect the change depending on timing and cache/revalidation settings.

Apps requiring immediate revocation should verify live identity state at sensitive transactions, shorten authentication lifetimes, or proactively revoke affected sessions. Options like Valve/Authenticator reauthentication must be evaluated by version, performance, and security needs; never treat configuring SSO as a real-time revocation engine.

## 8. Logout and linked session lifecycles

Logout is generally trickier than login because at least two state layers exist:

1. The active web application's `HttpSession`.
2. Host SSO state and sessions of other applications linked to that identity.

Suppose a user logs into HR and then visits Reports. If HR merely calls `session.setAttribute("loggedInUser", null)`, the container SSO entry is not destroyed. The browser can still present the SSO cookie and be treated as authenticated on protected apps.

In Tomcat's SSO mechanism, invalidating a session can trigger deregistering and invalidating linked sessions per Valve/Authenticator rules. Still, **never treat "`invalidate()` in one app always equals global logout in every configuration" as a security assumption**. Actual behavior depends on Tomcat version, logout paths, Authenticator session handling, timeouts, clustering, and integrated frameworks.

Design and test a clear logout flow:

- End container authentication via the appropriate API/mechanism, such as `request.logout()` when using genuine container-managed authentication.
- Call `HttpSession.invalidate()` per app lifecycle and data needs without accidentally spawning a fresh session on the logout response.
- Verify the SSO entry/cookie no longer silently reauthenticates across remaining applications per policy.
- Ensure in-flight requests and async tasks do not proceed with sensitive actions using pre-logout cached permissions.
- For system-wide logout, confirm neither `/hr` nor `/reports` allows access to protected pages without reauthenticating.

### 8.1. Session timeout differs from explicit logout

An `HttpSession` expiring due to inactivity can be handled differently from an explicit logout. If SSO state remains valid, a new request may quietly reauthenticate in an app without showing the login form depending on Tomcat's mechanism and policy. Hence, **one WAR's session timeout does not guarantee logging out of the entire Host**.

If security policy mandates an absolute auth lifetime, global idle timeout, or reauthentication before sensitive actions, implement and test those explicitly rather than relying on `<session-timeout>` in one app's `web.xml`.

## 9. HTTPS, reverse proxies, and cookie attributes

In production, SSO applications usually run behind Nginx, Apache HTTP Server, HAProxy, or a load balancer. When TLS terminates at the reverse proxy, Tomcat receives internal HTTP traffic. Configure scheme, host, port, and secure request status accurately so redirects and cookies behave properly.

Controls to verify:

- Login flows and all protected pages travel strictly over HTTPS from clients; HTTP-to-HTTPS redirects are safe.
- SSO and session cookies set `Secure`, `HttpOnly`, and `SameSite` matching the real architecture and Tomcat/Context capabilities.
- Cookie domain and path stay as narrow as the intended SSO flow permits; avoid opening `Domain` to all subdomains needlessly.
- Reverse proxies forward accurate host/scheme through a trusted mechanism (such as `RemoteIpValve`/Connector proxy attributes).
- Trust `Forwarded`/`X-Forwarded-*` headers only from authorized proxies; never accept client-forged headers from the Internet to decide `isSecure()`, redirects, or absolute URLs.
- Never log `Cookie`, `Set-Cookie`, `Authorization` headers, form passwords, or SSO identifiers in access logs/traces.

Common failure mode: the browser visits `https://apps.example.test/hr/`, yet Tomcat thinks the scheme is HTTP and issues redirects to HTTP or omits expected cookie flags. Fix the trust boundary and proxy config instead of disabling `CONFIDENTIAL` or removing `Secure` from cookies just to "make it work."

### 9.1. Inspecting cookies without exposing credentials

When debugging in browser Developer Tools, inspect `Set-Cookie` responses after login and request cookies sent to App B. Record only cookie name, `Path`, `Domain`, `Secure`, `HttpOnly`, `SameSite`, and presence/absence; **completely redact cookie values** from tickets, screenshots, and logs.

A stale SSO cookie sitting in the browser that no longer maps to a Valve entry can trigger re-login prompts. Conversely, an overly broad cookie scope or missing security flags widens session exposure.

## 10. Multi-instance Tomcat deployments and clustering

The standard `SingleSignOn` Valve stores its state in memory within a single Tomcat instance/Host. If two identically configured backends run in separate JVMs, an SSO identifier created on Node A is not automatically recognized by Node B.

```mermaid
flowchart TD
    U[Browser with SSO cookie] --> LB[Load balancer]
    LB --> A[Tomcat node A: Host + SSO cache A]
    LB --> B[Tomcat node B: Host + SSO cache B]
    A -.->|No shared state by default| B
    A --> R[Realm / identity source]
    B --> R
```

This causes "logged in, yet randomly prompted again" when the load balancer routes requests to another node. Sticky sessions reduce symptoms in some setups, yet they do not replace shared SSO state, do not provide failover, and do not solve all multi-Context routing cases.

With Tomcat clustering, certain versions provide **ClusterSingleSignOn Valve**, such as `org.apache.catalina.ha.authenticator.ClusterSingleSignOn`, to coordinate SSO state across nodes. Consult documentation for your exact Tomcat release, Cluster configuration, and replication settings; **merely swapping the Valve class name is not enough for working cluster SSO**.

Scenarios you must test:

1. User logs in on Node A, then requests another application routed to Node B.
2. Node A restarts or drops offline while the user still holds the SSO cookie.
3. One Context's session expires while another Context's session stays alive and behaves per policy.
4. Logging out on Node B clears corresponding authentication state on Node A.
5. Network replication lags or partitions; verify how the system behaves when SSO validity is uncertain.
6. A role or account is revoked: verify nodes do not keep trusting cached Principals.

**SSO replication does not replicate `HttpSession`.** If the HR app needs session state preserved across failovers, configure a separate Manager, session persistence/replication, or external store. SSO propagates identity only, not objects stored inside each WAR's session.

## 11. When to use OIDC/SAML instead of the Valve

`SingleSignOn` Valve fits best when apps share a Tomcat Host and use container-managed authentication over a centrally administered Realm. For broader needs, an Identity Provider (IdP) is usually superior.

| Requirement | SingleSignOn Valve | OIDC/SAML with IdP |
|---|---|---|
| Two WARs on same Host/Realm, container-managed auth | Simple, potentially suitable | Workable, though adds more components |
| Apps on different domains or different platforms | Not a general solution | Designed for cross-system identity federation |
| MFA, step-up auth, centralized account lifecycle | Requires extra policies/integration | Typically built into the IdP |
| APIs/mobile apps consuming access tokens | Does not replace token-based auth | OIDC/OAuth 2.0 covers these flows natively |
| Framework-managed app logins | Not automatically compatible | Libraries/frameworks natively support federation |
| Federated identities across organizations | Outside the Valve's goal | Built for federation protocols |

Never build a homemade IdP by sharing Tomcat cookies across multiple domains. Cookies, CORS, and reverse proxies merely transport requests; they do not replace protocol validation, token signatures, issuer/audience checks, nonce/state, logout, and the trust model of a real federation system.

## 12. Integration testing workflow for SSO

Before enabling SSO in production, deploy two test WARs with explicit security constraints under the same Host, such as `/hr` and `/reports`. Use a clean/incognito browser, and note both WAR build IDs and the target hostname.

### 12.1. Successful login scenario

1. Open `https://apps.example.test/hr/private/home` with no cookies.
2. Verify the container serves HR's FORM login page.
3. Log in with a test account holding both `employee` and `report_viewer`.
4. Verify HR access succeeds and the browser receives session and SSO cookies per config.
5. Open `https://apps.example.test/reports/private/dashboard` in the same browser profile.
6. Confirm no password prompt appears and Reports sees the expected identity/roles.
7. Verify a separate incognito profile is still challenged for login; do not mistake shared browser profiles for SSO bugs.

### 12.2. Authorization scenario

Log in with an account holding only `employee` and not `report_viewer`. HR should succeed, whereas Reports must deny resources requiring `report_viewer`. **If both allow access regardless of roles, that is an authorization vulnerability, not SSO working.**

### 12.3. Logout and expiration scenarios

- Log out of HR, then revisit both HR and Reports; verify behavior matches your global logout policy.
- Let HR's session time out while Reports stays active, observing Tomcat's reauthentication behavior.
- Log in again and confirm session IDs rotate properly without retaining stale sessions.
- Trigger login and logout concurrently in two tabs; ensure stale requests cannot mutate sensitive data post-logout if policy requires immediate revocation.

### 12.4. Wrong Host, wrong Realm, and failover scenarios

- Move App B to a different virtual Host in test; confirm SSO from Host A's Valve does not leak across automatically.
- Temporarily misalign App B's Realm to verify auth/authz failure modes, then restore matching configuration.
- In a cluster, log in on A, route to B, restart A, and log out while on B.
- Test TLS termination and reverse proxies rewriting hostnames/paths; verify cookies do not vanish or leak to unintended targets.

## 13. Diagnosing SSO failures

| Symptom | Possible cause | What to check |
|---|---|---|
| Logged into HR yet Reports prompts for password | Apps on different Hosts, B lacks container auth, SSO cookie unsent, or Valve missing state | Inspect virtual Hosts, Context security constraints, cookie `Path`/`Domain`, and redacted request traces |
| `JSESSIONID` present yet no SSO behavior | App-managed session only, no container login/SSO registration | Inspect FORM/BASIC Authenticator, Realm, and Host SSO Valve |
| Login succeeds yet Reports returns `403` | Realm does not grant Reports' required role or mapping mismatches | Compare `security-constraint`, `Principal`, and `isUserInRole` in test |
| Only some backends re-prompt for login | SSO cache not shared across Tomcat nodes | Check backend ID, sticky routing, `ClusterSingleSignOn`, and replication |
| Logged out of HR yet Reports stays accessible | Logout only cleared HR attributes/session or failed to clear SSO state | Check `request.logout()`, invalidation, session linkage, and post-logout tests |
| User keeps old privileges after role change | `Principal`/SSO/session caches roles | Check revalidation, revocation strategy, and transaction-level checks |
| HTTPS redirect loop or lost cookies | Tomcat misreads scheme/secure behind proxy | Check trusted proxy, connector attributes, `Secure` cookies, and `CONFIDENTIAL` |
| Some subdomains work, others fail | Cookie `Domain`/`Path` and virtual Host/cache mismatch | Check Host scopes rather than relying solely on `cookieDomain` |
| SSO works in dev yet breaks in production | Different Realm, proxy, Host, Tomcat version, or clustering setup | Compare saved deployment/config artifacts and smoke-test each backend |

When diagnosing, inspect container authentication/Realm/Valve logs at an appropriate level in authorized environments, alongside access logs carrying request IDs and backend IDs. Never print usernames/passwords, SSO IDs, or session IDs. If temporarily enabling debug logging, restrict its scope and duration, and restore safe log levels afterward.

## 14. Monitoring, configuration changes, and rollback

With `SingleSignOn` Valve, monitor both login UX and system impact:

- Login success/failure rates, Realm verification latency, and retry rates.
- Frequency of App B re-prompting for login after App A login (measured via anonymized events).
- `401`/`403`/login-redirect rates broken down by Context, Host, and backend.
- Logout completion per policy, including verification across linked apps.
- Cache/replication errors when running clustered SSO.
- Permission revocation effectiveness when locking accounts, altering roles, or logging out.

Production change procedures should include:

1. Back up `server.xml`, Realm configs, security constraints, and routing rules before editing.
2. Reproduce in an equivalent staging environment: login → switch Context → authorization → logout → re-login.
3. Roll out node-by-node, preserving remaining capacity; drain requests cleanly when restarting.
4. Smoke-test with a clean browser profile and both authorized and under-privileged test accounts.
5. Watch for spikes in login redirects, `403` responses, and session errors post-rollout.
6. On failure, revert to the last known good config, evaluate existing cookie/session states, and require re-login if warranted.

Do not force all users to retain old sessions across a major auth change when security policy requires revocation; conversely, never purge every session arbitrarily to mask an uninvestigated cookie-domain bug.

## 15. Design acceptance checklist

- [ ] Webapps genuinely reside under the **same Tomcat virtual Host**; hostnames, aliases, and Context paths verified.
- [ ] `SingleSignOn` Valve sits on the proper Host; never expect a Context-level Valve to share auth across Contexts.
- [ ] Applications use compatible container-managed authentication with explicit security constraints.
- [ ] Realm/`Principal`/role mappings align across Contexts while role enforcement stays isolated per app.
- [ ] SSO cookie distinguished from per-app `JSESSIONID`; SSO not confused with session attribute sharing.
- [ ] Cookies enforce `Secure`/`HttpOnly`/`SameSite`/`Path`/`Domain` per policy and travel strictly over HTTPS.
- [ ] Reverse proxies pass trusted host/scheme; arbitrary client `X-Forwarded-*` headers are never trusted.
- [ ] Multi-node setups tested for shared SSO state, sticky routing, failover, replication, and logout.
- [ ] Global logout, session timeout, role revocation, and client disconnect are defined and tested—not assumed.
- [ ] SSO Valve is not relied upon for IdP, OIDC/SAML, MFA, or cross-domain identity tasks outside its scope.
- [ ] Secret-free logs/metrics, clean-browser tests, and config rollback plans are ready.

## Conclusion

`org.apache.catalina.authenticator.SingleSignOn` lets web applications protected by **Tomcat container-managed authentication** reuse identity within an appropriate **virtual Host** scope. Operating it safely requires placing the Valve on the right Host, maintaining a consistent Realm, declaring security constraints in each WAR, and protecting cookies and HTTPS. SSO shares only Tomcat's authentication state; it does not share `HttpSession`, grant cross-app permissions, or solve cross-host, multi-node, or federated identity out of the box. Choose the SSO Valve strictly where architecture fits, and always verify **login, authorization, logout, timeouts, failover, and permission revocation** before running in production.
