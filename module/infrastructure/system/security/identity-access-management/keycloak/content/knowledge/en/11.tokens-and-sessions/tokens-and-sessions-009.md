# Managing Active Sessions

Session management helps answer which users hold an active login context, which clients are involved, and at what scope access needs to be terminated. In Keycloak, this is a core part of user support, account offboarding, and incident response.

However, a session list is not an exhaustive inventory of every token, device, or credential still usable. Any session-termination action must also be verified at applications and APIs, rather than relying solely on a row disappearing from the Admin Console.

## 1. Lesson Objectives

After this lesson, you can:

- Distinguish SSO sessions, client sessions, application sessions, and issued tokens.
- Inventory sessions by user or client via the UI and Admin REST API.
- Read session metadata without misinterpreting IP addresses or last-access timestamps as definitive proof of identity.
- Select the right termination scope: a single session, all sessions of one user, or a broader operational scope.
- Handle offline sessions and access paths outside online sessions.
- Verify outcomes, record evidence, and automate administrative actions with least privilege.

The content applies Keycloak across diverse application types, independent of programming language or framework. UI screens, admin permissions, and offline-handling capabilities must be checked against your deployed version.

## 2. Objects to Distinguish

```text
User in realm
  +-- SSO session 1
  |     +-- client A
  |     +-- client B
  |
  +-- SSO session 2
        +-- client A

In addition:
  application self-managed session
  issued access tokens
  offline sessions/tokens if any
  API keys or credentials in other systems
```

One SSO session can involve multiple clients. One user can have multiple SSO sessions. Session count does not necessarily equal physical device count.

| Object | What administrators must know |
|---|---|
| SSO session | How the user's context is currently managed at Keycloak |
| Client session | Which clients are participating in that context |
| Application session | Whether apps hold separate state and handle logout properly |
| Access token | How long APIs still accept issued tokens and by what mechanism |
| Offline session | Whether a separate long-lived refresh/access path exists |
| External credentials | Whether API keys, keys, or other tokens must be handled at their sources |

Do not conclude a user has no remaining access just because no online session appears. APIs may still accept a valid access token or an application-issued credential.

## 3. Common Administrative Scenarios

- A user forgot to log out on a shared device.
- Support needs to terminate a broken session so a user can restart cleanly.
- Anomalous sessions are spotted following suspected credential exposure.
- An employee leaves the company or a member exits a tenant.
- Preparing maintenance or policy changes affecting multiple clients.
- Auditing sessions and offline access persisting longer than needed.

Each scenario requires a different scope. Fixing one broken app session does not warrant terminating every session across the realm. Conversely, a password-compromise incident should not be handled by deleting a single session without knowing whether it belongs to the attacker.

Before acting, define the goal: stop one context, stop all refresh capability for one user, block new logins, or revoke all related access paths.

## 4. Observing in the Admin Console

Depending on version capabilities and admin permissions, sessions can be viewed from the user page, client details, or related admin screens.

Data typically checked:

```text
Realm
User ID
Session ID
Start time
Most recent recorded access/activity time
IP address as recorded by the server
Associated clients
Session type or context if provided by the UI
```

Labels and locations vary. The objective is selecting the exact target and knowing which session layer the displayed data represents.

### Do not rely solely on username or email

Usernames and emails can change or resemble other accounts. Use the user ID in the exact realm for admin operations after verifying through authoritative information.

A deleted and recreated account may share the same email while holding a different identifier. Sessions and support tickets must map to the exact current account.

## 5. Interpret IP and Last Access Cautiously

### IP does not uniquely identify a device or person

Many users can share an IP via NAT, VPNs, or proxies. One person can also change IPs across mobile networks, roaming, or infrastructure changes.

IPs recorded by Keycloak also depend on proxy settings and trusted header sources. If misconfigured, recorded data may reflect a proxy or untrusted input.

Never conclude a session is malicious solely from an unfamiliar IP without corroborating evidence.

### Last access is not proof the user is sitting at the screen

Background refreshes can update session-related activity. Conversely, APIs verifying JWTs locally do not report every request back to Keycloak.

Thus, a last-access timestamp is not equivalent to:

```text
Last time the user touched the keyboard
Last time they viewed a document
Last time they executed a business transaction
```

Combine application logs and appropriate event sources when investigating those activities.

## 6. Inventorying via the Admin REST API

The examples below illustrate protocol requests. Use an admin access token with appropriate permissions over HTTPS; never place real tokens into documentation or logs.

### Listing a user's sessions

```http
GET /admin/realms/company/users/<user-id>/sessions
Authorization: Bearer <admin-access-token>
```

Results can return session IDs, timestamps, IPs, and associated clients per the version's admin representation.

Do not confuse timestamp units in the admin representation with `exp` or `iat` in JWTs. Check the schema and convert fields properly before calculating session age.

### Listing sessions associated with a client

```http
GET /admin/realms/company/clients/<client-uuid>/user-sessions?first=0&max=50
Authorization: Bearer <admin-access-token>
```

`client-uuid` is the internal identifier required by the admin endpoint; never arbitrarily substitute the displayed client ID such as `employee-portal`.

### Listing offline sessions by user and client

A related endpoint typically looks like:

```http
GET /admin/realms/company/users/<user-id>/offline-sessions/<client-uuid>
Authorization: Bearer <admin-access-token>
```

This is a separate inventory path from online sessions. Additional offline admin APIs or parameters must be checked against your version and intended scope.

Never assume the online list includes all offline sessions.

## 7. Pagination and Data Changing During Reads

A user or client can hold many sessions. Inventory tooling must handle pagination on supported endpoints rather than reading page one and treating it as the whole system.

While reading across pages:

- New sessions may be created.
- Old sessions may expire.
- Last access may change.
- User or client status may change.

An export is an observational snapshot over a time window, not necessarily an atomic realm-wide transaction.

### Before bulk operations

Re-verify key target sessions and record the exact scope. Never take a stale list and delete everything by display name or row index.

For long-running jobs, maintain request IDs, checkpoints, and per-item results so you know what completed if an error occurs mid-run.

## 8. Choosing Session-Termination Scope

| Scope | When appropriate | What else to check |
|---|---|---|
| One specific SSO session | User identifies one unneeded context | Which clients will be impacted |
| Sessions for one user | Account incident or sign-out-everywhere request | Offline access, new logins, and old tokens |
| Application's own session | Bug or requirement confined to one app | Whether SSO and Keycloak sessions should remain |
| Broad operational scope | Planned maintenance or defined-scope incident | Disruption, re-login capacity, and resulting load |

One session ID can bind multiple clients. Deleting that SSO session can impact multiple apps sharing the context, not just the app the user is currently viewing.

If the requirement is logging out of only one app, use the application's mechanism and matching protocol rather than automatically killing full SSO.

## 9. Examples of Ending One Session or a User's Sessions

### Ending a targeted session

The online session admin endpoint typically takes the form:

```http
DELETE /admin/realms/company/sessions/<session-id>
Authorization: Bearer <admin-access-token>
```

Confirm exact realm, session ID, and user before executing. For offline sessions, use the corresponding mechanism or parameters supported by your version; never assume the same bare call handles every session type.

### Requesting user logout

```http
POST /admin/realms/company/users/<user-id>/logout
Authorization: Bearer <admin-access-token>
```

This operation ends user sessions per Keycloak's administrative mechanism. Check offline access and other access paths separately rather than assuming all related credentials have been revoked.

### Reading back and verifying at clients

After a successful response:

1. Re-read the corresponding session scope.
2. Test refreshing from the targeted session.
3. Observe logout at clients configured to receive notifications.
4. Test APIs with previously issued tokens per test plan.
5. Record what completed and any unmet targets.

A session vanishing from the list is evidence at that admin layer, not sole proof that all access has ceased.

## 10. Logout Notifications and Application Sessions

Keycloak can coordinate logout via protocol mechanisms and client configuration. Effectiveness still depends on whether applications receive, verify, and process notifications correctly.

For OIDC, check the logout mechanisms used in your deployment. For SAML, check Single Logout support, endpoints, bindings, and verification conditions.

Possible situations include:

```text
Keycloak session was ended
  yet application still holds its own session cookie

Logout notification was sent
  yet application endpoint was unreachable

Application cleared its session
  yet an old access token remains elsewhere
```

Never treat configuring a logout URL as proof integration is complete. Test open apps, closed apps, multiple tabs, and connectivity loss as needed.

### Applications must clean up local state separately

Applications must clear tokens, caches, and session state per contract. A UI still showing a username after logout may be stale display data; inspect real requests to distinguish display bugs from still-active access.

Conversely, a UI returning to the login page does not prove another API has stopped accepting tokens.

## 11. Old Access Tokens May Still Be Accepted

An API verifying JWTs locally typically relies on signature, issuer, audience, timestamps, and claims. Without appropriate revocation status checks, it may keep accepting non-expired access tokens after the Keycloak session is deleted.

This clarifies two distinct objectives:

```text
Preventing further refreshes or session reuse

and

Blocking all API requests from already issued access tokens
```

Revocation planning must align with access token lifetimes and how APIs verify tokens. If rapid cutoff is required, the architecture must support that timeline—never rely on a logout button alone.

### Do not disable token verification to sync UX

If an application hits errors after an admin terminates a session, fix the application's session and refresh handling. Never disable audience, time, or signature checks to keep the user running.

Clients should stop invalid retries and start a new authentication transaction when policy allows.

## 12. Ending Sessions Does Not Block New Logins

A user with a valid account and credentials can log right back in after sessions are ended. With brokering, a valid upstream context may also streamline re-login per policy.

Therefore, if the goal is offboarding or responding to a compromised account, you may need to:

- Disable the account to block new logins per corresponding mechanism.
- Handle compromised credentials or invalid identity links.
- Revoke altered permissions and memberships.
- Terminate sessions and associated refresh paths.
- Coordinate with authoritative IdPs or federation sources.
- Handle tokens, API keys, and application sessions outside Keycloak.

Steps must match incident scope rather than running untargeted bulk actions. At the same time, never treat logout as a substitute for the full offboarding workflow.

## 13. Offline Sessions and Service Identities

Offline sessions have separate lifecycles and bounds. They must be inventoried, revoked, or governed via appropriate mechanisms if the objective covers long-lived access.

An online logout action must not be assumed to handle all offline tokens without verification.

### Machine identities do not always appear like user sessions

Services using client credentials or other token-issuance flows may manage state differently by version and configuration. An interactive user session list is not a complete catalog of service credentials or issued access tokens.

To stop a machine integration, inspect the client, credentials, service account roles, capabilities, and target APIs. Never check a browser session list and conclude a service has lost access.

### Application-issued credentials

Custom API keys, SSH keys, or tokens from external systems must be handled at their respective issuers or enforcement points. Keycloak does not automatically know every secret a user generated after signing in.

## 14. Supporting User Self-Service Session Management

Where version, configuration, and permissions allow, Account Console or self-service UIs can let users view and end sessions within their scope.

Clarify:

- What data users see and how to interpret it.
- Whether they are ending one session or a broader scope.
- Expected behavior afterward across connected applications.
- When to report an incident rather than merely logging out.

Never present an IP address as definitive identification of a specific device. If the product displays device labels, clarify whether those are verified or self-reported by software.

Self-service UIs must restrict strictly to the authenticated account. Never let users pass an arbitrary user ID to view or delete someone else's sessions.

Self-service does not replace admin workflows when an account has lost access or shows signs of compromise.

## 15. Procedure for Handling a Suspicious Session

A sequence may include:

1. Verify the reporter and exact account via appropriate support procedures.
2. Record the objective and time range without asking for passwords or tokens.
3. Inventory online sessions, participating clients, and offline access as needed.
4. Correlate authentication events, credentials, and application logs to assess.
5. End targeted sessions or required scope per policy.
6. If credential compromise is indicated, handle credentials and new login paths.
7. Verify refresh, application sessions, and critical APIs.
8. Record results along with any unblocked access paths if applicable.

Do not force users to guess the "bad session" solely from IP addresses when evidence is insufficient. Scope decisions should reflect risk and evidence, potentially terminating more broadly within that account per runbook.

If a new session appears afterward, check whether it is legitimate re-login, silent broker completion, or an unblocked actor. Never loop deleting sessions while ignoring what creates them.

## 16. Automating Session Administration

An automated task should start from a defined target—such as offboarding one user ID in one realm—rather than purging every session whose last access "looks old."

A coordination record might contain:

```json
{
  "requestId": "session-action-0042",
  "realm": "company",
  "userId": "<id-da-doi-chieu>",
  "scope": "USER_ONLINE_SESSIONS",
  "reasonCode": "ACCOUNT_RESPONSE",
  "status": "VERIFYING",
  "results": {
    "keycloakSessionAction": "DONE",
    "refreshCheck": "DONE",
    "applicationLogoutCheck": "PENDING"
  }
}
```

This is illustrative orchestration data, not a standard Keycloak representation.

### Controlled retries

After a timeout, the operation may already have succeeded. Re-read state or reconcile before retrying, especially in multi-step workflows.

If a session already expired on its own and the endpoint returns not found, distinguish that from selecting the wrong realm or ID. A "not found" result does not prove all downstream goals succeeded.

Tasks must persist partial progress rather than marking the entire workflow complete just because one admin call returned success.

## 17. Least-Privilege Administrative Permissions

Separate session-viewing from session-termination permissions where your version's authorization model supports it. A support tool does not automatically need full realm-admin rights or permission to modify every credential.

Inspect effective permissions for:

- Reading users and sessions within assigned scope.
- Deleting sessions or logging out users.
- Managing offline sessions if needed.
- Broader client or realm operations.
- Viewing personal data inside session metadata.

Admin role names do not fully describe effective scope. Evaluate fine-grained admin mechanics and implied privileges before granting them to a service account.

Credentials for admin tooling must be protected, rotated, and monitored. Never pass an admin token to a support frontend simply because an operator has rights to view a session list.

## 18. Evidence and Data Protection

An admin operation should leave evidence answering:

```text
Who requested it and who executed it?
Which realm, user ID, session, or scope?
What was the reason and target timestamp?
How did Keycloak process it?
How were clients and APIs verified?
What steps or limitations remain incomplete?
```

Admin event configuration and log sources must be verified per deployment. Never assume all operations are always logged or retained for sufficient duration.

Session metadata may include IPs, identifiers, and client details. Restrict read access, retention, and sharing scope. Never store access tokens, refresh tokens, cookies, or credentials in evidence records.

When screenshots are needed for support, redact unnecessary data. Never turn a realm-wide session listing into a broadly shared artifact just to illustrate one case.

## 19. Session Administration Hands-On Set

In a test realm:

1. Log in as user A across two browsers or two independent contexts.
2. Within one context, use two clients to observe one session spanning multiple apps.
3. List sessions by user and by client, verifying user ID, session ID, and clients.
4. Terminate one targeted session.
5. Test refresh and sessions across each participating application.
6. Call APIs using tokens issued prior to the action per test plan to observe real validity.
7. Log back in to observe the difference between ending sessions and blocking new logins.
8. Test user-scoped logout and check remaining contexts.
9. If offline access exists, inspect separately via appropriate admin mechanisms.
10. Document findings per layer, not solely from the Keycloak UI.

Never use the environment's sole admin account as the test subject. Use test accounts and test data to avoid locking out admin paths or leaking real tokens.

## 20. Verification Matrix

| Case | What to verify |
|---|---|
| One user with two SSO sessions | Select the exact session to terminate |
| One session with multiple clients | Know the scope of impacted apps |
| Listing a client with many sessions | Handle pagination and changing data properly |
| IP changed yet legitimate user | Do not misdiagnose from IP alone |
| Background refresh | Understand last access does not mean presence |
| End one session | Targeted session and refresh handled correctly |
| App fails to receive logout | Detect incomplete state at client |
| Old access token still unexpired | Know API behavior and revocation timeline |
| User logs back in | Distinguish new session from failed logout |
| Offline session | Do not miss separate long-lived path |
| Service account/API key outside user sessions | Have workflow targeting the right source |
| Admin credential lacks permission | Rejected within scope; never over-privilege casually |
| Timeout or session already expired | Reconcile safely; store partial results |

## 21. Common Mistakes

| Mistake | Correction |
|---|---|
| One session equals one device | Account for multiple browsers, clients, and contexts |
| Unfamiliar IP proves compromise | Correlate evidence and proxy settings |
| Last access is the user's last interaction | Check counted activity sources |
| No online session means no access left | Check access tokens, offline access, and other credentials |
| Deleting one session affects only one app | Check all clients bound to that session |
| Logout blocks the account from logging back in | Handle account status and credentials separately if required |
| HTTP success means all apps logged out | Read back and verify actual clients/APIs |
| Reading page one is enough | Handle pagination and reconcile |
| Using Client ID in every admin endpoint | Distinguish display Client ID from internal UUID |
| Support tool needs full realm admin | Grant permissions matching actual operations and scope |

## 22. Self-Assessment Questions

1. How do SSO sessions, client sessions, and application sessions differ?
2. Why does session count not automatically equal physical device count?
3. What limits do IP addresses and last-access timestamps have during investigations?
4. How does one session spanning multiple clients affect choosing logout scope?
5. After terminating a Keycloak session, why must refresh and APIs be checked separately?
6. Does terminating a session stop a user with valid credentials from logging back in?
7. How must offline sessions and service identities be inventoried differently from online sessions?
8. How should admin tooling handle pagination and timeouts?
9. What evidence proves an operation achieved its business goal?
10. When must credentials or IdP sources be handled beyond deleting sessions?

Effective session management requires identifying the exact object, choosing the right scope, and verifying outcomes where access is actually authorized. Keycloak's lists are a vital source, yet they must be coordinated with applications, tokens, offline access, and external credentials. Only when each layer is clearly inventoried does terminating a session carry concrete, auditable operational meaning.