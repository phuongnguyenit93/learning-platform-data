# Privacy Impact Assessment

## 1. Why conduct a privacy assessment if tokens are already opaque?

Suppose an e-commerce application uses **opaque access tokens** to access `orders-api`. The access token is a random string containing no email or username. The development team might conclude: "The token has no personal information, so there is no privacy issue."

That conclusion misses major pieces. The Authorization Server (AS) can still **map the token to a user, Client, grant, scope, and audience**. Resource Servers (RSs) can receive `sub`, `client_id`, or other metadata via **RFC 7662 token introspection**. Gateways, logs, APM, SIEM, and caches can also store **token fingerprints, IPs, timestamps, called APIs, and accessed resources**. Combined, those traces can identify or track an individual.

A **privacy assessment** is a structured activity answering: *Who processes which data, for what purpose, where does data flow, how is it linked, how long does it persist, what risks exist to individuals, and are controls genuinely effective?*

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, **Privacy** chapter, the lesson **"Privacy Impact Assessment"** focuses on applying this methodology to the **OAuth 2.0 opaque access token** lifecycle: from issuance, state storage, introspection, RS authorization, caching, logging, expiration, and revocation through incident handling. It also contrasts with JWTs and examines fault tolerance so token security is never traded off for flawed data reduction.

> **Starting principle:** Opaque tokens reduce direct metadata readability from the **token value** when properly designed. They do not guarantee the system processes no identifying data, do not prevent correlation, and do not replace an end-to-end privacy assessment.

## 2. Required outputs after a privacy assessment

A discussion saying "we don't log tokens" is not enough. Assessments should produce **verifiable outputs**:

| Output | Questions to answer |
| --- | --- |
| **Scope and processing purpose** | Which OAuth flows and systems are being assessed? |
| **Data inventory** | Which data types, identifiers, and credentials exist, and where? |
| **Data-flow map** | How does data flow across AS, Client, RS, gateways, stores, and third parties? |
| **Role/access matrix** | Who sees raw tokens, `sub`, scopes, logs, keys, and mappings? |
| **Privacy threat model** | Who can identify, link, infer, or misuse data off-purpose? |
| **Risk register** | What are the threats, likelihoods, and impacts, and who is accountable? |
| **Control plan** | Data minimization, pseudonyms, access controls, TTLs, retention, log redaction... |
| **Test evidence** | Which tests/observations prove controls actually work? |
| **Residual-risk decision** | What risks remain post-control, and who approves or mandates fixes? |
| **Review triggers** | When must re-assessment occur after changing token format, issuer, Client, or applicable law? |

An assessment is valuable when it has **an owner, evidence, and influence on technical decisions**, not merely filling out boxes on a form.

## 3. Privacy assessment, PIA, and DPIA: do not conflate them

In practice you may encounter these terms:

- **Privacy assessment:** General evaluation of privacy impacts, potentially an internal design review.
- **PIA — Privacy Impact Assessment:** A structured privacy-impact evaluation process with clear methodology and deliverables.
- **DPIA — Data Protection Impact Assessment:** A type of data-protection impact assessment mandated under applicable laws in specific circumstances.
- **Threat modeling:** Threat and mitigation analysis; may specialize in security or privacy.

These terms **overlap yet are not complete substitutes**. There is no universal technical rule that *every OAuth application must complete a DPIA under the exact same template*. Legal obligations depend on **jurisdiction, organizational role, data types, scale, and actual processing**; verify with privacy/legal teams when applicable.

This lesson uses **privacy assessment in its practical engineering sense**: inspecting the system, cataloging risks, and verifying controls. The methodology can feed into formal PIAs/DPIAs if required by the organization.

## 4. Setting scope: assess one API or the entire OAuth ecosystem?

Example system:

```text
Mobile Client -> Authorization Server -> token/grant store
Mobile Client -> API Gateway -> orders-api
orders-api -> Authorization Server /introspect
orders-api -> order database
AS / Gateway / RS -> logs, APM, SIEM, security analytics
```

An assessment examining only the **token endpoint JSON response** can miss the biggest risks: **AS returning user identifiers via introspection to every RS**, or **APM recording full Bearer headers**.

Therefore define **both direct flows and secondary copies**:

1. OAuth Clients and devices/browsers, including BFFs if present.
2. AS, IdP if separate, and token/grant/session stores.
3. RSs, gateways, service meshes, reverse proxies, and introspection caches.
4. Business application stores linking `sub` to orders or customers.
5. Logging, tracing, APM, SIEM, data warehouses, backups, and support tooling.
6. External partners/processors permitted to receive metadata or events.
7. **Issuers, tenants, environments, and regions** that can alter data scope.

**Do not expand scope arbitrarily to every system in the company**, yet never stop short of a place actually **receiving or storing token-derived data**.

## 5. Identifying roles and data subjects in the system

Assessments must distinguish **protocol roles** from **data-protection accountability roles**:

| Protocol role | Responsibility | Privacy question |
| --- | --- | --- |
| **Resource Owner / user** | Authorizes resource access when flow applies | Is the user clearly informed of processed data scope? |
| **OAuth Client** | Requests and presents tokens, may hold sessions | Does the Client see or hold unneeded PII? |
| **Authorization Server (AS)** | Issues and manages tokens/grants, introspection | Who can read token mappings, metadata, logs, and audits? |
| **Resource Server (RS)** | Verifies tokens, decides API access | Does the RS need `sub` or email, and for how long? |
| **Identity Provider (IdP)** if separate | Authenticates users | Which identity data passes to the AS and why? |
| **Operations/security analytics** | Observability, investigation, response | Is a system-wide stable ID needed, or a time-bounded fingerprint? |
| **Processors/third parties** | Hosting, monitoring, SIEM, support | Do they receive credentials or excessive PII? |

**Controller/processor** or equivalent classifications are **determined by law and data-processing relationships**, not automatically 1-to-1 with "AS" or "RS." For example, AS and RS may sit in the same organization or two different ones; evaluate concrete deployment facts and contracts.

A `client_credentials` access token may represent a **service principal**, not necessarily an end user. Even so, logs tying tokens to operators, devices, or requests can still contain personal data.

## 6. Drawing data flows and marking trust boundaries

```mermaid
flowchart LR
    U[Người dùng] --> C[OAuth Client]
    C -->|Authorization / token request| A[Authorization Server]
    A -->|Opaque token| C
    A -->|Digest và metadata| D[(Token / grant store)]
    C -->|Authorization header| G[Gateway]
    G -->|Request| R[Resource Server]
    R -->|Introspection đã xác thực| A
    A -->|Metadata tối thiểu| R
    R -->|Object authorization| B[(Business data)]
    G -. Event đã redact .-> L[(Logs / APM)]
    R -. Event đã redact .-> L
    A -. Event đã redact .-> L
    L --> S[Security analytics]
```

In the diagram, mark **where data changes controllers or trust levels**:

- **Client → AS/RS:** Credentials may reside on untrusted devices and pass through proxies.
- **RS → AS:** Introspection caller is authenticated; responses must stay scoped to the recipient.
- **AS → token store:** Internal subject mappings are often more sensitive than opaque token values.
- **AS/RS → logs/SIEM:** Data leaves the main transaction path, may persist long-term, and have broad readership.
- **RS → business DB:** Subject references can be joined with directly identifying data.
- **Internal systems → external vendors:** Review contracts, storage locations, and durations; never assume data stays inside the org.

A **trust boundary** does not enforce itself; verify via TLS, IAM, policies, logging, and actual deployment architecture.

## 7. Classifying data: direct identifiers, pseudonyms, metadata, and credentials

| Data | Source | Can identify or link? | Handling |
| --- | --- | --- | --- |
| Email, full name, phone | User profile | **Directly**, usually easily identifying | Do not embed in tokens if unneeded; protect separately |
| `sub`/user ID | AS/IdP | **Indirectly**, usually mappable to a specific person | Namespace by issuer, curb sharing, enforce retention |
| Pairwise/resource-specific pseudonym | AS identity mapping | Linkable within scope, remains pseudonymous | Restrict mappings and join permissions |
| `client_id` | AS Client registry | Can reveal app/business or correlate activity | Return only to parties needing to know |
| `aud` and `scope` | AS policy/token state | Reveals sensitive APIs/privileges | Minimal issuance, disclose per RS |
| `exp`/`iat` | AS token lifecycle | Can reveal activity timing | Retain only when needed for validation/investigation |
| Raw access/refresh tokens | Client and AS | **Usable credentials**, linkable via lookup | Never log, restrict read rights, rotate/revoke |
| Token HMAC fingerprint | AS/RS telemetry | Can link requests per token | Dedicated key/retention, limited scope |
| IP/ASN/route/timestamp | Gateway/RS/logs | Can combine to identify or track | Data minimization, aggregation, retention |
| `cnf.jkt` / certificate thumbprint | Sender-constrained profile | Can link to keys/workloads/devices | Keep only as needed for verification |

**Pseudonymous does not mean anonymous.** If the AS holds a mapping table or another system can join records, the identifier still relates to an identifiable subject.

Conversely, not every `client_id` or issuer URL is always personal data. Evaluate **context**: is it tied to a specific individual or does it enable linking to one?

## 8. Distinguishing privacy risk from bearer token security risk

Two related yet distinct questions:

- **Security:** If a token leaks, can an attacker use it to access APIs?
- **Privacy:** To what extent can an individual's data and behavior be **disclosed, linked, inferred, surveilled, or processed off-purpose**?

For instance, an **HMAC lookup digest** prevents a database copy from easily yielding raw bearer tokens if tokens have strong entropy and the HMAC key is protected. Yet that database can still hold `sub`, Client, scope, audience, and timestamps to **reconstruct user relationships**. Thus:

```text
Digest at rest: giảm rủi ro raw token bị lấy từ DB.
Metadata minimization: giảm dữ liệu danh tính bị lộ từ DB.
IAM / encryption / retention: giảm truy cập và thời gian phơi bày.
Authorization: chặn dùng token để đọc record không có quyền.
```

A privacy assessment must examine **both credential abuse** and **data exploitation even when credentials have not leaked**.

## 9. Analyzing privacy risks with LINDDUN

**LINDDUN** is a suggested framework for privacy threat analysis. Use these categories to review OAuth systems:

| Category | Questions for opaque tokens |
| --- | --- |
| **Linkability** | Can the same person's actions across two RSs be linked via `sub`/token fingerprint/IP? |
| **Identifiability** | Can a party use metadata to determine the token owner's name/email? |
| **Non-repudiation** | Do detailed logs create personal activity-evidence dossiers exceeding reasonable need and retention? |
| **Detectability** | Can an unauthorized party tell someone uses a service or has an active token? |
| **Disclosure of information** | Do introspection/logs/caches expose PII or grant metadata to unauthorized callers? |
| **Unawareness** | Do users/stakeholders know what data is collected, tracked, or shared? |
| **Non-compliance** | Does processing violate applicable policies, contracts, or regulations? |

This is an **analytical lens**, not proof of legal compliance or LINDDUN certification. Every threat must connect to **data flows, actors, preconditions, impacts, and concrete controls**.

## 10. Privacy threat scenarios along the token path

```mermaid
flowchart TD
    A[Opaque access token và metadata]
    A --> B[AS token/subject mapping]
    A --> C[Introspection response]
    A --> D[Gateway / APM / logs]
    A --> E[RS cache]
    B --> F[Re-identification từ user store]
    C --> G[Metadata disclosure tới sai RS]
    D --> H[Credential leak hoặc behavior tracking]
    E --> I[Long-lived subject cache và cross-tenant link]
    F --> J[Privacy harm]
    G --> J
    H --> J
    I --> J
```

Concrete examples:

1. **Introspection enumeration:** A Client unauthorized to know whether tokens exist calls `/introspect` and receives the token owner's email.
2. **Cross-resource correlation:** `orders-api` and `billing-api` receive the same `sub=user-123`; anyone with logs from both can build behavioral profiles.
3. **Logging credentials:** Gateway logs raw `Authorization` headers; an attacker reading logs can replay bearer tokens.
4. **Excessive metadata:** AS returns email/phone/address in introspection to all RSs even when routes need only scopes.
5. **Cross-tenant cache reuse:** Metadata caches fail to isolate issuers/tenants, exposing identifiers or mis-authorizing access.
6. **Unauthorized joining:** Analytics uses `token_ref`/`sub` to join security data with marketing outside approved purposes.
7. **Over-retention:** Tokens expire yet both introspection JSON and user IPs remain in backups/logs for years without clear justification.
8. **Re-identification:** Pseudonyms are joined with emails via a mapping table readable by too many staff members.

Several cases are also **security bugs**; privacy assessments capture **consequences to individuals** rather than only server severity.

## 11. Determining which data flows genuinely need identity

For a route like `GET /orders/42`, the RS may need a **subject reference** to check record-level permissions. Yet it **does not by default need name, email, phone number, or date of birth**.

| Use case | Fields that may be needed | Fields not to include by default |
| --- | --- | --- |
| Check token validity | `active`, issuer/audience/time metadata per contract | Email, full name, personal profile |
| Check order-read route | `scope=orders.read` and principal reference if needed | Phone number, date of birth |
| Check tenant/ownership | Authoritative tenant/principal reference | Raw email used as join key |
| Service-to-service `client_credentials` | Client/service identity, scope, audience | Unrelated end-user subject |
| Provide UI displaying user name | Profile claims via an appropriately authorized channel | Stuffing profiles into every access token |
| Investigate token misuse | Request ID, issuer, token HMAC fingerprint, reason code | Raw bearer token, full subject profile |

**Data minimization must never break authorization.** If an RS needs `aud`, `scope`, and a trustworthy subject reference to guard a route, you cannot "preserve privacy" by dropping all of them and admitting requests on `active:true`.

When an API has a business workflow requiring direct info, define **separate purpose and data-retrieval channels** rather than turning introspection into a user-profile API.

## 12. Opaque tokens, JWT JWS, and JWE in privacy assessments

| Criterion | Random opaque access token | JWT JWS access token | Properly encrypted JWT/JWE |
| --- | --- | --- | --- |
| Does token value contain readable claims? | Usually not, if reference-only | **Yes**: payload is Base64URL-encoded, unencrypted despite signature | Contents protected with appropriate encryption keys |
| When token sits in logs | Metadata not readable directly from string, yet **still leaks credential** | Can leak **credential + claims** such as `sub`/email/scope | Still leaks credential; metadata depends on structure/profile |
| Where does RS get metadata? | AS introspection or other trusted channel | Claims from **verified** JWT | Decrypt + verify per profile |
| Early revocation | AS can return `active:false`, subject to cache/lag | Needs extra revocation state to block before `exp` | Depends on validation/revocation architecture |
| Disclosure control | AS can restrict introspection per RS caller | Claims in JWS usually visible to token holder | Encryption can limit who reads claims |
| Privacy solved automatically? | **No** | **No** | **No** |

**Base64URL is not encryption.** A JWT JWS signature provides integrity and issuer authenticity **if verified properly by the RS**, rather than hiding `email` in the payload.

**Opaque is also not anonymous**: AS and RS can still tie tokens to individuals. If an opaque token is constructed as `userId:timestamp:random`, it can leak IDs right inside the string.

Assessments must examine **format + metadata disclosure + storage/retention + access controls + data recipients**, rather than merely declaring "opaque is better than JWT."

## 13. RFC 7662: introspection metadata is a central focus

Under **RFC 7662**, a successful introspection response must contain **`active`**. Fields like `scope`, `client_id`, `sub`, `username`, `aud`, `iss`, `exp`, `iat`, and `nbf` are **optional metadata per the standard**, though specific AS–RS contracts may require certain fields.

Example response **likely too broad** for an API needing only to read orders:

```json
{
  "active": true,
  "sub": "user-global-123",
  "username": "user@example.test",
  "email": "user@example.test",
  "phone_number": "+00-0000-0000",
  "scope": "orders.read billing.read",
  "client_id": "shop-mobile",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

**`email` and `phone_number` are application-specific extension examples**, not mandatory introspection claims. If the RS does not need them, the AS should not return them solely for debugging convenience or to save a profile call.

A narrowed response:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders-api.example.test"],
  "scope": "orders.read",
  "sub": "orders-sub-b93",
  "exp": 1893456000
}
```

`orders-sub-b93` is an **illustrative** resource-specific subject reference, not an OAuth-mandated format. If the RS requires `cnf` to verify DPoP/mTLS binding, **the AS must still supply the required binding metadata**; never compromise token-presentation safety in the name of privacy.

## 14. Caller authentication and limiting disclosure during introspection

Introspection is not a public endpoint where anyone knowing a token string can fetch identity metadata. A contract should require:

1. RS or introspection caller is **authenticated and authorized** by client/workload identity.
2. AS determines issuer/trust domain and token type from **authoritative** data.
3. AS checks token state, expiry, grant, revocation, and **audience matching the caller**.
4. AS returns only **fields the caller is permitted to know**.
5. For tokens whose state must not be disclosed to the caller, the AS can return `{"active":false}` per policy to avoid leaking metadata.
6. Endpoint enforces **rate limits, redacted logs, and monitoring** against enumeration.
7. RS must check issuer/audience/scope, never assuming `active:true` means the request is authorized.

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <authorized-resource-server-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example&token_type_hint=access_token
```

**HTTP 200 with `{"active":false}` means the token is not considered active**, not an authorized request. If introspection returns a timeout/`5xx`, **never simulate `active:true`**; fail closed or return a service error per contract.

### Avoiding "scope laundering" when reducing metadata

Disclosing only contract-relevant `scope` does not mean **inventing a scope not actually granted**. The AS must preserve truth about granted permissions, and the RS must verify the **exact scope required by the route**, even when the AS limits redundant metadata.

Similarly, never rewrite `aud` per caller into a value making a token not originally intended for that RS **appear issued** for it. Data minimization must not break authorization integrity.

## 15. Subject identifiers and cross-resource correlation risks

Consider two Resource Servers:

```text
orders-api:
  sub = user-global-123

billing-api:
  sub = user-global-123

security logs:
  sub, route, method, timestamp, IP, client_id
```

Anyone reading logs from both RSs can connect **shopping** and **billing** via a stable `sub`. Combined with a `user-global-123 → email` table, direct identification becomes trivial.

One solution to consider is **resource-specific pseudonyms**:

```text
AS internal subject = internal-user-8ef
orders-api sub       = orders-sub-b93
billing-api sub      = billing-sub-f27

Protected mapping at AS:
  internal-user-8ef -> orders-sub-b93
  internal-user-8ef -> billing-sub-f27
```

This reduces **trivial correlation via a shared ID**, yet does not guarantee **absolute unlinkability**: IP, timestamps, Client, behavior, and business data can still be joined.

**OAuth 2.0 does not provide pairwise subjects for every RS by default.** OpenID Connect defines **pairwise subject identifiers** for relying party/sector contexts; when adopting that principle in OAuth, design mappings, stability, authorization, and sharing boundaries explicitly.

## 16. Identifier namespaces: issuer, tenant, and Client

`sub=user-123` from issuer A and `sub=user-123` from issuer B **do not prove the same person**. Nor can `client_id` be assumed to be a user ID.

Risk examples:

| Design | Possible consequence |
| --- | --- |
| Storing all identities by bare `sub` | Cross-issuer/cross-tenant identity mix-up |
| Using email as join key across all RSs | Easy re-identification; email changes cause bugs |
| Putting global tenant ID directly in token prefixes | Reveals organization or service relationships |
| Caching introspection solely by `sub` | One token's result gets reused for another token/issuer |
| Using `client_id` as user identity | Falsely links multiple users sharing one app |
| Using shared device IDs across many purposes | Unnecessary cross-context tracking |

A privacy review must determine the **valid namespace** of every identifier: issuer, resource/sector, tenant, user vs. service principal, and validity duration. When re-mapping exists, verify **data permissions and revocation** are not lost.

## 17. Token generation and storage: protecting both credentials and metadata

An opaque reference token can be generated via CSPRNG:

```javascript
import { randomBytes, createHmac } from "node:crypto";

function createOpaqueAccessToken(lookupKey) {
  const rawToken = randomBytes(32).toString("base64url");
  const digest = createHmac("sha256", lookupKey)
    .update("oauth:opaque-access:v1:", "utf8")
    .update(rawToken, "ascii")
    .digest("hex");

  return { rawToken, digest };
}

// rawToken: chỉ trả cho Client qua endpoint bảo vệ bằng TLS.
// digest: lưu trong AS token store để tra lookup.
// Không ghi rawToken vào database logs, APM, SIEM hoặc URL.
```

**32 random bytes** is an example of strong entropy when the CSPRNG works properly; byte length, encoding, and lifecycle must satisfy system policy. Tokens should never encode email, subject, tenant, or scope in an easily decodable prefix.

| Operation | Privacy risk | Control |
| --- | --- | --- |
| Storing raw tokens in DB | DB exposure turns into token theft | Store digest/HMAC when architecture allows |
| Storing `sub`/scope/audience at AS | Metadata can identify or link | IAM, retention, schema minimization |
| Copying token state to backups | PII/credentials persist in copies | Encryption, access controls, backup lifecycle |
| Sharing HMAC lookup key with SIEM | Enables linking or weakens domain separation | Separate keys by purpose and environment |
| Rotating HMAC keys | Old digests cannot self-recompute from old digests | Key-version strategy, reissue/revoke per policy |

**One-way HMAC protects against extracting raw credentials from DB copies** under certain threat models; it does not encrypt `sub`, `client_id`, `scope`, or timestamps in other columns.

## 18. Token fingerprints in audits: cutting token leaks, yet retaining linkability

A SIEM wanting to correlate requests using the **same token** can use a dedicated telemetry **HMAC fingerprint**:

```text
token_ref = HMAC(
  telemetry_key,
  "token-audit:v1" || issuer_id || rs_id || token_type || raw_token
)
```

Benefit: correlating events without storing raw bearer tokens. Risk: a stable fingerprint can become a **tracking identifier**. If multiple RSs share the same fingerprint across all services, the SIEM can construct detailed behavioral maps.

Assessment decisions must document:

1. Is correlation needed **within one RS** or **across multiple RSs**?
2. Who is authorized to compute, read, or join token fingerprints?
3. Does scoping domains by **issuer/tenant/RS** curb tracking?
4. Is fingerprint retention longer than investigative needs?
5. Is anyone putting fingerprints into **high-cardinality metric labels** or returning them to Clients?
6. Is the HMAC key kept separate from token-state lookup keys and version-managed?

**Never promise "anonymized" merely because HMAC was used.** If events remain joinable or extra mappings exist, it is typically **pseudonymization**, not full removal of identifiability.

## 19. Logs, APM, gateways, and URLs: tests that must run for real

A common mistake is application code not logging tokens while a reverse proxy logs **all request headers**. Assessments must **verify real configurations at every hop**.

| Source | Risk | Test |
| --- | --- | --- |
| Gateway access logs | Raw `Authorization` headers in logs | Send fake token in test env; inspect logs |
| APM tracing | Auto-capturing tokens/cookies/DPoP proofs | Inspect sample traces post-instrumentation |
| Mobile crash reports | Recording request/session objects with tokens | Trigger controlled crash and check redacted payload |
| Browser analytics | Pushing `sub` or token fingerprints to vendors | Inspect network event schemas and field allowlists |
| Support tickets | Copying `curl` with real bearer tokens | Audit runbooks; use request IDs/fake tokens |
| URLs/queries | Tokens appearing in history/proxies/Referer | Lint routes; check logs and redirects |
| SIEM exports | Full introspection responses with email/scope | Test pipeline redaction and export permissions |
| Database debugging | Logging token/subject mapping rows | Audit SQL logging per environment |

**Never send bearer tokens in URLs** just because opaque tokens look "meaningless." Passing tokens in `Authorization` headers over TLS closes some leak paths, yet **headers must also be redacted** at proxies/APM.

### Minimal event instead of logging entire requests

```json
{
  "event_id": "evt-req-18a",
  "occurred_at": "2030-04-03T09:00:00Z",
  "issuer_ref": "primary-auth",
  "rs_ref": "orders-api",
  "client_ref": "shop-mobile",
  "route_template": "/orders/{id}",
  "decision": "allowed",
  "reason_code": "ACTIVE_AND_OBJECT_ALLOWED",
  "token_ref": "scoped-hmac-fingerprint",
  "correlation_id": "req-98d"
}
```

This is an **illustrative application schema**, not mandatory RFC 7662 fields. Never log raw URLs carrying emails/sensitive IDs when **route templates** exist.

## 20. Token introspection caches: balancing latency, revocation, and privacy

RSs may cache positive introspection results to reduce AS calls. A privacy assessment must check:

- Which metadata is cached? Does it hold `sub`, email, tenant, scope, `cnf`?
- Who can read the cache? Is the key a **raw token** exposed in dumps/logs?
- Does the cache key isolate **issuer, RS/caller, tenant, and trust context** when they affect outcomes?
- Is TTL bounded by **`exp`, revocation staleness, clock safety margins, and retention**?
- Can TTL-expired caches continue being used on AS timeouts?
- Does invalidation upon revocation or issuer suspension remove sensitive metadata?

Example conservative TTL policy:

```text
positive_cache_ttl = min(
    configured_max_ttl,
    remaining_token_lifetime_if_known,
    allowed_revocation_staleness,
    privacy_cache_retention_limit,
    other_security_limits
)

if positive_cache_ttl <= 0:
    do_not_cache_positive_response()
```

Under RFC 7662, `exp` is optional; if the RS contract mandates it, reject when missing; otherwise use an approved conservative TTL or do not cache. **Never pick long TTLs just because the AS is slow**.

**Fail closed:** when unable to verify a token due to cache expiry and AS failure, the RS must not admit requests on stale `active:true`. Return a service error (`503` where appropriate) rather than labeling every outage an invalid token.

**Privacy does not justify stripping mandatory `cnf`** from cached metadata and letting RSs skip DPoP/mTLS checks. Caches can store trusted binding metadata; **the current request's sender proof must still be verified on every request**.

## 21. Retention: where does data sit after tokens expire?

`exp` only marks **the end of token usability**; it does not auto-delete:

- Token/grant records at the AS.
- Logs containing token fingerprints and request histories.
- Introspection caches.
- Replicas, database snapshots, and backups.
- SIEM, APM, support tickets, or data warehouses.

Example **retention table to populate with real policies**:

| Data type | Purpose | Owner | Duration principle |
| --- | --- | --- | --- |
| Raw access token at Client | Calling RS while valid | Client team | Do not keep after need/expiry ends per policy |
| Token HMAC digest/metadata at AS | Validation, revocation, audit | Identity team | Per token lifecycle and approved retention |
| Rotated refresh tombstone | Reuse/replay detection | Identity/security | Long enough for replay threat model; never forever |
| Positive introspection cache | RS performance | API team | Short TTL bounded by exp/revocation and privacy |
| Token fingerprint audit | Abuse investigation | Security team | Only as long as needed for defined purpose |
| Gateway/APM events | Operations, diagnostics | Platform team | Minimal fields, risk-based retention |
| Backups | System recovery | Infrastructure team | Retention, access, encryption, and deletion workflows |
| Per-RS subject mapping | Authorization and account management | Identity/business team | Per permission lifecycle, account lifecycle, and applicable duties |

**There is no 7-, 30-, or 90-day number fitting every organization** based on OAuth alone. Document justification, owner, deletion schedule, exception copies, and execution verification.

## 22. Privacy and revocation: invalidation is not data deletion

**Revocation** stops a token or grant from continuing to be used. **Privacy deletion** handles data lifecycles per applicable purposes/regulations. They are related yet **not identical**:

```text
Token T1 bị revoke:
  AS trả active=false khi trạng thái mới đã được thấy.
  RS phải chặn T1 theo cache/invalidation policy.

Nhưng:
  AS audit có thể còn token_ref và grant reference.
  Backup có thể còn metadata trong thời hạn phục hồi.
  SIEM có thể còn event theo retention hợp lệ.
```

If a user wants their profile erased, the system must examine **business data, mappings, logs, SIEM, and backups**. However, erasing certain **security tombstones** too early can weaken anti-replay or incident investigations. The goal is **keeping minimal security state for a grounded period**, never using "security" to retain all data indefinitely.

A good plan separates:

- **Stopping access:** revoke tokens/grants/sessions.
- **Stopping off-purpose processing:** disconnect data pipelines, block arbitrary joins.
- **Reducing or deleting identifiers:** pseudonymize/anonymize/delete when suitable and feasible.
- **Governing backups:** lifecycle rules, restore controls, and re-deleting due data upon recovery.
- **Audit evidence:** minimal logs with controlled access and evaluated retention.

## 23. Do sender-constrained tokens make privacy concerns disappear?

**DPoP (RFC 9449)** binds tokens to public keys, typically via `cnf.jkt`; Clients must send properly signed proofs. **mTLS certificate-bound tokens (RFC 8705)** bind tokens to Client certificate thumbprints, typically via `cnf["x5t#S256"]`.

They reduce the risk that **a stolen token copy** can be used when the attacker lacks the key/certificate. Yet privacy assessments must still ask:

- Can `cnf.jkt` or cert thumbprints **link activities across multiple tokens/RSs**?
- Are public keys reused across multiple Clients/units?
- Do logs record **full DPoP proof JWTs** holding `jti`, `htm`, `htu`, `iat`?
- How long does the `jti` replay cache keep data, and who can access it?
- Are identifiers from mTLS cert subjects or PKI metadata exposed?
- Does the RS still receive `sub`/scope/audience and log behavior just like Bearer tokens?

**Sender-constraining is an unauthorized-credential-use control**, not a subject-anonymization technique. If AS and RS still share global `sub` or SIEM keeps full HTTP histories, privacy does not automatically improve just by enabling DPoP.

Never weaken token validation to hide metadata: RSs must enforce full **`active`, issuer, audience, scope, expiry, sender binding, and object authorization**.

## 24. Building a risk register: scoring risks verifiably

A simple risk register can use two **1–5** scales:

- **Likelihood (L):** Probability of the scenario in the current architecture/threat model.
- **Impact (I):** Severity of impact to individuals if it occurs (identifiability, sensitivity, headcount, duration, recoverability...).
- **Risk score = L × I**, from 1 to 25, **strictly an illustrative internal method**.

```text
Ví dụ ngưỡng nội bộ:
  1–4    Low
  5–9    Medium
  10–15  High
  16–25  Critical

Không phải thang/tiêu chuẩn bắt buộc của OAuth hoặc luật.
```

| Risk ID | Privacy risk | L | I | Score | Key control |
| --- | --- | ---: | ---: | ---: | --- |
| P-01 | Gateway logs raw Bearer tokens | 4 | 5 | 20 | Header redaction, APM/log audits, access controls |
| P-02 | Introspection returns email to all RSs | 4 | 4 | 16 | RS-specific disclosure policies |
| P-03 | Global `sub` enables cross-service tracking | 4 | 3 | 12 | Per-resource/sector pseudonyms where suitable |
| P-04 | Cache mixes issuers/tenants | 2 | 5 | 10 | Cache key/validation tests and IAM |
| P-05 | SIEM fingerprints kept forever | 4 | 3 | 12 | Scoped HMAC, retention, RBAC, purpose limits |
| P-06 | AS DB exposure leaks subject mappings | 3 | 4 | 12 | Metadata minimization, IAM, backup security |
| P-07 | Dropping `aud`/`scope` to reduce data | 2 | 5 | 10 | Contract validation keeping mandatory fields |
| P-08 | APM vendor receives full introspection response | 3 | 4 | 12 | Field allowlists and data-sharing reviews |

The scores above are **hypothetical for this lesson**, not reflecting a real system. Assessors must explain **why** those L/I ratings apply, grounded in architecture and evidence.

### Residual risk

After implementing controls, re-evaluate **likelihood and impact**. For instance, P-01 drops in likelihood from 4 to 1 once redaction configs are verified at every hop, yet the impact of a raw token leak **does not drop to 0**. Record **date, owner, test evidence, residual risk, and sign-off decision**.

Never let L×I multiplication replace full analysis. A low-likelihood risk with catastrophic impact may still demand priority treatment depending on risk appetite and policy.

## 25. Prioritizing by goal: reducing exposure, linkability, and misuse

Tie controls to concrete risks:

| Goal | Control | What must never be done |
| --- | --- | --- |
| Reduce **exposure from token strings** | CSPRNG opaque references, no embedded PII | Constructing tokens from user ID + timestamp |
| Reduce **credential theft** | TLS, redaction, Client storage, DPoP/mTLS where suitable | Logging raw tokens for "easy debugging" |
| Reduce **metadata disclosure** | Introspection caller authz, field allowlists, resource policies | Returning full user profiles to every RS |
| Reduce **cross-resource linkability** | Per-RS/sector subject pseudonyms, separate telemetry | Using global email as a key across all services |
| Reduce **over-retention** | TTL/cache retention, cleanup, backup policies | Treating token `exp` as deletion schedule for all copies |
| Reduce **authorization bugs** | Issuer/audience/scope/object checks | Skipping `aud` check because "don't want to expose it" |
| Reduce **operational risk** | Fail closed, monitoring, minimal audits | Passing fake `active:true` when AS fails |
| Reduce **third-party leakage** | Vendor reviews, contracts, data-field limits | Sending raw headers/introspection JSON to APM |

Never pick a control just because it is easy to deploy. For example, **per-RS pseudonyms** reduce correlation, yet if mappings are unstable or mix tenants, they can break **object-level authorization**. Sound controls must be evaluated for both **privacy and security regression**.

## 26. Designing minimal, versioned introspection contracts

An **illustrative** internal contract between AS and `orders-api`:

```yaml
# Cấu hình ứng dụng minh họa, không phải schema OAuth tiêu chuẩn.
introspection_contract:
  version: 3
  caller: orders-api
  issuer: https://auth.example.test
  resource: https://orders-api.example.test
  required_response_fields:
    - active
    - iss
    - aud
    - scope
    - exp
    - sub
  subject_namespace: orders-specific-pseudonym
  allowed_optional_fields:
    - client_id
    - cnf
  forbidden_profile_fields:
    - email
    - phone_number
    - birthdate
    - postal_address
  positive_cache_max_seconds: 5
  allow_stale_on_introspection_failure: false
```

**Five seconds is merely an example**, not an RFC requirement. Actual TTL must rest on revocation needs and acceptable lag.

Contracts should specify:

1. How **issuer and RS identity** are authenticated.
2. Accepted **token types** and format/client bindings.
3. Which fields are **mandatory for RS authorization decisions**.
4. Subject namespaces and mapping mechanisms for object authorization.
5. Which fields are **forbidden**, why, and approved exceptions.
6. Handling `active:false`, missing fields, AS errors, and timeouts.
7. Cache TTL, revocation/invalidation, clock skew, and trust policies.
8. Version rollouts, contract tests, and change approvers.

A field like `cnf` **cannot be unconditionally dropped** if the RS must verify DPoP/mTLS sender bindings. The goal is **minimal yet sufficient**, not the shortest possible JSON.

## 27. AS code example: disclosing metadata only to the right Resource Server

Node.js pseudocode describing **AS introspection policy**, not a complete production RFC 7662 endpoint:

```javascript
async function introspectWithPrivacyPolicy(rawToken, caller, deps) {
  // Caller authentication/authorization là điều kiện đầu tiên.
  const rs = await deps.authorizeIntrospectionCaller(caller);
  if (!rs) {
    throw new Error("unauthorized_introspection_caller");
  }

  // Opaque token được lookup bằng digest/HMAC, không parse PII từ chuỗi.
  const token = await deps.lookupTokenByDigest(rawToken);
  if (!token || !(await deps.isEffectivelyActive(token))) {
    return { active: false };
  }

  // Không cho RS biết metadata token không dành cho mình.
  if (!deps.tokenPermittedForResource(token, rs)) {
    return { active: false };
  }

  const response = {
    active: true,
    iss: token.issuer,
    aud: deps.audienceForAuthorizedCaller(token, rs),
    scope: deps.grantedScopeForCaller(token, rs),
    exp: token.expUnixSeconds
  };

  if (rs.needsSubjectForObjectAuthorization) {
    response.sub = await deps.pseudonymForResource({
      issuer: token.issuer,
      tenant: token.tenant,
      subjectInternalId: token.subjectInternalId,
      resourceId: rs.resourceId
    });
  }

  // Sender-constrained token cần metadata cnf đúng contract.
  if (deps.requiresBindingMetadata(token, rs)) {
    response.cnf = deps.allowedSenderBindingMetadata(token, rs);
  }

  // Không tự thêm email, username, address, phone, full user profile.
  return response;
}
```

Points to verify in implementation:

- `isEffectivelyActive` verifies expiration, revocation, grant/Client policies, and authoritative state.
- `tokenPermittedForResource` guards audience and caller permissions, never taking RS ID from Client-declared headers.
- `audienceForAuthorizedCaller`/`grantedScopeForCaller` never **fabricate** permissions or audiences.
- Pseudonyms stay appropriately stable within scope, never mixing issuers/tenants or reassigning to another user.
- If a token is not user-bound, never generate a fake user `sub` for `client_credentials`.
- Never omit `cnf` and cause RSs to fall back from DPoP/mTLS to bearer.
- State-store errors or timeouts never silently become `{"active":true}`.

**The code above is a design thinking template, unusable as-is for a public endpoint**: production also requires client authentication, request validation, rate limiting, metadata contracts, audits, schema validation, and standard error handling.

## 28. RS code example: checking permissions without copying full profiles

An RS does not need email in memory sessions or databases just to verify an order-read request:

```javascript
async function authorizeOrderRead(request, deps) {
  const token = deps.extractBearerToken(request);
  if (!token) return { allowed: false, reason: "missing_token" };

  // Trả metadata từ AS đáng tin hoặc cache còn hạn theo contract.
  const meta = await deps.getTrustedIntrospection(token);

  if (!meta || meta.active !== true ||
      meta.iss !== deps.expectedIssuer ||
      !deps.audienceContains(meta.aud, deps.expectedAudience) ||
      !deps.hasExactScope(meta.scope, "orders.read") ||
      !deps.isWithinLifetime(meta)) {
    return { allowed: false, reason: "token_not_authorized" };
  }

  if (typeof meta.sub !== "string" || meta.sub.length === 0) {
    return { allowed: false, reason: "subject_required" };
  }

  // Object-level authorization giữ vai trò chủ đạo.
  const allowed = await deps.canReadOrder({
    issuer: meta.iss,
    subjectRef: meta.sub,
    orderId: request.params.orderId
  });

  // Không log raw token, full metadata hoặc email.
  deps.auditDecisionMinimal({
    requestId: request.id,
    operation: "orders.read",
    allowed
  });

  return { allowed, reason: allowed ? "allowed" : "object_forbidden" };
}
```

This snippet **does not replace DPoP/mTLS verification, HTTP error mapping, token type validation, or tenant checks**; those must run in vetted middleware layers. On AS timeouts, production must separate service errors from inactive tokens, even though both **must deny access** when valid evidence is absent.

A privacy review must check **whether helpers log raw inputs or cache full JSON**, not just inspect the calling function.

## 29. Testing disclosure per caller and token audience

Contract tests matter more than just asserting "JSON lacks email":

| Introspection request | Result to prove |
| --- | --- |
| `orders-api` queries valid `aud=orders-api` token | Returns sufficient metadata for orders, no extra profile |
| `billing-api` queries token with only `aud=orders-api` | Discloses no subject/email or mis-authorizes |
| Unauthorized caller | Denied before disclosing token metadata |
| Non-existent random token | Does not turn into an oracle distinguishing existing users |
| Revoked/expired token | `active:false` per policy, no unneeded PII returned |
| Token with mandatory sender binding | RS receives required `cnf`, no fallback |
| `client_credentials` token | No unrelated user profile attached |
| User-bound token in another tenant | Never mixes pseudonyms/mappings/permissions |
| Token lacking ungranted scope | AS never elevates scopes in responses |
| Response missing `exp` when RS contract mandates it | RS rejects, no uncontrolled positive caching |
| AS outage, cache TTL expired | RS fails closed, never uses Client-declared `sub` |

**Privacy assessments must not skip API authorization testing**: a "low-data" response that lets an RS read someone else's orders is a critical failure.

## 30. Testing logs, caches, and data copies end-to-end

Unit tests alone may miss APM or gateways recording credentials. Maintain a **test suite exercising real data paths** in authorized environments:

1. Issue **synthetic/test** access tokens; call RS through production-like gateways.
2. Verify **gateway logs, RS logs, AS logs, APM spans, SIEM events, error traces** hold no raw tokens, refresh tokens, cookies, or unneeded profile info.
3. Verify **cache entries** hold only approved fields, cache keys leak no raw credentials, and TTLs match.
4. Send tokens from **other issuers/tenants**; introspection outcomes and caches do not mix.
5. Revoke test tokens; measure RS rejection within the **revocation budget**, purging/invalidating caches properly.
6. Simulate AS timeouts and expired caches; zero requests pass on stale `active:true`.
7. Inspect **backups/snapshots** for policy-compliant retention and encryption.
8. Verify a user's pseudonyms at two RSs cannot self-join via global IDs when curbing cross-service correlation.
9. Test **data deletion/modification** workflows across required systems and backup-restore procedures.
10. Record **evidence**: test ID, date, environment, owner, result, issue link, policy version.

**Never test using real user tokens in logs or paste production credentials into tickets**. Generate test credentials and test inside authorized environments.

## 31. Case study: privacy assessment for an orders and billing platform

A platform has:

- **AS** `auth.example.test` issuing opaque access tokens to `shop-mobile`.
- **orders-api** and **billing-api** sharing an issuer.
- RSs calling introspection and caching metadata up to 30 seconds.
- Externally managed APM; centralized SIEM holding events.
- AS currently returning `sub=user-global-123`, `email=user@example.test`, and `scope` to **both RSs**.

### Step 1 — Data flow and findings

```mermaid
sequenceDiagram
    autonumber
    participant C as shop-mobile
    participant O as orders-api
    participant B as billing-api
    participant A as AS introspection
    participant L as SIEM / APM
    C->>O: Bearer opaque T_orders
    O->>A: Introspect T_orders
    A-->>O: active + global sub + email + scope
    O->>L: Log global sub + route
    C->>B: Bearer opaque T_billing
    B->>A: Introspect T_billing
    A-->>B: active + global sub + email + scope
    B->>L: Log global sub + route
    Note over L: Có thể liên kết mua hàng và thanh toán qua sub/email
```

Recorded risks:

1. **Excessive data:** Email appears in introspection even though RSs need only authorization.
2. **Correlation:** Global `sub` allows joining behavior across orders/billing.
3. **Vendor exposure:** APM may see full metadata if auto-capturing responses.
4. **Over-retention:** SIEM retains request–user histories far longer than needed for purpose.
5. **Revocation lag:** 30-second cache allows revoked tokens to remain accepted within bounds.

### Step 2 — Risk-reducing design

- AS issues **random opaque tokens**, embedding no email/global ID.
- Use **audience restrictions** and per-resource tokens when contracts require; never send orders tokens to billing.
- AS uses `orders-sub-...` and `billing-sub-...` to reduce **global correlation** where suitable; mappings are controlled.
- Introspection caller authorization returns only **`active`, `iss`, `aud`, `scope`, `exp`, pseudonymous `sub`** when needed by RS.
- Drop `email` from introspection; if business logic genuinely needs email, RS fetches it via a separately authorized, dedicated-purpose endpoint.
- Gateway/APM **redact Bearer headers, token form fields, full introspection JSON**; SIEM uses token HMAC fingerprints within approved scope.
- Redefine **cache TTL** by revocation risk and retention; enable invalidation or disable positive caching on highly sensitive routes where needed.
- Continue enforcing **issuer, audience, scope, expiration, sender-binding when applicable, tenant, and object-level rights**.

### Step 3 — Re-assessment

| Risk | Before | After verified controls | Acceptance condition |
| --- | --- | --- | --- |
| Unnecessary email distribution | High | Lower | Real responses/traces contain no email |
| Global cross-service correlation | High | Medium/lower | Separate mappings and logs free of global IDs |
| Raw Bearer leak via gateway | Critical | Lower | APM/log tests verify redaction |
| Uncontrolled SIEM retention | High | Lower | Policy, lifecycle, and audits enforced |
| RS accepts stale token post-revocation | Medium/high | Within SLO | Multi-instance tests measure enforcement |

Ratings are **illustrative**, not real measured scores. Creating subject pseudonyms does not block correlation via IP, timestamps, or business data; **residual risks** must still be documented and approved.

## 32. Privacy assessments when adding new partners or Resource Servers

A small change like "let partner-api share the same AS" can **expand data recipients**:

| Change | Must re-assess |
| --- | --- |
| Adding a new RS | Introspection caller authorization, audience, metadata fields, trust contract |
| Adding a new Client | Scope, grant, token recipients, Client storage |
| Adding a sensitive scope | Data inferable from privileges, consent/notices per policy |
| Switching opaque to JWT | Claim exposure, log copies, revocation, and validation |
| Adding DPoP/mTLS | Key/cert metadata, linkability, and request proof logs |
| Changing SIEM/APM vendor | Data vendor receives, storage location, retention, subprocessor |
| Adding tenant/issuer | Namespaces, mappings, isolation, cache keys, contracts |
| Launching new analytics | Processing purpose, token fingerprint joins, access permissions |
| Extending retention | Grounds/need for retaining data, notices, backup controls |
| Security incident | Token/metadata exposure, individual rights, incident handling |

**Never treat a privacy assessment as a one-time document archived forever.** Changing data flows or recipients can introduce new risks even when OAuth endpoint code does not change.

## 33. Data rights, deletion/correction, and incident response cases

When a request concerning personal data arrives, the organization must identify **where copies reside** and **who is authorized to act**. For example, OAuth-derived data can reach:

- AS user/grant/token mappings;
- RS caches and business databases;
- APM/SIEM/observability;
- Vendor support and backups;
- Per-RS pseudonym mapping services.

Suggested technical steps:

1. Identify the subject inside a trusted **issuer/tenant namespace**, never deleting the wrong user via unverified emails.
2. List data and purposes in the inventory; separate security records from unneeded profiles.
3. Determine the **access, correction, deletion, restriction, or retention exception** action under applicable regulations/policies.
4. Execute in authoritative systems and emit events or reconcile across relevant copies.
5. Verify **backups/restore lifecycles** so data never resurrects inadvertently out of policy.
6. Record minimal completion evidence without re-copying full PII into tickets.

If a raw bearer token leaked, first **block unauthorized use** via revocation/rotation and fix the leak source. Never wait for log-deletion workflows to finish before revoking the token. Yet **revocation also does not erase previously logged data**.

**Never conclude every deletion request mandates erasing security audits immediately**; that can depend on other obligations. Decide based on actual policies/regulations with privacy/legal teams.

## 34. Privacy in incident environments: permissioned forensics and audits

During a token theft or AS compromise, investigators may want to capture all request bodies and token values. That easily creates a **new leak path**.

Appropriate approach:

- Use protected **request IDs, correlation IDs, token HMAC fingerprints, issuer/Client/RS references**.
- Record **timestamps, policy versions, scope/audience anomalies, revocation decisions** per investigative need.
- Restrict who can **join `token_ref` ↔ subject mappings** and audit queries.
- Never attach raw tokens, refresh tokens, client secrets, DPoP private keys, or full user profiles to general tickets.
- Maintain separate **evidence retention and deletion** workflows for incident records.
- When analyzing identifying signals, share only the needed info slice with authorized personnel.

**Security monitoring is valuable and may be necessary**, yet does not implicitly authorize surveilling arbitrary behavior indefinitely. Privacy assessments must weigh **proportionality, purpose, and access scope**.

## 35. Pre-release privacy review checklist template

| Inspection question | Required evidence |
| --- | --- |
| Does the token value contain PII/predictable IDs? | Token format tests, issuance code, entropy review |
| Do raw bearer/refresh tokens appear in logs? | Gateway/AS/RS/APM/SIEM capture tests |
| Does the AS token store keep raw tokens unnecessarily? | Schema, IAM, digest/HMAC implementation review |
| Are introspection callers authenticated/authorized? | Negative tests with unauthorized callers |
| Can `active:false` expose subject/email? | Invalid/revoked/unpermitted token tests |
| Do responses carry unneeded fields like email/phone? | Per-RS contract tests |
| Is `sub` namespaced by issuer/tenant? | Cross-issuer/tenant tests |
| Is there a genuine need for global `sub` across RSs? | Threat model and resource mapping design |
| Are scopes/audiences minimal? | Grant/client-resource policy review |
| Do caches hold full profiles or raw tokens? | Cache inspection, TTL/invalidation tests |
| Do AS timeouts cause RSs to use stale `active:true`? | Fault injection |
| Do DPoP/mTLS lose `cnf` due to metadata cuts? | Binding tests and downgrade tests |
| How broadly can log fingerprints join? | Access reviews, key/RS scoping, retention |
| Which fields do SIEM/APM/vendors receive? | Data-sharing inventory, event schemas/trace sampling |
| Do retention and backup lifecycles have owners? | Configs, cleanup jobs, evidence |
| Are scoped data access/edit/deletion processes active? | Operational runbooks, test/reconciliation |
| Once a token is revoked, do RSs stop accepting within budget? | End-to-end revocation tests |
| Is personal data leaked via flawed object-level authorization? | Tenant/ownership negative tests |
| Are risk register and residual-risk owners assigned? | Risk register, approvals, issue tracker |
| Does switching to JWT or adding an RS trigger review? | Architecture change policy |

**Never tick "PASS" just because code review sees a `redact()` helper.** Observe **real data reaching log vendors and caches** in authorized test runs.

## 36. Metrics for tracking privacy control quality

Suggested metrics:

| Metric / audit | Why useful | Note |
| --- | --- | --- |
| `introspection_unnecessary_fields_total` | Detects returning out-of-contract metadata | Do not log full PII inside metrics |
| `introspection_unauthorized_requests_total` | Observes unauthorized callers | Avoid turning into an enumeration oracle |
| `sensitive_header_redaction_failures_total` | Tracks Bearer/cookie leaks in logs | Never store header values to count |
| `token_fingerprint_retention_violations_total` | Catches retention overruns | Avoid `token_ref` as a metric label |
| `cache_entries_with_disallowed_fields_total` | Verifies cache schema matches field allowlist | Avoid dumping full caches to dashboards |
| `privacy_contract_test_failures_total` | Tracks AS/RS schema drift | Tag contract version, not user ID |
| `revocation_commit_to_enforced_ms` | Protects credentials post-revocation | Measure real RS enforcement, not just DB commit |
| `data_deletion_reconciliation_failures_total` | Detects un-updated/undeleted copies | Never put email/profile in labels |
| `cross_tenant_identity_mismatch_total` | Detects namespace/correlation bugs | Distinguish security vs. privacy bugs |
| `privacy_risk_items_overdue_total` | Governs remediation | Owner and timeline per system |

**Metric names are examples**, not OAuth standards. Privacy dashboards must not create **another user-tracking system** by placing `sub`/email/token fingerprints into high-cardinality metric labels.

Quantitative metrics must accompany **test evidence and manual reviews**: having fewer fields does not prove remaining fields are harmless; one stable `sub` can be far more sensitive than several non-identifying metadata fields.

## 37. Common misconceptions in privacy assessments

1. **"Opaque tokens contain no email, so no privacy assessment is needed."** False: AS/RS/logs can still map and link.
2. **"If a JWT is signed, nobody can read its payload."** False for JWS; signatures are not encryption.
3. **"HMAC fingerprints are strictly anonymous."** No: correlation and mapping remain possible.
4. **"`sub` is a harmless identifier because it isn't a name."** No: it can link and re-identify.
5. **"Every OAuth RS needs email for authorization."** No: a subject reference suffices in many cases.
6. **"RFC 7662 mandates returning the entire user profile."** No: `active` is the required field in a successful response; other metadata is optional/profile-defined.
7. **"Privacy improves even more by deleting `aud` and `scope` too."** No if the RS loses mandatory authorization conditions.
8. **"Any Client can introspect any token to see its owner."** No: the AS must authenticate and authorize callers.
9. **"`active:false` proves the token never existed."** No: the AS may simply withhold status from the caller.
10. **"Pairwise pseudonyms exist automatically in every OAuth AS."** No: requires separate profiles/mappings.
11. **"Reusing the same `sub` across issuers is safe since they are just strings."** No: identity namespaces require issuer context.
12. **"`client_credentials` tokens always carry a user `sub`."** No: they can represent a service principal.
13. **"Raw bearer tokens aren't PII, so logging them is fine."** False: they are usable secret credentials.
14. **"Not logging tokens at the RS means gateways/APMs don't log them either."** No: every hop must be checked.
15. **"Once a token expires, all metadata/caches/logs auto-delete."** No: expiration and retention are two distinct policies.
16. **"Revoking a token satisfies every data-deletion request."** No: audits, backups, and user mappings have separate lifecycles.
17. **"DPoP/mTLS makes users anonymous automatically."** No: sender binding only curbs use of a single copied token.
18. **"Having scope/consent means any analytics are allowed by default."** No: purpose, regulations, and policies require review.
19. **"An RS seeing `active:true` can read every record."** No: tenant/object-level authorization is needed.
20. **"Completing a privacy assessment once suffices forever."** No: adding RSs/vendors/claims/regions requires change review.
21. **"All DPIAs in every country share the exact same obligations and templates."** No: legal requirements depend on context.
22. **"Having a risk score removes the need for test evidence."** No: control effectiveness must be verified.

## 38. Self-check questions

1. Why can a random opaque token still become personal-related data?
2. How does a privacy assessment differ from pure token-security testing in its objectives?
3. In what contexts are PIA and DPIA used, and why should a single universal legal mandate not be assumed?
4. Name seven required outputs of a verifiable privacy assessment.
5. Which components in the Client–AS–RS flow can receive and store token-related metadata?
6. How do direct identifiers, pseudonyms, token fingerprints, and raw credentials differ?
7. Which threat categories does the LINDDUN framework help uncover when reviewing an OAuth system?
8. Give at least three threat scenarios that cause correlation even when raw tokens hold no PII.
9. Which fields does an order-reading RS need, and why does it usually not need email?
10. How do JWS JWTs differ from opaque tokens in direct claim exposure?
11. What standing do `active`, `sub`, `username`, `aud`, and `exp` hold in RFC 7662?
12. Why must the AS authorize introspection callers, not merely require HTTPS?
13. To limit metadata for RS B, may the AS change audience from A to B when the token was issued only for A?
14. Which risk type do resource-specific pseudonyms reduce, and what are their limits?
15. Why is `sub` alone not a global identification key in multi-issuer systems?
16. How do HMAC token digests and HMAC telemetry fingerprints serve different purposes?
17. What privacy risk can a stable `token_ref` across multiple RSs create?
18. Why check real APM/Gateway logs rather than only reading redaction code in the application?
19. Which field/TTL/issuer/tenant bounds should introspection caches enforce?
20. When the AS times out and caches expire, why must stale metadata not continue granting access?
21. How does revocation differ from deletion/retention?
22. Which token-theft risks do DPoP and mTLS mitigate, and which linkability risks do they not solve automatically?
23. What constitutes a risk register with likelihood, impact, owner, residual risk, and evidence?
24. In an introspection contract, why must `cnf` not be dropped if the RS needs to verify sender binding?
25. Which tests prove the AS does not disclose `sub` to an out-of-audience caller?
26. Design a test searching for raw bearer tokens across gateways, APM, SIEM, and support workflows.
27. When a user requests data deletion, which replica/copy systems must be examined?
28. Describe the re-assessment process when adding a new RS or switching from opaque to JWT.
29. In the orders/billing case study, which improvements lowered correlation while keeping object authorization?
30. Which privacy metrics can create privacy risks if tagging `sub` or token fingerprints as labels?
31. Why does narrowing scope/audience sometimes help both security and privacy?
32. Based on a risk register, when do residual risks require owner sign-off or redesign?

**Key takeaway:** **Privacy impact assessment for OAuth 2.0 opaque access tokens evaluates the entire data lifecycle**, not merely whether an email can be read from the token string. Build a **data inventory, data-flow map, and trust boundaries**, identifying **direct identifiers, pseudonyms, token fingerprints, metadata, logs, and backups**; analyze **linkability, identifiability, disclosure, retention, and processing purpose**. With **RFC 7662 introspection**, the AS must **authenticate/authorize callers and disclose only metadata sufficient for the RS**, without dropping fields mandatory for the RS to check **`active`, issuer, audience, scope, expiration, sender-binding, and record-level permissions**. Apply **unpredictable random tokens, HMAC/token redaction, resource-specific pseudonyms where appropriate, cache TTLs, revocation, retention, and end-to-end tests**, then record **risk registers, evidence, owners, and residual risks**, re-assessing whenever the system changes. **Opacity reduces direct exposure from the token string; real privacy depends on how the entire system processes and links data.**
