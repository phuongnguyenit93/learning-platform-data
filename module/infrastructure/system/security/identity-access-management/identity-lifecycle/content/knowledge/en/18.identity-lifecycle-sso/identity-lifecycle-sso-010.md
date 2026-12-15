# SSO Testing in the IAM Identity Lifecycle

An organization deploys **Single Sign-On (SSO)** so employees only authenticate through an Identity Provider (IdP) and then access multiple applications. The project team tests logging in with a sample account: the user is redirected to the IdP, enters credentials, returns to the app, and sees the homepage. The outcome is recorded as "SSO works".

However, a single successful login tests only a **small slice** of the integration. What happens if an assertion issued for another application is accepted? If an employee switches departments yet retains old roles? If a departed account is locked in the IdP while its app session remains active? If the system auto-creates duplicate accounts when email changes? If token signing keys rotate and everyone fails to log in simultaneously?

**SSO testing** is the process of verifying that a federated login flow enforces **the right protocol, the right trust boundaries, the right identity, the right access conditions, and the right lifecycle**. Testing encompasses **happy paths, denial conditions, message security, sessions, account linking, provisioning, authorization, incident handling, and operational evidence**.

This lesson belongs to the **SSO** chapter of the **Identity Lifecycle** module in Identity and Access Management (IAM). Its focus is practical SSO testing for **SAML 2.0**, **OpenID Connect (OIDC)**, **IdP/Service Provider (SP)/Relying Party (RP)** integrations, and the impact of **Joiner–Mover–Leaver (JML)**. Content links **SCIM, RBAC/ABAC, privileged accounts, service accounts, auditing, and reconciliation** to reduce **residual access**.

> **Core principle:** SSO is deemed ready for production when **valid access is permitted, invalid access is denied**, lifecycle transitions are handled properly, and every conclusion has appropriate evidence. Never merely test whether a user "can enter the application".

## 1. What Questions Must SSO Testing Answer?

A comprehensive test plan should answer:

1. **Authentication:** Does the IdP authenticate the right person, and does the SP/RP accept only results from trusted sources?
2. **Protocol security:** Are signatures, issuers, audiences, validity windows, request correlation, and anti-replay verified?
3. **Account linking:** Is the IdP subject mapped to the **exact account and tenant** in the application?
4. **Authorization:** Does the logged-in account hold the **right roles, groups, data scopes, and actions** per RBAC/ABAC?
5. **Session lifecycle:** Are sessions created, refreshed, expired, logged out, and invalidated as policy dictates?
6. **Identity lifecycle:** Do Joiners gain access on time; do Movers lose old permissions; do Leavers retain no out-of-policy access paths?
7. **Provisioning:** Do SCIM/connectors accurately create, update, and deprovision accounts in target systems?
8. **Failure handling:** When the IdP is unavailable, certificates expire, or configs are wrong, does the system fail safely and recover?
9. **Auditing:** Are logs sufficient to analyze decisions, timestamps, and outcomes without leaking tokens/secrets?
10. **Operations:** Are stability, latency, key rotation, alerting, and incident response verified?

### 1.1. Scopes to separate

| Scope | What is tested | What **must not be assumed** |
|---|---|---|
| **SSO authentication** | Federation flow, assertion/ID Token verification, session establishment. | Does not prove the user is permitted to perform every action in the app. |
| **Provisioning** | Accounts/groups/attributes synced via SCIM or connectors. | Does not automatically prove tokens or sessions were revoked. |
| **Authorization** | RBAC/ABAC at app/API allowing or denying operations. | Does not automatically prove identity was properly proofed beforehand. |
| **Account lifecycle** | Permissions changing per Joiner–Mover–Leaver. | Does not finish upon changing a single field in the IdP. |
| **Session management** | Cookies/sessions/tokens and logout/revocation. | IdP logout does not always make every SP session vanish. |
| **Audit/reconciliation** | Desired vs. actual evidence, handling drift. | HTTP success does not necessarily equal changed effective permissions. |

## 2. Understand the Architecture Before Designing Tests

### 2.1. SAML SP and OIDC RP

Two prevalent SSO integration styles:

| Component | SAML 2.0 | OpenID Connect |
|---|---|---|
| System issuing auth outcomes | **Identity Provider (IdP)** | **OpenID Provider (OP)** |
| App consuming outcomes | **Service Provider (SP)** | **Relying Party (RP)** |
| Federated auth payload | SAML Response/Assertion (XML). | ID Token and OIDC flow outcomes; ID Token is typically JWT. |
| Result-receiving point | Assertion Consumer Service (ACS). | Redirect URI/callback and token endpoint in Authorization Code Flow. |
| App bindings | SP Entity ID, audience, recipient/destination. | Client ID, issuer, audience, and redirect URI. |
| Anti-mixup/anti-replay | `InResponseTo`, request ID, time conditions, replay detection. | `state`, PKCE, `nonce` when applicable, single-use code, and token conditions. |
| Account provisioning | Separate mechanism like SCIM/JIT. | Separate mechanism like SCIM/JIT. |

**Do not confuse OAuth 2.0 access tokens with OIDC ID Tokens.** ID Tokens serve RPs to verify login info, while APIs/Resource Servers must verify access tokens against the API's own audience/scope and policies.

### 2.2. Flows that must appear on the test map

```mermaid
flowchart LR
    HR["HRIS / contracts / service catalog<br/>Lifecycle source"] --> IAM["IAM / IGA<br/>Identity + policy"]
    IAM --> IDP["IdP / OpenID Provider"]
    IAM -->|"SCIM / connector"| APP["SP / RP / SaaS"]
    B["User browser"] --> APP
    APP -->|"SAML/OIDC sign-in"| IDP
    IDP -->|"Assertion / ID Token per flow"| APP
    APP -->|"Role, ABAC, account state"| RES["Resources / APIs"]
    APP --> AUD["Audit / Reconciliation"]
    IAM --> AUD
```

The diagram depicts **two independent yet coordinated paths**: the federated authentication flow and the account/entitlement management flow. A JML bug can sit in a connector even while SAML/OIDC authentication passes; a signature-check flaw can sit in an SP even while HRIS and SCIM work cleanly.

### 2.3. Building a responsibility matrix

| Test question | Primary component | Evidence |
|---|---|---|
| Must users MFA before entering sensitive apps? | IdP/OP and SP/RP policy. | `AuthnContext`/`acr`/`amr` per protocol and enforced policy. |
| Does token target the right app? | SP/RP. | Audience/recipient and issuer validation outcomes. |
| Did department transferee lose old groups? | IAM/IGA, connector, and target. | Group/role/effective permission readback. |
| Can Leaver account log in? | IdP and SP/RP. | New access attempt; target account/session state. |
| Do old APIs still accept tokens? | Resource Server/API. | Authorization testing in authorized environment. |
| Does admin role stay eligible via PAM? | PAM/PIM and target. | Assignments and effective permissions post-Leaver/Mover. |

## 3. Preparing a Safe Test Environment

### 3.1. Environment and data isolation

Positive tests for auth failures may generate many logins or require locking accounts. Therefore:

- Use **sandbox/staging IdPs and SPs/RPs** separated from production whenever possible.
- Use **synthetic domains and test accounts**, avoiding real personal data unless necessary.
- Prepare test tenants, roles, groups, and apps close enough to production config to be meaningful.
- Authorize the test team to operate on test accounts/certificates/keys.
- Never include real passwords, private keys, usable SAML Responses, ID Tokens, or access tokens in reports.
- If testing in production is unavoidable, use approved accounts and scope, with rollback plans and monitoring; never proactively probe unauthorized intrusion behaviors.

All endpoints below are **fictitious names**:

```text
IdP SAML: https://login.example.invalid/idp
SP SAML:  https://projects.example.invalid/saml/acs

OIDC issuer:     https://identity.example.invalid
OIDC callback:   https://reports.example.invalid/auth/callback
SCIM endpoint:   https://reports.example.invalid/scim/v2
```

### 3.2. Which states should test accounts cover?

| Fixture | State | Used to test |
|---|---|---|
| `joiner-pending` | Created in source yet start date not reached. | No permissions/login before policy permits. |
| `employee-active` | Normal active employee. | Happy path, baseline roles, and MFA. |
| `finance-reader` | Read permissions scoped to Finance. | RBAC/ABAC and scoping. |
| `support-mover` | Moves from Support to Finance on scheduled date. | Revoking old permissions, updating claims and sessions. |
| `employee-leaver` | Terminated relationship state. | Blocking login, revoking permissions and sessions. |
| `contractor-expired` | Contractor whose contract ended. | Sponsor, expiration, and deprovisioning. |
| `admin-privileged` | Elevated rights per workflow. | Step-up, PAM/JIT, and SoD. |
| `partner-tenant-b` | User from external partner IdP. | B2B federation and tenant isolation. |
| `duplicate-email-test` | Shares email with another identity in test scope. | Preventing wrongful account linking. |
| `service-bot-test` | Workload with separate owner and credentials. | Separating machine identity from human SSO. |

Each fixture needs an **authoritative source, subject ID, lifecycle state, expected account, expected entitlements, and responsible owner**. Never create test accounts and forget to clean up accounts and secrets afterward.

### 3.3. Time and clock control

Many SAML/OIDC checks depend on `NotBefore`, `NotOnOrAfter`, `exp`, `iat`, `nbf`, or session lifetimes.

- Synchronize clocks across IdP/OP, SP/RP, and test harnesses.
- Define maximum policy-allowed **clock skew**.
- Use mocked clocks in unit tests at the validation layer if libraries support it.
- Never alter production system clocks to test expired tokens.
- Distinguish **JML event effective time**, IdP update time, and application observation time.

If clocks drift, systems can reject valid assertions or accept expired assertions past allowed bounds.

## 4. Standard Testing Workflow and PASS/FAIL Criteria

Each test case should include:

1. **ID and objective:** which security condition or capability is tested?
2. **Preconditions:** user, roles, tenant, session, IdP/SP configs, and lifecycle source.
3. **Input/action:** authorized browser/API actions or protocol fixtures.
4. **Expected authentication:** does SP/RP create a session, deny, or demand supplemental steps?
5. **Expected authorization:** which permissions are allowed vs. denied?
6. **Observed state:** readback state at IdP, SP, and related targets.
7. **Evidence:** correlation logs, redacted request IDs, secret-free screenshots, audit references.
8. **Cleanup:** delete test accounts/groups/sessions, revoke secrets, restore configs.
9. **Result:** `PASS`, `FAIL`, `BLOCKED`, or `NOT_RUN` per clear criteria.

**PASS is not just HTTP 200.** For instance, "SAML assertion with wrong audience must be rejected" passes when the SP **rejects** safely, creates no session, and logs an appropriate reason.

### 4.1. Distinguishing technical outcomes

| Result | Meaning |
|---|---|
| `PASS` | Fully meets expected conditions with valid evidence. |
| `FAIL` | System erroneously allows/denies or state violates policy. |
| `BLOCKED` | Cannot execute due to unready environment, connectivity, or dependencies. |
| `NOT_RUN` | Test not executed in this cycle. |
| `INCONCLUSIVE` | Executed yet evidence is insufficient to conclude. |

Never turn `BLOCKED`/`INCONCLUSIVE` into `PASS` due to time pressure. Reports must reflect **untested scope** and impact.

## 5. Testing SAML: Valid Login Flows

### 5.1. SP-initiated SSO

In **SP-initiated SSO**, the app generates an `AuthnRequest` and directs the browser to the IdP. Test script:

1. Visit a protected SP URL without a session.
2. Confirm SP generates `AuthnRequest` with configured **Entity ID, request ID, ACS/binding**.
3. Browser arrives at the exact trusted IdP/SSO endpoint.
4. IdP authenticates test account, applying MFA per policy.
5. SAML Response reaches the right ACS.
6. SP checks signature and assertion conditions.
7. SP maps subject to exact account and tenant.
8. SP creates a new session and navigates to a valid path.
9. Roles/entitlements are tested against one permitted resource and one denied resource.
10. Audit records the outcome without logging raw SAML Responses.

### 5.2. Path test diagram

```mermaid
sequenceDiagram
    participant U as Test Browser
    participant SP as SAML SP
    participant IDP as IdP
    participant API as App Resources
    participant AUD as Audit

    U->>SP: Open /projects without session
    SP-->>U: Redirect with SAML AuthnRequest
    U->>IDP: Send AuthnRequest
    IDP->>IDP: Test user auth/MFA
    IDP-->>U: SAML Response
    U->>SP: POST Response to ACS
    SP->>SP: Verify issuer, signature, conditions, correlation
    SP->>SP: Resolve subject + check account
    SP-->>U: Valid session cookie
    U->>API: GET in-scope resource
    API-->>U: ALLOW
    U->>API: Access out-of-scope resource
    API-->>U: DENY
    SP->>AUD: Result with correlation ID, no tokens
```

### 5.3. Positive login variations to separate

- User has **no IdP session yet** and must log in.
- User **already has an IdP session**, achieves SSO without re-entering password while obeying step-up policy.
- User visits an allowed **deep link** and returns to the right resource post-auth.
- User opens **multiple tabs**; request correlation does not cross.
- User holds **multiple accounts/tenants**; SP resolves the exact context.
- User changes MFA methods or IdP triggers step-up; SP handles auth context properly.
- User returns after SP session expires; re-authentication follows policy.

## 6. Security Testing of SAML Responses and Assertions

This group requires **denial conditions**. Use **fixtures and controlled environments** to mutate messages; never take real production assertions into external tools.

| Test ID | Input variation in sandbox | Expected outcome |
|---|---|---|
| `SAM-01` | Valid response and assertion. | Logs into exact subject, exact tenant. |
| `SAM-02` | Tampered or unverifiable signature. | Denied, no session created. |
| `SAM-03` | Valid signature yet key **does not belong to trusted IdP**. | Denied due to trust mismatch. |
| `SAM-04` | `Issuer` differs from permitted IdP. | Denied; never accept arbitrary issuer from untrusted input. |
| `SAM-05` | `AudienceRestriction` targets another SP. | Denied. |
| `SAM-06` | Invalid `Recipient` or `Destination`. | Denied per profile and binding config. |
| `SAM-07` | Assertion outside `NotBefore`/`NotOnOrAfter`. | Denied beyond allowed clock skew. |
| `SAM-08` | `InResponseTo` mismatches active request in SP-initiated flow. | Denied; never cross-bind sessions. |
| `SAM-09` | Assertion ID already consumed. | Replay blocked. |
| `SAM-10` | Inappropriate SubjectConfirmation. | Denied. |
| `SAM-11` | Malformed XML or unsupported constructs. | Safely denied without parser error leaking data. |
| `SAM-12` | Element consumed by app differs from signed element. | Library/policy must reject, preventing signature wrapping. |
| `SAM-13` | Valid SAML Response from tenant B's IdP sent to tenant A. | No tenant A session created. |
| `SAM-14` | Group/role claim not from trusted policy source. | Never auto-grant privileges from that claim alone. |

**Important:** in SAML, signature placement, Recipient/Destination rules, and valid bindings depend on profiles and bilateral configs. Tests must reflect the **agreed trust contract**, never forcing an invalid check onto valid variants. Yet never "skip signature verification" to make positive tests pass.

### 6.1. Distinguishing SP-initiated and IdP-initiated

In **IdP-initiated SSO**, the IdP can send an unsolicited SAML Response before the SP created an `AuthnRequest`. If the app supports it:

- Confirm accepting unsolicited responses is an **approved configuration**.
- Still check signature, issuer, audience, recipient, time, replay, and tenant mapping.
- Control login CSRF/session confusion, `RelayState`, and redirects.
- Do not expect `InResponseTo` to reference a nonexistent request.
- Reject unsolicited responses if the product or policy accepts only SP-initiated.

A **PASS test** under a "no IdP-initiated support" config is **safely rejecting** an unsolicited Response, not logging in.

### 6.2. Testing metadata and certificate rotation

Test at minimum:

1. SP loads IdP metadata from an **approved source** and reads exact Entity ID/signing keys.
2. Active certificate verifies valid messages.
3. During an **approved rollover window**, old and new keys are handled per config.
4. Once rollover ends, the old key is rejected when policy requires.
5. Broken metadata, wrong issuer, or unauthenticated metadata **never** overwrites trust config.
6. Certificate changes do not inadvertently make the SP trust another tenant's key.
7. Alerts fire before expiry or upon verification error spikes.

Never "trust all certificates" to resolve expired or mismatched signing certificate errors.

## 7. Testing OIDC Authorization Code Flow

In **OIDC**, the application acts as a **Relying Party (RP)**, commonly using Authorization Code Flow and **PKCE** per appropriate config. Each piece must be functionally tested.

### 7.1. OIDC happy path

1. RP creates an authorization request to the **properly configured issuer/authorization endpoint**.
2. Request contains `response_type=code`, `scope` including `openid`, registered `client_id` and `redirect_uri`.
3. RP creates `state` bound to the login-starting session; uses PKCE `code_challenge`/`code_verifier`; uses `nonce` per protocol/policy needs.
4. OP authenticates user and returns authorization code to the right callback.
5. RP validates `state` and processes callback without binding to the wrong browser session.
6. RP exchanges code at token endpoint with valid client info and PKCE.
7. RP verifies **ID Token** for issuer, audience, signature, timestamps, `nonce` when present, and related conditions.
8. RP uses **`(iss, sub)`** with controlled tenant/account mapping.
9. RP checks account status and entitlements before creating a session or granting access.
10. Resource Server checks the API's **access token** when the user calls APIs.

### 7.2. OIDC failure matrix to test

| Test ID | Variation | Expected outcome |
|---|---|---|
| `OID-01` | Valid Authorization Code Flow, valid PKCE. | Logs into exact account. |
| `OID-02` | Callback `state` differs from generated value. | Rejected; no session created. |
| `OID-03` | Code exchanged with wrong `code_verifier`. | Token endpoint rejects; no login. |
| `OID-04` | Authorization code used a second time. | Replay rejected per protocol. |
| `OID-05` | Unregistered `redirect_uri`. | OP/RP rejects per config. |
| `OID-06` | ID Token has mismatched `iss`. | RP rejects. |
| `OID-07` | ID Token has `aud` not meant for client. | RP rejects. |
| `OID-08` | Bad signature, disallowed `alg`, or key not from issuer. | RP rejects. |
| `OID-09` | Expired token or `nbf` not yet active when applicable. | RP rejects outside clock-skew policy. |
| `OID-10` | Mismatched `nonce` in nonce-enabled flow. | RP rejects. |
| `OID-11` | Same `sub` yet different `iss`. | Never merge into the same account merely for matching `sub`. |
| `OID-12` | Using ID Token to call API like an access token. | API rejects wrong token type/audience. |
| `OID-13` | Access token for API A sent to API B. | API B rejects per audience/policy. |
| `OID-14` | JWKS rotated on schedule. | Valid tokens continue verifying with right key; never trust arbitrary keys. |
| `OID-15` | User disabled in app while OP still authenticates. | RP/resource denies access per policy. |
| `OID-16` | App requires step-up yet context insufficient. | Denies sensitive action or triggers supplemental auth. |

Depending on client type, client authentication method, OIDC profile, and token issuance, adjust the test suite. Not every RP uses refresh tokens or API access tokens; **test only implemented features** and mark non-applicable ones clearly.

### 7.3. Testing the difference between ID Tokens and Access Tokens

A common design flaw: RP uses the ID Token as an access token while the API checks only "JWT has valid signature" and skips audience.

Tests should verify:

- ID Token is used by the RP solely for its intended role.
- API accepts access tokens only with **exact issuer, audience, scope, and conditions**.
- Expired or policy-rejected tokens open no API calls.
- Tokens issued for another client/resource are rejected even from the same OP.
- Sensitive actions still verify role/ABAC at the resource, even with valid tokens.

### 7.4. Testing OIDC Discovery and JWKS

- `issuer` in metadata must match expected config.
- RP fetches endpoints/JWKS from a trusted source, never via URLs injected arbitrarily in unverified tokens.
- During key rotation, `kid`/caching behaves per real lifecycle.
- Disallow unsigned tokens or algorithms outside policy lists.
- System handles OP/JWKS timeouts safely; never skips signature verification.
- Monitor key-rollover errors and affected accounts.

## 8. Testing Account Linking and JIT Provisioning

A valid assertion/ID Token **does not automatically answer** "which account is this in the application".

### 8.1. Mapping data to test

| Attribute | SAML | OIDC | Risk |
|---|---|---|---|
| Issuer source | IdP/issuer Entity ID per trust. | `iss`. | Issuer confusion. |
| Subject | Agreed NameID/subject identifier. | `sub`. | Unstable IDs or misbinding. |
| Tenant | Per endpoint/configuration or approved mapping. | Per RP/issuer/account mapping config. | Cross-tenant access. |
| Email | Attribute may be issued. | Claim may exist if scope/profile supports. | Duplicate/changed emails without ownership proof. |
| Local account | Account ID at SP. | Account ID at RP. | Duplicate creation or account takeover. |

**Never use email as the sole linking key** without trustworthy verification and process. Someone changing email post-Mover or rehire may keep the same identity, yet must not auto-restore old permissions.

### 8.2. Account mapping test cases

| Scenario | Expectation |
|---|---|
| New subject with trusted mapping, pre-provisioned account. | Logs into exact existing account. |
| Valid subject lacking account, JIT allowed by policy. | Creates right tenant, minimal permissions, logs audit. |
| Valid subject yet JIT forbidden. | Denies or routes to enrollment; never auto-creates account. |
| User changes email, subject ID unchanged. | Does not create a new account just for email change. |
| Two different issuers emit identical email. | Never auto-merges the two accounts. |
| Subject from tenant B accesses tenant A. | Denied/not mis-mapped. |
| Target account disabled while assertion valid. | Denies login per account state. |
| Subject has multiple accounts with ambiguous mapping. | Does not auto-pick; requires controlled handling. |
| Account soft-deleted then rehired. | Dedicated re-enrollment/rehire flow; never auto-restores all historical rights. |

### 8.3. JIT does not mean permissions are approved

**Just-in-Time provisioning** creates an account on first login if eligible. **Just-in-Time privileged access** is temporary elevated access under PAM; the two concepts differ.

Tests must verify newly created accounts receive no default admin roles, never cross tenant boundaries, and cannot be created via self-asserted role claims. Sensitive permissions still need **policy, approval, and SoD** checks.

## 9. Testing MFA, Authentication Context, and Step-Up

SSO can use MFA at the IdP, yet **the SP/RP must know whether the received authentication level suffices for the action**.

### 9.1. Cases to test

1. Baseline login with standard account using MFA per IdP policy.
2. Login on untrusted device or high-risk context.
3. Accessing sensitive data requiring step-up.
4. Using an older IdP session when app policy demands fresher authentication.
5. Actions modifying roles or creating API keys requiring reauthentication.
6. Logging in after password reset or authenticator re-enrollment.
7. Privileged accounts with PAM/PIM/JIT conditions and explicit expirations.

### 9.2. Claim interpretation must be consistent

SAML provides **AuthnContext** and OIDC provides fields like `acr`, `amr`, `auth_time` when supported and issued by the OP.

An `amr` claim is evidence the RP must interpret per OP policy and commitments; it must not be treated as "strong MFA" merely for containing an arbitrary string. Tests must rest on the **mapping agreed with the IdP**, never inferring assurance levels from claim text alone.

For critical actions, tests must prove **without step-up → denied or supplemental auth requested**, while **step-up met and authorized → permitted**. Step-up **does not replace authorization**.

## 10. Testing Sessions, Cookies, and Logout

### 10.1. Distinguishing three session layers

- **IdP/OP session:** user authenticated at the identity provider.
- **SP/RP session:** app creates after accepting SSO outcome.
- **API/token session:** resource or client uses access tokens with separate expiry/revocation.

Closing one layer **does not automatically** close all remaining layers.

### 10.2. Session test matrix

| ID | Action | Expected outcome |
|---|---|---|
| `SES-01` | Successful login. | SP/RP creates new session bound to exact account and tenant. |
| `SES-02` | Use session ID set before login. | Session fixation prevented; session safely managed/rotated. |
| `SES-03` | Inactive past idle timeout. | Session expires per policy. |
| `SES-04` | Exceeds absolute session lifetime. | Must reauthenticate per policy. |
| `SES-05` | App logout. | Local session invalidated; unusable afterward. |
| `SES-06` | IdP logout. | SP behavior matches integration commitment; never assume SLO always succeeds. |
| `SES-07` | Account disabled while session alive. | Access blocked within policy target window. |
| `SES-08` | Role/department changed mid-session. | Actions re-evaluated at required freshness. |
| `SES-09` | Non-expired token post-Leaver. | Test blocking/revocation or document remaining TTL and risk bounds. |
| `SES-10` | Cookie missing/differing protective flags in proper environment. | Verify `Secure`, `HttpOnly`, `SameSite`, and CSRF policies. |
| `SES-11` | Multiple devices logged in. | Logout/revocation follows single- or multi-device policy. |
| `SES-12` | User switches tenant/context. | Never use tenant A session to access tenant B. |

### 10.3. Single Logout and back-channel logout

Some SAML setups support **Single Logout (SLO)**; some OIDC systems support various logout/notification mechanisms depending on profile and product. Test:

- Does the application actually support that logout form?
- Does the IdP send logout notices and does the SP/RP handle them accurately?
- If the browser closes mid-logout, which sessions remain unblocked?
- Do API tokens and local logins require separate handling?
- Does the system explicitly report which session layers are **unsupported** or **unverifiable**?

**Never record PASS for "global logout" solely because the IdP page displayed a logged-out screen.** Results must be verified at each in-scope application.

### 10.4. Session cookies and CSRF

When apps rely on cookies, tests must verify:

- Cookies sent only over HTTPS when required.
- Browser scripts cannot read sensitive session cookies when using `HttpOnly`.
- `SameSite` fits SSO and business flows; never pick settings that break callbacks and then strip other protections.
- Session IDs never appear in URLs, logs, messages, or referrers.
- State-changing operations resist CSRF per app model.
- Login callbacks verify state/correlation accurately.

## 11. Testing JML: Joiner, Mover, and Leaver

SSO must be tested against **real identity changes**, not just static single-day users.

### 11.1. Joiner — new hire

Tests should cover:

1. Employee confirmed by HRIS yet **effective date not reached**.
2. Once effective, IdP holds account and appropriate login method.
3. SP pre-provisioned via SCIM or created via JIT per policy.
4. Duplicate accounts are not created when the same provisioning event replays.
5. User logs into exact identity/tenant and gets **just-enough baseline permissions**.
6. Sensitive roles are never auto-granted solely from department or email.
7. When SCIM lags, app behaves per policy: waits, denies, or controlled enrollment.
8. Audit contains Joiner timestamp, account mapping, and grant outcomes.

**Security expectation:** before Joiner conditions are met, even a valid SAML/OIDC login from another source must not unlock app access if the account is ineligible.

### 11.2. Mover — department/role change

Scenario of an employee moving from Support to Finance:

| Check | Before Mover | After effective Mover |
|---|---|---|
| `department` attribute | `SUPPORT` | `FINANCE` per authoritative source. |
| Support groups/roles | Held per old duties. | Revoked if no longer justified. |
| Finance groups/roles | Absent. | Granted only per policy/approval. |
| Direct grants in SaaS | May exist. | Evaluated separately, never overlooked. |
| Open SP session | May hold old permissions/claims. | Enforced per session invalidation/reauthorization policy. |
| SoD | No initial conflict. | Denies conflicting old+new combinations unless governed. |
| Audit | Mover event logged. | Includes readback outcomes and exceptions. |

Test **removed permissions** with an action that **must be DENIED**, not merely reading group lists. An unexpired session might still hold stale claims or role caches; know how far the system handles it.

### 11.3. Leaver — halting access on time

This is a high-priority test group:

- Before approved Leaver time, account works per policy.
- Once Leaver takes effect, **new logins** via IdP are blocked.
- SCIM/connectors update SP account, roles, and groups per policy.
- Open SP sessions are revoked or prevented from acting outside accepted risk bounds.
- API access tokens, refresh tokens, local passwords, and admin rights are handled per each system's capability.
- Triggering password-reset links **does not reactivate the Leaver account**.
- Stale Mover events arriving post-Leaver **do not restore permissions**.
- Accounts may stay disabled per retention; data deletion is not immediately required to prove access blocking.
- Readback confirms true state at SP and target systems; unobservable areas must be explicitly recorded.

A Leaver scenario **fails** if the IdP is disabled yet the SP still allows sensitive actions via stale sessions/credentials beyond policy.

### 11.4. Contractor expiration and rehire

- Expired contractor: accounts/roles expire and sponsors/owners are handled.
- Valid contract extension: policy dictates how permissions stay/return; never silently stay valid past expiry.
- Rehired user: verify identity mapping; never auto-restore all prior-tenure permissions.
- Old deprovision job running post-rehire: must check latest source state so it does not wrongly delete.
- Manager/owner change: new approval requests must not route to someone no longer authorized.

### 11.5. Leaver verification diagram

```mermaid
sequenceDiagram
    participant HR as HRIS
    participant IAM as IAM / IGA
    participant IDP as IdP
    participant APP as SP / RP
    participant API as API / Resource
    participant REC as Reconciliation

    HR->>IAM: Leaver(subjectId, effectiveAt)
    IAM->>IDP: Block account / new token issuance
    IAM->>APP: Deprovision via SCIM / API
    IAM->>API: Revoke related permissions and credentials
    APP-->>IAM: Enforcement response
    IAM->>APP: Readback account/roles/sessions
    APP-->>IAM: Observed state
    IAM->>API: Test whether effective permissions remain
    API-->>IAM: DENY per policy
    IAM->>REC: Record evidence and exceptions
```

Ordering and parallelism vary by architecture. **Blocking high-risk access** may take priority over data/account cleanup, yet outcomes still require verification.

## 12. Testing SCIM and Provisioning Alongside SSO

**SCIM (System for Cross-domain Identity Management)** syncs Users and Groups in supporting products. It **is not a login protocol**, nor does it guarantee automatic session/token revocation.

### 12.1. Required tests

| ID | Provisioning behavior | Expectation |
|---|---|---|
| `SCI-01` | Create User with exact account mapping. | No duplicate accounts, exact tenant. |
| `SCI-02` | User created before first SSO login. | SP links to exact pre-provisioned account. |
| `SCI-03` | Update department/manager from authoritative source. | Target receives supported fields with exact values. |
| `SCI-04` | Add Group per valid role. | Matching effective role/entitlement, no over-privilege. |
| `SCI-05` | Remove Group post-Mover. | Old permissions removed, including checking indirect grant paths. |
| `SCI-06` | Update `active=false` for Leaver. | User and login status per target contract; test sessions separately. |
| `SCI-07` | DELETE User in valid environment. | Verify deletion vs. retention state per product; do not confuse with disable. |
| `SCI-08` | Update event delivered twice. | Idempotent; no duplicate accounts or erroneous memberships. |
| `SCI-09` | Stale event arrives post-Leaver. | Never reactivates permissions. |
| `SCI-10` | Target API errors or times out. | Bounded retries, finding/owner, never false completion. |
| `SCI-11` | Connector lacks permission to read roles. | Report `UNKNOWN`/coverage gap; never conclude roles were removed. |
| `SCI-12` | User deleted directly at target while source active. | Detect drift and reconcile per desired state without violating policy. |

### 12.2. Inspect actual state

Suppose IAM sends `active=false` and receives HTTP success. Tests must ask:

1. What is the User's status at the target upon readback?
2. Does the User retain direct roles or non-SCIM groups?
3. Does the app retain local logins or separate API keys?
4. Can open sessions and issued tokens stay valid?
5. If deletion/locking is asynchronous, when does the target actually deny access?

Lacking a session-inspection API does not mean sessions expired; reports must log **verification limitations** and risk mitigations.

## 13. Testing RBAC/ABAC Authorization Post-SSO

Right **authentication** with wrong **authorization** is an independent security failure.

### 13.1. RBAC

Role example:

```text
project-viewer:
  - projects.read

project-editor:
  - projects.read
  - projects.update

project-admin:
  - projects.manage-members
  - projects.configure
```

Tests must verify:

- Viewer reads valid projects yet **cannot modify**.
- Editor modifies within permitted scope yet **cannot manage permissions**.
- Admin holds rights only within granted resources/tenants.
- Group/role claims from IdP map per trusted source.
- Direct app roles are governed separately and not forgotten post-Mover.
- Expired roles or ended JIT privileges are blocked.

### 13.2. ABAC

Conceptual policy example:

```text
allow reports.read when:
  subject.lifecycleStatus == ACTIVE
  AND subject.department == resource.ownerDepartment
  AND subject.allowedRegion contains resource.region
  AND session.assurance meets requirement
```

Test scenarios should vary **one condition at a time**:

1. Same role, different department: DENY.
2. Same department, Leaver account: DENY.
3. Right department, resource in disallowed region: DENY.
4. Right attributes, session fails assurance: DENY or STEP_UP.
5. Missing critical attribute: handle per policy, usually never auto-granting sensitive access.
6. All conditions met and valid permission: ALLOW.

### 13.3. SoD and special privileges

Holding both **payment creation** and **payment approval** rights on the same transaction can violate Separation of Duties (SoD).

Tests should confirm:

- Permissions from old + new departments do not silently form conflicting combinations.
- Approvals/exceptions have scope, expiration, and independent approvers where policy permits.
- PAM/PIM **eligible** and **active** roles are tested separately.
- Direct app admin roles are not treated as baseline rights.
- Step-up MFA does not substitute for business approvals.

## 14. Testing Multi-Tenancy and Partner Federation

A SaaS app may trust IdPs from multiple organizations. Tests must ensure **one tenant's issuer cannot log into another tenant's accounts/resources**.

### 14.1. Key cases

- Tenants A and B both use `shared@example.invalid`, yet are **two distinct identities**.
- IdP A issues a valid assertion/token requesting access to tenant B: DENY.
- SP/RP uses exact **issuer + subject ID + tenant** for mapping.
- One tenant rotates signing certificate/issuer without impacting other tenants out of scope.
- Cross-org account linking demands clear workflow, never relying on email alone.
- Expired partner contractor still has permissions revoked at the SP.
- User transferring organizations does not inherit old account permissions.
- Error responses do not disclose other tenants' account lists or configs.

### 14.2. Testing trust configuration

An OIDC discovery or SAML metadata URL entered on an admin page **must not automatically create trust**. Check:

- Only authorized administrators can configure new IdPs.
- Issuer, keys, redirect/ACS, and tenant configs must be verified.
- SP/RP rejects arbitrary signing keys from unverified tokens/assertions.
- Key rotation schedules and owner notifications exist.
- Configuration rollbacks preserve **signature checks and tenant boundaries**.

## 15. Negative, Abuse, and Incident Testing

Beyond happy paths, an SSO system must fail safely on invalid inputs or environments.

### 15.1. General negative test table

| Category | Scenario | Expectation |
|---|---|---|
| **Identity** | Account absent at SP and JIT forbidden. | Do not auto-create account. |
| **Lifecycle** | Terminated account. | Do not open sessions/access violating policy. |
| **Mapping** | Ambiguous subject mapping. | Deny or route to controlled enrollment. |
| **Protocol** | Wrong issuer/audience. | Deny. |
| **Signature** | Invalid signature. | Deny; never fall back to skipping verification. |
| **Time** | Expired assertion/token. | Deny beyond allowed clock skew. |
| **Replay** | Previously spent assertion/code. | Deny. |
| **Redirect** | Return URL/`RelayState` outside allowlist. | No open redirect. |
| **Cross-tenant** | Tenant A token sent to B. | Deny. |
| **Authorization** | User logged in yet lacks resource permission. | 403/deny per app. |
| **Session** | Revoked session. | Do not continue access. |
| **SCIM** | Connector error or lag. | Alert/exception raised; never fake success. |
| **Recovery** | Password reset for Leaver. | Never resurrect account. |
| **External IdP** | OP/IdP unavailable. | No auth bypass; appropriate error handling. |

### 15.2. Where should systems fail closed?

When **sensitive authentication or permission conditions** cannot be verified, apps must not grant access merely because the IdP is failing. For example:

- Cannot verify signature validity → **create no new session**.
- Cannot determine subject's tenant → **never link accounts arbitrarily**.
- Cannot read attributes governing admin rights → **never auto-grant admin**.
- Authentication valid yet insufficient data permission → **DENY** that action.

However, failing closed does not mean destroying all valid active sessions whenever the IdP briefly drops connectivity. **Session lifetime policies, status-checking capability, and risk-acceptance windows** must be pre-designed and tested accordingly.

### 15.3. Testing IdP outage

When the IdP is temporarily unavailable:

1. Unauthenticated users: attempt login and confirm no bypass exists.
2. Users with active SP sessions: verify behavior matches published session policy.
3. Apps caching keys/JWKS: check cache limits and behavior when fresh metadata fails to load.
4. Failover to backup IdP if designed: verify trust and mapping; disallow unauthorized fallbacks.
5. Service recovery: pending requests/login flows must be handled safely without erroneous replay.
6. Logging and alerts: detect degradation and aid operational investigation.

### 15.4. Performance and stability testing

- Concurrent logins from many users.
- Multiple tabs in one browser and multiple distinct sessions.
- SAML request caches and OIDC state/nonce stores under multi-instance scaling.
- Latency across IdP, network, callbacks, and token endpoints.
- Transient SCIM/IGA failures and login impact.
- Key rotation concurrent with normal login traffic.
- Bulk logout/revocation triggered by Leaver events or security incidents.

Never run denial-of-service load tests against production IdPs without explicit scope and approval.

## 16. Multi-Layer Test Automation

Not every test belongs in browser E2E. Split layers for speed and precise fault isolation.

| Layer | Best suited to verify | General tools/methods |
|---|---|---|
| **Unit tests** | Validation rules, mapping, authorization policies, expiry/time logic. | App test runner with fixtures and mocked clocks. |
| **Component/integration** | SAML/OIDC libraries, token validation, session store, SCIM connector. | Mock issuer/SP or controlled test IdP. |
| **Contract tests** | Metadata, claims, NameID/`sub` mapping, User/Group schemas, role mapping. | Versioned fixtures and API tests. |
| **Browser E2E** | Redirects, cookies, callbacks, MFA, deep links, logout, and UX. | Browser automation with sandbox accounts. |
| **Security negative** | Issuer/audience/signature/replay/correlation/tenant failures. | Specialized fixtures in authorized environments, no real tokens. |
| **Lifecycle E2E** | Joiner/Mover/Leaver + provisioning + permission readback. | Orchestrated events and target sandboxes. |
| **Resilience/operations** | IdP outage, key rollover, connector failures, latency. | Controlled fault injection, monitoring. |
| **Manual exploratory** | Error presentation, accessibility, complex MFA interactions. | Approved scripts and appropriate evidence. |

### 16.1. Why browser tests are still needed

Unit tests verifying right audience do not prove **SameSite cookies**, redirect chains, or MFA forms work in real browsers. Browser E2E catches issues like:

- Callbacks blocked by misconfigured cookies.
- Redirect loops across domains.
- Deep links failing to return to the right resource.
- Sessions crossing across multiple open tabs.
- Error pages exposing sensitive details.
- Logout failing to end app sessions.

### 16.2. Why not rely solely on browser E2E?

Browser tests struggle to reliably craft **assertions with wrong issuers, invalid token signatures, or expired timestamps**. Protocol-level negative tests should use test harnesses/fixtures targeting verification libraries in authorized environments. This also reduces real-token exposure and prevents E2E results from over-depending on IdP vendor quirks.

## 17. Sample Test Data and Illustrative Test Case Files

### 17.1. Sample YAML test case

```yaml
testId: SSO-SAML-EXPIRED-001
title: "SP must reject expired assertion"
protocol: SAML2
environment: staging
systemUnderTest: project-portal-sp
preconditions:
  - "Trusted IdP and ACS configured"
  - "Test account exists, status ACTIVE"
inputFixture:
  type: "signed-saml-response-with-expired-conditions"
action:
  type: "submit-to-acs-in-controlled-test"
expected:
  authentication: DENY
  sessionCreated: false
  reasonCategory: ASSERTION_EXPIRED
  secretsInLogs: false
evidence:
  - "testRunId"
  - "sanitizedSpAuditEvent"
cleanup:
  - "clear-test-session-and-fixture"
```

This is a **self-illustrative schema**, not mandatory syntax for any framework. Fixtures must be generated in authorized environments, never copying production credentials to edit manually.

### 17.2. Sample expected vs. observed data for Mover

```json
{
  "testId": "SSO-JML-MOVER-004",
  "subjectId": "person-0451",
  "effectiveAt": "2026-12-01T09:00:00+07:00",
  "desired": {
    "department": "FINANCE",
    "allowedActions": ["finance.report.read"],
    "deniedActions": ["support.ticket.update"]
  },
  "observed": {
    "department": "FINANCE",
    "allowedActions": ["finance.report.read"],
    "deniedActions": ["support.ticket.update"],
    "verifiedAt": "2026-12-01T09:04:00+07:00"
  },
  "result": "PASS"
}
```

The sample is meaningful only when both actions were tested against the **exact resource/tenant**, using an authorized account and a session/token reflecting the policy under test. Reading `department=FINANCE` alone **is insufficient** to conclude Support permissions were removed.

### 17.3. Sample coverage matrix

| Group | Representative Test IDs | Required outcome |
|---|---|---|
| SAML positive | `SAM-01` | Accurate login. |
| SAML trust negative | `SAM-02..14` | Reject invalid inputs. |
| OIDC positive | `OID-01` | Valid Code/PKCE and tokens. |
| OIDC negative | `OID-02..16` | Reject correlation/trust/token errors. |
| Session | `SES-01..12` | TTL, logout, revocation per policy. |
| SCIM | `SCI-01..12` | Accurate provisioning + readback. |
| JML | Joiner/Mover/Leaver | No excess privileges, no missing valid access. |
| Authorization | RBAC/ABAC/SoD | ALLOW/DENY per policy. |
| Multi-tenant | Issuer/subject/tenant confusion | No cross-tenant leaks. |
| Operations | Outage, rollover, latency | No bypass, controlled recovery. |

Some tests may not apply to a specific product; mark them **`NOT_APPLICABLE` with justification** rather than silently deleting them from the plan.

## 18. Measuring SSO Quality and Collecting Evidence

### 18.1. What should a login outcome log contain?

The SP/RP can record:

- `eventId`, `testRunId`, or correlation ID as needed.
- Start/end timestamps of each phase.
- SP Entity ID/RP client ID and verified issuer.
- Safely mapped tenant and account/subject ID.
- Flow type (SAML SP-/IdP-initiated, OIDC Authorization Code).
- Verification outcome: `PASS` or reason category (signature, issuer, audience, expiry, correlation...).
- Accepted authentication/step-up level if used by policy.
- Session created/rejected/invalidated.
- Authorization decision by permission type and resource scope.
- Deprovisioning/readback outcomes for lifecycle tests.

**Never log raw assertions, ID Tokens, access tokens, passwords, refresh tokens, recovery codes, cookies, or private keys.** Identity and security-policy data also need access controls and retention bounds.

### 18.2. Single test-run report

A quality report should include:

| Field | Purpose |
|---|---|
| `runId` | Links all tests and evidence. |
| `environment/configVersion` | Identifies which config was tested. |
| `issuer/tenant/application` | Defines trust boundaries in scope. |
| `protocol/profile` | SAML SP, OIDC RP, and enabled features. |
| `testCaseId` | Cross-references coverage matrix. |
| `expectedResult` | Policy-mandated outcome. |
| `observedResult` | Observed outcome. |
| `evidenceRef` | Secure path to redacted logs/snapshots. |
| `result` | `PASS`/`FAIL`/`BLOCKED`/`INCONCLUSIVE`/`NOT_RUN`. |
| `owner/severity` | Bug owner and priority. |
| `retestStatus` | Fixed/retested and non-regression status. |

### 18.3. KPIs/SLOs to interpret accurately

| Metric | Meaning |
|---|---|
| **SSO login success rate** | Rate of valid logins succeeding; excludes expected negative denials as service failures. |
| **P95 login completion latency** | Latency from flow start to valid session within measurement scope. |
| **Signature/issuer/audience rejection rate** | Detects trust errors or invalid requests; requires source analysis. |
| **Session revocation latency** | Time from block request until session no longer permits actions. |
| **Leaver access-block latency** | Time from Leaver milestone until access is blocked at SP/API per policy. |
| **Mover entitlement drift** | Count of old permissions unrevoked post-Mover. |
| **JIT/SCIM correlation failures** | Count of unmapped or duplicate accounts. |
| **Coverage of negative tests** | Percentage of critical denial conditions tested. |
| **Key rollover reliability** | Stability across metadata/certificate/JWKS changes. |
| **Unverified target coverage** | Apps/sessions/permissions lacking sufficient evidence. |

**Never lump everything into "SSO works 99%".** A system with high login rates can still fail on Leaver, audience validation, or cross-tenant isolation.

## 19. Post-Test Troubleshooting

| Symptom | Possible cause | Investigation direction |
|---|---|---|
| Redirect loop post-login | Cookie/session unsaved, wrong redirect/ACS, lost state. | Redacted trace; check host/proxy/cookies/state. |
| SAML signature error | Key/metadata mismatch, un-updated rollover. | Check trust and exact signed element; never skip validation. |
| SAML audience mismatch | Mismatched Entity ID between SP/IdP. | Compare metadata and actual audience. |
| Unknown `InResponseTo` | Lost request cache, stale response, or IdP-initiated disabled. | Check request ID, TTL, cluster sessions, and flow. |
| OIDC invalid state | Callback mismatches initiating session. | Check state storage and cookie configuration. |
| OIDC invalid nonce | Nonce mismatches ID Token/flow. | Check correlation and client/OP config. |
| OIDC invalid issuer | Discovery/config picked wrong env or tenant. | Verify exact issuer and trusted JWKS. |
| Login succeeds yet app reports missing account | SCIM unprovisioned or wrong mapping. | Check issuer + subject + tenant + target ID. |
| Login succeeds yet lacks permissions | Role mapping/ABAC or approval incomplete. | Compare desired vs. actual; check target permissions. |
| Mover keeps old permissions | Direct grant or session/claim cache. | Reconcile actual permissions, invalidation. |
| Leaver retains access | SP session, local login, token, or grant unrevoked. | Block per target policy and read back. |
| Mass login errors post cert rotation | SP/RP lacks new key or trusts wrong key. | Check rollover, config version, and trust logs. |
| SCIM recreates deleted account | Provisioning source still treats user active. | Check source state, mapping, and deprovision schedule. |

**Never fix by turning off signatures, skipping audience checks, accepting all issuers, or granting default admin roles.** Remediate config and policy at the root cause.

## 20. Testing Risks and Change Governance

### 20.1. Avoid turning tests into incidents

Tests involving Leaver, logout, or special privileges can impact real users if run in the wrong environment. Always:

- Approve scope, test accounts, tenants, and permitted actions.
- Assign an owner for fixture recovery.
- Back up valid configs before testing metadata/key changes.
- Never break production trust relationships to stage negative tests.
- Never paste real assertions/tokens into unauthorized online analyzers.
- Define stop criteria and escalation if tests cause unexpected failures.
- Clean up test roles, accounts, credentials, sessions, and logs per policy.

### 20.2. Changes requiring retesting before release

- Changing IdP, issuer, metadata, or signing certificates.
- Changing SP Entity ID, ACS URL, or OIDC callback/redirect URI.
- Changing client authentication, PKCE/state/nonce handling.
- Changing account-linking logic, JIT provisioning, or SCIM mapping.
- Changing role/group claim mapping or RBAC/ABAC policies.
- Changing cookie lifetimes, logout, session caches, token revocation.
- Changing Joiner/Mover/Leaver flows or how account status is determined.
- Changing multi-tenant configs or partner IdP integrations.

A small domain change can affect **cookies, issuer, audience, redirects, and account linking** simultaneously; test across affected boundaries rather than merely checking the homepage.

## 21. Example UAT Plan for a Reporting Application

Suppose an organization integrates a reporting app with its corporate IdP. The app uses **OIDC Authorization Code + PKCE** and pre-provisions accounts via **SCIM**.

### 21.1. Entry criteria

- Staging tenant and accurate OP issuer available.
- Client ID, redirect URI, scopes, and proper client authentication registered.
- Test users `ACTIVE`, `MOVER`, `LEAVER`, `ADMIN` verified.
- SCIM connector authorized to create/update/read Users/Groups in sandbox.
- RBAC/ABAC policies and role mappings approved.
- Ability to read back app sessions/roles or documented observability limits.
- Test team authorized to inspect redacted audits.

### 21.2. UAT scenarios in logical sequence

**Round 1 — Protocol and login**

1. Valid OIDC login creates proper session.
2. State/PKCE/nonce and ID Token verified per config.
3. Wrong issuer/audience or expired token rejected.
4. Deep links, cookies, multi-tab, and logout work properly.

**Round 2 — Mapping and permissions**

5. SCIM-provisioned account maps exact `(iss, sub)`.
6. Out-of-tenant user denied.
7. Reader role can read yet cannot edit or grant permissions.
8. Admin requires appropriate step-up/approval.
9. Missing or stale attributes never yield broader privileges than policy.

**Round 3 — JML**

10. Joiner enters only after effective time.
11. Mover removes old department rights, grants new ones, handles old sessions.
12. Leaver cannot create new logins and retains no API/role/session access outside policy.
13. SCIM failures log findings instead of falsely marking deprovisioning done.
14. Rehire or out-of-order events never restore wrong permissions.

**Round 4 — Operations**

15. Key/JWKS rollover in sandbox.
16. OP outage handled safely.
17. Audits and alerts hold sufficient evidence.
18. Cleanup of test accounts and permissions.

### 21.3. UAT exit criteria

A practical set of criteria:

- Zero **unresolved FAILs** in trust validation, cross-tenant isolation, or Leaver privileged access.
- All critical positive scenarios PASS; negative scenarios reject per policy.
- Mover/Leaver scenarios carry **actual state evidence** at app/API, not just IdP.
- `BLOCKED`/`INCONCLUSIVE` tests logged with impact, owner, and risk-treatment decision.
- Config rollback, key-rollover runbook, and alerting in place.
- No out-of-scope test accounts/permissions/credentials remain post-cleanup.

These criteria are **illustrative proposals**, not a fixed standard; organizations must set release criteria matching system sensitivity.

## 22. Case Exercises

### Case A — "Login works" yet wrong user

An app links accounts by email. Someone leaves the company, and their old email is reissued to a new hire. The new hire logs in cleanly via the IdP and gets mapped into the former employee's SaaS account.

**Question:** Can the SSO test outcome be marked PASS?

**Hint:** No. IdP authentication may be right, yet **account linking is broken**. Bind by issuer, durable subject ID, and tenant; also review recycled-email handling.

### Case B — IdP locked yet SP session persists

An employee reached Leaver. New SSO logins fail as expected, yet an already-open SaaS tab can still edit data.

**Question:** Which test group was missed, and what evidence is needed?

**Hint:** Post-Leaver session lifecycle and authorization. Test old sessions/tokens at SP/API, verify revocation or policy-accepted lifetime/risk limits.

### Case C — Valid assertion for another app

A SAML Response has a valid signature and trusted issuer, yet `AudienceRestriction` points to another SP. The app still creates a session.

**Question:** Why is a valid signature insufficient?

**Hint:** A signature proves origin and integrity of the signed scope, yet the message **is not intended for the current SP**. Verify audience, recipient/destination, and related conditions.

### Case D — Mover and direct permissions

An employee transfers from Support to Finance. SCIM removes the Support group, yet a direct role `support.export` remains in the app. Tests read only SCIM membership and reported completion.

**Question:** How should expectations and verification change?

**Hint:** Compare desired vs. actual **effective permissions** in the app, test that the export action is denied, and log a finding if the role remains active.

### Case E — Two tenants sharing an email

IdP A and IdP B both contain `analyst@example.invalid`. The app picks accounts solely by email, letting B's user see A's data.

**Question:** Which test catches this, and where to fix?

**Hint:** Multi-tenant isolation and account mapping; fix linking keys to issuer + subject + tenant, and enforce authorization boundaries on every request.

### Case F — All-PASS report lacking token layer

A test team marked all Leaver tests PASS because SCIM `active=false` succeeded. However, the app provides no way to inspect API tokens and lacks a plan to block valid unexpired tokens.

**Question:** What is wrong with the report?

**Hint:** Coverage gap and equating account state with effective access. Record `INCONCLUSIVE`/`UNKNOWN` for the token layer, clarify TTL/mitigations, and assign an owner.

### Case G — SAML key rollover

After the IdP rotates its signing certificate, half of all accounts fail to log in because some SP nodes still use cached old metadata.

**Question:** What tests should be added?

**Hint:** Multi-instance key rollover, metadata caching/refresh, trust config versioning, alerting, and safe rollback; never skip signature verification.

## 23. Pre-Release SSO Testing Checklist

1. Are **SAML SP vs. OIDC RP**, issuer, tenant, endpoints, and supported profiles explicitly documented?
2. Are authorized test environments and accounts used, with no production secrets in fixtures?
3. Are **valid login paths** tested both with and without an existing IdP session?
4. Are signature, issuer, audience, recipient/destination verified per SAML or OIDC ID Token?
5. Are expired, not-yet-valid tokens/assertions and clock skew tested within policy limits?
6. Are request correlation, replay, state, PKCE, and nonce tested where applicable?
7. Are login CSRF/session fixation and open redirects prevented?
8. Does the SP/RP map accounts by **issuer + stable subject ID + tenant**, not email alone?
9. Are new accounts, disabled accounts, ambiguous mappings, and forbidden JIT tested?
10. Is multi-tenant/B2B federation tested against cross-tenant access?
11. Are MFA/step-up and authentication contexts checked per policy?
12. Are RBAC/ABAC tested for both **ALLOW and DENY** per resource?
13. Are session TTL, cookies, logout, and SLO/global-logout limits tested?
14. Are permissions verified at APIs/Resource Servers rather than UI alone?
15. Is Joiner tested before/after effective date to avoid premature grants?
16. Is Mover tested for removing old groups/roles/direct grants, handling caches, and SoD?
17. Is Leaver tested for blocking new logins, old sessions, tokens, local logins, and admin rights per policy?
18. Are service/machine identities, owners, and non-human credentials tested outside user SSO?
19. Are SCIM create/update/disable/delete and **readback** tested, never treating HTTP success as enough?
20. Are idempotency and out-of-order events tested, especially stale Mover after Leaver?
21. Are key/certificate/JWKS rollovers and IdP/connector outages tested?
22. Are **`PASS`/`FAIL`/`BLOCKED`/`INCONCLUSIVE`/`NOT_RUN`** and coverage recorded?
23. Are audits and evidence stored without raw assertions, tokens, passwords, or cookies?
24. Does each defect carry severity, owner, remediation deadline, and retest result?
25. Are fixtures cleaned up, test accounts/roles/secrets revoked, and open exceptions reported?
26. Do release acceptance criteria include **actual effective access**, not just login success rate?

## Conclusion

**SSO testing** tests **trust boundaries and access lifecycles**, not simply clicking a "Log in" button leading to a homepage. With **SAML**, SPs must verify signatures, issuers, audiences, recipients, validity windows, request correlation, and replay. With **OIDC**, RPs must verify Authorization Code Flow, state, PKCE, ID Tokens, issuers, audiences, and nonces when applicable. Both must link subjects to the **exact account/tenant**, manage sessions, and enforce authorization independently of login success.

In **Joiner–Mover–Leaver**, testing must verify **accounts are created on time, old permissions are removed when duties change, and access paths are blocked when relationships end**. **IdP/SSO** handles federated login, **SCIM/connectors** handle provisioning, **RBAC/ABAC** governs remaining valid rights, and **auditing/reconciliation** proves actual state at SPs/APIs. By testing both **permitted** and **must-deny** cases, covering sessions/tokens, and verifying post-JML outcomes, organizations curb **residual access** and raise IAM reliability.
