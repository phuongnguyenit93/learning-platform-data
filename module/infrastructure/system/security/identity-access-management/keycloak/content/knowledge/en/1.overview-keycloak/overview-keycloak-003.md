# Single Sign-On, Authentication, and Authorization in the System

An employee opens the HR portal, views invoices, and then accesses the customer support system. All three applications can use Keycloak as a centralized login point. Users typically only enter credentials the first time, yet permissions to view HR records, approve invoices, or handle support tickets must still be evaluated independently in each application.

To design this properly, you need to separate three questions: **who the caller is**, **whether re-authentication is required**, and **which action the caller may perform on which resource**. Keycloak helps centralize identities and login policies; applications and APIs remain responsible for enforcing their own access permissions.

## 1. Three Related Concepts with Distinct Responsibilities

| Concept | Question to answer | System example |
| --- | --- | --- |
| Authentication | Can the user or service prove its identity? | Employee logs in with password and OTP at Keycloak |
| Single Sign-On — SSO | Can a prior authentication result be reused for another application within a trust scope? | Opening the invoicing app after already logging into the HR portal |
| Authorization | Is this identity permitted to perform the current action on a specific resource? | Only users with approval rights in the right unit may approve an invoice |

Successful authentication does not grant access everywhere. SSO also does not mean all applications share a single cookie, a single token, or an identical set of permissions.

For example, Lan logged in successfully and has the `invoice-view` permission. When Lan calls the approve-invoice operation, the API must still reject it if `invoice-approve` is missing, even while the SSO session remains valid.

## 2. Where Does Keycloak Sit in the Architecture?

In a typical OIDC integration, Keycloak acts as the OpenID Provider and authorization server. Each application interacts with Keycloak under a registered client identity. The resource-protecting API receives an access token and performs appropriate validation before granting access. With SAML, the application integrates as a Service Provider and receives protocol assertions.

Keycloak supports OAuth 2.0, OpenID Connect, and SAML for integrating applications across many platforms. Registering a client and enabling protocol support in the application are two separate parts of the integration. See [Keycloak Securing Applications and Services](https://www.keycloak.org/securing-apps/overview).

```mermaid
flowchart LR
    U[User and browser] --> A[HR application]
    U --> B[Invoicing application]
    A <-->|OIDC or SAML| K[Keycloak]
    B <-->|OIDC or SAML| K
    B -->|Access token| R[Invoicing API]
    R --> P[Check permissions and business data]
```

A system may have web apps, mobile apps, CLI tools, and automated services all connecting to the identity platform. Each client type has different capabilities for protecting credentials and different interaction patterns; do not copy one client configuration across all application types.

Components to distinguish:

- **Realm**: Keycloak's management scope for users, clients, roles, and many authentication policies. SSO across applications is normally designed within the same realm; it does not extend to other realms by default.
- **Client**: Registration of an application or service in Keycloak, containing details such as protocol and valid redirect URIs.
- **User**: Identity managed directly or linked from another identity source.
- **Resource server/API**: Component holding data and enforcing resource access policies.

## 3. Authentication: Proving Identity According to Policy

A login may involve multiple steps, such as entering a password, confirming an OTP, using WebAuthn, or redirecting to an external identity provider. The exact setup depends on the policies and capabilities enabled in the environment.

Keycloak orchestrates the authentication flow and manages the resulting session state. Applications do not need to collect Keycloak passwords in their own form when using standard redirect flows. This reduces the number of places exposed to credentials, though the application must still handle callbacks and its own sessions securely.

Two authenticated subjects must be distinguished:

| Subject | Typical evidence | Meaning |
| --- | --- | --- |
| User | Password, OTP, WebAuthn, or result from a linked IdP | Identifies the person using the application |
| Client | Client secret or appropriate client authentication method | Identifies the application communicating with the server |

Successful client authentication does not mean a human user just logged in. Machine-to-machine jobs may use a service identity and permissions granted to the service itself, without a human browser session.

At the same time, a session authenticated with a password may not meet the requirements of a sensitive operation. For example, transferring funds might require fresh authentication or a higher authentication level. When designing step-up mechanisms, bind the operation's requirement to verifiable evidence; do not merely check whether the user had MFA enabled at some point.

## 4. How Does SSO Work Through a Centralized Session?

Suppose the HR portal and the invoicing application both trust the same Keycloak realm.

### First Time Opening the HR Portal

1. The user accesses the HR portal and has no application session yet.
2. The portal redirects the browser to Keycloak's login endpoint according to the configured protocol.
3. Keycloak requires the user to complete authentication.
4. After successful authentication, Keycloak establishes SSO session state and returns the result to the client.
5. The client verifies the response, completes any necessary exchange, and creates the HR portal's local session.

With the Authorization Code Flow, the result returned via the browser is an authorization code. The client exchanges the code at the token endpoint; the access token and ID token are not a single interchangeable value.

### Subsequently Opening the Invoicing Application

1. The invoicing application has no local session yet, so it still initiates its own login request to Keycloak.
2. When the browser reaches Keycloak, the server may recognize an active, valid SSO session.
3. If current policies and request parameters allow, Keycloak completes the login without prompting for credentials again.
4. The invoicing application verifies the result and then establishes its own local session.

**SSO reuses authentication state at the central identity point.** The second application still participates in the protocol and maintains its own session. There is no need to share the HR portal's session cookie with the invoicing application.

```mermaid
sequenceDiagram
    participant U as Browser
    participant A as HR portal
    participant K as Keycloak
    participant B as Invoicing app
    U->>A: Initial access
    A-->>U: Redirect to Keycloak
    U->>K: Login request
    K-->>U: Authentication prompt
    U->>K: Complete authentication
    K-->>U: Result for client A
    U->>A: Callback
    A-->>U: Application A session
    U->>B: Open application B
    B-->>U: Redirect to Keycloak
    U->>K: Login request with SSO session
    K-->>U: Result for client B if policy allows
    U->>B: Callback
    B-->>U: Application B session
```

Having an SSO session does not guarantee skipping every interaction. The user might have to re-authenticate, grant consent, complete a required action, or satisfy a new authentication level. Expired sessions and browser restrictions also affect the experience; in particular, do not equate standard login redirects with silent SSO inside an iframe.

## 5. Three Lifecycles That Must Be Managed Separately

| Component | Role | What must not be assumed |
| --- | --- | --- |
| Keycloak SSO session | Holds central login state and client associations | While this exists, all APIs permit access |
| Application local session | Records user state inside a single application | Deleting the app cookie definitely ended SSO |
| Token | Carries identity or access evidence by token type | Token expiration means the user must re-enter a password immediately |

The SSO session may still be active while an access token has expired. Depending on the flow and configuration, the client can obtain a new token via the appropriate mechanism. Conversely, an already-issued JWT access token can continue being accepted by an API until expiration if the API only validates locally without an additional invalidation mechanism.

Therefore, logout design must answer clearly: which application sessions terminate, which Keycloak session terminates, and how other clients are notified. Password changes, session revocation, and effects on issued tokens must be verified according to token type, policy, and how APIs validate tokens.

Keycloak provides mechanisms for managing sessions, session/token lifetimes, as well as roles and groups. These settings must be aligned with how applications consume them rather than treating all lifecycles as one. Refer to the session and role management sections in the [Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/index.html).

## 6. Authorization: From Roles to Resource-Level Decisions

Keycloak can manage realm-level roles, client-specific roles, and groups. Which information is placed into tokens depends on configuration and granted scopes. APIs must know exactly what each claim means in their integration contract.

Simple example:

| Principal | Permission | Data scope | Permitted behavior |
| --- | --- | --- | --- |
| Accounting staff | `invoice-view` | Assigned unit | Read invoices for that unit |
| Approver | `invoice-approve` | Assigned unit, under limit | Approve eligible invoices |
| Reporting service | `report-read` | Granted aggregate data | Read data for reporting |

A role is usually only one part of the decision. The API must also check ownership, tenant, limits, and business state. Someone holding `invoice-approve` for Unit A must not approve an invoice for Unit B merely because the URL contains a valid ID.

```text
approveInvoice(caller, invoice):
    require valid access token for the invoicing API
    require caller has invoice-approve permission
    require caller can access the unit owning the invoice
    require invoice is in pending-approval state
    require amount is within caller's limit
    allow operation and record appropriate audit event
```

This is pseudocode describing policy, not token verification code to copy directly into production. Conditions must be enforced server-side across all relevant access paths.

If Keycloak Authorization Services is used, the system gains a model of resources, scopes, and policies to organize permission decisions. However, the application/API must still integrate evaluation and enforcement; enabling the feature in Keycloak does not automatically protect endpoints not wired into that mechanism.

## 7. Tokens and Sessions Do Not Replace API-Side Checks

In an OIDC integration, preserve the proper purpose of each artifact:

- **ID token** is targeted at the client to deliver the user authentication result. Do not use it by default as an access token to call APIs.
- **Access token** serves resource server access within granted scopes. APIs must validate the token according to their contract.
- **Refresh token**, when issued for the flow, is used at the token endpoint to obtain new tokens. Do not send refresh tokens to business APIs.

For JWT access tokens, decoding the payload only lets you read data; it does not prove the token is trustworthy. The API must verify the signature with a trusted key, the issuer, the expected audience, expiration, and relevant constraints of the protocol profile. Only then should trusted claims be used as inputs to authorization decisions.

A cryptographically valid token may still lack sufficient permissions for an action. A token issued for API A is also not implicitly valid at API B. Do not use a `client_id` appearing in the payload as proof that the audience is right.

Missing, expired, or invalid tokens typically correspond to an authentication error such as HTTP 401. A validly identified principal lacking sufficient permissions typically corresponds to HTTP 403. The final error format depends on the protocol and API design; error messages must not leak tokens or sensitive data.

## 8. End-to-End Scenario: HR Portal and Invoicing Application

Suppose Lan is in sales, permitted to view personal profiles and view team invoices. Minh is in accounting and also has invoice approval permission within a limit.

| Scenario | Authentication / SSO | Expected authorization outcome |
| --- | --- | --- |
| Lan opens HR portal for the first time | Completes authentication per policy | Reads permitted profile |
| Lan opens invoicing app immediately after | Can use SSO session without re-entering credentials | Reads only invoices within Lan's scope |
| Lan calls the approve-invoice API | Session or token may still be valid | Denied due to missing approval permission |
| Minh approves an invoice from another unit | Logged in and holds approval role | Denied due to out-of-scope data |
| Minh approves an amount above limit | Logged in | Requires appropriate workflow or denied per business rules |
| A token with valid signature but wrong audience calls API | Token from Keycloak | Rejected immediately at token validation step |

This table illustrates the benefit of separation of layers: changing the SSO experience does not break access control, and changing invoice approval rules does not force every application to rebuild its password system.

## 9. Common Confusions That Break Designs

### Simply Hiding a UI Button Is Authorization

Hiding buttons improves clarity, yet callers can still send direct HTTP requests. APIs must check permissions independently of the UI.

### SSO Means Sharing One Access Token Across All Applications

Each client has its own configuration and scopes. Tokens must match the intended recipient and purpose. Reusing a token more broadly than designed increases the blast radius if a token is exposed.

### Successful Login Means Trusting Every Claim in Every Token

You must verify the token's type, issuer, and intended recipient before consuming claims. Do not trust tokens grabbed from arbitrary URLs or merely because the payload resembles Keycloak data.

### Deleting a Session in Keycloak Makes Every JWT Disappear Instantly

Issued tokens are data that clients may still hold. Effective validity depends on expiration and validation/revocation mechanisms. Privileged operations need explicit design around acceptable permission freshness.

### Every System Using Keycloak Automatically Shares the Same SSO

Realm, clients, trust relationships, login flows, and browser environments must all align with the design. Independent realms do not automatically share sessions merely because they run on the same server cluster.

## 10. Pre-Configuration Model Self-Check

For any application, answer the following questions:

1. Who are the users, clients, and resource-holding APIs?
2. Does Keycloak authenticate users directly or broker to another IdP?
3. Which applications participate in the SSO scope and what is their trust evidence?
4. Where does the application create local sessions, how long do they last, and which sessions does logout affect?
5. Which issuer, audience, and token type does the API expect?
6. Which permissions come from roles/claims, and which conditions exist only in business data?
7. At what server-side point is the access decision enforced?
8. When a user is locked, a role is revoked, or a token is exposed, how long does it take before new requests are rejected?

A sound model must explain both allowed and denied cases. In particular, verify the case where a user is logged in with a valid token yet accesses the wrong resource: that is where the boundary between authentication, SSO, and authorization shows most clearly.