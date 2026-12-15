# Designing an SSO Boundary

## 1. Practice Objective

A good Single Sign-On (SSO) system lets users move between permitted applications without re-entering login credentials at every application. That design must still preserve boundaries: who may log in where, which application trusts which identity source, which session may be used for which operation, and how an incident in one component spreads to others.

**An SSO boundary is the trust boundary when reusing authentication results.** This boundary is enforced through federation, client, issuer, session, token, internal account, and access policy configurations. It is not merely a box drawn around applications on a diagram.

In this practice lab, you design SSO for a SaaS platform with customers, operations staff, and a privileged administration portal. The output is a verifiable design: flow diagrams, trust tables, identity mapping rules, session policies, lifecycle handling, and a negative test suite. This is an integrative practice of IAM fundamentals, connecting authentication, MFA, RBAC/ABAC, federation, tenancy, and least privilege.

After the lesson, you need to explain two distinct decisions:

- From which source may a user leverage an existing login session?
- Should the application issue a session and specific access permissions to that person?

A convenient answer to the first question does not substitute for the resource-protection decision in the second question.

## 2. Problem Statement: An Phu Cloud Platform

An Phu Cloud provides an order management service for multiple enterprises. The system comprises the following components:

| Component | Users | Primary Resources |
|---|---|---|
| Customer Portal | Members of tenant Alpha or Beta | Orders and enterprise information |
| Reporting | Members with report-viewing permission | Reports of the exact tenant |
| Support Console | Internal support staff | Support tickets and authorized data |
| Admin Console | Privileged operations staff | Federation config, permissions, and emergency tasks |
| Orders API | Backend of the applications | Orders, processing status, and business operations |

Internal employees log in via the Workforce IdP. Customers Alpha and Beta have their own enterprise IdPs; the platform uses a Customer Identity Broker to manage those connections and issue unified identities to customer applications.

One person may simultaneously be an An Phu Cloud employee and a member of enterprise Alpha. These are two usage contexts, not proof that all their accounts and permissions should be merged.

The problem states the following requirements:

1. Moving from Customer Portal to Reporting, valid users can leverage the SSO session at Customer Identity Broker.
2. Customer sessions do not create employee or administrator sessions.
3. Support Console does not implicitly permit reading all tenants. Each access requires corresponding support authorization.
4. Admin Console requires strong and sufficiently fresh authentication for sensitive tasks.
5. Tokens issued for Reporting must not be usable as tokens for Orders API.
6. When a member is removed from a tenant, an existing SSO session at the IdP must not revive the revoked membership.
7. Upon logout, the UI must accurately describe the scope of impact and the system must be able to measure revocation latency.

The durations and service levels in this lesson are practice lab assumptions. They must be tuned to risk, product capabilities, and real operational requirements.

## 3. Separating Four Boundary Types Before Choosing Technologies

### 3.1. Identity Boundary

The identity boundary determines which source has authority to assert who someone is and which internal account the application maps that assertion to.

Customer Identity Broker and Workforce IdP may use the same deployed product, yet must still be treated as two separate trust domains in design. Conversely, separating two domain names does not create isolation if they share admin accounts, signing keys, or uncontrolled configuration rights.

The design document must specify each issuer's scope, accepted user groups, and the party responsible for configuring connections. With a broker, both legs must be examined: customer IdP to broker, and broker to application.

### 3.2. Session Boundary

At least three types of state are involved:

- Session at the IdP or broker, helping decide whether the user must re-authenticate.
- Session at each application, helping the application recognize subsequent requests.
- Tokens and grants, used to call APIs or request new tokens per granted permissions.

An IdP session is not a shared session cookie across all applications. Closing the Customer Portal session also does not prove Reporting or Workforce IdP closed their corresponding sessions.

### 3.3. Token and Resource Boundary

Each API must define which tokens are intended for it, issued by which source, and permitting which actions. Sharing the same IdP does not turn every token into evidence freely exchangeable across APIs.

In this lesson, each application has its own client; each API has an explicitly defined audience and permission set. Issuing tokens for Orders API is a separate decision from logging into Reporting.

### 3.4. Tenant and Privilege Boundary

Tenant is a scope of data and membership. Privilege is the permission level to execute high-impact actions. Neither boundary may be inferred solely from email domains, URLs sent by the browser, or the existence of a login session.

A support agent may be permitted to handle an Alpha ticket without being allowed to modify Alpha's SSO configuration. A customer tenant admin can manage Alpha members without being a platform administrator.

## 4. Reference Architecture and Trust Table

The design chooses to separate customer and employee flows. Admin Console uses its own client in the workforce domain, with stricter authentication, approval, and session policies.

```mermaid
flowchart LR
    A[Alpha IdP] --> CB[Customer Identity Broker]
    B[Beta IdP] --> CB
    CB --> CP[Customer Portal]
    CB --> RP[Reporting]

    W[Workforce IdP] --> SC[Support Console]
    W --> AC[Admin Console]

    CP --> OA[Orders API]
    RP --> RA[Reporting API]
    SC --> SG[Support access policy]
    SG --> OA
    AC --> MG[Management API]
```

Each arrow in the login section represents a configured federation relationship, not passing an entire browser session between applications. Arrows to APIs additionally require calling permissions and resource access decisions.

The trust table is the contract of the design:

| Relying Party | Accepted Identity Source | Related Client or Audience | Additional Conditions |
|---|---|---|---|
| Customer Portal | Configured customer broker | Dedicated portal client | Active account and membership |
| Reporting | Configured customer broker | Dedicated reporting client | Report-viewing permission in current tenant |
| Support Console | Workforce IdP | Dedicated support client | Active employee with support role |
| Admin Console | Workforce IdP | Dedicated admin client | Specially authorized employee, appropriate auth strength |
| Orders API | Authorization server configured for API | Orders API audience | Scope or permission and object-level permission |
| Management API | Authorization server configured for admin | Management API audience | Privilege policy, specific operation checks |

An API need not accept every issuer used by the company. When integrating multiple sources, declare each trust relationship and how principals are normalized; never widen the issuer list merely to make a failing login case work.

### Why Not Use One Client for All Applications?

Using separate clients restricts callbacks, token configs, credentials, operational permissions, and change blast radius. The Reporting team can change Reporting's callback without holding permission to edit Admin Console's callback.

This reduces coupling and blast radius, though it is not absolute isolation. If the same admin account can edit all clients or the same broker is compromised, multiple applications can still be impacted. Therefore, the design must document control-plane admin permissions as well, not solely user login flows.

## 5. Valid Login Flow Across Boundaries

The practice lab chooses OpenID Connect with Authorization Code Flow for web applications having a backend. The backend holds tokens and issues application sessions; the browser holds session cookies matching that application.

Flow from Customer Portal to Reporting:

1. The user already has a session in Customer Portal and an SSO session at Customer Identity Broker.
2. When opening Reporting, the browser lacks a Reporting session.
3. Reporting initiates its own login transaction, bound to its expected client, callback, and context.
4. The broker evaluates the existing SSO session and Reporting's policy. It may complete without prompting for password again, or require additional interaction.
5. Reporting receives the transaction outcome and completes protocol checks using a supported library.
6. Reporting maps the external identity to an internal account, checking status and memberships.
7. Reporting creates its own session. When calling APIs, it uses purpose-bound credentials or tokens.
8. Reporting API verifies read permission for each tenant resource.

OpenID Connect specifies the ID Token and how receivers validate authentication results, including issuer, audience, expiration, and nonce when applicable; applications must use the validation workflow fitting the flow. Never treat decoding JSON inside a token as validating the token. [OpenID Connect Core, ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation).

The design chooses PKCE and login transaction controls, along with exact callback registration. Do not accept arbitrary callback URLs from query parameters or use wildcards to "support all tenants." Defenses against code theft, open redirects, and authorization server mix-ups must work together. [RFC 9700, Redirect Flow Protection](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.1).

The application's `returnTo` info must also be bounded. A validated internal path can be stored in server-side transaction state; never turn a valid callback into an open relay to external URLs.

### Three Distinct Pieces of Evidence

| Evidence | Can Help Prove | Insufficient to Decide |
|---|---|---|
| Valid authentication result | User was authenticated by a trusted source | Permission to read all data |
| Active membership | User belongs to tenant per authoritative system | Holds all roles in the tenant |
| Action and resource permissions | Principal may perform specific operation | All future operations remain permitted |

For example, a user still logs in successfully at the broker yet has been removed from Alpha. Reporting must deny access to Alpha, even though the broker just authenticated that user successfully.

## 6. Mapping Identities Across the Broker

The design needs an auditable mapping model:

```text
External identity
  configuredIssuer + subject
           |
           v
Identity mapping
  internalUserId
           |
           v
Tenant memberships
  tenantId + membershipState + roleAssignments
```

For OIDC, the `iss` and `sub` pair is the basis for identifying a subject within the issuer's scope. Email is a contact attribute; sharing the same email is insufficient proof to merge accounts or grant permissions. [OpenID Connect Core, Claim Stability and Uniqueness](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

If the broker issues different subjects per client, the mapping layer must be designed accordingly; do not assume every application sees the same `sub` string. When account linking is needed, there must be a flow proving control and storing linking history, rather than matching emails and auto-merging.

For An Phu Cloud, the design chooses:

- Customer apps receive identities from the broker, mapped to `internalUserId`.
- Memberships and roles come from the platform's authoritative permission store.
- Workforce has separate mappings for employee accounts.
- A person existing in both domains does not automatically generate cross-domain permissions.
- Accepting invitations or provisioning members is a separate workflow, checking tenant and inviter permissions.

The broker may retain upstream source info for investigation. Applications use upstream info for decisions only when the claim contract clearly defines its meaning and the broker enforces corresponding constraints. An `upstreamTenant=Alpha` string lacking a control contract should not be treated as an approved membership.

### What Must Be Watched Closely in Just-in-Time Provisioning?

Just-in-time provisioning can create a minimal profile after first login. However, a policy saying "anyone logging in from Alpha's connection becomes an Alpha admin" turns a federation misconfiguration into a major privilege-granting flaw.

In this lesson, provisioning may only create or link profiles per approved policy. Memberships and roles require separate conditions. In particular, disabled accounts or memberships must not automatically be restored merely because of a new federated login.

## 7. Protecting Tenant Boundaries on Every Request

Assume a request arrives:

```http
GET /tenants/beta/orders/ORD-1042
Cookie: __Host-portal-session=<opaque-session-id>
```

A valid Alpha user session does not permit this request to read Beta data. The server must determine the target tenant, verify matching membership, and verify the resource actually belongs to that tenant.

One way to structure the decision:

```text
allow =
    sessionIsActive
    AND internalAccountIsActive
    AND membershipIsActive(targetTenant)
    AND permissionAllows(action, targetTenant)
    AND resourceBelongsTo(targetTenant)
    AND contextMeetsPolicy
```

This is a design expression, not a complete middleware. Implementers must handle missing data, expired caches, or unavailable permission services consistently.

When a user belongs to multiple tenants, switching tenants must change the server-verified context. Never just modify a frontend variable. Permission caches, data caches, and queries must also include tenant in keys or filter predicates to avoid returning data from the previous context.

For Support Console, the design chooses task-based support permissions:

```text
workforce principal
  + approved support assignment
  + target tenant
  + allowed action set
  + expiry
  + ticket reference
```

A support agent assigned to handle Alpha for a period does not become a full Alpha member. Logs must record the actual employee principal and target tenant; if a mode for acting on a customer's behalf exists, store both the initiator and the represented identity.

Never use a shared admin account for the entire support team. Doing so breaks the link between session, accountable person, and authorization decision.

## 8. Session, Cookie, and Browser Boundaries

SSO in this design operates through federation transactions, while each application maintains its own session.

Customer Portal cookie example:

```http
Set-Cookie: __Host-portal-session=<random-opaque-value>; Path=/; Secure; HttpOnly; SameSite=Lax
```

This illustrates a host-only cookie without a `Domain` attribute. Actual cookie policies must be tested with supported callback methods and browsers. `SameSite` values do not replace binding login transactions or CSRF protection for state-changing operations.

In the An Phu Cloud design:

- Portal and Reporting do not use session cookies with `Domain=.anphu.example`.
- Session IDs have adequate randomness; the server manages session state and timeouts.
- The backend rotates session IDs upon login completion or privilege-level changes.
- Tokens are never placed in navigation URLs, logs, or error messages.
- Server-side applications keep tokens in credential storage with restricted access.
- Responses containing sensitive data require appropriate cache policies.

Host-only cookies narrow the scope of cookies sent to other hosts. However, subdomains can still belong to the same "site" under browser models. If stronger isolation is needed against a less-trusted app on the same domain, evaluate origins, script execution capabilities, reverse proxy configs, and using separate domains. Simply naming cookies differently does not resolve all trust relationships in the browser.

The practice lab assumes web applications with backends. If replaced by SPAs holding tokens in the browser, or mobile apps, redesign credential storage and callback mechanisms for that client type; do not copy server-side configs verbatim.

## 9. Administrative Boundaries and Step-Up Authentication

Admin Console has its own client, policy, and session. A user already logged into Support Console can leverage part of the SSO experience yet must still satisfy Admin Console's conditions.

The design proposes three checking layers:

1. Active workforce account granted platform administration permissions.
2. Authentication evidence meeting the organization's accepted assurance level.
3. For high-impact actions, sufficiently fresh evidence and policy-permitted action.

Example durations chosen by the practice lab:

| Context | Idle Timeout | Absolute Timeout | Additional Conditions |
|---|---|---|---|
| Customer Portal | 30 minutes | 8 hours | Membership remains valid |
| Reporting | 20 minutes | 8 hours | Tenant report permission |
| Support Console | 15 minutes | 4 hours | Support assignment remains valid |
| Admin Console | 10 minutes | 1 hour | Administrative auth level |
| Change federation connection | Per transaction | Per transaction | Step-up auth within last 5 minutes and proper approval |

These numbers are not universal recommendations or protocol requirements. They help learners create clear test cases.

With OIDC, systems can use mechanisms like `max_age`, `auth_time`, `acr`, or `amr` when supported, but must define their meanings in the contract with the IdP. Never accept an unmapped `acr` string or infer "has strong MFA" from an arbitrary value.

If an application requests step-up authentication, it must verify the returned result before allowing the operation. Having sent request parameters to the IdP does not prove the requirement was satisfied.

A separate client within the same Workforce IdP still depends on that IdP's control plane and signing keys. For high isolation requirements, the design team must also evaluate independent admin domains, dedicated privileged accounts, approval workflows, and recovery capabilities. No single-line configuration creates a complete privilege boundary on its own.

## 10. Logout, Deactivation, and Revocation Latency

A "Logout" button can carry multiple meanings. UI and backend must align on the exact meaning provided.

| Event | Affected Objects in Design | What Is Not Automatically Guaranteed |
|---|---|---|
| Portal logout | Portal session and Portal-managed credentials per policy | Reporting or IdP session also ends |
| Request logout at IdP | SSO session within IdP's handling scope | All local sessions across all apps are closed |
| Revoke refresh token | Ability to use that token to obtain new tokens | All issued access tokens immediately become invalid at every API |
| Deactivate Alpha membership | Alpha access permissions | Sessions in other tenants or workforce sessions also end |
| Lock internal account | Account permissions within platform scope | Upstream account is also locked |

RP-Initiated Logout allows an application to ask the OpenID Provider to log the user out. Notifying other applications requires corresponding mechanisms and support; it cannot be inferred from redirecting to the logout endpoint. [OpenID Connect RP-Initiated Logout](https://openid.net/specs/openid-connect-rpinitiated-1_0.html).

Token revocation is a separate mechanism. For self-contained access tokens checked locally by APIs, you must design how APIs learn revocation state or accept the remaining lifetime window. Do not assume one revoke request turns every token copy into unusable data everywhere. [RFC 7009, Token Revocation and implementation considerations](https://www.rfc-editor.org/rfc/rfc7009.html#section-3).

In the practice lab, the team sets a target: membership changes must be enforced at relevant access points within at most 60 seconds. This is a problem requirement that must be proven by measurement.

One compliant approach includes:

- Membership store is the authoritative source.
- Access decisions use sufficiently fresh data with bounded cache age.
- Permission-change events can invalidate related caches and sessions.
- Privileged tasks check permission state under tighter policy.
- Measurements exist from when the change is recorded to the first denial at each enforcement point.

If an API only trusts membership embedded in a 15-minute JWT without extra state checks, that design has not proven the 60-second target. Expiration must be changed or state checks and propagation mechanisms added.

Note that cache time is not the entirety of latency: event queues, retries, un-updated nodes, and in-flight requests also exist. Testing must include slow paths, not just steady state.

## 11. Sample Design Configuration

The sample below is intent documentation, not a schema directly loadable into an IAM product. There are no secrets in the design.

```yaml
ssoBoundary:
  customer:
    issuer: https://customer-id.anphu.example
    applications:
      portal:
        clientId: customer-portal
        redirectUris:
          - https://portal.anphu.example/oidc/callback
      reporting:
        clientId: reporting-web
        redirectUris:
          - https://reports.anphu.example/oidc/callback
    identityMapping:
      externalKey: [issuer, subject]
      target: internalUserId
    authorization:
      membershipSource: platform-membership-store
      defaultDecision: deny

  workforce:
    issuer: https://workforce-id.anphu.example
    applications:
      support:
        clientId: support-console
        redirectUris:
          - https://support.anphu.example/oidc/callback
      admin:
        clientId: admin-console
        redirectUris:
          - https://admin.anphu.example/oidc/callback
        authenticationPolicy: privileged-workforce-policy

  resourceServers:
    orders:
      audience: urn:anphu:orders-api
      permissions: [orders.read, orders.update]
    reporting:
      audience: urn:anphu:reporting-api
      permissions: [reports.read]
    management:
      audience: urn:anphu:management-api
      permissions: [federation.manage, access.manage]

  session:
    sharedParentDomainCookie: false
    serverSide: true

  lifecycle:
    membershipEnforcementTargetSeconds: 60
```

Configuration still requires an accompanying document stating which authorization servers APIs accept, how credentials are managed, who may edit clients, which upstreams connect to the broker, and rollback mechanisms on misconfiguration.

Do not let tenants add issuers or metadata URLs and immediately trust them. Changing federation connections changes trust relationships: verify the requester, validate allowed endpoints, test identities, and record approval.

## 12. Decision Model in the Application

The Java pseudocode below expresses the order separating authentication and authorization. It does not implement OIDC checks, cookies, tokens, or transaction management.

```java
Decision authorize(
        ValidatedPrincipal principal,
        TenantId targetTenant,
        Resource resource,
        Action action) {

    if (!accounts.isActive(principal.internalUserId())) {
        return Decision.deny("ACCOUNT_INACTIVE");
    }

    Membership membership = memberships.findActive(
            principal.internalUserId(), targetTenant);

    if (membership == null) {
        return Decision.deny("NO_ACTIVE_MEMBERSHIP");
    }

    if (!resource.tenantId().equals(targetTenant)) {
        return Decision.deny("RESOURCE_TENANT_MISMATCH");
    }

    if (!policies.allows(principal, membership, action, resource)) {
        return Decision.deny("PERMISSION_DENIED");
    }

    return Decision.allow();
}
```

For support flows, use a dedicated policy branch checking support assignments rather than creating fake customer memberships for employees. For platform admin tasks, use a dedicated privilege policy rather than reusing tenant admin roles.

Internal reason codes aid investigation, while external responses need not reveal whether an account, tenant, or resource exists. Design docs must state what gets written to audits versus returned to clients.

APIs also must not trust a header like `X-User-Id` merely because a request arrived from an internal network. If a gateway passes verified identity down, there must be a trust contract between gateway and API, transport protection, stripping of client-supplied headers, and prevention of gateway-bypass paths. Direct API authentication still requires checking tokens matching that API.

## 13. Testing Boundaries with Negative Scenarios

Positive tests confirm users traverse expected flows. Negative tests prove unpermitted flows are genuinely blocked.

| Test Case | Action | Expected Outcome and Evidence |
|---|---|---|
| Valid customer SSO | Alpha opens Reporting after Portal login | Reporting creates its own session, Alpha permissions checked |
| Workforce domain mix-up | Use customer login result for Admin Console | Denied; audit logs wrong trust domain |
| Wrong client receiving result | Pass Portal's ID Token into Reporting transaction | Does not create Reporting session |
| Wrong API audience | Call Orders API with token meant for Reporting API | Denied at token validation point |
| Unlisted callback | Request redirect to user-supplied host | Transaction blocked, code not sent to that host |
| Mismatched transaction | Return callback unbound to initiating transaction | Does not create session |
| Cross-tenant access | Alpha user switches path to Beta | Does not return Beta data |
| Revoked membership | Keep IdP session, try entering Alpha after removal | Membership not re-granted; denied within set target |
| Self-escalation | Modify role or tenant in frontend request | Server does not accept that value as authoritative permission |
| Insufficient MFA | Open Admin Console with evidence failing policy | Requires extra auth or denies |
| Stale evidence | Try changing federation after step-up window | Change not executed before meeting conditions |
| Misunderstood logout scope | Log out of Portal then check Reporting | Matches logout contract, no assumptions |
| Slow permission cache | Revoke membership while one node lacks event | Measure real latency; exceeding target fails test |
| IdP unavailable | Start new login while IdP fails | Controlled error; does not downgrade checks |
| Key rotation | Rotate signing keys per runbook | Valid keys updated; errors do not skip signature checks |

Never record real access tokens, refresh tokens, authorization codes, or cookies in test reports. Use correlation IDs and sufficient audit attributes for reconciliation.

For IdP failures, whether existing sessions may continue or must halt is a separate decision depending on session lifetime, risk level, and permission data freshness. The design doc must specify behavior for existing sessions, new logins, and privileged actions. Do not use a generic "fail closed" phrase in place of those three decisions.

## 14. Operations and Blast Radius Containment

Centralized SSO eases managing user experience and authentication policies while turning certain components into critical dependencies. The design must explain the following operational scenarios.

**One client has credentials compromised:** disable and rotate that client's credentials, halt related grants, investigate tokens, and check callback configs. Do not assume the entire IdP's signing keys need rotation, nor assume impact stops at one client if the control plane was accessed.

**One customer connection is misconfigured:** isolate that connection, identify accounts and sessions created via it, and check whether memberships were wrongly granted. Tenant boundaries must support containing impact while fixing configuration.

**IdP admin rights are compromised:** treat as a trust-domain incident. Separating clients alone will not suffice; a process is needed to re-verify configs, credentials, keys, sessions, and related federation relationships.

**Revocation events are disrupted:** the system must detect stale permission data. For sensitive actions, do not keep permitting indefinitely merely because a cache once recorded valid permissions.

Minimal auditing for the practice lab must correlate:

```text
correlationId
eventTime
applicationId
configuredIssuer
internalPrincipalId
targetTenantId
action
decision
reasonCode
policyVersion
sessionReference
```

`sessionReference` is an identifier for correlation per log protection policy, not a session secret. Logs also require read access control, PII minimization, and appropriate retention periods.

## 15. Practice Lab Deliverables

A complete design should have six interconnected parts:

1. Diagram identifying IdPs, broker, applications, APIs, and boundary crossings.
2. Trust table listing issuers, clients, callbacks, audiences, owners, and acceptance conditions.
3. Account mapping, membership, tenant model, and linking or provisioning workflows.
4. Session and lifecycle contract: timeouts, step-up auth, logout, account lock, permission revocation.
5. Test table with inputs, expected outcomes, and evidence to collect.
6. Operational procedures for federation changes, credential rotation, IdP failures, or trust-domain incidents.

A passing design must answer concrete questions like: "A user just logged in successfully at Alpha IdP but lost Alpha membership—what happens at Reporting, at which step, and after how long?" If the answer is only "SSO already authenticated them", the authorization boundary is not yet adequately designed.

The value of an SSO boundary lies in enabling reuse of authentication results within defined bounds while keeping application, tenant, resource, and privilege decisions at their rightful authorities. Seamless login experience and explicit access boundaries must be proven by the same design.
