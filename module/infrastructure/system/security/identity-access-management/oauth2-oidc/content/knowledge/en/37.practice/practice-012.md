# Finalizing the Permission Matrix, Threat Model, and Integration Runbook

This practice connects OAuth 2.0 and OpenID Connect decisions into a coherent set of documents suitable for deploying and operating a real integration. You will define who can do what on which resources, model attack paths that could break trust boundaries, and write a runbook so development and operations teams can handle login, API calls, token refresh, revocation, and incidents.

An integration cannot be evaluated solely by whether login succeeds. The system must also prove that tokens are issued for the right clients and resources, permissions are bounded by tenant and action, sessions can be terminated, errors are handled safely, and operations teams have enough telemetry to troubleshoot without leaking credentials.

**The final deliverable of this practice consists of three interconnected artifacts: a permission matrix, a threat model, and an integration runbook.** Every decision in the permission matrix must be backed by evidence from tokens or policy sources; every risk in the threat model must map to controls and tests; every operational control must appear in the runbook.

## 1. Practice Context

You are integrating a multi-tenant SaaS platform called WorkHub. The system serves multiple organizations on shared infrastructure and comprises:

- **Web Console:** web application for each organization's employees and administrators.
- **Mobile App:** mobile application for users to view tasks and approve requests.
- **Workload Services:** background services handling notifications, synchronization, and reporting.
- **Identity Provider:** OpenID Provider/authorization server (OP/AS) responsible for authentication, token issuance, consent, refresh, and logout.
- **Orders API:** API for reading and updating orders.
- **Billing API:** API for reading invoices and managing payments.
- **Files API:** API for uploading, downloading, and sharing documents.
- **Administration API:** API for managing members and tenant configurations.
- **Support Console:** internal tool for support staff with approval-based access.

Each user may belong to one or more tenants. For example, Lan is an invoice viewer in tenant Northwind and a member manager in tenant Contoso. A role in one tenant does not automatically take effect in another tenant.

Web Console and Mobile App use the Authorization Code Flow with PKCE. Web Console has a backend capable of holding credentials server-side; Mobile App is a public client. Workload Services use workload identities to access APIs and never borrow user tokens as shared credentials. APIs verify access tokens and enforce per-resource permissions.

### 1.1. Assets to Protect

Before building the permission matrix, list the assets and the impact if compromised.

| Asset | Examples | Impact if Leaked or Tampered |
|---|---|---|
| User identity | Subject, credentials, account status | Account takeover, user impersonation |
| Client identity | Client ID, secret, private key, certificate | Application or workload impersonation |
| Authorization code | Code awaiting exchange at token endpoint | Code interception or unauthorized exchange |
| Access token | Token intended for APIs | Unauthorized data access and operations |
| Refresh token | Credential issuing new access tokens | Persistent access after access token expiration |
| Session | Cookies and session state | Session hijacking or reuse |
| Tenant membership | User relationship to tenant and roles | Cross-tenant access |
| Business data | Orders, invoices, documents | Data leakage, modification, or deletion |
| Policy and configuration | Scopes, audiences, redirect URIs, key mappings | Incorrect permission grants or trust boundary expansion |
| Audit/telemetry | Login history, access decisions | Loss of investigative capability or PII exposure |

Do not include real tokens, secrets, private keys, or cookies in practice documents. Use placeholders and simulated reference IDs.

## 2. Drawing Flows and Trust Boundaries

Before deciding permissions, draw the data flows. The objective is to identify where credentials travel, where permission decisions are made, and where tenant data is accessed.

Typical web/mobile login flow:

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Web/Mobile Client
    participant OP as OpenID Provider
    participant API as Resource API
    participant DB as Tenant Data Store

    U->>C: Start login
    C->>OP: Authorization request + state + PKCE
    OP-->>C: Redirect with authorization code
    C->>OP: Token request + code verifier
    OP-->>C: Access token + ID token
    C->>API: API request + access token
    API->>API: Validate token and authorize
    API->>DB: Query with verified tenant scope
    DB-->>API: Tenant-scoped result
    API-->>C: Response
~~~

Trust boundaries to mark:

1. User browser/device to client application.
2. Client to OP/AS.
3. Client or gateway to resource server.
4. Resource server to membership/policy store.
5. Resource server to database, cache, and object storage.
6. Workload service to token endpoint or identity broker.
7. Support Console to multi-tenant data.
8. Production systems to logging, tracing, and monitoring.

At each boundary, specify what data crosses, who authenticates the sender, how transport is protected, and how authorization is checked. HTTPS protects data in transit, yet does not prove that a client-supplied tenant ID is a tenant the user is allowed to access.

### 2.1. Distinguishing Principal Types

Never conflate user, OAuth client, and workload into a single identity.

| Principal | Example | Role in Decisions |
|---|---|---|
| User subject | Lan | Person being accessed or performing the action |
| OAuth client | `web-console` | Application requesting tokens |
| Workload identity | `orders-worker` | Service calling APIs itself or acting on behalf of a subject |
| Actor | Service performing an operation on a user's behalf | Component executing the action in delegation |
| Support operator | Support staff | Person accessing under special time-bound permissions |
| Tenant | Northwind | Data boundary and membership scope |

When a service calls an API on behalf of a user, record subject and actor separately. Client ID indicates which application requested the token; it does not automatically grant business permissions to every user of that application.

## 3. Finalizing the Permission Matrix

The permission matrix documents access decisions. Every row must specify principal, tenant, resource, action, conditions, and outcome. Do not write vague rules such as "logged-in users can access."

### 3.1. Dimensions of a Decision

A decision can be expressed as a tuple of attributes:

~~~text
Decision = (
  issuer,
  subject,
  client,
  actor,
  tenant,
  resource,
  action,
  scope,
  role,
  authentication_context,
  environment
)
~~~

Not every system needs every attribute on every request. However, the documentation must state which attributes are mandatory per API and which source supplies them.

- **Issuer and subject:** verified identity; internal account keys typically rely on the issuer/subject pair.
- **Client:** application that requested the token.
- **Actor:** workload or service acting on behalf of a subject, when delegation applies.
- **Tenant:** data scope after resolution and membership verification.
- **Resource and action:** target object and operation to perform.
- **Scope:** OAuth permission at the API or operation-group level.
- **Role/permission:** business permission scoped to tenant and resource.
- **Authentication context:** authentication strength, MFA/step-up, or session conditions when required.
- **Environment:** production, staging, or other environment.

### 3.2. Distinguishing Scope, Role, and Resource Permissions

Scopes in an access token typically represent permissions granted to a client to call an API or endpoint group. Roles typically represent business responsibilities within a tenant. Resource permissions determine whether a principal can act on a specific object.

Example:

- Scope `orders:read` allows calling the order-reading API group.
- Role `tenant_order_manager` allows managing orders within a specific tenant.
- Policy checks whether order 123 belongs to that tenant and whether the user is allowed to view this order.

A broad scope must not replace ownership or tenant boundary checks. A role named `admin` without an explicit tenant scope must likewise never be interpreted as system-wide administrative authority.

### 3.3. Sample Permission Matrix

Use the following table as a starting point. Adjust it to actual requirements and explicitly document all exceptions.

| Principal | Tenant | Resource | Action | Conditions | Decision |
|---|---|---|---|---|---|
| User with role `order_viewer` | Active tenant | Orders | Read | Active membership, scope `orders:read`, object belongs to tenant | Allow |
| User with role `order_editor` | Active tenant | Orders | Update | Active membership, scope `orders:write`, policy permits order status | Allow |
| User without membership | Any tenant | Orders | Read/Update | No relationship with tenant | Deny |
| User with role `billing_viewer` | Active tenant | Invoices | Read | Scope `billing:read`, invoice belongs to tenant | Allow |
| User with role `billing_viewer` | Active tenant | Billing | Refund | Role lacks refund permission | Deny |
| Workload `report-worker` | Policy-granted tenant | Reports | Read | Valid workload identity, audience `reports-api`, minimum scope | Allow |
| Workload `notify-worker` | Any tenant | Administration | Manage members | Lacks member management permission | Deny |
| Support operator | Approved tenant | Files | Read | Valid ticket, approval, expiration, and audit | Conditional allow |
| Anonymous | Unknown | Administration | Any | No authenticated principal | Deny |
| User with admin role in tenant A | Tenant B | Administration | Manage | No admin membership in B | Deny |

For each row, add operational columns:

- Evidence source: token claims, membership store, policy engine, or workload registry.
- Policy owner.
- Cache TTL if applicable.
- Audit/log event to emit.
- Test case verifying allow and deny.
- Review date and approval status.

### 3.4. Decision Rules

Write rules in plain language before translating them into technical policies:

1. Deny by default if any required principal, tenant, resource, or action is missing.
2. Trust claims only after verifying the token for issuer, audience, signature, expiration, and profile.
3. A tenant selector from URL, hostname, or header is merely a scope request; membership must be resolved and verified.
4. Roles are effective only within the tenant where they are assigned.
5. Scopes must fit the API; per-object permissions are still checked independently.
6. Client identity does not replace user authorization.
7. Workloads may call only resources permitted by policy.
8. Cross-tenant support is a distinct privilege requiring approval, time bounds, and audit.
9. All permission changes must take effect within a defined timeframe; caches must not hold revoked permissions too long.
10. Absent an explicit allow rule, deny and log a safe reason.

### 3.5. Permission Matrix Template to Complete

Copy this template for each API and fill in the missing cells:

| Principal/actor | Tenant scope | Resource | Action | Scope | Role/permission | Additional Conditions | Verification Source | Allow/Deny |
|---|---|---|---|---|---|---|---|---|
| `<principal>` | `<tenant>` | `<resource>` | `<action>` | `<scope>` | `<role>` | `<condition>` | `<evidence source>` | `<decision>` |

If an API has multiple actions, create separate rows for read, create, update, delete, approve, export, and administer. Do not lump operations with different impacts into a single `manage` permission without an explicit definition.

## 4. Building the Threat Model

The threat model helps the implementation team identify what can be attacked, what preconditions an attacker needs, what the impact is, and which controls mitigate the risk. Use STRIDE as a categorization framework, focusing on WorkHub's OAuth/OIDC flows and tenant boundaries.

### 4.1. Identifying Threat Actors

Potential actors include:

- Valid users attempting to access unauthorized tenants or resources.
- Attackers stealing authorization codes, tokens, cookies, or client credentials.
- Misconfigured or compromised client applications.
- Compromised workloads/services.
- Tenant administrators acting beyond their boundaries.
- Support staff abusing cross-tenant privileges.
- Misconfigured third parties or providers.
- Individuals with inappropriate access to logs, backups, or telemetry.

Do not assume every request comes from an end user. Workloads, gateways, browser extensions, automation, and support operators can all originate requests.

### 4.2. STRIDE for OAuth/OIDC Integration

| STRIDE | Threat in WorkHub | Impact | Controls to Document |
|---|---|---|---|
| Spoofing | Impersonating issuer, client, workload, or tenant host | Identity confusion | Issuer allowlist, client authentication, workload federation, domain verification |
| Tampering | Altering state, redirect URI, tenant header, or policy mapping | Hijacked callback destination or data scope | State binding, exact redirect URI, trusted proxy, immutable tenant context |
| Repudiation | User/service denies performing an action | Decisions cannot be traced | Audit events, correlation IDs, actor/subject separation, log integrity |
| Information disclosure | Tokens in logs, IDOR, cross-tenant cache | Credential or data leakage | Redaction, audience checks, tenant-scoped queries/caches, least privilege |
| Denial of service | Token endpoint polling/retry storms, JWKS fetch floods | Login/API unavailability | Rate limits, backoff, jitter, caching, circuit breakers, concurrency caps |
| Elevation of privilege | Scope escalation, global roles, abused refresh tokens | Excessive privileges | Scope policies, tenant-scoped roles, sender constraints/rotation, object authorization |

STRIDE is a taxonomy for surfacing questions, not an exhaustive control checklist. For each risk, document affected flows, exploit preconditions, likelihood, impact, existing controls, residual risk, and accountable owner.

### 4.3. Key Abuse Cases

Model at least the following scenarios:

**A. Authorization code interception or replay**

An attacker obtains a code from a callback or log and tries to exchange it. Defenses include Authorization Code Flow, PKCE `S256`, exact redirect URI matching, `state`, issuer validation, and single-use codes. Test already-used codes, wrong verifiers, and invalid callbacks.

**B. Authorization server mix-up**

A client supports multiple issuers without verifying the response issuer. A code could be sent to the wrong token endpoint. Defenses include RFC 9207 issuer responses or per-issuer redirect URIs combined with stored transaction state.

**C. Token leakage**

Access tokens or refresh tokens leak via logs, browser storage, crash dumps, proxies, or telemetry. Mitigate via proper storage, TLS, redaction, token TTLs, rotation, and sender constraints when supported. Define how issued tokens are revoked and handled.

**D. Cross-tenant access**

A user alters a tenant ID in a URL/header or guesses object IDs. Defenses include membership checks, tenant-scoped roles, object-level authorization, queries with tenant predicates, and tenant-keyed caches. Test across two tenants sharing identical object IDs.

**E. Refresh token reuse**

An attacker uses a rotated refresh token or multiple concurrent requests use the same token. Defenses include single-flight, atomic persistence of new tokens, rotation/reuse detection, and clear recovery when responses are lost.

**F. JWKS/key rotation failure**

A resource server fails to update keys or fetches keys from an untrusted source. Defenses include issuer-bound JWKS URIs, algorithm allowlists, controlled refresh upon encountering an unknown `kid`, and an emergency key-compromise runbook.

**G. Consent or scope overreach**

A client requests excessive permissions, or users do not understand what data is shared. Defenses include minimal scopes, transparent consent, separating sensitive permissions, and periodic reviews.

**H. Cross-tenant support abuse**

A support operator uses broad privileges to read data outside an active ticket. Defenses include approvals, time-bound access, mandatory justification, actor/subject auditing, and anomalous-access alerts.

### 4.4. Risk Register

Use this table to capture threat modeling outcomes:

| ID | Asset/Flow | Threat and Exploit Preconditions | Impact | Likelihood (1-5) | Severity (1-5) | Controls | Residual Risk | Owner |
|---|---|---|---|---:|---:|---|---|---|
| T-01 | Token callback | Code leaked prior to exchange | Account/API compromise |  |  | PKCE, state, exact redirect |  |  |
| T-02 | Tenant data | Selector altered and membership check missing | Cross-tenant disclosure |  |  | Tenant context, object policy |  |  |
| T-03 | Refresh token | Old token replayed or refresh race | Session hijacked or terminated |  |  | Rotation, single-flight |  |  |
| T-04 | Audit | Tokens written into logs | Credential exposure |  |  | Redaction, access control |  |  |
| T-05 | Support | Cross-tenant privilege abused | Data exposure |  |  | Approval, expiry, audit |  |  |
| T-06 | Workload identity | Wrong subject or audience mapping lets workload call unauthorized APIs | Unauthorized service access |  |  | Issuer/subject binding, audience restriction, workload policy |  |  |
| T-07 | Consent and scope | Client requests or receives permissions beyond business need | Excessive data access |  |  | Least privilege, consent review, scope policy |  |  |

Initial priority scores can be computed by multiplying likelihood by impact. This is solely a prioritization aid for discussion, not a substitute for engineering judgment. A low-probability risk with catastrophic impact may still require immediate mitigation.

## 5. Writing the Integration Runbook

A runbook is an actionable guide for setup, deployment, operations, and troubleshooting. It must state prerequisites, operational steps, expected results, verification steps, and recovery steps. Avoid putting real secrets or production-specific secret values in shared documentation.

### 5.1. Provider and Client Details

Each provider profile must capture:

| Field | Value to Document |
|---|---|
| Provider/issuer | Exact issuer identifier |
| Discovery metadata | URI and verification timestamp |
| Authorization endpoint | Verified endpoint |
| Token endpoint | Verified endpoint |
| JWKS URI | URI bound to trusted issuer |
| UserInfo endpoint | If used by application |
| Revocation/introspection | Endpoints and client auth method if supported |
| End-session endpoint | If RP-Initiated Logout is supported |
| Client ID | Client identifier, not secret |
| Client type | Public or confidential |
| Redirect URI | Exact URI per environment |
| Grant/response type | Authorization Code, refresh if permitted |
| PKCE | Mandatory S256 for public clients and per policy |
| Client authentication | Registered method |
| Scopes/resources | Minimal list per API |
| Token profile | JWT/opaque, issuer, audience, claims |
| Logout mode | RP-Initiated, Front-Channel, Back-Channel if any |
| Owner and contact | Owning team and support channel |

Do not include client secrets, private keys, certificate private material, or tokens in the runbook. Record only the secret reference name and secure management location.

### 5.2. Runbook: Client Registration and Configuration

1. Confirm the issuer is on the trusted provider list.
2. Fetch metadata over HTTPS and verify the `issuer` field matches exactly.
3. Record verified endpoints, JWKS URI, and protocol capabilities.
4. Select the proper client type. Public clients embed no secrets; confidential clients store credentials in a secret manager or equivalent secure store.
5. Register exact redirect URIs per environment.
6. Enable Authorization Code Flow and PKCE `S256` per policy.
7. Select a client authentication method supported by the provider.
8. Register minimum required scopes and resources.
9. Configure issuer response validation for multi-provider flows.
10. Test login, callback, token exchange, token validation, and logout in sandbox/staging.
11. Archive the profile, test evidence, owner, and review date.
12. Promote to production only after critical security findings are resolved or documented risk acceptance exists.

### 5.3. Runbook: Login and Session Creation

When a user initiates login:

1. Client creates a random transaction reference.
2. Client generates a fresh `state` and PKCE verifier; computes code challenge using `S256`.
3. For OIDC, generate `nonce` if required by the flow.
4. Store the transaction client/server-side per architecture, bound to issuer, redirect URI, token endpoint, and expiration.
5. Redirect browser to the configured authorization endpoint.
6. On callback, look up the transaction by `state` and check it is unexpired and unused.
7. Verify response issuer per RFC 9207 or separate callback route.
8. Handle authorization errors after verifying `state` and issuer.
9. Send the authorization code to the stored token endpoint of the exact issuer, along with PKCE verifier and client authentication if needed.
10. Verify token response and ID token per OIDC.
11. Create a fresh session ID, rotate the session identifier, and store session state securely.
12. Redirect user to an allowlisted landing page.

If `state` mismatches, issuer is wrong, or callback is invalid, abort the flow. Never try exchanging the code at another provider and never skip PKCE to recover a login.

### 5.4. Runbook: Access Token Verification and API Authorization

Resource servers must execute in order:

1. Identify the allowed token profile and issuer.
2. If JWT, verify signature against JWKS from the trusted URI; if opaque, call introspection per configuration.
3. Check algorithm, issuer, audience/resource, expiration, and token type.
4. Extract scopes and claims per confirmed profile.
5. Resolve tenant from the designed selector or context.
6. Verify the subject's current membership in that tenant.
7. Verify role/permission, actor if present, resource ownership, and action.
8. Construct an immutable server-side tenant context.
9. Execute queries with tenant predicates and object-level authorization.
10. Emit a minimal audit event for allow/deny decisions.

If a token is valid yet audience is wrong, scope is missing, or membership is gone, reject. Never substitute an ID token for an access token and never treat a tenant header as proof of permission.

### 5.5. Runbook: Refresh Token

1. Check if the access token is nearing expiration per clock policy.
2. Use single-flight or per-session/token-family locking to prevent concurrent refreshes.
3. Send the refresh token to the token endpoint with client authentication and sender proof if required.
4. If rotation succeeds, persist the new access token and refresh token atomically.
5. Mark the old token as no longer usable.
6. On `invalid_grant`, check revoked/expired/reuse via safe telemetry and require re-authentication when needed.
7. On timeout after the request may have been processed, mark the outcome indeterminate; do not blindly retry the old refresh token.
8. Use a recovery/grace mechanism only if documented by the provider and tested.
9. Monitor refresh reuse, concurrency, timeouts, and re-authentication rates.

If using DPoP or mTLS, verify proof/key/certificate binding per profile. Never switch the binding to a new key merely because a client sends a new public key in a request.

### 5.6. Runbook: Logout and Revocation

Application logout, OIDC logout, and token revocation are distinct operations. The runbook must state the order suited to the product:

1. Prevent the application from issuing new protected requests from the logging-out session.
2. Call the revocation endpoint for supported tokens, if required by policy.
3. Execute RP-Initiated Logout if the OP session needs termination.
4. Handle Back-Channel Logout Tokens if supported by the OP; verify signature, issuer, audience, `events`, and `sid`/`sub`.
5. Terminate local session, clear cookies/token storage per policy.
6. Invalidate caches and enqueue durable cleanup tasks if needed.
7. Record logout state and audit the outcome.

If the revocation endpoint times out, do not report confirmed revocation. Retry according to RFC 7009 semantics and bounded policy. For offline-verified JWT access tokens, understand that resource servers may continue accepting the token until expiration unless introspection, a denylist, or another status mechanism exists.

## 6. Incident Response Runbook

Incident response runbooks must begin with scoping, avoiding actions that destroy evidence or amplify load.

### 6.1. Users Cannot Log In

Check in order:

- Timestamp, provider, client, environment, and flow.
- Transaction reference/correlation ID; never ask users to send codes, tokens, cookies, or state.
- Whether redirect URI matches registration and callbacks arrive.
- State lookup, response issuer, and PKCE outcome.
- Token endpoint status, latency, and OAuth errors.
- ID token signature, issuer, audience, nonce, expiry, and JWKS state.
- Session store, cookie domain, `Secure`, `HttpOnly`, `SameSite`, and clock skew.
- Recent configuration or client version changes near the failure onset.

Do not remediate by disabling `state`, PKCE, issuer, or audience checks. If caused by a recent configuration change, roll back the identified change and re-test.

### 6.2. Token Endpoint Timeouts

- Determine whether requests may have reached the server.
- Distinguish authorization code exchange, refresh, token exchange, and client credentials.
- Never blindly retry one-time-use operations or rotated refresh tokens.
- Use correlation IDs and attempt numbers to inspect outcomes in redacted telemetry.
- Apply provider-defined recovery; if state cannot be safely determined, initiate a fresh flow or require re-authentication.
- Track timeouts, `429`, `5xx`, `Retry-After`, and circuit breakers.
- Prevent retry storms using backoff, jitter, deadlines, and concurrency caps.

### 6.3. Spike in Refresh Token Reuse

- Identify client version, session family reference, and rotation timestamps.
- Check whether multiple concurrent refresh requests occurred.
- Verify token storage persists new token pairs atomically.
- Check whether timeouts and retries resent old tokens after server-side rotation.
- Determine whether the provider revoked the token family or grant.
- End affected sessions and require re-authentication per policy.
- Check for signs of token theft before concluding it is purely a race condition.
- Fix single-flight and recovery; never disable reuse detection to suppress errors.

### 6.4. Cross-Tenant Access Detected

- Temporarily block the affected access path if needed to stop ongoing leakage.
- Identify affected tenant selectors, principals, issuers, clients, and resources from safe logs.
- Audit membership/policy checks, query predicates, cache keys, object storage, search, and background jobs.
- Determine which data was read, modified, or exported and the impacted tenant scope.
- Revoke credentials or sessions if signs of compromise exist.
- Preserve evidence and execute the organization's data incident response procedure.
- Add regression tests for the data path and all services sharing tenant context.

### 6.5. Anomalous JWKS or Signing Keys

- Verify issuer and JWKS URI against trusted configuration.
- Check metadata/key rotation notifications and change timestamps.
- Perform bounded JWKS refresh upon encountering an unknown `kid`.
- Never fetch keys from arbitrary URLs in token headers.
- Never relax algorithm rules or bypass signature verification.
- If a key is compromised, execute emergency procedures: remove key trust, revoke or restrict affected tokens, and evaluate already-issued access tokens.

## 7. Connecting the Permission Matrix, Threat Model, and Runbook

The three artifacts must cross-reference one another. If the permission matrix states an action is allowed only with active membership, the threat model must include the risk of spoofed membership or stale caches, and the runbook must specify the membership source and how to troubleshoot failures.

Use a traceability matrix:

| Permission Rule | Threat ID | Control | Runbook Section | Test |
|---|---|---|---|---|
| User reads Orders only in tenants with membership | T-02 | Membership + object authorization | API authorization | Alter tenant selector, access another tenant's object |
| Workload calls only Reports API | T-06 | Workload identity + audience + scope | Provider/workload setup | Token with wrong audience or subject |
| Refresh token is single-use under rotation | T-03 | Rotation + single-flight + reuse detection | Refresh token | Two concurrent refreshes, timeout after commit |
| Tokens never appear in telemetry | T-04 | Redaction in app/proxy/APM | Logging and monitoring | Scan logs after login/refresh |
| Support accesses only approved tenants | T-05 | Approval + expiry + audit | Support access | Expired approval, tenant switch |
| Workload calls only Reports API | T-06 | Workload identity + audience + scope | Provider/workload setup | Token with wrong audience or subject |
| Client receives only approved scopes | T-07 | Least privilege + consent/policy review | Provider and client setup | Request out-of-policy scope |
| Authorization response must belong to selected issuer | T-01 | RFC 9207 or separate callback | Login and callback | Issuer mismatch/missing issuer |

Every critical threat must link to at least one control, one runbook action, and one test. If no test exists to prove a control works, record the gap explicitly rather than marking it complete.

## 8. Acceptance Test Suite

Create a test plan covering happy paths, negative paths, concurrency, and recovery. The tests below form a minimum baseline; expand per provider and client type.

### 8.1. Authorization and Authentication

- Authorization Code Flow completes with valid `state` and PKCE `S256`.
- Wrong, expired, or reused `state` is rejected.
- Wrong PKCE verifier is rejected.
- Mismatched redirect URI is rejected.
- Wrong or missing response issuer (when required) is rejected.
- ID token with invalid signature, issuer, audience, nonce, or expiry is rejected.
- ID token is not accepted as an access token at APIs.
- Invalid client authentication cannot exchange codes or refresh tokens.

### 8.2. Authorization and Tenant Isolation

- User reads only resources belonging to tenants with active membership.
- Changing tenant in URL/header does not expand permissions.
- Admin role in tenant A has no effect in tenant B.
- Missing scope or wrong audience is rejected.
- Workloads call only granted APIs and resources.
- Object IDs belonging to another tenant return no data.
- Cache keys, file URLs, search, exports, and jobs do not leak across tenants.
- Expired or unapproved support access is rejected.

### 8.3. Token Lifecycle

- Refresh token rotation persists new tokens atomically.
- Concurrent refreshes coalesce or lock properly.
- Reuse of an old token is detected and handled per policy.
- Timeouts after refresh commit do not trigger blind retries.
- Revocation requests can be safely retried per endpoint contract.
- Duplicate back-channel logout events are handled idempotently.
- Expired, revoked, or sender-binding-mismatched tokens are rejected per profile.
- JWKS rotation never causes the verifier to accept keys outside the trusted issuer.

### 8.4. Operations and Telemetry

- Logs/traces contain no codes, tokens, secrets, verifiers, cookies, or private keys.
- Correlation IDs link transactions without using state/tokens.
- Alerts detect login failures, token endpoint timeouts, refresh reuse, and tenant mismatches.
- Runbook clearly states owners, escalation criteria, and rollback steps.
- Circuit breakers/retry budgets cap load when providers fail.
- Audits record actor, subject, tenant, resource, action, and outcome per data policy.

## 9. Final Deliverable Structure

Once complete, the documentation package should have three sections that can be reviewed independently yet linked by IDs.

### A. Permission Matrix

- List of principals and client/workload types.
- Tenant scope for each role/permission.
- Specific resources and actions.
- Required scopes, audiences, and claims.
- Membership, step-up, and ownership conditions.
- Deny-by-default rules and cross-tenant exceptions.
- Verification data sources, owners, and tests.

### B. Threat Model

- Component, data flow, and trust boundary diagrams.
- Assets, threat actors, and abuse cases.
- STRIDE/risk register with likelihood, impact, and owners.
- Existing controls, missing controls, and residual risks.
- Links to tests proving each control.

### C. Runbook

- Provider profiles and client registrations.
- Login, callback, token validation, and sessions.
- API authorization and tenant context.
- Refresh, rotation, sender constraints, and recovery.
- Revocation, logout, and notifications.
- Handling login failures, timeouts, reuse, tenant breaches, and key incidents.
- Logging, dashboards, alerts, escalation, and rollbacks.

Do not fill unverified details with assumptions. Use statuses `verified`, `not_supported`, `not_applicable`, or `needs_confirmation` and assign an owner to clarify. Actual credentials must only be referenced via safe secret references.

## 10. Completion Criteria

The practice meets requirements when:

1. Every API has a permission matrix covering key actions, including both allow and deny.
2. Every role has an explicit tenant scope; cross-tenant privileges have separate policies.
3. Scopes, audiences, subjects, actors, and tenant claims are properly distinguished.
4. Data flow and trust boundary diagrams exist from client to OP, APIs, and data stores.
5. Threat model includes abuse cases for code interception, mix-up, token leakage, refresh reuse, cross-tenant access, key rotation, and support abuse.
6. Every priority risk has controls, an owner, residual risk, and tests.
7. Runbook documents provider setup, login, token validation, authorization, refresh, logout/revocation, and incident handling.
8. Indeterminate timeout states have explicit recovery procedures; no blind retries of codes or refresh tokens.
9. Telemetry stores no credentials and includes sufficient correlation for investigations.
10. Tests verify happy paths, negative paths, tenant isolation, and concurrency.
11. All unverified assumptions or provider capabilities are explicitly documented.
12. Reviewers can trace from any permission rule to its corresponding threat, control, runbook entry, and test.

## 11. How to Execute the Practice

Follow this sequence:

1. **Read business requirements:** list users, clients, workloads, tenants, APIs, resources, and actions.
2. **Draw data flows:** mark endpoints, tokens, sensitive data, and trust boundaries.
3. **Build the permission matrix:** fill in principal, tenant, resource, action, scope, role, conditions, and decision.
4. **Review deny cases:** test principals lacking membership, wrong-audience tokens, missing scopes, and objects belonging to another tenant.
5. **Build the threat model:** select threat actors, describe abuse cases, and score priorities.
6. **Attach controls:** identify technical controls, operational controls, and evidence to collect.
7. **Write the runbook:** record configurations, normal operations, errors, recovery, escalation, and rollback.
8. **Create the test plan:** turn each permission rule and priority threat into tests with expected outcomes.
9. **Verify traceability:** ensure every priority risk connects to controls, runbooks, and tests.
10. **Review and sign off:** record owner, review date, remaining gaps, and risk acceptance decisions.

### Self-Evaluation Questions

- If a user with an admin role in tenant A sends a request to tenant B, what evidence does the system rely on to allow or deny?
- If an access token has a valid signature but its audience is for another API, what must the resource server do?
- When a service calls an API on behalf of a user, does your documentation distinguish subject and actor?
- If a refresh token was rotated yet the response was lost, does the runbook prevent the client from blindly resending the old token?
- If the OP rotates signing keys, from which source does the system fetch JWKS and how does it handle an unknown `kid`?
- If Back-Channel Logout is delivered twice, can the RP handle it idempotently?
- If a support operator accesses a tenant, does the audit log record the operator, impersonated subject, justification, and duration?
- If logs are exported to a third party, which credentials and personal data have been stripped?
- Can every granted permission be traced back to a scope, role, policy, and verifying test?
- When a provider does not support a needed extension, how does the documentation record the gap and alternative mitigation?

A high-quality set of permission matrix, threat model, and runbook enables others to implement, test, and operate the integration without guessing trust boundaries or access rules.
