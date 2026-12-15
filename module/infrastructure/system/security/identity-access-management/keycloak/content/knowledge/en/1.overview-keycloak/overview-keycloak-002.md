# Identity Provider, Authorization Server, and Identity Broker Roles

A single login can involve Keycloak taking on multiple roles. To an application, Keycloak is the party that verifies identity and issues tokens. To an external enterprise identity system, Keycloak can be the party requesting authentication. Understanding each role helps pinpoint where accounts are managed, where tokens are issued, and where access decisions are made.

Consider a training platform with a learner portal `learning-portal`, an API `course-api`, and an enterprise identity provider `Corporate IdP`. Individual learners log in directly at Keycloak; company employees log in via `Corporate IdP`. Both groups use the same learner portal and API. This lesson uses this scenario to distinguish the three roles, independent of programming language or application framework.

## 1. Three Roles Answering Three Questions

| Role | Primary question | Output received by the consuming party |
|---|---|---|
| Identity provider — IdP | Who is the user logging in? | Authentication information and identity attributes over the appropriate protocol |
| Authorization server — AS | Which resource access credentials is the client granted? | Access token according to configured scopes, audience, and policy |
| Identity broker | How can an identity from another IdP be used to log into this system? | A linked identity relationship and a login result delivered by the broker to the application |

These names describe responsibilities within a protocol relationship. They do not necessarily correspond to three separate servers. A single Keycloak realm can fulfill multiple responsibilities simultaneously.

OpenID Connect layers identity on top of OAuth 2.0. In OIDC terminology, Keycloak is the **OpenID Provider — OP**, and the application logging users in is the **Relying Party — RP**. The OP also acts as the authorization server for the related OAuth flow. Therefore, the terms IdP and authorization server can refer to the same system while emphasizing two different functions. [OpenID Connect Core — Introduction and Terminology](https://openid.net/specs/openid-connect-core-1_0.html#Introduction).

## 2. Keycloak as an Identity Provider

When `learning-portal` needs to log a user in, it redirects the browser to Keycloak. Keycloak executes the configured authentication flow, such as password and a second factor, or leverages an existing login session. The application receives the protocol result and validates it before establishing an application session.

In OIDC, the **ID token** conveys information about the authentication event and identity to the client. In SAML, a similar role is represented by an assertion and SAML protocol conditions. You should not interpret a SAML assertion as a type of OIDC access token.

For example, after login, the learner portal knows which stable identifier and display name the user has. Whether the portal allows that person to edit a course still requires a separate authorization decision. "Logged in" only confirms an initial condition.

An identity provider does not necessarily store the original password either. Keycloak can use a federated user source or delegate login to an external IdP. When defining responsibilities, ask clearly: "Keycloak is providing identity **to whom**, and based on which authentication source?"

## 3. Keycloak as an Authorization Server

OAuth 2.0 distinguishes the resource owner, client, authorization server, and resource server. In this example:

| Example component | OAuth role |
|---|---|
| Learner with study data | Resource owner in delegated user-access scenarios |
| `learning-portal` | Client |
| Keycloak | Authorization server |
| `course-api` | Resource server |

The authorization server issues access tokens to the client according to valid grants and policies. The resource server receives the token when the client calls the API and enforces resource protection. This separation of duties is defined in [RFC 6749 §1.1](https://www.rfc-editor.org/rfc/rfc6749#section-1.1).

Not every token represents an end user. In service-to-service access, a client can act under its own identity using an allowed grant. The API must understand the principal and permissions of each token type rather than assuming every call is a learner's action.

### Access Tokens and ID Tokens Have Different Purposes

| Artifact | Purpose | Primary consumer |
|---|---|---|
| ID token | Delivers the authentication result to the OIDC client | The client that requested login |
| Access token | Presented when accessing protected resources | The corresponding resource server |
| Refresh token | Requests new tokens when authorized | The client and the token endpoint |

`learning-portal` uses an appropriate access token to call `course-api`. The API does not accept an ID token as an access pass merely because it has a valid signature. For JWT tokens, validation must include appropriate conditions such as issuer, audience, expiration, and signature; only then should permissions for the specific operation be checked.

In Keycloak, the discovery, authorization, token, and public key endpoints are all scoped to a realm. Applications can retrieve metadata from the discovery path to learn the actual endpoints rather than guessing addresses. [Keycloak — OIDC layers](https://www.keycloak.org/securing-apps/oidc-layers).

```text
https://sso.example.com/realms/learning/.well-known/openid-configuration
```

This address is an illustrative example. When configuring a real environment, the issuer trusted by the application and API must match the issuer published by that Keycloak environment.

### Business Permissions Still Need to Be Enforced

Suppose a token indicates the user has the `instructor` role. A `DELETE /courses/123` request can still be denied if course 123 belongs to another organization or the user is not an assigned manager of that course. Issuing a token and making a decision on a specific resource are two separate steps.

Keycloak can provide roles, scopes, and policy management capabilities to support authorization. The application/API must integrate and enforce the appropriate policy; merely installing Keycloak does not automatically protect every endpoint.

## 4. Keycloak as an Identity Broker

In the broker model, applications continue integrating with Keycloak, while Keycloak establishes a trust relationship with an external IdP. Users can choose enterprise login, after which Keycloak redirects them to `Corporate IdP`. After processing a valid response, Keycloak links or creates the account relationship according to the configured flow. [Keycloak — Integrating identity providers](https://www.keycloak.org/docs/latest/server_admin/#_identity_broker).

```mermaid
sequenceDiagram
    actor U as Employee
    participant P as learning-portal
    participant K as Keycloak
    participant I as Corporate IdP
    participant A as course-api
    U->>P: Open page requiring login
    P->>K: Start OIDC login
    K->>I: Redirect to corporate IdP
    I->>U: Authenticate per corporate policy
    I-->>K: Return authentication result
    K->>K: Validate and process identity linkage
    K-->>P: Complete application OIDC flow
    P->>A: Call API using Keycloak access token
    A->>A: Validate token and resource permissions
```

The diagram condenses redirect and code/token exchange steps to highlight responsibilities. In the OIDC Authorization Code flow, receiving the code and exchanging it for tokens must comply with client configuration, PKCE, and protocol requirements.

### Two Separate Trust Relationships

With `Corporate IdP`, Keycloak acts as the login-integrating party: an OIDC client/RP if using OIDC, or a service provider if using SAML. With `learning-portal`, Keycloak is the login provider. Thus a single login traverses two relationships:

```text
learning-portal  --trusts-->  Keycloak  --trusts-->  Corporate IdP
```

Typically, the application receives tokens issued by Keycloak for the application-facing relationship. The token or assertion that `Corporate IdP` sends to Keycloak does not automatically become a token accepted by `course-api`. Retrieving external tokens, if configured, is a distinct capability that must be explicitly designed.

The broker can also bridge protocols: the application uses OIDC with Keycloak while Keycloak uses SAML with the enterprise IdP. Attributes must be configured and mapped on both sides; there is no automatic equivalence between every claim or role.

## 5. Distinguishing Brokering and User Federation

Both concepts can involve external identities, yet they describe different mechanisms:

| Design situation | Interpretation |
|---|---|
| The browser is redirected to an enterprise IdP's login page and then returns to Keycloak | Identity brokering |
| Keycloak integrates a user store, such as LDAP, to look up or authenticate users per provider configuration | User federation |

A helpful diagnostic question is: "Is an independent IdP returning authentication results via a login protocol, or is Keycloak interacting with a user repository?" You should not label every integration a broker solely because the data resides on another server.

## 6. Applying This to the Learner Portal Design

Suppose there are three requirements:

1. Individual learners register and log in within the training system.
2. Enterprise employees use accounts managed by their company.
3. `course-api` has a unified token validation mechanism.

One illustrative design routes both groups through Keycloak. Individual learners use an authentication flow orchestrated by Keycloak; enterprise employees are redirected to the linked IdP. `course-api` trusts the issuer of the chosen Keycloak realm and only accepts access tokens with the appropriate audience.

A key design decision here is how enterprise identities map to internal principals. Two users sharing a displayed email is not sufficient proof that they are the same person. External identity keys must consider the issuing provider together with the subject, and the account-linking flow must perform proper verification.

Similarly, an enterprise group named `teachers` does not automatically mean "allowed to edit all courses" in the training platform. You can map that group to an instructor status, and the API continues restricting access by organization and course ownership. This is a policy choice of the example system, not a default behavior guaranteed by Keycloak.

## 7. Diagnosing by Role

| Symptom | First question to check |
|---|---|
| Cannot log in directly on Keycloak's page | Are the authentication flow, account, and authentication policy valid? |
| Enterprise login completes but returning to Keycloak fails | Are the IdP response, callback, trust relationship, and account linkage configured correctly? |
| Portal logged in, but the API rejects the token | Was the right access token sent, with the expected issuer/audience, and is it still valid? |
| Token is valid, but course editing is denied | What do the role, scope, tenant, and course-level permission policies decide? |

When describing an integration, clearly state four things: who authenticates the user, who issues tokens to the application, which issuer the application trusts, and who enforces resource access permissions. Those four answers tell you precisely whether Keycloak is acting as an IdP, authorization server, or broker at each stage.