# Resource Server Compromise

> **Chapter:** Threat model  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Objective:** Analyze what can happen when a **Resource Server (RS)** in an OAuth 2.0 system using **opaque access tokens** is compromised; identify assets, attackers, trust boundaries, token and data paths, and impacts on **introspection**, scope, audience, lifetime, revocation, and caching. Design measures for **prevention, blast-radius containment, detection, response, and recovery** based on a realistic threat model. Clearly distinguish guarantees provided by the Authorization Server (AS) from checks that are no longer trustworthy once the RS itself is controlled.

## 1. What Is Resource Server Compromise?

**Resource Server compromise** is a situation where an unauthorized party gains access to or control over a significant part of a **Resource Server**: the application process, container, virtual machine, deployment account, service secrets, proxy layer, memory, data stores the RS accesses, or administrative channels.

An RS in OAuth typically receives requests:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

With opaque tokens, the RS typically queries the AS via introspection:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

The AS returns metadata according to the caller's permissions, for example:

~~~json
{
  "active": true,
  "client_id": "order-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Under normal operation, the RS validates metadata and order permissions before returning data. However, when the **RS is compromised**, an attacker can capture passing tokens, read data the RS process is allowed to read, steal introspection credentials, or alter response logic.

**Core point:** protecting access tokens via TLS, high entropy, or introspection **does not guarantee data safety if the component processing the data/token itself is controlled**. Those measures remain useful for **reducing lateral spread to other systems and limiting how long exposed credentials stay usable**.

### 1.1. Illustrative Scenario

~~~text
10:00  Một pod orders-api bị chiếm quyền.
10:01  Attacker đọc request Authorization trong bộ nhớ/log.
10:02  Attacker truy vấn dữ liệu đơn hàng qua quyền DB của orders-api.
10:03  Attacker cố dùng một orders-api token ở payments-api.
10:03  payments-api phải từ chối nếu token aud chỉ là orders-api.
10:04  Attacker lấy credential RS dùng cho introspection.
10:05  AS phải chỉ cho caller introspect theo quyền được đăng ký.
10:06  Đội vận hành cô lập pod, vô hiệu hóa credential và rà soát token lộ.
~~~

This is a **threat modeling scenario**, not a guaranteed sequence of events across every architecture. Outcomes depend on actual privileges, networking, readable data, scope/audience, caching, and independent defenses.

### 1.2. Do Not Confuse RS Compromise with AS Compromise

| Incident | Compromised Component | Typical Consequence |
|---|---|---|
| **RS compromise** | API processing access tokens/resources | API data exposure, passing tokens, RS secrets, local authorization bypass |
| **AS compromise** | System issuing and managing tokens | Can impact issuance, revocation, introspection, and multiple RSs |
| **Client compromise** | App holding access/refresh tokens | Exposure of tokens/Client secrets/keys and Client-sent requests |
| **Gateway compromise** | Shared API entry point | Can affect multiple RSs, headers, TLS termination, and route policies |
| **Token store compromise** | AS metadata store | Exposes token state, metadata, or secrets depending on storage model |
| **Database compromise** | Business store used by RS | Data exposure/tampering, even while token validation stays intact |

One incident can spread into another if the system **shares credentials, grants broad rights, or has weak trust boundaries**. Threat models must spell out propagation conditions instead of assuming every compromise automatically takes over the entire OAuth infrastructure.

## 2. Assets to Protect

Start the threat model by listing **assets** that the RS can read, alter, or use.

| Asset | How Does the RS Use It? | Loss If Exposed / Controlled |
|---|---|---|
| **Client's opaque access token** | Received in Authorization header | Bearer token can be replayed while still valid |
| **RS introspection credential** | Authenticates RS to AS | Attacker can query token state or impersonate RS within credential's scope |
| **Introspection response/cache** | Stores active, scope, aud, exp, sub, client_id, cnf | Exposes metadata; forged cache can cause wrong permission decisions |
| **Resource data** | Reads/writes orders, profiles, documents | Leakage, integrity loss, privacy violations |
| **DB/service credentials** | Accesses databases/downstream APIs | Lateral movement and actions outside the RS |
| **Workload identity/mTLS key** | Service-to-service authentication | Impersonates service to trusted infrastructure |
| **Token exchange credential** | Requests downstream tokens if permitted | Escalates access scope via delegated flows |
| **Authorization policy/config** | Defines scope, audience, tenant/role | Bypass or tampering with permission checks |
| **Signing/verification trust config** | Trusts issuer/endpoint, CA, keys | Spoofs introspection source or bypasses trust |
| **Audit/telemetry** | Detects abuse, investigates | Covers tracks or leaks tokens |
| **Deployment/IaC secrets** | Pushes builds to production | Persistence or controlling multiple instances |
| **Backups/snapshots** | Restores state | Contains credentials, customer info, or old state |

**Do not protect only tokens.** In a full RS compromise scenario, **data the RS has direct access to** can be extracted without needing to replay any access token.

### 2.1. Classifying Data by Consequence

For example, `orders-api` handles:

- **Order identifiers:** can correlate user information.
- **Shipping information:** personal data.
- **Totals and order statuses:** business data.
- **Cancellation/refund operations:** financial or operational impact.
- **Access logs/traces:** can contain user info or tokens if misconfigured.

The evaluation question is not just “what scopes does a token have?” but also **“what data can the `orders-api` process actually read/write without a valid OAuth request?”**

### 2.2. Identifying Crown Jewels

A system might set priority goals:

~~~text
Crown jewels:
  - Dữ liệu payment và PII.
  - Quyền cập nhật trạng thái thanh toán/hoàn tiền.
  - Credential dùng để truy cập downstream systems.
  - Quyền sửa policy hoặc triển khai service.
  - Token introspection credentials có phạm vi toàn tổ chức.

Desired security outcome:
  Compromise một orders-api pod không được dẫn đến
  truy cập payments-api hoặc dữ liệu mọi tenant.
~~~

The “desired outcome” must be testable. If all RSs share one superuser DB credential, that goal **cannot be achieved merely by putting an audience in tokens**.

## 3. Architecture and Trust Boundaries

A system may have these zones:

~~~mermaid
flowchart LR
    C["OAuth Client"] -->|"HTTPS + AT"| G["API Gateway / WAF"]
    G -->|"TLS hoặc mTLS"| R["orders-api\nResource Server"]
    R -->|"HTTPS, RS auth"| A["Authorization Server\nIntrospection"]
    A --> T[("Token state store")]
    R -->|"Restricted DB credential"| D[("Orders database")]
    R -->|"Service credential"| P["Payments API"]
    G -.->|"Trusted request context"| R
    O["Monitoring / Audit"] <-->|"Telemetry hạn chế"| G
    O <-->|"Telemetry hạn chế"| R
~~~

**Trust boundaries to mark:**

1. **Internet/Client → Gateway:** requests and access tokens arrive from untrusted zones.
2. **Gateway → RS:** backend trusts gateway-verified metadata only if no bypass exists.
3. **RS → AS:** RS is an **introspection caller** with its own privileges, not the AS.
4. **RS → database:** DB credentials have separate privileges, distinct from OAuth Clients.
5. **RS → downstream RS:** tokens and workload identities may have different audiences/scopes.
6. **RS → telemetry/CI/CD:** logs, secrets, and deployment privileges cross new boundaries.
7. **Region/pod → region/pod:** replication/caching is not automatically trust equivalence.

### 3.1. The Most Dangerous Boundary

If an RS is unconditionally trusted by downstream services simply because it sits on the internal network:

~~~text
orders-api compromised
  -> gọi payments-api qua private network
  -> payments-api tin "đến từ nội bộ"
  -> bỏ qua audience, scope hoặc service authorization
~~~

This is a **trust boundary vulnerability**. For privileged operations, downstream services must enforce **independent authorization**, not rely solely on source IP, `X-Forwarded-User`, or service-mesh mTLS presence.

### 3.2. Why Does TLS Not Protect Data Inside the RS?

TLS protects data **on authenticated and encrypted connections**. Once the Gateway or RS terminates TLS, the request-handling process must read headers/bodies and can read plaintext tokens.

Thus:

- TLS prevents network eavesdroppers.
- TLS **does not** hide tokens from a legitimate process controlled by an attacker.
- Service-to-service mTLS authenticates workloads, yet if an attacker controls a workload holding the private key or signing access, they can abuse its active privileges.

## 4. Compromise Scope and Attacker Assumptions

Never just say “the RS got hacked” without specifying **the level of control**.

| Level | What Can the Attacker Do? | What Cannot Be Assumed |
|---|---|---|
| **Access log exposure** | Read previously logged tokens/information | Does not automatically access RAM or DB |
| **Reading files/container volumes** | Read configs, secrets, on-disk caches | Cannot necessarily alter request logic |
| **Reading process memory** | Extract passing bearer tokens, credentials, in-flight data | Does not automatically hold deploy or DB admin rights |
| **In-process remote code execution** | Run logic under RS identity, steal credentials, alter request handling | Does not automatically compromise AS or other RSs |
| **Pod/node takeover** | Interfere with workloads and network, read mounted secrets | Depends on cluster isolation and node privileges |
| **CI/CD/deployment identity takeover** | Modify builds/configs, establish persistence | Depends on CI privilege scope and artifact signing controls |
| **Shared API Gateway takeover** | Affect multiple routes, headers, and TLS boundary | Does not by default gain AS token-issuance rights |

### 4.1. Attacker Capabilities to Consider

A practical threat model evaluates:

- Can they read **Bearer tokens** passing through the RS?
- Can they read/write the **introspection cache** and forge **`active=true`**?
- Can they access **introspection credentials** or workload certificates?
- Can they call the AS or downstream services from the RS's network identity?
- Can they alter **authorization middleware** before routes execute?
- Can they extract data via the **RS's DB account**?
- Can they modify logs, audits, or security alerts?
- Can they mint fresh tokens via a valid flow using **Client credentials** given to the RS?
- Can they modify Gateway policies, deployments, or namespace secrets?

Do not assume an attacker holds the AS signing key merely by compromising an RS; with **opaque tokens**, the RS normally **does not hold the AS's token-signing key** to check state.

### 4.2. Desired Security Outcome

A testable objective:

> When an `orders-api` instance is compromised, damage is confined to that instance/service's own privileges and data; the attacker cannot mint valid access tokens, cannot introspect tokens outside allowed scope, and cannot use `orders-api` credentials to access `payments-api` with higher privileges.

**Absolute isolation cannot be promised** when an RS holds full access to a shared database containing all tenants' data. Least-privilege boundaries must be designed upfront.

## 5. STRIDE: Enumerating Threat Categories

**STRIDE** helps organize threat analysis across six categories.

| Category | What Can Resource Server Compromise Cause? | Typical Controls |
|---|---|---|
| **S — Spoofing** | Use RS credentials to impersonate service/introspection caller | Dedicated workload identities, short-lived credentials, rotation, AS authorization |
| **T — Tampering** | Alter policies, DB data, introspection caches, or responses | Enforcement at independent boundaries, write restrictions, integrity controls |
| **R — Repudiation** | Delete/alter local logs to deny actions | Centralized auditing, immutable/write-once records, correlation IDs |
| **I — Information disclosure** | Extract raw tokens, user metadata, DB data, secrets | Data minimization, redaction, isolation, least privilege |
| **D — Denial of service** | Overload RS/AS via introspection or corrupt caches | Rate limits, quotas, circuit breakers, HA, bounded retries |
| **E — Elevation of privilege** | Use service identity to exceed intended DB/downstream scope | Separate roles, audience restrictions, policies at each downstream |

### 5.1. Why STRIDE Alone Is Not Enough

STRIDE ensures **no risk category is missed**, yet it does not determine:

- Which scenarios are feasible on the concrete infrastructure?
- Which privileges does the attacker already hold?
- Which assets are most valuable?
- Which controls are truly independent of the RS?
- Damage level and detection delay?
- Which team owns the response plan?

STRIDE categories must be translated into **attack scenarios with explicit preconditions, evidence, impacts, and controls**.

## 6. Attack Tree: From a Compromised RS to Consequences

~~~mermaid
flowchart TD
    ROOT["Attacker kiểm soát orders-api"] --> T["Đánh cắp token/credentials"]
    ROOT --> D["Đọc/sửa dữ liệu trực tiếp"]
    ROOT --> B["Bypass policy ở RS"]
    ROOT --> L["Lateral movement"]
    ROOT --> P["Che giấu và duy trì truy cập"]

    T --> T1["Raw access token trong RAM/log"]
    T --> T2["Introspection caller credential"]
    T --> T3["Downstream service credential"]

    D --> D1["Orders DB qua quyền service"]
    B --> B1["Bỏ qua middleware"]
    B --> B2["Giả cache active/claims"]

    L --> L1["Reuse AT ở API khác"]
    L --> L2["Gọi downstream qua workload identity"]
    L --> L3["Lợi dụng shared credentials"]

    P --> P1["Xóa local logs"]
    P --> P2["Sửa workload/config"]
~~~

Branches are blocked by distinct controls:

- **Audience** blocks token reuse at another RS **if that RS verifies audience properly**.
- **AS introspection caller authorization** curbs one RS credential from probing arbitrary token metadata.
- **DB least privilege** limits how much data the RS can reach directly.
- **DPoP/mTLS-bound access tokens** reduce off-RS reuse of leaked tokens **externally** without the corresponding key/certificate.
- **Independent auditing** prevents local log deletion from erasing all evidence.
- **Separate deployment identities** cut the path from pod compromise to environment-wide modification.

**No single control makes a fully compromised RS a trusted environment.**

## 7. Stealing Bearer Opaque Access Tokens at the RS

### 7.1. Where Do Tokens Pass Through?

~~~text
Client -> Gateway -> RS:
  Authorization: Bearer <OPAQUE_ACCESS_TOKEN>

Các nơi token có thể xuất hiện trong một khoảng thời gian:
  - HTTP request parser.
  - Reverse proxy/WAF đã terminate TLS.
  - Application memory.
  - Middleware authentication.
  - Introspection request body do RS tạo.
  - Debug log/trace nếu redaction sai.
  - Crash dump hoặc heap dump.
  - Introspection cache key nếu lưu raw token.
~~~

Even when the AS **stores only HMAC token digests**, the RS process still must **receive the raw token string from the Client** to send to introspection. An attacker able to read RS RAM can steal tokens without attacking the AS database.

### 7.2. What Can an Attacker Do with an Exposed Token?

Suppose a Bearer token:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893489300
}
~~~

An attacker can try:

- Calling **`orders-api`** while the token remains active with matching permissions.
- Calling another API to probe for **audience validation** bugs.
- Calling sensitive routes to probe for **scope/ownership check** bugs.
- Dropping tokens into logs or other tools, increasing secondary credential leakage.

However, **the token gains no permissions at `payments-api`** if audience is strictly `orders-api` and `payments-api` enforces audience properly.

### 7.3. Do Stolen Tokens Expire Immediately?

No. Discovering an RS compromise **does not automatically make all prior tokens inactive**. You must:

- Identify the set of potentially exposed tokens.
- Determine the timeline from when the attacker could read requests/logs.
- Revoke related tokens/grants per AS policy.
- Bound positive introspection caches and push invalidation where supported.
- Stop the attacker from capturing new tokens by **isolating the RS before or alongside revocation**.

**Revoking tokens without isolating the compromised RS** lets the attacker keep harvesting new tokens from subsequent valid requests.

### 7.4. Do Not Expect Token Entropy to Help Once the Raw Token Leaks

A 256-bit random token protects against **guessing**. Once an attacker holds the exact string, entropy does not prevent **Bearer token replay**.

Protection must come from **sender constraints**, narrow scope/audience, TTL, revocation, and isolating trust boundaries.

## 8. Exposed RS Introspection Credentials

In opaque token architectures, an RS typically holds permission to call the **AS introspection endpoint**. This can be a Client credential, private key/certificate, or workload identity recognized by the AS.

Example:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>
~~~

An attacker controlling the RS can try extracting **`RS_INTROSPECTION_CREDENTIAL`**. This differs from compromising the **AS**; introspection credentials should hold **strictly limited privileges**.

### 8.1. Primary Risks

- Impersonating the RS to call introspection and **check tokens the attacker obtains**.
- Exploiting endpoints returning excessive metadata such as subject, `client_id`, audience, or grant details.
- Heavily loading the AS with bulk introspection requests.
- Abusing shared credentials across RSs to view token states of other applications.
- Using introspection permissions as a system-discovery vector if the AS fails to bound returned info.

**The AS must never treat mere caller authentication success as permission to view every token across the system**.

### 8.2. AS Must Enforce Caller Authorization

Defensive design:

1. Each RS has its **own credential/identity** for introspection.
2. AS verifies the caller and allows only **matching tokens/audiences/resources/tenants**.
3. AS may return **`active=false`** for tokens outside caller scope per policy, or reject requests per rules; never leak unauthorized metadata.
4. Expose only metadata fields genuinely required by the RS.
5. Rate limits, quotas, and audits run at the AS, independent of the RS.
6. Introspection credentials carry no rights to **issue or revoke tokens** without separate justification.

A credential permitted only to **introspect `orders-api` tokens** must never work to request **`payments:execute`**.

### 8.3. Distinguishing Caller Errors from Inactive Tokens

| Result | Semantics |
|---|---|
| **HTTP 200 + active=true** | Token has valid state in the context confirmed by AS |
| **HTTP 200 + active=false** | Token not confirmed active for this query/caller |
| **HTTP 401/403 introspection** | RS caller not authenticated/authorized |
| **Timeout/5xx** | No fresh state conclusion |
| **TLS certificate error** | AS endpoint unverified |

When an RS's introspection credential is revoked, **legitimate RSs may temporarily stop verifying tokens**. Systems must prioritize **failing closed**, alongside plans for fresh credential issuance and traffic/rollback management.

## 9. Abusing AS Data Reads via Introspection

Suppose an introspection response returns excessive metadata:

~~~json
{
  "active": true,
  "sub": "user-42",
  "email": "person@example.vn",
  "customer_tier": "premium",
  "scope": "orders:read payments:execute",
  "aud": ["orders-api", "payments-api"],
  "exp": 1893489300,
  "internal_risk_label": "high"
}
~~~

Not every metadata field in this example is a default RFC 7662 field; extra fields depend on the AS and profile. A compromised RS can harvest those **unneeded** fields for sensitive data.

### 9.1. Minimizing Metadata per Querier

For `orders-api`, the response might only need:

~~~json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

If tokens use DPoP/mTLS-bound profiles, the RS also needs appropriate **confirmation metadata**. The AS should evaluate whether **email, tenant display name, or internal risk scores** are actually necessary.

**Data minimization does not replace authorization**, yet limits losses if an RS leaks introspection responses.

### 9.2. Never Let the AS Trust Claims Sent by the RS

The RS sends the token and caller authentication info. It **must never instruct the AS to return `active=true`** via parameters like `trusted=true` sent by an unauthorized Client/RS.

The Authorization Server must **look up authoritative token state** and enforce its own policies. A compromised RS must never alter **`issued_at`, `exp`, `aud`, `scope`, `client_id`** in token state through the introspection API.

### 9.3. Never Confuse `token_type_hint` with Proof of Token Type

**`token_type_hint=access_token`** is only a hint optimizing AS lookup; it does not prove the token string is genuinely an access token. AS and RS must enforce verified credential types per contract to prevent refresh/ID token confusion.

## 10. Bypassing Permission Checks in a Compromised RS

This is a critical boundary limit of OAuth.

A healthy RS may execute:

~~~text
Request -> TLS/Gateway -> parse token -> introspect
        -> active -> exp -> aud -> scope -> tenant/ownership
        -> database operation
~~~

Yet when an attacker **controls the RS process**, they can modify logic or call the DB directly within current privileges.

### 10.1. “Having Middleware” Does Not Prove Middleware Still Runs

If middleware sits inside **the same compromised process**, an attacker can:

- Skip a verification step.
- Forge introspection cache results.
- Swap internal principals/contexts.
- Return responses straight from the DB.
- Bypass ownership checks.

Thus **controls running inside the compromised zone cannot be treated as independent boundaries** when evaluating attacker containment.

### 10.2. Real Defense-in-Depth Must Be Independent

For example:

- `orders-api`'s DB account can read only required tables.
- Payments API independently verifies tokens/audiences and authorizes every operation.
- AS restricts introspection callers and issuance.
- Gateway forces all inbound traffic through separate policy and blocks direct backend access.
- Audits stream to an independent service with append-only write rights.
- Cloud IAM blocks the pod from assuming AS identities or deploying other services.

**Independent enforcement** does not stop an attacker from doing everything within the compromised RS's legitimate permissions, yet **shrinks the scope they can impact**.

### 10.3. Does Row-Level Security Help?

If the database enforces **row-level security** policies based on an identity/context genuinely verified by the DB and unforgeable by the RS, exposed data scope can be reduced.

Conversely, if the database merely trusts a **`tenant_id` variable SET by the RS** and skips further checks, a compromised RS can spoof other tenants. **Enabling RLS does not create an independent boundary** if the identity/context source remains under the compromised RS's control.

## 11. How Do Audience and Scope Limit Lateral Movement?

### 11.1. Audience Restriction

Suppose the AS issues a token:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893489300
}
~~~

An attacker steals the token at `orders-api` and brings it to `payments-api`:

~~~http
POST /payments/transfer HTTP/1.1
Host: payments.example.vn
Authorization: Bearer <ORDERS_ACCESS_TOKEN>
~~~

**`payments-api` must reject** because the audience does not target `payments-api`, even though the token has `active=true` at the AS.

Precondition: `payments-api` must actually verify **its own audience** and trust AS metadata. If it checks only `active=true`, audience restriction is unenforced.

### 11.2. Scope Does Not Replace Domain Authorization

A token carrying **`orders:read`** scope may allow reading orders of an eligible user/tenant. It does not mean the user can read **every** order.

A healthy RS must verify:

~~~text
token active
AND token audience == orders-api
AND token scope includes orders:read
AND request tenant belongs to trusted principal context
AND requested order belongs to permitted domain
~~~

Once **`orders-api` is fully compromised**, in-process checks can be bypassed. Protecting data even when the process fails requires restricting DB/API privileges and placing controls at independent boundaries.

### 11.3. Multi-Audience Tokens Widen Blast Radius

A token issued for:

~~~json
{"aud": ["orders-api", "payments-api"]}
~~~

can work at both RSs if scopes/policies match. If leaked at `orders-api`, it can potentially be tried at `payments-api`.

**Prefer resource-specific tokens** whenever architecture allows, per [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707). Do not issue broad-privilege tokens just to reduce Client token-request counts.

### 11.4. Never Trust Audience/Scope Data from Client Requests

RS must use metadata verified by the AS. Attackers must not turn:

~~~text
X-Token-Scope: payments:execute
X-Token-Audience: payments-api
~~~

into real permissions. Client-declared headers are never OAuth authorization evidence.

## 12. Tokens Used Downstream: Service-to-Service Communication

An RS may call another service to fulfill an API request.

~~~mermaid
flowchart LR
    C["Client"] -->|"AT audience orders-api"| O["orders-api"]
    O -->|"Service credential hoặc AT downstream"| P["payments-api"]
    O -->|"DB credential"| D[("Orders DB")]
    A["AS"] -->|"Cấp token audience riêng"| O
    P -->|"Xác minh identity/token riêng"| A
~~~

### 12.1. Anti-Pattern: Forwarding Raw Access Tokens

A dangerous design:

~~~text
orders-api nhận access token cho orders-api.
orders-api forward nguyên token ấy sang payments-api.
payments-api chấp nhận vì active=true và cùng issuer.
~~~

Flawed because a token issued for `orders-api` may **not be intended for `payments-api`**. Audience must be verified at the receiving service.

### 12.2. When Delegated Downstream Access Is Needed

Some architectures need `orders-api` to call `payments-api` on behalf of a user. Consider **token exchange** or a separate AS-issued token matching target audience, scope, and policy.

Never turn an `orders:read` token into `payments:execute` yourself. Token exchange must be controlled by the AS, binding Client/actor/subject, resource, and expiry—not self-asserted permissions declared by the RS.

### 12.3. Workload Identity Does Not Equal User Authorization

mTLS between `orders-api` and `payments-api` proves **service identity**. It does not prove `user-42` is permitted to create a payment for order 123.

Downstream services must verify the right **privilege type**: service-to-service privileges, delegated user privileges, resource ownership, and any required business policies.

### 12.4. Restricting Service Accounts

- Never reuse the same Client secret across all RSs.
- Never grant broad token-issuance permissions to introspection-only services.
- Limit DB permissions strictly to `orders-api`'s tasks.
- Never share powerful cloud IAM roles across workloads in distinct trust boundaries.
- Prefer short-lived workload credentials/rotation and monitor issuance.
- Ensure a single RS identity can be revoked/disabled without taking down the entire system.

## 13. Do DPoP-Bound Tokens Help When an RS Is Compromised?

**Helpful within specific bounds, yet cannot protect everything.**

With DPoP-bound access tokens:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: DPoP <OPAQUE_ACCESS_TOKEN>
DPoP: <SIGNED_DPOP_PROOF>
~~~

The AS binds the token to **`cnf.jkt`**, and the RS must check proof signature, key binding, `htm`/`htu`, `iat`, `jti`, `ath`, and nonce where applicable.

### 13.1. If Attacker Steals Only the Token from the RS

When the DPoP private key stays on the Client and **remains unexposed**, the attacker cannot forge new proofs for requests to an independent RS they do not control.

This curbs taking a token exposed at `orders-api` to another API and impersonating the user.

### 13.2. If Attacker Steals Token and a Used Proof

A DPoP proof whose `jti` was already accepted should be rejected by replay detection within the same protection scope, if other RSs share consistent replay state.

If the proof is unused, the attacker may try to **race** the Client within the time/nonce window. Hence DPoP does not replace TLS, `jti` replay caches, or short proof lifetimes.

### 13.3. If the Proof-Verifying RS Itself Is Compromised

An attacker controlling **`orders-api` itself** can skip proof validation or read data using process privileges; **DPoP does not make that process trustworthy**.

DPoP mainly curbs **external token reuse** outside the attacker's control zone while keys stay safe and other RSs enforce binding.

### 13.4. If the Client Key Also Leaks

When an attacker holds both the access token and DPoP private key, they can craft valid proofs. Expiration, revocation, key rotation/re-authorization, monitoring, and incident response remain essential.

### 13.5. Do Not Confuse DPoP with JWT Access Tokens

The DPoP proof is a JWT; the access token can still be opaque. With opaque tokens, the RS fetches **`cnf.jkt`** from AS introspection or an equivalent trusted source.

Never trust a public key an attacker provides in a proof without checking it against **`cnf.jkt` bound to the access token by the AS**.

## 14. mTLS-Bound Tokens and Limits of Certificate Binding

[RFC 8705](https://www.rfc-editor.org/rfc/rfc8705) describes mTLS Client authentication and certificate-bound access tokens.

Introspection metadata example:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "exp": 1893489300,
  "cnf": {
    "x5t#S256": "<CLIENT_CERTIFICATE_THUMBPRINT>"
  }
}
~~~

The RS compares the connection-authenticated Client certificate against the binding supplied by the AS.

### 14.1. When Only the Token Leaks

An attacker lacking the matching certificate/private key cannot easily present the token to an independent RS verifying mTLS bindings.

### 14.2. When the RS Process Is Compromised

Client mTLS **does not hide data from an RS already permitted to handle the request**. Attackers can abuse privileges and data of the compromised process.

**Workload service-to-service** mTLS also differs from **certificate-bound access tokens**. A workload certificate does not permit an RS to bypass audience/scope checks.

### 14.3. When the RS Uses mTLS to Authenticate to the AS

If an RS's private key/identity used to call introspection is compromised in usage, revoke/rotate the workload credential or restrict permissions at the AS. An HSM can prevent raw private key export, yet an attacker controlling a process permitted to sign can **abuse authentication capability during compromise**.

## 15. Introspection Cache: Read or Modified

An RS may cache introspection results:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

### 15.1. Cache Disclosure

If an attacker reads the cache, they can learn:

- Token identifiers if cache keys store raw tokens.
- Metadata about subject, Client, scope, audience.
- Lifetimes and access patterns.

**Never use raw bearer tokens as cache keys** where logs/dumps might capture them. Use an **HMAC digest** with a separate secret to limit cache-layer exposure.

Still, if an attacker already reads RS RAM where tokens arrive, **HMAC keys cannot save passing tokens**. This is a risk-reduction control, not an absolute guarantee.

### 15.2. Cache Tampering

If an attacker alters cache entries:

~~~text
active=false -> active=true
scope=orders:read -> orders:write
aud=orders-api -> payments-api
~~~

and middleware trusts cached entries without integrity checks, authorization decisions fail.

Controls:

- Keep caches inside write-restricted boundaries.
- Never share a single public Redis cache across multiple systems.
- Namespace by issuer/audience/tenant/policy.
- Restrict who can alter `active` metadata.
- Independent enforcement when guarding against RS process compromise.
- Verify `exp` and policies at trusted locations.

**If an attacker can alter the authorization process itself**, cache ACLs alone will not stop them from bypassing code. Threat models must document residual risk.

### 15.3. Cache Keys Must Carry Enough Context

Conceptual expression:

~~~text
cache_key =
    HMAC(cache_secret, raw_access_token)
    + trusted_issuer_id
    + resource_server_audience
    + tenant_or_validation_policy_context
~~~

Concatenate unambiguously. Introspection results for `orders-api` must never apply to `payments-api`.

### 15.4. Cache TTL and Revocation

~~~text
remaining = exp - now_epoch_seconds

positive_cache_ttl = max(
    0,
    min(
        max_policy_cache_ttl,
        remaining - safety_margin
    )
)
~~~

Never keep **`active=true`** past `exp`. Cache hits still require checking scope/audience, resource rights, and sender proofs if any.

If the AS revokes a token at time `t`, an RS caching `active=true` may stay valid for a few seconds per policy; maintain a **revocation-lag budget**. When an RS is compromised, the attacker may tamper with caches or disable revalidation, so **isolating the compromised RS** matters more than merely shrinking TTL.

## 16. Expiration, Rotation, and Revocation in RS Incidents

### 16.1. Short Access Token TTL

Short TTLs limit how long an **exposed Bearer token** stays usable before expiration, provided the attacker lacks grants/credentials to mint new tokens.

However, if a compromised RS keeps serving traffic, attackers can harvest **fresh tokens continuously**; shrinking TTL does not cure the root cause.

### 16.2. Revocation

The AS can mark access tokens inactive per [RFC 7009](https://www.rfc-editor.org/rfc/rfc7009) and internal policies.

Incident plans must answer:

- Which tokens traversed the RS during the compromise window?
- Can revocation target grant, Client, tenant, or family?
- What is the impact on legitimate users/Clients?
- How long until RSs/caches/replicas observe it?
- Must Client credentials or DPoP/mTLS keys be rotated?
- Is there a safe user reauthorization/recovery path?

### 16.3. Refresh Tokens Should Normally Not Exist at the RS

An RS receives **access tokens** for Resource APIs and does not need raw refresh tokens to introspect or authorize.

If a compromised RS can read **users' refresh tokens**, that signals flawed Client/server boundary design or a special flow requiring review.

If a backend acts as both **OAuth Client and RS**, separate roles/logical permissions/credential storage; never assume every credential visible in the process belongs to RS needs.

### 16.4. Refresh Token Rotation Does Not Replace Containment

If Clients use refresh token rotation, stealing only access tokens from the RS does not necessarily enable refreshing. That helps.

Still, if an attacker gets **Client secrets or refresh tokens** because the architecture placed them in the same process, family revocation, Client credential rotation, and reuse handling may be needed.

### 16.5. Token Issuance Policy Post-Compromise

The AS may decide to:

- Temporarily block or restrict suspected compromised Client/service identities.
- Reduce token TTL or scope for at-risk workloads per policy.
- Force reauthentication/reauthorization.
- Issue narrow-audience tokens to clean deployments.
- Monitor issuance/introspection after recovery.

**Do not blindly expire every token across the organization** without assessing impact and scope, yet never rely solely on natural expiration while credentials are being abused.

## 17. Logs, Traces, and Crash Dumps: Secondary Token Leak Paths

An RS can be compromised **through where logs are stored**, not necessarily through request handlers.

### 17.1. Anti-Pattern: Logging All Headers

~~~text
[DEBUG] GET /orders/123
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
X-Request-Id: ...
~~~

Centralized logs may be readable by many people and retained longer than access token TTLs. While tokens remain unexpired, log readers can reuse them. Worse, logs can capture **refresh tokens or RS introspection credentials** if middleware dumps every request.

### 17.2. Layered Redaction

- Gateway/WAF: redact **Authorization**, **DPoP**, Cookie, Client assertions.
- Application: never log raw access tokens or token/introspection endpoint bodies.
- Tracing: forbid capturing sensitive headers/bodies by default.
- Error reporting: never attach full HTTP dumps containing credentials.
- Crash/heap dumps: restrict generation, access rights, and retention.
- Observability: use derived safe token identifiers; never put tokens in metric labels.

### 17.3. Independent Auditing

If attackers can delete local logs, maintain **centralized audits** where the RS has write-only minimal privileges and cannot delete or alter stored events.

Never claim “immutable logs” if attackers also hold cloud IAM rights governing the log bucket. Separating administrative privileges and testing log tampering/deletion resistance are crucial.

### 17.4. Response When Raw Tokens Are Found in Logs

1. Stop further credential logging.
2. Restrict read access to existing logs.
3. Identify the time window and exposed credential types.
4. Revoke/rotate credentials per risk and scope.
5. Inspect for signs of anomalous token use.
6. Adjust retention, redaction, and alerts.
7. Verify fixes with synthetic test data, never real credentials.

**Deleting logs without revoking unexpired credentials** may leave the exposure unresolved.

## 18. API Gateway Compromise or Bypass Changes the Threat Model

If the Gateway validates tokens and forwards an identity header:

~~~http
X-Authenticated-Subject: user-42
X-Authenticated-Scopes: orders:read
~~~

Backends should trust these fields only if:

- The Gateway properly verified the token/proof.
- Clients cannot spoof those headers themselves.
- The Gateway strips/overwrites headers from untrusted sources.
- Gateway–backend channels are authenticated and protected.
- Backends have no public path bypassing the Gateway.
- Context preserves integrity and binds to the right request.

### 18.1. When the RS Is Compromised

If attackers control the backend, they can ignore identity headers or read data directly. The Gateway stops **unauthorized requests at the edge**, yet does not control internals of an already-compromised process.

### 18.2. When the Gateway Is Compromised

A compromised shared Gateway can:

- See Bearer tokens for **multiple RSs**.
- Alter forwarded identity/authorization contexts.
- Route traffic to wrong endpoints.
- Tamper with DPoP `htu` contexts and HTTP methods.
- Disable redaction or increase sensitive logging.

Therefore, maintain a separate threat model for Gateway compromise rather than equating its blast radius with a single `orders-api` pod.

### 18.3. Never Trust Self-Declared `X-Forwarded-*`

An **`X-Forwarded-Proto: https`** header is not proof of TLS if an attacker can send it directly. Verify the **trusted proxy chain** and block backend access outside expected boundaries.

## 19. Data Stores and Tenant Isolation

### 19.1. Database Least Privilege

`orders-api` may need only:

~~~text
SELECT / UPDATE trên orders theo những operation được cho phép
Không cần:
  - Quyền schema admin.
  - Quyền đọc Client secrets.
  - Quyền đọc payments ledger.
  - Quyền xuất toàn database.
  - Quyền tạo user DB mới.
~~~

Separate DB roles limit damage upon process compromise. Where possible, use **stored procedures, RLS with unforgeable identity, or data access services** to enforce controlled boundaries.

### 19.2. Tenant Isolation

If one instance serves multiple tenants using one DB credential with global read rights, **a single RS compromise can impact every tenant** even if normal API requests check tenants.

When strong tenant isolation is required:

- Consider partitioning data/credentials by tenant or trust domain.
- Enforce permissions at independent data services/databases.
- Avoid relying solely on tenant context variables declared by a compromised process.
- Check for non-HTTP data access paths.
- Weigh cost, operational overhead, and complexity trade-offs.

### 19.3. Backups/Snapshots Are Independent Assets

During an incident, snapshots may hold PII or secrets accessible via workload storage permissions.

Never grant backup reading or snapshot management privileges to service accounts needing only runtime data access. Backups/restores require separate identities, encryption, and auditing.

## 20. Network Segmentation and Service Identity

Multi-service architectures suffer lateral movement easily if every pod:

~~~text
- Gọi được mọi API nội bộ.
- Dùng chung Kubernetes service account.
- Dùng chung DB credential.
- Có quyền đọc toàn bộ secrets namespace.
- Được tin chỉ vì đi từ private IP.
~~~

### 20.1. Network Controls

- **Default-deny network policies** between service groups where feasible.
- Open egress from `orders-api` only to AS introspection, Orders DB, and genuinely needed downstreams.
- Block access to unnecessary metadata/admin endpoints.
- Enforce DNS and endpoint allowlists per contract.
- Monitor anomalous egress and data transfer volumes.

Network segmentation limits connectivity yet **does not replace authorization**: if `orders-api` can reach `payments-api`, `payments-api` must still verify permissions on every call.

### 20.2. Workload Identity

Each RS should have its own service identity, never sharing credentials across workloads of differing risk.

When an identity leaks:

- That specific identity can be revoked/disabled.
- No need to rotate shared secrets across dozens of services if cleanly separated.
- Audits attribute requests to reliable sources.
- AS ties introspection permissions to specific workload identities.

### 20.3. Short-Lived Credentials and Rotation

Short-lived service credentials limit abuse if an attacker steals one credential and loses access across rotations.

Yet if an attacker **still controls the RS** and can fetch fresh credentials, rotation alone does not resolve the intrusion. **Isolate the workload, revoke the identity, and eliminate persistence**.

## 21. Signals to Detect RS Compromise

### 21.1. Collectibles Signals

| Signal | What Might It Suggest? | Limitation |
|---|---|---|
| Introspection QPS spike per RS identity | Abnormal token probing/queries or Client bugs | Requires baselines and valid load context |
| AS sees RS introspecting out-of-audience tokens | Probing off-scope credentials | AS must separate policy from integration bugs |
| RS calling non-allowlisted downstream endpoints | Lateral movement | Must verify legitimate service-to-service flows |
| Egress to new destinations/high data volumes | Exfiltration | Could reflect business changes |
| Anomalous DB queries | Data harvesting or API bypass | Requires independent DB auditing |
| Many 401/403 audience/scope errors | Wrong-context token use, probing rights | Could be Client bugs |
| Tokens appearing in URLs/logs | Logging flaws and leaks | Requires redaction detectors |
| Unusual container/host processes | Code execution, persistence | Requires runtime security |
| Unusual secret manager requests | Credential harvesting | Distinguish legitimate rotations |
| Deployment artifact/config changes | Tampering | Requires attestations/change audits |
| Audit gaps or disabled agents | Hiding activity | Requires central monitoring |
| DPoP `jti` replay anomalies | Proof reuse or buggy Client retries | Does not prove RS compromise alone |

**A single metric never proves compromise.** Correlating **identity, timing, routes, deployments, network egress, and authorization failures** yields higher confidence.

### 21.2. Separating Detection Sources

A compromised RS can silence its own logs, yet struggles to alter:

- AS introspection audits.
- Gateway ingress/access counts.
- DB audits.
- Cloud identity/security logs.
- Network flow logs.
- External synthetic probes.
- Independent incident response evidence stores.

**Independent signals** curb attackers hiding all traces.

### 21.3. Safe Telemetry Collection

Keep raw access tokens/secrets out of alerts and incident tickets. Use request IDs, service identities, safe token digests, scope/audience identifiers, and timestamps under suitable privacy policies.

## 22. RS Compromise Response Procedure

A realistic plan needs **action ordering and accountable owners**, because delayed containment lets attackers keep harvesting new tokens.

### 22.1. Phase 1 — Confirm and Triage

Collect minimum facts:

- Which RS/service/instance is suspected?
- When was it detected? What is the **earliest plausible compromise time**?
- Can the attacker read RAM/logs, execute code, or modify deployments?
- Which token types, data classes, and audiences did the RS handle?
- Which introspection/downstream credentials might have been accessed?
- Are there signs of AS, DB, or other API access?
- How reliable is the evidence?

Do not wait for every answer before containment when ongoing risk is high.

### 22.2. Phase 2 — Containment

Authorized actions per incident plan may include:

1. **Drain/divert traffic** away from suspected instances.
2. **Isolate workloads** from networks and protected data.
3. Revoke/disable the **RS introspection identity** and suspected downstream credentials.
4. Restrict workload egress and cloud/IAM/Kubernetes rights.
5. Stop fresh raw access token capture in RAM/logs by removing from traffic.
6. Temporarily heighten monitoring at AS, Gateway, DB, and downstream services.

To preserve evidence, depending on severity you may take a **controlled snapshot before deleting pods** if it does not prolong attacker access; this is an incident response team decision, not a rigid rule.

### 22.3. Phase 3 — Contain Exposed Credentials

- Identify access tokens that may have passed through the RS during the compromise window.
- Revoke tokens/grants per supported evidence and AS authority.
- Rotate introspection credentials, service credentials, and potentially exposed keys.
- Assess DPoP/mTLS-bound tokens: standalone token leaks differ from token + private key leaks.
- Emit cache invalidations where supported; tighten cache TTLs if policy permits.
- Notify RSs/downstreams sharing related audiences; heighten independent checks.

### 22.4. Phase 4 — Investigate Data and Lateral Movement

- Inspect DB queries, read volumes, export events.
- Identify potentially accessed tenants and datasets.
- Cross-check AS introspection audits, Gateway logs, and downstream API calls.
- Check policy, deployment, IAM, and credential modifications.
- Determine whether attackers touched Client secrets/refresh tokens.
- Evaluate security/privacy notification duties per organizational policy and applicable laws.

Never conclude “no signs in RS logs = no incident” if the attacker could delete local logs.

### 22.5. Phase 5 — Recover from Trusted Sources

- Replace with verified images/artifacts rather than merely restarting compromised processes.
- Patch root cause, reduce privileges, and close the attack vector.
- Issue **fresh identities/secrets** with minimal scope.
- Verify AS/RS connectivity, TLS, introspection authorization, and cache keys.
- Test token invalidation, audience, scope, and ownership.
- Confirm downstream endpoints still verify permissions independently.
- Monitor post-recovery for persistence and re-compromise.

### 22.6. Phase 6 — Lessons Learned

Document:

~~~text
Incident scope:
  Which RS instances?
  Which credentials and token types?
  Which tenants and data classes?
  How long was exposure possible?

Control gaps:
  Logging? Shared credential? Excessive DB rights?
  No AS introspection caller scoping?
  Weak audience checks at downstream?
  Long cache TTL? Missing independent audit?

Actions:
  Owner, severity, deadline, verification test.
~~~

Not every investigation needs raw tokens or user lists published in broadly accessible docs. Use minimal data.

## 23. Safe Recovery Is More Than Rotating Secrets

A common mistake:

~~~text
Phát hiện RS compromised
  -> đổi Client secret
  -> restart pod cũ
  -> coi incident kết thúc
~~~

If the attacker retains RCE or persistence in the image, they can steal the **new secret**.

### 23.1. Four Independent Recovery Goals

| Goal | Question to Answer |
|---|---|
| **Eradication** | Have the entry point and persistence been eliminated? |
| **Credential recovery** | Were exposed secrets, tokens, and keys properly invalidated/rotated? |
| **Data integrity** | Was data altered? Can it be restored/reconciled? |
| **Authorization correctness** | Do RS and related APIs still enforce active/aud/scope/ownership properly? |

### 23.2. AS Introspection Credentials After Rotation

When replacing an RS credential, the AS should:

- Disable the old credential.
- Grant permissions only to the new workload identity.
- Preserve audience/resource scoping.
- Monitor introspection from the old credential and abnormal sources.
- Never grant issuance/revocation privileges to an introspection-only identity.

If multiple RSs share one credential, rotating it can trigger a broad outage. That is why **secrets must never be shared from the start**.

### 23.3. Token Revocation Propagation

Even after the AS revokes a token, healthy RSs holding `active=true` caches may accept it briefly per TTL. During a real incident, determine:

- Which caches are in use?
- Is invalidation supported?
- Does max TTL fit the revocation budget?
- Can all compromised instances be replaced/isolated?
- Do downstream APIs hold separate metadata caches?

**Never equate AS recording revocation with every Resource Server stopping access at the exact same instant.**

## 24. Risk Matrix and Priority Levels

Teams can assess **likelihood** and **impact** to prioritize controls.

| Scenario | Precondition | Assumed Impact | Key Controls |
|---|---|---|---|
| Raw Bearer token leaked in logs | Logs capture tokens, attacker reads logs | High if sensitive privileges | Redaction, TTL, revocation, sender constraints |
| RS introspection credential leaked | Secret/key extractable from process/store | Medium–high | Dedicated credentials, AS caller authz, rotation |
| RS queries DB outside HTTP authorization | RS holds broad DB privileges | Very high | Least privilege, independent DB controls |
| Token reused cross-resource | Wrong audience or target RS skips check | High | Per-resource audience, RS validation |
| Compromised RS alters authorization cache | Cache allows writes from RS | High | Cache isolation, independent controls, alerts |
| DPoP token exposed alone | Key unexposed, other RSs enforce properly | Lower than Bearer replay | `cnf.jkt`, proof, replay cache |
| mTLS workload credential abused | Attacker holds signing/identity access | Medium–high | Identity isolation, short-lived creds, revocation |
| Multi-tenant DB access | RS role reads all data | Very high | Tenant isolation, DB policies, partitioning |
| AS introspection overloaded | Compromised RS has egress to AS | Medium–high | Quotas, rate limits, WAF/AS isolation |
| Local audits deleted | Logs sit inside compromised boundary | Medium–high | Independent central auditing |
| Shared CI/CD token exposed | Pod holds deployment credential | Very high | Separate runtime/deployment identities |
| Snapshot restore contains old secrets | Restore omits rotation/reconciliation | High | Recovery procedures, revocation state |

**Impact ratings are examples only**, not conclusions for a real system. Assess based on concrete data classification, customers, financial authority, blast radius, and detection times.

### 24.1. Do Not Rate Risk by CVSS Alone

CVSS helps score technical bugs, yet threat models need:

- Business context and affected data.
- Privilege escalation feasibility.
- Remaining token validity duration.
- RS workload identity permissions.
- Introspection/revocation freshness.
- Downstream and multi-tenant data reachability.
- Independence of detection/response.

## 25. Pseudocode: AS Restricting Introspection Callers

This pseudocode is a **defensive model at the AS**, independent of whether the RS remains trustworthy.

~~~python
def introspect_for_resource_server(
    raw_token, authenticated_rs, now_epoch_seconds
):
    # RS authentication phải dùng nguồn đã đăng ký, TLS đáng tin.
    if not authenticated_rs or not authenticated_rs.can_introspect:
        return reject_http(401, "unauthorized_introspection_caller")

    if not bounded_token_input(raw_token):
        return {"active": False}

    try:
        record = token_store.lookup(protected_lookup_digest(raw_token))
    except StoreUnavailable:
        # Không biến backend outage thành token inactive.
        return reject_http(503, "introspection_unavailable")

    if record is None:
        return {"active": False}

    # Không cung cấp metadata ngoài quyền caller.
    if record.issuer != authenticated_rs.allowed_issuer:
        return {"active": False}

    if not resource_intersects_allowed_audience(
        record.audiences,
        authenticated_rs.allowed_resources,
    ):
        return {"active": False}

    if not tenant_policy_allows_introspection(authenticated_rs, record):
        return {"active": False}

    if record.token_class != "access_token":
        return {"active": False}

    if record.status != "active" or now_epoch_seconds >= record.expires_at:
        return {"active": False}

    if not grant_and_client_policy_still_allows(record):
        return {"active": False}

    # Data minimization: AS chỉ trả metadata caller thực sự cần.
    result = {
        "active": True,
        "client_id": record.client_id,
        "scope": allowed_scopes_for_rs(authenticated_rs, record),
        "aud": resource_audience_for_rs(authenticated_rs, record),
        "exp": record.expires_at,
    }

    if token_is_sender_constrained(record):
        result["cnf"] = confirmation_metadata_required_by_rs(record)

    return result
~~~

### 25.1. Why Enforce at the AS?

If the RS is compromised, checks like:

~~~python
if current_request_is_authorized():
    call_introspection()
~~~

running **inside the RS** can be bypassed. **The AS must enforce introspection caller permissions itself**, never relying on the RS's word that it checked permissions.

### 25.2. Metadata Scope Is Not Issuance Authority

`allowed_scopes_for_rs` in the example **limits visible metadata**; it must never **modify actual token rights in the store** or let the RS elevate its own scope.

### 25.3. RS Auth Errors Are Not Token Expiration

If an RS credential is revoked, the AS returns the appropriate caller error rather than disguising it as “all user tokens expired” in monitoring.

## 26. Pseudocode: Healthy Resource Server Validating Tokens

The code below applies while the **RS remains trusted**. It is not a defense against an attacker with RCE controlling the process.

~~~python
def handle_orders_request(request, now_epoch_seconds):
    if not trusted_tls_or_authenticated_gateway_context(request):
        return reject(400, "secure_transport_required")

    token = parse_single_bearer_authorization_header(request)
    if token is None or not valid_bounded_token(token):
        return reject(401, "invalid_token")

    try:
        info = introspection_or_verified_cache(
            token=token,
            issuer="https://auth.example.vn",
            resource_audience="orders-api",
        )
    except IntrospectionUnavailable:
        return reject(503, "token_validation_unavailable")

    if info.get("active") is not True:
        return reject(401, "invalid_token")

    if not verified_access_token_class(info):
        return reject(401, "invalid_token")

    exp = info.get("exp")
    if type(exp) is not int or now_epoch_seconds >= exp:
        return reject(401, "invalid_token")

    if "orders-api" not in normalized_audiences(info.get("aud")):
        return reject(401, "invalid_token")

    if "orders:read" not in set(info.get("scope", "").split()):
        return reject(403, "insufficient_scope")

    # Sender-constrained AT cần xác minh proof độc lập mỗi request.
    if not sender_proof_valid_when_required(request, info):
        return reject(401, "invalid_token")

    principal = verified_principal(info)
    order_id = trusted_route_params(request)["order_id"]

    if not resource_policy_allows(principal, "read", order_id):
        return reject(403, "forbidden")

    return orders_repository.read_authorized_order(
        principal=principal,
        order_id=order_id,
    )
~~~

### 26.1. Why Not Treat This as Stopping RS Compromise?

An attacker controlling the process can alter or skip **`handle_orders_request`**, forge principals, or query `orders_repository` directly under DB rights.

That is why **DB privileges must be restricted**, identities/networks/audits separated, and downstream checks placed **outside the compromised process**.

### 26.2. Never Turn 503 into Access Granted

If AS introspection times out and the RS lacks an unexpired verified cache, **fail closed**. For high-availability systems, use AS HA, risk-bounded positive caches, proper circuit breakers, and SLO design—never skip token checks.

## 27. Pseudocode: Blast-Radius Containment Playbook

This is a conceptual incident orchestration model, **not an auto-run script**. Real actions require permissions, change logs, and accountable owners.

~~~yaml
incident_playbook:
  trigger: "suspected_orders_rs_compromise"

  assess:
    - determine_affected_workloads_and_time_window
    - classify_access_to_tokens_secrets_and_data
    - correlate_as_gateway_db_and_cloud_audit
    - preserve_evidence_under_incident_policy

  contain:
    - remove_affected_instances_from_traffic
    - isolate_workload_network_and_identity
    - disable_compromised_introspection_credential
    - restrict_downstream_and_database_access

  credentials:
    - identify_potentially_exposed_access_tokens
    - revoke_tokens_or_grants_by_risk_and_scope
    - rotate_rs_and_downstream_credentials
    - assess_dpop_mtls_private_key_exposure
    - propagate_supported_invalidation_to_rs_caches

  recover:
    - redeploy_trusted_artifact
    - fix_initial_vulnerability
    - enforce_least_privilege
    - validate_as_rs_introspection_contract
    - test_audience_scope_tenant_and_revocation
    - monitor_for_recompromise

  verify:
    - no_bypass_path_to_backend
    - no_shared_high_privilege_runtime_secrets
    - as_rejects_old_rs_identity
    - downstream_denies_orders_token_for_payments
    - sensitive_headers_redacted
~~~

### 27.1. What the Playbook Does Not Solve Alone

- Does not restore tampered data without backups/integrity reconciliation.
- Does not prove attackers did not exfiltrate data.
- Does not automatically recover stolen Client credentials.
- Does not replace investigating compromise duration and scope.
- Cannot make a backdoored image safe by restarting it.

## 28. Pre-Incident Control Design: Comparison Table

| Threat | Prevent / Constrain | Detect | Respond / Recover |
|---|---|---|---|
| Tokens in access logs | Redaction at Gateway/RS/traces | Secret scanning, logging QA | Rotate/revoke, narrow log access |
| RS holds org-wide introspection credential | AS caller authorization and dedicated credentials | AS introspection anomalies | Disable credential, issue new one |
| Overly broad RS DB role | Least privilege / tenant separation | Anomalous DB audits | Isolate role, investigate data |
| Cross-resource token reuse | Per-resource audience | Downstream audience mismatches | Revoke token, fix validator |
| Scope/ownership bypass | Independent policy boundaries when needed | Access anomalies, audits | Patch, test domain authz |
| DPoP token exposed alone | Sender proof + `cnf.jkt` | `jti` replay/invalid proofs | Revoke if needed; assess key |
| mTLS credential compromised | Protected keys, workload identity | Unusual mTLS caller traffic | Revoke cert/identity, redeploy |
| RS cache altered | Cache isolation, integrity/ACLs | Active metadata anomalies | Purge cache, restore image |
| Introspection outage | AS HA, bounded verified cache | Error metrics / alerts | Fail closed, recover AS |
| Multi-node RS compromise | Per-workload identities, network isolation | Runtime/audit anomalies | Isolate by blast radius |
| RS logs deleted | Independent audit store | Alerts on telemetry gaps | Preserve evidence, restore |
| CI/CD identity exposed | Separate deployment/runtime privileges | Artifact signature mismatches | Revoke CI credential, clean rebuild |

**Prevent** does not always stop initial compromise; some measures only **constrain blast radius**. State expectations explicitly in the threat register instead of labeling every control “total attack prevention”.

## 29. End-to-End Scenario: `orders-api` Compromised

### 29.1. Assumed Architecture

~~~text
OAuth Clients:
  order-web, order-mobile

AS:
  auth.example.vn

RS:
  orders-api
  payments-api

Access tokens:
  Opaque Bearer hoặc DPoP-bound tùy Client/grant.
  Audience cấp theo resource.
  TTL ví dụ 15 phút.

Data:
  Orders DB và Payments DB tách credential và quyền.
~~~

### 29.2. Attacker Gains RAM Read Access on `orders-api`

The attacker observes:

- Clients' Bearer access tokens calling `orders-api`.
- Introspection response metadata.
- Potentially RS introspection credentials if stored in-process.
- Order details currently processed by the service.

The attacker **does not automatically acquire** AS signing keys, payments DB secrets, or Client DPoP private keys if storage boundaries held.

### 29.3. Trying the Orders Token Against `payments-api`

`payments-api` introspects and checks audience and scope:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read"
}
~~~

**Expected outcome:** `payments-api` rejects for audience mismatch. If `payments-api` checks only `active=true`, that is a cross-resource design flaw to fix.

### 29.4. Attacker Uses RS Introspection Credential

The AS identifies **`orders-introspection-client`** and enforces permissions. It refuses metadata for tokens outside allowed resources/tenants.

**Expected outcome:** the caller queries only its granted scope; out-of-scope requests fail or reveal no state per policy. Rate limits/audits operate independently at the AS.

### 29.5. Attacker Reads Orders DB Directly

If `orders-api`'s DB role can read all orders across all tenants, the attacker can dump data without sending fresh OAuth requests.

**Outcome:** token audience restriction does not protect the DB when the process holds overly broad privileges. Enforce data permissions at trusted boundaries and restrict DB access.

### 29.6. Attacker Steals a DPoP-Bound Token

The attacker holds only the opaque DPoP access token without the Client private key. A healthy RS verifying `cnf.jkt` and proofs rejects requests self-signed by another key.

**However:** inside compromised `orders-api`, the attacker can skip checks and process data within process rights. DPoP curbs token reuse elsewhere rather than restoring integrity to a compromised RS.

### 29.7. Incident Response

The team isolates `orders-api` instances, disables the RS identity, audits exposed tokens, inspects DB/audits, redeploys from trusted artifacts, restricts DB privileges, and tests audience/authz at `payments-api`.

Post-incident goals:

~~~text
Compromise orders-api instance:
  Không làm lộ payments DB credential.
  Không cho dùng orders token ở payments-api.
  Không cho orders introspection credential xem mọi token.
  Không cho sửa/xóa audit tập trung.
  Có thể cô lập và thay instance mà không phá AS.
~~~

**These are measurable/testable criteria**, not out-of-the-box guarantees of OAuth.

## 30. Resource Server Compromise Test Matrix

| Scenario | Expected Result |
|---|---|
| `orders-api` receives valid opaque token | Healthy RS introspects and verifies permissions |
| Well-formed token with AS `active=false` | Rejected |
| Active token with wrong audience | Rejected |
| Right `aud`, missing scope | Operation rejected |
| Right scope, wrong tenant/ownership | Rejected while authorization remains trustworthy |
| `now = exp` | Expired token rejected |
| RS positive cache exists yet `now >= exp` | Rejected |
| AS revokes token before `exp` | Fresh introspection reflects inactive |
| RS cache keeps active after revocation | Bounded lag per policy, monitored |
| Introspection timeout, no valid cache | Fails closed, infrastructure error |
| RS introspection credential revoked | AS rejects caller, returns no metadata |
| `orders` RS credential introspects `payments` token | AS reveals no unauthorized metadata |
| RS introspects nonexistent token | `active=false` per policy |
| RS sends `token_type_hint=access_token` for refresh token | Hint does not convert RT into AT |
| `orders-api` token sent to `payments-api` | `payments-api` rejects for `aud` |
| Compromised `orders-api` calls downstream via service identity | Downstream enforces independent service authz |
| RS tries accessing payments DB credential | Runtime identity lacks access |
| `orders` DB role reads payments table | DB denies |
| RS DB role dumps whole database | Privileges/controls restricted per policy |
| Compromised RS alters local claims | AS never accepts RS-asserted metadata |
| Compromised RS spoofs scope in `X-Token-Scope` | Downstream ignores untrusted headers |
| Client-declared `X-Forwarded-User` at Gateway | Stripped/overwritten, never becomes trusted principal |
| Backend bypasses Gateway | Network/auth policies block |
| RS reads raw bearer token from logs | Tests detect redaction failure |
| Exposed token reused before `exp` at intended API | Risk documented; sender constraints mitigate |
| DPoP-bound token leaked alone, Client key safe | Independent RS rejects foreign-key proofs |
| Valid DPoP token with reused `jti` proof | RS rejects proof replay |
| mTLS-bound token missing matching Client cert | RS rejects |
| Compromised RS skips local DPoP check | Threat model logs residual risk; independent boundaries guard elsewhere |
| Attacker alters introspection cache | Access/monitoring restricted; cache is not an independent boundary if process is compromised |
| RS halts telemetry | Independent monitoring alerts |
| RS deletes local audits | Central audit retains previously received events |
| RS over-queries AS | AS quotas/rate limits throttle |
| RS egresses to unknown host | Network policy denies or alerts |
| RS tries reading cloud metadata/admin | Blocked by workload policy |
| AS signing key absent from RS | Cannot extract key from RS runtime since never deployed there |
| AS introspection credential shared across RSs | Test flags high blast-radius design |
| Compromised identity disabled | AS/DB/downstream reject old identity |
| Pod restarted without patching root cause | Security review flags remaining risk |
| Fresh image, old leaked secrets | Not considered recovered |
| Old backup restored post-revocation | Does not resurrect revoked tokens/credentials |
| Multi-region revocation propagation | Measured against risk budget |
| Multi-tenant DB role covers all tenants | Threat review flags broad exposure |
| Token leak via crash dump | Proper dump permissions/retention and incident handling |
| Incident ticket contains raw token | Blocked/redacted |
| Audits across AS, Gateway, DB diverge | Correlated and investigated |
| Data tampered | Integrity checks/reconciliation detect and handle |
| Workload restored from trusted artifact | All authz/secret/telemetry checks PASS |

### 30.1. Testing Under Actual Permission Models

Controlled security testing needs no unauthorized exploitation. You can **simulate** a compromised RS identity in staging to test:

~~~text
Given:
  identity = orders-api-runtime
  introspection rights = orders-api only
  DB rights = orders data only
  no deployment/admin rights

Try authorized negative checks:
  Access payments-api with orders-only token.
  Query payment metadata through AS introspection.
  Use orders identity to read payments DB.
  Alter central audit entries from workload identity.

Expected:
  All operations outside approved boundary are denied.
~~~

All tests must run in authorized environments and identities using **synthetic tokens/test data**, never copying production secrets.

### 30.2. Testing Revocation and Caching

~~~mermaid
sequenceDiagram
    autonumber
    participant IR as Incident responder
    participant A as Authorization Server
    participant R as Healthy Resource Server
    participant C as Cache

    R->>A: Introspection trước incident
    A-->>R: active=true, exp=T
    R->>C: Cache metadata có hạn
    IR->>A: Revoke token hoặc grant liên quan
    A-->>IR: Cập nhật trạng thái
    Note over R,C: Cache có thể chưa hết TTL
    R->>C: Kiểm tra entry và exp
    R->>A: Introspection mới sau cache expiry/invalidation
    A-->>R: active=false
    R-->>IR: Không chấp nhận token
~~~

This test only proves a **healthy RS** honors revocation/cache policies; it does not prove an **attacker-controlled RS** will obey code. Test **containment/traffic removal** separately.

## 31. Resource Server Compromise Threat Model Checklist

- [ ] Identified services/instances, owners, and data accessible by the RS.
- [ ] Listed **access tokens, RS credentials, downstream secrets, DB privileges, and logs**.
- [ ] Documented compromise tiers: log read, file read, process RCE, node, deployment.
- [ ] Mapped **Client–Gateway–RS–AS–DB–downstream** boundaries.
- [ ] Never assumed TLS hides tokens from a process terminating TLS.
- [ ] Never assumed high token entropy stops replay once raw tokens leak.
- [ ] Placed AS token issuance and introspection state outside RS privileges.
- [ ] Gave RS only **needed introspection rights**, avoiding full-privilege credentials.
- [ ] AS authenticates and **authorizes introspection callers**, with quotas/audits.
- [ ] AS withholds metadata beyond RS needs.
- [ ] Never treated `token_type_hint` as proof of credential type.
- [ ] Healthy Resource Servers check `active`, `exp`, audience, scope, and resource permissions.
- [ ] Downstream RSs self-check audience/scope instead of trusting internal-network callers blindly.
- [ ] Tokens carry narrow audiences where feasible; never forward tokens casually to other RSs.
- [ ] DB/service roles follow **least privilege**, never sharing superusers.
- [ ] Tenant isolation does not rely solely on variables asserted by a compromised process.
- [ ] Runtime identities cannot read unneeded CI/CD secrets, AS signing keys, or backups.
- [ ] RS networks enforce default-deny/egress allowlists per threat model.
- [ ] Gateways strip/overwrite untrusted headers; backends cannot be bypassed.
- [ ] Sender-constrained tokens are planned where Bearer theft risk demands.
- [ ] DPoP/mTLS bindings verified at still-trusted RSs.
- [ ] Standalone DPoP token leaks treated distinctly from token + private key leaks.
- [ ] Never assumed DPoP protects data inside the compromised RS itself.
- [ ] Positive introspection cache TTL never exceeds `exp` or revocation budget.
- [ ] Never used raw tokens as log keys, exposed cache keys, or metric labels.
- [ ] Central audits/monitoring are **independent** of RS delete/modify rights.
- [ ] Alerts exist for abnormal introspection, DB reads, egress, and credential usage.
- [ ] Playbook isolates RS before attackers keep harvesting new tokens.
- [ ] Can revoke/rotate an RS introspection credential individually without system-wide outages.
- [ ] Process exists to evaluate affected access tokens, grants, and Client credentials.
- [ ] Process exists to redeploy trusted artifacts and eradicate persistence.
- [ ] Tests run DB/downstream privileges from a simulated compromised RS identity.
- [ ] Tests confirm AS never returns out-of-scope token metadata.
- [ ] Tests verify right/wrong audience, right/wrong scope, and ownership.
- [ ] Tests verify AS outages, expired caches, revocation propagation, and fail-closed behavior.
- [ ] Tests verify backend Gateway bypass and forwarded header injection.
- [ ] Evidence preservation and exfiltration/data tampering investigation plans exist.
- [ ] Residual risk documented: fully compromised RS can still abuse its own data/privileges.

## 32. Self-Check Questions

1. How does **Resource Server compromise** differ from **Authorization Server compromise**?
2. Which RS assets beyond raw access tokens are concerning?
3. Why can a high-entropy opaque token still be replayed if the raw string leaks?
4. Inside an RS, across which memory/log/cache layers can an access token appear?
5. Why does TLS not stop an attacker controlling an RS from reading the `Authorization` header?
6. What is an RS introspection credential used for, and which rights should it never have?
7. How must the AS restrict introspection callers given that an RS could be compromised?
8. Why does an HTTP 401 introspection caller failure differ from an `active=false` token?
9. If an RS suffers RCE, is scope-checking middleware still an independent boundary?
10. Which controls can still limit a compromised RS's reach?
11. Why does DB least privilege matter even when the API enforces OAuth authorization properly?
12. When is RLS helpful, and when can tenant context be spoofed?
13. Can an `aud=orders-api` token work validly at `payments-api` if `payments-api` checks audience properly?
14. Why is checking only `active=true` from introspection insufficient?
15. Does having the right scope prove a user may read every record in a tenant?
16. How does a multi-audience token widen blast radius?
17. Does service-mesh mTLS replace checking user permissions downstream?
18. Which downstream problem is token exchange used to solve?
19. How does DPoP help when an attacker steals only the access token without the Client private key?
20. Does DPoP protect all data inside a compromised RS itself?
21. If an attacker holds both the token and private key, what can sender constraints still contribute?
22. How do mTLS Client authentication and certificate-bound access tokens differ?
23. Why can a compromised RS bypass in-process cache/authorization checks?
24. What risk do HMAC cache keys reduce, and what can they not prevent?
25. When the AS revokes a token, how can RS caching introduce lag?
26. Why must isolating the RS happen before or alongside revoking tokens?
27. Which log sources should remain independent from the RS for investigations?
28. Does reading an order directly from the DB require an attacker to use an access token?
29. Why does sharing one introspection credential across multiple RSs worsen incidents?
30. When a backend is accessed bypassing the Gateway, what happens to trusted identity headers?
31. Which signals suggest an attacker is using an RS to access downstream services?
32. Why is restarting a pod with old images/secrets insufficient to close an incident?
33. When must grants be revoked or Client credentials rotated in addition to access tokens?
34. What must an incident playbook verify before returning an RS to production?
35. How does “fail closed” on introspection errors differ from “401 `invalid_token`”?
36. Which negative authorization test proves the audience boundary works between `orders-api` and `payments-api`?
37. Why does testing token validation on a healthy RS not prove containment when the RS is compromised?
38. How do you define a measurable and acceptable blast radius?
39. Why must CI/CD and backup permissions be separated from runtime identities?
40. Which residual risks must still be recorded even after deploying DPoP/mTLS/audience scoping?

**Remember:** When a **Resource Server is compromised**, attackers can read passing Bearer tokens, extract introspection credentials, bypass in-process authorization, or leverage database/downstream privileges held by the workload. **Opaque tokens and introspection do not make a compromised RS trustworthy.** The defensive strategy is **bounding privileges and data across independent trust boundaries**: AS authenticates/authorizes introspection callers; downstreams verify audience/scope themselves; databases and cloud IAM enforce least privilege; tokens use appropriate TTLs/revocation and sender constraints; logs are independently protected. Upon detection, **isolate the workload, contain exposed credentials and tokens, investigate data access, recover from trusted sources, and verify every boundary**. Constraining real **blast radius** matters more than only ensuring validators work while an RS is uncompromised.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Client, AS, RS roles, and token endpoints.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token exposure and replay risks.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection caller authentication/authorization and active metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens, related grants, and propagation lag.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): separating access tokens by audience/resource.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): issuing context-scoped tokens for downstream APIs.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS and sender-constrained access tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): public-key binding and proof-of-possession.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth and refresh token protection recommendations.
- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations and Considerations for Cybersecurity Risk Management](https://csrc.nist.gov/pubs/sp/800/61/r3/final): structuring incident response.
- [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): API authorization, data, and service access risks.
- [OWASP Threat Modeling](https://owasp.org/www-community/Threat_Modeling): asset, trust boundary, and STRIDE thinking.
