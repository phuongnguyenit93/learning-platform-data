# Preparing Approved Test Login Flows for MFA or SSO

## 1. Context and Objectives

In the **DEVSECOPS_SAST_DAST** module, DAST (Dynamic Application Security Testing) tests a running application's actual behavior; SAST (Static Application Security Testing) tools like **Semgrep** and **CodeQL** find issues in source code. For applications requiring **MFA (Multi-Factor Authentication)** or **SSO (Single Sign-On)**, an unprepared DAST scan may observe only **login pages, authentication error pages, or pages of a wrong-privilege account**. A low-alert report in that state **never proves post-login functionality is secure**.

This lesson belongs to the **Authentication and Sessions** chapter. Its focus is **preparing approved test login flows for MFA or SSO**: defining authorized scope, provisioning test accounts/tenants and authenticators, selecting session-persistence strategies for tools like **OWASP ZAP**, verifying each request's privilege context, and reporting accurately what was or was not tested.

After this lesson, you will be able to:

1. Distinguish **authentication, MFA, SSO, authorization, and session management** across a DAST pipeline.
2. Document written test agreements covering **targets, IdPs, MFA methods, roles, data, schedules, side effects, and incident contacts**.
3. Prepare login flows across **OIDC/OAuth 2.0, SAML, session cookies** and MFA methods like **TOTP, WebAuthn/passkeys, push, and OTP codes**, within owner-approved bounds.
4. Configure **login and logged-in/logged-out state detection** for ZAP and test clients without treating HTTP 200 as proof of authentication.
5. Select suitable **CI/CD** automation strategies: live staging auth where feasible, mock/stub IdPs when appropriate, and human-assisted steps for user-bound factors.
6. Correlate DAST findings with SAST checks, triage false positives, and prove scan coverage using redacted evidence.

**Safety rule:** Never attempt to bypass production MFA/SSO just “to let the scanner run.” When an authentication factor cannot be safely automated, establish an **approved test tenant and test flow**, or explicitly record **untested**; never misuse recovery codes, someone else's device, or production IdP settings.

## 2. MFA and SSO Are Two Different Concepts

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Authentication (AuthN)** | Who is making the request? | Account verification via password, passkey, or IdP |
| **MFA** | Are multiple independent factors required by policy? | Password + TOTP, policy-compliant passkey, device approval |
| **SSO** | Do multiple apps trust one login via an IdP? | App redirects to a shared identity provider |
| **Authorization (AuthZ)** | What may that identity do? | User views only orders belonging to their account/tenant |
| **Session management** | How do sessions stay active, expire, or get revoked? | Session cookies, access tokens, refresh tokens, idle timeouts |
| **Identity provider (IdP)** | Who authenticates and issues assertions/tokens? | Corporate IdP, test IdP, or identity service |
| **Service provider / relying party** | Which app trusts the IdP outcome? | Web app with SAML, OIDC client with authorization server |

A system may use **SSO without enforcing MFA on every account**, or use **local MFA without SSO**. With SSO, MFA often executes **at the IdP**, while the application receives only the authentication outcome and claims/context. Actual policies can vary by **tenant, group, risk level, device posture, or time**.

**Successful MFA does not replace authorization.** After user A passes two factors, user A still must not read user B's private data without permission. Scans must verify both **authentication state** and **object/role authorization**.

## 3. Why Does Login Make DAST Difficult?

A typical SSO/MFA flow spans more steps than a simple form:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Test user
    participant B as Browser / test client
    participant A as Application (RP/SP)
    participant I as IdP / MFA sandbox
    participant Z as ZAP proxy
    U->>B: Open staging app
    B->>Z: HTTP request
    Z->>A: Forward request
    A-->>B: Login redirect
    B->>I: Authentication request
    I-->>B: Form / MFA challenge per policy
    U->>I: Complete lab account MFA
    I-->>B: Login outcome / redirect
    B->>A: Callback per registered flow
    A-->>B: Establish application session
    B->>Z: Access authenticated page
    Z->>A: Request with test session
    A-->>B: Role-appropriate response
~~~

Actual paths depend on OIDC, SAML, IdP, browser, and session specifics. Key challenges include:

- **Cross-domain redirects:** authentication pages may live on an IdP host separate from the app. Never automatically include a production IdP in active scans.
- **Cookie state:** app sessions, IdP cookies, and CSRF cookies have different domain/path scopes.
- **MFA challenges:** may require hardware devices, human interaction, or single-use factors.
- **Token lifetimes:** access tokens/sessions can expire mid-spider or mid-active scan.
- **`state`/`nonce` and PKCE:** many flows require per-login fresh values; old callbacks cannot be replayed.
- **Post-login redirects:** a scanner may assume login succeeded when it actually landed on an error screen or org-picker page.
- **Multiple roles:** a single high-privilege account exposes endpoints hidden from normal users, skewing coverage.
- **Rate limiting and lockouts:** repeated bad logins or MFA retries can lock test accounts or trigger ops alerts.

**Never disable MFA in production just to make DAST work.** Design the test login path alongside app owners, IdP admins, and security teams before automating.

## 4. A Testing Agreement Is a Mandatory Technical Input

Before configuring ZAP or writing scripts, the testing team and system owners must record permitted conditions. It need not be a separate legal contract, yet must document **scope, approvers, and approval evidence** per organizational process.

### 4.1. Scope agreement template

| Item | Required Question | Hypothetical Example |
| --- | --- | --- |
| **Target app** | Which host, path, port, and environment? | https://app.staging.example.test |
| **Test IdP** | Which IdP/tenant, and who administers it? | https://idp.staging.example.test |
| **Objective** | Discovery/passive only, or active scan too? | Only approved GET/API fixtures |
| **Test accounts** | Roles, tenants, owners, lifecycle? | Separate user-a, user-b, admin-lab |
| **MFA** | TOTP, WebAuthn, push, OTP; who owns devices? | Lab account TOTP secret managed by test team |
| **SSO** | OIDC or SAML; which callbacks/metadata? | OIDC code flow with PKCE on test client |
| **Data** | Real records or synthetic fixtures only? | Synthetic data, reset after each run |
| **Forbidden actions** | Deletions, emails, payments, permission edits? | Excluded from crawler; fake adapters only |
| **Rate/limits** | RPS, concurrency, schedule, timeouts? | Per approved staging ceilings |
| **Sessions/credentials** | How are secrets fetched, stored, and revoked? | Vault/CI secret store, short TTL |
| **Monitoring** | Logs, IdP alerts, lockouts, on-call contact? | Test scan ID + contact channel |
| **Stop criteria** | When must testing halt? | Lockouts, data anomalies, out-of-scope requests |
| **Evidence** | Who can view redacted HAR/HTTP logs/tokens? | AppSec and service owner |
| **Teardown** | Who revokes test users and resets data? | IdP admin and QA/security |

**Do not assume the IdP and application share the same owner.** If SSO relies on an external identity service, permission to test the app does not authorize crawling or active-scanning the IdP infrastructure. Often, you only traverse a **valid login flow** and test the app's callback handling.

### 4.2. Classifying permitted operations

| Group | Example | Execution Policy |
| --- | --- | --- |
| **Read-only observation** | Viewing pages/dashboards with test data | Allowed after preflight and rate limits |
| **Fixture creation/edit** | Renaming fake records, uploading test files | Only in sandboxes with cleanup and quotas |
| **Sensitive side effects** | Payments, deletions, emails, user admin | Exclude from auto-crawl; dedicated tests with fake services |
| **IdP actions** | Resetting MFA, granting roles, locking/unlocking | Executed by IdP admin per approved scenario |
| **Prohibited** | Production accounts, real users, others' secrets | Excluded from scope; technically blocked if possible |

Even **GET** requests can trigger side effects in flawed apps. Classify operations by actual execution and business impact rather than HTTP verb alone.

## 5. Designing Test Tenants and Accounts

### 5.1. Maintain at least two roles or identities

Create isolated accounts to verify **login, sessions, and authorization**:

| Hypothetical Account | Tenant | Role | MFA | Data / Purpose |
| --- | --- | --- | --- | --- |
| **lab-user-a** | tenant-lab-a | User | Per test policy | Read synthetic orders/profile owned by A |
| **lab-user-b** | tenant-lab-a | User | Per test policy | Verify B cannot read A's data |
| **lab-admin** | tenant-lab-a | Admin-lab | Dedicated test MFA | Test admin role within approved scope |
| **lab-tenant-b** | tenant-lab-b | User | Per test policy | Verify cross-tenant isolation |
| **lab-disabled** | tenant-lab-a | Disabled/locked | Do not brute-force | Verify rejected sessions and account states |

Instead of scanning everything with one admin account, run **per-role scans**, recording which URLs and operations each actually reached. High-privilege accounts hide authorization bugs affecting ordinary users.

### 5.2. Data and account policy requirements

- Never use real employees' accounts, personal phone numbers, or personal inboxes.
- Configure the **same MFA types** intended for testing; if production differs from staging, explicitly document the limitation.
- Give each account **distinct passwords/tokens**; never share them across concurrent jobs.
- Bind each account to verifiable **fixtures and privileges** (e.g., `order-a` owned solely by user A).
- Provide per-run reset/cleanup with bounded privileges and quotas.
- Tune lockouts/thresholds intentionally so tests do not corrupt login history.
- Never write **TOTP secrets, recovery codes, passkey private keys, access tokens, or session cookies** into lesson files or reports.

A **dedicated test tenant** is an important isolation layer, yet offers no protection if the staging app still calls **production payment, email, or message queues**. Control dependencies and egress too.

## 6. Choosing Test Methods by MFA Type

| MFA Type | Characteristics | Safe Lab/Staging Approach |
| --- | --- | --- |
| **TOTP** | Time-based codes from shared secret | Test account secret in vault, synced clocks, automated only with approval |
| **HOTP** | Counter-based codes | Avoid concurrent jobs sharing one account and desyncing counters; isolate accounts |
| **Email OTP** | Codes emailed to inbox | Use dedicated mail sink/test inbox; never email external recipients |
| **SMS OTP** | Codes sent via SMS gateway | Use sandbox/fake gateway and owned test numbers; avoid costs/real phones |
| **Push approval** | Device confirmation prompt | Assigned tester owns test device/account; coordinate manual interactive step |
| **WebAuthn / FIDO2 / passkey** | Key-based auth bound to authenticator and origin/RP ID | Use virtual authenticators in supported harnesses or test devices; never export real private keys |
| **Recovery code** | Emergency fallback, usually single-use | Test only on sandbox accounts, pre-issued/revoked per plan; never use to bypass production MFA |
| **Adaptive/step-up MFA** | Challenge triggered by risk, transaction, or behavior | Agree on policy branches to test and exact reproduction conditions |

**Passkeys can satisfy system MFA policies without showing two separate input screens.** Do not judge security solely by screen count. Understand the attestation/assertion method, user verification flags, and IdP policy.

### 6.1. TOTP: automating only when owning the lab secret

A test can use a **dedicated lab user's TOTP secret**, stored in a secret manager and provided to authorized runners. Never write secrets into source or artifacts. IdP and runner clocks must stay synced; if codes fail, separate **clock skew, expired code, policy changes, rate limits**, and code bugs.

Never share one TOTP secret across multiple accounts/tenants or parallel CI jobs if doing so breaks the test model. Avoid guessing or retrying OTP loops; approved scripts compute only **the valid code for that specific test account**.

### 6.2. Push and WebAuthn: do not force every step headless

For **push approval**, the device owner performs and logs approvals on schedule. For **WebAuthn**, browsers and authenticators enforce origin/RP ID/challenge bindings plus user presence or verification. These flows rarely replay reliably by simply copying cookies.

Without approved virtual authenticator infrastructure, options include:

- Executing a **human login step** to provision a short-lived test session for the scan, if policy permits and controls apply.
- Using a **stub/mock IdP in integration tests** to verify app session/claim/authorization handling—explicitly noting it **does not replace** real WebAuthn or IdP testing.
- Running scheduled end-to-end staging tests alongside staff holding the test devices.

Never spoof devices or exploit unapproved recovery paths just to clear challenges.

### 6.3. Do not skip failure-branch testing

Once valid login works, verify contract edge cases:

- Sessions that haven't finished MFA cannot reach resources requiring full auth.
- Canceled or timed-out MFA transitions cleanly back to unauthenticated.
- Disabled accounts cannot open new sessions.
- Step-up MFA on sensitive actions cannot be skipped merely because a normal session exists.
- Logout/session revocation affects the app and IdP as designed.

Run negative tests solely on synthetic accounts with capped attempts approved by the IdP owner—never run OTP guessing, password spraying, or push bombing.

## 7. Understanding SSO Flows to Pick the Right Test Points

### 7.1. OIDC/OAuth 2.0: application trusts the IdP

In standard **OpenID Connect**, the app redirects the browser to the **authorization endpoint**, authenticates at the IdP, receives an **authorization code** via a registered redirect URI, and exchanges it over an appropriate channel for tokens. For public clients, **PKCE** binds code issuance to the initiating client; **`state`** and **`nonce`** protections remain vital for their specific purposes.

~~~mermaid
sequenceDiagram
    actor U as Lab user
    participant B as Browser / test client
    participant R as Relying party (app)
    participant I as Test IdP
    U->>B: Open page requiring login
    B->>R: Request protected page
    R-->>B: Authorization request (state, PKCE...)
    B->>I: Navigate to IdP
    I->>U: Authenticate and MFA per policy
    U->>I: Complete lab challenge
    I-->>B: Redirect with authorization code
    B->>R: Callback redirect URI
    R->>I: Exchange code and validate result
    R-->>B: App session / authenticated page
~~~

**An authorization code is not an access token**, and **an ID token is not a generic token for calling APIs**. The app must validate each token and claim per role; architecture dictates token storage and session creation.

### 7.2. Parameters to record in an OIDC inventory

| Field | What to Know | Safety Principle |
| --- | --- | --- |
| **Issuer / discovery URL** | Which IdP issues tokens | Use only authorized test IdP/tenants |
| **Client ID** | Which app is registered with the IdP | Do not confuse client ID with client secret |
| **Redirect URI** | Endpoint receiving callbacks | URI must strictly match registered allowlist |
| **Scopes** | Requested permissions/claims | Request only scopes needed for tests |
| **Response type/flow** | Authorization code, PKCE, etc. | Verify the actual deployed flow |
| **`state`/`nonce`** | Protects and binds requests/responses per flow | Never reuse a static value across logins |
| **Claims/roles/groups** | Identity/authorization attributes | Verify policy mapping; never trust client-altered claims |
| **Token lifetime** | Expiry, refresh, revocation | Size scans accordingly; test session transitions |
| **JWKS/signature policy** | Keys and token validation | Verify issuer, audience, signature, and timestamps per contract |

**Do not aim ZAP active scans at IdP authorization/token endpoints** if out of scope. Have the browser **complete a valid login** to establish an app session while limiting active attacks to approved staging app endpoints.

### 7.3. SAML: metadata, assertions, and sessions

With **SAML SSO**, the app typically acts as **Service Provider (SP)** while the IdP issues **SAML Responses/Assertions** via bindings and endpoints like the **Assertion Consumer Service (ACS)**. Catalog these test details:

- **Entity ID** and test SP/IdP metadata.
- **ACS URL**, binding, certificate/signature settings.
- **Audience, Recipient, Destination, InResponseTo, Conditions**, and time bounds.
- Identity attributes, groups/roles, user and tenant mappings.
- **Single Logout (SLO)** if supported, along with practical limits.

Seeing a SAML response hit **ACS with HTTP 200/302** does not prove the assertion passed **signature, recipient, timestamp, request binding, and privilege validation**. Verify via final app session state and logs.

Never tamper with or replay real users' assertions/signatures in production. Negative tests such as invalid assertions, wrong audiences, or replays must use **lab IdP/SP fixtures** under agreement without real credentials.

## 8. Preparing the SSO Environment and Dependencies

~~~mermaid
flowchart TD
    A["Test owner + approved scope"] --> B["Staging application"]
    A --> C["Test IdP tenant"]
    C --> D["Test user / role / MFA enrollment"]
    B --> E["Synthetic database + fixtures"]
    B --> F["Fake email / payment / webhooks"]
    B --> G["Redacted logs + scan ID"]
    C --> H["Test policy/claims/redirects"]
    D --> I["Browser / ZAP / runner"]
    I --> B
~~~

**Initial setup checklist:**

1. Staging app and test IdP use managed **issuers, client registrations, ACS/redirect URIs, and test certs/keys**.
2. Browser/runner can reach required hosts with **valid TLS**. Never disable TLS checks by default.
3. Clocks and timezones are synchronized for **TOTP**, token expiry, SAML Conditions, and cookies.
4. App connects to fixture databases and fake integrations—**never pointing at production**.
5. IdP owner approved login counts, refreshes, MFA challenges, and rates.
6. Independent checks exist for **logged in**, **logged out**, **right role**, and **expired** without relying solely on UI visuals.
7. Test accounts are isolated; keys/secrets live in a **vault/CI secret store** with rotation/revocation.
8. Correlated logs exist across scanner, app, and IdP without exposing raw tokens, OTPs, cookies, or assertions.

Never copy production signing keys or client secrets into CI just to mirror production. Use dedicated **test keys and test clients** for security checks.

## 9. Mapping Login and Session States

Applications have more states than simply “logged in” and “logged out.” Minimum test model:

~~~mermaid
stateDiagram-v2
    [*] --> Anonymous
    Anonymous --> PrimaryAuth: Submit primary credentials
    PrimaryAuth --> MFARequired: Policy requires MFA
    PrimaryAuth --> Authenticated: Policy requires no extra factor
    MFARequired --> Authenticated: Test user completes MFA
    MFARequired --> Anonymous: Cancel / timeout / fail
    Authenticated --> StepUpRequired: Access sensitive action
    StepUpRequired --> Authenticated: Step-up succeeds
    Authenticated --> Expired: Idle/absolute timeout
    Authenticated --> Revoked: Logout / admin revoke
    Expired --> Anonymous
    Revoked --> Anonymous
~~~

| State | What Testers Must Observe | Pitfall to Avoid |
| --- | --- | --- |
| **Anonymous** | Protected resources deny or redirect to login | Assuming login page status 200 means logged in |
| **Primary authentication complete** | Policy may still demand MFA | Treating pre-MFA temp session as full session |
| **MFA challenge pending** | MFA-gated resources remain denied | Marking “authenticated” right after password form |
| **Authenticated** | Identity check returns expected account/role | Checking only post-redirect URL |
| **Step-up required** | Sensitive action demands fresh challenge | Running active scan while stuck at step-up prompt |
| **Expired/revoked** | API rejects old session | Scanner silently falling back to guest |
| **Wrong tenant/role** | Data/privileges mismatch intended account | Merging scan outputs across two roles |

The cornerstone of **authenticated DAST** is verifying context at **each phase/request batch**, not merely logging in once before starting the scanner.

## 10. Configuring OWASP ZAP for MFA/SSO Authentication

ZAP provides **Context**, **authentication**, **session management**, **Users**, **verification/login state**, and browser/script configurations varying by version and add-on. Check your actual installation's capabilities rather than claiming “ZAP handles all MFA/SSO automatically.”

### 10.1. Choosing a realistic strategy

| Strategy | Best Fit | Limitations |
| --- | --- | --- |
| **Manual login via proxied browser** | Human-bound MFA or complex flows | Session expires; cannot auto-reauth upon timeout |
| **Browser-based authentication** (if supported by version/add-on) | Forms + redirects automated in browser with test credentials | Push/WebAuthn MFA may still need interaction or special integration |
| **Tested scripted authentication** | Custom flows or lab IdP with official test APIs | Requires maintaining scripts, tokens, clocks, state without bypassing MFA |
| **Pre-provisioned short-lived test session** (by agreement) | Testing post-login APIs/authorization only | Does not exercise MFA login flow; requires expiry/revocation |
| **Stub IdP in integration tests** | Fast PR checks on app session/claims/authorization | Does not test full live IdP handshake |
| **Human-assisted staging flow** | Push/passkeys/hardware keys | Requires operator coordination; unsuitable for unattended runs |

**No single method fits every app.** Choose based on what you are verifying: the **login flow itself** or **APIs behind login**? When using pre-provisioned sessions, reports must state **auth flow itself: not exercised**.

### 10.2. Context scope

Restrict ZAP to approved **app hosts/paths**. Illustrative example:

~~~text
In-scope:
  https://app.staging.example.test/
  https://api.staging.example.test/

Identity flow (login only, no active scan):
  https://idp.staging.example.test/

Explicitly excluded from automated attacks:
  /api/payments/capture
  /api/orders/delete
  /api/notifications/send
  /admin/users/reset-mfa
~~~

This is a **scope specification**, not directly importable ZAP config. Audit every redirect target and secondary host—**never assume shared domains fall within scope**.

### 10.3. Binding an authenticated session to a test user

General workflow:

1. Launch a browser proxied through ZAP using a **clean test profile**.
2. Have the operator log in with the lab account and complete approved MFA.
3. Let ZAP capture post-callback app requests/responses; inspect cookies/tokens without putting values into reports.
4. Bind captured sessions into ZAP **Context/User/session management** per your version's controls.
5. Set or verify **authenticated** and **unauthenticated** indicators against real responses.
6. Before spidering or active scanning, call the session-check endpoint to confirm right account/role.
7. Watch for logout/expiry during and after scans; pause and re-auth per agreement if state changes.

**Forced User Mode** or ZAP user configs can help in specific setups, yet cannot revive expired sessions or solve MFA challenges automatically. Always verify which identity actually handled the requests.

## 11. Choosing Reliable “Logged-In” Indicators

### 11.1. Never rely solely on status 200

Apps may return **200** for both login and account pages, redirect to an IdP with **302**, or return JSON **200** saying “login required.” Compare options:

| Method | Advantage | Limitation |
| --- | --- | --- |
| Inspect post-redirect URL | Easy to capture | URL may point to error/consent or public pages |
| HTML regex | Detects login markers | UI/wording changes easily cause false signals |
| **/me** or **/session** API with test account | Confirms identity and role | Needs a reliable app-provided endpoint |
| Request fixture owned solely by user A | Verifies authN and some authZ | Requires clean fixtures/roles and zero side effects |
| Server/IdP logs tagged with scan ID | Authoritative source check | Needs log access and sensitive-data scrubbing |

### 11.2. Illustrative scenario

Suppose the lab app provides **GET /api/me**:

~~~http
GET /api/me HTTP/1.1
Host: api.staging.example.test
Cookie: session=<redacted-test-session>
Accept: application/json
~~~

Expected for user A:

~~~json
{
  "id": "lab-user-a",
  "tenant": "tenant-lab-a",
  "role": "USER",
  "mfaSatisfied": true
}
~~~

This is a **hypothetical lab response**, not a universal schema all apps provide. If the app lacks `mfaSatisfied` or hides MFA state from APIs, use evidence from the approved IdP/test policy flow; **never trust a client-modifiable claim**.

Required checks:

- **Anonymous:** denied per contract.
- **User A:** returns exact ID/tenant/role.
- **User B:** never returns A's ID or data.
- **Expired session:** API stops returning authenticated state.
- **MFA pending:** protected endpoints block access if policy requires completed MFA.

If ZAP reports session loss mid-scan, record a **coverage gap/partial scan**—never count login responses as tested business endpoints.

## 12. Preparing Cookies, Tokens, CSRF, and Browser State

### 12.1. Cookies and sessions

On login, the app may set a cookie:

~~~http
Set-Cookie: lab_session=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

For every test cookie, know:

- **Domain, Path:** which requests carry it?
- **Secure/HttpOnly/SameSite:** aligned with protocol and policy?
- **Idle/absolute timeouts:** when does the session expire, and is refresh available?
- **Session rotation:** does the session identifier rotate on login, MFA, or privilege elevation as designed?
- **Logout/revocation:** does the backend reject old cookies afterward?
- **Multiple subdomains:** does the browser attach the cookie to API hosts properly?

Never hardcode cookies in long-lived scripts or put raw `Cookie`/`Set-Cookie` headers in shared artifacts. Post-MFA cookies are **high-value credentials**—never circulate them as harmless test strings.

### 12.2. Access tokens, ID tokens, and refresh tokens

Never mix up token roles:

| Artifact | Typical Purpose | Test Handling |
| --- | --- | --- |
| **ID token** | OIDC authentication/identity info | Validate issuer, audience, nonce, and timestamps per flow |
| **Access token** | Access resources/APIs within scope | Keep secret, short-lived, right audience |
| **Refresh token** | Re-issue tokens when permitted | Restrict access, enforce rotation/revocation per policy |
| **Session cookie** | Maintain app session | Protect like credentials; verify scope/expiry |
| **CSRF token** | Protect actions subject to CSRF models | Fetch and submit per scenario; never reuse arbitrary values |

SPAs or mobile SDKs may send tokens in `Authorization` headers rather than cookies, while server-rendered apps rely on session cookies. The DAST harness must mirror **how real clients are authorized to use credentials**, never spraying tokens to unrelated hosts.

### 12.3. Problems with manually copying tokens/cookies

Copying one post-login cookie onto every request may briefly work in labs, yet:

1. Tokens/cookies expire and trigger false alerts.
2. Cookies may bind to sessions, devices, or context.
3. CSRF tokens may rotate per request/session.
4. Sensitive operations may trigger separate **step-up MFA**.
5. App/IdP logout invalidates the session.
6. Parallel scanning can rotate tokens or mutate session state.

If using pre-issued sessions by agreement, define **TTL, owner, re-issuance method, and validity checks**—never copy live production sessions.

## 13. When Are CSRF Tokens and Request State Needed?

For CSRF-protected forms or state-changing endpoints, a test client must obtain a **fresh valid token** before submitting. That is an application requirement, not an excuse to disable CSRF on staging. A sound test sequence:

1. Log in with the test session.
2. Visit the form or approved API to fetch the CSRF token.
3. Extract the token as real clients do.
4. Submit only approved operations.
5. Verify invalid/expired tokens fail against fixtures within retry caps.

**SSO `state`/`nonce`, CSRF tokens, and MFA challenges serve distinct goals.** A tool may have to manage all three simultaneously, and no universal “master code” replaces them.

If the objective is strictly **read-only discovery**, do not force through CSRF checks to run write requests. Classify endpoints by impact first.

## 14. Human-Assisted Manual Login for DAST

This approach fits best when **push MFA or WebAuthn** cannot be automated safely.

### 14.1. Sample runbook

1. **Preflight:** confirm test IdP, lab account, test MFA device, fixtures, scope, schedule, and owner.
2. Start ZAP and a clean **lab-profile** browser with proxy and TLS trust configured **per lab policy**.
3. Open the staging URL and confirm redirect to the right test IdP.
4. Complete login/MFA for the **test account itself**, avoiding unapproved recovery or temporary bypasses.
5. Hit the identity/role endpoint and confirm **ID, tenant, role, and MFA status** using permitted data.
6. Manually browse a few fixture reads and inspect ZAP history; exclude raw tokens from reports.
7. Bind context/user/session and login indicators, then verify additional test-user requests.
8. Run approved discovery/analysis within quotas while watching for expiration/lockouts.
9. If redirected back to login, **stop**, mark affected requests unauthenticated, and re-authenticate per agreement.
10. Teardown: log out/revoke credentials, clean fixtures, and store redacted evidence.

### 14.2. When is manual login insufficient?

- Scans outlast session TTL.
- Scheduled runs span multiple roles or tenants.
- The app frequently demands step-up MFA.
- IdP policies bind devices or re-challenge users.
- Complex token refresh and browser states are involved.

Coordinate with owners to use **supported browser-based automation**, **test identity infrastructure**, or **short post-login scan batches**. Never “solve” this by disabling MFA globally.

## 15. CI/CD Automation: Choosing the Right Fidelity

Split testing across **three layers**, each serving a distinct goal.

| Layer | Infrastructure | What It Tests | What It Cannot Conclude |
| --- | --- | --- | --- |
| **Unit/component** | Mock auth and claims in test code | Authorization logic, state transitions, validation | Real handshake with IdP/MFA |
| **Integration with mock IdP** | Test IdP with simulated keys/certs/policies | OIDC/SAML callbacks, claim mapping, app sessions | Production IdP config or real authenticator behavior |
| **Staging E2E with test IdP** | Test tenant, dedicated MFA accounts, real/virtual authenticators | In-scope SSO/MFA flows and post-login APIs | All production edge cases, device types, or out-of-scope policies |

Example pipeline stages:

| CI Stage | Task | Pass Condition |
| --- | --- | --- |
| **Build/test** | Unit tests for authorization with mock principals | User/tenant rules match fixtures |
| **SAST** | Semgrep, CodeQL on token/session/guard code | Scanners complete; findings triaged |
| **Integration auth** | Lab OIDC/SAML, state/nonce/callback/session checks | Assertions and negative cases pass |
| **Staging MFA smoke** | Lab user completes approved MFA | Identity/role endpoint confirms success |
| **Authenticated DAST** | ZAP scans approved app endpoints | Scope honored, auth stays valid, coverage reported |
| **Cleanup/revoke** | Invalidate test sessions, reset fixtures, check side effects | Zero leftover secrets/sessions past TTL |

### 15.1. CI jobs should not share one account indefinitely

Every job needs its own **run ID, test identity, and scoped privileges**. Under parallel runs:

- Provision **dedicated test accounts** or serialize runs where IdP/sessions hold exclusive state.
- Prevent job A from rotating sessions/secrets out from under job B.
- Never share a single TOTP counter/state across methods or jobs.
- Scope sessions and fixtures by job/tenant and clean up afterward.
- Set timeouts and alerts on anomalous login/MFA attempts.

### 15.2. Use test-only login shortcuts only when formally approved

Some organizations build a **test-only identity fixture** or session-issuing API for isolated environments. That is a **privileged test mechanism**, not a default way to “bypass MFA.” If used:

1. **Exists and runs strictly in isolated test environments** with strong network boundaries.
2. Approved by security and IdP/app owners.
3. Strong authentication between runner and issuer, full auditing, and short TTL.
4. Zero risk of shipping backdoors to production.
5. Session privileges bounded by fixtures and roles.
6. Reports explicitly note **MFA login path not exercised** in shortcut runs.

Testing app logic via a mock IdP differs from testing real MFA security; neither replaces the other.

## 16. Sample Test Plan Config (Not Directly Executable)

~~~yaml
# Illustrative internal test plan; not a ZAP Context or GitHub Actions file.
environment: isolated-staging
application:
  base_url: https://app.staging.example.test
  api_url: https://api.staging.example.test
identity:
  issuer: https://idp.staging.example.test
  protocol: oidc
  login_method: approved-browser-flow
  mfa:
    type: totp
    secret_source: ci-secret-store
    account: lab-user-a
    interactive_fallback_owner: identity-test-owner
users:
  - id: lab-user-a
    role: user
    tenant: tenant-lab-a
  - id: lab-user-b
    role: user
    tenant: tenant-lab-a
authorization_checks:
  identity_endpoint: GET /api/me
  anonymous_expected: denied
  cross_user_fixture: order-owned-by-a
scope:
  allowed:
    - GET /api/me
    - GET /api/orders/{orderId}
  active_scan_excluded:
    - POST /api/payments/capture
    - POST /api/notifications/send
    - DELETE /api/orders/{orderId}
controls:
  allow_production_accounts: false
  default_egress: deny
  redact_auth_headers: true
  fail_if_authentication_lost: true
  fail_if_required_scan_incomplete: true
~~~

This YAML is an **alignment template**, not an enforceable control by itself. Real protections must be implemented at the IdP, app, ZAP, runner, and network layers—writing `default_egress: deny` in a doc does not block traffic.

## 17. Pre-Scan Preflight Checklist

| Check | Required Evidence | If Failed |
| --- | --- | --- |
| **Right hostname/env** | Base URL, certificate, and staging target | Stop, do not scan |
| **Right IdP/tenant** | Test issuer/entity ID, client registration, metadata | Stop, notify owner |
| **Valid test accounts** | User/tenant/role and test MFA policy | Never swap in real accounts |
| **MFA factors ready** | Test authenticator/mail sink/vault, synced clocks | Defer auth checks; log blocker |
| **Accounts not locked** | Status from IdP admin/monitoring | Stop retries, remediate with approval |
| **Session identity check** | Test endpoint returns expected principal & tenant | Halt authenticated scan |
| **Fixtures & permissions** | Order A/B, role policy, resettable data | Skip authorization tests |
| **Zero external side effects** | Fake integrations, egress policies, isolated queues | Do not run crawlers/active scans |
| **Bounded ZAP scope** | Reviewed Context and exclusions | Stop until fixed |
| **Report redaction** | Tokens/cookies/secrets scrubbed, artifact ACLs set | Do not publish widely |
| **Stop criteria & on-call** | Scan ID, contact channel, quotas, rollback plan | Do not start scan |

Failing preflight does not mean a vulnerability exists; it means **test validity conditions were not met**. Record **BLOCKED/UNTESTED/SCAN FAILURE** as appropriate—never “PASS, 0 findings.”

## 18. Post-Login Business Branch Checks

Successful login only unlocks the attack surface. Test cases must verify role and tenant permissions:

| Case | Actor | Lab Operation | Expected Result |
| --- | --- | --- | --- |
| **Anonymous** | No session | `GET /api/me` | Denied per policy |
| **User A** | `lab-user-a` | `GET` order A | Returns fixture A data |
| **User B** | `lab-user-b` | `GET` order A | Does not leak A's private data |
| **Other tenant** | `lab-tenant-b` | `GET` order A | Does not leak `tenant-lab-a` data |
| **Admin-lab** | `lab-admin` | `GET` admin fixture data | Approved scope only |
| **MFA pending** | `lab-user-a` pre-MFA | `GET` MFA-required endpoint | Denied until MFA completes |
| **Expired session** | Past-TTL session | `GET /api/me` | Denied/reauth per policy |
| **Revoked session** | Logged-out/revoked session | `GET /api/me` | Cannot be reused |
| **Step-up required** | Regular session | Test action needing step-up | Re-authentication requested per policy |

**Do not check status codes alone.** APIs can return **200 with JSON errors**, GraphQL returns HTTP 200 with `errors`, WebSockets emit error events, and gRPC uses `grpc-status`. Verify **no unauthorized data returns**, zero unauthorized side effects occur, and user/tenant context holds.

## 19. Auth/Session Risks Requiring SAST + DAST Together

| Risk | What SAST Suggests | What DAST/Integration Verifies |
| --- | --- | --- |
| **Session fixation/rotation** | Where sessions are created/updated and cookie settings | Does session rotate on login/step-up per policy? |
| **Missing authorization** | Controller/service calls repository without guards | Can user B retrieve fixture A? |
| **Trusting client headers/claims** | Code reads `X-User-Id`, `X-Tenant-Id`, or roles from request | Can a client forge role/tenant without server checks? |
| **JWT/token validation** | Issuer, audience, signature, `exp`, `nbf`, `alg` checks in code | Do invalid lab tokens fail at the API properly? |
| **OAuth/OIDC callbacks** | `state`/`nonce`/PKCE and redirect URI handling | End-to-end login and negative cases in lab IdP |
| **SAML assertion checks** | Signature, Conditions, Audience, Recipient checks | Valid/invalid lab SAML fixtures handled cleanly? |
| **Session timeout/logout** | Expiry/revocation code and cache/session stores | Do old sessions truly lose access post-timeout/revoke? |
| **CSRF** | Middleware, token enforcement, route exemptions | Are tokenless writes from test browsers rejected per policy? |
| **MFA/step-up enforcement** | Guards, state machines, endpoint checks | Pre-MFA lab accounts blocked from protected ops |
| **Async security context** | Principal/tenant propagation via `@Async`, tasks, Reactor | No identity bleed or drop across async jobs |

**Semgrep/CodeQL** flag code patterns without seeing live IdP configs, gateway-injected cookies, or runtime sessions. **ZAP** sees runtime behavior without seeing every backend guard. Cross-check both alongside deployment configs rather than declaring security from zero alerts.

### 19.1. Triaging common false positives

- Scanner flags “unauthenticated exposure” on **200**, yet the body is a login page or JSON error.
- Scanner flags an unprotected endpoint that is intentionally **public** by policy.
- SAST flags missing controller guards when **interceptor/service/repository authorization** is verified.
- DAST sees user B's data because **cookie B was mixed in** or browser profiles were shared.
- Scanner claims logout failed while an **IdP SSO cookie remains valid** after the app session was revoked; separate **SP logout** from **global SSO logout** per contract.

Conversely, “no flaws found” can be a **false negative** if the scanner lost its session, missed the right tenant, stalled at MFA/consent, or fixtures skipped protected branches.

## 20. Collecting Evidence Without Leaking Credentials

Authenticated DAST reports need rich metadata without raw secret values.

| Field | Record | Never Record |
| --- | --- | --- |
| **Application** | Test host, build/commit, environment | Out-of-scope prod hosts if potentially sensitive |
| **IdP** | Test issuer/entity ID, policy version | Client secrets, signing private keys |
| **Accounts** | Lab identifier, role, tenant | Passwords, TOTP secrets, recovery codes |
| **MFA** | MFA type, completed/pending, timestamp | Live OTP codes or sensitive device screenshots |
| **Requests** | Method, path, parameter names, scan ID | Raw `Authorization` headers and cookies |
| **Responses** | Status, error shape, scrubbed fixture body | PII/tokens/sensitive claims |
| **Sessions** | Type and TTL, valid/expired status | Reusable session IDs |
| **Coverage** | Exercised operation × role × state | Total coverage claims when login failed |
| **Tool errors** | Auth failure, timeout, lockout, redirect loop | Hiding errors behind “0 findings” |

Use a **runner-generated correlation ID**—unrelated to any credential—to link logs across systems. HAR/ZAP history captures cookies, query tokens, and assertions; enforce **redaction and access control** before exporting artifacts.

## 21. When to Stop Instead of Forcing a “Green” Scan

| Condition | Right Action |
| --- | --- |
| Unexpected redirect to production IdP | Halt, notify owner, do not follow redirect |
| MFA push sent to non-test device | Halt, inspect enrollment, alert owner |
| Lab account locks out from repeated tries | Stop retries, contact IdP admin |
| ZAP keeps hitting login pages | Pause authenticated scan, fix session/indicators |
| Scanner triggers real email or payment endpoint | Halt, verify fake adapters and side effects |
| Test token leaks into public log/artifact | Revoke/rotate per incident plan, restrict access, redact |
| Cross-tenant test exposes real user data | Stop capture, preserve minimal controlled evidence, escalate incident |
| Missing approval to alter MFA policy | Do not edit IdP policy; log blocker |
| Staging diverges from production on key flow | Document limitation; propose approved alternative scope |

**Documenting a blocker is a valuable finding.** Reporting “unable to verify live IdP MFA without a test tenant” is far more credible than a “DAST pass” built on unmentioned shortcut sessions.

## 22. Integrating Login Checks into CI/CD

~~~mermaid
flowchart TD
    A["Commit / PR / scan plan"] --> B["Build + unit tests"]
    B --> C["SAST: Semgrep / CodeQL"]
    C --> D["Auth integration tests with lab IdP"]
    D --> E{"Staging preflight valid?"}
    E -->|No| F["BLOCKED / scan failure / notify owner"]
    E -->|Yes| G["Approved MFA/SSO login"]
    G --> H{"Identity/role match?"}
    H -->|No| F
    H -->|Yes| I["Scoped authenticated DAST"]
    I --> J["Check session loss and side effects"]
    J --> K["Triage + coverage + regression report"]
    K --> L["Policy gate"]
~~~

### 22.1. Result policy

| Status | Meaning |
| --- | --- |
| **PASS** | Required steps covered scope, right identity/role, assertions passed |
| **FAIL** | Test proved policy violation or gating finding |
| **BLOCKED** | Missing approval/IdP/MFA/test account prevented execution |
| **SCAN_FAILURE** | Technical failure prevented scanner completion |
| **PARTIAL** | Part of operations/roles scanned; rest lost session or was excluded |
| **UNTESTED** | Case lacks execution evidence despite existing in docs |
| **NEEDS_TRIAGE** | Scanner alert requires human verification |

Never convert **BLOCKED/SCAN_FAILURE/PARTIAL** into PASS merely because zero findings printed.

### 22.2. Two-tier gate

- **Automated per-PR tier:** SAST, unit tests, and integration authorization against stub IdPs; fail if scanners error or mandatory tests skip.
- **Scheduled/release staging tier:** end-to-end checks with real test IdPs and approved MFA; coordinate human participation for push/WebAuthn and annotate exact coverage bounds.

If a project uses test-IdP-issued shortcut sessions for authenticated DAST, label the run **`MFA login not exercised in this run`**. Policy may accept that trade-off, yet never claim it proves MFA cannot be bypassed.

## 23. Practical Exercise: Designing a Test Login Case

**Hypothetical scenario:** a lab store app exposes:

~~~text
GET  /api/me
GET  /api/orders/{orderId}
GET  /api/admin/audit
POST /api/orders/{orderId}/send-receipt
POST /api/payments/capture
~~~

The app uses OIDC SSO with a sandbox IdP. The team has test users A/B, `admin-lab`, and synthetic orders. MFA requires TOTP for users A/B and WebAuthn for `admin-lab`. Receipt-sending and payment-capture endpoints **must never run in automated crawlers**; fake adapters handle isolated tests.

### Exercise 1 — Draft the agreement

Specify:

1. Permitted app host, IdP host, and callback scope.
2. Operations allowed for automated scans vs. excluded.
3. Accounts/tenants and owners of MFA factors.
4. How tokens/secrets are issued, stored, expired, and revoked.
5. Fixtures, fake integrations, and network egress rules.
6. Quotas, schedules, and stop conditions.
7. Result approver and remediation owner.

### Exercise 2 — Prepare session for ZAP

1. In a test browser proxied through ZAP, open the lab app and complete valid OIDC/MFA login as user A.
2. Record exact **IdP host** and **app host**; exclude IdP from active scans.
3. Verify user A's ID/tenant/role via `GET /api/me`.
4. Read an order owned by A using test fixtures.
5. Expire/revoke the session per lab mechanism and verify `GET /api/me` no longer reports authenticated.
6. Document which steps automate cleanly and which need human action.

### Exercise 3 — Check permissions and MFA states

Define cases:

| Case | Login & Role | Safe Action | Expectation |
| --- | --- | --- | --- |
| C1 | Anonymous | `GET /api/me` | Denied |
| C2 | User A, MFA complete | `GET` order A | Succeeds |
| C3 | User B, MFA complete | `GET` order A | No A data returned |
| C4 | User A, session expired | `GET /api/me` | Denied/reauth |
| C5 | User A, MFA pending | `GET` order A if policy mandates MFA | Denied until MFA completes |
| C6 | Admin-lab, WebAuthn | `GET /api/admin/audit` fixture | Succeeds with lab admin role |
| C7 | Regular User A | `GET /api/admin/audit` | Denied |
| C8 | User A, MFA complete | `POST send-receipt` | **Exclude from crawler; isolated fake scenario only** |

**Execute only cases with valid state setup in the lab.** If **MFA pending** or **expired session** cannot be reproduced cleanly, mark untested rather than tampering with live tokens or hammering challenges.

### Exercise 4 — Combine SAST and DAST

- Run configured Semgrep/CodeQL for your lab stack to locate where **principals, sessions, tokens, roles, tenants**, and guards are read.
- Cross-reference C1–C7: which paths were tested via API vs. seen only in code?
- Document a hypothetical false positive: “API returned 200 yet body was login error,” showing why it isn't authenticated success.
- Add regression tests preventing **user B reading order A** or **expired sessions retaining access**.
- Propose a gate requiring preflight and identity checks while allowing documented blockers for interactive MFA.

### Acceptance report template

| Item | Evidence |
| --- | --- |
| **Approval** | Scope, app/IdP owners, permitted activities, limits |
| **Test identities** | Synthetic IDs, roles, tenants, MFA method, owners |
| **SSO flow** | Protocol, test IdP, redirects/ACS, identity check output |
| **ZAP scope** | Approved app endpoints; IdP excluded from active scan |
| **Session** | Valid, expired, revoked, step-up results if supported |
| **Authorization** | A/B fixtures and denied privilege-escalation checks |
| **Coverage** | Operation × role × login state matrix |
| **Safety** | No live payment/email calls, zero leaked secrets, cleanup verified |
| **Verdict** | `PASS`/`FAIL`/`BLOCKED`/`UNTESTED`, findings, and limits |

## 24. Common Confusions

| Confusion | Accurate Understanding |
| --- | --- |
| “Password accepted means fully logged in.” | MFA, consent, step-up, or pending state may remain incomplete. |
| “SSO means MFA is always on.” | SSO and MFA are distinct policies; MFA can vary by tenant/user/risk. |
| “ZAP got a cookie, so it tested MFA.” | The cookie proves an app session, not that the scanner exercised the MFA flow. |
| “HTTP 200 proves authenticated.” | Could be a login screen or JSON error; verify identity/role via endpoint. |
| “Test TOTP secrets can live in Git since it isn't prod.” | Still credentials; store in secret managers with TTL/revocation. |
| “Disable production MFA briefly to scan.” | Never create operational vulnerabilities to test; use approved test tenants/flows. |
| “Copied cookie got a passing scan, so all endpoints are tested.” | Session may expire, roles/tenants may be missing, and unauthorized paths unexercised. |
| “MFA prevents BOLA/IDOR.” | MFA verifies identity; per-object authorization must still be tested separately. |
| “Zero scanner alerts means SSO is secure.” | Missing test IdP, missing accounts, lost auth, missing rules, or scanner failure could explain it. |
| “Valid SAML/OIDC token means right role.” | Must validate token/assertion plus role, tenant, and audience mappings per policy. |
| “App logout always logs out of the IdP.” | Local SP logout and global SSO logout have distinct semantics by architecture. |

## 25. Self-Assessment Questions

**Q1.** Why shouldn't you active-scan a production IdP host merely because the staging app redirects logins there?

**Q2.** How can TOTP be automated in CI while respecting MFA policies?

**Q3.** With push MFA or physical WebAuthn keys, what should you do when no approved test authenticator exists?

**Q4.** A request to `/api/me` returns HTTP 200 with a login HTML body. Can the session be considered active?

**Q5.** User A completed MFA. Does that prove User A can view B's orders?

**Q6.** Why is handing ZAP a pre-provisioned session not equivalent to end-to-end MFA testing?

**Q7.** When a test account locks out or an MFA push goes to an unknown device, what is the right action?

**Q8.** Which items must always be redacted when storing HARs/ZAP history?

**Q9.** How does the distinction among **ID tokens**, **access tokens**, and **session cookies** impact test clients?

**Q10.** If a scanner loses its session mid-scan and reports 0 alerts afterward, what must the coverage report say?

**Q11.** Why test both **app sessions** and **IdP SSO sessions** when evaluating logout?

**Q12.** Can a team testing SSO only via a mock IdP in PRs declare “production MFA tested”?

### Suggested Answers

1. App test approval does not authorize testing another party's IdP; use dedicated test IdPs/tenants with clear request limits.
2. Use only **test-account** secrets stored in a secret manager, approved by the IdP owner, with bounded attempts and zero secret/code logging.
3. Coordinate staging runs with device owners, use approved virtual authenticators, or mark **blocked/untested**—never bypass production controls.
4. No. Verify identity/role via an appropriate endpoint and payload content, not status alone.
5. No. MFA is authentication; object-level authorization requires separate A/B fixture checks.
6. Pre-authenticated sessions skip handshake/MFA steps in that run; claim coverage only for post-login APIs.
7. Halt retries/scans, notify the owner, and inspect enrollment/policy rather than triggering more challenges.
8. Passwords, TOTP/recovery codes, session cookies, `Authorization` headers, sensitive access/refresh/ID tokens, SAML assertions with claims, and PII.
9. Each serves a different purpose, audience, and lifetime; never interchange them or send them to unrelated hosts.
10. Record **partial/scan failure/coverage gap** and list untested endpoints rather than marking “pass.”
11. Local logout may clear the app session while the IdP retains an SSO session able to mint a new one; verify expected behavior per layer.
12. No. Mock IdPs cover only partial app logic; real MFA flows require approved end-to-end testing.

**Key Takeaway:** To let DAST inspect **MFA/SSO** applications reliably, follow **scope agreement → test tenants/accounts & MFA factors → IdP/redirect/session config → policy-compliant login → identity/role verification → scoped app scanning → expiry/side-effect monitoring → coverage reporting & cleanup**. **Semgrep/CodeQL** supplement with source checks of sessions and authorization, while **ZAP** checks runtime behavior once a valid test session is active. Never trade security or bypass production MFA just for a “green” scan report.
