# Preventing APIs, Legacy Logins, and Alternate Paths from Bypassing MFA

## 1. When MFA Exists Only on the New Login Screen

An organization rolls out login via an Identity Provider (**IdP**): employees enter a password and authenticate with a security key. The browser flow is well protected. However, an older version of the mobile app still calls an API taking username and password and directly issuing an access token. Another service lets users sign in through a *legacy login* path that skips the IdP. An attacker with a leaked password simply chooses the **path that does not require MFA**.

That is **MFA bypass via alternate access paths**. The root cause does not necessarily lie in the second factor; the flaw is that login and authorization paths fail to enforce a consistent authentication policy.

This lesson belongs to the **Authentication Sessions and Identity Federation** chapter in the **Multi-Factor Authentication (MFA)** module. The content covers **general security**, independent of programming languages, frameworks, or vendors. The goal is ensuring every path leading a user to sensitive data or privileges requires **authentication evidence commensurate with policy**, rather than relying solely on a modern login UI.

After this lesson, you will be able to identify bypass paths across APIs, legacy protocols, and federated logins; distinguish human users from automated workloads; design server-side MFA enforcement gates; protect access/refresh tokens, sessions, and recovery; build a deprecation plan for legacy paths and a verifiable testing matrix.

## 2. Where Does MFA Bypass Occur in Architecture?

```mermaid
flowchart LR
  U[User or attacker with password] --> W[New web login]
  U --> L[Legacy login / old protocol]
  U --> M[Mobile app / direct API]
  U --> R[Reset / fallback / recovery]
  W --> IDP[IdP / Verifier with MFA]
  IDP --> T[Session / access token]
  L --> X[Alternate token issuance path]
  M --> X
  R --> X
  X --> T
  T --> API[Resource APIs and services]
  API --> D[Sensitive data / actions]
```

If `X` issues tokens or sessions carrying the same privileges as `IDP` without checking the same MFA conditions, the new login page's policy becomes **inconsistent**. Another dangerous path: `API` accepts a newly created cookie issued right after the password step, while MFA is still pending.

Surfaces to examine extend beyond `/login`:

| Surface | Common bug pattern | Impact |
|---|---|---|
| **Direct login API** | API takes password and returns bearer token even though web needs MFA | Single-factor login |
| **Old API version endpoints** | `/v1/...` lacks the new MFA middleware | Legacy path grants same privileges |
| **Legacy desktop/mobile apps** | Has its own login flow, bypassing IdP or lacking step-up support | Users can pick a session weaker than policy |
| **Legacy auth protocols** | Mechanisms exchanging only username/password without multi-step support | One leaked password suffices to create a session |
| **Tokens issued before enabling MFA** | Long-lived tokens or old refresh tokens never revoked/re-evaluated | New MFA fails to affect old sessions |
| **SSO/federated login** | App trusts `SSO success` without verifying AAL/auth timestamp | Sessions from weaker IdPs or paths get accepted |
| **Fallback/recovery** | Losing a key falls back to weak email/SMS or self-disabling MFA | Attackers deliberately pick the weak path |
| **Business APIs** | API checks user exists without checking whether session completed MFA | Exposes data before passing second factor |

**Clear distinction:** An API is not automatically a bypass path; a well-designed API can use strongly authenticated sessions. Flaws happen when **the API skips evidence, assurance level, or authorization demanded by the resource**.

## 3. One Policy Must Cover All Access Paths

Policy should be stated in terms of **account/user, resource type, action, and assurance level**, not which page renders an MFA prompt.

Conceptual policy example:

> A user seeking personal data must hold a valid authenticated session at an organization-approved level. When changing authentication factors, bulk-exporting data, or administering, the service must verify a stronger level/freshness of authentication if policy demands, **regardless of whether the request arrives from web, mobile, API, or SSO**.

| Request type | Minimum evidence required | Additional controls |
|---|---|---|
| View public content | Login not necessarily required | Restrict to public data |
| Initiate login session | Input validation, rate limiting | Issue only temporary auth transaction |
| Complete MFA | Verifier checks exact account and authenticator meeting conditions | Anti-replay/race, issue appropriate session |
| Read account data | Trusted session or token from qualifying auth event | Check object-level permissions |
| Change recovery email/device | Sufficiently assured and fresh enough session | Reauthentication, alerts, and change controls |
| Grant admin rights, bulk export | Assurance level per risk assessment | Step-up, content approval, least privilege, and audit |
| System-to-system jobs without interactive user | Appropriate **workload identity** auth | Narrow-scope tokens, key lifecycle, machine permissions; never simulate user MFA |

Under NIST **SP 800-63B-4 (2025)**, a session **must not be assigned an AAL higher than the authentication event that created it**. At AAL2, the verifier must offer at least one phishing-resistant option; at AAL3, stronger conditions apply, including phishing resistance. Use AAL as a policy input when applying NIST, yet **AAL never replaces authorization**: a very strongly authenticated session may still lack permission for a resource.

## 4. API Authentication Boundaries: A Present Token Is Not Enough

For every protected request, the service must know at least:

1. **Who or what is calling?** A user inside a session, a delegated application, or an automated workload?
2. **Is the credential trustworthy?** Valid signature or token introspection result, right issuer/audience, unexpired, unrevoked, right resource/scope?
3. **Has user authentication evidence completed?** A pending-MFA ticket must never serve as a full access token.
4. **Is level and freshness sufficient for this operation?** Verified auth level; whether phishing resistance/step-up/reauth is mandatory?
5. **Authorized and targeting the right object?** Account A must not view B's data merely because A passed MFA.

An **access token** proves the caller holds a credential accepted by the resource server; possessing a token **does not prove the user is present at API call time**, nor that the initial login passed MFA. You must know **which flow issued the token, for which principal, with what scope and auth evidence**. Specifically, tokens for automated machine apps carry different semantics from tokens acting on behalf of a user.

### 4.1. Blocking `MFA_PENDING` from Accessing Resources

After a valid password, an app may need a temporary ticket to finish MFA. That ticket must only permit **continuing or cancelling authentication**; it must never open profile, finance, export, config, token refresh, or admin APIs.

```text
Illustrative example (not real endpoints):

POST /auth/start              → start authentication
POST /auth/complete-mfa       → verify unexpired challenge
GET  /api/profile             → only for AUTHENTICATED sessions at sufficient level
POST /api/admin/grant-role    → must also have permissions and step-up if needed

Wrong: /api/profile accepts 'password_verified' cookie.
Right: /api/profile checks session completed MFA + object authorization.
```

Never trust `mfa=true`, `login_complete=true`, or `aal=3` flags sent by the client itself. Issuing a full session happens **only after** the verifier checks evidence for the exact account/challenge, prevents reuse, and records the achieved assurance level.

### 4.2. Gateway and Service Controls Must Align

An API gateway can validate tokens, verify issuers, and block unauthenticated paths. Yet the gateway **lacks full business authorization context** for individual records or transactions, and internal/legacy paths might bypass the gateway.

- **Ingress layer:** validate tokens/sessions, check expiry and audience, client type, baseline limits.
- **Business layer:** check AAL/policy against action, object permissions, step-up, account state, and transaction approval.
- **Token/session issuance layer:** issue privileges only upon valid MFA evidence; never turn a pending token into a full token via a simple scope swap.

**Deny by default** applies to unclassified paths. Never leave a new API automatically accessible simply because it is absent from a blocklist.

## 5. Legacy Logins: Why Username/Password Is No Longer Enough

**Legacy authentication** covers older mechanisms/endpoints possibly built before the service required MFA or interactive multi-step flows. They may live in old apps, email protocols, custom scripts, desktop flows, or integrations. Not every old protocol is inherently unsafe in every architecture; the question to test is **whether it grants access to the same resources while failing to enforce current authentication policy**.

### 5.1. Classify Before Remediating

| Legacy path type | Assessment question | Remediation direction |
|---|---|---|
| Direct username/password to service | Does it issue full-privilege sessions without MFA? | Remove or migrate to login via MFA-capable verifier/IdP |
| Password-only exchange protocols | Can it run interactive MFA or is there an audited compensating control? | Disable when non-compliant; migrate to modern/supported protocols |
| Long-lived API keys issued to **users** | Were keys created pre-MFA, non-expiring, or overly broad? | Revoke/migrate to narrow-scope, lifecycle-managed tokens with user verification on issuance |
| Unpatched devices/apps | Do they still connect and call legacy endpoints remotely? | Upgrade plan, migration deadline, block non-compliant endpoints |
| Basic authentication on internal endpoints | Treated as sufficient user auth with password alone? | Disallow password-only paths becoming user MFA exemptions |
| Admin/fallback flows | Does a separate password bypass MFA rules? | Protect with equivalent methods or controlled emergency procedures |

**Never treat an "app password" as a second factor.** A separate password for a legacy app remains a **knowledge** factor and usually carries no proof the user passed MFA; if granted broad permissions, it becomes a backdoor. If a system must retain a legacy link for specialized hardware, document **risk assessment, resource restrictions, network segmentation, monitoring, and retirement date**, without claiming uniform MFA compliance.

### 5.2. Disabling Legacy Paths Requires Verification

Hiding the *legacy login* button is not enough. If old endpoints, protocols, or tokens remain accepted, attackers can call them **outside the UI**. Inspect subdomains, older API versions, parallel services, admin channels, and backup servers. Upon disabling an endpoint, verify **no new tokens are issued from that flow** and enforce a policy for previously issued tokens.

## 6. OAuth/OIDC: Avoid Flows That Route Around MFA

A key case is OAuth 2.0's **Resource Owner Password Credentials (ROPC) grant**: the client collects the user's username/password directly and exchanges them for tokens. This flow has no natural place for multi-step authentication like MFA or WebAuthn.

**RFC 9700 — OAuth 2.0 Security Best Current Practice (Jan 2025)** mandates **ROPC MUST NOT be used**. The reason goes beyond MFA: it exposes user passwords directly to clients, widens credential exposure, and breaks boundaries with the authorization server.

The modern approach for user-delegated apps is the **Authorization Code flow** with protections like **PKCE** per applicable requirements/recommendations, routed through an **authorization server/IdP** enforcing MFA. The client then receives codes/tokens per protocol rather than harvesting passwords and skipping MFA. Per RFC 9700, public clients **must use PKCE** to prevent authorization code injection; confidential clients are also recommended to use PKCE. Redirects, issuers, and authorization responses must be thoroughly verified.

```mermaid
sequenceDiagram
  participant U as User
  participant C as Client app
  participant I as Authorization server / IdP
  participant A as Resource API
  U->>C: Request access
  C->>I: Redirect login / authorization (state, PKCE)
  I->>U: Authenticate and MFA per policy
  U->>I: Complete evidence at IdP
  I-->>C: Return authorization code to verified redirect
  C->>I: Exchange code for tokens with PKCE/checks
  I-->>C: Tokens for right subject, scope, audience
  C->>A: Call API using access token
  A->>A: Verify token + required assurance + permissions
  A-->>C: Data or deny
```

**Avoid misunderstanding:** adopting OAuth/OIDC does not automatically ensure MFA. If the IdP allows *password-only* flows, permits legacy accounts, or emits tokens out of context, the app can still be bypassed. Resource APIs must also check token type, audience, scope, and resource conditions; **ID tokens used to authenticate to clients are not access tokens for calling APIs**.

### 6.1. Refresh Tokens Can Keep a Backdoor Alive for a Very Long Time

A refresh token issued **before the organization enabled MFA** or before a user's roles changed may keep minting access tokens if the system lacks expiration and revocation policies. **Refreshing never turns a single-factor password event into MFA.** Verify authentication age, AAL, and original session permissions; once new policy demands reauthentication, stop issuing privileged tokens from old refresh tokens alone.

Per NIST 2025, **access tokens and refresh tokens may remain valid after the original authentication session ends**; apps must not interpret an access token's presence as proof the user is actively present. Design separate TTLs, rotation/revocation, and reauthentication for high-risk cases.

## 7. Federated Login: RP Must Verify MFA Level, Not Just "SSO Succeeded"

In *federation*, the IdP authenticates the user and the **Relying Party (RP)** consumes the outcome. If the RP merely sees the browser return with *login success*, it does not know whether the user authenticated at **the level required by the resource**.

| Element to inspect | Question at RP |
|---|---|
| **Issuer / signature** | Was the result truly issued by a trusted IdP and unmodified? |
| **Audience / client** | Was this assertion/token issued **for this app** and not another service? |
| **Subject** | Does `sub`/identifier match the linked account? Did we avoid linking purely on matching email? |
| **Validity, nonce/state, replay** | Is the login transaction valid and protected against code/assertion injection across sessions? |
| **Authentication context** | Were `acr`, `amr`, or equivalent attributes confirmed by the IdP with **agreed semantics**? |
| **Authentication time** | Is `auth_time` or equivalent evidence fresh enough for the operation? |
| **RP policy** | Does the auth result satisfy AAL, phishing resistance, and permissions demanded by the resource? |

In OpenID Connect, **`acr`, `amr`, `auth_time`** can describe method, level, and time of authentication, yet **have no universal AAL mapping across all IdPs**. RPs must verify tokens, mapping configs, and trust contracts. Never treat `amr=["mfa"]` as AAL3 evidence or phishing-resistance certification merely because the string contains *mfa*.

### 7.1. Step-Up via SSO Must Verify the Actual Outcome

When a resource needs a freshly reauthenticated session, the RP can use OIDC mechanisms like `max_age` and request the matching authentication context. Per OIDC Core, `max_age` caps the age of active authentication at the IdP; when used, the returned ID token must carry `auth_time` for the RP to verify. Requesting a specific `acr` **does not guarantee the IdP enforced it**, as context support and handling vary; the RP must **verify actual values in the returned result**.

### 7.2. Account Linking Should Not Rely Solely on Email

In OIDC, stable federated identifiers usually rely on the **`iss` + `sub` pair** from verified results. Never auto-link a new SSO account to an existing account merely because both profiles share an email or username; those fields can change, get reassigned, or lack uniqueness. Sensitive **account linking** requires verifying account ownership at an appropriate level, rather than creating a bypass that overwrites registered identities.

## 8. Frequently Overlooked Alternate Paths: Reset, Recovery, "Remember Device"

A system may enforce MFA at login while allowing **changing login methods** via a weaker path:

| Alternate path | Bypass risk | Control |
|---|---|---|
| **Forgot password** | Password reset automatically disables MFA | Password reset must not strip other factors; control recovery separately |
| **Lost MFA device** | Helpdesk removes MFA based on a single call/email | Verify requester per workflow, limit helpdesk powers, audit, and notify |
| **Change recovery phone/email** | Attacker redirects recovery channel to their own | Appropriate reauth/step-up and alert registered contacts |
| **Add new authenticator** | Hijacked session binds attacker's key | Check auth level on binding, verify challenge, independent notice |
| **"Remember device"** | Cookie/device traits copied or live too long | Use only per audited rules; never treat fingerprint/IP alone as MFA factor |
| **Magic link / email OTP** | Turns inbox access into full-privilege login | Separate login from recovery; email is not an OOB authenticator per NIST 2025 |
| **Break-glass accounts** | Unmonitored password-only account becomes a backdoor | Minimal rights/scope, credential protection, audit, alerts, and drills |

**Registered backup authenticators** differ from **account recovery**. If the user still holds a qualifying key/passkey or method, they can authenticate with it. If insufficient authenticators remain, they must undergo **verified recovery**; an email code or support ticket does not elevate a session to AAL2/AAL3. Never design fallbacks on the principle *if MFA doesn't work, skip MFA*.

## 9. Automated Machine Accounts: Do Not Confuse MFA-Exempt with Unauthenticated

Not every API call is made by a **human**. Automated backup jobs, service-to-service calls, or scheduled tasks need non-interactive credentials. **You cannot make a daemon type TOTP like a human** and call it stronger security; proper **workload authentication** is required.

| Principal | Auth direction | Preventing bypass |
|---|---|---|
| Human calling API directly | Session/token issued from valid user auth, MFA when policy requires | Do not build password-only side paths for APIs |
| App calling API **on behalf of user** | OAuth/OIDC or matching delegation, narrow token scope/audience | Prevent clients from self-elevating AAL or impersonating other users |
| Service-to-service **not representing a user** | Workload identity, certificates, cryptographic keys, or OAuth client auth/credentials per proper model | Limit resources, scope, roles, TTL, key rotation/revocation, and audit |
| Admin **creating or rotating** service credentials | MFA/reauth for admin, approval when high risk | Disallow creating API keys with an MFA-pending session |

**Never confuse the two:** exempting a workload from push MFA per request **does not mean** anyone holding a user's password may call APIs pretending to be a workload. Machine identities must be verified separately with least privilege, never identified via self-asserted headers, and never allowed to impersonate privileged humans.

### 9.1. Long-Lived API Keys Are a Lifecycle Problem, Not an MFA Factor

An API key sitting in a config variable or file can be copied; once leaked, it acts as a bearer credential. If keys are truly needed, limit scope, expiration, and access origins per threat model, manage storage, detect anomalous usage, rotate/revoke, and **protect key-issuing operations with MFA for authorized humans**. Keys must never inherit full human session privileges simply because their creator once passed MFA.

## 10. Old Sessions and Tokens: Handle Existing Access When Policies Tighten

Making MFA mandatory today **does not automatically invalidate sessions issued yesterday**. If session cookies, refresh tokens, access tokens, or API keys remain unexpired, the system must decide **which auth level allows keeping them** and when reauthentication is required.

### 10.1. Data to Bind to User Sessions

- Subject (`subject`), IdP/issuer, session origin, and matching client.
- Verified authentication evidence: AAL or organization-defined authentication context, plus phishing resistance when mandatory.
- Authentication timestamp (`auth_time` or equivalent), session age, and reauth thresholds.
- Revocation status, active roles/scopes, and policy change timestamps.

Per NIST SP 800-63B-4, session secrets are issued by the session host upon authentication, transmitted over protected channels, and **must not elevate AAL beyond the authentication event**. For web cookies, use appropriate flags like `Secure`, `HttpOnly`, `SameSite`, timeouts, TLS, and CSRF protection. When transitioning from pre-auth/MFA pending to completed, issue/rotate the session secret rather than reusing temporary tickets.

### 10.2. Migrating from Password-Only to Mandatory MFA

1. Inventory existing **credential-issuing sources** (IdP, old login APIs, legacy apps, service keys).
2. Identify issued token/session types, remaining lifetimes, refresh flows, and actual revocation capabilities.
3. Define **deny or step-up** policies for under-assured sessions accessing protected resources.
4. Revoke/restrict non-compliant refresh tokens or API keys; consider notifying users ahead of cutover.
5. Test old tokens post-change: they must fail to perform MFA-requiring actions without valid evidence.

Never swap only the login screen and let old password-only tokens live until users log out. Equally, avoid wiping tokens in a way that causes broad outages without recovery, user support, and controlled rollback plans.

## 11. Designing a Unified Policy Gate for Every Access Path

The pseudocode below expresses **technology-agnostic** principles, not production-ready deployment code:

```text
function authorize(request, resource, action):
    if resource_is_public(resource, action):
        return ALLOW_PUBLIC

    credential = validate_credential_or_deny(request)
    # Check signature/introspection, issuer, audience, expiry, revocation...

    identity = resolve_verified_identity(credential)
    if identity is invalid:
        return DENY_UNAUTHENTICATED

    if identity.kind == WORKLOAD:
        if policy_allows_workload(resource, action) and
           workload_scope_and_authorization_allow(identity, resource, action):
            return ALLOW
        return DENY

    # User flow: never treat password-only or MFA_PENDING as full login
    if not credential.represents_completed_user_authentication:
        return DENY_MFA_PENDING

    if account_disabled_or_session_revoked(identity, credential):
        return DENY

    if not authorization_allows(identity, resource, action):
        return DENY_FORBIDDEN

    required = effective_policy(identity, resource, action)
    evidence = trusted_authentication_context(credential)
    if not meets_assurance(evidence, required.aal, required.properties):
        return REQUIRE_STEP_UP

    if authentication_too_old(evidence.auth_time, required.max_age):
        return REQUIRE_REAUTHENTICATION

    if required.transaction_approval and not approved_exact_action(request):
        return REQUIRE_TRANSACTION_APPROVAL

    return ALLOW
```

**Core point:** the exact same policy is enforced at the **resource/action**, regardless of whether requests arrive via web, mobile, older API versions, or federation. A `legacy` endpoint must never force `completed_user_authentication = true`. Values like `aal`, `amr`, `auth_time`, and `is_mfa` must come from verified tokens/assertions or trusted session state, never client-modified data.

When checking assurance levels, compare more than a **number**; certain operations require **specific properties** like phishing resistance or non-exportable private keys. If a user holds a valid low-level session needing step-up, the sensitive action must remain **unexecuted** until supplementary authentication evidence is verified by the verifier.

## 12. Plan to Eliminate Bypass Paths Without Operational Disruption

### Phase 1 — Inventory All Privilege-Issuing Paths

List everything: new/old web logins, token-issuing APIs, legacy protocols, mobile/desktop clients, SSO/IdP, magic links, password resets, API keys, refresh tokens, recovery, and break-glass accounts. Document **owners, users, accessible resources, current policies, and issued tokens**. Never assume from docs that an endpoint is retired; obtain evidence from configs and authorized access logs.

### Phase 2 — Classify and Define Target Replacements

| Group | Target decision |
|---|---|
| Modern user login flows | Route to MFA-capable verifier/IdP producing AAL evidence |
| Direct username/password APIs | Block issuing full tokens or retire; migrate clients to modern flows |
| Apps incapable of MFA | Upgrade, replace, or isolate with restricted privileges under approved exceptions |
| Automated workloads | Migrate to proper workload identities/credentials with least-privilege scope |
| Fallbacks/recovery | Verify via separate workflow; never turn into password-only login |
| Already-issued sessions/tokens | Restrict, expire, revoke, or force reauth as policy takes effect |

### Phase 3 — Design Unified Controls and Rollout

Define clear **session/token assurance** gates for resources; deploy at API gateways and business-decision services; monitor legacy flows in staging/limited rollouts; set hard deprecation dates for non-compliant methods. Migrate users and apps before shutting down old endpoints. Every exception must record **approver, reason, restricted resources, expiration date, and compensating controls**, with no open-ended exceptions.

### Phase 4 — Close Legacy Paths and Verify Final State

**Actually shut down** non-compliant paths; revoke or scope down related tokens and test direct calls. Monitor post-cutoff traffic, repeated legacy token requests, and low-assurance session counts. Claim "MFA mandatory" only when **no usable path grants the same privileges lacking MFA conditions**.

## 13. Anti-Bypass Testing Matrix

Use only **dummy accounts and authorized lab systems**. Inspect **API responses, actual permissions, and issued token types**, not merely whether the UI displays an MFA screen.

| Test case | Expected result |
|---|---|
| Password right, MFA incomplete, call profile API | Denied; no data leak, no full access token |
| Direct call to older API version using password-only | Issues no full token or returns migration error per policy |
| Legacy desktop/mobile app uses custom flow | Cannot obtain same privileges without required assurance |
| Legacy protocol supporting password only | Creates no high-privilege user session lacking MFA |
| Use refresh token issued prior to MFA policy | Stops issuing privileges violating current policy; forces reauth/revocation |
| Access token used with wrong audience or scope | Resource API denies despite valid token signature |
| Tamper with `amr`, `acr`, `aal` claims from client | Does not alter trusted evidence or permissions |
| RP receives validly signed SSO assertion **lacking AAL/freshness** | Denies sensitive actions; requires step-up/reauth |
| Answer `max_age` with unsuitable old IdP session | RP detects via result/`auth_time`, rejects as fresh MFA |
| Email recovery attempted as high-AAL MFA | Does not auto-issue high-level session; follows recovery flow |
| User has MFA yet lacks permission for another record | Denied (BOLA/authorization); MFA never grants object access |
| Service account uses separate token on machine-allowed API | Restricted to allowed workload scope; cannot impersonate humans |
| Support staff tries removing MFA with under-assured session | Denied; requires reauthentication and approval per policy |
| Break-glass account used outside defined conditions | Denied/alerted per design with full audit |
| API gateway enforces correctly yet internal path bypasses gateway | Service still enforces required policy/permissions or blocks unprotected path |

**Test evidence:** credential-redacted requests/responses, token types, session/auth context, granted/denied permissions, access paths, timestamps, and policy versions. Never record usable passwords, OTPs, refresh tokens, or session cookies in reports.

## 14. Four Illustrative Scenarios

### Scenario A — Web Has MFA, Legacy Mobile Still Accepts Passwords

The web app redirects to an IdP with WebAuthn. An older mobile app calls an endpoint returning an access token directly after checking username/password.

**Analysis:** two token-issuing paths at different assurance levels. **Fix:** migrate mobile to interactive login via the authorization server, issuing scoped/audience-bound tokens only after policy-compliant MFA; block or restrict the old endpoint, revoke/assess issued tokens, and publish an app upgrade plan. Never rely solely on a "please use the new app" banner.

### Scenario B — App Received Refresh Token Before Mandatory MFA

An organization enforces mandatory MFA. A client still holds an old refresh token with permission to read personal data and uses it to fetch new access tokens without stronger authentication.

**Analysis:** new logins tightened, yet **old token lifecycles were missed**. **Fix:** identify token sources and scopes, apply expirations/revocations/reauth per policy; resource servers enforce assurance and current permissions so old refresh tokens cannot extend access out of compliance.

### Scenario C — SSO Completes Yet RP Fails to Check MFA

An RP accepts any valid ID token from the IdP. One flow at the IdP allowed password-only, while the RP requires AAL2 for sensitive data.

**Analysis:** **valid signature does not equal sufficient auth level**. **Fix:** RP verifies authentication context per contract, `auth_time` when needed, requests step-up, and **inspects actual results**—never treating `mfa` in a user profile as proof for the current login.

### Scenario D — Machine API Key Used as Human Admin Account

A system has an API key for data-sync jobs. An admin endpoint accepts that key as if the user holds an admin role, checking only whether the header string is valid.

**Analysis:** conflates **workload identity** with **human identity**. **Fix:** separate principal types, scopes, audiences, and roles; service tokens run only approved machine tasks. Administering/rotating API keys must be performed by strongly authenticated humans per policy.

## 15. Common Misguided Decisions

| Misguided claim | Why it is wrong | Correct principle |
|---|---|---|
| "MFA is mandatory because the website enabled OTP" | APIs and legacy flows may skip that site | Enforce at all session/token-issuing paths and resources |
| "Having a token proves the user did MFA" | Token could come from password-only, old refresh, or workload | Verify token origin, principal, context, and policy |
| "Blocking the endpoint in UI disables it" | Endpoint can still be called directly | Shut down or enforce on server; test all API versions |
| "Using OAuth prevents bypasses by itself" | Grants/configs might allow password-only | Use modern flows and verify across IdP/RP/resource servers |
| "ROPC is still needed for old apps" | RFC 9700 states MUST NOT be used | Migrate to authorization code/PKCE per client type |
| "Authorization only needs gateway checks" | Internal services may skip gateway; lacks object context | Enforce permissions at exact service/resource |
| "`amr=mfa` always means AAL3" | No universal default mapping exists | Vet IdP, claim meanings, AAL/properties, and freshness |
| "Lost MFA can fall back to email login equally" | Recovery is separate; email is not OOB MFA per NIST | Use compliant backups or controlled recovery |
| "Machine accounts skip MFA so they can use user passwords" | Mixes machine and human identities, opens backdoor | Separate workload credentials with least privilege |
| "Turning on MFA invalidates all old sessions" | Unexpired tokens/sessions can keep working | Plan revocations, expiry, step-up, and migration |

## 16. Self-Assessment Exercises

### Exercise 1 — Finding MFA Bypass in a Diagram

A product has: (a) web SSO + MFA, (b) mobile `/v1/login` password-only, (c) a data API accepting tokens from both. Identify the vulnerability and two places requiring policy enforcement.

**Guided answer:** the mobile flow issues under-assured tokens; must fix/disable the **token-issuing path** and enforce assurance/authorization at the **resource API**. Fixing only the web screen is insufficient.

### Exercise 2 — Distinguishing User Tokens from Workload Tokens

A data-sync job has valid client credentials yet tries calling the "change user recovery email" endpoint. Why refuse even though the token is unexpired?

**Answer:** the token represents a **workload**, not a present or MFA-authenticated human user. The endpoint must verify principal type, scope, roles, and action policy; user tasks must not be impersonated by machine tokens.

### Exercise 3 — Checking SSO Evidence

An RP requires a freshly authenticated high-level session. The IdP returns a valid ID token, yet `auth_time` is hours old and `acr` fails requirements. Can the RP grant access just because the token signature is valid?

**Answer:** no; signature proves issuer origin, not **matching AAL/freshness**. Require step-up/reauth and inspect actual context before granting privileges.

### Exercise 4 — Reset Path Nullifying MFA

An attacker has access to a victim's email but lacks the FIDO2 key. The service lets password resets via email automatically wipe all authenticators. Fix the design.

**Answer:** decouple password reset from removing MFA; apply controlled account recovery with IAL/AAL-appropriate verification, independent notifications, authenticator-change protections, and revocation of suspicious sessions.

### Exercise 5 — Risks of Old Refresh Tokens

An organization migrates from password-only to mandatory MFA. List three credential categories to audit and checks proving legacy paths are closed.

**Hint:** old session cookies, access/refresh tokens, API keys, and legacy logins. Verify none can access MFA-mandatory resources lacking evidence, none refresh outside policy, and no endpoints mint new tokens from password-only.

### Exercise 6 — Policy for Outdated Clients

A partner has not upgraded their app and cannot run interactive auth flows. They propose a non-MFA password user account to keep the integration alive. Offer an alternative that avoids turning the exception into a backdoor.

**Answer:** first classify whether the integration truly represents a human or service-to-service traffic. For workloads, issue dedicated credentials with narrow scope/permissions, lifecycle, and audit; for human-facing apps, upgrade to modern flows. If a temporary exception is unavoidable, require risk assessment, permission restrictions, segmentation, approvers, and a firm end date—never claiming the exception achieves standard MFA assurance.

## 17. Checklist Before Claiming "MFA Mandatory for System"

- [ ] Inventoried **all login, token-issuing, refresh, legacy API, mobile/desktop, and SSO paths**, not just web UI.
- [ ] Every protected endpoint validates trusted credentials/sessions, subject, resource, audience, scope, expiry, and revocation status.
- [ ] `MFA_PENDING` tickets cannot call regular APIs or be exchanged for full-privilege access/refresh tokens.
- [ ] User sessions derive assurance from **verified authentication events**, never client-asserted flags or claims.
- [ ] Legacy APIs/logins cannot grant the same user privileges via methods weaker than MFA policy.
- [ ] OAuth ROPC is no longer used; clients migrated to appropriate flows protecting codes/redirects/PKCE.
- [ ] RPs verify assertions/ID tokens and agreed `acr`, `amr`, `auth_time` semantics; step-up confirmed via actual results.
- [ ] Pre-policy access tokens, refresh tokens, cookies, and API keys have expiry/revocation/reauth plans.
- [ ] Workload identities are separated from human identities; machine credentials carry least privilege and cannot spoof user MFA.
- [ ] MFA changes, recovery, account linking, "remember device," and break-glass paths create no uncontrolled bypasses.
- [ ] Both API gateways and services enforce **separate authorization**; object permissions are never inferred from passing MFA.
- [ ] Sensitive actions enforce step-up/reauth, anti-replay, and transaction approval where needed.
- [ ] All changes tested with lab accounts, exception monitoring, support workflows, and cutover dates for non-compliant flows.
- [ ] Audit logs exclude passwords, OTPs, session tokens, and recovery secrets; periodic reviews performed.

## Official References

- [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/): session assurance, session secrets, access tokens, and session protection requirements.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL1/AAL2/AAL3 requirements, phishing resistance, and reauthentication.
- [NIST SP 800-63C-4 — Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html): IdP/RP roles, assertions, and federated assurance levels.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA downgrades, legacy logins, fallbacks, and recovery.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): login design, reauthentication, federated account linking, and credential protection.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default and per-request/object authorization.
- [OWASP API Security Top 10 (2023)](https://api-security.owasp.org/editions/2023/en/0x11-t10/): broken authentication, broken object-level authorization, and risks of uninventoried legacy APIs.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security (2025)](https://www.rfc-editor.org/rfc/rfc9700): ROPC MUST NOT, Authorization Code with PKCE, and token/resource restrictions.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID Token, issuer/audience, `acr`, `amr`, `auth_time`, `max_age`, and `nonce`.
