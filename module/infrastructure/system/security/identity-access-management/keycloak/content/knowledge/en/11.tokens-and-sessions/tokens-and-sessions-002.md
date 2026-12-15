# How an SSO Session Differs from Individual Client Sessions

In Keycloak, a user can log in once and open multiple applications without re-entering their password. That experience relies on the SSO session, yet each participating client still maintains its own state. Furthermore, individual applications may create their own cookies and sessions outside Keycloak.

Collapsing all of these states into a single concept of a `login session` easily leads to issues such as logging out of one application only to get back in immediately upon reopening it, one client timing out while another stays active, or an API still accepting tokens after the SSO session has ended.

This lesson belongs to the **Tokens and Sessions** chapter and distinguishes the SSO session, the client session in Keycloak, and the application session, along with their effects on timeouts, logout, and multi-device operations. The content applies across application platforms, independent of programming language or security framework.

## 1. Three State Layers to Keep Separate

| Layer | Managed where | Responsibility |
|---|---|---|
| SSO user session | Keycloak | Represents the user's login context within the realm |
| Client session in Keycloak | Keycloak | Binds a client to the user session context and associated protocol state |
| Application's own session | Application or its infrastructure | Manages the logged-in experience and application-specific state |

A high-level relationship:

```text
An's SSO user session
├── Client session: learning-web
│   └── learning-web's own session/cookie per architecture
└── Client session: report-web
    └── report-web's own session/cookie per architecture
```

The application session branch is not a child record automatically managed by Keycloak in every deployment. It may reside in the application's own database, cache, cookies, or memory.

## 2. What Is an SSO User Session?

An SSO user session is the state that lets Keycloak record that a user has authenticated within a realm session context. When another client sends a login request, Keycloak can use the valid existing session to complete it without requiring the user to re-enter the same credentials.

This still depends on conditions such as:

- The session is still valid.
- The client's request does not demand re-authentication or a different authentication level.
- Policies, consent, and required actions are satisfied.
- The browser can send the state/cookies appropriate for the flow.

SSO does not mean every request always skips MFA or will never prompt for further interaction.

### 2.1. One account can have multiple SSO sessions

For example, An logs in on a laptop and on a phone. The two environments can create two independent user sessions:

```text
An's account
├── SSO session on laptop browser
│   ├── learning-web
│   └── report-web
└── SSO session on phone
    └── learning-mobile per usage flow
```

Closing one session does not automatically close all sessions for the same account. The scope of the operation must be specified.

Multiple tabs within the same browser profile can typically share SSO state, yet a tab should not be treated as an independent session unit. Private windows, different browsers, or cookie policies can alter this relationship.

### 2.2. SSO sessions are realm-scoped

Do not assume two realms share a single user session simply because they run on the same Keycloak cluster. If both federate to the same IdP, users may experience fewer password prompts thanks to the upstream session; that is a different SSO layer.

## 3. What Is a Client Session in Keycloak?

A client session records a client's participation within a user session context, together with the protocol data needed for that client's operations.

For example, An has logged into `learning-web`, then opens `report-web`:

1. `report-web` initiates an OIDC request.
2. Keycloak recognizes a still-valid SSO session.
3. Keycloak evaluates the conditions for `report-web`.
4. This client receives a corresponding session state and obtains the protocol result.

Two clients do not need to share the same scopes, token roles, or timeouts. SSO reuses authentication state; it does not unify all application configurations.

### 3.1. A client session is not a single access token

During usage, a client may receive many access tokens via refreshes or valid issuances. Do not treat each token as a new SSO session.

Likewise, do not assume each tab creates an independent client session that can be closed individually. Inspect the actual deployment model and state.

### 3.2. A client session is not automatically an application cookie

Keycloak may know a client participates in a user session, while the application may still hold its own cookie. If the application does not check or process session notifications properly, its `logged-in` state can persist after changes in IAM.

## 4. The Application Session Is the Third Layer

A web backend may exchange an authorization code for tokens and then create an internal session:

```text
Application cookie → application session record → tokens/identifiers held on the backend
```

An SPA may hold state and tokens via a browser library. Native apps have their own storage mechanisms. These layers have lifetimes and cleanup behaviors determined by the application.

Example cookies across origins:

```text
sso.example.com     → serves interactions with Keycloak
learn.example.com   → serves learning-web session
reports.example.com → serves report-web session
```

Applications neither need nor should directly read Keycloak's internal cookies to determine permissions on their own. Integration must go through supported protocols and session mechanisms.

### 4.1. Working SSO does not mean cookies are shared everywhere

Keycloak recognizes the session when the browser interacts with Keycloak in a flow. Applications do not necessarily receive or read that SSO cookie.

Browser cookie restrictions—especially in embedded or non-interactive contexts—can affect silent session checks. A failed silent check does not automatically prove all login state has been cleared.

## 5. Authentication Sessions and Protocol Codes Are Different

Before login completes, Keycloak also maintains temporary state to serve the authentication process. In-progress login transaction state should not be confused with an established SSO user session.

Similarly:

| Component | Should not be equated with |
|---|---|
| Authorization code | Long-lived session or access token |
| OIDC state/nonce | Shared session identifier across all applications |
| Access token | SSO session record |
| Refresh token | Entire application session |
| Application cookie | Keycloak SSO cookie |

A state error at callback usually belongs to the client's transaction management, not proof that the user session has expired.

## 6. SSO Timeouts and Client Timeouts Have Different Scopes

### 6.1. SSO Session Idle

This is the inactivity limit of the user session under Keycloak's mechanism. Activity recognized by Keycloak can update session state depending on the flow and configuration.

A user continuously reading data in an application does not mean SSO idle is always extended. If the application does not contact Keycloak in a way that updates the session, Keycloak may not see that activity.

### 6.2. SSO Session Max

This is the maximum lifetime limit of the user session per policy. Steady activity should not be understood as extending a session beyond all maximum limits.

Remember Me settings, if used, can establish different lifetime policies. They do not make a session permanent or replace device protection requirements.

### 6.3. Client Session Idle and Client Session Max

Client session limits apply to a client's participation within Keycloak. A realm may have default settings and clients may override them depending on version capabilities.

Client A hitting idle does not force Client B to hit idle at the same time. However, associated online client sessions still depend on the parent user session meeting its conditions.

### 6.4. Application session timeout

An application can set its own limits:

```text
App session idle: 15 minutes
App session max: 4 hours
```

These are not automatically Client Session Idle/Max in Keycloak. If the two sides have different lifetimes, the product must know what happens when one expires first.

Do not simply copy one number across every layer and conclude they behave identically. Each layer has its own way of recording activity and checking time.

## 7. Example with Two Clients Under One User Session

Suppose an illustrative policy:

```text
SSO idle: 30 minutes
SSO max: 8 hours

learning-web client idle: 10 minutes
report-web client idle: 20 minutes
```

An opens both applications, then only continues using `report-web`. If `report-web`'s activity updates the session appropriately, the SSO user session may stay active while `learning-web`'s state reaches its own idle limit.

When An returns to `learning-web`, two things must be distinguished:

- The client's old session/state may no longer be continuable via refresh as before.
- A new authorization request can use the still-valid parent SSO session to re-establish context without entering a password.

Therefore, `client session expired` does not mean the next open will definitely show a password form. If the application requires proof of recent authentication or a higher authentication level, it must enforce that condition through protocol/policy design.

These numbers are examples, not Keycloak defaults. Actual observed timestamps also depend on flows, timing checks, and deployment configuration; do not infer second-exact guarantees solely from a conceptual diagram.

## 8. Access Tokens Have Their Own Lifecycle

An issued access token is a signed snapshot at issuance time. Ending a session does not modify the contents of tokens already held by the client.

```text
14:00  Access token is issued
14:01  Session is ended by an operation
14:02  Client sends old token to API
```

If the API only verifies JWTs locally, the outcome still depends on token expiration and additional revocation mechanisms. Do not assume the API immediately knows every session change at Keycloak.

Therefore, distinguish:

- Can new tokens continue to be obtained?
- Is the old token still accepted by the API?
- Does the application session cookie still allow opening the UI?
- Can the parent SSO session support a new authorization?

These four questions can yield different answers at the same point in time.

## 9. Logging Out of One Application or Full SSO?

### 9.1. Local application logout

The application clears its own cookies and state. The SSO session in Keycloak may still exist.

When the user reopens the application, it may redirect to Keycloak and log back in based on SSO. This is expected behavior if the product only performs local logout.

UI labels must clearly state the intent. If the product promises logging out of the entire environment, clearing only the application cookie is insufficient.

### 9.2. Ending a single client's state in IAM

An operation may target a client's participation or related tokens according to supported capabilities. Confirm the exact scope of the UI/API before executing.

Do not assume an action containing the word `session` affects only one client. Deleting the parent user session can impact multiple associated clients.

### 9.3. Ending the SSO user session

User-session-scoped operations affect the shared SSO context. Clients may need to receive and process logout notifications to end their own sessions.

Back-channel/front-channel logout, if used, must be configured and tested. Sending a notification does not mean every application successfully received and processed it.

### 9.4. Logging out all devices

This is typically broader in scope than one user session on the current browser. You must inventory other sessions of the same account, offline access capabilities, and related application sessions per policy.

Do not describe the current logout button as `log out of all devices` if in practice it only closes a single SSO context.

## 10. Offline Sessions Are Not Normal Online Client Sessions

When the system grants offline access, offline user/client sessions may exist per Keycloak's mechanism. They serve the ability to continue operating under offline policy and must be managed separately.

Do not assume online session logout always revokes all offline tokens. Likewise, do not treat an empty online session list as proof that no background access remains.

Lifetimes, revocation, and which clients are permitted offline access must be checked separately. The online parent–child model in this lesson helps explain basic relationships but does not replace offline session configuration.

With client credentials, do not assume an end-user browser SSO session exists by default. Some internal mechanisms may use session state per configuration, yet machine identity context remains distinct from human SSO experiences.

## 11. User, Session, and Token Identifiers

| Identifier | Meaning | What must not be inferred |
|---|---|---|
| `sub` in OIDC | Subject per issuer and configuration | Every device of the subject shares one session |
| Session identifier when issued by protocol/config | Relates to the corresponding session context | Always present or usable in place of all internal IDs |
| `jti` when present | Token identifier per issuance behavior | Identical to the user session |
| Session ID in Admin API | Administrative identifier of the represented session | Permission checks or operation scope can be skipped |

Claims such as `sid` or session-related fields may appear depending on flow and configuration. Do not manually assemble a string with an unclear contract to drive logout.

During investigations, record the exact identifier type used. Cross-check account, client, and timestamps before concluding two tokens belong to the same or different sessions.

## 12. Inspecting State via UI and Admin API

### 12.1. Admin Console and Account Console

The admin UI can display user sessions and participating clients depending on version. Account Console can provide self-service viewing/ending of sessions within permitted scope.

Read the displayed unit accurately: an active row is not necessarily an independent physical device. Browser, IP address, and device name are only supporting hints.

### 12.2. Listing a user's sessions

Example read request shape:

```http
GET /admin/realms/{realm}/users/{user-id}/sessions HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

The result can provide session information and associated clients per the version's representation. Verify time units and field structures rather than guessing from field names.

### 12.3. Observing by client

An administrative endpoint exists to list user sessions associated with a client, for example:

```http
GET /admin/realms/{realm}/clients/{client-uuid}/user-sessions HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

`client-uuid` is the client's internal ID, not automatically the displayed Client ID. Tooling must handle pagination if the API uses it.

A user session list filtered by client does not mean subsequent operations on that session will affect only this client. Read the exact scope of any state-changing endpoint.

The requests above do not inventory application-specific session cookies and do not automatically cover all offline sessions.

## 13. Operating in a High-Availability Cluster

SSO/client sessions are logical states of the IAM system, not private property of a single process. How they are stored, synchronized, and recovered depends on Keycloak's version and deployment configuration.

Verify:

- Do requests through the load balancer produce consistent results?
- Do sessions survive failover per deployment objectives?
- Is the application's own session data usable across instances?
- Do logout notifications reach the right application endpoints?
- Do all nodes share consistent timeout and related hostname configurations?

Session affinity may be part of the topology, yet it does not replace proper state storage/synchronization design. Similarly, Keycloak HA does not guarantee a local session of a non-HA backend will survive if that backend goes down.

## 14. Misconceptions to Eliminate

**Single sign-on means all clients have the same permissions.** SSO reuses authentication; role scopes, mappers, audiences, and resource permissions still differ.

**Closing a tab equals logout.** A tab is not a reliable session boundary; cookies and state may persist.

**Because the user is active in the app, SSO idle is always updated.** Keycloak only records activity from interactions and mechanisms it actually processes.

**Client idle expired means the user must enter a password.** A still-valid parent SSO session may support new authorization without re-entry.

**Deleting the app cookie ends SSO.** These are two separate state stores.

**Ending SSO means every JWT is modified or loses its signature.** Old tokens remain unchanged; resources require appropriate expiration/revocation mechanisms.

**Seeing no online sessions means no background access remains.** Offline access and other credentials/tokens must be checked separately.

## 15. Test Matrix

| Scenario | What to observe |
|---|---|
| Open client A then B in same browser context | SSO reuse capability and respective client states |
| Local logout from A only | A's cookie ends; SSO/B may stay active per design |
| Reopen A while SSO remains | Can log back in without password if all conditions match |
| A hits client idle while B remains active | Individual client states and parent user session |
| SSO hits max limit | Ability to continue issuing tokens/authorizations per policy |
| App active without calling Keycloak | SSO idle may differ from app idle |
| End a user session | Clients in session, app sessions, and old tokens checked separately |
| Same account on another browser | Do not confuse one session with all devices |
| Offline access present | Test offline lifecycle separately |
| Keycloak or app node failover | State survives and logout works per HA objectives |

## 16. Hands-On Lab

In a test realm, use two interactive clients and two browser contexts:

1. Log into A, then open B to observe SSO.
2. List admin sessions and participating clients.
3. Perform local logout in A and reopen it.
4. End the user session in one test context and observe B.
5. Check the other browser for the same account to confirm scope.
6. Set different test timeouts for SSO/client/app and track real activity.
7. Test an access token issued prior to session termination to understand local JWT verification limits.
8. If offline access exists, test it separately instead of inferring from online results.

The target outcome is being able to explain which state belongs to Keycloak, which belongs to the application, and which operation affects which scope. Once the three session layers are clearly separated, the system can design timeouts and logout to match what the product promises users.