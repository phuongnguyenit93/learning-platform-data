# What Is Keycloak and What Identity and Access Management Problems Does It Solve

## 1. From Login Screens to Centralized Identity Management

An enterprise has an employee portal, a sales application, a reporting system, and a mobile app. If each application manages accounts on its own, one employee might have four passwords, four password reset workflows, and four places that must be locked when they leave the company. When the organization adds multi-factor authentication, each development team has to modify its own application. The same policies can easily end up implemented differently.

**Keycloak is an open-source Identity and Access Management (IAM) platform** that provides identity management, authentication, and information used for access control. Keycloak supports single sign-on, connecting external identity providers, user store federation, and the OpenID Connect, OAuth 2.0, and SAML protocols. These capabilities are introduced on the [official Keycloak website](https://www.keycloak.org/).

In an architecture that uses Keycloak, applications can delegate login to a shared identity system. Each application receives the result over an agreed protocol and then applies its own business rules. This protocol-based integration allows systems built on different technologies to share a single IAM platform; the [official Securing Applications and Services guide](https://www.keycloak.org/securing-apps/overview) describes protecting applications and services through standard protocols.

The running example throughout this lesson is a commerce platform consisting of:

- A customer portal for viewing and creating orders.
- An employee portal for assisting customers.
- An order API for processing requests.
- A background job for synchronizing shipping status.

The common identity problem is identifying which principal is accessing the system, how that principal authenticated, and which information is trustworthy for the application to make a decision.

## 2. Distinguishing Identity, Authentication, and Authorization

These three concepts are related but answer different questions.

| Concept | Question | Example in the commerce platform |
|---|---|---|
| Identity | Who is the principal in the system? | A customer has a stable identifier; the sync job has a service identity |
| Authentication | How does the principal prove its identity? | An employee uses a password and an additional factor |
| Authorization | Which action is the principal allowed to perform on which resource? | A support agent can view orders but cannot approve refunds |

Email addresses, display names, and identifiers do not serve the same role. An email address can change; display names can collide. In application design, the account linkage key should rely on a stable identifier scoped by the identity issuer, rather than assuming email is a permanent unique key.

Successful authentication is also not enough to permit an operation. A user can log in validly and still not be allowed to view someone else's order. An access decision usually requires both groups of information:

```text
Identity information: caller is customer-17, logged in, has role customer
Business information: order order-92 belongs to customer-23
Result: access denied because the caller does not own the order
```

Keycloak participates in providing and administering identity information. The component protecting a resource must enforce the corresponding authorization decision; hiding a button in the UI does not replace server-side checks in the API.

## 3. Where Does Keycloak Sit in the Architecture?

The diagram below is an illustrative architecture, not a mandatory configuration for every system:

```mermaid
flowchart LR
    U[User] --> W[Customer or employee portal]
    W -->|Redirects browser to log in| K[Keycloak]
    K -->|May delegate authentication| I[External identity provider]
    K -->|May federate users| L[LDAP or Active Directory]
    K -->|Protocol result| W
    W -->|Request with access credentials| A[Order API]
    A --> P[Check permissions and business data]
```

Each party has different responsibilities:

- **Keycloak:** handles the configured login flow, manages identities and sessions, and issues protocol-compliant assertions or tokens.
- **Application:** initiates the proper flow, validates the login result, and manages appropriate application state.
- **API:** verifies credentials intended for it and enforces permissions on every protected request.
- **Business data store:** stores orders, transactions, and ownership relationships used for permission checks.

Keycloak does not need to sit in the path of every packet sent to the API. For example, with JWT access tokens and local signature verification, an API can validate tokens using the appropriate public key. This approach introduces requirements for handling token expiration, key rotation, and permission changes; these are architectural decisions that must be clarified during design.

## 4. Objects You Need to Understand Right from the Start

A short conceptual model helps you read configurations without confusing scopes:

| Object | Meaning | Interpretation in the example |
|---|---|---|
| Realm | Management domain for users, clients, roles, and authentication policies | An identity domain for a system or a chosen administrative boundary |
| User | User account | Customer or employee |
| Client | Application or service registered to interact with Keycloak | Employee portal, mobile app, or API depending on design |
| Role | Role used to represent permissions or responsibilities | `customer`, `support-agent`, `refund-approver` |
| Group | Group organizing users | Southern region support team |
| Session | State associated with a login and the participating applications | An employee's browser SSO session |
| Identity provider | System capable of authenticating identities | A partner's identity provider |

These terms are described in detail in the [Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/index.html). The table above merely places them into a learning example.

A role should not be understood simply as the name of a screen allowed to be opened. For `refund-approver`, the real requirement might be approving refunds within the right organizational unit, under a monetary limit, and without self-approving a request the user created. A role represents part of the information; the remaining conditions require an appropriate permission and data model.

A group also does not automatically create a secure tenant boundary. If groups are used to organize users of enterprise customers, the application must still determine the resource's tenant and check that the caller is permitted to operate within that tenant.

## 5. Problems Keycloak Helps Solve

### 5.1. Single Sign-On Across Multiple Applications

An employee logs into the support portal and then opens the reporting system. When both applications participate in an appropriate SSO domain and the session is still valid, the redirect to the identity system can complete without prompting for credentials again.

SSO reduces how often passwords are entered, yet each application may still maintain its own session. Therefore, when designing logout, you must distinguish the Keycloak session, the application session, and already-issued tokens. You should not infer that a logout action always invalidates every copy of an access token immediately.

### 5.2. Shared Authentication Policies

Instead of having each application define its own login procedure, the system can centrally administer authentication requirements. Learning example: regular employees use one policy, while sensitive administrative actions require a higher level of authentication.

The key point during requirements analysis is determining **who needs stronger authentication, when, and with what evidence**. Simply writing "enable MFA" does not sufficiently specify the factor enrollment experience, access recovery, and support workflow for accounts that lose a factor.

### 5.3. Connecting Existing Identity Sources

Two needs are easily lumped together under "log in with another system":

- **Identity brokering:** Keycloak delegates the authentication process to an external identity provider and then receives the result.
- **User federation:** Keycloak connects to a user store such as LDAP or Active Directory to use existing identities.

Keycloak supports both approaches; the introduction of the [Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/index.html) distinguishes brokering and federation capabilities.

For example, an enterprise that already manages employees in a central directory may want to keep that source as the primary administration point. A partner that already has its own OIDC provider instead needs a trust relationship between the two systems. The choice must start from the identity source and the owner of the account lifecycle.

### 5.4. Consistent Role and Group Administration

A support group can be assigned shared roles instead of repeatedly assigning individual permissions to each member. When an employee transfers departments, changing group membership reduces manual work.

However, you must distinguish current configuration state from information already embedded in previously issued tokens. If an API only reads permissions from an unexpired token, changing a role in the identity system may not immediately change the outcome of every request. Requirements for fast permission revocation must be designed alongside session and token strategies.

### 5.5. Account and Session Lifecycle Management

An identity has a lifecycle: created, granted permissions, responsibilities changed, temporarily locked, or deactivated. In the employee offboarding example, the workflow must answer:

1. Which source originates the offboarding event?
2. Where is the account locked and through what mechanism is it synchronized?
3. How are active sessions handled?
4. For how long do services continue accepting old tokens?
5. What evidence proves that access revocation has completed?

A centralized IAM platform helps organize these operations, but completeness still depends on processes and how applications integrate.

### 5.6. Identities for Automated Services

Not every principal is a human user in a browser. A shipping sync job needs to access the API using a service identity with permissions scoped to its job.

In this model, you must distinguish the service's own permissions from the permissions of a user on whose behalf a service might act. A shared admin account used for all jobs eliminates the ability to restrict scope and audit accountability.

## 6. How Do OIDC, OAuth 2.0, and SAML Relate?

| Protocol | Key focus to remember as a beginner |
|---|---|
| OAuth 2.0 | Resource access authorization framework; an access token is used to access appropriate resources |
| OpenID Connect — OIDC | Identity layer built on OAuth 2.0, enabling clients to verify user authentication information |
| SAML 2.0 | Exchange of authentication and attribute information using assertions under the SAML protocol |

OIDC defines the ID token for information about the authentication event and the user's identity. An access token is intended for accessing resources. The two token types have different audiences and validation rules; an API should not accept an ID token in place of an access token by default. This is a core distinction in [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html).

An illustrative OIDC login flow at the conceptual level:

```mermaid
sequenceDiagram
    actor U as User
    participant C as Application
    participant K as Keycloak
    participant A as API
    U->>C: Open page requiring login
    C->>K: Initiate authentication request via browser
    K->>U: Perform authentication according to policy
    K-->>C: Return authorization code via browser
    C->>K: Exchange code for tokens per client config
    K-->>C: Return tokens
    C->>A: Call API with access token
    A->>A: Validate token and resource permissions
    A-->>C: Allowed or denied result
```

The diagram omits protocol parameters and checks to focus on responsibilities. In implementation, the application must use a proper protocol library and perform all required validations. Choosing the application type, protecting the code, where to store tokens, and how to validate tokens are subsequent design topics and cannot be deduced solely from the protocol name.

## 7. Splitting Responsibilities Through a Concrete Request

Suppose employee Lan has the `support-agent` role and sends a request to read order `order-92`.

| Step | Question to answer | Where the appropriate information lives |
|---|---|---|
| Authentication | Has the user proven identity according to policy? | Identity system and authentication flow |
| Access credential check | Is the token valid, unexpired, and intended for this API? | API protection layer |
| Functional permission | Is `support-agent` allowed to read orders? | Defined permission policy |
| Data permission | Is Lan allowed to view orders belonging to this organizational unit? | Business data and access context |
| Auditing | Can we trace who viewed the data and when? | Application logs combined with identity events |

Language-agnostic pseudocode example:

```text
readOrder(request):
    identity = validateAccessToken(request.authorization)
    requirePermission(identity, "order:read")
    order = loadOrder(request.orderId)
    requireAllowedOrganization(identity, order.organizationId)
    recordAccess(identity.subject, order.id)
    return allowedOrderFields(order, identity)
```

The pseudocode shows that identity verification is one link in the access control chain. If Lan logs in successfully but belongs to a different unit, the request must still be denied if the policy does not allow it.

## 8. When Does a Centralized Model Bring Value?

In the commerce example, the benefits are clearer when there are multiple applications, multiple development teams, or multiple identity sources. Shared policies and protocol-based integration reduce solving the same problem repeatedly in many places.

In return, the identity platform becomes critical infrastructure. The implementation team must plan for operations, backups, upgrades, monitoring, and recovery capability. The fact that an API validating JWTs locally can continue serving for a period does not mean the whole system is independent of Keycloak: new logins, new token issuance, or administrative operations may still require the service.

When evaluating a project, you can start with concrete questions:

- How many applications share identities and policies?
- Who owns user data and decides when to lock accounts?
- Is there a need to integrate partner identities, an employee directory, or customer accounts?
- Do permissions live at the functional level, resource level, tenant level, or a combination?
- After an account is locked, how long is residual access acceptable?
- Who is responsible for operating the identity system and handling login incidents?

The answers define the required IAM scope and the responsibility boundaries of the participating systems.

## 9. Check Your Understanding

**Scenario 1:** Customer A logs in validly and modifies the URL to view Customer B's order. Keycloak authenticated A; the API still needs to check order ownership and deny access if insufficient permissions exist.

**Scenario 2:** An organization already has an OIDC provider for employees and wants new applications to share that identity. You need to analyze the brokering relationship, account mapping, and trust policy; do not assume you must copy passwords into a new database.

**Scenario 3:** An administrator removes a role from an employee, yet the API still accepts the old access token. You need to examine how the API obtains permissions, token lifetimes, and revocation mechanisms; changing a role and the validity of already-issued tokens happen at different points in time.

**Scenario 4:** A nightly job needs to update shipping records. The appropriate principal is a service identity with task-scoped permissions; you should not equate this job with an employee's login session.

After this lesson, learners should be able to explain what role Keycloak plays, distinguish authentication from authorization, and point out what the application still needs to verify after receiving a result from the identity platform.