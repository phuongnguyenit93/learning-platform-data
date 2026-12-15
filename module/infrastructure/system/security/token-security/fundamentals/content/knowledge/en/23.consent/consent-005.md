# Third-Party Consent

A third-party application named `Invoice Companion` wants to read orders in a user's account to generate invoice reports. The application redirects the user to the order platform's authorization server (AS). On an AS-controlled page, the user sees the prompt: **"Allow Invoice Companion to read orders?"** and can approve or deny.

If the user clicks **Allow**, the AS may record an **authorization grant** for a specific **client ID**, **scope** set, and **resource**. However, this **does not mean** the third party becomes the account owner, can call every API, can retain data indefinitely, or bypasses authorization checks at the resource server. Once the AS issues an access token, the resource server still must verify the issuer, audience, scope, expiration, and permissions on each object.

This lesson belongs to the **Consent** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. The focus is **third-party consent in OAuth 2.0/OpenID Connect (OIDC)**: who is authorized to approve, the consent screen, scopes/audiences/resources, consent records, incremental and offline access, differences from authentication and legal consent, **OAuth consent phishing** risks, revocation mechanisms, JWTs/opaque tokens, refresh tokens, Java/Spring Security examples, and a test suite.

## 1. What Is Third-Party Consent?

In OAuth terms, **third-party consent** is the process where a resource owner or authorized principal agrees to let a **third-party-operated OAuth client** request access to protected resources, within the scope and policies of the authorization server.

Example:

| Component | Illustrative Example | Meaning |
|---|---|---|
| **Resource owner** | `user-123` belonging to `tenant-a` | Authorized to decide within permitted data/tenant bounds. |
| **OAuth client** | `invoice-companion` | Third-party application requesting permissions. |
| **Authorization server** | `https://id.example.test` | Authenticates parties, processes consent/grants, and issues tokens. |
| **Resource server** | `https://api.example.test/orders` | Orders API; verifies tokens and data permissions. |
| **Requested scope** | `orders.read` | Action the client requests to be granted. |
| **Resource/audience** | `orders-api` | API expected to receive the access token. |

**Consent is not an access token.** The consent decision is one part of the authorization process; the token is a credential issued by the AS within permitted limits. Consent is also not a guarantee that every subsequent third-party request will be permitted.

### What Questions Must Consent Answer?

1. **Who** is requesting permissions? Client ID, publisher, redirect URIs, and client registration status.
2. **Who** is deciding? AS-authenticated user/admin holding authority over the resource.
3. **Which permissions** are requested? Scopes and their sensitivity levels.
4. **Which resources** are affected? Audience, resource, tenant, and associated data.
5. **For how long**? Grant lifecycle, offline access, access-token TTL, refresh-token policy.
6. **How to revoke**? Managing connected apps, revoking grants/tokens, and data deletion policies.

Not every OAuth grant displays an interactive consent screen. The AS can apply pre-existing grants, organizational policies, or pre-authorized rights depending on context and client type.

## 2. Roles and Trust Boundaries

OAuth 2.0 distinguishes four roles: **resource owner, client, authorization server, and resource server**. OIDC adds **OpenID Provider (OP)** and **Relying Party (RP)** for identity authentication; an OP may simultaneously act as an AS.

```mermaid
flowchart LR
    U[Resource Owner] -->|Reviews and decides| AS[Authorization Server / OP]
    C[Third-party OAuth Client] -->|Authorization request| AS
    AS -->|Authorization code / token per grant| C
    AS -->|Consent record| G[(Grant Store)]
    C -->|Access token| RS[Orders Resource Server]
    RS -->|aud / scope / owner / tenant policy| D[(Protected data)]
```

**A third-party app does not necessarily run a third-party authorization server.** It requests permissions through the platform's **official AS**. Having the genuine login domain, HTTPS, and an access token signed by the real AS **does not itself prove the requesting client is trustworthy**.

An OAuth client may simultaneously be an OIDC RP: the **ID token** lets the client identify the signed-in user; the **access token** is sent to the API matching the intended audience. APIs must never accept ID tokens instead of access tokens merely because both came from the same OP.

## 3. How Do First-Party and Third-Party Clients Differ?

**First-party** typically means an app operated by the same organization as the platform; **third-party** means an external developer or partner app. This is a product/policy classification, **not a mandatory field in OAuth Core**.

| Criterion | First-Party | Third-Party |
|---|---|---|
| Operator | Same known team/organization. | External developer or organization. |
| Registration & trust | May undergo internal approval. | Typically requires app review, publisher verification, and permission limits. |
| Consent UI | May apply less-interactive policies. | Must transparently show client, permissions, and data. |
| Scope/audience validation | **Still required**. | **Still required**. |
| Data risk | Intra-organization leaks/privilege abuse. | Leaks and off-purpose external data usage. |
| Revocation | By grant/token/session. | Requires explicit connected-app revocation for users/admins. |

Never say "first-party should skip audience checks", nor "verified partners can request any scope". Publisher trust and resource permissions are two separate decisions.

## 4. Consent Differs from Authentication, Authorization, and Legal Consent

| Concept | Main Question | Common Pitfall |
|---|---|---|
| **Authentication** | Who is the logged-in user? | Login succeeded ⇒ every app can read data. |
| **OAuth consent** | Does the principal approve this client requesting these scopes? | Clicking Allow ⇒ unlimited rights. |
| **Authorization grant** | On what protocol/policy basis does the AS issue tokens? | Every grant always requires a fresh consent popup. |
| **Token authorization** | What audience/scope/expiry does the issued token carry? | Client-requested scope = granted scope. |
| **Resource authorization** | Is the request allowed on this specific record/tenant? | Valid token ⇒ can read all data. |
| **Personal data processing consent** | Is there a valid legal basis to process personal data? | OAuth Allow automatically satisfies all data-protection laws. |

**OAuth consent does not automatically equal valid consent under personal data laws.** Requirements around purpose, transparency, choice, withdrawal, and retention depend on applicable laws/processing activities and require separate assessment. An app holding a valid OAuth grant can still violate data-usage terms if it processes data beyond authorized purposes.

## 5. Authorization Code + PKCE with Third-Party Consent

A modern implementation for web/SPA/mobile clients is the **Authorization Code flow + PKCE** with a trusted AS.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant C as Invoice Companion
    participant AS as Authorization Server
    participant RS as Orders API
    U->>C: Choose to connect Orders
    C->>C: Generate state, code_verifier / S256 challenge
    C-->>B: Redirect authorization request
    B->>AS: response_type=code, scope=orders.read
    AS->>AS: Validate client/redirect/resource/scope
    AS->>U: Authentication if needed and consent screen
    U->>AS: Allow or Deny
    AS-->>B: Redirect code + state or access_denied
    B->>C: Callback
    C->>C: Verify state, issuer, transaction
    C->>AS: Token request: code + PKCE verifier
    AS-->>C: Access token with granted scope/aud
    C->>RS: GET Orders, Bearer access token
    RS->>RS: Validation and tenant/object permissions
    RS-->>C: Data or denial
```

**The consent screen is controlled by the AS**, not a spoofed UI drawn by the app itself. The client may explain why it wants access before redirecting, yet **cannot conclude on its own that the AS granted permissions**.

### Why Are the Other Layers Still Necessary?

- **`state`** binds callbacks to transactions, mitigating CSRF/login injection.
- **PKCE S256** mitigates authorization code interception.
- **Exact redirect URI** and **issuer binding** prevent codes from going to/coming from attacker hosts.
- **Client authentication** (for confidential clients) verifies the client at the token endpoint.
- **Consent decision** establishes which rights the principal approved per AS policy.
- **RS validation** ensures tokens match source/audience/scope and requests satisfy object permissions.

Valid consent cannot cure open redirects, missing PKCE, or skipped audience validation.

## 6. What Should a Good Consent Screen Display?

Illustrative example:

```text
Invoice Companion wants to access Orders data

Application: invoice-companion
Publisher: Partner Example (show Verified only when verified by AS)
Account: user-123, tenant-a
Resource: Orders API

Requested permissions:
  [x] View order list (orders.read)

Not requested:
  [ ] Approve orders (orders.approve)
  [ ] Process payments (payments.charge)

Duration:
  Session access and offline rights per current policy

[Do not allow]     [Allow]
```

This is a **conceptual screen**, not mandated wording across all OAuth providers.

Things to avoid:

- Labeling "Basic access" when it includes write/delete/sensitive export rights.
- Burying offline/refresh token requests in hard-to-spot footnotes.
- Spoofing official app names or logos without publisher verification.
- Hiding the deny button or coercing users to agree to "keep your account".
- Using identical labels for scopes with vastly different risk levels.
- Omitting which tenant or organization the app is requesting access to.

**Scope taxonomy underpins consent UI.** If the AS only defines `full_access` across every operation, presenting minimal transparent permissions becomes nearly impossible.

## 7. Requested, Approved, and Granted Scopes Differ

A third-party client may send:

```text
scope=openid profile orders.read orders.approve
```

After policy/user decisions, the AS approves only:

```text
scope=openid profile orders.read
```

Provider-dependent outcomes:

- The AS **rejects the entire request**, e.g., the user declined a mandatory part.
- The AS **grants a narrower subset** if design supports partial grants.
- The AS **requires admin** approval for privileged scopes.
- The AS grants only rights permitted by client registration, user authority, and resource policy.

A token response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ACCESS_TOKEN_PLACEHOLDER",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders.read"
}
```

**Requested scope ≠ granted scope.** Under RFC 6749, when issued scopes differ from requested scopes, the AS must report the actual scope in the appropriate response parameter. The RS must verify the token/introspection metadata, **never trusting scope strings put into the authorization URL by the client**.

### Scopes Do Not Implicitly Include One Another

| Scope | Capability Evaluated | Not Implicitly Granted |
|---|---|---|
| `orders.read` | Read orders within scope. | Approving or exporting all data. |
| `orders.write` | Edit orders per policy. | Implicitly includes `orders.approve`. |
| `orders.approve` | Approve per business rules. | Bypassing monetary limits/assignments. |
| `orders.export` | Export permitted data. | Exporting the entire tenant. |
| `payments.read` | View payment details. | Executing payments. |
| `payments.charge` | Initiate payments per policy. | Managing all payment accounts. |

Treat scopes as case-sensitive **sets of values**. Never use `rawScope.contains("orders.read")` because `orders.read-all` would falsely match.

## 8. Audience and Resource Bound Where Tokens Can Be Used

**Scope** answers "what is the token considered for?", whereas **audience** answers "which resource server is intended to receive the token?".

A profile-compliant JWT access token payload may contain:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-123",
  "client_id": "invoice-companion",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1795410600
}
```

This is **only illustrative JSON**, not a signed JWT. The Payments API must reject a token with `aud=orders-api` even if issued by the same AS.

### Resource Indicators (RFC 8707)

If supported by the AS, authorization requests can carry resource identifiers:

```text
response_type=code
client_id=invoice-companion
scope=orders.read
resource=https://api.example.test/orders
state=RANDOM_STATE
code_challenge=PKCE_S256_CHALLENGE
code_challenge_method=S256
```

The AS must verify the client is allowed to request tokens for that resource; a client-sent parameter **cannot compel the AS to grant arbitrary audiences**. The RS ultimately trusts `aud` from the verified token, never inferring it from the request.

**Tenant differs from audience:** a token meant for Orders API with `orders.read` must still be rejected if the client accesses orders in another tenant without permission. Token signatures do not replace object-level authorization.

## 9. OIDC `prompt=consent` and `prompt=none`

OIDC extends Authentication Requests with the `prompt` parameter.

| Value | Purpose | Limits |
|---|---|---|
| `prompt=consent` | Asks OP to prompt consent per OIDC rules. | Does not bypass AS policy or auto-issue tokens. |
| `prompt=none` | Demands no interactive UI be displayed. | If consent interaction is needed, may return `consent_required`. |
| `prompt=login` | Asks OP to reauthenticate the user. | Authentication does not replace consent. |
| No `prompt` | OP applies existing session, grant, and policy. | Does not mean every request is silently approved. |

Example:

```text
response_type=code
scope=openid profile orders.read
prompt=consent
state=STATE_FOR_TRANSACTION
nonce=NONCE_FOR_LOGIN
code_challenge_method=S256
```

**OIDC `nonce` binds the ID token to the authentication request, not proving the user granted scopes.** ID tokens go to the RP; access tokens go to resource APIs.

If `prompt=none` cannot grant permissions without showing UI, the OP can return:

```text
error=consent_required
```

The client must switch to an appropriate interactive authorization flow, never treating the error as granted consent. Sending `prompt=consent` **is merely a request to the OP**; it does not turn a third-party client into an authorized party.

## 10. Incremental Authorization: Requesting Permissions Only When Needed

**Incremental authorization** is the strategy of requesting additional permissions when the user invokes the relevant feature, rather than demanding every scope on initial sign-in.

| Stage | Feature | Corresponding Scope |
|---|---|---|
| Initial connection | Read orders to generate invoices | `orders.read` |
| User chooses export | Export report | `orders.export` |
| User enables approval | Approval workflow | `orders.approve` plus extra policy |
| Payments unused | Omit Payments permissions | Do not request `payments.charge` |

Benefits: easier to explain, fewer excess permissions, and smaller blast radius if the app/token is compromised.

Notes:

- Not every AS supports partial/incremental grants with identical semantics.
- When permissions change, the AS may issue a new token/grant; clients must not concatenate scope strings from two tokens.
- If the user declines an added scope, the client must keep the new feature disabled without inferring rights from old grants.
- Old consent may be reused per policy for matching client/subject/resource/scopes, yet never silently expanded.
- Each subsequent token still carries its own TTL, audience, and granted scopes.

**Never build a loop pressuring the user to agree** by relentlessly popping up consent screens after every Deny click.

## 11. Offline Access and Refresh Tokens in Third-Party Consent

A third-party app wanting to sync orders while the user's browser is closed may need a **refresh token**. In OIDC, the `offline_access` scope expresses the need for out-of-session access under OP rules.

```text
response_type=code
scope=openid orders.read offline_access
prompt=consent
client_id=invoice-companion
state=STATE_FOR_TRANSACTION
code_challenge_method=S256
```

OIDC imposes conditions on `offline_access`, including `prompt=consent` unless another valid basis/policy permits standard processing. **Simply adding `offline_access` does not guarantee the OP issues a refresh token.**

| Credential | Lifecycle | Related Consent Decision |
|---|---|---|
| Access token | Typically short-lived. | Constrained by granted scope/audience. |
| Refresh token | Can outlive a single browser session. | Must comply with offline access/grant policy, rotation/revocation. |
| Consent record | Can be retained by AS per policy across multiple token issuances. | Does not automatically expire alongside access tokens. |
| ID token | For OIDC RP to verify identity. | Not a token for APIs to check permissions. |

When a user logs out of the OP, third-party refresh tokens are **not automatically** revoked immediately. Users need a way to inspect/revoke connected apps, and the AS must enforce grant/refresh-token policies.

For public clients holding refresh tokens, the OAuth 2.0 Security BCP requires rotation or sender-constraining per profile, and the client still requires secure storage.

## 12. What Must Consent Records Bind To?

An AS consent ledger model can contain:

| Field | Purpose |
|---|---|
| `grant_id` | Internal grant identifier for audit/revocation. |
| `issuer` | AS responsible for the grant. |
| `subject_id` | Authenticated resource owner. |
| `client_id` | Registered OAuth client. |
| `tenant_id` / `organization_id` | Organizational boundary per policy. |
| `resource/audience` | APIs covered by the grant decision. |
| `approved_scopes` | Exact scopes actually approved. |
| `purpose_version` | Product purpose notice/UI version. |
| `approved_at` | Approval timestamp/method. |
| `expires_at` / `review_at` | Grant expiry or re-review timestamp. |
| `grant_status` | ACTIVE, SUSPENDED, REVOKED, EXPIRED. |
| `policy_version` | Policy version active when issued. |
| `audit_ref` | Event correlation ID, containing no raw tokens. |

This is a **reference schema**, not an RFC 6749 structural requirement. An AS may use another database layout, yet must prevent mixing consents across **different client IDs even with identical names/logos**, across tenants, subjects, or resource scopes.

### Grants Are Not Tokens

```text
Consent: ACTIVE, orders.read, client=invoice-companion, tenant-a

Access token #1: 10-minute TTL
Access token #2: 10-minute TTL, minted via valid refresh
Refresh token family: independent state/rotation
```

An expired access token **does not automatically cancel consent**. A revoked consent **does not automatically make an unexpired self-contained JWT fail at the RS** if the RS checks only signatures/expiry without grant status lookups.

## 13. How Does the Authorization Server Verify Consent?

An authorization flow must ensure:

1. **Client registration:** valid client ID, grant types, redirect URIs, and security status.
2. **Authenticated approver:** authenticated resource owner/admin with proper authority.
3. **Requested scope/resource:** within client allowed scopes/resources and approver rights.
4. **Consent transaction:** tightly bound session, CSRF protection, issuer, client, scopes, and redirect.
5. **Grant reuse:** only when prior grant is active and policy permits equivalent scope.
6. **UI:** truthful app identity, permissions, and clear offline terms.
7. **Decision:** Allow/Deny verified from the exact consent transaction, never trusting client-manipulated bodies.
8. **Persistence:** save bounded grant, audit trail, and revocation support.
9. **Token issuance:** scope/audience never exceed granted set; verify code/PKCE/client upon exchange.
10. **Ongoing enforcement:** refreshes, revocation, client suspension, tenant changes, and RS permissions.

```mermaid
flowchart TD
    REQ[OAuth authorization request] --> CL{Valid client / redirect?}
    CL -- No --> DENY[Deny]
    CL -- Yes --> OWN{Owner authenticated and authorized?}
    OWN -- No --> LOGIN[Authentication / policy gate]
    LOGIN --> OWN
    OWN -- Yes --> A{Scopes and resources allowed?}
    A -- No --> DENY
    A -- Yes --> OLD{Prior grant sufficient and still valid?}
    OLD -- Yes --> ISSUE[Authorization code / token per grant]
    OLD -- No --> UI[Display consent UI]
    UI --> CHOICE{Approver accepts?}
    CHOICE -- No --> NO[access_denied]
    CHOICE -- Yes --> SAVE[Save bounded grant + audit]
    SAVE --> ISSUE
```

This diagram **does not force every AS to render an identical screen**; reusing prior grants, admin approval, step-up, and re-prompting depend on product and policy.

## 14. Reusing Prior Consent Without Expanding Permissions

An AS may remember prior consent to reduce repeated Allow clicks. However, reuse should occur only when:

- Same **issuer + client ID + subject + tenant**.
- Resource/audience matches the prior grant.
- Requested scopes do not exceed approved scopes.
- Grant remains ACTIVE, not suspended/revoked/expired.
- Policy/purpose/client trust level has not changed in a way requiring re-prompting.
- No new interaction trigger such as `prompt=consent` or step-up exists.
- Approver still holds organizational authority.

For example, client A's `orders.read` grant must never be reused for **client B sharing the same display name**. Tenant A consent must never apply in tenant B.

**An SSO session differs from a consent record.** A user may already be logged into the OP yet not have approved a new app. Conversely, active consent does not mean the AS must demand password re-entry every time it issues a token.

## 15. User Denies Consent: Handled Differently from Revoking an Old Grant

When a user clicks Deny on an authorization request with a valid redirect URI, the AS may return:

```http
HTTP/1.1 302 Found
Location: https://invoice.example.test/oauth/callback?error=access_denied&state=STATE_PLACEHOLDER
```

The client must validate `state`/issuer/transaction in the error callback and refrain from calling the token endpoint without a code. It may explain that the feature cannot run without permissions, yet must not trap the user in an infinite approval loop.

**One Deny click does not necessarily revoke all older consents/grants** for the same client. The AS and UI must separate **denying an additional permission request** from **revoking an existing connection**.

If `redirect_uri` is invalid, the AS **must not** deliver codes/errors to that redirect URI. With OIDC `prompt=none` when consent is required, `consent_required` signals that interaction is needed.

## 16. Revocation: Revoking Consent Differs from Revoking a Token

Suppose the user wants to disconnect Invoice Companion. Several layers apply:

| Layer | Action Needed | What Must Not Be Inferred |
|---|---|---|
| Consent/grant | Transition grant to REVOKED, stop issuing rights per policy. | All old tokens vanish automatically. |
| Refresh-token family | Invalidate associated refresh tokens to block new access tokens. | Data already downloaded by the app is deleted. |
| Access token | Apply token revocation/introspection/denylist per profile. | Self-contained JWTs fail immediately if RS lacks state checks. |
| Connected-account state | Halt syncing, delete local app-held credentials. | Partner complied with all retention terms. |
| Data copies | Separate deletion and retention policies. | Token revocation automatically erases copied data. |

**RFC 7009** defines a token revocation endpoint, yet **revoking a token does not automatically cause every AS to delete the consent record**. Design grant-level revocation, refresh families, access-token invalidation, and propagation latency to the RS explicitly.

### Self-Contained JWTs After Revocation

If the RS checks only signature, issuer, `aud`, scope, and `exp`, an old JWT **may remain accepted until expiration**. Blocking early requires stateful checks: `jti` denylists, grant status lookups, introspection, or equivalent designs.

### Opaque Tokens and Introspection

The RS can query the AS via RFC 7662:

```json
{
  "active": false
}
```

Once the AS marks the token inactive, the RS must deny. However, **caching `active=true` introspection results** can delay revocation detection; define cache latency/TTL explicitly.

### Already-Exported Data

A third-party client that already downloaded reports/records may keep copies on its own servers. OAuth revocation **blocks future access**, never deleting previously downloaded data. Deletion requests, retention policies, partner contracts, and data audits are required if product/law demands them.

## 17. Consent Phishing: Users Granting Access to Malicious Clients

**OAuth consent phishing** can happen **directly on the AS's genuine consent page**. Attackers register an OAuth client or hijack an existing app, trick users into granting broad permissions, and obtain valid protocol-compliant tokens.

A scenario:

1. An app mimics `Invoice Companion Official` while its client ID belongs to the attacker.
2. It requests `orders.export`, `payments.charge`, or offline access even though viewing reports needs far less.
3. Users receive messages like "Verify now or your account will be locked."
4. The browser lands on genuine `id.example.test` with valid TLS.
5. Users log in and click Allow without inspecting scopes/publisher.
6. The AS issues protocol-valid tokens, yet to the **attacker's client** under misgranted permissions.
7. The attacker accesses data within the granted audience/scopes.

**PKCE, TLS, JWT signatures, and `state` may work flawlessly yet still fail to stop users from approving malicious apps.** Those tools protect the protocol, not vetting publisher intent.

### Warning Signs

| Indicator | Risk |
|---|---|
| Unverified app/publisher, name/logo mimicking official app. | Client identity spoofing. |
| Requests full data read for a tiny described feature. | Scope overreach. |
| Requests offline access without clear justification. | Persistent post-session access. |
| Urgent coercion, threatening account lock. | Social engineering. |
| Consent appears when user did not initiate connecting an app. | Consent injection/phishing. |
| Redirect URI/domain mismatched with publisher. | Impersonation or code leakage. |

**Never mark a publisher as verified solely from client self-declared metadata.** App review, domain ownership, and publisher verification must rest on genuine processes.

## 18. Mitigating Consent Phishing Risks

### Authorization Server

- Client registration and exact redirect URI checks.
- Classify sensitive scopes, restricting unverified clients.
- Publisher verification/app review for high-risk permissions.
- Consent UI clearly showing client, scope, resource, offline access, and approver.
- Require admin approval/step-up for tenant-wide rights where needed.
- Rate-limit and detect anomalous consent spikes; alert on new grants.
- **Connected apps** page for users/admins to review and revoke.
- CSRF, session binding, and anti-clickjacking on consent interactions.

### Legitimate Third-Party Clients

- Request **least privilege**, using incremental authorization.
- Explain why permissions are needed before redirecting; never spoof AS pages.
- Use Code + PKCE S256, state, issuer binding, exact redirects.
- Protect access/refresh tokens; keep them out of logs/analytics or URLs.
- Respect Deny/Revoke, halt syncing, and handle retention/deletion.
- Never spam consent requests after user denial.

### Resource Server

- Verify JWT/opaque tokens, issuer, type, `aud`, `exp`, and actual scopes.
- Enforce client allowlists/tenant/object ownership per policy.
- Rate-limit exports; audit data accessed after new grants.
- Enforce revocation state where rapid revocation is required.
- Disallow wildcards or broad scopes outside contracts.

## 19. Administrative Consent and Tenant-Wide Permissions

Some enterprise systems support **admin consent**: an authorized administrator approves an app for the organization/tenant. This is a **product-level feature**, not a generic `admin_consent` grant type defined by OAuth 2.0 Core.

| Decision | Authorized Principal | Scope |
|---|---|---|
| User consent | User within allowed permissions. | Personal or user-delegated data/scope. |
| Admin consent | Authenticated admin with tenant authority. | Can be tenant-wide per platform policy. |
| Client authentication | AS verifies OAuth client. | Does not prove user/admin consent. |
| Client Credentials | AS issues token for confidential service. | Requires no per-request user interaction. |

Non-admin users must never forge tenant-wide grants by adding `tenant=all` or admin scopes in requests.

**Tenant A's admin approving access does not grant access to tenant B.** The RS must bind issuer/client/tenant/subject from trusted policy, never trusting a self-asserted `X-Tenant-Id` header.

Admin/tenant policy changes may require reviewing or revoking older grants; never treat a one-time admin approval as immutable forever.

## 20. Java/Spring Security OAuth2 Client: Requesting Permissions Properly

A third-party web backend client can use Spring Security OAuth2 Login/Client:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          invoice-companion:
            provider: orders-op
            client-id: "INVOICE_CLIENT_ID_PLACEHOLDER"
            client-secret: "SECRET_FROM_SECRET_MANAGER"
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope: openid,profile,orders.read
        provider:
          orders-op:
            issuer-uri: "https://id.example.test"
```

Placeholders are not real credentials. Confidential web clients must retrieve secrets from protected stores, never committing them to code. Public SPAs/mobile apps cannot keep static secrets confidential like backends.

Spring Security 6.x example configuring PKCE for OIDC login:

```java
@Configuration
public class InvoicePartnerSecurity {

    @Bean
    SecurityFilterChain webSecurity(
            HttpSecurity http,
            ClientRegistrationRepository registrations) throws Exception {

        DefaultOAuth2AuthorizationRequestResolver resolver =
            new DefaultOAuth2AuthorizationRequestResolver(
                registrations, "/oauth2/authorization");

        resolver.setAuthorizationRequestCustomizer(
            OAuth2AuthorizationRequestCustomizers.withPkce());

        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/", "/health").permitAll()
            .anyRequest().authenticated());

        http.oauth2Login(login -> login
            .authorizationEndpoint(endpoint ->
                endpoint.authorizationRequestResolver(resolver)));

        return http.build();
    }
}
```

Code omits imports and production details. This is the **client flow**, **not the AS consent screen**. Frameworks must be tested for PKCE, `state`, issuer binding, token/ID token validation, sessions, CSRF, authorized-client storage, and exact redirect URIs.

### Requesting Explicit Re-Consent in OIDC

When user re-confirmation is needed, `prompt=consent` can be added via the customizer:

```java
resolver.setAuthorizationRequestCustomizer(builder -> {
    OAuth2AuthorizationRequestCustomizers.withPkce().accept(builder);
    builder.additionalParameters(params ->
        params.put("prompt", "consent"));
});
```

Install this on the resolver **actually wired into the SecurityFilterChain** and verify framework version compatibility. Never force `prompt=consent` on every request merely for third-party integrations; the AS maintains its own policies on grant reuse, consent frequency, and offline rights.

**The client only requests; the AS decides whether consent is valid and whether tokens are issued.**

## 21. Spring Resource Server: Consent Does Not Replace Audience and Scope

Orders API receives Invoice Companion's access tokens. For JWTs, the decoder must verify source and audience in addition to scope:

```java
@Configuration
@EnableMethodSecurity
public class OrdersApiSecurity {

    @Bean
    JwtDecoder jwtDecoder() {
        String issuer = "https://id.example.test";
        String expectedAudience = "orders-api";

        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withIssuerLocation(issuer).build();

        OAuth2TokenValidator<Jwt> standard =
            JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> audience = jwt -> {
            boolean valid = jwt.getAudience() != null
                && jwt.getAudience().contains(expectedAudience);

            return valid
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token", "Audience mismatch", null));
        };

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                standard, audience));
        return decoder;
    }

    @Bean
    SecurityFilterChain api(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/*/approve")
                .hasAuthority("SCOPE_orders.approve")
            .anyRequest().denyAll());

        http.oauth2ResourceServer(rs ->
            rs.jwt(Customizer.withDefaults()));

        return http.build();
    }
}
```

This is an illustrative Spring Security 6.x example, **not production configuration**. Add access-token type/profile checks, signing algorithms, JWKS/caching, expiry, tenant/owner checks, client policy, and revocation. If the AS uses resource URIs as audiences, adjust `expectedAudience` per contract rather than using a request-supplied value.

With opaque tokens, the RS uses trusted introspection, verifying `active`, audience, scope, and data permissions. HTTP 200 from introspection **does not prove a token is active**.

## 22. Java: Managing Grants at the Authorization Server (Pseudocode)

Persisting consent must bind the user's decision to the **verified client, resource, scope, tenant, and transaction**, never trusting a browser POST body to grant maximum privileges.

```java
// Classes/interfaces below are application-defined.
record ConsentGrant(
    String issuer,
    String subject,
    String clientId,
    String tenantId,
    String resource,
    Set<String> approvedScopes,
    String policyVersion
) {}

ConsentGrant approveConsent(
        VerifiedApprover approver,
        RegisteredClient client,
        ConsentTransaction tx,
        Set<String> selectedScopes) {

    requireTrustedTransaction(approver, client, tx);
    requireValidCsrfAndSessionBinding(tx);
    requireApproverAuthority(approver, tx.resource());

    Set<String> grantable =
        new HashSet<>(clientPolicy.allowedScopes(
            client.id(), tx.resource()));
    grantable.retainAll(
        approverPolicy.allowedScopes(approver, tx.resource()));
    grantable.retainAll(tx.requestedScopes());

    if (!grantable.containsAll(selectedScopes)) {
        throw new AccessDeniedException("Scope not grantable");
    }
    if (selectedScopes.isEmpty()) {
        throw new AccessDeniedException("No approved scopes");
    }

    ConsentGrant grant = new ConsentGrant(
        approver.issuer(),
        approver.subjectId(),
        client.id(),
        approver.tenantId(),
        tx.resource(),
        Set.copyOf(selectedScopes),
        currentPolicyVersion());

    consentStore.save(grant);
    auditWithoutSecrets(grant);
    return grant;
}
```

This is **pseudocode**, not a complete Spring Authorization Server API. It assumes the transaction already proved the user **saw and approved the exact scope set**; real code needs anti-replay, CSRF, concurrency control, grant lifecycles, transparent consent UI, and admin policies. Never let browsers submit `selectedScopes` wider than the request/allowlist or swap `clientId`/`resource` inside the transaction.

## 23. Distinguishing Error Codes Across Stages

| Stage | Scenario | Handling |
|---|---|---|
| Authorization request | Invalid client/redirect. | AS rejects; never redirects code/error to untrusted URIs. |
| Consent | User denies. | `access_denied` if callback is valid. |
| OIDC `prompt=none` | Fresh consent needed without UI. | `consent_required` per profile. |
| Code exchange | Code replay, expired, bad PKCE. | Typically `invalid_grant`. |
| Token endpoint | Confidential client auth failed. | `invalid_client`. |
| Resource API | Missing access token. | HTTP `401` with Bearer challenge. |
| Resource API | Wrong issuer, signature, audience, type, `exp`. | Typically `401 invalid_token`. |
| Resource API | Opaque token `active=false`. | Typically `401 invalid_token`. |
| Resource API | Valid token lacking scope. | Typically `403 insufficient_scope`. |
| Resource API | Token has scope yet wrong owner/tenant. | `403` or `404` per policy. |
| Grant management | User/admin revokes consent. | Revoke grant/tokens per revocation contract. |

**Never confuse `access_denied` (user withheld permission) with `invalid_token` at the API.** They belong to different protocol steps.

## 24. Third-Party Consent Test Matrix

Assume trusted AS `https://id.example.test`; client `invoice-companion` allowed only `orders.read` for Orders API; user belongs to tenant A; consent UI and connected-app management exist.

| ID | Scenario | Expected Result |
|---|---|---|
| TC01 | Valid client, user Allows permitted scope. | Bounded grant, code/token per flow. |
| TC02 | User Denies. | No new grant; `access_denied`. |
| TC03 | Unregistered redirect URI. | Never sends code/error to that URI. |
| TC04 | Client name mimics real app yet has different client ID. | Inherits no trust/consent from real app. |
| TC05 | Unverified app requests sensitive scopes. | AS enforces app review/policy/approval. |
| TC06 | Client allowed only `orders.read` requests `orders.approve`. | Never grants scopes beyond policy. |
| TC07 | UI hides `payments.charge` scope. | Product/security review catches violation. |
| TC08 | User Allows read only yet token contains approve. | Issuance security test fails. |
| TC09 | AS issues narrower scope than requested. | Client/RS uses actually granted scope. |
| TC10 | User denies new scope while holding older grant. | Does not automatically revoke old grant; per policy. |
| TC11 | Valid old consent for same client/resource/scopes. | May reuse per AS policy. |
| TC12 | App B shares app A's display name. | Never reuses A's consent for B. |
| TC13 | Tenant A consent yet request targets tenant B. | Blocks cross-tenant grant reuse. |
| TC14 | Requests Payments resource beyond Orders consent. | Must pass required resource policy/consent. |
| TC15 | OIDC `prompt=consent`. | OP applies re-consent rule per profile. |
| TC16 | `prompt=none` when consent interaction required. | `consent_required`. |
| TC17 | Requests `offline_access` without meeting OP rules. | Never auto-issues refresh token. |
| TC18 | Offline access approved and policy permits. | Refresh token issued only when AS allows. |
| TC19 | Callback `state` mismatch. | Client rejects before token exchange. |
| TC20 | Wrong PKCE verifier. | AS rejects `invalid_grant`. |
| TC21 | Callback issuer differs from transaction. | Blocks mix-up. |
| TC22 | Validly signed JWT, `aud=payments-api` sent to Orders. | Orders RS rejects. |
| TC23 | Token has `orders.read` yet route needs approve. | `403 insufficient_scope`. |
| TC24 | Token has right scope yet order belongs to another tenant. | RS denies object-level access. |
| TC25 | OIDC ID token sent to business API. | RS rejects wrong token type/audience. |
| TC26 | Opaque introspection returns `active=false`. | RS rejects. |
| TC27 | User revokes connected app. | Grant invalidated per policy; related issuance blocked. |
| TC28 | Post-revoke, refresh token still exchanges. | Security test detects propagation bug. |
| TC29 | Unexpired access JWT while RS skips grant status checks. | Test reflects revocation latency. |
| TC30 | Introspection cache stays `active=true` post-revoke. | Test TTL and invalidation contract. |
| TC31 | App downloaded data before revocation. | Never assume data was deleted. |
| TC32 | Client secret leaked. | Rotate credential, evaluate tokens/grants. |
| TC33 | Attacker app uses genuine AS consent screen. | Test simulates consent phishing. |
| TC34 | Consent UI hides client identity. | Security/UX review fails. |
| TC35 | Regular user attempts to grant tenant-wide permission. | AS rejects due to missing admin authority. |
| TC36 | Tenant A admin approves yet client calls tenant B. | RS/AS rejects. |
| TC37 | Consent POST form lacks CSRF/session binding. | AS rejects. |
| TC38 | Two concurrent consent callbacks replay transaction. | One-time/atomic handling. |
| TC39 | Grant expired yet client requests silent token. | AS refuses stale grant reuse. |
| TC40 | Client passes resource outside allowlist. | AS rejects/constrains. |
| TC41 | Multi-audience token validly issued. | Verify risk/permissions at each API. |
| TC42 | Logs contain access/refresh tokens, codes, or client secrets. | Log redaction tests fail. |
| TC43 | Spring RS configures only issuer, omitting audience. | Integration test detects missing validator. |
| TC44 | User has SSO yet hasn't consented for client. | Never treat login as authorization. |
| TC45 | Consent active yet access token expired. | RS rejects expired token. |
| TC46 | API adds new route lacking authorization policy. | Default deny. |

### Testing Across Layers

- **AS tests:** app registration, publisher verification, consent decision binding, granted scopes/resources, admin consent, and revocation.
- **Client integration tests:** Code + PKCE, state/issuer, Deny/`consent_required` handling, token storage, and actual scopes.
- **RS tests:** JWT signature/issuer/audience/time/type, opaque introspection, scope, client policy, owner/tenant, and revocation latency.
- **Browser/security tests:** consent phishing, fake publisher, CSRF/clickjacking, form replay, connected-app management.
- **Privacy/ops tests:** export/retention/deletion, refresh-token rotation, secret management, and audit redaction.

Mocking `OidcUser` or Spring Security Test `jwt()` tests route mappings **but proves neither that the AS recorded consent properly nor that the RS verifies real JWT signatures**. Integration tests against trusted AS/JWKS/introspection are essential.

## 25. Secure Auditing and Detecting Anomalous Consent

| Event | Loggable Data |
|---|---|
| `CONSENT_REQUESTED` | Issuer, client ID, requested scopes/resources, subject/tenant ref. |
| `CONSENT_DISPLAYED` | UI/policy version, presented permissions. |
| `CONSENT_APPROVED` | Granted scopes/resources, approver ref, grant ID. |
| `CONSENT_DENIED` | Client, scope, reason category, timestamp. |
| `CONSENT_REUSED` | Grant ID and policy basis. |
| `CONSENT_REVOKED` | Grant ID, initiator, revocation outcome. |
| `TOKEN_ISSUED` | Client, grant ref, audience/scope, safe token reference. |
| `RESOURCE_ACCESS_DENIED` | Verified client/principal, operation, resource, reason code. |
| `APP_REVIEW_REQUIRED` | Publisher/permission risk classification. |

**Never log** raw access tokens, refresh tokens, ID tokens, authorization codes, client secrets, private signing keys, PKCE verifiers, or raw `Authorization` headers. Use correlation IDs/secured digests for investigation instead of storing credentials.

Alert when a newly registered client receives many sensitive scopes, unusual offline grants appear, or a partner bulk-downloads data right after consent. **Never treat every large grant automatically as an attack**, yet review within business context.

## 26. Practice Scenarios

### Scenario A — Genuine AS Yet Spoofed Client

A user receives a link saying "Account will be locked unless verified." It opens real `id.example.test` showing a consent screen requesting `orders.export` and `payments.charge` for an app named similarly to the official app.

**Question:** Since the URL uses the real AS domain, is it safe to click Allow?

> **No.** This may be **OAuth consent phishing**: malicious clients still request permissions via the genuine AS. Verify the app/publisher, inspect scopes, and approve only connections you actively initiated.

### Scenario B — Requested Scope Exceeds Granted Scope

Client requested `orders.read orders.approve`, yet the token holds only `orders.read`.

**Question:** May the approve API rely on the previously requested scope?

> **No.** APIs rely on the verified token/introspection; missing `orders.approve` must result in denial.

### Scenario C — Consent Revoked Yet Refresh Still Works

User disconnects a third-party app; the AS marks the grant REVOKED, yet the token endpoint still lets the refresh token obtain new access tokens.

**Question:** Is revocation complete?

> **No.** Bind grant revocation to refresh-token families and token issuance per policy; test propagation and retries.

### Scenario D — Unexpired JWT After Revocation

RS checks only JWT signature, audience, expiry, and scope; 5 minutes remain on the access JWT when the user revokes.

**Question:** Is the token blocked instantaneously?

> **Not necessarily.** Without denylists/introspection/grant state checks, the token can remain valid until `exp`.

### Scenario E — Tenant A Admin Grants Access

Tenant A's admin approves a partner, yet the client sends `X-Tenant-Id: tenant-b` to read tenant B's data.

**Question:** Should this succeed because an admin approved?

> **No.** Grants must bind to tenant A, and the RS verifies tenant/object policy from trusted sources; self-asserted headers never unlock tenant B.

### Scenario F — App Already Exported Data

Partner downloaded 10,000 orders, and then the user revoked consent.

**Question:** Does OAuth revocation automatically delete exported data?

> **No.** Separate data-retention/deletion workflows and contracts are needed for downloaded copies.

### Scenario G — Client Credentials Without a User

A scheduled worker uses `grant_type=client_credentials` per AS registration, with no interactive user.

**Question:** Is a consent popup required for every token request?

> **No.** Client Credentials uses AS-approved client rights per policy rather than per-request user interaction. Grant/scope/audience checks at the AS and RS still apply.

### Self-Assessment Questions

1. How does a third-party client differ from a third-party AS?
2. How does consent differ from authentication and API authorization?
3. What information must a trustworthy consent screen disclose?
4. How do requested, approved, and granted scopes differ?
5. How does audience differ from client ID and scope?
6. What roles do `prompt=consent` and `prompt=none` play in OIDC?
7. How does incremental authorization shrink blast radius?
8. Why does `offline_access` not automatically guarantee a refresh token?
9. Which fields must bind to a consent record?
10. In what situations is reusing an old grant dangerous?
11. Why can OAuth consent phishing occur right on the genuine AS domain?
12. How do revoking a grant, a refresh token, and a JWT access token differ?
13. Why does revocation not automatically erase partner-downloaded data?
14. Can tenant A's admin grant permissions for tenant B?
15. Which tests verify consent end-to-end rather than just mocking principals?

## 27. Key Takeaways

- **Third-party consent grants permissions scoped by client, subject, scope, and resource**, never unlimited rights.
- **Authentication differs from consent; consent differs from resource authorization.** User login and clicking Allow do not replace RS checks.
- **The AS validates client registration, resource owner/admin authority, scopes/resources, and consent transactions**, issuing only bounded grants.
- **Requested scope is not granted scope.** Clients/RS must act on actual tokens/metadata.
- **Audience constrains which resource server accepts a token; scope constrains actions**, while tenant, owner, and object policies still apply.
- **Authorization Code + PKCE, state, and issuer binding** protect the protocol, yet **do not prevent OAuth consent phishing** when users approve malicious apps.
- **OIDC `prompt=consent`, `prompt=none`, and `consent_required`** govern interaction per OP policy; they never let clients self-grant permissions.
- **Incremental authorization, publisher review, and least privilege** reduce excess rights and risk.
- **Offline access/refresh tokens create long-lived access**, requiring transparency and revocation/rotation support.
- **Consent records, refresh tokens, and access tokens have independent lifecycles**; self-contained JWTs may remain valid post-revocation unless the RS checks state.
- **Connected-app revocation does not erase already-downloaded data**; separate data protection and deletion workflows are needed.
- **Admin consent is a platform capability**, never a license to drop tenant isolation.
- **Secure audits and integration tests** must cover AS, client, RS, revocation, and consent phishing.

### Standards References

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, authorization grants, scopes, and token issuance.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): Authentication Requests, `prompt`, `consent_required`, `offline_access`, and ID tokens.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): protecting authorization codes with S256.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): redirect security, token theft, client/refresh-token protection.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation endpoint and limits.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking `active` token state at the RS.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): `resource` parameter and target audiences.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT issuer, audience, token type, and scope.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): issuer and discovery endpoints.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): preventing mix-up.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449) and [RFC 8705 — OAuth 2.0 mTLS](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained tokens mitigating replay.
- [Spring Security — OAuth 2.0 Login](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/index.html), [OAuth 2.0 Client Core](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/core.html), and [Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): OAuth/OIDC clients, token validation, and API authorization.
