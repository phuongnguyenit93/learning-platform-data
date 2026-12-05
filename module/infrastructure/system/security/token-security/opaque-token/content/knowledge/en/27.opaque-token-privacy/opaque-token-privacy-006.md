# Hiding Client Information

In OAuth 2.0, a **client** is an application requesting resource access; the Authorization Server (AS) issues access tokens, while the Resource Server (RS) validates tokens when APIs are called. **Hiding client information** is a design approach that reduces how much information about **the application, organization, tenant, user, and authorization relationship** is exposed to components that do not truly need to know. The goal is not making clients "completely anonymous," but **limiting visibility and data linkage** according to role, purpose, and access scope.

With **opaque access tokens**, the token string is not a self-decodable claim payload: the AS holds metadata such as `client_id`, `sub`, `scope`, `aud`, `exp`, and revocation state. The RS typically verifies via **OAuth 2.0 Token Introspection (RFC 7662)**. This creates an opportunity for the AS to **return only the metadata needed by that RS**, instead of issuing a self-describing token packed with excess info to every recipient. However, opacity **does not automatically hide everything**: the RS still sees raw tokens, API endpoints, and request payloads; proxies/logs can see requests; the AS still holds token → client mappings and can expose info via introspection if misconfigured.

This lesson belongs to the **Privacy** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, connecting privacy with scope, audience, expiration, revocation, introspection, caching, and fault tolerance. Most information-hiding mechanisms below are **application/AS–RS contract design decisions**, not a universal mandatory option of the OAuth standard.

> **Key point:** **`client_id` is usually a public identifier, not a client secret.** Therefore, "hiding client information" does not mean encrypting `client_id` like a password or skipping client identity verification. What needs protection may be the **relationship between client and user**, which organization owns the client, granted permissions, access history, associated resources, or extra identifying metadata that RSs/proxies/third parties do not need to receive.

## 1. Distinguishing client identifier, client secret, and client information

Three concepts serve completely different purposes:

| Data | Fake example | Nature | How to handle |
| --- | --- | --- | --- |
| **`client_id`** | `sales-portal` | OAuth client identifier; **not a secret** per RFC 6749 | Needed in protocol flows; never use as proof of client authentication |
| **Client secret** | `secret-value-not-shown` | Secret credential of a confidential client when using an appropriate method | Known only to AS/authorized client; never log, never return to unneeded RSs |
| **Client public key/certificate** | JWK or certificate | Public material for verifying signatures or mTLS identity | Shareable under control; private key must be protected |
| **Application name and owner** | "Sales Portal — Partner A" | Metadata identifying partner or application | Disclose to the right party; avoid exposing unnecessary business relationships |
| **`grant_id`, consent history** | `grant-725` | Links user–client–granted permissions | Usually needs protection, restricted queries/retention |
| **User `sub` and tenant** | `user-123`, `tenant-9` | Personal/organizational identifier and context | Restrict per RS, avoid off-purpose cross-linkage |
| **Scope/audience/token usage** | `orders.read`, `orders-api` | Reflects permissions and API surface used by client | Disclose only scopes/audiences needed to enforce policy |
| **Raw opaque access token** | `opq_demo_T1` | Bearer credential unless sender-constrained | Must be secured like a secret, regardless of lacking self-description |

**RFC 6749** states `client_id` is not a secret and must not be used alone to authenticate a client. Even when an app uses an unpredictable UUID as a client ID, anyone seeing it does not gain the right to request tokens or call APIs. Relying solely on the "unpredictability" of `client_id` is a **flawed authentication design**.

**Privacy example:** in a multi-partner platform, merely knowing "user-123 is using `clinic-partner-A` to access `records-api`" can reveal a **sensitive relationship**, even though `clinic-partner-A` itself is not a secret. Therefore, protect the **combination of fields**, not just a single field in isolation.

## 2. Privacy goals must be clearly defined

"Hiding client information" is not an abstract goal. Define **hidden from whom, which fields, for what purpose, and for how long**.

| Observer | Typically needs to know | May not need to know |
| --- | --- | --- |
| **End user on consent UI** | The **real application** requesting access, requested scopes, verified publisher when needed | Client secret, internal shard ID, deployment code |
| **Authorization Server** | Client identity, authentication, grant, token, scope, audience, and revocation state | Not necessarily all RS business data |
| **Resource Server `orders-api`** | Token active, audience, scope, expiry, subject/client attributes **needed for authorization** | Client secret, refresh token, full partner name if unnecessary |
| **Another RS `billing-api`** | Information on tokens intended for it if authorized | Metadata of tokens meant solely for `orders-api` |
| **API gateway/proxy** | Route, validation results gateway is responsible for, correlation ID | Raw tokens in logs, full consent/grant history |
| **Observability/SIEM** | Security events and timing, route templates, statuses, normalized errors | Raw access tokens, refresh tokens, full client–user graph |
| **Unauthorized third parties** | Should not learn token status or authorization relationships | `client_id` linked to user/tenant/token and introspection contents |

**Design principle:** data is disclosed **by task**, not "return every field that exists." One RS may need `client_id` to enforce per-client quotas or policies; another RS may need only `scope`, `aud`, and a subject alias. Never "hide" by stripping fields the RS genuinely needs, causing broken authorization or implicit allow.

## 3. Threat model: how can information be inferred?

An observer does not need to steal the client secret to infer client–user relationships:

```mermaid
flowchart LR
    C["OAuth client"] -->|"Token request / authorization"| AS["Authorization Server"]
    AS -->|"Opaque token T1"| C
    C -->|"T1 + API request"| GW["Gateway / proxy"]
    GW --> RS["Resource Server"]
    RS -->|"Authenticated introspection"| AS
    AS -->|"active, aud, scope, optional client_id/sub"| RS
    GW -.-> LOG["Proxy/trace logs"]
    RS -.-> LOG
    AS -.-> AUDIT["Authorization/audit data"]
    LOG --> CORR["Correlation & analytics"]
    AUDIT --> CORR
```

**Leak paths:**

1. **Token metadata:** AS introspection returns `client_id`, `sub`, `username`, `aud`, or `scope` to RSs that do not need them.
2. **Token format:** issuing JWTs with readable claims to every token holder when only one RS needs a subset.
3. **HTTP/OAuth flows:** `client_id` in authorization requests, redirects, frontend telemetry, or error logs tied to users/sessions.
4. **Logs/traces:** gateways and AS storing request URLs, Authorization headers, client IDs, grant IDs, or full introspection bodies.
5. **Usage analytics:** stable identifiers and timestamps enabling event correlation across multiple RSs.
6. **Error oracles:** introspection or management endpoints returning overly detailed info on whether tokens/clients exist.
7. **Caches and cross-caller leaks:** one metadata-rich introspection response shared across two RSs with different visibility rights.

**Scope assumption:** attackers may be authenticated partner RSs **without rights to every client**, overly privileged log readers, third-party analytics tools, or actors submitting crafted tokens to probe. The system must also account for attackers stealing raw tokens, because a leaked opaque bearer credential remains usable.

## 4. Opaque tokens reduce exposure, yet do not guarantee anonymity

Bearer token example:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T1
```

Clients and proxies see only the **opaque string T1** and cannot directly decode `client_id`, `sub`, or scopes from a common JWT format. The AS can store internally:

```json
{
  "lookup_ref": "hmac-token-fingerprint",
  "client_id": "sales-portal",
  "subject_ref": "user-123",
  "grant_ref": "grant-725",
  "audiences": ["orders-api"],
  "scopes": ["orders.read"],
  "expires_at": "2026-12-05T10:15:00Z",
  "revoked_at": null
}
```

This is an **illustrative AS record**, not a payload decodable from `opq_demo_T1`.

**Benefits:** the AS controls which metadata is returned to each RS at introspection time and can **invalidate tokens** by updating state without changing raw tokens.

**Limits:**

- Raw opaque tokens can be **copied/replayed** if Bearer, despite being undecodable.
- RSs still see API paths, IP/network context, timestamps, request payloads, and possibly subjects when APIs return data.
- Presenting the same raw token in multiple places turns it into a **stable correlation handle**, even if its content is not self-describing.
- `client_id` still appears in **required/appropriate OAuth requests**, such as the authorization endpoint; opaque tokens do not erase that protocol step.
- The AS and authorized operators still know internal mappings; "hidden from all parties" is unrealistic.

**Never encrypt or hash `client_id` and claim all client information is hidden.** A stable or guessable identifier can still be joined with other metadata via logs, timing, and behavior.

## 5. Comparing privacy between opaque access tokens and JWTs

| Criterion | Opaque access token | JWT access token |
| --- | --- | --- |
| Can token holders read claims via ordinary decoding? | Usually **no**, because the token is not self-describing | For signed **JWS** JWTs, payloads are usually readable without the signing key |
| Where does the RS get metadata? | AS introspection or trusted verification mechanism | Token claims after verifying signature/profile; may combine with online state |
| Can claims be minimized per RS? | AS can **filter introspection responses per caller** | AS can issue **separate per-audience JWTs** with minimal claims |
| Can raw tokens be hidden from gateways? | **No**, a gateway forwarding credentials still sees them | **No** |
| Early revocation via AS state | Typically done via introspection/caches | Offline-verified JWTs do not learn revocations without extra mechanisms |
| Metadata linkage risks | Repeated raw tokens, introspection, logs | Readable claims, `sub`/`client_id`, repeated raw tokens, logs |
| Are client secrets safer? | Independent of access token format | Independent of access token format |

**JWS does not equal JWE**: signatures protect integrity/authenticity, **not content confidentiality**. When using JWTs for RSs, minimize claims and enforce proper audiences per applicable profile (e.g., RFC 9068), rather than issuing a JWT carrying the entire organization/partner/tenant and hoping clients do not read it.

**Never assume opaque tokens are always "more private" in every situation.** If the AS returns `client_id`, `username`, and full grant history to every introspection caller, privacy is still compromised; conversely, minimal-claim narrow-audience JWTs can limit exposed data.

## 6. RFC 7662 introspection: `client_id` is optional metadata

With opaque access tokens, the RS may send:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-da-dang-ky-cua-rs>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_T1&token_type_hint=access_token
```

In **RFC 7662**, `active` is the required property of an introspection response; `client_id`, `scope`, `sub`, `aud`, `exp`, etc., are **optional** fields based on caller needs and permissions. The AS must protect the endpoint with **authentication and authorization**, never letting arbitrary Internet clients probe token metadata.

A metadata-rich response might be:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-123",
  "username": "example-user",
  "scope": "orders.read",
  "aud": "orders-api",
  "exp": 1999999999
}
```

However, if `orders-api` only needs **audience, scope, expiry**, and a pseudonymous user identifier provided by the AS under a separate contract, the AS can **omit `client_id` and `username`**:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": "orders-api",
  "exp": 1999999999
}
```

These two examples **illustrate different policies**, without implying the second always suffices for every RS. If an RS needs `sub` to protect user orders or `client_id` for **client-level authorization**, omitting them without a trustworthy substitute prevents accurate decisions. The RS must **deny when required data is missing**, never allow by default.

### Distinguishing two types of "clients" in introspection

- **OAuth client issued the token**: the `client_id` value inside token metadata, if the AS chooses to disclose it.
- **Caller invoking introspection**: the RS/gateway or OAuth client authenticated by the AS at the introspection endpoint.

These two parties **need not be the same**. The RS's credential in the `Authorization` header is **not** the secret of the `sales-portal` app. Never use a self-declared `client_id` in the request to decide whether the caller can view metadata.

## 7. Filtering introspection by caller and audience

An AS can enforce a **response projection policy** based on authenticated RS identity, scopes/resources the RS owns, tenant, and internal contracts.

| Introspection caller | Token `aud` | Permission to view token | Response to consider |
| --- | --- | --- | --- |
| `orders-api` | `orders-api` | Permitted by AS | `active`, `aud`, `scope`, `exp`, and genuinely needed fields |
| `billing-api` | `orders-api` | Not permitted to introspect orders tokens | `active:false` or redacted result per RFC 7662 policy |
| `orders-api` | `orders-api`, needing client-specific fraud policy | Permitted | May add `client_id` or **RS-scoped alias** per contract |
| Unauthenticated introspection caller | Any | **No** | Appropriate HTTP/OAuth auth error; **disclose no** token state |
| Authenticated caller lacking permission for specific token | Token outside caller scope | **No** | May return `active:false` to avoid exposing existence |
| Expired/revoked token | Any | No longer active | `active:false`, with no sensitive explanation |

**Important note:** RFC 7662 lets the AS return `active:false` when a token is expired/revoked, non-existent, **or** the caller is unauthorized to introspect that specific token. This avoids token oracles. However, **caller authentication failures** and **storage infrastructure failures** are distinct states: **never return `active:true`**, and avoid masking outages as invalid tokens in ways that mislead investigations.

### Data-minimization flow

```mermaid
sequenceDiagram
    autonumber
    participant RS as orders-api
    participant AS as Authorization Server
    participant P as Introspection policy
    participant DB as Token + grant store
    RS->>AS: POST introspect T1, xác thực RS
    AS->>AS: Kiểm danh tính, quyền caller và issuer
    AS->>DB: Tra token, exp, revoke, grant state
    DB-->>AS: Internal token metadata có client_id
    AS->>P: Policy theo authenticated caller + token audience
    alt RS được phép và token active
        P-->>AS: Chỉ field RS cần: active, aud, scope, exp
        AS-->>RS: Minimal introspection response
    else Token inactive / caller không có quyền đối với token
        AS-->>RS: active=false
    end
```

**Never filter solely at gateway output** if the AS/gateway still logs full responses or saves them to shared caches. Apply minimization **where responses are generated**, then verify downstream copy pipelines.

## 8. Illustrating response projection policy in Python

The following example expresses **how disclosed fields are decided**; it is **not** a complete OAuth/HTTP endpoint and does not replace compliant introspection mechanisms.

```python
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class IntrospectionCaller:
    rs_id: str                 # Đến từ xác thực mTLS/client credential
    can_view_client_id: bool   # Đến từ policy server-side


def project_for_rs(
    *,
    caller: IntrospectionCaller,
    token_record: dict[str, Any] | None,
    now_epoch: int,
) -> dict[str, Any]:
    # Giả định caller đã được xác thực và phân quyền gọi endpoint.
    # Token lookup failure vì DB unavailable phải raise/lỗi hạ tầng,
    # KHÔNG đưa token_record=None để giả là token không tồn tại.
    if token_record is None:
        return {"active": False}

    aud = token_record.get("aud")
    allowed_audiences = (
        [aud] if isinstance(aud, str)
        else aud if isinstance(aud, list) else []
    )
    if caller.rs_id not in allowed_audiences:
        # Caller không được phép biết metadata token dành cho RS khác.
        return {"active": False}

    exp = token_record.get("exp")
    if (
        token_record.get("revoked_at") is not None
        or token_record.get("grant_active") is not True
        or not isinstance(exp, int)
        or now_epoch >= exp
    ):
        return {"active": False}

    # Các field này được RS cần theo contract của ví dụ.
    scope = token_record.get("scope")
    if not isinstance(scope, str):
        return {"active": False}

    response: dict[str, Any] = {
        "active": True,
        "aud": caller.rs_id,
        "scope": scope,
        "exp": exp,
    }
    if caller.can_view_client_id:
        client_id = token_record.get("client_id")
        if not isinstance(client_id, str) or not client_id:
            return {"active": False}
        response["client_id"] = client_id
    return response
```

To operate in production, the AS needs: RS authentication via mTLS/client credentials, **per-caller/token policies**, checks for issuer, token format, token binding, client/grant state, error/rate limits, audits, storage consistency, JSON schemas, and missing-field contracts. `can_view_client_id` is an **AS-granted permission**, **not** a Boolean self-sent by the RS in the body.

**Security point:** if the RS must check `client_id` or authorize per user, the minimal response must be **expanded under control** or provide a suitable **RS-scoped attribute**. Never hide information by skipping authorization.

## 9. Hiding identifiers with RS-scoped aliases: reducing cross-linkage

If two RSs do not need the same real `client_id`, the AS can consider issuing **per-RS aliases** to reduce data correlation:

```text
Internal AS client identity:
  client_id = "partner-A-internal"

orders-api nhận:
  client_alias = "app_orders_8mN2..."  (không công bố client_id thật)

billing-api nhận:
  client_alias = "app_billing_H7tQ..."  (khác alias orders)
```

**`client_alias` is a custom contract field, not standard RFC 7662 `client_id`.** When an RS genuinely needs client IDs for OAuth-interoperable policy decisions, never replace a standard field's meaning with an alias and assume every library understands it.

### Python illustration of per-audience HMAC aliases

```python
import base64
import hashlib
import hmac


def rs_scoped_client_alias(
    *,
    issuer_id: str,
    rs_id: str,
    internal_client_id: str,
    alias_secret: bytes,
) -> str:
    if not issuer_id or not rs_id or not internal_client_id:
        raise ValueError("Missing issuer, RS or client identity")
    if len(alias_secret) < 32:
        raise ValueError("Alias secret must be strong")

    # Length-prefix các phần giúp tránh ambiguity khi nối chuỗi.
    pieces = [
        issuer_id.encode("utf-8"),
        rs_id.encode("utf-8"),
        internal_client_id.encode("utf-8"),
    ]
    message = b"client-alias-v1\x00" + b"".join(
        len(part).to_bytes(4, "big") + part for part in pieces
    )
    digest = hmac.new(alias_secret, message, hashlib.sha256).digest()
    encoded = base64.urlsafe_b64encode(digest[:18]).rstrip(b"=").decode("ascii")
    return "app_" + encoded
```

HMAC here is **pseudonymization**, **not absolute anonymity**:

- The same RS still sees a **stable alias**, allowing correlation across multiple requests/tokens of one client.
- The AS can look up the mapping; if the alias secret leaks, predictable client IDs can be brute-forced and linked back.
- RSs can infer identity via app behavior, timing, or out-of-band data even with distinct aliases.
- Alias keys require secret managers, access controls, versioning, and rotation/migration; rotating keys can break continuity in quotas/audits.
- If a partner is entitled to see the real client name by contract/law, an alias must not replace mandatory info.

**Never use an alias as a client authentication credential**: aliases are not secrets and do not replace signatures, client secrets, mTLS, or AS attestations.

## 10. Scope, audience, and privacy: do not minimize blindly

Privacy goals sometimes conflict with **authorization obligations**. The AS must issue tokens scoped to the right RS and permissions, even when hiding client info.

| Metadata | What can it reveal? | When does RS need it? | Mitigation direction |
| --- | --- | --- | --- |
| **`aud`** | API/system the client uses | **Usually needed** to prevent cross-RS token misuse | Issue only necessary audiences; avoid gratuitous multi-RS tokens |
| **`scope`** | Capabilities/actions granted to the client | **Needed** to protect operations | Minimal scopes; do not expose unrelated grants |
| **`sub`** | User or principal identifier | Needed when user/resource authorization exists | RS-scoped subject identifier or protected attributes if contract permits |
| **`client_id`** | Identity of issued OAuth client | Needed for client-specific authorization, fraud, audits, rate limits | Return only to RSs needing it, or use aliases if suitable |
| **`username`, email** | Direct user identifier | Rarely needed solely to check token active state | Do not return by default |
| **Grant/consent history** | User–app relationship over time | Usually unnecessary in per-request introspection | Only in separate admin APIs with authorization and audits |
| **Key thumbprint `cnf`** | Key/cert info and linkability | **Needed if** token is sender-constrained | Only to RSs enforcing DPoP/mTLS; curb unnecessary key reuse |

**Audience cannot be dropped** merely to hide client information if the RS relies on it to prevent confused-deputy attacks. If `scope` is stripped from introspection while the RS needs it to guard APIs, the RS must **deny**, never assuming the token holds all privileges.

Under **RFC 8707**, the `resource` parameter sent by a client is a **requested resource indicator**, not proof of the final granted audience. The AS decides the actual audience, and the RS verifies against expected audiences from trusted configuration.

## 11. Privacy when a token is presented to multiple Resource Servers

An opaque token T1 can become a **linkable identifier** if the same string is forwarded to multiple RSs. Even if the AS omits `client_id`, RS A and RS B can match raw tokens seen in logs or collaborate beyond approved scope.

```text
Thiết kế dễ bị linkability:
  Client -> API A: token T_SHARED
  Client -> API B: token T_SHARED
  A và B có thể nhận thấy cùng chuỗi token nếu được nhìn thấy raw T_SHARED.

Thiết kế giảm liên kết:
  Client -> API A: token T_A, aud=A
  Client -> API B: token T_B, aud=B
  AS gắn metadata riêng theo token/audience/grant policy.
```

**Practice:** prefer **audience-restricted tokens** and avoid issuing one shared access token for all APIs unnecessarily. If service A must call B on behalf of a client, consider **Token Exchange (RFC 8693)** or another AS-controlled delegation flow instead of forwarding T_A to B. The new token gets only valid scopes, right audience, and policy-compliant actor/delegation info.

**Limit:** splitting tokens per audience does not eliminate linkability completely, since user identity, timing, IP, device signals, and business events can still correlate. The goal is **reducing data and tightening purpose limitation**, not claiming absolute anonymity.

## 12. Consent UI: privacy does not mean hiding clients from users

Some designs misinterpret "hiding client information" as **omitting the requesting application's name on the consent screen**. That harms the user's ability to make informed decisions.

Example of a proper consent screen:

```text
Ứng dụng được xác minh: Sales Portal
Nhà phát triển/đối tác: Example Partner
Xin quyền:
  - Đọc danh sách đơn hàng (orders.read)
Tài nguyên: Orders API
Lựa chọn: Cho phép / Từ chối
```

**End users need to know which application is requesting access**, privilege levels, and grant context per applicable design/standards. Hiding client details from RSs does not justify hiding the grantee from the user.

Defensive points:

- App name, logo, redirect URI, and publisher metadata must come from **AS-managed/verified client registration**; never display an unverified self-declared name as an endorsement.
- Users must not be tricked by lookalike app names imitating trusted clients or unverified logos.
- **Connected Apps** management screens must show users which clients currently hold access and how to **revoke** it.
- Never display **client secrets, raw tokens, internal grant IDs, or private keys**.
- When organization/partner links are sensitive, protect consent history from unneeded RSs and operators, **not from the authorized user managing their own grants**.

**Privacy must accompany transparency and control**, rather than hiding the identity of the app requesting data.

## 13. Authorization requests and URLs containing client metadata

Ordinary OAuth Authorization Code flows include `client_id` in requests to the authorization endpoint:

```http
GET /authorize?response_type=code&client_id=sales-portal&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=orders.read&state=<opaque-state> HTTP/1.1
Host: auth.example.test
```

**`client_id` here is a normal protocol element**, totally distinct from **`access_token` in a protected API's URI query** (forbidden by RFC 9700 for legacy Bearer query methods). Do not build a policy "banning every query with client_id" mistaking it for access-token leakage.

However, authorization request queries can become linked to:

- User session, IP, device signals, and AS access timestamps.
- `redirect_uri` indicating which app/partner is active.
- Scopes showing what data the app wants to request.
- CDN/WAF logs, browser history, or analytics if deployed without safeguards.

Limit logging of raw authorization URLs and `state`; `state` is anti-CSRF/flow-binding data that can hold sensitive values if misused by clients. Never put user emails, tenant secrets, or internal permissions into plaintext `state` just because OAuth allows arbitrary strings.

**PKCE (RFC 7636)** protects the Authorization Code flow against certain code-interception attacks, **without hiding client identity** from the authorization endpoint or proxies seeing requests. OAuth clients must still register and properly use `redirect_uri`, `state`, and PKCE.

## 14. Proxies, logging, and telemetry: hiding client–user associations

Privacy can leak **without raw tokens**. For example, logs showing:

```text
2026-12-05T09:30:00Z client_id=clinic-partner-A
sub=user-123 route=/medical-records/42
```

let log readers infer the relationship between a user and an app/data category. Thus two layers are needed:

1. **Credential secrecy:** never log raw access/refresh tokens, Authorization headers, client secrets, DPoP proofs, or credential-bearing form bodies.
2. **Metadata privacy:** avoid combining `client_id`, `sub`, tenant, sensitive endpoints, email, and full URLs in routine telemetry unnecessarily.

| Log source | Data to retain | Data to restrict |
| --- | --- | --- |
| Reverse proxy | Request ID, method, route template, status, latency | Raw Authorization, tokens in query, full sensitive URLs |
| API gateway | Result category, authenticated RS/client **category** if needed | Client–user mappings across all request logs |
| AS token endpoint | Grant type, policy outcome, protected client reference, correlation ID | Raw refresh tokens, client secrets, authorization codes |
| AS introspection | Caller category, active/inactive outcome, latency | Raw tokens, full `client_id/sub` in high-volume logs |
| Business audit | Actor, action, resource, **sufficient** client context | Unrelated metadata copies, overly broad uncontrolled access |
| Metrics/telemetry | Error counts, latency, route groups, anonymized labels | Token fingerprints, user/client IDs as high-cardinality metric labels |

**Auditing and privacy are not mutually exclusive:** security-investigation audits may need exact client identities, yet must live in a **separately authorized store with clear purpose, retention, and access auditing**. Never use one all-access log for marketing dashboards, debugging, and security investigations alike.

### A single regex cannot fix every risk

Client IDs or subjects can sit in URLs, request bodies, trace attributes, error messages, event names, database query logs, support tickets, or screenshots. **Prefer field allowlists at the event source**; collector-level redaction is a second layer, not a substitute for collection policies.

## 15. Introspection caching: preventing metadata leaks across callers

If introspection responses are **filtered per RS caller**, caches must preserve the **visibility-permission context**. Dangerous mistake:

```text
RS-A introspect T1 -> nhận client_id và sub vì có quyền.
Cache key chỉ = hash(T1).
RS-B introspect T1 -> nhận cache entry RS-A, lộ client_id/sub.
```

This is **data disclosure** through cache, even when the token is valid and the AS enforced policy accurately on the first response.

**Cache keys should consider:**

- Securely managed Issuer/AS and token fingerprint.
- **Authenticated caller identity** or equivalent permissions/projection policy.
- Audience/resource when metadata varies per RS.
- Policy version if field-visibility rules change.
- TTL/expiration and revocation/invalidation status matching SLOs.

Conceptual example:

```text
cache_key = (
    issuer_id,
    rs_caller_identity,
    authorization_policy_version,
    HMAC(cache_key_secret, raw_token)
)

cache_value = {
    active,
    approved_metadata_projection,
    expires_no_later_than_policy_and_token_exp
}
```

**Do not treat this cache key as an RFC standard**, and never log cache key fingerprints in metric labels. If an RS lacks permission to view metadata, the AS may return `active:false` per RFC 7662; another RS's cache must never leak a rich response.

When the AS or token store **times out**, never reuse TTL-expired responses or flip `active:false` to `active:true`. Both cache privacy and revocation correctness require verification.

## 16. Client information in errors, denial responses, and oracles

An endpoint can expose clients via **error messages** without returning a success response:

```json
{
  "error": "invalid_token",
  "details": "Token belongs to client sales-portal, user-123"
}
```

**This is a response that should not be disclosed publicly.** Callers can probe client–user relationships across requests or use leaked tokens to probe identities.

| Entry point | Hazard | Control |
| --- | --- | --- |
| Protected RS API | Returning client ID and user on invalid token | Use appropriate `invalid_token`/`insufficient_scope` challenges, limit internal details |
| Introspection | Returning state/metadata to unauthorized callers | Caller authentication + authorization; `active:false` for out-of-scope tokens |
| OAuth revocation endpoint | Exposing token existence via differing 200/404 | RFC 7009 returns **HTTP 200** for revoked/invalid tokens in valid client requests |
| Consent/grant management API | Guessing `grant_id` to learn user's apps | Check ownership, prevent enumeration, return appropriate errors |
| Client registration/management | Publicly enumerating sensitive partner/tenant metadata | AuthN/AuthZ, field limits, rate limits per policy |
| WAF/gateway error pages | Echoing raw URLs, Authorization, or client info | Generic error responses + correlation IDs, never echo secrets |

**Do not conflate states:** **unauthenticated** AS introspection callers must be rejected per auth mechanism; inactive tokens or callers unauthorized to view a token **may** receive `active:false`; DB errors or AS unavailability are **infrastructure errors**, not proof a token does not exist.

### Latency and enumeration

Even when responses hide `client_id`, large differences in **status codes, response sizes, and latency** can enable inference over repeated calls. Apply rate limits, standardize public errors, avoid exposing internal shards/tenants or client names, and monitor probing. Never claim a system is "strictly constant-time" merely because of one `return {"active": false}` branch.

## 17. Token binding can also create linkable identifiers

With sender-constrained tokens, the RS must verify the presenter's key:

- **DPoP (RFC 9449)**: AS binds token to **JWK thumbprint** `cnf.jkt`; client signs per-request JWT proofs.
- **mTLS (RFC 8705)**: AS binds token to certificate thumbprint `cnf["x5t#S256"]`; RS checks client certificate from verified TLS.

These thumbprints are not client secrets yet **can act as stable identifiers** if the same key/certificate is used across multiple audiences or RSs. An RS that does not need PoP key metadata should not receive it merely for logging convenience.

**Balanced design:**

1. Never omit `cnf` if the RS **must verify PoP**; missing binding metadata requires denial, not downgrading to Bearer.
2. Restrict reusing the same key across unrelated contexts **if the threat model requires reducing linkability**, while ensuring AS/client support multi-key management and rotation.
3. Never put `jkt`, certificate hashes, or full DPoP proofs into unnecessary analytics/metric labels.
4. When rotating keys/certificates, old tokens **do not rebind automatically**; issue new tokens and handle revocation/caching per policy.
5. If the client or private key is compromised, PoP does not replace incident response: attackers can sign valid proofs using the leaked key.

**Important:** reducing linkability across RSs must not degrade signature verification, proof freshness, `jti` anti-replay, `ath`, or mTLS trust boundaries.

## 18. Lifecycle, retention, and mapping access controls

The AS needs token → grant → client mappings to issue, verify, revoke, and investigate. **You cannot delete mappings still needed by valid tokens** and expect introspection to work; privacy must be designed across the **data lifecycle**.

| Stage | Metadata to retain | Privacy controls |
| --- | --- | --- |
| **Client registration** | Client ID, auth method, redirect URI, publisher/profile | Registry access control; do not expose internal notes/secrets |
| **Authorization/consent** | User–client–scope/audience and approval time | Restrict admin access; users view only their own grants |
| **Token issuance** | Token lookup fingerprint, client/grant, exp, audience/scope, binding | Avoid storing unneeded raw bearer secrets; encrypt and control token store |
| **Introspection** | Token status and fields RS is permitted to see | Per-caller and audience projection, permission-partitioned caches |
| **Revocation** | Revoked state, version, and anti-resurrection events | Do not expose sensitive reasons in responses; separate audit access |
| **Expiration/cleanup** | Data kept until token is unusable and retention requirements are met | Purge per TTL/retention, never retain full history indefinitely |
| **Incident response** | Approved investigative evidence | Retention/legal hold per policy, controlled read rights |

An **HMAC lookup fingerprint** of a token avoids storing raw bearer secrets, yet is not a magic "sensitivity eraser." Using a stable fingerprint to join logs/analytics still enables linkability. Never send raw tokens or fingerprints to metric labels or unauthorized third-party systems.

**Privacy by design** must align with applicable data regulations, retention policies, audit requirements, and user rights; specific timelines depend on context, with no single global TTL mandated by OAuth.

## 19. Authorizing RSs by client while still limiting leakage

There are cases where **the RS genuinely needs to know which client is calling**:

- Enforcing per-partner quotas/usage budgets.
- Restricting admin endpoints to specific clients.
- Applying per-client fraud policies or contract requirements.
- Auditing a business action requiring proof of the application actor.
- Distinguishing **Client Credentials tokens** from delegated user tokens per policy.

In such cases, **do not strip `client_id` mechanically**. There are at least three approaches:

| Approach | When appropriate | Security/privacy conditions |
| --- | --- | --- |
| **Return real `client_id`** | RS has right and duty to use real identity | Introspection caller authorization, bounded logs/retention |
| **Return RS-scoped alias** | RS needs only stable quota/grouping, not real name | Custom contract, alias mapping, key rotation policy, never treat alias as secret |
| **AS/gateway enforces client policy beforehand** | RS needs only protected policy outcome | Assertion/decision bound to caller, route, TTL; RS still checks business rights |

**Client Credentials example:** tokens lack a human resource owner in the same sense as delegated tokens; `sub` may bind to client/principal depending on profile. If an RS assumes every token maps to "user-123" or treats missing `sub` as an un-authorizable error, the architecture may be flawed. Establish clear AS–RS contracts on **client principals, user principals, and delegation**.

Conversely, if a token acts on behalf of a user and the RS protects `/users/{id}/orders`, having only `client_alias` is insufficient: the RS must receive a **trusted subject/tenant claim** or retrieve permissions from a separate source, then verify ownership/authorization.

## 20. Fault tolerance must not trade away privacy

Distributed systems experience AS introspection, cache, or replica failures. Never use those failures to **return more metadata** for "debugging" or "ensuring availability."

| Situation | Certainty | Appropriate behavior |
| --- | --- | --- |
| AS returns `active:true`, policy-compliant fields | Token is active at verification time and RS has contract-sufficient metadata | RS checks audience/scope/PoP/permissions |
| AS returns `active:false` | Token is not recognized in caller's context | Reject; never disclose client name/subject in errors |
| AS storage timeout | Token could not be verified | Dependency error; **deny access**, never log raw token |
| Introspection response omits client field mandatory for RS | Missing authorization data | Reject or use another trusted policy source; never guess |
| RS-A cache holds specific field, RS-B requests | Cache must never cross boundaries | Build B's projection or `active:false` per permissions |
| Cache expired while AS is failing | Stale evidence is outside policy TTL | Never extend TTL implicitly; may return `503` |
| Revocation committed yet RS holds stale active cache | Staleness within designed window | Bound by revocation SLO, invalidate if required |
| Debug mode during incident | Need root cause | Use correlation IDs, synthetic tokens, and controlled audits; never enable full token/client–user dumps |

**Fail-closed** applies simultaneously to authentication **and** privacy: when the system lacks verification/authorization evidence or cannot apply metadata projection, default to **denying access and withholding sensitive info**.

## 21. End-to-end scenario: same client using two RSs

Suppose a company uses `sales-portal` (OAuth client C1) to request opaque tokens for **Orders API** and **Billing API**. The AS stores the real client_id, user/grant, and scopes; the RSs have different requirements.

| Time | Event | Privacy design |
| --- | --- | --- |
| **09:00** | User approves C1 to read orders | Consent UI shows the **real application** and `orders.read` scope |
| **09:01** | AS issues T-orders, `aud=orders-api` | Opaque token carries no self-readable client metadata |
| **09:02** | Orders API introspects T-orders | AS returns `active`, `aud`, `scope`, `exp`; hides client_id if Orders does not need it |
| **09:03** | Billing API mistakenly receives T-orders | AS/RS disclose no Orders metadata; Billing rejects wrong audience |
| **09:04** | AS issues T-billing per allowed grant/resource | Separate token with `aud=billing-api`, never reusing T-orders |
| **09:05** | Billing enforces per-client quota policy | AS returns Billing-specific `client_alias` per contract, no real name required |
| **09:06** | Telemetry records many requests | Logs route template, outcome, and correlation ID; no bulk logging of raw tokens or client–user pairs |
| **09:07** | User revokes Orders grant | AS updates state; Orders denies per introspection/cache SLO |
| **09:08** | Billing still holds separate valid grant | Does not arbitrarily revoke Billing unless within user/policy scope |

**Two points to emphasize:**

1. **Privacy and authorization must remain consistent.** If Billing is unauthorized to learn T-orders details, returning `active:false` must not be mistaken for a storage error; it is a caller-scoped disclosure decision.
2. **Aliases and audiences do not make users strictly anonymous.** Business data can still identify users/clients; privacy policies must apply to API payloads and audits outside OAuth metadata.

## 22. Client information privacy test matrix

| Test | Expected result |
| --- | --- |
| `client_id` appears in OAuth authorization request | System accepts request properly; never treats client ID as a secret |
| Confidential client sends only client_id without valid client auth | AS does not treat client_id as authentication proof |
| Client secret logged in logs/traces | Redaction tests detect and remove it |
| Public RS `orders-api` needs only audience/scope | Introspection exposes no `client_id`/`username` per policy |
| RS has genuine client-level authorization | Receives trusted client field/permitted alias; RS does not skip checks |
| Unauthenticated RS caller introspects a token | AS rejects caller, discloses no metadata |
| Authenticated RS caller queries token belonging to another RS | No metadata leak; `active:false` per RFC 7662 policy |
| Expired/revoked token | `active:false`, with no client name attached |
| Storage timeout | Never fakes `active:false`/`active:true`; reports dependency failure |
| RS-A permitted `client_id`, RS-B is not | B's cache never receives A's projection |
| Introspection omits `scope` yet RS needs scope check | RS rejects, never grants default access |
| Token `aud=orders-api` sent to billing-api | Billing rejects despite token being active at AS |
| Shared token used across two RSs | Threat model flags linkability; evaluate per-audience tokens |
| RS-scoped aliases computed for Orders and Billing | Two distinct aliases for the same internal client ID |
| Alias key rotation | Mappings/quotas/audits have migration/versioning without identity mix-ups |
| Short/guessable client ID and leaked alias HMAC key | Security review flags linkage or dictionary risk |
| Client alias submitted as client authentication | AS/RS reject since alias is not a secret/credential |
| DPoP `cnf.jkt` stripped to "hide" | RS rejects PoP token missing binding metadata |
| mTLS certificate thumbprint written to public metrics | Redaction and access controls verified |
| Consent UI hides real application name | UX/security test fails; users must know the requesting party |
| Consent UI shows unverified self-declared logo/name | Tests flag impersonation risk |
| User A queries user B's grant management | Rejected by ownership, no client-relationship leak |
| RS error exposes `client_id`, `sub` on invalid token | Public errors contain no sensitive metadata |
| RFC 7009 revocation of invalid token in valid client request | HTTP 200 per standard contract, avoiding existence oracles |
| Traces/analytics log raw URLs/Authorization/subject-client pairs | Data minimization tests flag violation |
| Token store purged after expiry while audit retention still required | Cleanup preserves valid audit policy without keeping unneeded data |
| BFF/gateway spoofs identity headers from Internet | Backends distrust client-provided metadata |
| RS introspection cache expires during AS outage | Never fails open or serves expired-cache metadata |
| Client Credentials token lacks user subject like delegated flow | RS applies grant-appropriate policy without guessing a user |
| Access token revoked while RS holds positive cache | Denial latency stays within approved SLO |

**Tests must run with synthetic tokens, users, clients, and tenants in authorized environments**. Never put raw production tokens/client secrets or real user–partner relationship data into benchmarks, issue trackers, or analytics.

## 23. Design checklist and self-check questions

**Implementation checklist:**

- Clearly define **which client information to hide from whom**: other RSs, proxies, third parties, log viewers, or public endpoints.
- Distinguish `client_id` (**identifier, usually public**) from client secrets/private keys (**credentials requiring protection**).
- Identify which **user–client–tenant–grant–audience relationships** are sensitive in your system context.
- Generate opaque tokens securely and protect lookup keys; **never store/log raw bearer secrets** unnecessarily.
- AS introspection authenticates/authorizes callers, checks token active/expiry/revocation, and **filters metadata per RS and policy**.
- RSs never accept tokens solely on `active:true`; still enforce **audience, scope, binding, and object-level authorization**.
- Never drop client/subject fields the RS strictly needs; substitute **protected RS-scoped aliases/attributes** when contracts permit.
- When using aliases, recognize them as **pseudonymization rather than anonymity**, protect keys, manage versions, and limit linkability.
- Prefer **audience-restricted** tokens, avoiding forwarding one shared bearer token across multiple RSs/partners.
- Consent UIs and connected-apps pages must still **transparently show real application identity** to users.
- Never use `client_id` as client authentication; keep client secrets, mTLS/DPoP private keys, and refresh tokens out of unneeded logs/proxies.
- Logging/metrics use allowlists; omit tokens, client–user pairs, `jkt`, or grant histories where unneeded.
- Introspection caches **partition by authenticated caller/projection policy**, with TTL/revocation SLOs, never sharing rich responses across callers.
- Handle `active:false`, caller auth failures, RS authorization denials, and AS outages as distinct cases.
- Manage retention, audit access, cleanup, and incident response without losing the ability to revoke valid tokens.
- Run negative tests for client enumeration, cache leaks, alias correlation, audience isolation, missing metadata, and fail-closed behavior.

### Self-check questions

1. Why is `client_id` in OAuth 2.0 **not a client secret**, and what can still be sensitive when seen alongside user identity?
2. Which claim exposure does an opaque token reduce compared to JWS-signed JWTs? Does it hide raw tokens from forwarding proxies?
3. Under RFC 7662, is `client_id` required in introspection responses? Which field is required?
4. Can two RSs receive **two different metadata projections** for the same token? What controls keep that safe?
5. Why can dropping `client_id` from introspection without providing a substitute break client-specific authorization?
6. Is a per-RS `client_alias` a standard field or a client authentication mechanism?
7. Why does a stable HMAC alias still allow an RS to correlate requests within the same audience?
8. If two RSs have different introspection permissions yet the cache key uses only the token, how can data leak?
9. Why must consent UIs reveal the real client to users even when privacy policies restrict client metadata at RSs?
10. How does the `client_id` parameter in an authorization request differ from `access_token` in a protected API's query per RFC 9700?
11. When an RS needs `cnf.jkt` to verify DPoP, is dropping that field to "hide client information" safe?
12. During AS unavailability, may expired rich-metadata caches be extended to preserve availability?
13. Why must retention and audits be designed separately from high-volume access logs?
14. Should a token issued for `orders-api` be forwarded verbatim to `billing-api` just to reduce token counts?

**Remember:** **Hiding client information** does not mean hiding `client_id` from every OAuth step or turning it into a secret. With opaque access tokens, the advantage is that **metadata resides at the AS** and can be **selectively disclosed** via introspection to each RS. Strong protection requires **caller authentication, audience isolation, response projection, controlled aliases, permission-partitioned caching, minimal logging, transparent consent, and proper retention**, while the RS still enforces scope/audience/resource permissions. **Reducing metadata disclosure must never eliminate authentication evidence or revocation capability**; when safe verification is impossible, the system must **deny access and disclose no extra information**.

**Standard references:**

- **RFC 6749** — *The OAuth 2.0 Authorization Framework* (client identifiers and client authentication): https://www.rfc-editor.org/rfc/rfc6749.html
- **RFC 6750** — *The OAuth 2.0 Authorization Framework: Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- **RFC 7009** — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- **RFC 7636** — *Proof Key for Code Exchange (PKCE)*: https://www.rfc-editor.org/rfc/rfc7636.html
- **RFC 7662** — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- **RFC 8693** — *OAuth 2.0 Token Exchange*: https://www.rfc-editor.org/rfc/rfc8693.html
- **RFC 8705** — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- **RFC 8707** — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- **RFC 9068** — *JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens*: https://www.rfc-editor.org/rfc/rfc9068.html
- **RFC 9449** — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- **RFC 9700** — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
