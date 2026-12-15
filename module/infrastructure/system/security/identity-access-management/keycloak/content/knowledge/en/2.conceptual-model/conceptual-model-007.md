# User Session, Client Session, and Token

A user opens two applications through Keycloak and then closes one tab. The other application keeps working. A few minutes later the access token expires, yet the application obtains a new token without prompting for a password. These behaviors become straightforward once you separate **user session**, **client session**, **application local session**, and **token**.

A session is state managed by a system with a lifecycle. A token is issued proof verified by a recipient for a specific purpose. They are related, not a single object; they do not share the same lifetime and do not end from a single action in every architecture.

## 1. Four layers to distinguish

| Component | Where is it managed? | Role |
| --- | --- | --- |
| User session / SSO session | Keycloak | User login state in the realm, enabling SSO |
| Client session at Keycloak | Keycloak, attached to user session and client | State of the user's participation in a specific client within that session |
| Application session | Application, backend, or corresponding client mechanism | Local login state and experience within the application |
| Token | Issued and stored/exchanged per client design | Carries access proof, authentication outcome, or capability to request new tokens |

"Client session" in the Keycloak model is not synonymous with an application backend's session cookie. Both components can relate to the same login event, yet reside in different systems.

Similarly, a user session is not the user account record. One account can have multiple concurrent sessions across different devices or browser contexts.

## 2. Relationship between user session and client session

One user login session can be associated with multiple clients. A simple model:

```mermaid
flowchart TD
    U[Lan's account] --> S1[User session on desktop browser]
    U --> S2[Another user session on another device]
    S1 --> C1[Client session: HR portal]
    S1 --> C2[Client session: invoice app]
    C1 --> A1[HR portal local session]
    C2 --> A2[Invoice app local session]
    C1 --> T1[Tokens issued for respective client flow]
    C2 --> T2[Tokens issued for respective client flow]
```

This diagram is a relationship model; it does not mean Keycloak directly stores application cookies or manages all token types identically.

In SSO, Lan logs in to the HR portal first. When the invoice app starts its own login transaction, Keycloak can use the existing user session if it satisfies requirements. The invoice app still has to complete the protocol and maintain its own client/application state.

Multiple tabs sharing the same cookie context can share login state. Do not count browser tabs to deduce the number of user sessions or client sessions; the flow, client type, and state storage mechanism determine the real relationship.

## 3. Tokens have distinct purposes

| Type | Primary consumer | Purpose | Do not use for |
| --- | --- | --- | --- |
| Access token | Resource server / API, sent by client | Proves authorization to access resources within granted scope | Replacing every session type or bypassing resource permission checks |
| ID token | OIDC client | Provides authentication outcome and identity claims | Calling business APIs by default |
| Refresh token, when issued | Client at token endpoint | Requests new tokens subject to session and policy conditions | Sending to business APIs instead of an access token |

An access token may exist as a JWT verified locally by an API. In that case, the API must verify signature, issuer, audience, expiration, and relevant constraints before using claims. Decoding the payload is not verification.

An expired ID token also does not automatically dictate that every application session must terminate at that exact instant. Applications should design session lifecycles and re-authentication requirements by policy while using the ID token for its intended protocol purpose.

Tokens are not a "live view" that stays synchronized with the account. For example, an issued access token may contain roles from issuance time. If roles change, the old token string is not rewritten.

## 4. Session creation and token issuance in a single login

A typical OIDC Authorization Code flow can be read as follows:

1. Client initiates the login transaction.
2. Keycloak authenticates the user or uses an eligible SSO session.
3. Keycloak manages the user session and client state according to the applied flow.
4. Client receives the authorization code and exchanges it at the token endpoint.
5. Client verifies the outcome and establishes its own application state.
6. Access token is sent to relevant APIs; refresh token is retained per design if issued by the flow.

An in-progress login transaction also maintains authentication-session state. Do not treat opening the login page as having an authenticated user session, and do not equate the login-page timeout with the post-login SSO lifetime.

## 5. Idle timeout, maximum lifespan, and token expiry

Three timing concepts answer three different questions:

- **Idle timeout**: how long may a session go without relevant activity?
- **Maximum lifespan**: what is the maximum duration a session may exist, even with ongoing activity?
- **Token expiry**: until what timestamp is this specific token accepted under the verification contract?

For OIDC sessions in Keycloak, SSO has its own idle/max settings; client sessions can have separate idle/max settings configurable per client. The official documentation explains these relationships and value-inheritance rules in [Session and token timeouts](https://www.keycloak.org/docs/latest/server_admin/index.html#_timeouts).

Illustrative lab policy—not default values or universal recommendations:

```text
User session:
    idle = 30 minutes
    max  = 8 hours

Sensitive application client session:
    idle = 10 minutes
    max  = 1 hour

Access token:
    lifespan = 5 minutes
```

The sensitive application can no longer refresh once its client session ends, even while the SSO user session remains active. When initiating a new login request, Keycloak may still use the valid SSO session if policy allows; that differs from refreshing an expired client session.

Actual numbers must be measured and tested in the deployed version. Do not derive exact boundaries merely from paper arithmetic because applied configurations, clock synchronization, and environment state management also play a role.

## 6. Where does "activity" happen?

A common misconception is that every request to a business API automatically extends the idle timeout in Keycloak. The API may be verifying JWTs locally without communicating with Keycloak; the identity server does not see every click inside the application.

Distinguish:

| Activity | Directly observed by |
| --- | --- |
| User typing into an unsubmitted form | Browser / application |
| Calling an API with an access token verified locally | Application and API |
| Client sending a refresh request | Keycloak |
| Starting a new login request to Keycloak | Keycloak |

A background refresh mechanism can keep activity alive differently from an expectation of "inactivity at the keyboard ends the session." If the business requirement is locking an application after user inactivity, the application must design that policy and align it consistently with sessions/tokens.

Maximum lifespan establishes an overall upper bound, but it does not replace fresh authentication requirements for a sensitive operation. Authentication timestamp, authentication level, and refresh token timestamp are distinct concepts.

## 7. Refresh is a transaction with the token endpoint

```mermaid
sequenceDiagram
    participant C as Client
    participant K as Keycloak
    participant A as API
    C->>A: Call API with access token
    A-->>C: Result when token and permissions are valid
    C->>C: Detect token nearing expiration or need new token
    C->>K: Refresh request with valid token and client auth when applicable
    K->>K: Validate token, client, session, and policy
    alt Still eligible
        K-->>C: New token response
        C->>C: Update token data per policy
    else No longer eligible
        K-->>C: Protocol error
        C->>C: End session or initiate appropriate re-login
    end
```

Refresh can fail because the token is no longer usable, the session expired or was revoked, the client is invalid, or other policy conditions fail. The client must handle error codes according to the contract rather than looping infinitely or trying to use a refresh token as an access token.

If refresh token rotation upon use is enabled, the client must store the new token and coordinate concurrent requests. Two processes using the old token simultaneously can trigger reuse-policy errors; refresh coordination is required rather than treating every error as a bad user password.

Not every flow is issued a refresh token. In particular, do not apply a user browser-session model to a machine-to-machine process without checking the actual flow and configuration.

## 8. What happens when one layer ends?

| Event | Impact to understand | What should not be assumed |
| --- | --- | --- |
| Closing a tab | Closes the open UI; persisted state depends on design | Entire Keycloak session was deleted |
| Access token expires | API must reject that token under expiration checks | User must re-enter password immediately |
| Application session ends | Application no longer accepts that local session | SSO session has also ended |
| Client session expires | Client's token-maintenance flow is bounded per policy | Every other client in the user session has expired |
| User session ends | Associated client links and session continuation are affected | Every issued JWT is immediately rejected by every API |
| User role is revoked | Current permission configuration changes | Old token payload updates automatically |

This table helps interpret "I logged out and can still get in" bug reports. Determine whether access occurs via the application session, re-login via SSO, or an API call with an already-issued token; the three symptoms have different root causes.

## 9. Logout must connect stateful systems

A logout design should specify:

1. Which local sessions the application clears or invalidates.
2. Whether logout is initiated at Keycloak via protocol.
3. How other clients are notified and handle session termination.
4. Until when APIs accept already-issued tokens.
5. Whether an external IdP, if any, retains its own session.

Back-channel logout uses direct communication from the identity provider to participating applications. Applications must validate the notification and map it to the state to terminate; do not merely register a URL and assume backend sessions disappear by themselves. The mechanism is defined in [OpenID Connect Back-Channel Logout](https://openid.net/specs/openid-connect-backchannel-1_0.html).

For JWT access tokens validated purely locally, signatures and lifetimes may remain valid after the central session ends. If revocation faster than token lifetime is required, the system needs a mechanism to satisfy that requirement while evaluating impact on latency, load, and availability.

## 10. Offline sessions are a separate lifecycle branch

Offline access serves cases where an application must act on behalf of a user when the user is no longer online. When granted and appropriately configured, offline tokens follow offline session policies rather than simply depending on online SSO timeouts.

Therefore, an offline token should not be interpreted as a "refresh token that never expires." It has idle/max policies, usage conditions, revocation capabilities, and data-protection requirements matching its configuration. Standard logout should also not be treated as proof that every offline grant has been revoked.

If an application has no offline workload requirement, do not request this capability merely to avoid handling session expiration. Every long-lived access capability needs an owner, secure storage, and a clear revocation process.

## 11. Illustrative timeline scenario

Suppose Lan logs in to app A at 09:00, then uses SSO into B at 09:05. Both applications have separate client sessions. The milestones below illustrate logic only, without predicting default configurations:

| Timestamp | Event | What to observe |
| --- | --- | --- |
| 09:00 | A completes login | User session and client A state |
| 09:05 | B completes login via SSO | Client B state attached to the appropriate session |
| 09:10 | A's access token expires | Can A refresh validly? Do not infer from B's session |
| 09:15 | Lan closes tab B | Does B's session remain at app/Keycloak or is a termination mechanism triggered? |
| 09:20 | Admin terminates user session | How are new refreshes handled; do apps receive logout? |
| 09:21 | Test already-issued token on API | Does the API validate locally or perform additional state checks? |

A sound test report must record these outcomes separately. Taking a screenshot showing "logged out" in one application does not prove the state of every client and API.

## 12. Diagnosing session issues without exposing secrets

Collect at minimum:

- Relevant realm, client, and environment.
- Timestamps of login, refresh, logout, and failure.
- Session layer under inspection: user session, client session, or application session.
- Expected issuer/audience and controlled reason for token verification failure.
- Idle/max policies and token lifetimes applicable to the flow.
- Appropriate transaction or correlation IDs; avoid putting tokens and credentials into logs.

For refresh failures after a fixed interval, check client max and SSO max. For failures occurring only with multiple open tabs, inspect refresh coordination and transaction data. For unsynchronized logouts, inspect logout notifications and how applications map sessions.

## 13. Hands-on exercise to verify the model

In a lab with two clients and one API:

1. Log in to client A, then access client B in the same browser context.
2. Record the associated sessions without copying raw tokens.
3. Use short lab lifetimes to observe access token expiration and successful refresh.
4. Set tighter policies on client B and observe the impact on A.
5. Try local logout, then try logout via Keycloak; distinguish the outcomes.
6. Test an old token against the API before and after expiration under the designed verification mechanism.
7. Modify a role, then compare a newly issued token against the permissions in an already-issued token.
8. Test the offline path separately if the environment requires and enables that feature.

After the exercise, learners should be able to explain: **which session remains active, which token remains valid, which system knows about the change, and which point enforces permissions for the current request**. This forms the foundation for designing consistent SSO and logout as the number of applications grows.
