# Logging Out One Session or All Sessions of a User

A user can be logged into Keycloak across multiple browsers, multiple browser profiles, or multiple devices. Within each SSO login, they can also access multiple applications. Therefore, a request to "log out the user" must specify which session is being terminated, in which realm, and whether offline access is included.

This lesson explains how to choose the right scope, operate through the UI or Admin REST API, and verify outcomes in a centralized identity management system using Keycloak. The examples use standard HTTP and generic backend design, independent of application language or framework.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Distinguish a single SSO session, an application's session, and other sessions of the same user.
- Terminate a selected session without accidentally logging out the entire account or the entire realm.
- Terminate all sessions of a user via operations with proper administrative permissions.
- Explicitly handle offline session scope, unexpired access tokens, and application-side sessions.
- Design self-service features with session ownership verification.
- Test and record evidence of outcomes in multi-tenant or multi-node systems.

## 2. One User Does Not Mean One Session

Suppose user `linh` in realm `training` has:

- Session A on a Chrome profile on a work machine.
- Session B on Firefox on a personal machine.
- Session C on a mobile phone browser.

In Session A, Linh opens both the learning application and the forum. Both applications use Keycloak to sign in and participate in that SSO context.

```mermaid
flowchart TD
    U[User linh in realm training]
    U --> A[User session A]
    U --> B[User session B]
    U --> C[User session C]
    A --> A1[Client session: learning-web]
    A --> A2[Client session: forum-web]
    B --> B1[Client session: learning-web]
    C --> C1[Client session: learning-web]
    A1 --> L1[Local session of learning app]
    A2 --> L2[Local session of forum]
```

These concepts have distinct meanings:

| Concept | What to Understand |
| --- | --- |
| User | Identity within a realm; can have multiple sessions |
| User session | User's login session at Keycloak, serving as the SSO context for participating clients |
| Client session | State portion associated with one client within a user session |
| Local application session | Cookie or session record managed by the application itself |
| Offline session | Context allowing a client to use offline tokens, with its own lifecycle and revocation mechanism |

Keycloak tracks user sessions along with the clients participating in each session. Administrators can view, terminate sessions, and manage session lifetimes from the session management area. [Keycloak User Session Management Guide](https://www.keycloak.org/docs/latest/server_admin/index.html#_user-session-management).

### 2.1. One Tab Is Not Necessarily One Session

Two tabs sharing the cookie jar of the same browser profile typically share an SSO session. Terminating the corresponding user session can affect both tabs and multiple associated applications.

Conversely, the same machine can hold multiple sessions if different browser profiles or isolated login contexts are used. Do not select a session based solely on a description like "this computer". IP addresses are also not device identifiers: multiple users can share an IP behind NAT, and a single device can change IPs.

### 2.2. Four Easily Confused Scopes

| Goal | Proper Scope to Consider |
| --- | --- |
| Exit only the current application | Clear local session according to application policy |
| Terminate one selected SSO login | Delete that exact user session of the user in the realm |
| Force a user out of their sessions | User-scoped logout operation |
| Log out everyone in the realm | Realm-level operation, with a much broader scope |

**All sessions of one user** and **all sessions of a realm** are two different actions. Do not choose a realm-level operation to address one account losing a phone.

## 3. Choosing the Appropriate Operational Path

There are three main approaches:

| Scenario | Approach |
| --- | --- |
| User wants to view and manage their own logins | Account Console, device/session activity section |
| Operations staff handles a specific user | Admin Console, selecting the exact user and their sessions |
| Support system, security portal, or automation needs integration | Backend calls Admin REST API using an authorized administrative identity |

Account Console and Admin Console are not the same permission surface. Do not put administrative tokens into the user's browser to build self-service features.

A regular **Sign Out** button inside an application can use RP-Initiated Logout to end the current SSO session. That mechanism is not an arbitrary API for selecting a session on another device. When selecting a specific session or all sessions is needed, appropriate session management capabilities must be used.

## 4. Managing via the UI

### 4.1. User Managing Their Own Sessions

In the realm's Account Console, find the device activity section, commonly named **Device activity**. Exact labels, session grouping, and available buttons depend on the Keycloak version and deployed theme.

Recommended procedure:

1. Confirm you are in the right account and realm.
2. Inspect start time, recent activity, device info, and listed applications.
3. Select the unused session or unrecognized device.
4. Use the sign-out action for that session.
5. Reload the list and verify the target session.

If choosing to sign out all devices, read carefully whether the UI includes the current session. A "sign out other devices" feature has a different target from "sign out all, including current". Do not infer the two features are identical from the word "all".

Recent Keycloak versions have changes in how the Account Console displays and manages offline sessions as well. When deploying a self-service portal or upgrading themes, re-test this feature rather than relying on an older version's UI. [Keycloak Upgrading Guide on Account UI and Offline Sessions](https://www.keycloak.org/docs/latest/upgrading/index.html).

### 4.2. Administrator Handling One User's Sessions

In the Admin Console:

1. Select the right realm.
2. Find the user and verify the account identifier, avoiding relying solely on display name.
3. Open the user's session list.
4. Choose a specific session or the user-wide logout action, depending on the goal.
5. Recheck the list after the operation.

The realm-level Sessions area can also display sessions across multiple users. When acting there, distinguish a single-row action from the **Sign out all active sessions** action that applies to the entire realm.

Remotely invalidating a session does not require the target device's browser to be open. However, the application UI on that device may only reflect the change when checking the session or making the next request.

## 5. Identifiers and Permissions When Using the Admin REST API

The examples below use:

```text
Keycloak public base URL: https://sso.example.test
Realm name: training
User ID: user-linh-01
Session IDs: session-a, session-b, session-c
```

ID values are illustrative placeholders. In real systems, use the exact IDs returned by Keycloak and treat them as opaque strings.

### 5.1. Do Not Confuse ID Types

| Value | What It Is Used For |
| --- | --- |
| Realm name | The `{realm}` segment in the Admin REST endpoints shown |
| User ID | Internal user identifier, not username or email |
| Session ID from session list | Selects the exact user session to terminate |
| Client ID | Protocol client identifier name, e.g., `learning-web` |
| Internal Client UUID | Some Admin REST endpoints require this value instead of client ID |
| `sid` in token | Protocol session identifier; do not assume it always equals the ID required by every admin API |

Use the session list from Admin REST to select a session for Admin REST. Do not parse or guess a session ID from a token string, cookie, or device name.

### 5.2. Authorizing the Administrative Actor

The token calling the API needs permission to read sessions or manage the relevant objects under the active administrative permission setup. Permissions may be granted via admin roles or fine-grained admin permissions; check each endpoint and version.

Integration design should:

- Keep administrative credentials on the backend or in a secrets manager.
- Restrict the realms, users, and actions the integration identity is permitted to perform.
- Separate the identity used for sensitive actions from end-user accounts.
- Never grant full system-wide admin privileges just to resolve an unanalyzed `403` error.
- Record both the business requester and the technical identity that executed the action.

A valid administrative token does not by itself prove the business request is valid. If the backend holds broad permissions, the backend must still verify that the requester is authorized to act on that user and session.

## 6. Listing a User's Sessions

Request to read the user's sessions:

```http
GET /admin/realms/training/users/user-linh-01/sessions HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
Accept: application/json
```

Illustrative abbreviated response:

```json
[
  {
    "id": "session-a",
    "userId": "user-linh-01",
    "username": "linh",
    "ipAddress": "192.0.2.10"
  },
  {
    "id": "session-b",
    "userId": "user-linh-01",
    "username": "linh",
    "ipAddress": "198.51.100.20"
  },
  {
    "id": "session-c",
    "userId": "user-linh-01",
    "username": "linh",
    "ipAddress": "203.0.113.30"
  }
]
```

Actual responses may include additional timestamps, clients, and other fields. Do not use array order as a criterion to pick the "current session" or "latest session" without an explicit rule.

The returned list is also subject to the caller's view permissions. A permission-filtered list is not complete proof that the user has only those exact sessions.

## 7. Logging Out Exactly One User Session

After confirming `session-b` belongs to `user-linh-01`, send:

```http
DELETE /admin/realms/training/sessions/session-b?isOffline=false HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
```

The endpoint terminates a specific session. The `isOffline` query parameter defaults to `false` per API documentation; the example states it explicitly to show intent to handle a regular session.

The documented success response is:

```http
HTTP/1.1 204 No Content
```

Do not invent a JSON body just to carry the user ID. The user ID does not appear in this session deletion path, so ownership verification must be performed beforehand in the UI or integrating backend.

Expected outcome in the example:

| Session | Before Operation | After Operation |
| --- | --- | --- |
| A | Exists | Still exists |
| B | Exists | No longer an active session |
| C | Exists | Still exists |

This terminates one user session. If session B has multiple participating clients, assess the impact across all clients belonging to session B. Do not describe this action as "only log out the learning app on Firefox" when the actual target is all of user session B.

### 7.1. Handling Error Outcomes

- `403 Forbidden`: check administrative permissions and target scope; do not escalate to user-wide or realm-wide operations.
- `404 Not Found`: check realm, session ID, online/offline type, and the possibility that the session already ended earlier.
- Auth failure or expired token: obtain a fresh valid administrative context per integration design and evaluate whether a retry is needed.
- Timeout or network error: cannot conclude the command was not executed by the server. Re-read the list before deciding to retry.

For a previously authenticated and ownership-verified request, a session disappearing due to expiration can be considered goal achieved. That does not allow a backend to treat any arbitrary nonexistent ID as a valid operation for the requester.

## 8. Logging Out All Sessions of One User

When the target is the entire user `user-linh-01` in realm `training`, use:

```http
POST /admin/realms/training/users/user-linh-01/logout HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
```

The documented success response is `204 No Content`. The request does not need a body listing individual sessions.

Endpoints for listing sessions, deleting a session, and user-level logout are documented in the [Keycloak Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

### 8.1. Why Not Simply Loop Over the Read List?

Suppose the backend reads A, B, C at 10:00:00 and deletes them one by one. Meanwhile, the user or another agent creates session D. The initial list does not contain D.

Using the user-level logout endpoint accurately expresses the intent to terminate the user's sessions and avoids reimplementing the operation over a stale snapshot. Still, this is not a ban on all future logins. If credentials remain valid, the user can create a new session after the operation.

### 8.2. Do Not Substitute the Realm-Wide Endpoint

The following endpoint has realm-wide scope:

```text
POST /admin/realms/{realm}/logout-all
```

Do not use it for a "sign out all of Linh's devices" button. Support systems should clearly display the action type in UI and logs, for example:

```text
ACTION: LOGOUT_USER_SESSIONS
REALM: training
TARGET_USER_ID: user-linh-01
```

Accurate naming helps operators recognize the scope before acting. Systems with multiple tenants sharing a realm especially need to avoid accidentally impacting every user in that realm.

### 8.3. "All Except Current Session" Is a Separate Requirement

The user-level logout endpoint does not mean keeping the active session. If business requirements call for keeping the current session, choose self-service or an appropriate implementation and positively identify the session to keep.

Do not pick the session to keep by IP or by the last item in the array. For an approach that lists and deletes other sessions, also document race limitations: a new session could appear during the operation. If the situation involves suspected compromise, trying to keep an unverified session may fail to meet incident-response goals.

## 9. Offline Sessions Require an Explicit Scope

Offline access allows applications to continue operating when the user no longer has a regular browser session. Therefore, regular browser logout should not be assumed to automatically terminate all offline permissions.

With broad administrative operations, behavior toward offline tokens and deletion of offline session records can differ from browser logout. They can also vary across versions and compatibility settings. Do not make blanket conclusions that every button labeled logout keeps offline tokens, or that every button deletes them.

Keycloak release notes document changes so that **Sign out all active sessions** in the Admin Console removes both regular and offline sessions, whereas older versions could still display invalidated offline records. This illustrates that "record still visible" and "token still usable" are two separate things to verify. [Keycloak Release Notes](https://www.keycloak.org/docs/latest/release_notes/index.html).

### 9.1. Listing Offline Sessions by User and Client

Example:

```http
GET /admin/realms/training/users/user-linh-01/offline-sessions/client-internal-uuid HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
Accept: application/json
```

`client-internal-uuid` is the internal ID of the client. Do not substitute the string `learning-web` just because that is the `client_id` used at login.

To revoke an identified offline session:

```http
DELETE /admin/realms/training/sessions/offline-session-x?isOffline=true HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
```

Both endpoints are also documented in the [Keycloak Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

### 9.2. Establish Policy Before Automating

A business policy should answer:

| Question | Example Decision |
| --- | --- |
| Does logging out one device keep offline integrations? | Yes, if only revoking the selected browser session |
| Does a suspected account compromise revoke offline access? | Yes, must inspect and terminate related offline capabilities |
| Are data-sync jobs affected? | Possibly; operations teams must know jobs will need to re-authenticate |
| Is completion defined by the record disappearing or the token being rejected? | Must verify both admin state and token behavior per goal |

When listing offline sessions across multiple clients, the same offline context may appear in multiple results. Aggregation logic must deduplicate by ID and scope rather than counting each row as an independent device. You must also ensure the actor has permission to view all clients within the target scope.

## 10. What Happens to Cookies, Tokens, and Applications?

### 10.1. Cookies on Remote Devices

The server can invalidate session records without immediately deleting every cookie stored in remote browsers. A cookie still physically existing does not mean the server will continue recognizing that session. The next request is an important checkpoint.

Do not ask users to open every device just to prove cookies are gone. The security goal is that terminated sessions are no longer accepted.

### 10.2. Refresh Tokens Bound to the Session

A token refresh attempt is a useful check after terminating a session. Use the token belonging to the exact selected session and record whether Keycloak still issues new tokens.

If refresh token rotation is enabled, control which token copy is being tested. An old token rejected because it was already rotated does not prove the logout just executed was the cause.

### 10.3. Already-Issued Access Tokens

JWT access tokens can be verified offline by APIs via signature, issuer, audience, and expiration. If an API does not check session state or another revocation mechanism, unexpired tokens may still be accepted after the user session ends.

Thus, distinguish between:

```text
No new tokens can be created from the old session
```

and:

```text
Every API immediately rejects all access tokens issued from that session
```

The two outcomes require different controls. The architecture must define acceptable revocation latency, access token lifetime, and how APIs check state. Do not file an incident solely because an old token still works without checking the API's policy.

### 10.4. Client Local Sessions

Applications may need to receive logout notifications or detect invalid sessions and then destroy local sessions. A successful Admin REST call does not prove every application has finished doing so.

Testing should include at least one new protected action in each critical application. An old page still showing a username may just be previously loaded UI data.

### 10.5. Upstream IdP Sessions

If Keycloak federates to another identity provider, the user may log back in through a still-valid upstream session. Terminating a session in Keycloak is not a guarantee that all upstream sessions across all devices are deleted. When handling compromised accounts, that authentication source must also be considered.

## 11. Building Self-Service via a Backend

Suppose a user wants to click **Sign out selected session** in an organization-built security portal. The browser sends the session ID to the portal's backend, and only the backend uses Keycloak administrative privileges.

Design flow:

```text
1. Authenticate the requester on the portal.
2. Determine realm and user ID from the trusted authentication context.
3. Enforce CSRF protection if the endpoint uses browser cookies.
4. Read the list of sessions the requester is allowed to manage.
5. Verify the selected session ID belongs to the right user and session type.
6. Call Admin REST to terminate the session.
7. Re-read state as needed and write an audit log.
8. Return a clear result to the UI.
```

Pseudocode:

```text
function revokeOwnSession(authenticatedContext, requestedSessionId):
    realm = trustedRealmFor(authenticatedContext)
    userId = authenticatedContext.keycloakUserId

    requireUserSessionManagementAllowed(authenticatedContext)
    sessions = keycloak.listUserSessions(realm, userId)
    selected = findById(sessions, requestedSessionId)

    if selected does not exist:
        return genericNotFoundOrAlreadyEnded()

    keycloak.deleteSession(realm, selected.id, isOffline=false)
    audit("SELF_SESSION_REVOKED", realm, userId, selected.id)
    return success()
```

This is design pseudocode, not a new Keycloak SDK or endpoint.

The crucial point is never letting the client submit `realm`, `userId`, and `sessionId` together and having the backend execute them verbatim with admin privileges. That can create an unauthorized object-access flaw if a user swaps IDs to another account.

For customer-support tools, a requester may act on another user, but a separate business authorization check is required. Sharing a backend service account does not replace that check.

## 12. Logout for Incident Response

### 12.1. Lost Device Without Suspected Credential Compromise

If you only want to remove one identified session:

1. Verify the user's identity and request per support procedures.
2. Identify the relevant session using multiple attributes, not just IP.
3. Terminate the selected session.
4. Verify retained sessions continue working as intended.
5. Check whether offline access or native apps on that device need additional handling.

You do not need to log out the entire realm to handle this case.

### 12.2. Suspected Password or Factor Compromise

Logout only terminates existing login states. If an attacker still holds the password, passkey, or an upstream session sufficient to re-authenticate, they can create a new session.

Incident response must coordinate appropriate actions based on evidence: protect or temporarily lock the account, rotate compromised credentials, address MFA factors, revoke associated sessions and offline access, and verify behavior afterward.

The detailed order depends on operational policy. The key point is never reporting "account fully secured" solely because the logout endpoint returned `204`.

### 12.3. Access Permission Changes

If a role is revoked or a user is moved to a different permission group, issued tokens and application permission caches may not reflect the change immediately. Logout can be part of forcing re-authentication or re-issuing tokens, but it does not replace authorization checks at the resource.

## 13. Multi-Tenancy and Multi-Node Operations

A user may have the same username in multiple realms while being distinct identities. Every administrative action must be bound to the **realm and user ID** pair. Do not use email as a system-wide identifier without controlled mapping rules.

If multiple tenants share a realm, one user might use clients belonging to different tenants within the same SSO session. Ending a user session or all user sessions can have impact beyond a single tenant application. This scope must be reflected in the UI and support policies.

In a Keycloak cluster, use supported APIs to change session state. Never edit database tables directly or clear one node's cache as a substitute for logout: doing so bypasses notification behavior, permission checks, and built-in synchronization mechanisms.

When high availability is required, verification tests should go across different nodes per the deployment topology. If one node still serves old behavior, investigate state synchronization, proxy routing, and caching; do not conclude success solely from the screen of the node that received the command.

## 14. Auditing and Outcome Verification

An operational record may include:

```json
{
  "action": "LOGOUT_SINGLE_SESSION",
  "realm": "training",
  "targetUserId": "user-linh-01",
  "targetSessionId": "session-b",
  "sessionType": "online",
  "requestedBy": "support-operator-17",
  "reasonCode": "LOST_DEVICE",
  "result": "ADMIN_API_ACCEPTED",
  "verification": "TARGET_SESSION_ABSENT"
}
```

This is a suggested log model for the integrating system. Not every field here is automatically generated by Keycloak.

Separate:

- **Command accepted by server:** appropriate HTTP response received.
- **Keycloak state reached target:** target session is no longer accepted.
- **Clients reflected logout:** local sessions and protected access have been verified.
- **Credentials cannot continue creating unauthorized sessions:** part of incident response if required.

Admin events and user events can provide additional evidence when enabled and configured for appropriate retention. Do not assume all versions emit the exact same event types for the same UI action. Avoid writing access tokens, refresh tokens, cookies, or administrative secrets into audit logs.

## 15. Hands-On Exercise and Test Matrix

Create three isolated browser contexts A, B, and C for the same user in a test environment. You can use different browser profiles; merely opening three tabs in one profile is usually insufficient to create three independent SSO sessions.

### 15.1. Single-Session Exercise

1. Log in at A, B, and C and record the session IDs from the admin list.
2. In B, use two applications participating in SSO if the environment supports it.
3. Terminate session B using the delete-single-session endpoint.
4. Re-read the list and verify A and C still exist.
5. In B, try refreshing tokens and performing a protected action in both applications.
6. Compare the behavior of old access tokens against the API's token verification policy.

### 15.2. All-User-Sessions Exercise

1. Log in again to establish multiple independent sessions.
2. Add a second user as a control.
3. Call user-level logout on the first user.
4. Verify the target sessions of the first user are no longer active.
5. Verify the control user was not logged out by this operation.
6. Verify a new login can still occur if the account and credentials remain permitted.
7. If offline access exists, explicitly check offline state and token-exchange capability per the deployment.

### 15.3. Additional Cases

| Test Case | Outcome to Evaluate |
| --- | --- |
| Session expired before deletion | Distinguish goal achieved from identifier or wrong-realm error |
| Read-only admin token | Must not be able to execute session-modifying actions |
| User submits someone else's session ID to self-service portal | Backend must not use admin privileges to execute unauthorized requests |
| Send online ID with `isOffline=true` | Do not falsely conclude the right online session was handled |
| Two tabs sharing one session | Record shared impact of ending the user session |
| Network drop after sending command | Re-read state before retrying |
| New session appears after logout-all-user | Distinguish the new session from an un-terminated old session |
| Offline session still appears in UI | Independently check record vs. offline token validity |
| One client does not receive logout notification | Detect remaining application session and its validation mechanism |
| Same username across two realms | Impact only the exact target realm and user ID |

Completion criteria must align with the scope selected upfront. For a single session, prove the exact session ended while sessions meant to stay remain active. For all sessions of a user, prove the user scope was handled without spilling over to other users, and explicitly document results for offline access and unexpired tokens when within business requirements.