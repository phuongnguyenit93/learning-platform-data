# What Is OAuth 2.0

## 1. The Problem: Granting an Application Access Without Sharing a Password

Suppose Lan uses a work calendar management system. Lan wants the **Meeting Planner** application to read her busy time slots to suggest meeting times. The application does not need to modify her calendar, delete events, or read Lan's mailbox.

If Meeting Planner asks for Lan's account password, the application may receive far more permissions than it actually needs. It is also difficult for Lan to revoke the application's access individually without affecting other places using the same password.

A more suitable design is:

1. Lan performs authentication at the system that manages her account.
2. The system determines which data Meeting Planner is allowed to read.
3. Meeting Planner receives an **access token** representing the granted access permissions.
4. The calendar API checks the token and policy before returning data.

In this design, Meeting Planner needs the ability to read the calendar, without needing to know Lan's password.

**OAuth 2.0 is a framework for granting an application limited access to protected resources.** The application can access resources on behalf of a user or using the application's own permissions, depending on the case. The foundational specification is [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html).

The word "framework" indicates that OAuth provides roles and message exchanges to build an authorization solution. OAuth itself does not define an organization's entire account model, business policies, or IAM administration interface.

## 2. Four Roles to Distinguish

For the calendar-reading example, there are four roles:

| Role | Meaning | In the example |
| --- | --- | --- |
| Resource owner | Entity capable of granting access to a resource; usually the user in a delegated authorization flow | Lan |
| Client | Application requesting access | Meeting Planner |
| Authorization server | System that evaluates authorization requests and issues tokens | The calendar system's authorization server |
| Resource server | API that stores or serves protected resources | Calendar API |

A system may deploy the authorization server and resource server in the same place, but the two responsibilities remain distinct: one grants authorization via tokens, and the other enforces authorization when receiving API requests.

In OAuth documentation, **client is the application**, not another name for the user or browser. A Spring application running on a backend can still be an OAuth client. A Java API that receives and validates access tokens typically acts as a resource server.

From this separation of roles, the implementation team can clearly define responsibilities:

- The account management team decides how Lan authenticates, such as password combined with MFA.
- The application management team determines which capabilities Meeting Planner is registered with.
- The Calendar API team decides whether a specific request is allowed to read Lan's calendar.

Lan passing MFA does not mean Meeting Planner is granted all permissions. Those are two separate decisions in an IAM system.

## 3. Authorization Does Not Mean Identity Authentication

The following three questions help place OAuth in the right position:

| Question | Example | Related mechanism |
| --- | --- | --- |
| Who is interacting with the system? | Is this Lan's account? | Authentication, MFA; OIDC when federated sign-in results are needed |
| What access capabilities is the application granted? | Is Meeting Planner allowed to call the calendar read API? | OAuth 2.0 |
| Is a specific request allowed to execute? | Is this token allowed to read a calendar belonging to another organization? | Token validation combined with RBAC, ABAC, and business policy at the API |

The authorization server may authenticate the user during the authorization process. However, **OAuth 2.0 itself does not provide a standard user sign-in protocol for the client**.

If the requirement is "Sign in to Meeting Planner with an identity system account", OpenID Connect, abbreviated **OIDC**, adds an identity layer on top of OAuth 2.0. OIDC defines an **ID token** for the client to verify the user authentication result. Access tokens and ID tokens have different purposes and audiences; do not interchange them. See [OpenID Connect Core 1.0 — Introduction and ID Token](https://openid.net/specs/openid-connect-core-1_0.html#Introduction).

For example, Meeting Planner may need two independent capabilities: knowing who is signing in and being able to read their calendar. During design, both requirements should be written explicitly instead of merging them into a vague phrase like "integrate OAuth login".

## 4. Scopes, Access Tokens, and Limits of Access

### 4.1. Scopes Describe the Requested or Granted Extent

Suppose the calendar system defines:

```text
calendar.freebusy.read
calendar.events.read
calendar.events.write
```

These are illustrative scope names designed by the calendar system, not a standard naming set applicable to every OAuth provider.

Meeting Planner only needs to suggest meeting times, so the design team chooses `calendar.freebusy.read`. An application that builds detailed event reports may need a different scope. Scope selection must derive from the required data and operations, following the principle of least privilege.

Do not treat the fact that a client sends a scope in a request as proof that the client has been granted that permission. The authorization server must still evaluate the client configuration, the subject's permissions, and the authorization policy.

### 4.2. Access Tokens Are Used to Access APIs

An access token is a credential representing the access permissions the client has received. When using a bearer token, the client typically passes the token via an HTTP header:

```http
GET /v1/calendars/lan/freebusy HTTP/1.1
Host: calendar.example.com
Authorization: Bearer ACCESS_TOKEN_PLACEHOLDER
```

`ACCESS_TOKEN_PLACEHOLDER` is only an illustrative placeholder, not a real token.

With a **bearer token**, any party in possession of the token can use it without needing to prove possession of a cryptographic key bound to that token. Therefore, the token must be protected in storage and in transit; use HTTPS and avoid letting tokens appear in logs, error messages, or screenshots. Bearer token usage is specified in [RFC 6750 — Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html).

A token is an access secret. The fact that it is not Lan's password does not make exposing the token safe.

### 4.3. Access Tokens Are Not Required to Be JWTs

OAuth 2.0 does not require access tokens to have a single format. A system can use a non-self-describing token, commonly called an **opaque token**, or use a structured token following an appropriate profile.

One implementation pattern with opaque tokens is for the resource server to query the authorization server via the **introspection** mechanism to retrieve the token's status and associated metadata. That mechanism is defined in [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html).

The choice of token must go hand in hand with how the API verifies it. Do not build reasoning like "the token has dots so it is valid", or "the token content can be decoded so its contents can be trusted". Reading data and verifying its origin are two different things.

### 4.4. Scopes Alone Are Not Enough to Decide Permissions on Individual Records

Suppose Meeting Planner's token allows `calendar.freebusy.read`. The API still needs to distinguish:

- Does the requested calendar belong to an allowed subject or organizational scope?
- Has Lan shared this calendar with the application under the currently applicable policy?
- Is the calendar locked from access due to an administrative decision?

An illustrative design rule is:

```text
Allow reading calendar when:
  the token is verified and accepted for Calendar API
  AND it has calendar.freebusy.read permission
  AND the calendar is within the scope the subject is allowed to access
  AND current policy permits the read operation
```

This is a mental model for the example, not standard OAuth policy syntax. It shows that issuing tokens and enforcing permissions on objects must work together.

## 5. Visualizing an Authorization Code Flow with PKCE

In a flow involving a user, an application can use **Authorization Code** combined with **PKCE**, short for Proof Key for Code Exchange.

An authorization code is an intermediate value exchanged for a token, not the access token sent to an API. PKCE binds the code exchange to a secret value generated by the client for that transaction. This mechanism helps protect when an authorization code is intercepted. See [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636.html).

```mermaid
sequenceDiagram
    actor U as Lan
    participant C as Meeting Planner
    participant A as Authorization Server
    participant R as Calendar API
    U->>C: Request to connect calendar
    C->>C: Generate state, code_verifier, and code_challenge
    C-->>U: Redirect browser to authorization endpoint
    U->>A: Authenticate and participate in consent step when needed
    A-->>U: Redirect back to redirect URI with code and state
    U->>C: Browser calls callback
    C->>C: Validate state and pending transaction
    C->>A: Exchange code, send code_verifier, and authenticate client if needed
    A-->>C: Return access token and metadata
    C->>R: Call API using access token
    R->>R: Verify token and apply policy
    R-->>C: Return permitted data
```

The diagram assumes using `state` bound to the transaction to prevent callback request forgery. Depending on the architecture, callback handling and token storage may reside on a backend or another type of client; drawing a single client does not mean every step must run in browser JavaScript.

### 5.1. Authorization Request

Below is an illustrative URL form. Placeholder values must be properly generated and encoded by the implementation library before use:

```text
https://auth.example.com/authorize
  ?response_type=code
  &client_id=meeting-planner
  &redirect_uri=https%3A%2F%2Fplanner.example.com%2Foauth%2Fcallback
  &scope=calendar.freebusy.read
  &state=TRANSACTION_BOUND_RANDOM_STATE
  &code_challenge=BASE64URL_SHA256_OF_CODE_VERIFIER
  &code_challenge_method=S256
```

In the example, the authorization server needs to know what application the `meeting-planner` client is and which callback addresses are accepted. The fact that an application sends a URL in `redirect_uri` does not mean any arbitrary URL is trusted.

PKCE uses two related values:

```text
code_verifier  = sufficiently strong random value, newly generated for the transaction
code_challenge = BASE64URL(SHA256(ASCII(code_verifier))) with S256 method
```

The client sends the challenge at the start and the verifier when exchanging the code. With only the code and without the corresponding verifier, a party that steals the code cannot satisfy the PKCE check. Uppercase values in the example are placeholders; do not copy them as constants into an application.

### 5.2. Receiving the Result and Calling the API

After the callback is accepted, the client exchanges the authorization code at the token endpoint. A client capable of keeping secrets must perform client authentication according to its configuration; PKCE does not replace that step.

The client then uses the access token to call the Calendar API. In the illustrative system, the Calendar API team explicitly configures trusted issuers, how tokens are verified, and the permissions required for each operation.

This is an important boundary: successfully exchanging the code only indicates that the client has received a token. It does not mean the Calendar API must allow every URL, every record, or every action the client requests next.

## 6. Distinguishing Value Types in the Flow

| Value | Role | Intended recipient in the typical case |
| --- | --- | --- |
| Client ID | Registered application identifier; not a secret that by itself proves application ownership | Authorization server |
| Client credential | Used to authenticate a client capable of protecting credentials | Authorization server |
| Authorization code | Intermediate, short-lived, single-use value in the code exchange flow | Token endpoint |
| Access token | Represents permission to access resources | Resource server |
| Refresh token, if issued | Requests a new access token within allowed permissions and policy | Token endpoint |
| ID token in OIDC | Conveys user authentication result for the client to verify | OIDC client |

A refresh token is not a mandatory component of every token issuance. If issued, it must be protected according to appropriate policy; do not send it to the Calendar API as an access token.

For applications installed on user devices or code distributed to the browser, a string embedded in the code should not be treated as a secret known only to the legitimate application. Conversely, a backend controlled by the organization may have the conditions to protect credentials. That difference affects how clients are registered and authenticated.

In the Meeting Planner example, leaking the Client ID does not have the same impact as leaking an access token or a backend private key. Incident response plans need to classify each value accurately rather than treating all OAuth-related strings as "passwords".

## 7. OAuth Also Serves Workload Identities

Not every OAuth interaction has a user sitting in front of a screen. Suppose a metrics aggregation service needs to fetch free/busy statistics for meeting rooms managed by the organization.

The operations team can grant dedicated permissions to this workload and choose **Client Credentials** when it fits the system's permission model. In that case, the service accesses resources under its own authority, without pretending to act on behalf of Lan. Client Credentials is intended for confidential clients according to [RFC 6749, Section 4.4](https://www.rfc-editor.org/rfc/rfc6749.html#section-4.4).

Examples of design decisions for a workload:

| Need | Permission designed for the example | Permission not needed |
| --- | --- | --- |
| Count booked meeting room hours per week | Read meeting room statistics of the right organization | Modify Lan's personal calendar |
| Export periodic reports | Read scoped reporting data | Administer accounts or delete events |

Workloads must be identified, credentials managed, permissions revoked when a service is retired, and audit logs recorded for their actions. Do not use a privileged user account merely for convenience in background tasks.

## 8. Foundational Security Principles

The original specification is not the only document to read for new implementations. [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html) updates security guidance for OAuth 2.0, including the following points:

- Public clients using Authorization Code must use PKCE; confidential clients are also recommended to use PKCE. Choose `S256` instead of exposing the verifier in the authorization request.
- The Resource Owner Password Credentials grant must not be used. Do not design flows where an application collects a user's password to exchange for tokens.
- Avoid the implicit grant and ways of returning access tokens directly via the authorization response; prefer the code exchange flow with appropriate safeguards.
- Limit privileges and audience of access tokens according to need; resource servers must reject tokens not intended for them.
- Do not pass access tokens in URL query strings. Public clients with refresh tokens must apply rotation or sender-constraining mechanisms as required by the specification.

The decisions applied to Meeting Planner can be interpreted as follows:

**Minimize data exposure.** If only free times are needed, return busy/free intervals rather than meeting titles and descriptions. This is a product and API design choice supporting the principle of least privilege.

**Minimize secret exposure points.** Support teams do not ask Lan to send real tokens in support tickets. Development teams check logging configurations so credentials are not written to error collection systems.

**Separate permission lifecycles.** When Lan stops using Meeting Planner, the system must have a way to terminate the application's access. Signing out of the UI, revoking refresh tokens, and invalidating existing access tokens are concerns that must be designed separately; do not assume a "Logout" button automatically handles all of them.

**Keep useful audit trails.** An audit record in the example might include timestamp, client identifier, action, resource, and allow/deny outcome. Storing the entire access token is not necessary to know which application requested to read the calendar.

## 9. Common Misconceptions

| Statement | Proper understanding |
| --- | --- |
| "Once OAuth is integrated, business authorization is done" | Calendar API must still check organizational scope, data objects, and current policy |
| "The application receives whatever scopes it asks for" | Requested scopes must still pass authorization decisions; the consumer must handle the permissions actually granted |
| "Having a token means it can be used at any API" | A token must be accepted for the right API and the right purpose |
| "Every OAuth token is a JWT" | OAuth does not mandate a single access token format |
| "PKCE is a new client secret" | PKCE protects the code exchange transaction; a confidential client's credential serves a separate function |
| "The user is authenticated so the application gets full permissions" | Authenticating a user and authorizing an application are two different decisions |
| "Every OAuth request requires the user to click consent" | Interactive experience depends on policy and flow type; workloads can operate under their own permissions |

## 10. Applying This Yourself to an IAM Design

Suppose the product team adds two features to Meeting Planner:

1. Read busy/free intervals to suggest meeting times.
2. When Lan actively confirms, create a new event in Lan's calendar.

Before choosing a library, describe the decisions needed:

- **Resource boundaries:** which calendars may the application read, and into which calendars may it create events?
- **Authorization scope:** the first feature only needs read access; the second may need a separate write permission, requested at the appropriate time.
- **Acting identity:** is the action on behalf of Lan, or executed by a workload under its own authority?
- **API-level checks:** does the new event belong to an allowed calendar and organization? Does Lan still have valid write permission?
- **Lifecycle:** when Lan withdraws permission or the organization disables the application, how are existing tokens handled?
- **Auditing:** can it be determined which client created the event and which subject authorized it?

A suitable option for the example is to initially request only busy/free read permission, and then request event creation permission only when that feature is actually used. If Lan does not grant write permission, the application can still keep the meeting time suggestion feature and clearly explain the current limitation.

These questions connect OAuth with the rest of IAM: authentication and MFA, user or workload identity, least privilege, resource-level controls, permission lifecycle, and auditing. OAuth provides the mechanism for a client to obtain and use access rights; the system still needs to clearly design what those rights mean in the business domain.
