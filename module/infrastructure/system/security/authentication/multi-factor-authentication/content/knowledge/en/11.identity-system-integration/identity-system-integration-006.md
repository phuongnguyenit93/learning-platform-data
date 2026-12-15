# Choosing Where to Perform Step-Up Authentication Between Application and IdP

An employee has signed in to an internal portal using Single Sign-On (**SSO**). When merely viewing their work schedule, the current session may suffice. Yet when they attempt to **add an administrator, swap MFA factors, or download confidential data**, the application must require **step-up authentication**. An architectural question emerges: **should the application prompt for and verify the strong factor itself, or delegate that to the Identity Provider (IdP)?**

No single answer fits every system. Putting all step-up at the IdP unifies identities, methods, and policies, yet the IdP may **lack awareness of specific business transactions**. Putting step-up inside the application authenticates right where data and sensitive actions reside, yet tends to create **duplicate key enrollment, account recovery, and separate auditing systems**. A hybrid model can balance both sides, provided responsibilities are clearly delineated.

This lesson belongs to the **Identity System Integration** chapter within general **multi-factor authentication (MFA) security** knowledge, independent of programming language, framework, or vendor. The focus is on **deciding where step-up occurs**, how evidence is conveyed and verified across IdP–application–API, trust boundaries, and test cases.

> **Core principle:** **The application owns the business decision of “what assurance this action requires”; the IdP can own authenticating the user to achieve that assurance; the application must still verify the evidence and check permissions for the action.** Never shift authorization responsibility to the IdP merely because the IdP performed MFA.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish the roles of **IdP, Relying Party (RP), Service Provider (SP), Authorization Server (AS), and Resource Server (RS)** during step-up authentication.
- Compare three options: **IdP-centric**, **application-local**, and **hybrid step-up**.
- Choose an option based on **resource sensitivity, assurance level, user experience, SSO scope, devices, regulatory rules, and integration capabilities**.
- Understand the difference between **requesting step-up** and **evidence that step-up actually succeeded**.
- Properly apply `max_age`, `auth_time`, `acr`, and `amr` in OpenID Connect, as well as how RFC 9470 lets APIs demand stronger authentication.
- Identify responsibilities for verifying assertions/tokens, identity mapping, session lifecycles, and permission checks at the application.
- Handle cases where the IdP lacks the required method, users span multiple IdPs, apps contain sensitive transactions, legacy systems exist, or accounts were revoked.
- Build a **trust contract**, policy matrix, test plan, and operational checklist.

## 2. Map of Participating Parties

A federated step-up flow typically involves these roles:

| Role | Primary Job | Should Not Automatically Assume |
| --- | --- | --- |
| **IdP / Credential Service Provider** | Authenticates identity, manages authenticators, issues authentication assertions | Per-operation business authorization inside every application |
| **RP / relying application** | Creates app sessions, verifies IdP evidence, enforces access policy | Trusting unverified client-supplied assertions |
| **SP in SAML** | Application consuming SAML assertions from the IdP | Treating a newly issued assertion as fresh MFA |
| **AS in OAuth/OIDC** | Issues tokens via authorization flows; often co-located with IdP, though not required | Knowing sensitivity of every API endpoint on its own |
| **RS / API** | Protects resources, verifies access tokens and operation assurance requirements | Treating a valid access token as blanket authorization for any action |
| **User and authenticator** | Provides factors/evidence during authentication ceremonies | Self-reporting to the server that MFA tier was achieved |
| **Operations / help desk** | Assists with enrollment, recovery, revocation, and incident response | Bypassing step-up policy without strict controls |

**NIST SP 800-63C-4** describes federation as a mechanism where an IdP provides authentication assertions to separately administered RPs. An RP establishes a session only after processing a **valid assertion from an expected IdP** and linking the right user account. That does not eliminate the RP's access-control duties.

### Terminology note

In OIDC, many deployments combine the **IdP** and **OAuth Authorization Server** into one platform. In real systems, these functions may be separated. When diagramming architectures, label the exact role each component performs rather than relying solely on product names.

## 3. Step-Up Involves Three Distinct Decisions

A system must separate three questions:

1. **Who decides higher assurance is required?** Usually the component that understands the resource/action: the application or API.
2. **Who verifies the additional or stronger factor?** The IdP, the application, or a dedicated delegated verification service.
3. **Who checks the outcome and authorizes the operation?** The component controlling the resource: the application/API, regardless of where authentication ran.

For example: an admin app decides `CHANGE_ADMIN_ROLE` requires **sufficiently fresh phishing-resistant authentication**. The IdP can demand WebAuthn with User Verification (UV) and emit evidence of level and timestamp. The app must still verify that evidence, check whether the user holds admin-granting permissions, and execute **only that exact requested action**.

**Step-up is not authorization.** A user who just passed strong MFA may still lack permission to view data, transfer funds, or change policies.

## 4. Three Deployment Models

| Model | Where Factor Is Verified | Who Decides Required Level? | Advantages | Key Limitations |
| --- | --- | --- | --- | --- |
| **A. Centralized at IdP** | IdP reauthenticates using IdP-managed authenticators | RP/API requests; IdP enforces per contract | Single place for factors, recovery, auditing, and strong methods | RP must trust and parse claims accurately; IdP may lack transaction context |
| **B. At the application** | App verifies an app-managed factor/credential | Application | Deep business awareness; binds step-up closely to operations | Duplicates key stores, enrollment, recovery; harder to govern consistently |
| **C. Hybrid** | IdP verifies identity/assurance; app confirms transaction or adds local controls | Application/API and IdP per divided duties | Preserves centralized MFA while adding business-specific binding | More complex; easy to confuse “authenticated” with “approved transaction” |

**Sensible default for many organizations:** let the **IdP perform user authentication** when it meets required assurance, while the application owns **deciding when step-up is needed, verifying results, and enforcing authorization**. Use app-local step-up only for specific needs where the app can fully secure the credential lifecycle.

This is an **architectural principle**, not a mandatory rule for every product or environment.

## 5. Trust Boundary Diagram

```mermaid
flowchart LR
    U["User"] --> APP["Application / RP"]
    APP --> API["API / Resource Server"]
    APP <-->|"OIDC / SAML"| IDP["IdP / Authorization Server"]
    IDP <-->|"WebAuthn, OTP, push..."| AUTH["IdP Authenticator"]
    APP <-->|"If local step-up chosen"| LOCAL["App-specific authenticator"]
    API -->|"Decision: step-up needed"| APP
    APP -->|"Action policy + transaction"| RULE["Permissions, transaction, logs"]
    API --> RULE
```

**Boundary 1 – RP ↔ IdP:** RP must verify issuer, signature, audience, expiration, and authentication context; never trust unverified responses.

**Boundary 2 – RP ↔ API:** API must verify tokens/sessions authorized for its own resources; if the API has dedicated assurance rules, the UI must never unilaterally assert compliance.

**Boundary 3 – RP ↔ local authenticator:** if choosing local step-up, the application assumes full responsibility for key/seed storage, enrollment, recovery, revocation, and auditing.

**Boundary 4 – IdP ↔ authenticator:** IdP is responsible for checking methods, factor policies, and emitting accurate outcome assertions.

**Boundary 5 – user ↔ transaction content:** authenticating identity does not automatically prove the user saw and approved every business data field.

## 6. Criteria for Choosing Where Step-Up Happens

Ask based on **assets, assurance demands, and technical capabilities**, not mere integration convenience.

| Criterion | Usually Favors IdP | Usually Needs App / Hybrid |
| --- | --- | --- |
| Many apps share employees and policies | IdP unifies credentials, MFA, recovery | App still enforces business-level permissions |
| Admin accounts need FIDO2/WebAuthn | IdP if it enforces requirements, UV, and policy | Local only if centralized cannot satisfy with clear justification |
| Assurance of **MFA recency** | IdP emits trustworthy reauthentication evidence | App must check freshness per action |
| Action needs signing/approving **transaction content** | IdP helps authenticate the user | App/transaction system owns snapshot and content approval |
| API serves multiple clients, including headless | AS/IdP offers interactive step-up when appropriate | RS must still demand assurance and block weak tokens |
| Users span multiple different IdPs | IdP if shared assurance contract exists | RP needs mapping and handling for non-compliant IdPs |
| Credential lifecycle and recovery | Centralized IdP management is simpler | Local increases governance risk and demands separate workflows |
| Legacy app lacking federation support | Can use access gateway to enforce MFA | Must prove no direct bypass paths exist |
| Regulatory rules on non-exportable keys, biometrics | IdP if it supplies needed device proofs and policy | May need specialized components + legal review |
| Availability during IdP outages | Centralization increases shared dependency | Hybrid/break-glass can help, but must never become a standing bypass |

**Never choose local step-up merely because “the app already has an OTP input screen”.** A local authentication system introduces a **whole new security lifecycle**, not just a UI form.

## 7. Model A – Centralized Step-Up at the IdP

### Typical flow

1. User logs into the app via the IdP and receives an RP session.
2. User requests a sensitive action; **RP/API evaluates policy** and finds the current session lacks strength or is too stale.
3. RP creates a **dedicated step-up request** bound to account, session, purpose, and required assurance.
4. RP redirects the user to the **trusted IdP**, requesting the appropriate level/method and freshness.
5. IdP performs reauthentication—e.g., passkey with UV.
6. IdP issues a protocol token/assertion.
7. RP verifies the token/assertion, **actual assurance level, and authentication timestamp**, matching against the pending request.
8. RP/API checks permissions, session state, and transaction; only then permits the action.

```mermaid
sequenceDiagram
    participant U as User
    participant RP as Application / RP
    participant IDP as IdP
    participant API as API / RS
    U->>RP: Request admin role change
    RP->>API: Request action
    API-->>RP: Insufficient auth level / freshness
    RP->>IDP: Request step-up per policy
    IDP->>U: Reauthenticate with appropriate method
    U-->>IDP: Complete
    IDP-->>RP: Token / assertion
    RP->>RP: Verify identity, level, timestamp, request
    RP->>API: Retry action with compliant evidence
    API->>API: Verify token, policy, and permissions
    API-->>RP: Success / denial
```

### Conditions for this model to be safe

- **IdP supports** the exact required method and assurance tier, not just a generic “MFA enabled” flag.
- RP and IdP maintain a **semantic contract** for auth timestamps, assurance classes, and methods.
- RP does not assume **returning from the IdP** suffices; it inspects assertion contents.
- API does not rely on UI alone; it validates tokens and policy at the endpoint.
- Handle **failed step-up** and user cancellation cleanly.
- Manage session/token lifecycles, logout, recovery, factor changes, and monitoring.

### When to prefer

Best suited for ecosystems with **many applications sharing identities**, needing uniform MFA, and backed by an IdP capable of emitting trustworthy authentication evidence. The clearest benefit is avoiding duplicating key storage, enrollment, and recovery across every app.

## 8. Model B – Step-Up Performed at the Application

An application may use SSO for **initial sign-in**, while keeping a dedicated mechanism for an ultra-sensitive action—such as a **WebAuthn credential bound directly to the app's own RP ID**.

### Typical flow

1. User enters the app with a verified SSO session.
2. App determines additional assurance is required.
3. App creates a dedicated challenge for a **credential registered directly with the RP**, bound to account/session/purpose.
4. Authenticator produces evidence, e.g., a WebAuthn assertion for the **app's RP ID**.
5. App verifies signature, challenge, origin/RP ID, UP/UV, credential ownership, and active status.
6. App records a **local step-up grant** with appropriate scope/expiry, then checks permissions and executes.

### Advantages

- Full control over assurance requirements for specialized actions.
- Can execute verification right next to **business decision points**, regardless of IdP action visibility.
- Can support **content confirmation** flows via dedicated trusted mechanisms when designed appropriately.

### Security costs to accept

- **Credential enrollment:** who may add keys, and is reauthentication required beforehand?
- **Recovery:** when a user loses a local key, who can reset it, and are weak fallbacks prevented?
- **Revocation:** how does the RP delete credentials, handle active sessions/grants, and send alerts?
- **Identity separation:** local accounts must map accurately to the IdP's federated subject.
- **Visibility:** the IdP may not know the app locally reauthenticated; other apps **must not inherit** that event.
- **Compliance and accessibility:** do local methods satisfy device, privacy, and backup requirements?

**Never reuse passwords/OTPs from another system without authorization.** If an app stores TOTP seeds or WebAuthn keys itself, it must operate as a **fully accountable verifier** for those credentials.

## 9. Model C – Hybrid: IdP Authenticates, Application Binds Business Context

Hybrid works well when:

- The IdP supplies **strong MFA** and sufficiently fresh reauthentication.
- The app must **approve an exact transaction** or apply specialized limits/permissions.
- You want to avoid building a separate app passkey/MFA store just to re-prove identity.

**Recommended flow:**

1. App creates the transaction in **PENDING** state with an ID and critical data snapshot/version.
2. App determines required MFA level and freshness; if unmet, requests step-up at the IdP.
3. IdP authenticates and returns policy-compliant evidence.
4. App verifies evidence matches the right account/session/request and freshness.
5. App displays **trustworthy transaction content** for user confirmation.
6. When business rules require proof the user approved exact content, the app applies an **appropriate confirmation/signing mechanism** rather than treating an MFA login as a content signature.
7. Before execution, app re-checks **transaction ID/version/snapshot**, permissions, and state; executes once.

**Boundary to remember:** WebAuthn at the IdP typically produces evidence for the **IdP's RP ID**, not a signature made by the authenticator over the entire application transaction payload. Putting a transaction ID into an RP note **does not create transaction signing**. Design a dedicated mechanism if content integrity on a trusted channel is required.

## 10. Trust Contract Between IdP and Application

To delegate step-up to the IdP, both sides must agree on **precisely defined assurance levels**.

| Contract Item | Must Clarify |
| --- | --- |
| **Identity source** | Which issuers are trusted and how subjects link to RP accounts |
| **Authentication level** | Which `acr`/class maps to MFA, phishing resistance, UV, managed device |
| **Methods** | Meanings of `amr` values across password/TOTP/passkey/push |
| **Timestamps** | When the IdP updates `auth_time` or step-up time; whether silent SSO updates it |
| **Reauthentication** | How the IdP handles `max_age`/`prompt` or SAML requests |
| **Unmet requests** | Return an error or emit a lower-level proof; how the RP handles it |
| **Keys/signing & validation** | JWKS/certificate management, lifetimes, issuer, audience, replay |
| **Lifecycle** | Logout, revocation, factor changes, recovery, incident notifications |
| **Multi-app/multi-IdP** | Whether assurance tiers and mappings stay consistent across IdPs |
| **Monitoring and audit** | Who retains event logs, who investigates bypasses or incidents |

### Why a claim like `acr=high` is not enough

`high` emitted by one IdP might mean “OTP used”, while another IdP uses it for “FIDO2 key with UV”. **Claim names do not self-certify assurance.** The RP must rely on the IdP's **contractual definition and enforcement**, never arbitrary string comparisons.

**AAL and FAL differ:** **AAL** concerns authentication assurance; **FAL** concerns federation protocol and assertion assurance. A strong federation protocol does not turn a weak factor into strong MFA, and strong MFA cannot fix broken assertion validation at the RP.

## 11. OpenID Connect: How Applications Request Level and Freshness

OpenID Connect (OIDC) provides parameters/claims for RPs to communicate authentication requirements to the IdP:

| Element | Meaning | Step-Up Caveat |
| --- | --- | --- |
| `acr_values` | List of Authentication Context Class Reference values desired from IdP | Requires contract on meaning and enforcement |
| `max_age` | Maximum allowable age of authentication event in seconds | When used, ID Token must include `auth_time` per OIDC Core |
| `prompt=login` | Requests IdP to prompt user to log in again | **Does not automatically enforce a specific MFA level** |
| `auth_time` | Time when IdP authenticated the user | **Not** when the token was minted |
| `acr` | Authentication context class IdP reports was achieved | RP must compare against agreed mapping |
| `amr` | Methods used, if emitted | Not sufficient alone to prove UV/phishing resistance |
| `iat` | Time ID Token was issued | **Never substitute for `auth_time`** |
| `nonce` and `state` | Bind request/response and prevent certain forgery/replay flows | Do not express assurance level policy |

**Example:** an RP wants recent authentication within a policy threshold using a strong method. It sends `max_age` alongside contractual `acr_values`. When the user returns, the RP **must not treat a successful redirect alone** as enough; it must validate the ID Token/session and corresponding assurance data.

### Distinguishing request from outcome

**The RP requesting** `acr_values=urn:example:phishing-resistant` is a **protocol preference**. It **does not prove** the IdP achieved that tier. The RP must verify the actual returned `acr` against policy. The IdP may be unable to satisfy the request; the system must handle failures or lower levels safely.

**Using `max_age=0`** requests immediate reauthentication per OIDC semantics; however, if policy demands phishing-resistant MFA, you must still request/verify the appropriate assurance tier rather than merely forcing password re-entry.

Reference: [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html).

## 12. OAuth APIs: RFC 9470 Lets Resource Servers Demand Step-Up

A frontend app may not know every API endpoint's policy upfront. The **Resource Server (RS)** knows when an endpoint demands stronger authentication. RFC 9470 provides a standard way for an RS to respond that the **current access token lacks sufficient user authentication strength or freshness**.

### Conceptual flow

1. Client sends an access token to the API.
2. API validates the token and sees **associated authentication assurance is insufficient**.
3. API returns **HTTP 401** with a `WWW-Authenticate` challenge citing `insufficient_user_authentication`, plus `acr_values` and/or `max_age`.
4. Client initiates a new authorization request to the Authorization Server/IdP as requested.
5. IdP performs appropriate user authentication and issues a new access token carrying or referencing the **corresponding auth context**.
6. Client retries the API; **the API independently checks** the new access token and current policy before returning resources.

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="insufficient_user_authentication",
  acr_values="urn:example:assurance:phishing-resistant",
  max_age="300"
```

**This is an illustrative syntax example following RFC 9470**, where `urn:example:...` is a hypothetical value and `300` seconds is an app policy example, **not a mandatory standard timeout**.

### Four key points

- **401 requesting step-up** differs from **403 denied for missing permissions**: completing step-up never grants permissions an account lacks.
- **RS must re-enforce** assurance, freshness, and permissions on the new token, never trusting a client claim that it “did step-up”.
- **Access tokens** must carry or reference auth context that the RS can reliably evaluate; never pass an RP's ID Token as an API access token.
- For **non-interactive clients** (service-to-service), demanding OIDC user step-up is inappropriate. Use dedicated workload authentication/authorization policies.

RFC: [OAuth 2.0 Step Up Authentication Challenge Protocol – RFC 9470](https://www.rfc-editor.org/rfc/rfc9470.html).

## 13. SAML: Requesting Reauthentication and Assurance Levels

In SAML 2.0 applications, the SP can send an **AuthnRequest** asking the IdP to reauthenticate:

- `ForceAuthn="true"`: requests direct reauthentication per SAML semantics instead of reusing an earlier session.
- `RequestedAuthnContext`: states the authentication context class the SP wants the IdP to satisfy, if supported.
- `AuthnInstant` in `AuthnStatement`: timestamp asserted by the IdP for the authentication event.
- `AuthnContextClassRef`: authentication context class reported as used.
- `InResponseTo`: links the assertion to the SP's issued request per applicable profile.

**Do not confuse `ForceAuthn=true` with “guaranteed MFA”.** The IdP might reauthenticate weakly without matching policy/context. The SP must verify **timestamp, AuthnContext, and assertion trust conditions**.

The SP must also verify signature, issuer, audience, recipient/destination, time conditions, subject, and request correlation. **A new assertion is not automatically a new MFA event.**

Reference: [OASIS SAML 2.0](https://www.oasis-open.org/standard/saml/).

## 14. Both Assurance Level and Freshness Must Be Met

Verify two independent axes:

1. **Strength / assurance:** did the method and ceremony reach the required tier?
2. **Freshness / recency:** did that tier occur close enough to the operation?

| Scenario | Assurance Level | Freshness | Decision |
| --- | --- | --- | --- |
| Phishing-resistant passkey UV just used | Met | Met | May proceed if permissions, session, and purpose match |
| Passkey UV from this morning; action requires recent auth | Met | **Not met** | Require reauthentication |
| Password just entered when policy requires FIDO2 | **Not met** | Met | Step-up using compliant method |
| Fresh token minted from old IdP session | No change proven | Cannot infer from `iat` | Verify `auth_time`/context |
| OIDC `acr` lacks IdP commitment on meaning | Insufficient evidence | May have timestamp | Do not grant high privilege |
| Strong passkey at IdP, yet local credential revoked | IdP may pass | May pass | Must still verify local/action status |

**Windows like 5 or 15 minutes in examples are not universal standards.** Applications pick thresholds based on risk classification, assurance requirements, and applicable regulations. Avoid “indefinitely reusing a single step-up event” merely because tokens keep refreshing.

## 15. IdP Session, App Session, and API Session Are Not the Same

After SSO login:

- **IdP** holds its own session supporting future redirects.
- **RP** holds its own session cookie or session token.
- **API** accepts access tokens with separate lifetimes and scopes.
- **Local step-up grant** (if any) is separate evidence, potentially valid only for a narrow window and purpose.

### Pitfalls to avoid

**Pitfall A – Treating Silent SSO as reauthentication.** IdP mints a new assertion from an old session; RP checks token issuance time instead of `auth_time`.

**Pitfall B – IdP logs out while RP stays open.** Without coordinated logout/revocation, app sessions persist. RP needs proper timeouts and revocation.

**Pitfall C – Local step-up at App A treated as assurance for App B.** Without proper delegation/trust mechanisms, B must not inherit evidence verified solely by A.

**Pitfall D – Access token stays valid after permissions are revoked.** APIs need permission/state evaluation policies and mechanisms to shrink revocation windows.

**Pitfall E – Step-up grant survives password reset, lost key, or recovery.** Define which events invalidate prior grants.

**Principle:** every session/token-managing component must understand which authentication source it trusts and **when that trust ends**.

## 16. Consistency Across Multiple IdPs

An application may accept logins from an **enterprise IdP, partner IdP, and external platform**. Identical `acr` names need not share identical meanings.

For example:

- IdP A uses `strong` for passkeys with UV.
- IdP B uses `strong` for password + SMS.
- IdP C omits `acr` and emits custom `amr` values.

If the app accepts all three solely on the string `strong`, phishing-resistant policy suffers a **downgrade**.

### How to design

- Build **per-issuer assurance mappings**.
- Trust only registered issuers with valid keys/signatures.
- Map `issuer + subject` to internal accounts stably; never rely solely on mutable emails.
- Define fallback behavior when an IdP **lacks sufficient evidence**: switch to an approved flow, approved local step-up, or deny.
- Prevent users from **switching IdPs mid-step-up** to dodge policy without proper account-linking checks.
- Review mappings whenever an IdP upgrades, alters MFA methods, or redefines claim meanings.

**Not every IdP supports step-up using the same protocols/claims.** Verify through contracts and testing, never assuming from a vendor marketing bullet saying “MFA”.

## 17. Identity Linking: Stepping Up Whom?

In federation, **authenticating at the IdP** is insufficient if the RP links the wrong account.

Verify:

1. **Expected issuer** and subject identifier from a valid assertion.
2. Link between federated identifier and **RP account** was created/verified per policy.
3. Account is active, unlocked, and authorized for the resource.
4. Step-up request binds to the exact **RP account/session**, preventing client-side account swaps on callback.
5. When users have multiple identities/tenants, assurance and permissions apply to the **exact tenant/context**.
6. Re-linking accounts must be treated as a **sensitive, audited security event**.

**Bug example:** User B authenticates cleanly at the IdP, yet the app matches a duplicate/alias email and attaches B's result to Admin Account A. Despite strong IdP MFA, the RP grants unauthorized privileges.

**Solution:** use trusted mappings built on governed federated identifiers, never self-asserted profile attributes or contextually unverified email addresses.

## 18. Resource Decides, Application Coordinates, IdP Authenticates

In multi-tier architectures, the **API/Resource Server often knows the true risk**. A UI page titled “View Profile” might call an API returning far more sensitive records than expected.

### Illustrative responsibility matrix

| Task | IdP / AS | Application / RP | API / RS |
| --- | --- | --- | --- |
| Define supported assurance tiers | **Owns description/enforcement** | Aligns with business risk | Knows tier needed per endpoint |
| Evaluate step-up need | Executes requested tier | Initiates/orchestrates UX | **Mandatory enforcement at resource** |
| Verify authenticator | **Yes**, if IdP-centric | **Yes**, if local | Typically trusts token/contract evidence |
| Issue assertion/access token | **Yes** | Receives and validates | Receives and validates token |
| Verify `acr/auth_time` or equivalent | Emits accurately | **Yes** | **Yes**, if policy depends on it |
| Resource authorization | Lacks full app policy visibility | Action-level checks | **Endpoint-level checks** |
| Approve transaction content | Not by default | **Yes**, if business requires | Re-verifies transaction before execution |
| Revoke local grants/sessions | Revokes IdP session | Revokes RP session | Invalidates token/grant per policy |

**Never skip API checks because the UI disabled a button.** Clients can be modified or APIs invoked directly. The API itself must protect the resource.

## 19. When the IdP Cannot Meet the Required Step-Up Level

This commonly happens when:

- The IdP supports only SMS/TOTP while the operation requires **phishing-resistant MFA**.
- The IdP omits reliable `auth_time`, failing to distinguish stale sessions from reauthentication.
- The IdP does not emit contractual `acr`/assurance or guarantee UV.
- The user lacks a compliant authenticator.
- A partner IdP ignores `max_age` or refuses RP requests for stronger levels.

### Options in priority order

1. **Upgrade IdP capabilities** or configure appropriate strong-method policies.
2. Offer an **equivalent compliant method** supported by the IdP.
3. With clear justification, use fully protected **local step-up** bound to account/session with proper enrollment/recovery.
4. **Restrict resource/action scope** until the user satisfies the needed assurance.
5. **Deny the action** when requirements cannot be met and risk remains unacceptable.

**Never silently substitute a weaker factor** while keeping a “strong MFA” label. If exceptions exist under policy, every exception needs an owner, expiration, compensating controls, and valid authority; exceptions **never convert a weak flow into compliant AAL**.

## 20. Business Transactions: The IdP Does Not Own What Is Being Approved

An IdP may know “the user just completed strong authentication”, without necessarily knowing:

- The recipient of a wire transfer.
- Amount, currency, or source account.
- Which admin privileges are granted to whom.
- Which dataset is being exported.
- Which version of content was displayed on screen.

Therefore, **transaction content approval** usually must be protected at the **application or business system** where data is managed.

### Safe workflow

1. App locks in **transaction ID/version/snapshot** of critical fields.
2. Requests appropriate step-up at the IdP if current assurance/freshness is insufficient.
3. Upon return, RP verifies **assurance, freshness, and account/session**.
4. User confirms transaction details over a risk-appropriate channel/UI.
5. If **content signing** is required, design a dedicated signing/confirmation mechanism with commensurate trust.
6. Immediately prior to execution, API verifies the transaction **is unchanged**, permissions hold, and approval is unexpired/unused.
7. Execute once and audit securely.

**Never equate “WebAuthn UV at the IdP” with “the user signed transaction contents at the RP”.** Evaluate **authentication**, **transaction authorization**, and **data integrity** separately.

## 21. Risks When Step-Up Happens at the App Without SSO Knowing

If an app verifies a local key directly, the IdP SSO session may remain at a low authentication tier.

Consequences:

- Other applications **must not assume** the user achieved high assurance.
- The IdP **must not emit high `acr`** based on an unverified or unauthorized local signal.
- Logging out or revoking local credentials must affect the **local grant**; the IdP may need a separate signal if integration policy specifies it.
- Security teams must correlate **IdP and RP** logs during investigations.
- When help desk resets local factors, **governance contracts must specify** who verifies identity and performs revocation.

**How to limit complexity:** confine local step-up to a narrow set of actions with a clear owner and dedicated policy. Never turn it into a shadow identity system replacing the IdP without proper governance.

## 22. Threat Model: Where Can Step-Up Fail?

| ID | Threat | Common Design Flaw | Control |
| --- | --- | --- | --- |
| T01 | **Assurance downgrade** | RP asks for FIDO yet accepts weak OTP from IdP | Match `acr/method` to policy; fail closed |
| T02 | **Stale authentication** | New token has fresh `iat`, but old `auth_time` | Check trusted authentication timestamp |
| T03 | **Cross-account binding** | Valid assertion for B linked to Account A | `issuer+subject` mapping, session correlation |
| T04 | **Cross-client/tenant** | Token from another client/tenant accepted | Verify audience, issuer, tenant, recipient |
| T05 | **UI-only enforcement** | Frontend hides button; API skips step-up check | Enforce at RS/endpoint |
| T06 | **Replay/callback injection** | Old or mismatched callback responses reused | Properly validate state/nonce/InResponseTo/challenges |
| T07 | **Local authenticator takeover** | Old session permits adding local key without step-up | Protect enrollment, reauthentication, alerts |
| T08 | **Fallback/recovery bypass** | Help desk removes MFA more easily than policy allows | Verified recovery, RBAC, approval/auditing |
| T09 | **Session confusion** | App A grant accepted by App B | Scope to RP, session, purpose, expiry |
| T10 | **IdP unavailable** | Opening system-wide bypass during SSO outage | Contingency plan with owner, scope, expiry, monitoring |
| T11 | **Transaction tampering** | IdP MFA passes, then transaction details change | Snapshot/version, content confirmation, anti-TOCTOU |
| T12 | **Revocation gap** | Key/role revoked while sessions/tokens live on | TTLs, revocation, event propagation, permission checks |

**Security does not stop at “IdP login succeeded”.** Verify **evidence, decision points, and bypass paths** across every component.

## 23. Three Architecture Selection Scenarios

### Scenario A – Internal employee application suite

**Context:** dozens of office apps share one IdP. Admins need phishing-resistant MFA; regular staff use risk-appropriate MFA.

**Choice:** **IdP-centric** for authentication; RP/API decides step-up per operation.

**Why:** credentials, devices, recovery, and methods are centrally managed without cloning key stores per app.

**Key test:** applications must reject stale sessions or low MFA tiers from the IdP; APIs must expose no direct policy-bypass routes.

### Scenario B – High-value transaction approval system

**Context:** users are already logged into the IdP, yet must approve transfers with specific recipients, amounts, and conditions.

**Choice:** **Hybrid**. IdP handles step-up to prove identity; application owns transaction authorization and content confirmation.

**Why:** the IdP lacks full transaction records; the application must prevent data tampering between authentication and execution.

**Key test:** after step-up, changing amount/recipient invalidates approval; a response from Transaction A cannot authorize Transaction B.

### Scenario C – Specialized app with unique requirements

**Context:** an app performs sensitive operations requiring a specific device/key not yet supported by the corporate IdP; the organization approves the app managing an extra credential.

**Choice:** **Narrowly scoped local step-up**, only when standard-compliant enrollment/recovery, auditing, and key lifecycles are achievable.

**Why:** satisfies requirements the IdP lacks without lowering action assurance.

**Key test:** revoked local credentials fail immediately; IdP account mapping is exact; local step-up does not leak across other RPs.

**If local authenticators cannot be fully secured**, the right choice may be **blocking the action** and upgrading the IdP rather than building a weak DIY OTP flow.

## 24. Policy Template for Choosing Step-Up Location

To avoid ad-hoc decisions per developer or app, maintain a **policy matrix** jointly approved by system owners and security.

| Action | Required Assurance | Freshness | Where to Step Up | Owner / Enforcement |
| --- | --- | --- | --- | --- |
| `VIEW_STANDARD` | Valid baseline session | Per session policy | None extra if session meets tier | RP/API |
| `EXPORT_SENSITIVE` | Approved MFA | Within policy window | IdP | RP requests; API enforces |
| `ADD_ADMIN` | Phishing-resistant, UV if mandated | Fresh per policy | IdP | IdP verifies; API checks permissions; audit |
| `APPROVE_TRANSFER` | Strong MFA + transaction confirmation | Per transaction | Hybrid | IdP authenticates; RP/API authorizes transaction |
| `SPECIAL_DEVICE_ACTION` | Approved specialized credential/device | Per requirement | Narrowly scoped local | App manages credential; API enforces |
| `RESET_MFA` | Approved recovery workflow | Per recovery policy | Controlled IdP / help desk | IAM/Security + logging |

*Illustrative data only; not mandatory NIST timeouts or categories.*

### Every policy row must specify

- **What counts as passing evidence?** Which claim/credential and trusted issuer?
- **Who decides?** UI, backend, IdP, API?
- **When unmet?** Redirect to step-up, deny, or recovery workflow?
- **Freshness and scope?** Per session, action, or transaction?
- **Any bypass paths?** APIs, mobile, local accounts, legacy, help desk?
- **Who tests and maintains it?** Owner, alerts, and review cadence?

**Designing policy in one place fails if endpoints do not enforce it.** Final behavior must be verified on real access paths.

## 25. Integration Testing by Model

Test only with **authorized accounts, devices, and systems**; never disable production safeguards outside approved procedures.

| Test Case | Expected Result |
| --- | --- |
| RP asks IdP for strong level; IdP returns password only | **Deny step-up** or require compliant method |
| RP asks for freshness; IdP mints fresh token from old session | Do not treat fresh `iat` as fresh MFA; check `auth_time` |
| Token/assertion has wrong issuer or audience | Reject |
| OIDC response mismatches state/nonce/request | Reject |
| SAML assertion mismatches request or wrong AuthnContext | Reject |
| IdP A and B both emit `acr=strong` with different meanings | Apply per-issuer mapping; do not infer from string |
| Account B step-up injected into Account A session | Reject |
| User passes MFA yet lacks admin-granting role | **403/deny per policy**; no privilege elevation |
| UI completes step-up; client calls API with old token | API rejects insufficient-assurance request |
| RFC 9470 RS returns 401 `insufficient_user_authentication` | Client requests new token; RS re-verifies |
| New token lacks required level/timestamp | API still rejects; no infinite redirect loop |
| Non-interactive client login | Do not demand impossible human MFA; enforce workload policy |
| Local passkey not registered to that exact RP account | Reject |
| Local authenticator revoked | Reject new assertions |
| Old session allows adding local credential without step-up | Blocked per policy |
| IdP session logs out while RP session stays active | Verify RP timeout/revocation per design |
| App A local step-up presented as proof to App B | Reject without trust contract |
| Transaction modified after step-up | Invalidate approval / require fresh confirmation |
| Step-up callback replayed or cross-tabbed | Cannot complete a different request |
| Recovery/help desk factor reset lowers assurance | Enforce verification workflow; no silent bypass |
| IdP outage | Activate approved BCP; never open wide MFA bypasses |
| Accessibility accommodations required | Compliant alternative method achieving assurance where feasible |
| All failed/successful step-up events | Audited with context; no OTP/private keys/tokens logged |

### Results require evidence

Each test case should record **requested tier, actual received tier, issuer/account, authentication timestamp, session/request ID, RP/API outcome, and audit event**. Never evaluate solely by seeing the UI show an MFA prompt or the IdP redirect back.

## 26. Self-Assessment Exercises

**Exercise 1 – Which model should the application choose?**

An enterprise has 20 internal apps trusting one IdP that already supports passkeys with UV. Apps need role-based authorization and do not require content-signed transactions.

**Answer:** Typically prefer **IdP-centric** to share authenticator governance and policies; apps/APIs still decide when step-up is needed and check per-resource permissions.

**Exercise 2 – Why is `acr=high` insufficient?**

An app uses two IdPs: one assigns `high` to password + SMS, the other assigns `high` to FIDO2 keys.

**Answer:** Because **assurance values depend on each issuer's definition**. You need per-issuer mapping, trust contracts, and enforcement checks—never infer phishing-resistant MFA from a shared string.

**Exercise 3 – Fresh token, stale authentication**

An API requires recent step-up. The client just used a refresh token to fetch a new access token without user interaction.

**Answer:** **No fresh reauthentication evidence exists.** The API must check token-bound authentication context/age and can trigger step-up via RFC 9470 when unmet.

**Exercise 4 – Why does the IdP not decide the transfer amount?**

The IdP completes WebAuthn UV as a user approves a transfer, then the amount is altered before the API executes.

**Answer:** The IdP authenticated the **user**, not **transaction contents**. The RP/API must hold a snapshot/version, verify at execution, and require fresh approval if data changed.

**Exercise 5 – Can local step-up cover all SSO apps?**

App A verifies WebAuthn directly and writes a local flag `mfa_strong=true`. App B sees the old IdP session.

**Answer:** **Not automatically.** B must not trust A's local event without an appropriate protocol and trust contract; nor may the IdP mint new assertions from an unverified flag at A.

**Exercise 6 – Enforcement placement flaw**

The frontend forces MFA before rendering a data-download button, yet the download API endpoint checks no assurance.

**Answer:** This is **UI-only enforcement**. The API/RS must verify tokens/evidence and authentication level right at the actual access point.

**Exercise 7 – IdP lacks the required tier**

An admin account has only TOTP at the IdP, while policy mandates phishing-resistant MFA.

**Answer:** Never treat TOTP as meeting that assurance. Upgrade the IdP, issue a compliant method, or use securely managed local step-up; if still unmet and risk is unacceptable, **deny the action**.

## 27. Checklist for Choosing and Operating Step-Up Location

- [ ] Identified which **actions/resources** truly require elevated assurance.
- [ ] Separated **who requests**, **who verifies factors**, and **who authorizes actions**.
- [ ] Made a clear choice—**IdP-centric, application-local, or hybrid**—with documented rationale.
- [ ] If IdP-centric, IdP can **actually enforce the method/assurance tier**, not merely advertise “MFA”.
- [ ] Contract defines `acr/amr`, `auth_time`, and corresponding request parameters.
- [ ] RP verifies **assertions/tokens, issuer, audience, signature, expiry, and request correlation**.
- [ ] RP never uses token `iat` or silent SSO as proof of fresh authentication.
- [ ] For OAuth APIs, RS enforces assurance at endpoints; uses RFC 9470 where appropriate.
- [ ] Separated **assurance level** from **authentication freshness** and verified both.
- [ ] Each RP maintains proper session, logout, and revocation policies rather than relying solely on IdP sessions.
- [ ] Account mapping uses trusted federated identifiers, never just emails/client labels.
- [ ] Across multiple IdPs, maintained **per-issuer assurance mapping** and missing-claim handling.
- [ ] If local step-up is used, app secures **enrollment, credential storage, recovery, revocation, and auditing**.
- [ ] Local evidence does not leak to other RPs outside scope/contracts.
- [ ] When the IdP cannot meet the required tier, the system **never silently downgrades**.
- [ ] Safe backup/recovery methods and accessibility support are provided.
- [ ] Sensitive transactions maintain independent **authorization and content confirmation**, distinct from IdP MFA.
- [ ] All paths—web, mobile, API, legacy, and help desk—enforce consistent controls.
- [ ] Monitors step-up failures, request loops, MFA modifications, and anomalies.
- [ ] Tested **wrong claims, stale auth, cross-tenant/account swaps, revocation, replay, API bypass, and transaction tampering**.
- [ ] Organization periodically reviews IdP capabilities, claim contracts, authenticator types, and risk policies.

## Remember

- **Apps/APIs know the action to protect; the IdP usually knows how to authenticate the user.** Both sides collaborate rather than replacing each other.
- **IdP-centric** fits multi-app suites backed by a strong, centrally managed MFA system.
- **Application-local** fits well-justified specialized needs, requiring the app to run another full, secure credential lifecycle.
- **Hybrid** shines when the IdP authenticates identity while the application **approves transaction content**.
- **Requesting step-up is not proof step-up occurred**: RP/API must verify actual received tier and timestamp.
- **`acr/amr` only mean what the trust contract defines; `auth_time` differs from `iat`.**
- **APIs must enforce at the resource**; UI-level MFA alone is insufficient.
- **Never share step-up state across sessions, RPs, or IdPs** without a trusted mechanism.
- **Strong MFA does not replace authorization, session management, transaction protection, or recovery.**

### References

- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): assurance levels, reauthentication, authenticators, and session management.
- [NIST SP 800-63C-4 – Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html): IdP/RP roles, assertion protection, federation protocols, and trust relationships.
- [NIST SP 800-63C-4 – Common Federation Requirements](https://pages.nist.gov/800-63-4/sp800-63c/Federation/): assertion verification and RP session establishment.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `max_age`, `auth_time`, `acr`, `amr`, `nonce`, and ID Token verification.
- [IETF RFC 9470 – OAuth 2.0 Step Up Authentication Challenge Protocol](https://www.rfc-editor.org/rfc/rfc9470.html): `insufficient_user_authentication`, `acr_values`, `max_age`, and Resource Server step-up.
- [OASIS – SAML 2.0](https://www.oasis-open.org/standard/saml/): AuthnRequest, `ForceAuthn`, `RequestedAuthnContext`, and authentication timestamps.
- [W3C – Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): RP ID, origin, UV/UP, challenges, and cryptographic proof verification.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication, step-up, and login conditions.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA methods, enrollment, recovery, and downgrade mitigation.
- [OWASP – Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html): binding and approving transaction content.

**Scope of use:** The models, matrices, and assurance values in this lesson are examples for learning and authorized architectural evaluation. In real deployments, verify against **applicable assurance levels, protocol standards, IdP–RP contracts, legal requirements, and active operational policies**.
