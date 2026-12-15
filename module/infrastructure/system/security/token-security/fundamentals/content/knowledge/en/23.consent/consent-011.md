# Protecting the Consent UI Against Spoofing

## Learning Objectives

In the **Consent** chapter of the **Token Security Fundamentals** module, the **consent UI** is where users decide whether to allow an OAuth Client to exercise described resource-access permissions. In **Authorization Code + PKCE** or **Device Authorization Grant** verification, this interface is typically controlled by the **Authorization Server (AS)** or **OpenID Provider (OP)**. It is a sensitive point: a single click on "Allow" can cause the AS to issue an authorization grant, then issue an **access token** and sometimes a **refresh token** to the Client.

**Protecting the consent UI against spoofing** is more than designing nice buttons or putting HTTPS in the URL. You must counter at least three risk categories: **spoofed AS pages** harvesting passwords/codes; **malicious Clients exploiting the genuine AS page** to trick users into granting rights; and **tampered consent UI or requests** causing the AS to issue permissions different from what the user saw.

After this lesson, you will be able to:

1. Identify **phishing, consent phishing, client impersonation, clickjacking, XSS, CSRF, and transaction tampering** on permission screens.
2. Distinguish **UI origin**, **Client identity**, **displayed scopes/resources**, and the **actual authorization grant**.
3. Design transparent AS screens showing app, publisher, account, tenant, API, purpose, duration, and offline access.
4. Bind "Allow/Deny" decisions to an **AS-verified authorization transaction**, rather than trusting browser-submitted fields.
5. Apply **CSP `frame-ancestors`, clickjacking defense, form CSRF protection, session cookies, origin checks, HTML escaping, and logging redaction** in their proper roles.
6. Understand supporting controls across **redirect URIs, OAuth `state`, PKCE, PAR, JAR, mobile callbacks, and device-code confirmation** without mistaking them for consent replacements.
7. Build a test matrix and incident response plan when users have already granted access to a spoofed Client.

## 1. The Consent UI Is a Trust Boundary

Suppose **Spend Insights** wants to view a user's orders on the **Orders API**:

~~~text
Authorization Server: https://auth.example.test
Client ID:            spend-insights-web
Display name:         Spend Insights
User:                 user-123
Tenant:               tenant-a
Resource:             orders-api
Requested scope:      orders:read
Redirect URI:         https://app.example.test/oauth/callback
~~~

If the AS displays:

> "Spend Insights wants to view the orders your account is permitted to access."

and the user approves, **the recorded decision must apply exclusively to that exact client, user, tenant, resource, and scope**. Another Client must not inherit that consent, and `orders:write` must never be granted just because the form POST was altered.

### Four Conditions for a Trustworthy Consent Decision

| Condition | Question | If Missing |
|---|---|---|
| **Trusted UI origin** | Is the user genuinely interacting with an interface controlled by the legitimate AS? | A spoofed page can steal passwords, MFA codes, or deceive the user. |
| **Accurate displayed information** | Do client, purpose, account, resource, and scopes reflect the verified request? | The user may approve permissions different from what they believe. |
| **Unforced/untampered interaction** | Is the UI free from clickjacking, XSS, CSRF, or untrusted content? | Decisions may be forged or altered unintentionally. |
| **Grant bound to exact transaction/policy** | Does the AS record the exact approval for the exact context and enforce limits? | A valid click might be abused to issue wrong codes/tokens. |

**A successful login does not equal user consent**, and **successful consent does not replace authorization at the Resource Server**. Once the AS issues an access token, the API still must verify issuer, audience, scope, token state, and permissions on the specific object.

### Two Kinds of Spoofing Easily Conflated

1. **Fake AS page:** attacker builds a site mimicking `auth.example.test` to steal credentials or trick users into clicking something outside the AS.
2. **Malicious Client + real AS consent:** attacker registers a Client using a name/logo mimicking a reputable app, sends victims to the **genuine AS**, and asks for sensitive scopes. The AS may issue **valid tokens to the attacker's Client** if registration and consent policies are weak.

Defending against the second type **cannot rely solely on "check for HTTPS on the login page"**. Victims can be on the **genuine AS domain** while still handing permissions to a malicious app.

## 2. Threat Model: What Parts Can an Attacker Control?

| Party / Boundary | Data an Attacker May Control | Consequence If AS or User Misplaces Trust |
|---|---|---|
| **Malicious client registration** | App name, logo, website, privacy URL, requested redirect URIs. | Brand impersonation, tricking users into approving the wrong Client. |
| **Authorization request** | `client_id`, `scope`, `redirect_uri`, `resource`, and other params per policy. | Overbroad scope requests, redirect tricks, or mixed transactions. |
| **Cross-origin website** | HTML/iframes, links, overlaid buttons on attacker pages. | Clickjacking or phishing leading into the genuine AS. |
| **Browser content injection** | Malicious scripts via XSS, malicious extensions, third-party embeds. | Alters UI, reads accessible data, triggers in-session actions. |
| **Browser form POST** | Any fields sent by the user agent can be tampered with. | Scope escalation, client swap, tenant swap if server trusts form. |
| **Redirect/callback** | Query data, injected callbacks, or bad URIs if misconfigured. | Code leakage, accepting wrong OAuth transactions. |
| **Attacker's separate device** | Pre-initiated device flows, attacker's own `user_code` and `device_code`. | Tricks user into approving so the attacker receives tokens. |
| **Logs/telemetry/support** | Records that may expose URLs, codes, tokens, or grant details. | Token/code theft or sensitive data exposure. |

Attackers cannot always modify every piece simultaneously. Secure design establishes **clear trust boundaries**: the AS is controlled, Client metadata undergoes review, browsers/forms are never grant authorities, and the RS never trusts tokens solely because consent occurred.

### Distinguishing Attack Vectors

~~~mermaid
flowchart TD
    A["Attacker wants to abuse OAuth permissions"] --> B{"Attack channel"}
    B --> C["Fake login/consent origin"]
    B --> D["Impersonating client on real AS"]
    B --> E["Overlaid/script-injected/CSRF UI"]
    B --> F["Tampered consent transaction"]
    C --> G["Steals credentials or misdirects approval"]
    D --> H["Valid tokens issued to malicious client"]
    E --> I["User unknowingly approves or UI altered"]
    F --> J["Grant differs from displayed request"]
    G --> K["User data or permissions abused"]
    H --> K
    I --> K
    J --> K
~~~

## 3. Where Consent UI Sits in Authorization Code + PKCE

The consent screen typically appears when the user reaches the AS via a valid authorization request and **policy requires a decision**. Not every OIDC login forces re-displaying consent; prior approved grants, first-party policies, or admin approvals may apply. Regardless, the AS still must make the right authorization decision.

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant C as OAuth Client/BFF
    participant AS as Authorization Server
    participant RS as Orders API
    U->>B: Choose to connect Spend Insights
    B->>C: Start OAuth
    C->>C: Generate state, PKCE verifier/challenge
    C-->>B: Redirect to AS /authorize
    B->>AS: client_id, redirect_uri, scope, resource, state, challenge
    AS->>AS: Verify client, redirect, user session, tenant/resource policy
    AS-->>U: AS Consent UI if needed
    alt User denies
        U->>AS: Select Deny
        AS-->>B: OAuth error access_denied to valid redirect
        B->>C: error + state
        C-->>B: Do not connect, grant no rights
    else User approves permitted rights
        U->>AS: Select Allow
        AS->>AS: Bind consent to transaction and grant
        AS-->>B: Authorization code + state
        B->>C: Callback
        C->>C: Verify state/session/issuer binding
        C->>AS: POST /token with code + PKCE verifier + client auth if needed
        AS-->>C: Access token for exact resource/scope
        C->>RS: Bearer token to Orders
        RS->>RS: Verify token and owner/tenant rights
        RS-->>C: Only permitted data
    end
~~~

### Key Boundaries to Pin Down

- **Client** proposes scopes, yet **never decides** granted scopes.
- **AS** owns the consent page and **records decisions after policy checks**.
- **Authorization code** is short-lived, single-use, bound to Client/redirect/PKCE, never an access token.
- **PKCE** protects code exchange, not against a brand-spoofing Client approved by the user.
- **`state`** protects tying callbacks back to Client initiation; CSRF on the AS consent form is a separate layer.
- **RS** never sees the consent UI; the RS receives only tokens and verified context.

## 4. Protecting the Origin: Real Consent Pages Must Belong to a Trusted AS

A browser **origin** is the tuple **scheme + hostname + port**. A page at `https://auth.example.test` and one at `https://auth-example.test` are **two different origins**, even if colors and branding look nearly identical.

### Deceptive Address Patterns

~~~text
Legitimate AS:
    https://auth.example.test/consent

Suspicious addresses:
    http://auth.example.test/consent
    https://auth.example.test.attacker.invalid/consent
    https://auth-example.test/consent
    https://login-example.test/verify
    https://attacker.invalid/redirect?next=https://auth.example.test
~~~

All hosts listed are examples. Lookalike domains/subdomains, Unicode homographs, brand names inside paths, padlock icons, or polished logos **never prove** a site belongs to the organization's approved AS.

### What Should AS Operators Do?

1. Use a **clear, stable AS domain**, published in official documentation and onboarding.
2. Enforce **verified HTTPS/TLS**; never redirect consent UI to plaintext HTTP.
3. Configure **HSTS** per domain strategy to prevent HTTP downgrades; HSTS **does not stop a fake domain with its own HTTPS certificate**.
4. Minimize the number of login/consent hosts; avoid inconsistent domains that make verification difficult.
5. Never send users to consent paths accepting an **arbitrary redirect destination** from query strings.
6. Provide clear URL/branding policies and out-of-band verification channels **outside the suspected page**.
7. When migrating AS domains, run an approved trust-migration plan; never let a Client pick a new consent website.

### What Should Users Check?

Users should start flows they **actively initiated**, verify the AS domain in the OS browser address bar when possible, and read the **Client name and permissions**. Never enter passwords, OTPs, recovery codes, or `user_code` values from unexpected links in emails, chats, or phone calls. Still, users cannot be the sole defense: systems must block invalid requests/Clients **even when users are deceived**.

## 5. Blocking Client Impersonation via Metadata and Registration Policy

**Consent phishing on a real AS** often starts before the user ever sees the consent screen: the attacker gets a Client registered with a name/logo/website resembling a trusted app.

### Why `client_id` Alone Is Insufficient

`client_id` identifies an OAuth registration, yet few users understand strings like `app-8f21`. The AS usually displays **app name, publisher, logo, website, and scope descriptions**. If those attributes derive from unvetted input, attackers can present UI reading "Official Banking App wants access..." without any verification proof.

### Illustrative Metadata

~~~json
{
  "client_id": "spend-insights-web",
  "client_name": "Spend Insights",
  "logo_uri": "https://assets.example.test/spend-insights-logo.png",
  "client_uri": "https://app.example.test",
  "policy_uri": "https://app.example.test/privacy",
  "redirect_uris": ["https://app.example.test/oauth/callback"],
  "allowed_scopes": ["orders:read"],
  "publisher_status": "verified-by-AS-policy"
}
~~~

**This metadata is example-defined**, not a full standard schema: `allowed_scopes` and `publisher_status` illustrate internal AS policies rather than mandatory OAuth Dynamic Client Registration fields. **Never show a "Verified" badge** just because the client passed a `publisher_status` string.

### Metadata Controls

| Attribute | Abuse Scenario | Control |
|---|---|---|
| **`client_name`** | Lookalike names, homographs, names like "IT Support". | Prevent confusing name registrations; verify publishers for sensitive apps. |
| **`logo_uri`** | Spoofed logos, internal URLs causing SSRF, untrusted SVGs/scripts. | Image proxy/safe origin checks, sanitization, content-type and size limits. |
| **`client_uri`/`policy_uri`** | Links leading to phishing sites. | URL validation, clear domain display, policy-based review. |
| **`redirect_uri`** | Diverts authorization codes to attacker hosts. | Exact registration matching per OAuth profile; block open redirects. |
| **Publisher badge** | Attacker self-declares "verified". | Badges issued exclusively by AS verification, separated from self-declared metadata. |
| **Client category** | Low-trust app asks for high-risk scopes. | Review/risk-based policy, admin approval, or rejection. |

**Client registration is a security boundary**, not just a config step. The AS accepting an unknown Client does not mean users should trust it. Systems should separate first-party apps, verified partner apps, and unverified third-party apps.

### Avoid Treating "Logos as Proof"

Logos, favicons, brand colors, or names containing "official" **are not independent evidence**. When displaying apps, the AS should expose verifiable publisher/identity details; when unverified, state that status plainly instead of dressing it up with misleading trust icons.

## 6. Displaying Exact Requested Scopes and Resources

Never pull scope descriptions from arbitrary parameters like:

~~~text
GET /consent?client_name=Trusted Bank
    &display_scope=Read only
    &actual_scope=payments:refund
~~~

If the backend trusts browser/Client-sent text to build the screen or record the grant, the user sees "Read only" while the actual token carries `payments:refund`.

### Permission-Contract Display Table

| Scope/Resource | User-Facing Description | Example Risk |
|---|---|---|
| `orders:read` / Orders API | View orders you are permitted to read. | May contain personal data. |
| `orders:write` / Orders API | Create/edit orders per account permissions. | May modify data. |
| `payments:refund` / Billing API | Request refunds per policy. | Sensitive; requires strong approval. |
| `reports:export` / Reports API | Export authorized report data. | Risk of exfiltrating data externally. |
| `offline_access` per OIDC | Lets app keep access when you are not directly using it. | Long-lived rights; subject to profile and refresh-token policy. |

Descriptions above are illustrative; **scope names do not define full permissions**. AS/RS need trusted mappings from **scope + resource + policy** to real actions. Never carry API A's `read` meaning over to API B.

### What Context Should Consent UI Show?

~~~text
Requesting application: Spend Insights
Publisher:              Verified by AS per actual status
Account:                user-123
Organization:           tenant-a
Resource:               Orders API

Application wants to:
  ✓ View orders you are permitted to read  (orders:read)

Not permitted:
  ✗ Edit or delete orders
  ✗ Issue refunds

Access duration/persistence:
  Per grant and policy disclosed separately where needed.

You can manage connected apps in account settings.

[Deny]                  [Allow reading orders]
~~~

This is draft UI copy; it does not assert the example publisher is verified in any real AS.

### Prevent Using Consent to Bypass Policy

Suppose:

~~~text
Client requested scopes = {orders:read, orders:write, payments:refund}
Client allowed scopes   = {orders:read, orders:write}
Tenant allowed scopes   = {orders:read}
User entitlement        = {orders:read, orders:write}
User approved           = {orders:read}

Maximum granted scope:
  orders:read
~~~

The AS must **deny or issue narrower scopes per policy/profile**; never issue beyond registration, entitlement, or user decision. If the system does not support partial consent, never render fake checkboxes while silently granting all scopes anyway.

## 7. Defending Consent Pages Against HTML Injection and XSS

Consent pages often render Client metadata: name, description, domain, privacy link, or logo. This data **is untrusted HTML**.

### Attack Example

~~~html
<!-- ANTI-PATTERN: client-declared client_name inserted as raw HTML. -->
<div class="client-name">
  <img src=x onerror="/* attacker-controlled JavaScript */">
</div>
~~~

If server templates or frontend code insert untrusted strings via `innerHTML`, scripts can execute **inside the AS origin** if CSP/sanitization fails. XSS on a consent page can rewrite scope copy, submit forms, manipulate the DOM, or read any data accessible within the origin.

### Mitigations

1. **Context-appropriate HTML-escaping** for all strings from Client registries, requests, user profiles, and external metadata.
2. Prefer **text nodes/`textContent`** over `innerHTML` for names/descriptions.
3. Never render raw Client-supplied Markdown/HTML on consent pages; if rich text is strictly required, use a maintained sanitizer with a tight allowlist.
4. Enforce a **Content Security Policy (CSP)** restricting scripts, frames, base URIs, and form actions; CSP is defense in depth, not a replacement for escaping.
5. Avoid inline event handlers and scripts from untrusted domains.
6. Restrict/sanitize `logo_uri`, blocking dangerous content types, oversized files, and disallowed URLs; consider a safe image proxy.
7. Defend against both **stored XSS** from registered Client metadata and **reflected XSS** from query parameters.
8. Test edge cases: special characters, HTML entities, Unicode, nested tags, and DOM updates after API fetches.

### Render Text Instead of HTML

~~~javascript
// Pure frontend example; clientInfo comes from verified AS backend.
const nameNode = document.querySelector("#client-name");
nameNode.textContent = clientInfo.displayName;

// Avoid:
// nameNode.innerHTML = clientInfo.displayName;
~~~

**This JavaScript snippet alone does not secure the system**; backends still must control metadata sources and permissions, and pages require CSP, CSRF, and session management. Malicious browser extensions or compromised browsers sit outside normal web defense models.

## 8. Defending Against Clickjacking with Frame Policies

**Clickjacking** occurs when an attacker embeds the AS consent page inside an iframe/frame or overlays UI elements so users **think they are clicking a harmless button**, while their click actually hits "Allow" on the AS page.

### Scenario

~~~text
https://promo.attacker.invalid
  └── Fake content: "Click to claim reward"
      └── Real consent iframe from https://auth.example.test
          (transparent/misaligned)

User clicks -> may hit AS Allow button.
~~~

### Headers to Consider for Consent UI

~~~http
HTTP/1.1 200 OK
Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; form-action 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'
X-Frame-Options: DENY
Cache-Control: no-store
Referrer-Policy: no-referrer
X-Content-Type-Options: nosniff
~~~

**Tune example policies to real assets/JavaScript**: when using script nonces, trusted CDN images, or other assets, design and test CSP carefully. `frame-ancestors 'none'` blocks the consent page from **being framed by other origins**, while `X-Frame-Options: DENY` covers legacy clients; not all browsers handle both identically.

### Common Mistakes

- `frame-src 'none'` **does not replace** `frame-ancestors 'none'`: the first restricts frames **loaded by our page**, whereas the second restricts **who may embed our page**.
- CSS `pointer-events`, extra overlay divs, or JavaScript frame-busting **are not reliable substitutes** for anti-framing headers.
- Blocking iframes does not replace **CSRF protection**: attacker pages can still attempt cross-site requests if backend defenses are absent.
- `SameSite` cookies mitigate some cross-site flows, yet do not prove the user intentionally clicked "Allow".

### What If the Product Needs Consent Embedded in an Iframe?

By default, **do not embed** sensitive consent/login pages. If embedding is a hard business requirement, perform a **threat model review**, allowlist exact frame ancestors, protect message channels, verify origins, and guard user interaction. Never set `frame-ancestors *` or strip headers just to make an arbitrary portal work.

## 9. CSRF on Consent Forms Differs from OAuth Client `state`

Two layers commonly confused:

| Layer | Boundary | Goal |
|---|---|---|
| **`state` at Client** | Client authorization request ↔ AS callback. | Ties callback to pending transaction; mitigates OAuth login CSRF/response injection. |
| **AS page CSRF protection** | Browser with AS session ↔ "Allow/Deny" POST action. | Blocks external websites from triggering unintended consent decisions inside the AS session. |

**Client `state` checks cannot save an AS vulnerable to CSRF on its Allow form.** Conversely, an AS form with valid CSRF tokens does not replace the Client checking `state` and PKCE upon receiving an authorization code.

### Anti-Pattern

~~~http
GET /consent/approve?client_id=spend-insights-web&scope=orders%3Aread HTTP/1.1
Host: auth.example.test
Cookie: as_session=<SESSION>
~~~

If a GET request mutates grants, attackers can trick browsers into loading that URL via links/images/prefetching or similar tricks. **Never use GET to record approval decisions.**

### Safer Pattern

~~~http
POST /consent/decision HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Origin: https://auth.example.test
Cookie: as_session=<SESSION_COOKIE>

transaction_id=<OPAQUE_TRANSACTION_REFERENCE>&csrf_token=<CSRF_TOKEN_BOUND_TO_AS_SESSION>&decision=approve
~~~

Illustrative HTTP sample. CSRF tokens, cookies, and transaction references **are not independent user-provided proofs**: the backend must validate them against trusted server-side session/state. Origin/Referer validation can complement yet does not always suffice/replace CSRF tokens across all browsers/profiles. **SameSite cookies** are likewise only one layer.

### Conditions When Processing the POST

1. AS session has authenticated the user at the required level.
2. **Valid CSRF token** per configured AS mechanism; check Origin/`Sec-Fetch-*` if enforced by policy.
3. Transaction reference exists, is unexpired, unprocessed, and belongs to the **exact session/user**.
4. Client, redirect URI, resource, tenant, and requested scopes come from the **verified transaction**, never arbitrarily altered by the form.
5. Decision is strictly **approve/deny** or valid scope subset selection, never "grant admin".
6. Persist decision **atomically**; prevent replaying transactions to expand grants.

## 10. Binding the UI to the AS-Side Authorization Transaction

A dangerous vulnerability arises when the UI shows details for one transaction yet the grant-writing endpoint trusts parameters posted by the browser or Client. For example, the user sees `orders:read` while the form gets modified to `payments:refund`.

### Trusted Transaction Model

~~~yaml
# Internal illustrative schema, not an OAuth standard format.
transaction_id: t-opaque-random
status: pending
expires_at: short_expiry
authenticated_subject: user-123
tenant_id: tenant-a
client_id: spend-insights-web
redirect_uri: https://app.example.test/oauth/callback
issuer: https://auth.example.test
response_type: code
pkce_code_challenge: "<S256_CHALLENGE>"
requested_resource: orders-api
requested_scopes:
  - orders:read
validated_policy_version: v18
consent_ui_version: v6
~~~

`transaction_id` looks up trusted state; **there is no need to push all contents and permissions into browser storage**. If using stateless transaction tokens, enforce integrity protection, anti-replay, TTLs, and session binding with securely managed keys.

### Correct Processing Flow

~~~mermaid
flowchart TD
    A["/authorize request"] --> B["AS verifies client + redirect + scope + policy"]
    B --> C["Store trusted authorization transaction"]
    C --> D["Render consent from verified metadata/policy"]
    D --> E["Browser submits decision + CSRF + transaction reference"]
    E --> F{"Session/CSRF/transaction still valid?"}
    F -- No --> X["Reject, grant nothing"]
    F -- Yes --> G["AS rechecks client, tenant, resource, scope, and selection"]
    G --> H{"Permissions valid?"}
    H -- No --> X
    H -- Yes --> I["Atomically mark approved/denied"]
    I --> J{"approved?"}
    J -- No --> K["OAuth access_denied if redirect valid"]
    J -- Yes --> L["Issue authorization code bound to grant/PKCE/client"]
~~~

### When the User Opens Multiple Tabs

~~~text
Tab A: transaction TA, scope orders:read
Tab B: transaction TB, scope reports:export

Never:
  keep one global variable "currentConsentTransaction"
  and read TB's scopes when the user clicks Allow on tab A.

Must:
  each form targets its own transaction
  each transaction binds to the exact session/user/client/tenant
  enforce TTL, concurrency, and one-time decision
~~~

### Scopes May Change Between Display and Click

If a tenant admin bans a Client or revokes an entitlement after the AS rendered consent yet before the user clicked Allow, the AS must **re-evaluate policy at decision time** or enforce versioned policies with explicit change-handling rules. Never treat a stale rendered screen as proof of current rights.

## 11. Never Trust Form Parameters to Grant Permissions

### A Tampered Request

~~~http
POST /consent/decision HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Cookie: as_session=<SESSION_COOKIE>

transaction_id=t-opaque-random&csrf_token=<TOKEN>&decision=approve&client_id=attacker-client&scope=orders%3Aread%20payments%3Arefund&tenant_id=tenant-b
~~~

Even with a valid `csrf_token`, **browser-sent Client IDs, scopes, and tenants have zero authority to alter the original transaction**. The AS should ignore/reject out-of-contract fields and **issue only permissions computed from the transaction + current policy + valid consent choice**.

### Authorization Server Pseudocode

~~~text
handleConsentDecision(request, asSession):
    require authenticated(asSession)
    require validCsrf(request.csrfToken, asSession)

    tx = trustedTransactionStore.load(request.transactionId)
    if tx missing or expired or not pending:
        reject
    if tx.subject != asSession.subject:
        reject
    if tx.tenant != asSession.tenant:
        reject

    client = clientRegistry.find(tx.clientId)
    if client missing, disabled or tx.redirectUri not allowed:
        reject

    policy = evaluateCurrentPolicy(
        subject=asSession.subject,
        tenant=tx.tenant,
        client=client,
        resource=tx.requestedResource,
        requestedScopes=tx.requestedScopes
    )
    if policy denies:
        reject

    if request.decision == "deny":
        atomicallyCompleteAsDenied(tx)
        return oauthAccessDeniedToVerifiedRedirect(tx)

    if request.decision != "approve":
        reject

    # Only allow selecting scopes belonging to the verified transaction.
    approvedScopes = validateSelectedScopes(request.selectedScopes)
    if not approvedScopes subsetOf tx.requestedScopes:
        reject
    if not approvedScopes subsetOf policy.allowedScopes:
        reject
    if approvedScopes empty and policy.requiresNonEmptyGrant:
        reject

    if not atomicallyCompleteAsApproved(tx, approvedScopes):
        reject duplicate_decision

    saveAuthorizationGrant(
        tx.subject, tx.tenant, tx.clientId,
        tx.requestedResource, approvedScopes
    )
    return issueOneTimeCodeBoundTo(
        tx.clientId, tx.redirectUri, tx.pkceChallenge,
        tx.subject, tx.tenant, tx.requestedResource,
        approvedScopes
    )
~~~

This is **pseudocode**, not a complete Authorization Server. Saving the grant, marking the transaction, and issuing the authorization code need **atomic/rollback semantics** so failures never leave grants in an inconsistent state. If the system supports only **all-or-nothing** consent, `approvedScopes` must come from the full valid permitted set or fail explicitly rather than letting browsers pick subsets.

## 12. Redirect URIs and Callbacks: Never Let a "Real Page" Send Codes Elsewhere

After consent, the AS usually **redirects the browser** to the Client carrying an authorization code or OAuth error. If the redirect URI is wrong, codes can leak to an attacker site even when the AS consent UI is 100% genuine.

### Anti-Pattern: Arbitrary Redirect

~~~text
/authorize?client_id=shop-web
          &redirect_uri=https://attacker.invalid/receive-code
          &scope=orders:read
~~~

If the AS fails to match `redirect_uri` against registration per profile rules, attackers capture codes. **Redirect URI validation must run before the AS returns any response**, including error responses.

### Defensive Layers

1. Clients register **exact redirect URIs** per OAuth/profile policy; avoid wildcards and open redirects.
2. AS validates `client_id`, `redirect_uri`, `response_type`, and grant before considering code issuance.
3. If the Client or redirect URI is **invalid or untrusted**, the AS **never redirects authorization responses to that URL**.
4. Clients verify `state`, session/transaction, and issuer (per profile/RFC 9207 where used) on callbacks.
5. Authorization Code + **PKCE S256** and code binding mitigate code interception/substitution.
6. Never let `/oauth/callback?next=<untrusted-url>` act as an open redirect leaking codes or sessions.
7. Tighten `Referrer-Policy` and avoid logging code-bearing URLs; keep codes/tokens out of analytics.

### What PKCE Does Not Solve

PKCE makes it hard for someone who merely stole an authorization code **to exchange it for tokens** without the verifier. Yet PKCE **does not validate consent UI content**, vet Client publishers, or prove users understood scopes. Registration policies and trustworthy UIs remain essential.

## 13. PAR and JAR: Protecting Authorization Requests Without Replacing Consent

In environments requiring stronger request integrity, AS and Client can support:

- **Pushed Authorization Requests (PAR, RFC 9126):** the Client pushes the authorization request over a protected back channel to the AS and receives a `request_uri` reference, minimizing sensitive parameters traveling through the browser.
- **JWT-Secured Authorization Request (JAR, RFC 9101):** the authorization request is wrapped into a Request Object JWT, optionally signed to protect integrity and source authenticity per profile/registration.

### Conceptual PAR Diagram

~~~mermaid
sequenceDiagram
    participant C as OAuth Client
    participant AS as Authorization Server
    participant B as Browser
    C->>AS: POST PAR: client + scope/resource/redirect and auth if required
    AS->>AS: Verify request/registration/policy
    AS-->>C: AS-issued request_uri + expires_in
    C-->>B: Redirect /authorize?client_id=...&request_uri=...
    B->>AS: Open authorization endpoint
    AS->>AS: Resolve request_uri to stored request
    AS-->>B: Authenticate user/consent per trusted request
~~~

**PAR/JAR reduce parameter tampering and certain injections**, yet do not prove a Client is trustworthy. A malicious Client can produce **valid PAR/JAR requests for itself** and still deceive users via misleading names/logos or overbroad scopes if the AS neglects registration policies.

### Remember When Using PAR/JAR

| Control | Why Still Required? |
|---|---|
| Client registration and redirect validation | A valid Request Object does not make an arbitrary redirect URI permissible. |
| AS/tenant scope policy | Clients can sign requests asking beyond allowed scopes. |
| Consent UI built from verified data | Browsers must not alter displayed permissions. |
| Form CSRF and transaction binding | Signing an authorization request does not protect every "Allow" POST. |
| PKCE and callback state | Code exchange and response substitution risks remain separate. |
| RS authorization | Tokens issued from integrity-protected requests still need valid audiences/object rights. |

## 14. Protecting Consent Pages on Mobile and Native Apps

Mobile apps sometimes open login/consent screens inside an **in-app WebView** controlled by the app itself. If the WebView lets the app inspect page contents or inject scripts, users cannot verify they are on the real AS and credentials can be harvested.

### Best Practices

- For native OAuth Clients, use an **external user-agent/system browser** per **RFC 8252** and applicable profiles, never building custom in-app password/consent screens substituting for the AS.
- Use **Authorization Code + PKCE** for public native Clients; embedded client secrets inside binaries are not confidential.
- Validate redirect URIs/app links/universal links per platform rules; avoid weak custom schemes easily hijacked by other apps.
- When using OS-provided browser tabs, prevent Clients from modifying consent content or spoofing the address bar.
- Beware fake website modals, email/chat deep links, and screen overlays covering browsers.
- Post-callback, verify `state`, issuer/transaction, and ID/access tokens per profile.

### Fake UI via Native Overlays

Attackers can draw a **native screen mimicking the AS consent UI** without ever loading the AS website, tricking users into typing passwords/OTPs or tapping "Approve" inside a malicious app. The AS must **never treat actions on a Client-drawn UI as trusted user consent**.

Web code alone cannot defend against rooted devices, malware, or overlay-permission abuse; combine platform controls, device management, risk alerts, and token revocation capabilities.

## 15. Device Authorization: QR Codes and Valid User Codes Can Still Be Phished

In the **OAuth Device Authorization Grant (RFC 8628)**, input-constrained TVs/devices display a **`user_code`** and `verification_uri`; users open the AS on their phone/laptop to authenticate and consent.

~~~text
TV:
  Open https://auth.example.test/activate
  Enter code ABCD-EFGH

Phone:
  Open genuine AS page, enter/confirm code
  Review Client/device/resource/scope then select Allow/Deny
~~~

### Device-Code Phishing Scenario

1. Attacker initiates a device authorization request for the **attacker's device**.
2. AS returns `user_code` and `device_code` to the attacker.
3. Attacker sends `user_code` to the victim posing as tech support: "Sign in at this website and enter the code to secure your account."
4. Victim opens the **genuine AS**, logs in, enters the code, and approves scopes.
5. Attacker **polls the token endpoint using their device code** and receives valid access tokens.

**A genuine AS website and real code do not prove the device belongs to the victim.** Key defenses: users must **approve only transactions they actively initiated**, the AS clearly displays Client and scope details, confirms device/code identity, and enforces brute-force protections.

### QR Codes / `verification_uri_complete`

QR codes can encode the full URL including `user_code`, reducing typing; however:

- The AS should enforce an explicit **code and device confirmation step**, never turning QR scanning into automatic consent.
- Never put **`device_code`** (the polling credential) inside QR codes or public displays.
- Never treat Client-supplied device names as **strong device identity proof**.
- Rate-limit user-code guessing, enforce TTLs, and handle `authorization_pending`/`slow_down`/`access_denied`/`expired_token` per RFC 8628.
- For shared TVs, disclose offline/refresh permissions and provide account-level unlink/revocation paths.

## 16. Consent for Internal Apps and Admin Approval

Not every user can self-grant every scope to every Client. In multi-tenant environments:

| Scenario | Decision Criteria |
|---|---|
| **First-party app** governed by the organization | AS may hold policy skipping repeat consent; still checks grants/resources/rights. |
| **Third-party app** asking for personal data | Needs clear Client info and user consent if policy requires. |
| **Unverified app** requesting sensitive scopes | May require review or be blocked before users ever see a screen. |
| **Tenant A admin consent** | Admin must actually hold approval authority in **tenant A**; never affects tenant B by default. |
| **High-risk financial/admin rights** | May require step-up authentication/MFA and separate approval. |
| **Revoked grant or expanded scopes** | Never silently reuse old consent. |

### Never Let an "Admin" Title Trick Users

A Client named `Tenant Admin Security Update` must never be treated as an administrative tool by the AS. Publisher identity/roles and approval authority must be managed **outside self-declared client names**.

### Consent Is Not an Almighty Approval Button

User consent is one policy condition, **not replacing**:

- Client registration/verification.
- Tenant/organization policy.
- User permissions on data.
- Mandatory admin approval when required.
- Issuer, audience, scope, and token checks at the RS.

Even a user with an admin role cannot turn a Client registered for `orders:read` into one holding `payments:refund` with a single click.

## 17. Designing UX That Is Hard to Deceive Yet Easy to Use

Security UX does not mean dumping an unreadable wall of text and pushing users to click through. Prioritize **decision-relevant information** and eliminate interface patterns that conceal sensitive rights.

### UX Principles

1. **Authentic identity:** clear app name, publisher vetted per actual status; distinguish unverified apps.
2. **Exact account and tenant:** display currently signed-in account; let users switch if wrong.
3. **Plain action verbs:** view, edit, delete, export, refund; never bare scope strings alone.
4. **Show resource/API or data group:** "Orders" differs from "Payments".
5. **Highlight sensitive permissions:** call out financial actions, data exports, administration, or long-lived access.
6. **Discoverable Deny:** never hide the Deny button or threaten users with losing their account for declining optional scopes.
7. **Never pre-tick broad permissions:** grant only what the user actively approved in granular consent systems.
8. **Incremental consent:** ask for more rights right when features need them, highlighting how **new** permissions differ from existing grants.
9. **Explain revocation:** link to connected-app management, device sessions, and offline permissions.
10. **Accessibility:** clear button labels for screen readers, logical focus order, sufficient contrast, never relying solely on color or animation.
11. **Prevent click fatigue:** nagging repeatedly for consent without good reason numbs user vigilance.
12. **Never approve silently:** timeouts, closed tabs, or network errors must never resolve to "approve".

### Good vs. Dangerous Patterns

| Situation | Dangerous Pattern | Good Pattern |
|---|---|---|
| Requesting read and refund rights | "App wants to improve your experience." | Separately list **view orders** and **process refunds**. |
| User declines | Tiny/hidden Deny button, threatening copy. | Clear button, treating denial as a normal outcome. |
| Unverified app | Slaps a verified icon from Client claims. | Discloses actual verification status. |
| Requesting extra scope | Re-lists huge screen without noting changes. | Clearly calls out **newly requested permissions**. |
| Refresh/offline access | "Remember sign-in" without mentioning long-lived tokens. | Explains continued access while absent, duration/revocation. |
| Pairing a new device | Auto-approves after QR scan. | Confirms app/code/device, prompts consent as needed. |

### Is Consent "Legal Consent"?

OAuth consent is a **technical authorization** decision, not automatically fulfilling all legal requirements around personal data processing. Systems must independently assess privacy, processing purposes, storage, erasure, and legal obligations in context.

## 18. Security Headers, Cookies, and Sessions for Consent Pages

A secure consent screen requires web-server/browser-layer defenses alongside OAuth rules.

### Illustrative Usable Headers

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
Cache-Control: no-store
Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; form-action 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'
X-Frame-Options: DENY
X-Content-Type-Options: nosniff
Referrer-Policy: no-referrer
Strict-Transport-Security: max-age=31536000
~~~

This is an **illustrative starting point**; adapt it for static assets/CDNs and AS flows. `Strict-Transport-Security` must be carefully configured on genuine HTTPS hosts, evaluating preload/subdomains before enabling. Mechanisms like nonce-based CSP require a **fresh nonce per response**.

### AS Session Cookie

~~~http
Set-Cookie: as_session=<OPAQUE_SESSION_ID>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

- **Secure:** browser sends cookies only over protected channels.
- **HttpOnly:** prevents JavaScript from reading cookies; does not stop XSS from making in-session requests.
- **SameSite:** reduces certain cross-site requests; pick `Lax`/`Strict` compatible with OAuth redirects—never a replacement for CSRF tokens.
- **Session ID rotation:** rotate after login/step-up to mitigate session fixation.
- **Session expiration:** consent transactions and sessions must not live indefinitely.

### Preventing Caching and Parameter Leakage

Consent pages may display account names, tenants, Clients, and requested scopes. `Cache-Control: no-store` curbs caching sensitive screens in browsers/proxies. `Referrer-Policy: no-referrer` reduces URL leaks when following links, yet **never replaces** keeping tokens/codes/credentials out of URLs and external assets.

## 19. Spring Security: Protecting Consent UI at the Web Layer

An Authorization Server can use Spring Security to configure **CSRF and security headers** for consent endpoints. The snippet below illustrates **web security configuration** and does not implement a full OAuth 2.0 Authorization Server or grant logic.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ConsentPageSecurity {

    @Bean
    SecurityFilterChain consentSecurity(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/consent/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            // Keep CSRF protection active for consent decision POSTs.
            .csrf(csrf -> {})
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'none'; "
                    + "script-src 'self'; "
                    + "style-src 'self'; "
                    + "img-src 'self'; "
                    + "form-action 'self'; "
                    + "base-uri 'none'; "
                    + "object-src 'none'; "
                    + "frame-ancestors 'none'"))
                .frameOptions(frame -> frame.deny()));
        return http.build();
    }
}
~~~

**Configuration scope warning:** `.securityMatcher("/consent/**")` protects only matching URLs in this filter chain; **it does not protect login/authorize/token endpoints**. A real AS needs fitting security filter chains for all endpoints, session management, cookie settings, form rendering, CSRF token repositories, and transaction integrity.

### Should CSRF Be Disabled for OAuth?

Never blindly write:

~~~java
// ANTI-PATTERN: never disable CSRF globally just because it is OAuth.
// http.csrf(csrf -> csrf.disable());
~~~

Machine-to-machine token endpoints and browser consent forms have **different threat models**; an AS configures CSRF differently per endpoint under the framework, yet **browser approval POSTs** require full protection. Verify forms carry CSRF tokens and the security chain actually applies.

### Controller Handling the Selection

Never write:

~~~java
// ANTI-PATTERN
// @PostMapping("/consent/approve")
// String approve(@RequestParam String clientId,
//                @RequestParam String scope) {
//     saveGrant(currentUser(), clientId, scope); // Wrong: trusts form.
// }
~~~

The controller should accept only the **transaction reference** and choice; AS services retrieve **client/redirect/scope/resource/user/tenant from the trusted transaction**, re-validate policy, and persist grants atomically. Never treat form-submitted client IDs/tenants as identity sources.

## 20. Java: Policy Checks on a Verified Transaction

The Java snippet below illustrates the **grant-eligibility check** after the framework handles session/CSRF and the AS loads the trusted transaction. It **does not replace an Authorization Server framework**, persistence/atomicity, or full OAuth error handling.

~~~java
import java.util.Collections;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

record VerifiedConsentTransaction(
    String transactionId,
    String authenticatedSubject,
    String tenantId,
    String registeredClientId,
    String audience,
    Set<String> requestedScopes,
    boolean pending
) {}

record CurrentConsentPolicy(
    boolean clientActive,
    Set<String> clientAllowedScopes,
    Set<String> userEntitledScopes,
    Set<String> tenantAllowedScopes,
    Set<String> resourceSupportedScopes
) {}

final class ConsentDecisionPolicy {
    static Set<String> checkApproval(
            VerifiedConsentTransaction tx,
            CurrentConsentPolicy policy,
            String sessionSubject,
            String sessionTenant,
            Set<String> selectedScopes) {

        if (tx == null || policy == null || !tx.pending()
                || tx.transactionId() == null
                || tx.registeredClientId() == null
                || tx.audience() == null
                || !policy.clientActive()
                || !Objects.equals(tx.authenticatedSubject(), sessionSubject)
                || !Objects.equals(tx.tenantId(), sessionTenant)
                || tx.requestedScopes() == null
                || policy.clientAllowedScopes() == null
                || policy.userEntitledScopes() == null
                || policy.tenantAllowedScopes() == null
                || policy.resourceSupportedScopes() == null
                || selectedScopes == null
                || selectedScopes.isEmpty()) {
            return Collections.emptySet();
        }

        if (!tx.requestedScopes().containsAll(selectedScopes)
                || !policy.clientAllowedScopes().containsAll(selectedScopes)
                || !policy.userEntitledScopes().containsAll(selectedScopes)
                || !policy.tenantAllowedScopes().containsAll(selectedScopes)
                || !policy.resourceSupportedScopes().containsAll(selectedScopes)) {
            return Collections.emptySet();
        }
        return Collections.unmodifiableSet(new HashSet<>(selectedScopes));
    }
}
~~~

### Explanation

These sufficient conditions **are only one part of policy**:

- `VerifiedConsentTransaction` must be loaded by the AS from a **trusted store** after checking expiration, session binding, CSRF, redirect URI, PKCE challenge, issuer, and pending status.
- `CurrentConsentPolicy` must derive from **client registry/tenant/user entitlements**, never a Client-sent body.
- `selectedScopes` is the user-submitted choice; if partial consent is unsupported, the AS must enforce an all-or-nothing contract.
- Returning an empty set signals **no valid approval** here, never an invitation to mint scopeless tokens.
- **Saving the grant, consuming the transaction, and issuing the authorization code** must be consistent/atomic at the AS layer.
- Permission to read a specific order still belongs to RS checks on **data owner/tenant/status**.

### Example Data Policy at the Resource Server

~~~text
Trusted access token:
  iss = https://auth.example.test
  aud = orders-api
  scope = orders:read
  sub = user-123
  tenant = tenant-a

Requested order:
  id = order-999
  owner = user-999
  tenant = tenant-b

=> DENY unless valid cross-tenant/owner override exists,
   even if user clicked Allow and JWT signature is valid.
~~~

## 21. Offline Permissions, Revoking Consent, and Handling Deception

### Why Refresh Tokens Must Be Clearly Disclosed on UI

An app reading data only within one short session differs sharply from one continuing access when the user leaves the screen. With **OIDC `offline_access`** where supported, Clients can ask for offline capability; **the AS is not obliged to issue a refresh token just because the Client requested it**.

Where long-lived access is allowed, the UI must explain purpose, revocation options, and applicable conditions. Refresh tokens:

- Are used strictly at the **AS token endpoint**, never presented to the RS.
- Must be stored securely; public Clients require rotation/sender constraints per BCP/profile.
- Never grant scopes beyond approved grants and policies.
- Must be revoked when grants/devices are revoked per system mechanisms.

### A User Approved a Spoofed Client: What to Do?

1. Let the user **disconnect the authorized app**, identifying the exact Client registration, scopes, resources, tenant, and timestamp.
2. AS invalidates related **grants/refresh tokens** and evaluates revoking issued access tokens.
3. For malicious Clients, **suspend/block registration** and inspect other users' affected grants.
4. Inspect AS logs for **token issuance**, API calls, data exports, and sensitive activity; keep raw tokens/secrets out of incident reports.
5. Assess **unexpired JWT access tokens**: if the RS validates signature/`exp` offline, revoking grants at the AS **does not immediately invalidate old tokens**.
6. Apply introspection/denylists/policy state, short TTLs, or RS revocation notifications matched to architecture and risk.
7. Notify users via official channels, patch client verification/UI workflows, and add alerts.

### Distinguishing Actions

| Action | What Changes | What Must Not Be Assumed |
|---|---|---|
| **Close consent tab** | Ends current viewed interaction. | Not approval; does not automatically revoke prior grants. |
| **Click Deny** | Rejects current authorization transaction. | Does not necessarily erase other old consents. |
| **RP Logout** | Ends Client-side session. | Does not automatically revoke access/refresh tokens at AS. |
| **OP/AS Logout** | Ends OP authentication session. | Does not by default revoke all Clients' grants. |
| **Revoke/disconnect Client** | Revokes grants/refresh tokens per policy. | Does not automatically invalidate issued JWTs if RS validates offline. |
| **Block Client registration** | Blocks new transactions/issuance for Client per policy. | Does not erase data the Client previously downloaded. |

## 22. Audits, Telemetry, and Detecting Spoofing

Systems cannot rely solely on user reports. The AS needs telemetry spotting **anomalous scope asks, lookalike apps, approve/deny ratios, and high failure counts**.

### Safe Security Event to Record

~~~json
{
  "event": "oauth.consent.decision",
  "authorization_server": "https://auth.example.test",
  "client_id": "spend-insights-web",
  "client_review_state": "approved",
  "resource": "orders-api",
  "requested_scope_count": 1,
  "granted_scope_count": 1,
  "tenant": "tenant-a",
  "decision": "approved",
  "policy_version": "v18",
  "correlation_id": "corr-example-123"
}
~~~

Audit templates need not carry full user identifiers, raw scope values, or device metadata; logged detail must align with privacy policy. When recording `sub`, tenant, or identifying attributes for investigations, enforce access control and retention limits.

### Signals Worth Watching

- Multiple Clients using names/logos **closely resembling** a verified app.
- Newly registered Clients suddenly requesting `payments:refund`, `reports:export`, or `offline_access` at scale.
- Unexplained spikes in **consent approvals** following email/messaging campaigns.
- Users reporting receiving pairing links/device codes they **did not initiate**.
- Surges in authorization requests with bad `redirect_uri`, mismatched `state`, or rapid Client metadata edits.
- CSRF failures, frame/CSP violations, XSS attempts, or out-of-transaction form posts.
- APIs seeing bursts of access tokens from new Clients with sensitive scopes or cross-tenant data queries.

### Avoid Turning Audits into Token Leaks

Never log:

~~~text
Authorization: Bearer <ACCESS_TOKEN>
Authorization: Basic <CLIENT_CREDENTIALS>
refresh_token=<REFRESH_TOKEN>
code=<AUTHORIZATION_CODE>
device_code=<DEVICE_CODE>
Cookie: as_session=<SESSION>
CSRF raw token / PKCE raw verifier
~~~

Log validation status, error codes, **non-credential** fingerprints/versions, client IDs, policy decisions, and correlation IDs as needed.

## 23. Test Matrix for Protecting the Consent UI Against Spoofing

Assume trusted AS `https://auth.example.test`, Client `spend-insights-web` registered for `orders:read` on `orders-api` in tenant A, and `user-123` has not yet consented to the new Client.

| Case | Expectation | Test Goal |
|---|---|---|
| Valid Client, resource/scope, user session | AS displays verified consent. | Baseline flow. |
| Nonexistent Client ID | AS rejects; never renders "verified" app. | Registration trust. |
| Disabled Client sends authorization request | AS grants nothing. | Registration lifecycle. |
| New app mimics verified financial app name | Reviewed/blocked or marked unverified per policy. | Client impersonation. |
| Client sends `publisher_status=verified` | AS hides badge without independent verification. | Metadata trust. |
| Logo URI points to metadata/internal IP | Never fetches blindly; SSRF prevented. | Image metadata safety. |
| Client name contains HTML/script | UI escapes/sanitizes; no script execution. | Stored/reflected XSS. |
| Attacker page frames consent in iframe | Browser blocks via `frame-ancestors`/XFO per policy. | Clickjacking defense. |
| CSP sets `frame-src` yet omits `frame-ancestors` | Test detects missing anti-framing protection. | Distinguish CSP directives. |
| Allow form sent via GET | Mutates no grant; design must fail. | Safe HTTP semantics. |
| Consent POST missing valid CSRF token | AS rejects. | CSRF defense. |
| POST has valid CSRF yet transaction belongs to another session user | AS rejects. | Transaction/user binding. |
| Form POST swaps client ID to `attacker-client` | Transaction client remains unchanged. | Distrust browser fields. |
| Form POST injects `payments:refund` scope | Injected permission never granted. | Scope integrity. |
| Form POST swaps tenant A to tenant B | Tenant/grant unchanged; rejects conflict. | Tenant isolation. |
| Tenant admin bans app while user views consent | Never grants violating new policy. | Revalidate current policy. |
| User clicks Deny | Returns `access_denied` if callback valid; issues no grant. | Denial respected. |
| User closes tab/times out without clicking | Never auto-approves. | No implicit consent. |
| Simultaneous double Allow submit | One valid decision; never mints extra grants/codes violating policy. | Atomicity/replay. |
| Two tabs with different scopes | Each tab sticks to its own transaction. | Multi-tab isolation. |
| Unregistered Client redirect URI | AS sends no response to that URI. | Code leakage prevention. |
| Client callback gets wrong `state` | Client rejects response. | OAuth response binding. |
| Authorization code from another tx + bad PKCE verifier | AS rejects code exchange. | Code injection prevention. |
| Client uses valid PAR/JAR yet asks disallowed scopes | AS withholds forbidden scopes. | Request integrity ≠ authorization. |
| User runs app inside native WebView harvesting passwords | Fails assessment under native OAuth model. | Browser trust boundary. |
| Device flow code from stranger without user initiation | UX/guidance and policies block consent phishing. | User-initiated pairing. |
| QR `verification_uri_complete` goes to consent without code confirmation | Test evaluates remote phishing risk. | Device confirmation. |
| UI says "read only" yet AS grants write | Test fails. | UI-to-grant consistency. |
| OIDC `prompt=none` when fresh consent required | Returns fitting error, never auto-approves. | No-UI never bypasses. |
| Tenant A old consent applied to tenant B | No unconditional reuse. | Grant context binding. |
| User revoked grant, Client sends old refresh token | AS rejects refresh per state. | Revocation. |
| Unexpired JWT access token post-revoke, RS checks offline | Documents revocation limit; never claims instant block. | Token lifecycle realism. |
| Access token `aud=billing-api` sent to Orders | Orders rejects. | Audience check. |
| Access token `scope=orders:read` yet order in another tenant | Orders rejects. | Object-level authorization. |
| BFF enables CSRF on consent yet disables across rest of app | Test spots remaining endpoint/cookie exposure. | Security chain coverage. |
| Consent page loads script from uncontrolled CDN | CSP/asset security test flags and restricts. | Supply-chain/XSS risk. |
| Logs hold raw codes/tokens/session cookies | Test fails; redact prior to telemetry. | Secret leakage prevention. |
| AS receives burst of lookalike Client names | Rate-limit/review/alert triggers per policy. | Detect impersonation patterns. |

**Tests must tie UI outcomes to actual AS grants/tokens and RS data enforcement.** A screenshot showing a "nice-looking" consent page proves neither valid callbacks, sound policies, nor replay-safe bearer tokens.

## 24. Self-Practice Scenarios

**Scenario A — Website has HTTPS and exact logo.** User clicks a link to a page with a padlock icon and AS logo, yet the host is `auth-example.test`. May it be treated as the valid AS?

**Explanation:** Never infer from HTTPS/logos. TLS secures the connection to **the contacted host**, not proving that host is the organization's trusted AS. Verify the exact published domain.

**Scenario B — Genuine AS page yet spoofed Client.** User lands on real `auth.example.test` and sees Client "Official HR Security" asking to export reports. Why is this still dangerous?

**Explanation:** Attackers can register Clients with spoofed names/icons. The AS must enforce registration, publisher verification, and scope policies; users need to know **who receives access**, not just which domain authenticated them.

**Scenario C — Tampered form.** Page displays `orders:read`, yet the browser POSTs `payments:refund`. With a valid CSRF token, can the AS grant it?

**Explanation:** No. CSRF is only one check. The AS must match approved scopes against the **original transaction and current policy**, distrusting browser inputs.

**Scenario D — Legitimate iframe?** A partner portal wants to embed the consent page inside an iframe and asks the AS to drop `frame-ancestors`. Should you immediately agree?

**Explanation:** No. Clickjacking can trick users into unintended Allow clicks. Block framing by default; any exception needs threat modeling, tight source allowlisting, and compensating controls.

**Scenario E — Is `state` enough for CSRF?** A BFF verifies `state` on callbacks, yet the AS's `POST /consent/decision` endpoint skips CSRF/session binding checks. Is this safe?

**Explanation:** No. Client `state` protects callbacks; the AS still must protect consent actions within the user's session.

**Scenario F — Does PAR/JAR mean an app is trustworthy?** A malicious Client sends a JAR Request Object validly signed with its own key. Can the AS skip scope checks and show "trusted app"?

**Explanation:** No. Request integrity proves only that parameters came unaltered from the registered source, never vetting the publisher, resource, or permissions.

**Scenario G — User denies.** A Client receives `access_denied` and silently retries using a service's broad Client Credentials grant to read the user's orders. What is wrong?

**Explanation:** This bypasses authorization boundaries and creates a confused deputy vulnerability. The user withheld delegated grants; service tokens do not authorize exposing data to that user/Client.

**Scenario H — XSS via app name.** Client name contains `<img onerror=...>` and the backend renders it unescaped. If the browser runs the script, what happens?

**Explanation:** Scripts running in the AS origin can rewrite content or submit forms using session privileges. Enforce escaping/sanitization, CSP, metadata controls, and minimal scripting.

**Scenario I — Two consent tabs.** User opens one tab for `orders:read` and another for `reports:export`. The AS stores one global `currentConsent` variable and grants the second tab's scopes when the user approves the first tab. How to fix?

**Explanation:** Each transaction must hold its own ID/state bound to session, client, scope, and TTL. Never use global state or pick the latest transaction arbitrarily.

**Scenario J — Device flow from unsolicited phone call.** A stranger sends code `ABCD-EFGH` asking the user to open the genuine AS. The user isn't pairing a TV. Should they enter it?

**Explanation:** No. That code may belong to an attacker's flow; entering and consenting hands tokens to the attacker's device. Approve only self-initiated transactions matching codes on real devices.

**Scenario K — Revoked consent, unexpired token.** User disconnects a Client while a JWT access token has 10 minutes left; RS checks only signature/`exp`. Can the token still work?

**Explanation:** Possibly. Revoking the grant at the AS does not delete offline JWT copies. Enforce short TTLs, RS state/introspection/denylists, or appropriate revocation mechanisms.

**Scenario L — Consented scope yet wrong order owner.** Token carries `aud=orders-api` and `scope=orders:read`, yet the user reads another tenant's order. Must the RS serve data because Allow was clicked?

**Explanation:** No. Consent bounds what the Client asked for; the RS still enforces owner/tenant checks on records. A valid scope never equates to object authorization.

## Checklist for Protecting Consent UI Against Spoofing

1. **Clear AS origin:** trusted issuer and fixed HTTPS domain, protected by TLS/HSTS per context; distrust fake pages despite logos or padlocks.
2. **Trusted client registration:** review names/logos/publishers/redirect URIs, blocking homographs/app impersonation and sensitive scopes.
3. **Distrust self-declared metadata:** verified badges issued strictly by AS; scope labels from AS/RS contracts; sanitize external URLs/images.
4. **Render UI from trusted transaction:** client, subject, tenant, resource, scopes, and issuer/redirect/PKCE context already verified by AS.
5. **Display real permissions:** read/write/delete/export, offline rights, and resources, distinguishing old scopes from newly requested ones.
6. **Provide clear Deny:** zero dark patterns, zero silent auto-approval; support accessibility and consent withdrawal.
7. **Block XSS/HTML injection:** context-appropriate escaping, `textContent`, sanitization when needed, CSP, and restricting third-party scripts.
8. **Block clickjacking:** `frame-ancestors 'none'` or tightly controlled allowlists, appropriate X-Frame-Options; never substitute `frame-src`.
9. **Protect Allow/Deny forms:** POST + CSRF/session binding/Origin checks per policy; never mutate grants via GET.
10. **Bind single-use transactions:** user, tenant, client, redirect, resource, requested/approved scopes, TTL, anti-replay/atomicity.
11. **No elevation from forms:** AS re-validates policy; issues only valid subsets or rejects per profile; distrusts browser-sent `client_id`, `scope`, `tenant_id`.
12. **Protect OAuth responses:** registered redirect URIs, state/issuer binding, Authorization Code + PKCE; never redirect errors/codes to unverified URIs.
13. **Use PAR/JAR where fitting:** reduces authorization request tampering while still enforcing Client and consent checks.
14. **Standards-compliant native/device flows:** system browsers + PKCE for native; AS confirmation of user code/device/Client for device grants.
15. **Admin/tenant policies:** only authorized principals approve matching scopes; never treat "admin" in an app name as a trust signal.
16. **Protect tokens post-grant:** proper access/refresh/ID token separation, TTLs, scopes/audiences, secure storage, revocation, and sender binding where needed.
17. **RS still enforces data access:** issuer, signature/introspection, audience, token type, scope, and owner/tenant/object checks.
18. **Audits and incidents:** monitor client impersonation, consent anomalies, CSRF/XSS/frame violations; redact codes/tokens/secrets.
19. **Test negative paths:** fake origins, malicious metadata, iframes, CSRF, tampered scopes, multi-tab, redirect injection, device phishing, revocation, and BOLA.

## Key Takeaways

**A consent screen is trustworthy only when UI origin, Client identity, permission copy, and grant transactions are all controlled.** Two major traps exist: **spoofed AS websites** can deceive users, and **impersonating Clients on the genuine AS** can receive valid tokens if registration/consent policies are weak. The AS must present **accurate Client, account/tenant, resource, scopes, and long-lived access**, block clickjacking/XSS/CSRF, bind approval forms to **verified authorization transactions**, and ignore browser-supplied scope escalations. Redirect URIs, `state`, PKCE, PAR/JAR, and device-code confirmation secure specific protocol links, yet **never replace informed approval and AS policies**. Post-consent, **access tokens still require exact issuer/audience/scope and Resource Servers still enforce object-level authorization**; revoking consent/grants must tie into refresh/access token lifecycles and replay defenses.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252)
- [RFC 8628 — OAuth 2.0 Device Authorization Grant](https://www.rfc-editor.org/rfc/rfc8628)
- [RFC 9101 — JWT-Secured Authorization Request (JAR)](https://www.rfc-editor.org/rfc/rfc9101)
- [RFC 9126 — Pushed Authorization Requests (PAR)](https://www.rfc-editor.org/rfc/rfc9126)
- [RFC 9207 — Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 7591 — OAuth 2.0 Dynamic Client Registration Protocol](https://www.rfc-editor.org/rfc/rfc7591)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [OpenID Connect Core 1.0 — Consent, prompt and offline_access](https://openid.net/specs/openid-connect-core-1_0.html)
- [OWASP — OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- [OWASP — Clickjacking Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Clickjacking_Defense_Cheat_Sheet.html)
- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html)
- [Spring Security Reference — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
