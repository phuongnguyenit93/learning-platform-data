# LockOutRealm and Failed-Login Handling Policies

## 1. Problem to solve

A login endpoint on a Java web application can face repeated password guessing using common password lists or credentials leaked from external services. Without throttling, attackers can send thousands of authentication attempts to Tomcat, creating account-enumeration risks, overloading the user store, and complicating incident detection.

In Apache Tomcat, a **Realm** is the component helping the container authenticate identities and look up user roles. **LockOutRealm** is a specialized Realm that wraps authenticating Realms, tracks failed authentication attempts by username, and rejects logins for a configured duration once a threshold is exceeded.

However, account lockout is not a silver bullet. Applied carelessly, the policy can be abused to **lock out legitimate accounts**, causing denial of service for real users. Therefore, you must understand its scope, configuration, unlock timing, multi-node behavior, and complementary protective layers.

Lesson goals:

- Distinguish failed logins, authentication, authorization, and sessions.
- Understand `LockOutRealm`'s role in Tomcat's Realm tree.
- Configure attributes such as `failureCount`, `lockOutTime`, and `cacheSize` appropriately.
- Know how to test locking and unlocking safely using test accounts.
- Identify limitations with application-managed logins, reverse proxies, multiple nodes, and in-memory caching.
- Design a failed-login policy balancing security, availability, and observability.

## 2. Authentication, authorization, and sessions are not the same thing

Concepts often confused during login flows:

| Concept | Question answered | Components potentially involved |
|---|---|---|
| Authentication | Who is sending the request? Are the credentials valid? | Realm, Authenticator Valve, user store |
| Authorization | What is the authenticated identity allowed to do? | Roles, security constraints, `isUserInRole()` |
| Session management | How is state maintained across requests? | `HttpSession`, `JSESSIONID`, Session Manager |
| Login throttling / lockout | How many login attempts may an identity make, and how is it temporarily blocked? | `LockOutRealm`, gateway, auth system |
| Audit | Who tried to log in, from where, and with what outcome? | Security logs, SIEM, metrics, alerts |

Suppose user `alice` enters the wrong password five times: `LockOutRealm` may reject subsequent attempts per its policy. That **does not mean** all previously logged-in sessions for `alice` are automatically destroyed. Revoking sessions or tokens after a security event requires separate application and IAM mechanisms.

A request returning `403 Forbidden` is not necessarily a failed login either. It may have authenticated successfully yet lacked permission to access the resource. `LockOutRealm` focuses strictly on **authenticate** outcomes, not every HTTP 401, 403, or 500 returned by the application.

## 3. Where does Tomcat's Realm sit in the HTTP flow?

In **container-managed authentication**, Tomcat protects resources based on security constraints, authentication methods, and the configured Realm.

Simplified flow:

~~~text
Client sends request to protected URL
                  |
                  v
Tomcat Connector / Catalina pipeline
                  |
                  v
Authenticator Valve (BASIC, FORM, DIGEST, ...)
                  |
                  v
LockOutRealm: check lock state
                  |
            Not locked?
             /          \
           No            Yes
            |             |
            v             v
    Reject auth       Child Realm:
                      verify credentials
                             |
                      +------+------+
                      |             |
                    Fail          Success
                      |             |
                      v             v
               Record failure   Principal/roles
                      |             |
                      +-------> Authenticator
                                     |
                                     v
                              Check permissions
                                     |
                                     v
                                  Servlet
~~~

This diagram illustrates logical responsibilities rather than asserting the exact internal method call order across every Tomcat version. With `FORM`, the container may redirect to a login page; with `BASIC`, the client receives a challenge; exact status codes and presentation depend on the authentication method.

**A Realm does not store HttpSession.** A Realm verifies credentials and returns a `Principal` or an authentication failure. Sessions may be created in a subsequent step to persist login state; session lifecycles are managed by separate components.

## 4. What is LockOutRealm?

`org.apache.catalina.realm.LockOutRealm` belongs to Tomcat's Realm subsystem and extends the Realm-composition capability of `CombinedRealm`. It can wrap one or more child Realms such as `UserDatabaseRealm`, `DataSourceRealm`, `JDBCRealm`, or Realms integrated with supported identity systems.

`LockOutRealm` has five main responsibilities:

1. Observe failed authentication attempts by the client-supplied username.
2. Use a bounded cache to store recent login-attempt state per username.
3. When failures reach the threshold, treat that username as temporarily locked for the configured duration.
4. Reject subsequent authentication attempts for locked usernames per implementation rules.
5. Allow authentication attempts again after the lockout period expires or when a valid administrative action unlocks the account.

Crucially, `LockOutRealm` operates at the **authentication boundary managed by Tomcat Realms**. If an application implements its own `/api/login` endpoint calling a database directly to compare passwords or validating JWTs inside a service without passing through a Realm, `LockOutRealm` **is completely unaware of those failed login attempts**.

Systems using Spring Security, OIDC, SAML, OAuth 2.0, or an external Identity Provider must enforce lockout policies where authentication actually happens, or explicitly integrate with that mechanism. Never install `LockOutRealm` and assume every login endpoint is automatically protected.

## 5. Scope across Engine, Host, and Context

Tomcat allows configuring Realms at multiple levels in the Catalina tree:

~~~text
Server
  └── Service
       └── Engine
            ├── Realm (shared across inheriting Hosts/Contexts)
            └── Host
                 ├── Realm (optional, can override)
                 └── Context /shop
                      └── Realm (optional, application-specific)
~~~

An Engine-level Realm serves Contexts that inherit that configuration. If a Context defines its own Realm, it can use a different authentication mechanism. Before altering policy, identify **which Realm actually governs the protected URL**.

Do not confuse configuration scope with user-database scope. Two web applications inheriting one Realm do not share session data. Conversely, an identically named account across multiple Contexts can face different login policies if those Contexts use separate Realms.

Placing `LockOutRealm` at a broad scope can impact multiple applications; consider effects on technical clients, admin consoles, automation, and end users when tuning thresholds.

## 6. Configuring LockOutRealm with UserDatabaseRealm

Example in `conf/server.xml` configuring an Engine-level Realm:

~~~xml
<Engine name="Catalina" defaultHost="localhost">
    <Realm className="org.apache.catalina.realm.LockOutRealm"
           failureCount="5"
           lockOutTime="300"
           cacheSize="1000"
           cacheRemovalWarningTime="3600">

        <Realm className="org.apache.catalina.realm.UserDatabaseRealm"
               resourceName="UserDatabase" />
    </Realm>

    <Host name="localhost" appBase="webapps"
          unpackWARs="true" autoDeploy="false" />
</Engine>
~~~

In this configuration:

- The outer Realm is `LockOutRealm`.
- The child `UserDatabaseRealm` performs authentication against Tomcat's configured `UserDatabase`.
- `LockOutRealm` layers failure counting and temporary lockouts over authentication results.
- `failureCount="5"` and `lockOutTime="300"` illustrate a threshold of five failures and a 300-second lockout per attribute semantics.
- `cacheSize` and `cacheRemovalWarningTime` govern the username tracking cache and warnings when entries must be evicted.

These values are **illustrative parameters for a test lab**, not blanket production recommendations or claims about every version's defaults. Check attributes against the documentation for your running Tomcat version, measure actual login traffic, and assess lockout DoS risk.

Place the Realm inside the exact Engine/Host/Context in use—never paste XML arbitrarily into any location. After modifying `server.xml`, restart the instance per change-management procedure; never assume editing the file changes live runtime behavior immediately.

## 7. Explaining failureCount

`failureCount` specifies the number of failed authentication attempts before a username is locked under `LockOutRealm` policy.

Example with `failureCount="5"`:

~~~text
Username: demo_user

Attempt 1: wrong password -> fail
Attempt 2: wrong password -> fail
Attempt 3: wrong password -> fail
Attempt 4: wrong password -> fail
Attempt 5: wrong password -> lockout threshold reached
Attempt 6: right password while locked -> denied
Lockout period ends -> retry permitted per Realm rules
~~~

This is a conceptual test scenario. Exact threshold handling, cache update ordering, and lockout checks should be verified on the target Tomcat version.

Too low a threshold increases lockouts of legitimate users from typos or targeted attacks on victim usernames. Too high a threshold reduces resistance to password guessing. Choose values based on risk requirements, user patterns, alerting, and complementary defenses such as MFA or gateway rate limiting.

Never use `failureCount` as a substitute for strong passwords, rate limits, secure `CredentialHandler` hashing, or credential-stuffing detection.

## 8. Explaining lockOutTime

`lockOutTime` specifies the temporary lockout duration in **seconds**. Example:

~~~xml
<Realm className="org.apache.catalina.realm.LockOutRealm"
       failureCount="5"
       lockOutTime="300">
    <Realm className="org.apache.catalina.realm.UserDatabaseRealm"
           resourceName="UserDatabase" />
</Realm>
~~~

In this example, a locked username must wait for the policy window before authenticating successfully again, unless unlocked via a supported administrative operation.

Distinguish clearly:

- **Lockout duration:** how long a username is blocked from authenticating by `LockOutRealm`.
- **Session timeout:** how long an idle `HttpSession` remains valid.
- **Credential/token expiry:** lifetime of password reset tokens, JWTs, access tokens, or other credentials.
- **Rate limit window:** interval over which an API gateway/WAF counts requests per IP or identity.

These durations address different problems. Increasing `lockOutTime` does not expire already-logged-in sessions faster or revoke valid tokens.

Production systems should offer user support for locked accounts without disclosing excessive detail that helps attackers confirm valid usernames or exact retry windows.

## 9. cacheSize and the failure tracking cache

`LockOutRealm` needs to remember failed authentication history. Its per-username cache is bounded rather than an infinite historical database.

`cacheSize` limits how many entries are retained; under heavy attempts across many usernames, older entries may be evicted per cache policy. For instance, an attack spraying bogus or random usernames can cause **cache churn**, pushing another username's tracking state out of cache and blunting the failure counter.

`cacheRemovalWarningTime` controls warning logs when entries are evicted early based on entry age or version conditions. Its purpose is signaling that the cache may be undersized for actual load. Never treat this warning as an exact attacker count or a system-wide rate-limit counter.

Operational points:

- If `cacheSize` is too small relative to active usernames, lockouts become erratic due to eviction.
- If `cacheSize` is too large, memory usage and tracking overhead grow.
- Do not simply raise `cacheSize` infinitely against attacks; block anomalous traffic near the network edge.
- Use proper login audit metrics to detect sudden spikes in distinct attempted usernames.
- Verify cache eviction warning messages in Tomcat logs for your version and environment.

An in-JVM failed-login cache is not durable audit storage. Security events should be aggregated into a log/monitoring pipeline matching retention policies.

## 10. Child Realms actually verify credentials

`LockOutRealm` does not replace a user database or password-verification algorithm. It wraps child Realms and relies on them to decide whether credentials are valid.

Options you may encounter:

| Child Realm | Identity source | Notes |
|---|---|---|
| `UserDatabaseRealm` | Configured `UserDatabase`, often used in examples/admin | Suited to small environments or labs; not a production IAM by itself |
| `JDBCRealm` | Database over JDBC | Requires checking pooling, performance, and credential config |
| `DataSourceRealm` | JNDI DataSource | Suited to container-managed datasources and connection pools |
| `JNDIRealm` | Configured Directory/LDAP | Requires timeouts, TLS, account policies, and alignment with directory policies |
| Custom Realm | Explicitly integrated identity source | Requires verifying `authenticate` contract and error handling |

Structural example with `DataSourceRealm`, illustrative **without real credentials**:

~~~xml
<Realm className="org.apache.catalina.realm.LockOutRealm"
       failureCount="5"
       lockOutTime="300">

    <Realm className="org.apache.catalina.realm.DataSourceRealm"
           dataSourceName="jdbc/Users"
           userTable="users"
           userNameCol="username"
           userCredCol="password_hash"
           userRoleTable="user_roles"
           roleNameCol="role_name" />
</Realm>
~~~

This example lacks a complete DataSource or `CredentialHandler`. Production requires declaring the JNDI Resource, configuring secure password hashing/verification, least-privilege DB grants, and matching the schema to your Tomcat version's Realm implementation.

Never store plaintext passwords in a database merely to simplify Realm setup. Use supported credential hashing and a tested hash-migration workflow, paying attention to timing-leak mitigation and nonexistent accounts.

## 11. CombinedRealm and multiple identity sources

Because `LockOutRealm` inherits Realm composition, it can hold multiple child Realms evaluated under `CombinedRealm` rules. General example:

~~~xml
<Realm className="org.apache.catalina.realm.LockOutRealm"
       failureCount="5"
       lockOutTime="300">

    <Realm className="org.apache.catalina.realm.UserDatabaseRealm"
           resourceName="UserDatabase" />

    <Realm className="com.example.security.ExternalRealm" />
</Realm>
~~~

This illustrates structure only; `com.example.security.ExternalRealm` is not a built-in Tomcat class. Applications must provide and test any custom Realm.

When multiple Realms share overlapping usernames, understand how the Realm resolves and returns `Principal`, roles, and authentication outcomes—avoiding cases where a user missing from System A authenticates against System B with unintended permissions.

Combining identity sources also complicates diagnostics: a backend timeout or outage must not be blindly counted as "user entered wrong password." Monitor backend health and error types separately so outages do not trigger false lockouts.

In production, prefer a single clear identity system or a coherent federation architecture rather than stacking arbitrary Realms.

## 12. Conditions required for LockOutRealm to actually take effect

Placing a Realm in `server.xml` does not guarantee login endpoints invoke it. Verify the actual authentication path:

**Cases where `LockOutRealm` applies:** Tomcat container-managed security using `web.xml` security constraints and `BASIC`, `DIGEST`, `FORM`, or compatible mechanisms where the Authenticator invokes the Realm.

**Cases where it does not apply automatically:** a Controller `POST /login` checking passwords directly via JDBC or a framework; OAuth/OIDC endpoints validating access tokens; Spring Security using its own `AuthenticationManager` without delegating to Tomcat's Realm.

Custom authentication code like this **is not automatically protected** by `LockOutRealm`:

~~~java
@PostMapping("/api/login")
public ResponseEntity<?> login(@RequestBody LoginRequest input) {
    // App calls its own service to verify the password.
    // Without going through Tomcat Realm, LockOutRealm never sees this attempt.
    return authService.authenticate(input);
}
~~~

This snippet is Spring-style pseudocode purely to show the integration boundary, not a full Spring template. When authentication is owned by the application or Identity Provider, rate limiting, lockout, password hashing, and MFA must be built into that layer.

Avoid maintaining two uncoordinated lockout policies: Tomcat locking for 5 minutes while an IdP locks for 30 minutes confuses both users and support teams about unlock conditions.

## 13. Enabling container-managed authentication for testing

An example `WEB-INF/web.xml` using BASIC authentication, protecting `/private/*`:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee
                             https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <security-constraint>
        <web-resource-collection>
            <web-resource-name>Private operations</web-resource-name>
            <url-pattern>/private/*</url-pattern>
        </web-resource-collection>

        <auth-constraint>
            <role-name>operator</role-name>
        </auth-constraint>
    </security-constraint>

    <login-config>
        <auth-method>BASIC</auth-method>
        <realm-name>Operations Realm</realm-name>
    </login-config>

    <security-role>
        <role-name>operator</role-name>
    </security-role>
</web-app>
~~~

Conditions for a meaningful test:

1. The child Realm must have account `demo_user` with a controlled password.
2. The account must hold role `operator` to test authorized access.
3. URL `/private/status` must genuinely exist in the app and match the security constraint.
4. The WAR must match Tomcat's Servlet/Jakarta Servlet version.
5. Connections in real environments must use HTTPS. BASIC sends credentials recoverable from Base64 if the channel lacks TLS.

The Jakarta Servlet 6.0 namespace fits Tomcat branches supporting Servlet 6.0. For Tomcat 9 using Servlet 4.0, adjust schemas and descriptor namespaces to match the platform.

## 14. Distinguishing HTTP 401, 403, and lockout state

When testing, do not infer `LockOutRealm` state from status codes alone.

| Outcome | Possible meaning |
|---|---|
| `401 Unauthorized` | Not authenticated, bad credentials, locked account, or ongoing challenge |
| `403 Forbidden` | Possibly authenticated yet missing required role, or blocked by another control |
| Redirect to login page | Common with FORM auth; may simply start/continue the login flow |
| `200 OK` after request | Endpoint succeeded, yet verify the exact user, role, and backend |
| `429 Too Many Requests` | Likely gateway/rate limiter; not a default responsibility of `LockOutRealm` |
| `500/503` | Server/backend/application outage; do not assume wrong user password |

`LockOutRealm` governs authentication eligibility, while error presentation depends on the Authenticator and application.

With FORM login, avoid messages like "Account alice exists and is locked for exactly 300 seconds." Public messages should follow policies preventing username enumeration. Internal logs can record normalized lockout events so operators can assist accurately.

## 15. Usernames, normalization, and enumeration risks

Tracking counters by username raises important questions:

- Are `Alice` and `alice` treated as the same account?
- Does the identity store allow Unicode emails or multiple aliases?
- Are empty, oversized, or unusual-character usernames accepted?
- Do the Realm and gateway normalize usernames identically?

If the backend treats usernames case-insensitively while the failure cache stores raw strings distinctly, attackers can bypass thresholds using varied casing. Conversely, over-aggressive normalization can merge accounts the backend treats as separate.

Define identity policy in the layer owning the user database, bound input lengths, reject invalid inputs, and test username variants in test environments.

Regarding enumeration, login responses should not vary so noticeably in timing or wording between "nonexistent account," "wrong password," and "locked" that attackers can guess valid accounts. At the same time, support workflows still need a proper identity-verification channel to assist locked users.

## 16. Account lockout DoS: the biggest drawback

`LockOutRealm` throttles failed attempts per username. An attacker **does not need the real password** to lock out someone else's account: submitting enough failed attempts to the protected login endpoint suffices.

Scenario:

~~~text
Attacker knows the on-call engineer's login email
                |
                v
Sends bad authentication attempts for that username
                |
                v
LockOutRealm reaches failureCount
                |
                v
Engineer enters correct password during lockout window
                |
                v
Authentication rejected -> operational disruption
~~~

Therefore, lockout decisions must be balanced against **availability**:

- Never configure permanent lockouts for standard users without a secure unlock workflow.
- Consider notifications or authenticated support channels.
- Combine per-IP, network, or device-signal rate limits at the gateway to filter abusive traffic before hitting the Realm.
- When using CAPTCHAs/challenges or MFA, evaluate accessibility and user experience.
- Never expose detailed lockout status externally that lets attackers verify identities.
- For emergency administrative accounts, prepare controlled break-glass procedures with separate auditing.

Avoid blunt IP blocks when many legitimate users share NAT, VPNs, or proxies. One IP may represent hundreds of employees; banning that IP after a few bad passwords can cause a wider outage.

## 17. Coordinating throttling, MFA, and edge protection

A practical policy spans multiple layers:

| Layer | Goal | Example |
|---|---|---|
| Reverse proxy / WAF | Block bursts, bots, and anomalous patterns before Tomcat | Per-IP/route rate limits, network signal checks |
| Identity Provider / auth service | Protect identities and manage credentials | MFA, login anomaly detection, password reset, risk-based challenges |
| Tomcat `LockOutRealm` | Temporarily block consecutive failed Realm authentications | `failureCount` and `lockOutTime` |
| Application | Check permissions and sessions, display safe errors | Role checks, CSRF, session rotation |
| Observability / SIEM | Alert and investigate | Failed-login spikes, lockouts, high-cardinality usernames |

`LockOutRealm` works well as an app-adjacent safeguard for container-managed authentication, yet it cannot defeat large-scale credential stuffing alone. When an IdP owns authentication, the primary protections belong at the IdP and proxy, not solely inside Tomcat.

Crucially, never count system failures as user errors. When LDAP/the database goes down, emit outcomes and metrics pinpointing infrastructure failure rather than inflating lockout counters because the backend stopped responding.

## 18. Failover and limitations across multiple Tomcat nodes

When multiple Tomcat nodes sit behind a load balancer:

~~~text
                Load balancer
                 /         \
                v           v
             Node A       Node B
          LockOutRealm  LockOutRealm
          failed count  failed count
                |           |
                +---?---?---+
                (not auto-synced)
~~~

`LockOutRealm`'s failure-tracking cache is **local state inside that Realm/JVM**. It does not become a distributed counter simply because two nodes share a user database. Consequently:

- Node A may lock a username while Node B has no record of those attempts.
- If the load balancer distributes attempts across nodes, the effective system-wide threshold changes.
- Restarts or redeploys reset local cache state; never treat local lockouts as durable state.
- Sticky sessions do not solve this automatically: before successful login, clients may not have stable session affinity.

When policy requires consistent enforcement across nodes, implement it at the **authentication service/IdP or a distributed rate limiter** with atomic updates, TTLs, race-condition handling, and explicit failover.

Never attempt to share `LockOutRealm` cache objects across nodes via filesystem, NFS, or ad-hoc memory copying. Tomcat does not define cluster state synchronization for that cache in that way.

## 19. Restarts, redeploys, and lockout persistence

Session persistence and `LockOutRealm` lockout state are separate mechanisms:

- `HttpSession` can be persisted across restarts using an appropriate Session Manager.
- `LockOutRealm` keeps failure-tracking state inside the Realm without a Session Manager-style persistence contract.
- When the process or Realm restarts, local counters may vanish.

Therefore, never use `LockOutRealm` as a long-term violation ledger or an organization-wide hard lock. If an account must be locked for fraud or policy violations, persist that intentional lock in a controlled identity management system rather than relying on temporary failed-login counters.

Also consider rolling deployments: an older node and a newly deployed node hold different local lockout caches even while querying the same user database.

## 20. Alerting and logging: what to monitor?

When deploying, collect signals such as:

| Metric / event | Meaning | Usage |
|---|---|---|
| Failed authentication count | Credential-guessing intensity | Detect brute force and credential stuffing |
| Distinct attempted usernames | Identity cardinality | Detect account spraying or cache churn |
| Locked username count | Policy impact | Track lockout DoS and support load |
| IAM/LDAP/JDBC backend errors | Auth infrastructure stability | Avoid misdiagnosing outages as bad user passwords |
| Cache eviction/warnings | Cache undersized for state | Review `cacheSize` and traffic patterns |
| Successful logins post-unlock | Recovery experience | Spot users stuck unexpectedly locked |
| Login response latency p95/p99 | Service quality | Separate auth bottlenecks from general request latency |

Tomcat logs warnings related to `LockOutRealm` in Catalina logs, **but do not assume it provides full IAM-grade metrics out of the box**. For dashboards, integrate metrics at the auth service/proxy or parse structured logs.

Security logs should include timestamp, event type, application name, node, trusted request origin, correlation ID, and reason code. Never log passwords, Basic `Authorization` headers, session cookies, bearer tokens, or sensitive secrets.

Usernames, IPs, and user agents are identifiable user data. Restrict read access, bound retention, and mask/encrypt per organizational policy.

## 21. Reverse proxies and real client IP addresses

In production, Tomcat usually runs behind Nginx, Apache HTTP Server, a CDN, or a load balancer. IP-based rate limiting requires knowing the true originating client IP.

Headers such as `X-Forwarded-For` or `Forwarded` can be spoofed by clients unless the proxy strips/normalizes them. Never blindly trust the first element of that header as a verified IP. Trust headers exclusively from configured trusted proxy addresses, pairing with `RemoteIpValve` where supported by your Tomcat version.

`LockOutRealm` enforces lockouts by username, **not as a replacement for an IP rate limiter**. If adding IP blocks at the gateway, account for NAT, proxy chains, and trusted proxy lists so legitimate user groups are not blocked en masse.

Verify by tracing edge, gateway, and Tomcat logs with the same correlation ID to confirm which IP chain is trusted and which layer enforced the policy.

## 22. Handling locked-out users

Maintain a controlled support workflow:

1. Receive support requests through an independently authenticated channel.
2. Inspect username, timestamp, failure counts, and event history.
3. Identify root cause: user typos, leaked credentials, bot attacks, stale passwords in automated clients, or backend outages.
4. Where appropriate, instruct the user to wait out the lockout or unlock via supported administrative tooling.
5. Evaluate whether password reset, session revocation, MFA enrollment, or checking related accounts is warranted.
6. Record who unlocked the account, why, and when.

Tomcat provides management APIs on `LockOutRealm` such as unlocking a username in supported versions. Exact JMX/MBean invocation and permissions depend on the Tomcat branch, JMX config, and operational procedures. Never expose an unauthenticated or unaudited HTTP endpoint that calls `unlock()` directly.

**Unlocking** differs from **resetting a password** and from **revoking sessions**. Do not execute all three mechanically; decide based on actual risk. An account under active attack may re-lock immediately after unlocking unless the attack source is blocked.

## 23. Staging test scenario

Test only against authorized accounts and infrastructure; never run brute-force tests against public systems or production accounts.

### Preparation

- Install a Tomcat branch matching the application under study.
- Create test user `demo_user` with a test password and role `operator`.
- Enable `LockOutRealm` wrapping the application's Realm.
- Set `failureCount="3"`, `lockOutTime="60"` **in staging only** to keep manual testing quick; restore real policy afterward.
- Deploy a WAR with a security constraint protecting `/private/*`.
- Ensure the test URL routes through the configured Realm rather than a custom login Controller.
- Verify logs, system clock, and which node receives traffic.

### Testing normal behavior

On localhost, use `curl` against the protected resource:

~~~bash
curl -i --basic --user demo_user \
  http://127.0.0.1:8080/demo/private/status
~~~

Providing only the username to `--user` lets curl prompt interactively for the password. Never place real passwords in command lines, scripts, history, or logs. BASIC is safe only over HTTPS; the loopback HTTP command above is strictly for an isolated local test machine.

With a valid role and right password, the endpoint returns success. If lacking the role, the request is denied by authorization even when authentication succeeds. Verify both `Principal` and roles during the lab.

### Testing lockout

1. Confirm the username is unlocked and succeeds with the right password.
2. Submit three wrong passwords per lab policy against the same instance.
3. Immediately submit the right password; confirm authentication remains denied while locked.
4. Record the lockout timestamp and corresponding logs.
5. After `lockOutTime` elapses, retry the right password and verify login succeeds again.
6. Test a second username to verify policy does not inadvertently lock the entire system.
7. Restart the lab instance to observe the local nature of the cache.
8. If two nodes exist, repeat per node to confirm caches do not synchronize automatically.

Do not run loops firing thousands of requests to "prove" lockout; the minimum failure count against a dedicated test user suffices. Load tests or red-team exercises require explicit security approval and strict scope bounds.

### Results to record

| Check | Expected |
|---|---|
| Right password before lockout | Authentication succeeds if user and role are configured properly |
| Wrong password below threshold | Fails; counter incremented per username |
| Reaching `failureCount` | Username enters locked state per policy |
| Right password during lockout | Cannot bypass lockout |
| Right password after lockout expires | Can authenticate again per Realm semantics |
| Different user | Not locked just because the first user is locked |
| Different node | Failure cache not automatically synced with the tested node |
| App managing auth itself | Not protected by `LockOutRealm` if requests bypass Realm |

## 24. Troubleshooting table

| Symptom | Possible cause | What to check |
|---|---|---|
| Repeated bad passwords never lock | Login endpoint bypasses Realm, Realm at wrong level, or config not reloaded | Check Authenticator, Realm inheritance, and running config |
| Right password still rejected after multiple errors | Still inside `lockOutTime` | Check logs, policy, and timestamps |
| Locked after seemingly one attempt | Prior failures remained in cache or client auto-retried | Check audits, browser, mobile app, and automation |
| Other users affected | Colliding usernames, bad identity normalization, or shared realm scope | Check username policy and Realm scoping |
| Locked on Node A yet Node B allows login | Local cache, not distributed | Enforce unified policy at IdP/rate limiter |
| Lock cleared after restart | Local counter bound to JVM/Realm | Never treat `LockOutRealm` as durable persistence |
| Frequent cache eviction warnings | Low `cacheSize` or attack spraying usernames | Measure cardinality, add edge rate limits, tune sizing carefully |
| Mass login failures during DB/LDAP outage | Backend outage counted as auth failures | Check health, timeouts, logs, and error classification |
| Many HTTP 403 despite right password | User authenticated yet lacks role | Inspect security constraints and role mappings |
| Logs record wrong client IP | Forwarded headers from trusted proxy unhandled | Check reverse proxy and `RemoteIpValve` |
| Account re-locks immediately after unlock | Ongoing bot traffic or service using stale password | Block source, update service credentials, and monitor |
| Login succeeds yet session drops next request | Session Manager/cookie issue, not necessarily `LockOutRealm` | Check `JSESSIONID`, `Path`/`Domain`, timeouts, and persistence |

Investigate in order: **client → reverse proxy → Authenticator → LockOutRealm → child Realm → Principal/roles → session → application**. A login failure can stem from multiple layers. Never blame every 401/403 on lockout.

## 25. Designing policies for interactive users vs. machine accounts

A system often serves multiple caller types:

- **Interactive users:** make typos, need support, and clear messaging that avoids leaking valid usernames.
- **Administrative accounts:** require strict controls, MFA, break-glass plans, and priority monitoring.
- **Service accounts:** should not rely on static passwords over BASIC when token/certificate auth is viable; misconfigured retries can self-lock.
- **External integrations:** may use IdP, OAuth, or API keys; `LockOutRealm` may not lie on their auth path at all.

Avoid applying a single threshold blindly across dissimilar auth flows. Your policy should answer:

1. Who owns credential verification?
2. Where are failures counted, for how long, and by what key?
3. When locked, who may unlock and via which channel?
4. How are accidental self-lockouts from automated retries avoided?
5. Are MFA, password reset, or revocation required?
6. Is unified enforcement required across all nodes and applications?

A documented policy with monitoring and a support workflow outperforms a low `failureCount` where nobody understands why users are locked out.

## 26. Production checklist

**Configuration and integration**

- Verify logins genuinely pass through a Tomcat Realm; do not confuse with Spring Security or a separate IdP.
- Place `LockOutRealm` at the right Engine/Host/Context wrapping the right child Realm.
- Verify `failureCount`, `lockOutTime`, `cacheSize`, and eviction warnings for your Tomcat version.
- Check username normalization and child Realm roles.
- Never configure backend passwords in plaintext; use `CredentialHandler`/secure password hashing.
- Test security constraints, roles, and BASIC/FORM flows.

**Security and availability**

- Rate-limit logins at the proxy/IdP and enable MFA where appropriate.
- Avoid policies letting attackers easily lock critical accounts.
- Do not reveal granular differences among nonexistent username, wrong password, and locked state publicly.
- Require HTTPS, `Secure`/`HttpOnly` cookies, and CSRF protections for sessions.
- Keep passwords and tokens out of logs, URLs, command lines, and exception messages.
- Maintain an authenticated, audited unlock workflow.

**Operations**

- Monitor failed logins, lockouts, backend outages, evictions, and login latency.
- Test real users and machine accounts in staging using low thresholds.
- Verify behavior across restarts/redeploys, multiple nodes, and proxy changes.
- Confirm locked users do not lose active sessions unintentionally due to unrelated rules.
- Periodically review policies as traffic, architecture, and attack patterns evolve.

## 27. Conclusion

Tomcat's `LockOutRealm` is a useful safeguard for **container-managed authentication**: it wraps authenticating Realms, counts failed logins per username, and temporarily locks accounts when thresholds are reached. Attributes such as `failureCount`, `lockOutTime`, and `cacheSize` enforce a clear local policy, though they do not solve credential stuffing, password spraying, or distributed brute force on their own.

Key practical limits to remember: **lockout caches are local**, do not replace distributed rate limiting or IAM platforms, and can be abused to lock out legitimate users. Pair `LockOutRealm` with gateway/IdP protections, MFA, proper logging, support unlock workflows, and testing against the exact running Tomcat/Realm setup. A resilient security posture both blocks unauthorized access and preserves login availability for legitimate users.
