# User Consent

In the **Authorization Server** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, this lesson explains **consent** in OAuth 2.0: how the Authorization Server (AS) lets users know which application is requesting which permissions, allows them to approve or deny, and how that decision is used when issuing an **opaque access token**. The lesson also connects consent with **scope, audience, lifetime, revocation, token introspection, caching**, and fault-tolerance requirements when designing a secure authentication and authorization system.

This lesson helps answer four practical questions:

1. How does consent differ from logging in and from an API's decision on whether to allow access?
2. What information must the AS verify and display before the user agrees?
3. How is an approval stored, reused, scoped, changed, or revoked?
4. When approval is revoked, how are already-issued access tokens — especially opaque tokens with introspection — affected?

## 1. What is consent?

**Consent** (permission approval) is the decision of an authoritative entity, typically the **Resource Owner**, allowing an OAuth client to access specific resources or perform defined actions within a clearly presented scope. In OAuth UIs, consent commonly appears as a prompt asking: "Application X wants to read your order list. Allow?".

For example: a user is using the **Expense Reporter** app, which requests the `orders:read` permission for **Orders API** to summarize expenses. The AS can authenticate the user, verify the client's identity, check policies, and display a screen for the user to choose **Allow** or **Deny**.

**Consent is not synonymous with authentication**:

- **Authentication**: the AS verifies *who is logging in*, e.g., via SSO session, password, MFA, or another method.
- **Consent**: after identifying the subject, the AS checks *whether that person agrees to grant the requested access scope to the client*.
- **Authorization at the Resource Server**: when the client calls an API, the RS evaluates *whether the token is valid, intended for this API, has an appropriate scope, and has permission for the specific resource*.

Clicking **Allow** does not turn every API request into a valid one. Even when the AS records consent, the client still needs the AS to issue a token with the right scope/audience; the RS must verify the token and enforce resource access policy.

### Consent does not always have a screen

OAuth 2.0 allows the AS to determine the Resource Owner's authorization through **direct interaction or other mechanisms**, provided those mechanisms align with security policies and system agreements. For example:

- **Third-party apps** requesting to read personal data usually need a clear consent screen.
- **Trusted internal apps** may be permitted by organizational policy without showing a prompt every time, when permissions are validly pre-configured.
- **Apps that already have valid consent** may not need to show the screen again if the current request falls within the approved scope and policy allows reuse.
- **Client Credentials Grant** is a workload authorization model; in the token issuance flow there is no interactive user to click consent. Permissions are configured via prior policy/authorization.

Therefore, distinguish **a validated authorization decision** from **a consent prompt screen**. The absence of a prompt does not mean the AS skips authorization.

## 2. Role of the Authorization Server in consent

The AS orchestrates the authorization decision before issuing tokens. In this lesson:

| Component | Role in the consent flow |
| --- | --- |
| **Resource Owner** | Person or entity authorized to decide whether to grant a client access to corresponding resources |
| **OAuth Client** | Application requesting access; declares scope/resource per the OAuth contract |
| **Authorization Server** | Authenticates Resource Owner when needed, identifies client, enforces policies, prompts/records consent decisions, issues authorization codes and tokens |
| **Resource Server** | Provides APIs and protects data; verifies tokens, audience, scope, and actual permissions |
| **Consent store / Grant store** | Stores approved scopes and authorization state for AS lookup/reuse/revocation |

The AS must simultaneously answer these questions:

1. Is the client registered, active, and permitted to use this OAuth grant?
2. Is the logged-in user authorized to grant that type of access?
3. Are the requested scope and resource/audience within what the AS permits?
4. Is there already a suitable and still-valid consent decision?
5. Is there a rule forcing a re-prompt, e.g., requesting new scopes or a security policy change?
6. If the user agrees, how will the AS store proof and restrict the issued tokens?

**The AS should not grant permissions merely because a client sends a set of scopes on its own.** The scope in an authorization request is a **request**, while the granted scope must pass through AS policy, Resource Owner authority, and consent (when applicable).

## 3. Consent in the Authorization Code Flow

The most common flow with user interaction is the **Authorization Code Grant**, usually combined with **PKCE**. The OAuth client redirects the user to the AS authorization endpoint to sign in and consent before receiving an authorization code.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as OAuth Client
    participant AS as Authorization Server
    participant CS as Consent / Grant Store
    participant RS as Resource Server

    U->>C: Chọn kết nối tài khoản
    C->>AS: Authorization request + scope + resource + PKCE + state
    AS->>AS: Kiểm tra client, redirect_uri, chính sách và phiên đăng nhập
    AS->>CS: Tra cứu consent còn hiệu lực
    alt Consent còn hiệu lực và có thể tái sử dụng
        AS->>AS: Áp dụng phạm vi đã được chấp thuận và chính sách hiện hành
    else Chưa có consent hoặc cần hỏi lại
        AS-->>U: Hiển thị client, scope/resource và lựa chọn
        U->>AS: Cho phép hoặc Từ chối
        alt Từ chối
            AS-->>C: Redirect error=access_denied + state
        else Cho phép
            AS->>CS: Lưu quyết định consent/grant
        end
    end
    opt Chỉ khi AS phê duyệt yêu cầu ủy quyền
        AS-->>C: Redirect authorization code + state
        C->>AS: Đổi code tại token endpoint + PKCE verifier
        AS->>AS: Kiểm tra code, client, PKCE, scope và chính sách
        AS-->>C: Opaque access token với quyền được cấp
        C->>RS: API request + access token
        RS->>AS: Token introspection
        AS-->>RS: active và metadata được phép
        RS->>RS: Kiểm tra audience, scope và policy tài nguyên
        RS-->>C: Kết quả được phép hoặc từ chối
    end
```

The diagram illustrates a common path. In practice, if consent is already recorded and allowed to be reused, the AS may skip showing a prompt; if the login session has expired, the AS may have to re-authenticate before asking for consent.

### Step 1 — Client sends authorization request

Abbreviated example, formatted across multiple lines for readability:

```http
GET /authorize?response_type=code
    &client_id=expense-reporter
    &redirect_uri=https%3A%2F%2Fexpense.example.test%2Fcallback
    &scope=orders%3Aread
    &resource=https%3A%2F%2Forders.example.test%2F
    &state=<unpredictable-state>
    &code_challenge=<pkce-code-challenge>
    &code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

The lines above only illustrate parameters; **the actual HTTP request must be joined into a valid single-line URL**, properly URL-encoded. Values inside angle brackets are placeholders, not real keys/tokens.

Key parameters:

| Parameter | Meaning |
| --- | --- |
| `response_type=code` | Requests the Authorization Code Flow |
| `client_id` | Registered OAuth client identifier |
| `redirect_uri` | Where the AS returns the authorization response; must be checked against registration |
| `scope` | Permissions the client proposes, e.g., `orders:read` |
| `resource` | Specifies target Resource Server per RFC 8707 when supported by AS |
| `state` | Random value generated by client to correlate response with request, helping prevent CSRF |
| `code_challenge`, `code_challenge_method=S256` | PKCE data to bind the authorization code to the client initiating the flow |

**The AS must verify the client and redirect URI before using that URI for redirection**. If `redirect_uri` is invalid, do not send authorization codes or error/token info to an arbitrary URL chosen by an attacker.

### Step 2 — AS authenticates user and checks context

The AS must ensure the login session has sufficient assurance per resource policy. If the user is not logged in, the AS authenticates them. If the requested scope carries high risk, the AS may require re-authentication or MFA.

A user having just logged in successfully **does not prove that user agreed** to let Expense Reporter read orders. These are two separate decisions.

### Step 3 — AS evaluates the request before displaying

Before presenting the screen, the AS typically must compute the **grantable** permission set:

```text
requested_scopes = {orders:read, orders:write}
registered_scopes = {orders:read}
owner_allowed_scopes = {orders:read}
policy_allowed_scopes = {orders:read}

grantable_scopes =
  requested_scopes
  INTERSECT registered_scopes
  INTERSECT owner_allowed_scopes
  INTERSECT policy_allowed_scopes
```

The example shows the AS cannot let the user grant `orders:write` if the client is not registered for it or policy disallows it. Depending on the contract, the AS may **reject the entire request** or require the client to request an appropriate scope again. If the AS allows a narrower scope, the UI and token response must reflect **the actual granted permissions**, avoiding misleading the user.

## 4. Designing a clear and secure consent screen

The consent screen is where the user makes a meaningful decision. The AS should present permission scope in easy-to-understand yet accurate language.

Example:

> **Expense Reporter wants to access data in Orders**
>
> Application: **Expense Reporter** — registered by **Example Software**.
>
> **Requested permission:** Read order history (`orders:read`).
>
> The application can view orders your account is permitted to access. The application is not allowed to modify or delete orders with this permission.
>
> **Allow** / **Deny**

Real UIs may provide links to privacy policies, developer info, validity periods, how to revoke access, and how to contact support.

### What should be shown

1. **Exact application requesting permissions:** name, publisher, and client identity taken from AS-controlled registration records, not blindly trusting labels supplied arbitrarily in the request.
2. **Specific permissions:** translate technical scopes into sentences describing actions and access levels. E.g., `orders:read` → "Read order history".
3. **Target of access:** when there are multiple APIs, indicate the relevant system/resource; avoid bundling permissions of multiple resources into one vague description.
4. **Consenting subject:** currently logged-in account, tenant, or organization being represented, especially if the user has multiple accounts.
5. **Clear choices:** both Allow and Deny are easy to understand, without designs pressuring the user to allow.
6. **Existing vs. new permissions:** if the client only requests an additional scope, highlight the new scope instead of making the user re-approve everything without distinction.
7. **Risk information:** permissions affecting sensitive data or write operations need to be expressed clearly enough.

### What should not be done

- Displaying "The app has full access" for a very narrow scope, or conversely writing "read-only" when the token is also granted write permission.
- Letting the application supply its own consent HTML, redirects, or permission description strings uncontrolled by the AS.
- Using misleading logos/domains or client names resembling trusted apps without verification.
- Pre-selecting **Allow** by default or hiding the Deny option.
- Using the consent screen to collect passwords/secrets of third-party apps or asking the user to copy an access token.
- Treating consent as a guarantee that the app will never misuse data. OAuth consent defines authorization scope; data usage still depends on policies and enforcement outside the protocol.

**This is both a security and user-experience decision.** Unclear content or prompt abuse can lead users to consent out of habit without understanding what permissions they are granting.

## 5. How does consent differ from scope and audience?

**Scope** describes the type of API action/access, while **audience** identifies the API or resource the token is intended for. **Consent** is the authorization decision for those scopes in the context of the subject and client.

Suppose Expense Reporter requests:

```text
client_id = expense-reporter
scope     = orders:read invoices:read
resource  = Orders API và Billing API
```

The AS must check whether both resources are allowed; depending on profile and security requirements, it may issue **separate tokens for each resource**. A client being permitted to read orders does not mean the corresponding token can be used at Billing API.

| Factor | Question it answers | Cannot replace |
| --- | --- | --- |
| Consent | Has the authorized party agreed to grant this permission to the client? | User authentication, AS/RS policies |
| Scope | What kinds of operations does the token permit? | Audience, record-level checks |
| Audience / resource | Which Resource Server is the token meant for? | Scope, tenant permissions |
| Expiry | How long is the token valid? | Revocation, business permissions |
| Object/tenant policy | Is the subject allowed to access this exact data? | Consent and scope |

For example, the user gave Expense Reporter the `orders:read` scope. If the app calls `GET /orders/123` but order 123 belongs to another account, the RS must still reject it.

**Consent is not the final authorization decision for every data object.** A user cannot "consent" to grant an app permission to view data that they themselves do not own or are not allowed to view.

## 6. Storing and reusing consent decisions

The AS often needs to know which scopes a subject has already permitted a client for, to avoid unnecessary re-prompting. Decisions can be stored in a **consent store** or **authorization grant store**.

An illustrative data schema:

| Field | Purpose |
| --- | --- |
| `consent_id` | Identifier of the consent record |
| `subject_id` | Subject who made or is represented by the decision |
| `client_id` | Client granted permission |
| `tenant_id` / `organization_id` if any | Organizational context where the decision is effective |
| `resource_ids` / `audiences` | Resources/APIs permitted for access |
| `granted_scopes` | Approved scopes |
| `obtained_at` | Timestamp of approval |
| `expires_at` if any | Expiration time of the consent decision |
| `revoked_at` | Timestamp when consent was revoked |
| `policy_version` / `display_version` | Version of policy and presented description |
| `grant_id` | Links consent to the related authorization grant, token, or refresh token |

This is **an implementation model**, not a mandatory OAuth schema. Records can be encrypted, partitioned by tenant, or stored in a dedicated grant management mechanism.

Example application structure:

```json
{
  "consent_id": "consent-781",
  "subject_id": "user-123",
  "client_id": "expense-reporter",
  "resource_ids": ["orders-api"],
  "granted_scopes": ["orders:read"],
  "obtained_at": "2030-01-01T10:00:00Z",
  "expires_at": "2030-04-01T10:00:00Z",
  "revoked_at": null,
  "policy_version": "orders-consent-v3"
}
```

Timestamps in the example are illustrative only. **Consent expiry, authorization grant expiry, refresh token expiry, and access token expiry are distinct concepts**; they can differ significantly.

### When can the AS reuse consent?

The AS can reuse consent if all of the following hold simultaneously:

1. Same **subject, client, and tenant/resource context**.
2. Requested scopes lie within the already-granted and still-valid scopes.
3. Client remains valid, is not blocked, and current policy still permits the corresponding access.
4. No new requirement for re-authentication or re-consent due to risk, permission changes, or regulations.
5. The consent decision has not been revoked and has not expired per policy.

Do not check consent with an overly broad condition like "this user once approved an app" while ignoring `client_id` or `resource_ids`.

### One-time consent vs. persistent consent

Some systems use consent only for **a single authorization request**, while others record long-lived consent for subsequent token requests. Policy must define:

- Should the decision be stored long-term?
- Which scopes are allowed to be stored long-term, and which must re-prompt?
- When logging out of the AS, does consent expire? Do not assume logout always revokes all saved consents.
- When the user switches accounts/tenants, is the old decision still applicable?
- Where can users view and revoke connected apps?

## 7. Incremental consent: when a client requests additional permissions

An app can start with minimal permissions and later ask for additional permissions when a new feature truly needs them. This is **incremental authorization/consent**.

Example:

1. Initially: Expense Reporter only requests `orders:read` to summarize expenses. The user agrees.
2. Weeks later, the user selects a note-syncing feature; the app additionally requests `orders:write`.
3. The AS must treat `orders:write` as a **permission expansion** request, verify the client and policy, and ask for new consent if applicable.
4. If the user denies the new scope, the AS must not silently grant `orders:write`. The prior `orders:read` permission may continue or be adjusted depending on policy.

```mermaid
flowchart TD
    A["Client yêu cầu phạm vi truy cập"] --> B["AS kiểm tra client, resource, scope và chính sách"]
    B --> C{"Scope mới có nằm trong consent còn hiệu lực?"}
    C -->|Có và chính sách cho phép| D["Có thể sử dụng consent hiện có"]
    C -->|Không| E["Hiển thị quyền mới cần cấp"]
    E --> F{"Người dùng có chấp thuận?"}
    F -->|Không| G["Từ chối yêu cầu mở rộng quyền"]
    F -->|Có| H["Lưu quyết định consent theo phạm vi được chấp thuận"]
    D --> I["Tiếp tục OAuth flow để cấp quyền/token phù hợp"]
    H --> I
```

**Principle of least privilege**: do not request write permissions upfront merely because "they might be needed in the future". Also consider prompt frequency; newly requested permissions should tie to an action the user just actively initiated so the context is clear.

## 8. What happens when the user denies consent?

If the user denies or the AS decides not to grant access, the AS must not issue an authorization code or access token for the denied permissions.

In the Authorization Code Flow, if the authorization request passed client verification and **a valid redirect URI**, the AS usually returns an error result to the client's callback:

```http
HTTP/1.1 302 Found
Location: https://expense.example.test/callback?error=access_denied&state=<original-state>
```

The client must compare the returned `state` with the value created and saved earlier; if mismatched, do not continue processing. The app should communicate the denial in clear language, letting the user return or choose another feature.

**Do not redirect to an unverified `redirect_uri` just to return an error.** When the callback URL itself is unsafe, the AS must handle the error on the AS side rather than sending information to an untrusted address.

Several other situations to distinguish:

| Situation | Appropriate outcome |
| --- | --- |
| User clicks Deny | Authorization error such as `access_denied` when redirect is safe |
| Scope exceeds permissions or client is disallowed | AS rejects request or handles per policy; does not grant excessive permission |
| Spoofed Client ID/redirect URI | Do not redirect to arbitrary URL; reject and log security event |
| User leaves the consent page | Do not create an implicit "allow" decision; authorization request may expire |
| Consent exists but policy changed | Re-evaluate permissions/re-prompt consent per rules |

## 9. After consent: the Authorization Server issues an opaque access token

Consent is **an input to the authorization decision**, not an access token. Once there is a valid authorization code and the client exchanges the code properly, the AS can issue an opaque access token.

Example token response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opaque-token-value",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
```

In a stateful opaque token architecture, the AS typically:

1. Verifies the authorization code, client, PKCE verifier, and token issuance policy.
2. Confirms the grant/consent is still valid at issuance time.
3. Generates an unpredictable opaque access token value using a CSPRNG.
4. Records trusted metadata: client, subject, scope, audience, lifetime, grant/consent link, and revocation status.
5. Returns the token over TLS after the required state has been persisted according to the system's consistency model.

Illustrative state record example:

```text
token_lookup_id = HMAC(server_secret, raw_access_token)
client_id       = expense-reporter
subject_id      = user-123
grant_id        = grant-781
consent_id      = consent-781
scope           = [orders:read]
audience        = [orders-api]
issued_at       = 2030-01-01T10:05:00Z
expires_at      = 2030-01-01T10:20:00Z
revoked_at      = null
```

Storing a fingerprint/HMAC instead of the raw token is a **design choice** to reduce the risk of leaking bearer tokens in the datastore, not a mandatory requirement of RFC 6749. Specific format and metadata depend on the AS.

### Long-lived consent while access token lives only 15 minutes?

Completely possible. **Consent** represents an authorization decision that can remain valid longer, whereas an **access token** is a temporary credential to call APIs. When an access token expires, the client can only request a new token via a grant supported by the AS and current policy; valid consent does not mean the client skips other auth/grant requirements.

If the AS issued a refresh token per policy, the client can use the refresh token to obtain a new access token without showing consent every time, provided the grant/consent remains valid and security conditions are satisfied.

In **OpenID Connect**, `offline_access` and certain `prompt=consent` rules affect requesting offline/refresh tokens per OIDC. These are **extension specifications**, not mandatory parameters or scopes applying identically in every pure OAuth 2.0 system.

## 10. Resource Server continues verifying token and permissions

After being issued the token, Expense Reporter calls the API:

```http
GET /v1/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opaque-token-value
```

With opaque tokens, the RS does not rely on "decoding" the string. The RS calls introspection per **RFC 7662** over a secure channel, using dedicated credentials:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opaque-token-value&token_type_hint=access_token
```

If the token is active, the AS may respond:

```json
{
  "active": true,
  "client_id": "expense-reporter",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456900
}
```

Values are illustrative only. According to RFC 7662, `active` is the core field, while metadata beyond `active` depends on AS policy and the RS's read permissions. The RS still must verify:

- The token is still valid and the introspection result comes from a trusted AS.
- `aud` matches **Orders API**.
- `scope` contains the `orders:read` permission required by the endpoint.
- `user-123` actually has permission to read order number `123` per data policy.

**User consent is not a guarantee that all orders are accessible to them**. The RS must prevent cross-user and cross-tenant access.

If the token is revoked or expired, introspection typically returns `{"active": false}`. Network errors/HTTP 5xx during introspection do not mean the token is valid; the RS must handle them safely per policy.

## 11. Revoking consent and revoking tokens are two tasks that need coordination

A user can visit the **Connected Apps** page and choose "Stop allowing Expense Reporter to access Orders". This is revoking consent or the authorization grant per AS policy.

Revoking consent raises an important operational question: **do previously issued tokens remain active?**

A system can handle this by:

1. Marking the consent/grant as revoked in the state store.
2. Preventing the client from using the corresponding grant/refresh token to request new access tokens.
3. Invalidating unexpired opaque access tokens linked to the grant if policy requires early termination of access.
4. Updating or emitting introspection cache-eviction events, if supported by the system.
5. Recording audit events sufficient for investigation without leaking raw tokens.

**Do not assume deleting a consent record automatically revokes all unexpired access tokens.** This depends on how the AS links and evaluates tokens, grants, and consents. If the AS only checks consent at token issuance time and not during introspection, already-issued tokens can continue operating until they expire or are revoked separately.

### Comparing three lifecycles

| Object | Purpose | When expired/revoked |
| --- | --- | --- |
| **Consent** | Records the authorization scope approved by the user/subject | Must not continue relying on that consent to grant new permissions |
| **Refresh token** if any | Credential for the client to request new access tokens | Cannot be used to request new tokens if revoked/expired |
| **Access token** | Credential to call the Resource Server | RS must reject once no longer active, accounting for cache and sync latency |

### Example of revocation and caching

Suppose:

- 09:00:00: RS introspects token and receives `active: true`, caches result for 20 seconds.
- 09:00:03: User revokes consent. AS marks the grant revoked and has a policy to invalidate related access tokens.
- 09:00:05: Client calls the API again. If the RS has not received invalidation, the stale cache **can** lead to accepting the request.
- After cache expires or is cleared: RS re-introspects, AS returns `active: false`, and RS rejects.

Thus, **effective revocation latency** depends on cache TTL, token store propagation, and invalidation mechanisms. Never promise "clicking revoke makes every RS block instantaneously" if infrastructure uses caching.

RFC 7009 defines the token revocation endpoint; **removing consent in an app** and **sending a token revocation request** are operations that may be related but are not identical in API and scope of impact.

## 12. Admin consent and acting on behalf of an organization

In enterprise environments, there may be **admin consent**: an administrator authorized by the organization to approve certain apps/permissions for users or tenants.

However, **admin consent is not a mandatory universal behavior of OAuth 2.0 core**. It is a way identity/organizational systems implement authorization policy. The AS must clearly define:

- Who has authority to approve for the organization? Which scopes/resources are they allowed to approve?
- Does the decision apply to one person, a group, or the whole tenant?
- Can users individually deny or revoke?
- When an administrator loses their role or the organization changes policy, how do previously approved grants remain valid?
- Which scopes are sensitive enough to require separate approval?

Do not assume any admin consent for `orders:read` automatically allows a client to access every tenant or every Resource Server. Organizational permissions must have **clear boundaries** and the RS still checks permissions on actual resources.

### Consent and machine-to-machine

With the **Client Credentials Grant**, there is no user consent screen directly in the token issuance flow. Access permissions are typically approved via client registration, IAM administration, admin consent workflows, or policy preauthorization.

Tokens issued via client credentials represent client/workload permissions; the RS **must not assume `sub` is a logged-in user**. Do not use a machine-to-machine token to "act on behalf of a user" if the API requires an end-user authorization context.

## 13. Specific security threats at the consent step

| Threat | Attack or mistake | Mitigation |
| --- | --- | --- |
| **Consent phishing** | Client spoofs trusted app name/logo, requests sensitive scopes | AS controls client info, verifies developers, clarifies permissions |
| **Scope escalation** | Client requests extra unregistered/unapproved scopes | Check requested scope against allowed scope and policy |
| **Redirect URI attack** | Attacker redirects authorization response to another domain | Validate exact redirect URI against registration and OAuth policy |
| **CSRF at authorization callback** | Client processes responses out of flow | Use `state` binding request/response, PKCE, and proper session controls |
| **Authorization code interception** | Stealing code before client exchanges for token | Use PKCE `S256`, single-use code, short lifetime, TLS |
| **Clickjacking** | User tricked into clicking allow inside a malicious iframe | Anti-framing headers like CSP `frame-ancestors`; UI protection |
| **Consent fatigue / dark pattern** | Prompting repeatedly or emphasizing the Allow button | Request minimal permissions, clear context, prominent Deny button |
| **Cross-tenant consent confusion** | Tenant A consent applied to tenant B | Include subject/client/tenant/resource in decision key |
| **Consent store tampering** | Attacker expands granted scopes | Protect DB/backups, restrict write access, audit changes |
| **Incomplete revocation** | Deleting consent while tokens stay valid long after | Design grant/refresh/access token revocation and cache invalidation |
| **Token leaked in logs/callback** | Credential copied and abused | HTTPS, keep codes/tokens out of logs; protect redirects/callbacks |
| **Introspection error passed through by RS** | RS treats outage as valid token | Fail closed when no valid cached result exists |

### Binding consent to the authorization request

The AS must bind the consent decision to the exact authenticated request: `client_id`, redirect URI, Resource Owner, resource, scope, login session, and other critical data. Do not accept an unprotected POST "approve=true" and apply it to another request.

The consent UI typically uses its own session and anti-CSRF token. `state` belongs to the flow between the OAuth client and AS; it **does not by itself replace** CSRF protections for the AS's internal forms.

### Avoid confusing with "consent = guarantee of data-usage policy"

Scope and consent primarily govern **API access permissions**. They do not by themselves enforce data rules after an application has received and saved a copy. Deleting exported data, data retention, or legal conditions may require mechanisms outside OAuth.

## 14. Fault tolerance of the consent service

The consent screen, grant store, and token issuance can all lie on the critical path of the authorization flow.

| Failure | Reasonable handling |
| --- | --- |
| Cannot read consent store | Do not assume the user agreed; ask to retry when system is ready |
| Writing consent fails | Do not issue authorization code/token based on a decision not adequately persisted by design |
| Writing consent succeeds but response is lost | Handle controlled request retries; avoid expanding permissions or creating uncontrolled duplicate records |
| Revocation event has not reached RS | Accept defined cache TTL bounds or use confirmed invalidation if high risk requires |
| Scope/audience policy unreachable | Do not silently grant overly broad default scopes |
| AS/introspection fails | RS uses only unexpired cached entries per policy; otherwise temporarily deny access |

Techniques such as timeouts, bounded retries, circuit breakers, replication, and state observability are essential. **Do not retry a consent request by automatically choosing "Allow" on the user's behalf**; if a decision must be requested again, present the proper screen and safe context.

### Consistency when saving consent and issuing grants

Suppose the AS saves consent successfully but fails before issuing the authorization code. The decision may remain in the consent store per the system's retention policy. This does not mean the client received an authorization code or token, and retrying must not produce broader permissions than approved.

For multi-transaction steps, design idempotency or appropriate recovery mechanisms, while never allowing an authorization code to be exchanged multiple times. **Consent operations and access token issuance have separate lifecycles**, yet must remain linked for safe revocation.

## 15. Logging, auditing, and verifying consent

Useful audit fields, subject to data protection requirements:

- Event timestamp, request ID, and client identity.
- Verified subject/tenant, aligned with personal data policies.
- Requested resource and scopes versus actually approved scopes.
- Outcome: approved, denied, consent reused, re-prompted, or revoked.
- Version of displayed information or decision policy, if needed for accountability.
- Link to grant ID/consent ID and actor performing revocation.

**Do not log** raw authorization codes, access tokens, refresh tokens, PKCE verifiers, client secrets, session cookies, or unnecessary private data. For tracing, use request IDs and controlled internal record IDs.

### Minimum testing

| Scenario | Expected result |
| --- | --- |
| Client requests scope outside allowed scope | AS rejects/limits per policy; does not over-grant |
| User selects Deny | No authorization code/token issued for that request |
| User approves `orders:read` | Issued token does not include `orders:write` when unapproved |
| Valid `orders:read` consent, same client/resource | Can be reused if policy allows |
| Client additionally requests `orders:write` | Must re-check policy and request new consent if required |
| Client A's consent used for Client B | Must not apply |
| Tenant A's consent used for Tenant B | Must not apply |
| `redirect_uri` mismatches registration | Do not redirect authorization response to wrong address |
| Authorization callback has mismatched `state` | Client does not process as success |
| Consent form lacks CSRF protection | Request rejected |
| Consent revoked, client requests new token under old grant | AS rejects per revocation policy |
| Old revoked access token, RS re-introspects | `active: false` per AS policy |
| Old revoked access token, RS still caches active | Behavior within designed TTL/invalidation bounds |
| Consent store disconnected | AS does not implicitly approve; returns appropriate error |
| Token `active: true` but wrong audience | RS rejects |
| Token has right audience/scope but wrong order owner | RS rejects |

## 16. End-to-end scenario: Expense Reporter connects to Orders API

**Goal:** user `user-123` permits a third-party app to aggregate order expenses, read-only, at Orders API.

**Main flow:**

1. Expense Reporter starts Authorization Code Flow with PKCE, requesting `orders:read` and resource Orders API.
2. AS checks client, redirect URI, user session, allowed scopes, and audience.
3. AS displays consent: "Expense Reporter wants to read order history". The user selects **Allow**.
4. AS records consent bound to `user-123`, `expense-reporter`, `orders-api`, and `orders:read`.
5. AS issues an authorization code bound to client/PKCE and subsequently issues an opaque access token with a 15-minute TTL upon valid code exchange.
6. Expense Reporter calls `GET /v1/orders/123`. Orders API introspects the token and verifies `active=true`, audience `orders-api`, scope `orders:read`, then confirms order 123 belongs to `user-123`.
7. Expense Reporter wants to delete an order and requests scope `orders:delete`. AS checks policy and new consent; does not self-elevate from read scope to delete.
8. The user revokes permissions from the "Connected Apps" page. AS invalidates the grant and related tokens per policy, preventing unauthorized new token requests.
9. RS rejects the inactive token once valid cache expires or is invalidated. If the AS temporarily fails and the RS has no valid evidence left, the RS does not open access on its own.

**Edge cases:** If the user selects Deny in step 3, the AS returns an authorization error when a safe redirect URI exists. If the user approves but saving consent fails, the AS must not treat approval as complete to open access beyond verifiable state.

## 17. Consent with opaque tokens vs. JWT

| Perspective | Opaque access token + introspection | Locally verified JWT access token |
| --- | --- | --- |
| Where does consent happen? | At AS during authorization flow | Also at AS during authorization flow |
| What does consent decide? | Scope AS is permitted to grant to the client | Same; grant does not depend on token format |
| Where does RS get scope/audience? | Metadata returned by AS via introspection or verification contract | Claims signed in JWT after RS verifies signature and policy |
| How does revoking consent affect old tokens? | AS can make tokens inactive; takes effect at RS per introspection/cache | Signed JWT does not change itself; usually needs short TTL, denylist, or extra lookup |
| Availability when AS fails | RS may depend on AS if introspection cache expires | RS usually verifies locally while keys/config remain suitable |
| Resource authorization responsibility | RS still must check audience, scope, object/tenant policy | RS still must perform the same checks |

**Consent is part of the OAuth authorization flow, not an exclusive feature of opaque tokens.** The main difference appears when enforcing changes or revocations: opaque tokens typically allow the AS to update centralized state reflected on fresh introspection, though caching can introduce delay.

## 18. Self-check questions

1. Does a user logging in successfully at the AS imply they have consented to a third-party client? Why or why not?
2. Does `orders:read` consent allow the client to call an endpoint requiring `orders:delete`?
3. Why must the AS check `client_id`, scope, and audience against registration records before displaying consent?
4. If a client requests a new permission weeks later, when does the AS need to require incremental consent?
5. From which source must the consent screen obtain client names and scope descriptions to mitigate consent phishing?
6. If consent has been revoked while the opaque token is still cached at the RS, what risk arises?
7. Why might revoking consent, revoking a refresh token, and revoking an access token require three different actions?
8. Does admin consent automatically allow a client to read every resource of every user in an organization?
9. If the AS loses connection to the consent store, can it "default to allow" to increase availability?
10. A token is introspected by the AS as `active: true`; what else must the RS check?

### Takeaways

**Consent** helps the Resource Owner understand and approve the access scope proposed by an OAuth client. The **Authorization Server** is responsible for authenticating the subject when needed, verifying the client, enforcing scope/audience policies, and storing and applying the consent decision before issuing tokens. Consent can be recorded or reused per policy; an interactive screen is not mandatory in every OAuth grant.

When using **opaque access tokens**, the RS verifies validity via **introspection**, then still must check scope, audience, and resource permissions. Consent revocation must be coordinated with grants, refresh tokens, access tokens, and caches so permission changes take effect within designed limits.

### Standard references

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Resource Owner model, authorization endpoint, authorization code, and error handling.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): PKCE protecting authorization code exchange.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection, `active`, and metadata.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token usage at Resource Server.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation interface.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience when requesting permissions.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security recommendations.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): extension features related to `prompt=consent` and `offline_access` in OIDC.
