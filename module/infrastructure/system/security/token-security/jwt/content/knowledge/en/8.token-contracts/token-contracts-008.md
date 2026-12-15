# Distinguishing User, Application, and Machine Identities in Claims

> **Module:** SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)  
> **Chapter:** Token Contracts  
> **Scope:** Distinguishing identity types in JWTs and OAuth/OIDC at the protocol level, independent of Java, Spring, or any specific framework.

An access token can simultaneously describe **a user**, **the application that requested the token**, **a service acting on behalf of the user**, and **the API permitted to accept the token**. These roles are related but not synonymous. If a system treats all of them as a single identity, it may grant user-level privileges to an application, record the wrong principal in audit logs, or let a service use a token on behalf of another user.

Example: user Lan logs into the Storefront application. The application calls the orders API to read Lan's orders. The token may carry:

- **sub:** Lan's user identifier — the subject whose access rights are being represented.
- **client_id:** Storefront application identifier — the OAuth client that requested/holds the token.
- **aud:** orders API identifier — the service permitted to receive the token.
- **scope:** granted permissions, such as reading orders.

If an intermediary service subsequently calls an API on Lan's behalf via a delegation/token exchange flow, **act** may be needed to represent the actor. If a service calls an API under its own identity using client credentials, the subject may be a machine identity rather than a human user.

**There is no single claim meaning “the caller” across all JWTs.** Claims must be read according to the token profile, grant type, and intended usage.

## 1. Model of Identity Roles

### 1.1. Different Questions

| Role | Question | Typically related claim/concept |
|---|---|---|
| Issuer | Who created and signed the token? | **iss** |
| Subject | Who or what entity does the token represent? | **sub** |
| OAuth client / application | Which OAuth application requested or was issued the token? | **client_id** in profiles defining it |
| Authorized party | Which client is the authorized party in an OpenID Connect context? | **azp** in ID tokens |
| Actor | Who is acting on behalf of the subject in a delegation flow? | **act** per RFC 8693 |
| Recipient | Which API/client was the token issued for? | **aud** |
| Permissions | Which operations does the token permit? | **scope**, **roles**, **permissions** per profile |
| Proof of possession | Is the token bound to a sender's key/certificate? | **cnf** and corresponding proof-of-possession mechanism |

These roles answer different questions. For instance, **aud** is not the calling application's identity; **scope** is not the user's identity; **client_id** does not prove a user authenticated.

### 1.2. Distinguishing Users, Applications, and Machines

- **Human user:** an individual who logs in or authorizes resource access. In user-delegated access tokens, **sub** typically identifies the user within the issuer's scope.
- **Application (OAuth client):** software registered with the authorization server, such as a web app, mobile app, or backend client. **client_id** identifies the client registration per profile.
- **Machine/workload identity:** an automated service, daemon, job, or workload. It can use OAuth client credentials; in that case, the token represents the client/machine rather than an end user.
- **Actor:** an entity performing an action on behalf of the subject in a delegation chain. An actor can be a service or another authorized principal.

A process running on a server is not automatically a “machine identity” merely because it is software. Identity must be established via client/workload authentication and token profiles, never inferred from process names, IP addresses, or arbitrary claims.

## 2. Claims and Their Identity Meanings

### 2.1. sub — Subject Represented by the Token

The **sub** (Subject) claim identifies the principal that is the subject of the JWT. In an access token representing a user, the subject is normally the user; in a client credentials token under the RFC 9068 JWT access token profile, the subject is the client.

Example token representing a user:

~~~json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "aud": "https://api.orders.example.com"
}
~~~

Example token representing a client/machine:

~~~json
{
  "iss": "https://id.example.com",
  "sub": "inventory-worker"
}
~~~

Never assume **sub** is always a username, email, or user ID. It is an identifier within the issuer's namespace. When multiple issuers can issue tokens, identify the principal within issuer context (usually **iss + sub**) so two subjects sharing the same string are never conflated.

### 2.2. client_id — OAuth Application Issued the Token

**client_id** identifies the OAuth client in profiles defining this claim, notably JWT access tokens under RFC 9068. It answers “which OAuth client requested/received the token?”, not “which user is being represented?”.

A token may contain:

~~~json
{
  "sub": "user-42",
  "client_id": "storefront-web"
}
~~~

Here:

- **sub = user-42:** the subject is the user.
- **client_id = storefront-web:** the OAuth application using the token.

Never infer that a client may do everything a user can do. Authorization must be constrained simultaneously by user, client, audience, scope, and resource policy.

### 2.3. azp — Authorized Party in OpenID Connect

The **azp** (Authorized Party) claim belongs to the OpenID Connect ID token context. It identifies the party to which the ID token was issued, or the authorized party when multiple audiences exist per OIDC rules.

Key points:

- **azp** is an OIDC ID token concept; it is not a general claim replacing **client_id** in all access tokens.
- Relying parties must check that **aud** matches their client and validate **azp** under OIDC Core conditions, particularly when the ID token has multiple audiences or when this claim is present.
- Never use **azp** to identify the user; the user is identified by **sub**.
- Never treat an ID token as an access token merely because **azp** or **aud** contains a client ID.

### 2.4. act — Actor in Delegation / Token Exchange Flows

RFC 8693 defines the **act** claim to represent the actor in token exchange. This claim holds a JSON object describing the actor's identity; an inner **sub** field typically identifies the actor.

Illustrative example of a service acting on behalf of a user:

~~~json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "aud": "https://api.payments.example.com",
  "act": {
    "sub": "checkout-service"
  }
}
~~~

Interpretation:

- Subject remains **user-42** — whose permissions are being represented.
- Actor is **checkout-service** — the service currently acting on behalf of the subject.
- Audience is Payments API — the party permitted to accept the token.

**act** is not mandatory in every JWT or every access token. Use it only when the protocol/contract models delegation and clearly specifies how actors are verified. When nested actor chains exist, the recipient must handle them per RFC 8693 and the selected profile; never infer an actor from untrusted custom claims.

### 2.5. aud — Recipient, Not Caller

The **aud** claim identifies the intended recipient of the token. In the example above, **aud** is the Payments API. It does not tell you which user or service called the API.

An API must validate its own audience. A token with **sub = user-42** and **client_id = storefront-web** whose **aud** targets the Inventory API must be rejected at the Payments API.

### 2.6. scope, roles, and permissions — Privileges, Not Identities

Permission claims describe granted operations:

- **scope:** protocol-level permission scope, such as **orders:read**.
- **roles / permissions:** application-model privileges if defined by the profile.

They do not identify who is performing the action. Two users may hold the same scope yet be allowed to access different resources. A client holding a scope does not mean every user logging in through that client gets identical privileges.

### 2.7. cnf — Binding a Token to a Sender's Key

The **cnf** claim can carry key/certificate confirmation data bound to a token in sender-constrained profiles. It supports verifying whether the sender proves possession of the corresponding key.

**cnf is not a user ID, client ID, or actor ID.** It is confirmation metadata binding token usage to a key/certificate. Resource servers must verify proof of possession per the exact mechanism, such as mTLS or DPoP; merely reading the `cnf` claim is insufficient.

## 3. Distinguishing by OAuth Grant Type

The grant type affects the subject and how identity is interpreted in an access token. Never apply one **sub** rule to every flow.

### 3.1. Authorization Code — Application Accessing on Behalf of a User

In the Authorization Code flow, a user authorizes a web app to access resources. The app receives an access token to call APIs on the user's behalf. If user authentication identity is needed, the flow typically pairs with OpenID Connect; OAuth Authorization Code alone does not define a login result:

~~~json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "client_id": "storefront-web",
  "aud": "https://api.orders.example.com",
  "scope": "orders:read",
  "iat": 1794800000,
  "exp": 1794800600
}
~~~

In an appropriate access token profile:

- **sub** represents user-42.
- **client_id** identifies the Storefront OAuth client.
- **aud** identifies the Orders API.
- **scope** limits granted permissions.

The API must verify user-42's permission on the specific order and any applicable client policies. A registered client cannot automatically access every user's data.

### 3.2. Client Credentials — Service Calling an API Under Its Own Identity

An automated workload needs to read inventory data without representing an end user:

~~~json
{
  "iss": "https://id.example.com",
  "sub": "inventory-worker",
  "client_id": "inventory-worker",
  "aud": "https://api.inventory.example.com",
  "scope": "inventory:read",
  "iat": 1794800000,
  "exp": 1794800300
}
~~~

Under the RFC 9068 JWT access token profile, in a **client_credentials** grant, **sub** must equal the client's **client_id**. The example uses the same string for both claims to reflect that case.

Interpretation:

- Subject is the workload/client, not an end user.
- **client_id** identifies the OAuth client.
- The API grants only approved workload permissions per scope/policy.
- Never generate audit records as though a human user performed the action.

A system may use a display name “inventory-worker”, but the real identity must be authenticated by the authorization server and verified via a validated token. Never trust service names self-reported in request headers.

### 3.3. Delegation / Token Exchange — Service Acting on Behalf of a User

Suppose user-42 is logged in and an intermediary service must call the Payments API on the user's behalf. The system may use token exchange to issue a new token explicitly representing both subject and actor:

~~~json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "client_id": "checkout-service",
  "aud": "https://api.payments.example.com",
  "act": {
    "sub": "checkout-service"
  },
  "scope": "payments:create",
  "iat": 1794800000,
  "exp": 1794800300
}
~~~

This is an illustrative conceptual example; how **client_id**, **act**, and token exchange are populated must follow authorization server configuration and RFC 8693. Never assume those two claims are always identical across all delegation models.

The Payments API should note:

- **Subject:** user-42 — the represented party.
- **Actor:** checkout-service — the service performing the action.
- **Client:** the OAuth client associated with the request/token per profile.
- **Audience:** Payments API.
- **Scope:** payments:create.

The API must determine whether that actor is authorized to perform this action on behalf of the subject. Checking only whether the user has permission is insufficient if policy also constrains intermediary services.

### 3.4. Distinguishing Client Credentials from Delegation

| Aspect | Client credentials | Delegation / token exchange |
|---|---|---|
| Subject **sub** | Client/workload per RFC 9068 profile | Represented user or subject |
| Actor | Usually no separate actor claim when the client acts for itself | May be represented via **act** |
| Client | OAuth client requesting token | Client requesting token exchange/issuance per profile |
| Permissions | Workload/client permissions | Subject permissions further constrained by actor/delegation policy |
| Audit | Records workload execution | Records both subject and actor |
| Primary risk | Over-privileging service accounts | Confusing user permissions with intermediary service permissions |

Never attach a fake user to a client credentials token just to populate **sub**. If an operation must represent a user, use an appropriate grant/delegation mechanism and preserve subject context.

## 4. Identity in OpenID Connect ID Tokens

ID tokens are issued to OIDC clients to convey authentication outcomes. They are not access tokens for APIs.

Abbreviated example ID token payload:

~~~json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "aud": "storefront-web",
  "azp": "storefront-web",
  "iat": 1794800000,
  "exp": 1794800600,
  "nonce": "request-nonce-123"
}
~~~

Meaning:

- **sub:** authenticated user.
- **aud:** client the ID token was issued for.
- **azp:** authorized party per OIDC rules when applicable.
- **nonce:** binds the ID token to the authentication request in the corresponding flow.
- **iss:** OpenID Provider that issued the token.

An ID token does not need to carry **client_id** in the manner required by the RFC 9068 access token profile. Never mix claim rules between the two profiles. Relying parties must validate ID tokens per OpenID Connect Core, including audience, authorized party, nonce, and related flow conditions.

If an ID token is sent to the Orders API, the API must reject it because the token is intended for the OIDC client, not an API resource server. Having a client ID in **aud** does not turn the token into API authorization.

## 5. Machine and Workload Identity

### 5.1. A Machine Identity Is an Authenticated Principal

A machine or workload needs a verifiable identity, for example:

- A backend service calling an internal API.
- A queue worker.
- A scheduled batch job.
- An agent or workload running in cloud/container environments.

Identity must not rely solely on hostname, IP, pod name, or caller-supplied headers. Establish a client/workload identity issuance and authentication mechanism, after which the authorization server issues tokens with appropriate subject/client claims.

### 5.2. An OAuth Client Is Not Always a Single Workload Instance

**client_id** typically identifies an OAuth client registration. One registration may be shared across multiple instances or replicas. Therefore:

- Never assume one **client_id** maps 1:1 to a single physical host or process.
- If distinct workload instances must be distinguished, use a separate profile/claim or identity mechanism with lifecycle management.
- Never use **sub** or **client_id** as a substitute for proof-of-possession checks when a token must be bound to a specific sender.
- Never treat IP addresses or hostnames as cryptographic proof of workload identity.

### 5.3. Sender-Constrained Tokens

With bearer tokens, any party holding the token can attempt to use it at the valid audience. Risk can be reduced by binding the token to a key/certificate:

- **mTLS certificate-bound access tokens**: the resource server verifies the client certificate and compares its thumbprint against the **cnf** claim per RFC 8705.
- **DPoP**: the resource server verifies the per-request proof JWT and matches the key against the token per RFC 9449.

These mechanisms prove key possession per the protocol; they do not turn **cnf** into a user identity. Subject/client identities must still be verified separately.

## 6. Combining Identity with Authorization

### 6.1. Never Authorize Based on a Single Claim

An authorization decision may need to combine:

\[
\text{Decision} =
f(\text{issuer}, \text{subject}, \text{client}, \text{actor},
\text{audience}, \text{scope}, \text{resource}, \text{context})
\]

This is a conceptual model, not a standard formula. Each application determines which factors are required.

For example, the Orders API might require:

- **sub** is a user authorized to access orders.
- **client_id** belongs to the group of apps permitted to call the API.
- **act**, if present, is an authorized intermediary service.
- **aud** matches the Orders API.
- **scope** includes `orders:read`.
- Tenant and permissions on the specific order match policy.

For client credentials, the subject is a workload, so policy validates machine identity, scopes, and resources—never looking up nonexistent user permissions.

### 6.2. Audit Logs Must Accurately Record Both Subject and Actor

In delegation flows, logging only **sub** loses visibility into which service executed the action. Logging only **client_id** or **act** loses visibility into which user was represented.

Audit records should distinguish:

| Audit field | Source value | Purpose |
|---|---|---|
| Issuer | Verified **iss** | Identifies identity source |
| Subject | Verified **sub** | Who was represented |
| Client | **client_id** per profile | OAuth application involved |
| Actor | **act** if provided by profile | Service/entity acting on behalf of subject |
| Audience/service | Receiving API | Where the action occurred |
| Action/resource | Validated request | Specific operation and object |
| Decision | Policy outcome | Allow or deny and reason code |

Never write full bearer tokens or secrets into audit logs. Record verified identifiers and the minimum metadata required for investigation.

### 6.3. Caution Regarding Impersonation and Delegation

**Impersonation** and **delegation** are not the same:

- In impersonation, a system may process a request as if the actor were the subject directly; if used, clear policies and audits are essential because actor context may otherwise be obscured.
- In delegation, the subject is preserved and the actor is represented separately, enabling recipients to evaluate both identities.

Never drop **act** or overwrite **sub** with the actor merely to simplify checks. Doing so erases the distinction between who is being represented and who actually performed the action.

## 7. Design Rules for Identity Claims

### 7.1. Choose Stable, Scoped Identifiers

- Prefer stable subject identifiers that are never arbitrarily reassigned outside policy.
- Avoid mutable emails or usernames as primary identifiers when profiles require long-lived identification.
- Interpret **sub** within issuer context; never assume two issuers share a namespace.
- Separate user IDs, client registrations, workload principals, and actors.
- Never use display names for authorization.

### 7.2. Issue Only Necessary Claims

Tokens should carry only the identity data needed by resource servers to enforce policy. Keep personal information or sensitive attributes out of tokens when APIs do not need them. Signed JWTs do not encrypt payloads; bearer tokens can be read by whoever holds them.

### 7.3. Never Infer Standard Semantics from Claim Names

Claims like **user_id**, **app_id**, **service_name**, **machine_id**, **role**, or **actor_id** may be custom claims. They do not automatically carry standard meaning simply because their names sound clear.

If using custom claims:

- Define data type, authorized issuers, and applicable profiles.
- Specify which claims are mandatory and which may be ignored.
- Trust claims only after verifying signature and issuer.
- Avoid having two claims represent the same identity without precedence rules.
- Version contracts whenever semantics change.

### 7.4. Distinguish Identity Claims from Authentication Proofs

**sub** or **client_id** describes identity assertions in the token. They do not by themselves prove the current request was sent by that exact user/client. With bearer tokens, possession governs usage; if sender binding is required, use appropriate sender-constrained mechanisms. With OIDC, validate login outcomes via ID tokens and flow rules; never infer from an access token that a user just re-entered credentials.

## 8. Combined Examples and How to Read Tokens

### 8.1. User Calling an API Through an Application

~~~json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "client_id": "storefront-web",
  "aud": "https://api.orders.example.com",
  "scope": "orders:read",
  "iat": 1794800000,
  "exp": 1794800600
}
~~~

Reading: `user-42` is the subject; `storefront-web` is the OAuth client; Orders API is the audience; `orders:read` is the granted permission. The API must verify the user's permission on the specific order.

### 8.2. Workload Calling an API Under Its Own Identity

~~~json
{
  "iss": "https://id.example.com",
  "sub": "reporting-worker",
  "client_id": "reporting-worker",
  "aud": "https://api.reports.example.com",
  "scope": "reports:generate",
  "iat": 1794800000,
  "exp": 1794800300
}
~~~

Reading: the token represents a workload via client credentials. No end user is represented. The API must verify whether the workload is authorized to generate reports.

### 8.3. Intermediary Service Acting on Behalf of a User

~~~json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "client_id": "checkout-service",
  "act": {
    "sub": "checkout-service"
  },
  "aud": "https://api.payments.example.com",
  "scope": "payments:create",
  "iat": 1794800000,
  "exp": 1794800300
}
~~~

Reading: subject is `user-42`; actor is `checkout-service`; Payments API is the audience. The API needs a policy allowing that service to execute `payments:create` on behalf of `user-42`. This is a conceptual example; issuance must conform to token exchange/profile rules.

### 8.4. ID Token for a Client

~~~json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "aud": "storefront-web",
  "azp": "storefront-web",
  "iat": 1794800000,
  "exp": 1794800600,
  "nonce": "request-nonce-123"
}
~~~

Reading: the ID token proves `user-42`'s authentication outcome for the OIDC client `storefront-web`. It does not grant permission to call the Orders API.

The payloads above illustrate claims only; they are not signed JWTs and cannot be used as real tokens.

## 9. Identity-Aware Verification Flow

~~~mermaid
flowchart TD
    A[Endpoint receives token] --> B[Select profile by purpose]
    B --> C[Verify signature, issuer, audience, and token type]
    C --> D{Token profile valid?}
    D -->|No| X[Reject]
    D -->|Yes| E[Resolve subject per grant/profile]
    E --> F[Resolve client identity if profile includes it]
    F --> G[Resolve actor if delegation flow includes it]
    G --> H[Check scopes and resource permissions]
    H --> I{Identities and permissions valid?}
    I -->|No| X
    I -->|Yes| J[Log audit for subject/client/actor]
    J --> K[Permit exact operation]
~~~

Conceptual pseudocode:

~~~text
authorizeRequest(profile, verifiedClaims, request):
    subject = resolveSubject(profile, verifiedClaims.iss, verifiedClaims.sub)
    client = resolveClientIfDefined(profile, verifiedClaims.client_id)
    actor = resolveActorIfDelegated(profile, verifiedClaims.act)
    audience = verifyReceiver(profile, verifiedClaims.aud)

    reject if subject is invalid for grant/profile
    reject if client is not permitted at endpoint
    reject if actor is present but unauthorized
    reject if audience does not match
    reject if scope/permission is insufficient
    reject if subject/actor may not access resource

    recordAudit(subject, client, actor, audience, request, decision)
    ACCEPT
~~~

This is design pseudocode. Signature, issuer, audience, timing, and token profile verification must occur before claims are treated as trustworthy. Never use a resolve function to infer identity from unauthenticated request data.

## 10. Identity Testing Matrix

| ID | Token / scenario | Receiving endpoint | Expected outcome | Reason |
|---|---|---|---|---|
| I1 | User access token, valid client/audience/scope | Orders API | May accept after resource permission check | Subject and client properly distinguished |
| I2 | Client credentials token representing workload | Inventory API | May accept per workload permissions | Subject is machine/client |
| I3 | ID token with **aud** as OIDC client | Orders API | Reject | Wrong token profile and audience |
| I4 | Access token with **aud** for another API | Orders API | Reject | Wrong audience |
| I5 | Token with user **sub** but disallowed client_id | Orders API | Reject per client policy | Valid user does not make client trusted automatically |
| I6 | Client credentials token missing client identity per profile | Target API | Reject | Insufficient machine principal information |
| I7 | Token exchange with unauthorized actor | Payments API | Reject | Actor policy failed |
| I8 | Delegated token with valid subject but missing actor when required by profile | Payments API | Reject | Missing delegation context |
| I9 | Token with **azp** claim sent to resource API | Orders API | Reject if ID token/wrong profile | azp does not turn an ID token into an access token |
| I10 | Identical **sub** from two different issuers | Resource server | Do not merge principals | Identify by issuer + subject |
| I11 | Token has valid scope but subject lacks permission on resource | Orders API | Reject authorization | Scope does not replace resource authorization |
| I12 | Bearer token sent by party without proof-of-possession in sender-constrained profile | Target API | Reject | Missing key possession proof |
| I13 | Audit logs only client, omitting subject in delegation | Audit system | Test catches missing audit field | Represented user lost |
| I14 | Workload token logged as user action | Audit system | Reject wrong audit rule | Wrong principal type |

## 11. Identity Contract Design Checklist

**Principal Model**

- [ ] Clearly define whether **sub** is a user, client/workload, or other entity per grant/profile.
- [ ] Define **client_id** semantics and never treat it as a user ID.
- [ ] Use **azp** only within OIDC contexts per rules.
- [ ] Use **act** only when an explicit delegation/token exchange model exists.
- [ ] Distinguish **aud** (recipient) from caller/actor.

**Verification and Authorization**

- [ ] Issuer and subject are identified within the same trusted namespace.
- [ ] Clients/workloads are authenticated via appropriate mechanisms before token issuance.
- [ ] Client, subject, and actor are checked separately when policy requires.
- [ ] Scopes/permissions are combined with object-level resource permissions.
- [ ] Client credentials tokens are never treated as user tokens.
- [ ] ID tokens are never used as access tokens.
- [ ] Sender-constrained tokens verify proof-of-possession when required by profile.

**Audit and Operations**

- [ ] Audit records store subject, client, actor, and audience separately when present.
- [ ] Raw bearer tokens or secrets are never written to logs.
- [ ] Custom claims have schemas, semantics, and versioning.
- [ ] Tests cover confusing user/client/actor, wrong issuer, wrong audience, and missing permissions.
- [ ] Clear policies exist for delegation/impersonation and traceability.

**Key takeaway:** **sub** tells you who the token represents; **client_id** tells you which OAuth client is involved; **act** tells you who is acting on behalf of the subject in delegation flows; **aud** tells you who may receive the token. Scopes and permissions describe privileges. Only by keeping these roles distinct can a system authenticate, authorize, and audit accurately.

## References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): The **iss**, **sub**, **aud** claims and JWT structure.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): **sub**, **client_id**, and grant-type rules including client credentials.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): Subject, actor, and the **act** claim in delegation/token exchange.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): **sub**, **aud**, **azp**, and ID token validation.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth clients, client credentials, and grants.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): Protecting OAuth clients and tokens.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): Binding access tokens to client certificates.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): Binding tokens to proof of key possession.
