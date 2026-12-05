# Authorization Server Compromise

## 1. Core Problem: When the Token Issuer and Verifier Is No Longer Trusted

In OAuth 2.0, the **Authorization Server (AS)** is the component that issues access tokens to Clients after checking grants, Clients, scopes, resources/audiences, and related policies. With **opaque access tokens**, the **Resource Server (RS)** typically queries the AS via **token introspection (RFC 7662)** to learn whether a token is still `active` and where it may be used.

If the AS is compromised, what happens?

- Attackers can **mint unauthorized tokens** if they control issuance logic or the token store.
- Attackers can **return false introspection answers** if they control the endpoint or the state source it trusts.
- Attackers can **read or tamper with refresh tokens, grants, client credentials, scopes, audiences, expiration, and revocation state** depending on gained privileges.
- For systems using **JWT access tokens**, if signing keys or signing access are compromised, attackers can forge JWTs accepted by RSs lacking independent controls.
- Attackers can **cover up the incident** by altering logs, deleting audits, changing issuer configs, or establishing persistent administrative access.

The hardest challenge is not “a token might be stolen” but that **the very mechanism used to decide whether a token is trustworthy has been manipulated**. Having the RS call introspection one more time **is not enough** if the answering AS itself is controlled.

Chapter **Threat model**, lesson **“Authorization server compromise”**, belongs to module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. The lesson analyzes compromise tiers, trust boundaries, effects on opaque tokens vs. JWTs, caching/revocation impacts, defenses, and incident response. Scope is framed within OAuth systems with Clients, AS, RS, scopes, audiences, and token lifecycles.

> **Principle:** Once the **authoritative source issuing and attesting tokens** is compromised, re-evaluate trust in **tokens, metadata, keys, grants, and security events**. Protections at the RS still hold value, yet an `active:true` response from a suspected AS must never be treated as independent proof of safety.

## 2. Identifying Assets to Protect

Threat modeling begins with assets and security goals, not lists of attack tools.

| Asset | Security Value | Consequence If Compromised |
| --- | --- | --- |
| **Raw opaque access token** | Bearer credential for RS | API access within active lifetime if lacking sender binding |
| **Refresh token** | Can request new access tokens per grant | Persistent unauthorized access, replay/rotation abuse |
| **Token state / grant store** | Token–Client–subject–scope–audience–expiry–revocation mapping | Altered permissions, active state, or sensitive data leak |
| **JWT signing key / signing access** | Authentication source of AS-issued JWTs | Mint tokens trusted by RS as signed by legitimate issuer |
| **HMAC key for opaque token lookup** | Digest lookup for token state | Weakens store protection; altering it can break AS token lookups |
| **Introspection endpoint and RS credentials** | Supplies token state to authorized RSs | Returns fake `active`, leaks metadata, denial of service |
| **OAuth Client registrations/secrets/keys** | Client identity and permitted grants | Impersonate Clients, request out-of-scope permissions |
| **User sessions, account security state** | User authentication evidence and security state | Session takeover, bypassing reauthentication checks |
| **Issuer metadata/JWKS/discovery** | RS identifies trusted issuer, endpoints, and keys | Tricks RS into trusting wrong sources or keys |
| **Audits, logs, alerts, and recovery config** | Detection, investigation, post-incident recovery | Hides activity, prolongs persistence, obscures intrusion time |
| **Business APIs and data** | Orders, accounts, private information | Read/alter/delete data if RS relies solely on tokens |

Not all assets sit in one physical system. Deployments may separate **IdP**, **AS**, **KMS/HSM**, databases, and Client management services; actual impact depends on real boundaries and the compromised component's privileges.

## 3. Defining “AS Compromise” Clearly Instead of Using One Generic Label

**AS compromise is not a boolean variable**. Identify the concrete capabilities an attacker gained.

| Compromised Tier / Zone | What Can the Attacker Do? | What Must Not Be Assumed Yet |
| --- | --- | --- |
| **Read-only backup/database access** | Read metadata, raw tokens if stored plaintext, digests, and grant state | Cannot necessarily alter token state or control introspection |
| **Write access to token/grant tables** | Change states, scopes/audiences, revoke flags, or insert rows per schema/checks | Does not automatically hold JWT keys or execution code |
| **Client secret/RS credential leak** | Impersonate one Client or RS within what that credential allows | Does not automatically hold full AS admin rights |
| **JWT signing private key leak** | Forge valid signatures on JWTs under the leaked key | Does not automatically alter the opaque token store |
| **Unauthorized KMS/HSM Sign access** | Abuse a signing oracle to sign even though raw private key is unexportable | Cannot necessarily extract raw key bytes |
| **RCE in AS process** | Read passing tokens/credentials, alter issuance/introspection decisions | Does not by default control all regions/KMS if IAM boundaries hold |
| **AS admin/config privileges** | Alter Client registrations, scopes, issuer/trust, grant policies, keys, or endpoints | Independent RSs might not accept unapproved config changes |
| **AS deployment/CI/CD compromise** | Plant persistent malware, re-intrude after restarts | Depends on build controls, artifact signing, and rollout permissions |
| **Full trust-domain compromise** | Controls issuer, keys, state, and introspection simultaneously | All evidence from the same trust domain must be deemed non-independent |

When reporting incidents, describe **observed or unexcluded practical capabilities**. For example, “read-only token DB exposure” differs sharply from “AS runtime + signing privileges compromised”; revocation and recovery differ markedly.

### Defining Protection Goals

1. **Confidentiality:** prevent leaking bearer/refresh tokens, Client secrets, user metadata, and permissions.
2. **Integrity:** issue only valid tokens/grants; introspection metadata, scopes/audiences/revocations cannot be forged.
3. **Availability:** valid tokens are verified properly, yet outages never bypass verification.
4. **Accountability:** token issuance, permission changes, key usage, and revocations leave reliable audit evidence.
5. **Containment:** one affected issuer/tenant/Client does not pull down every other issuer and RS.

## 4. Trust Diagram and Key Trust Boundaries

```mermaid
flowchart LR
    C[OAuth Client] -->|OAuth grant / refresh| A[Authorization Server]
    A -->|Access token| C
    C -->|Access token + proof nếu yêu cầu| R[Resource Server]
    R -->|Authenticated introspection| A
    A -->|Token / grant state| D[(Token store)]
    A -->|Sign / verify secrets| K[KMS hoặc HSM]
    A -->|Security/audit event| E[Independent audit sink]
    R -->|Business authorization| B[(Resource / tenant policy)]
    R -->|Signals| E
    E -->|Alert| O[Security operations]
```

Paths to define clearly:

- **Client → AS:** Client proofs, authorization code + PKCE, refresh tokens, requested scopes/resources, login UI.
- **AS → Client:** Access/refresh tokens and lifetimes.
- **Client → RS:** Bearer or DPoP/mTLS-bound tokens; where credentials are presented.
- **RS → AS:** Introspection over TLS, caller authentication/authorization; returned metadata must bind to configured issuer.
- **AS → token store:** State reads/writes; integrity/consistency controls and access policies.
- **AS → KMS/HSM:** Key creation/read/rotation/Sign privileges must be separated and audited.
- **RS → business policy:** Per-record permissions can be checked independently of “token active”.
- **AS/RS → independent audit:** Evidence should flow to a system where the AS runtime account **lacks permission to delete or rewrite history**.

Once the AS is controlled, **the AS and a token store it holds full write rights over are no longer two independent sources**. Conversely, RSs with fixed local policies, KMS with separation-of-duty approvals, and independent audit sinks can preserve crucial safety boundaries.

## 5. STRIDE Analysis on the OAuth System

STRIDE structures coverage so no threat categories are overlooked:

| STRIDE | AS Compromise Example | Typical Controls |
| --- | --- | --- |
| **Spoofing** | Attacker impersonates Client, user session, issuer, or RS introspection caller | Client auth, issuer pinning, end-to-end authentication, MFA/PAM |
| **Tampering** | Altering grants, `active`, `scope`, `aud`, `revoked_at`, or JWKS | Write privilege separation, config controls, immutable audits, independent policies |
| **Repudiation** | Deleting token issuance or signing key usage logs | Independent audit sinks, request ID correlation, tamper resistance |
| **Information disclosure** | Leaking refresh tokens, raw bearers, user mappings, secrets | Token hashing at rest, TLS, log redaction, IAM/KMS |
| **Denial of service** | Mass-revoking grants, deleting keys, disabling introspection, forcing RS cache misses | Runbooks, redundancy, rate limiting, controlled fail-closed |
| **Elevation of privilege** | Issuing tokens with off-grant scopes/audiences, self-granting admin rights | Least privilege, policy approvals, RS object-level authorization |

**STRIDE does not rank severity itself**. Prioritization also requires exploitability, compromised privilege scope, actual assets, detectability, and recovery cost. An order-reading token does not carry the same impact as a money-transferring or IAM-admin token.

## 6. Impact Paths from AS Compromise to RS

```mermaid
flowchart TD
    X[Attacker có quyền trong AS trust domain]
    X --> A[Điều khiển phát token]
    X --> B[Điều khiển token / grant state]
    X --> C[Điều khiển introspection]
    X --> D[Điều khiển key / metadata issuer]
    A --> E[Token được cấp trái policy]
    B --> F[Grant, scope, audience hoặc revocation bị sửa]
    C --> G[Response active / metadata bị giả]
    D --> H[JWT / JWKS được RS tin sai]
    E --> I[RS kiểm tra token theo nguồn tin]
    F --> I
    G --> I
    H --> I
    I --> J{RS có policy độc lập và sender constraint?}
    J -- Có --> K[Giới hạn một số quyền/đường tấn công]
    J -- Không hoặc thiếu --> L[Nguy cơ truy cập API trái phép]
    K --> M[Không bảo đảm an toàn nếu AS có thể phát token cho attacker]
```

An **opaque token looking like a random string** does not prove it was issued by a legitimate AS. If the AS is compromised and can insert token records, attackers can create an opaque token valid at lookup. If attackers control introspection responses, they can make the RS see `active:true` for an unacceptable token.

With JWTs, an RS can validate signatures locally, yet if the signing key or signing service was abused, a valid signature **no longer proves the token was issued under a legitimate grant**.

## 7. Scenario A — Read-Only Token Database Leak Differs from AS Runtime Takeover

Suppose the AS uses CSPRNG opaque reference tokens and stores:

```text
token_lookup_digest = HMAC-SHA-256(lookup_key, raw_token)
grant_id            = G42
client_id           = orders-mobile
scope               = orders.read
audience            = orders-api
expires_at          = ...
revoked_at          = null
```

An attacker **reading only a database backup** without `lookup_key` or raw logs/tokens generally **cannot immediately extract usable bearer credentials** from digests when raw tokens have high entropy. That is the benefit of **hash/HMAC tokens at rest**.

Still, the database can expose:

- Subject/Client/grant relationships and authorization history.
- Personal data or cross-system linked metadata.
- Schema structure and operational details useful for follow-on attacks.

**Limitation:** Hashing at rest does not protect if the attacker **controls the AS runtime**, can read raw tokens during issuance/introspection, or can insert new token rows. Never conclude “it's hashed so no response is needed” before clarifying compromise scope.

### What If the Database Has Both Read and Write Exposure?

With write privileges, attackers can alter grant/token states or authorization data. **HMAC digests prevent reversing tokens from the DB**, yet do not protect the **integrity of other row fields** (scope, audience, revoked flag) lacking independent integrity/privilege controls.

Separate **read-only DB exposure** from **write access/DB admin compromise** in assessments and recovery plans.

## 8. Scenario B — AS Can Return Forged Introspection

Per **RFC 7662**, RSs call the AS introspection endpoint to check token state. Example structurally valid response:

```json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "orders-mobile",
  "sub": "user-123",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

**`active` is a required field in a successful introspection response**. Fields like `iss`, `aud`, `scope`, `exp` are **optional under RFC 7662**, though possibly mandatory per AS–RS contract.

Once the endpoint is controlled, attackers can:

1. Return `active:true` for revoked or improperly issued tokens.
2. Elevate `scope` or alter `aud`/`sub` in metadata.
3. Return `active:false` en masse to cause outages.
4. Serve differing data per RS to hinder detection.

**TLS and RS client authentication protect the transport and endpoint access**, yet **do not make a compromised real endpoint honest**. An HTTPS response from the official domain can still carry forged data if the AS backend has been manipulated.

```mermaid
sequenceDiagram
    autonumber
    participant C as Bên trình token
    participant R as Resource Server
    participant A as AS introspection bị kiểm soát
    participant P as Policy độc lập tại RS
    C->>R: Bearer T1
    R->>A: POST /introspect token=T1
    A-->>R: active=true, scope=orders.admin
    R->>P: Kiểm tra route, tenant, object entitlement
    P-->>R: T1 không tự có quyền trên mọi object
    R-->>C: Chỉ cho phép nếu mọi kiểm tra độc lập đạt
```

**Note:** If the RS relies entirely on `sub`/scope supplied by a compromised AS, even a policy like “users may view only their own orders” can be bypassed via **subject spoofing**. Record-level permissions are an extra defense layer, **not an absolute independent guarantee** when the policy's input identity can be manipulated. Clarify which data sources policies trust.

## 9. Scenario C — Opaque Token Issuance Compromised

An attacker holding privileges inside the AS can attempt issuing tokens for:

- Fake Clients or Clients with stolen credentials.
- Scopes beyond user/organization-approved grants.
- Audiences of other RSs or sensitive APIs.
- Subjects/tenants outside valid authentication sessions.
- Excessively long lifetimes or refresh tokens ignoring rotation.

For instance, a valid grant permits only:

```text
client_id     = orders-report
allowed_scope = orders.read
resource      = https://orders-api.example.test
subject       = user-123
```

A compromised AS can craft token metadata:

```text
client_id = orders-report
scope     = orders.read orders.write billing.admin
audience  = https://billing-api.example.test
sub       = user-987
exp       = far_future
```

If RSs rely solely on the AS without independently approved **issuer–client–audience–route** restriction policies, unauthorized permissions can reach deep into APIs.

**Not every AS compromise permits this**; only when the attacker holds privileges in the issuance path or corresponding state/key stores. Threat models must reflect actual privileges rather than conflating with log-read exposure.

## 10. Scenario D — JWT Token Signing Key Exposed

Unlike opaque access tokens whose state sits at the AS, **JWT access tokens** are often verified locally by RSs using **signatures and claims**. If the private signing key leaks or the attacker uses the signing service:

- Attackers can forge JWTs with accepted signatures while RSs still trust that key.
- Claims `iss`, `aud`, `sub`, `scope`, `exp` will look valid to verifiers checking only signatures/claims.
- Previously issued JWTs also require assessment regarding legitimate issuer verification.

```text
JWT validation thông thường:
  verify_signature(trusted_key)
  AND validate_iss_aud_exp_token_type
  AND enforce_scope_and_resource_rights

Khi trusted_key có thể bị attacker dùng:
  verify_signature(...) == true
  KHÔNG còn chứng minh việc cấp token tuân thủ policy AS.
```

**KMS/HSM does not eliminate the risk alone.** Even with non-exportable private keys, if a compromised AS process can call the `Sign` API, attackers can **abuse the signing oracle**. Control **key-usage rights**, not just raw key exportability.

Once signing key compromise is confirmed, RSs must **stop trusting the key or issuer per incident scope**, migrate to keys generated in a clean environment, and handle unexpired JWTs. **Merely rotating keys inside a still-controlled AS** does not evict the attacker.

## 11. Issuer, JWKS, and Discovery: Trust Chains Can Be Manipulated

An RS trusts not only signatures; it trusts:

- Configured **issuer identifiers** and trust domains.
- **JWKS** or public-key distribution mechanisms for trusted issuers.
- Known **token introspection endpoints**.
- Policies for **allowed algorithms, token types, audiences, Clients, and RSs**.

Swapping JWKS/public keys on a compromised issuer server can trick an RS into accepting an attacker's new key **if the RS blindly trusts unreviewed updates**.

With OAuth metadata/discovery like **RFC 8414**, automated endpoint discovery helps operations yet requires **issuer binding, TLS, trust configuration, and change controls**. Never extract an introspection/JWKS URL attached to a Client request and treat it as a trusted issuer.

### Issuer Confusion Risk

If an RS accepts multiple issuers, `sub=user-123` from Issuer A **does not equate** to the same identity at Issuer B. A token from another issuer must never inherit user A's privileges merely because `sub` or `client_id` strings match.

Policies and cache keys must separate **issuer/tenant/resource**, never keying on token or `sub` alone. When one issuer is compromised, **issuer isolation** limits impact on other issuers.

## 12. Compromised Refresh Tokens, Grants, and Login Sessions

The AS typically stores or processes:

- **Refresh tokens** and token-family relationships.
- **Grants** authorized by Clients and users.
- Client registrations, scopes, and resource policies.
- Session/user security state if the AS also acts as an IdP.

When attackers can read **raw refresh tokens** (or export tokens from runtime), they can try requesting new access tokens while valid. With write rights to token family state, they can subvert **rotation/reuse detection** or hide replayed refresh tokens.

When attackers can modify **grant state**, revoking an individual token can be **insufficient** if grants are reactivated or attackers issue fresh credentials.

For **public Clients**, OAuth 2.0 Security BCP (**RFC 9700**) requires anti-replay protection when issuing refresh tokens, such as **rotation or sender-constraining**. Yet those mechanisms rely on **the AS faithfully enforcing state and bindings**; when the AS itself is deeply compromised, enforcement cannot be assumed.

### Distinguishing Refresh Token Exposure from AS Admin Rights

An attacker holding only a stolen refresh token can be blocked by binding, rotation, or revocation. An attacker controlling **AS issuance/admin rights** holds far broader reach, such as creating **new grants/tokens** without needing old refresh tokens.

That is why AS compromise response must address **trust roots and admin privileges**, not merely a list of suspected leaked refresh tokens.

## 13. What Can Sender-Constrained Tokens Help With During AS Compromise?

**DPoP (RFC 9449)** and **mTLS certificate-bound access tokens (RFC 8705)** block parties holding **only the raw token** from using it without the matching proof or certificate.

If **an attacker only read a copy of a token** without the matching DPoP key/mTLS cert, an RS enforcing sender binding can reject requests.

However, if the attacker **controls AS issuance**, they can mint **new tokens bound to keys/certificates the attacker controls**. If RSs trust binding metadata from the compromised AS, sender-constraining **does not block those newly minted tokens**.

| Scenario | Can DPoP/mTLS Mitigate Risk? | Limitation |
| --- | --- | --- |
| Raw bearer token leaked in logs | No if token is truly bearer-only | Bearer requires no proof |
| Raw DPoP-bound token leaked, private key safe | **Yes** | Requires RS to verify `cnf.jkt`/DPoP proof properly |
| Raw mTLS-bound token leaked, cert private key safe | **Yes** | Requires RS to verify peer cert/binding properly |
| Attacker obtains both token and proof key | Limited | Advantage lost against key-holding attacker |
| AS can issue new DPoP tokens bound to attacker key | Does not stop new tokens | Needs independent grant/issuer/policy checks |
| AS revoked token while RS positive cache persists | Does not fix stale cache | Needs TTL, invalidation, and consistency |

**Do not confuse “sender-constrained” with “the AS cannot forge authorization”.** Proofs verify possession of the bound key; **they do not prove the AS-issued grant is legitimate** when the AS itself is controlled.

## 14. Why Are Scope, Audience, and Object Authorization Still Needed?

Scope and audience bound **what a token can do and where it can be used**. Yet if the AS is compromised, attackers can try altering metadata at the source. RSs should:

1. **Check configured issuers**, never inferring issuers from untrusted input.
2. **Check RS audience**, not just `active:true`.
3. **Check route-required scopes**, never trusting all scopes blindly.
4. **Enforce resource-specific business authorization**, including tenant isolation and record rights.
5. Where high assurance is needed, check an **independently approved Client–audience–route/permission policy** instead of trusting every scope from a compromised AS unconditionally.
6. Verify sender bindings when token profiles mandate them.

**Explicit limitation:** If an attacker makes the AS return a forged `sub` of an administrator, an RS trusting `sub` from the token as absolute identity proof can still be tricked. Object-level authorization **is independent only on permissions checked from an uncompromised source**, not on identity if it relies back on the compromised AS.

For highly sensitive operations, **approvals, transaction signing, reauthentication, or out-of-token evidence** may be warranted. These choices are **domain-specific business policies**, not RFC mandates for every API.

## 15. Blast Radius Analysis: Not All Clients and RSs Are Equally Affected

Impact depends on how trust domains are segmented:

| Isolation Type | Benefit When One AS Is Compromised | Practical Requirement |
| --- | --- | --- |
| **Issuer per environment** | Staging compromise does not hit production | Never share signing keys, Client secrets, or issuer trust across environments |
| **Issuer/realm per tenant or risk tier** | Can distrust one issuer without stopping all tenants | Clear trust management, prevent issuer mix-up |
| **Separate RS audiences** | `orders-api` tokens cannot hit `billing-api` if RS checks | Compromised AS could mint for both if sharing trust root |
| **Least-privilege scopes** | Limits pre-incident valid tokens | Does not replace integrity checks if AS issues broad scopes |
| **KMS key per issuer/realm** | Clear scope for rotating/disabling a key | Separate IAM, auditing, and recovery needed |
| **Minimal AS runtime IAM** | RCE on one workload does not gain all DBs/keys | Must separate roles and actual permissions |
| **Independent RS policies** | Blocks off-rule tokens by Client/route/object | AS-supplied identities could still be spoofed |
| **Independent audit/security operations** | Detects and recovers after AS compromise | Never let AS admins alter/delete evidence |

If ten microservices all trust one issuer allowed to mint `admin` tokens for every API, **that issuer is a massive risk concentration point**. Threat models must reflect this whether tokens are opaque or JWTs.

## 16. Security Invariants to Preserve

An **invariant** is a property that must always hold, even during faults or when an attacker controls a component:

1. **RS never allows `active:false` tokens** or unverified tokens.
2. **Issuers and audiences are configured as trusted on RS**, never taken arbitrarily from tokens/requests.
3. **Tokens failing sender-binding must be rejected**; never fall back to bearer.
4. **Grants and scopes must never expand** during refresh beyond approved policies.
5. **Consumed refresh tokens must never mint further successors**; transactions must be atomic.
6. **Replaced/revoked tokens must never resurrect** from stale caches, clocks, or replicas.
7. **AS workloads must never arbitrarily erase independent audit evidence**.
8. **Admin rights to mint tokens with sensitive scopes must be restricted** and monitored.
9. **An isolated issuer must not break token validation for other issuers**.
10. **AS outages must never trigger allow-all mode on RSs**.

Not every invariant can be held under all compromise tiers. For example, if an attacker controls the **entire trust root**, “tokens must be issued per AS policy” can no longer be proven using AS data. That signals the need to **isolate the trust source or require independent attestation**, rather than toggling a config flag to keep trusting AS results.

## 17. Preventive Architecture: Reducing AS Privileges and Surface

### Separating Roles and Workloads

- **Issuance service** executes only approved grant/token flows.
- **Introspection service** reads verification data and returns metadata per RS permissions.
- **Token store** enforces table/operation read/write RBAC; never grant DB admin to every workload.
- **KMS/HSM** grants minimal signing/key-usage rights; separate key management from Sign access where feasible.
- **Administrative changes** like registering high-scope Clients, changing issuers, or rotating JWKS require approval workflows.
- **Security telemetry** streams to an independent sink where AS runtime cannot delete history.

Service separation **creates no real safety** if everything shares one over-privileged credential. Threat models must inspect **IAM bindings, networking, secret distribution, and OS permissions**.

### Restricting Inputs and Access Paths

- Protect `/authorize`, `/token`, `/introspect`, `/revoke`, and discovery/JWKS endpoints by role.
- Enforce redirect URIs, PKCE, and Client authentication per grant/profile.
- Rate limit, bound input sizes, and never log request bodies containing secrets.
- Never allow users to pass arbitrary introspection URLs causing SSRF/trust bypass.
- Never place admin consoles on the same public Internet path as token endpoints without separate protections.

**You cannot “patch” a compromised AS simply by adding rate limits at the RS**. Rate limits curb one abuse vector; restoring a trusted control plane is essential.

## 18. Protecting Signing Keys, HMAC Keys, and Secret Managers

Different keys serve distinct roles:

| Secret / Key | Purpose | Upon Compromise |
| --- | --- | --- |
| **JWT signing private key** | Signs JWT access/ID tokens per profile | Identify RS-trusted JWTs, key rotation/distrust, and forged token scope |
| **HMAC lookup key for opaque tokens** | Computes digests for token state lookup | Assess DB exposure, key versions, and legacy token lookup capability |
| **Client secret** | Authenticates confidential OAuth Clients | Revoke/rotate secret, inspect grants/tokens issued via that Client |
| **RS introspection credential** | Grants RS access to token metadata | Rotate/disable, monitor metadata queries, scope callers |
| **DPoP private key** | Proves token presenter holds key | If token also leaked, weakens sender-binding assurance |
| **mTLS private key** | Authenticates TLS Client and proves binding | Rotate certificates/related tokens, inspect PKI/revocation |
| **Backup/DB encryption key** | Protects data at rest | Assess whether backups or dumps could be read |

**Non-exportable keys curb raw private key exfiltration yet do not stop Sign API abuse** if a compromised AS holds key-use rights. Track **who/how often `Sign` is called**, alert on abnormal signing patterns, enforce policy approvals for sensitive key use, and maintain separate IAM.

### Rotation Must Happen on a Clean Environment

A vital recovery principle: **never generate new keys and hand them to the same attacker-controlled AS runtime** and consider yourself recovered. Eradicate persistence, replace compromised workloads/credentials, and grant new key permissions only to vetted clean environments.

With opaque tokens stored as **one-way HMAC digests**, digests for old tokens cannot be recomputed under a new key from old digests alone. Rotation plans may temporarily keep v1 keys in controlled verification zones, reissue tokens, or revoke old tokens per risk. When a key suffers severe compromise, **never prioritize compatibility at all costs** if integrity cannot be guaranteed.

## 19. Introspection Endpoint: Authenticating RSs While Protecting Integrity

A typical introspection request:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example_opaque_access&token_type_hint=access_token
```

Per **RFC 7662**:

- `active` indicates whether the token is active in the AS/caller context.
- `active:false` is info the RS must use to deny; the AS need not explain why.
- Other fields like `scope`, `client_id`, `sub`, `aud`, `iss`, `exp` are spec-optional yet may be contract-mandatory.
- Endpoints must authenticate/authorize callers and never disclose arbitrary token metadata.

**Yet when the AS is controlled**, an HTTP 200 with `active:true` can be false data. RS protection requires:

1. Querying only **configured trusted issuers/endpoints** over verified TLS.
2. Checking full contract data; never “inferring” missing audiences/scopes.
3. Managing **issuer trust state** outside the suspected AS zone so risky issuers/Clients/routes can be suspended.
4. Never treating a **repeated introspection response from the same AS** as fresh independent proof.
5. Authenticated **incident communication and revocation/invalidation** channels to RS/gateway.

An RS may lack data to judge whether a token was issued under a legitimate grant when the AS is compromised. When trust is lost, **suspending token acceptance for that issuer** may be required despite availability impact.

## 20. Introspection Caching: Mitigates or Prolongs Impact Depending on Design

RSs commonly cache positive introspection metadata to offload the AS. During AS compromise, caches cut both ways:

- **Pre-incident**: short-lived valid snapshots help RSs keep verifying already-checked tokens, yet **cannot assure safety if policies require fresh revocation state**.
- **During incident**: AS may return fake `active:true`; RS caches may **retain forged responses** until TTL expires.
- **During recovery**: without clearing caches/bumping trust epochs, RSs may continue accepting metadata minted during the compromise window.

```text
positive_ttl = min(
    configured_max_positive_ttl,
    remaining_token_lifetime_if_known,
    revocation_staleness_budget,
    other_security_limits
)
```

**Never extend TTL when introspection errors**. Nor should a prior positive cache entry from the AS serve as proof to **override an issuer suspension order** from an independent security control plane.

### Partitioning Cache by Trust Context

Cache keys should include **internal token fingerprint/HMAC + issuer + RS identity + tenant + policy/trust epoch** whenever those dimensions affect decisions. If the organization suspends an issuer or increments `trust_epoch`, RSs can **invalidate or ignore old snapshots**.

Trust policy changes require protected propagation paths. **Tokens not individually revoked may still require rejection** when the issuing source is no longer trusted.

## 21. RS Must Fail Closed When Issuer Compromise Is Suspected

Unlike normal outages, the question here is not only **can the AS respond?** but **is the AS still trustworthy?**

| State | Appropriate RS Behavior |
| --- | --- |
| Trusted AS, token `active:true`, complete metadata | Proceed with audience, scope, binding, and permission checks |
| Token `active:false` | Reject |
| AS timeout, cache no longer valid | Deny access; return appropriate service error |
| Introspection missing mandatory metadata | Never default to token having sufficient rights |
| Issuer marked **SUSPENDED** by control plane | Reject issuer tokens per policy even if prior cache still has TTL |
| Issuer in **RECOVERY** with unvetted keys/trust | Do not auto-accept merely because endpoint returns HTTP 200 |
| Issuer **RE-TRUSTED** via procedure | Accept only tokens/keys/epochs permitted by updated policy |

Not every API needs the exact same response code. Genuinely invalid tokens may receive `401`. If an RS cannot verify due to infrastructure faults or temporary issuer suspension, `503` or contract service messages may fit better. **HTTP responses are operational details; the security invariant is never granting access without trusted evidence.**

### Avoid Automatically “Falling Back” to Less-Trusted Sources

If the primary issuer is suspected, **never fall back to unconfigured secondary introspection endpoints or replicas in the same trust domain** and assume independent verification. Failover helps only once **trust and state consistency** are validated.

## 22. RS Architecture with a Trust Gate Independent of Introspection

An additional defense pattern is an **issuer trust registry** managed by a separate security control plane. The registry does not replace the AS; it merely tells RSs **whether tokens from this issuer remain trusted right now**.

```yaml
# Ví dụ chính sách nội bộ, không phải schema OAuth hoặc RFC.
issuer_trust:
  issuer_id: primary-auth
  issuer_url: https://auth.example.test
  state: SUSPENDED
  trust_epoch: 14
  allowed_resource_servers:
    - orders-api
    - billing-api
  emergency_policy:
    deny_new_requests: true
    invalidate_positive_introspection_cache: true
    allow_bearer_fallback: false
```

Logical flow:

```text
1. Xác định issuer theo config/route/trust context đáng tin.
2. Kiểm issuer_trust.state trước khi dùng token/cache.
3. Nếu SUSPENDED -> không cấp quyền.
4. Nếu TRUSTED -> xác minh token qua AS/JWT theo profile.
5. Kiểm audience, scope, sender-binding, exp, object authorization.
6. Nếu policy thay đổi trust_epoch -> invalidate/re-evaluate cache.
```

**Beneficial only if the trust registry is genuinely independent**: AS admins must lack rights to flip `state=TRUSTED`, alter registry URLs, or wipe audits. If AS and registry share one compromised admin role, the independent shield exists only on paper.

Trust registry availability also needs design. When an RS cannot reach the registry, policy may permit a **short-lived, authenticated cached trust snapshot** per service needs; never treat a missing config as `TRUSTED`. Sensitive APIs generally fail closed when trust state cannot be determined.

## 23. RS Pseudocode: Locking Out an Issuer Upon Lost Trust

Node.js **pseudocode** example for middleware with an independent trust gate. `loadTrustedIssuerPolicy`, `introspectOrVerify`, and `authorizeObject` represent vetted services:

```javascript
async function authorizeProtectedRequest(request, deps) {
  const presented = deps.readAuthorizationHeader(request);
  if (!presented?.token) {
    return { allowed: false, status: 401, reason: "missing_token" };
  }

  // Issuer được xác định từ cấu hình RS và route/client contract,
  // KHÔNG lấy trực tiếp từ một header do caller tự đặt.
  const issuerId = deps.resolveExpectedIssuer(request);
  const trust = await deps.loadTrustedIssuerPolicy(issuerId);

  if (!trust || trust.state !== "TRUSTED") {
    return {
      allowed: false,
      status: 503,
      reason: "issuer_not_trusted"
    };
  }

  const metadata = await deps.introspectOrVerify({
    issuerId,
    token: presented.token,
    trustEpoch: trust.epoch
  });

  if (!metadata || metadata.active !== true) {
    return { allowed: false, status: 401, reason: "invalid_token" };
  }
  if (!deps.issuerMatches(metadata.iss, issuerId) ||
      !deps.audienceMatches(metadata.aud, deps.expectedAudience(request))) {
    return { allowed: false, status: 401, reason: "wrong_token_context" };
  }
  if (!deps.isWithinTokenLifetime(metadata)) {
    return { allowed: false, status: 401, reason: "expired_token" };
  }
  if (!(await deps.senderBindingValid(request, presented, metadata))) {
    return { allowed: false, status: 401, reason: "sender_proof_failed" };
  }
  if (!deps.hasRequiredScope(metadata.scope, request)) {
    return { allowed: false, status: 403, reason: "insufficient_scope" };
  }
  if (!(await deps.authorizeObject(metadata, request))) {
    return { allowed: false, status: 403, reason: "object_forbidden" };
  }

  // Trong môi trường có rủi ro cao, có thể cần kiểm tra trust epoch
  // trước commit hành động nhạy cảm để tránh race với issuer suspension.
  return { allowed: true };
}
```

**Illustrative limitation:** The code does not yet clearly separate **introspection outages** from invalid tokens, nor handle full JWT/DPoP/mTLS, caching, trust-gate races, or business approval steps. In production, unverified errors must return a distinct error class, **never pretending the token was genuinely invalid**.

Where **TOCTOU** exists—a request reads `TRUSTED` and the issuer is suspended before a money-transfer action commits—sensitive applications must define **effective trust check points**, locking/epoch/transaction guards, or abort mechanisms. A boolean checked at request start does not ensure all downstream side effects run under the same trust state.

## 24. Early Signs for Detecting AS Compromise

Signals from the AS must be **cross-checked against independent sources** because attackers can tamper with internal logs:

| Signal | Why It Matters | Cross-Check Source |
| --- | --- | --- |
| Sudden spike in token issuance | Grant abuse, misused signing service | RS traffic, KMS signing logs, client telemetry |
| Tokens with rare or off-policy Client scopes/audiences | Possible privilege minting beyond grants | Independent Client–scope–resource registry |
| Overly long token `exp` | Lifetime policy bypassed | AS baseline, RS observed metadata |
| Refresh grants issuing tokens after grant revocation | State inconsistency or bypass | Revoke audits, RS traffic, DB replication metrics |
| JWT signed with unscheduled `kid` | Unplanned key change | Independent key registry/KMS audits |
| Unexpected JWKS or discovery changes | Altered trust metadata | GitOps/change approvals and verified HTTP snapshots |
| Spike in KMS Sign calls | Signing oracle abuse | AS-independent KMS/HSM logs |
| Introspection returns `active:true` for verified revoked tokens | Manipulation/stale replicas | Revoke commit logs, consistency probes, canary tokens |
| Introspection responses diverge across regions/RSs | Policy drift, caller-targeted manipulation | Cross-region synthetic checks |
| Surge in tokens from inactive Client credentials | Client registration/secret compromise | Client inventory, policy approvals |
| Missing/broken audit chains | Attacker hiding activity | Append-only sink, SIEM, network/KMS logs |
| Out-of-window admin role, deploy, secret, or IAM changes | Persistence or privilege escalation | Identity provider, CI/CD, IAM audits |

**A single indicator does not prove compromise.** Key rotations, autoscaling, marketing events, or AS replica lag also emit signals. Separate **security incidents from operational faults**, yet never use uncertainty as an excuse to blindly keep trusting an issuer showing strong signs of compromise.

## 25. Synthetic Canaries and Introspection Decision Consistency

One way to detect certain failures/tampering is deploying **canary tokens/credentials** in controlled testing:

1. Issue a canary token with known scope/audience and `exp`.
2. Verify RS permits only the matching route/permission.
3. Revoke the canary token via authoritative paths.
4. Observe whether all introspection/RS paths return inactive and stop granting access within the defined budget.
5. Monitor anomalous changes in issuer, metadata, signing keys, and caches.

**Canaries have limits:** If attackers control the AS deeply enough to recognize the canary, they can **answer honestly for canaries while lying for real tokens**. Hence canaries catch certain deviations, **not prove the AS is completely trustworthy**.

Never put raw canary tokens into dashboard labels or give test tokens sensitive production permissions. Tests must be authorized and trigger no risky business transactions.

## 26. Distinguishing Incident Investigation from Emergency Blocking

When AS compromise is suspected, operations must balance **incomplete evidence** against **the risk of continuing to grant access**.

One classification:

| Tier | Description | Initial Response |
| --- | --- | --- |
| **Investigating** | Anomalous telemetry, scope undetermined | Heighten monitoring, preserve evidence, restrict risky admin actions |
| **Suspected control-plane compromise** | Signs of issuance/admin/signing control | Pause sensitive grants/issuers/RS routes per plan, verify via independent sources |
| **Confirmed bounded compromise** | E.g., only a Client secret or read-only DB exposed | Isolate/rotate affected credential, review related tokens |
| **Confirmed AS issuance/introspection compromise** | Token minting/status source controlled | Suspend issuer trust or affected token sets, recover from clean environment |
| **Confirmed signing-key compromise** | JWT key leaked or signing oracle abused | Execute key distrust, token reissuance, and safe verifier rollout |

**Do not auto-revoke entire tenants over a single odd IP**. Yet when evidence shows the token source-of-truth was manipulated by attackers, waiting hours to be “100% certain” can multiply losses.

Organizations need **emergency revoke/suspend authority**, activation criteria, approval paths, and clear rollbacks rehearsed ahead of incidents.

## 27. Response Procedure: Containment, Eradication, Recovery

### Phase 1 — Identify and Contain

1. Activate incident management; scope affected **issuers, tenants, Clients, RSs, workloads, key versions, data stores, and time windows**.
2. Preserve evidence from **independent audit sinks**, IAM/KMS logs, network telemetry, deployment records, and integrity-checked token/grant snapshots.
3. Isolate suspected AS instances, admin sessions, or signing privileges proportionally, planning not to destroy forensic evidence.
4. Temporarily suspend **issuance/refresh/introspection trust** or block issuers at RSs within approved risk bounds.
5. Never allow RSs to keep accepting issuer tokens solely due to **unexpired positive cache TTL** once an issuer suspension order is active.

### Phase 2 — Eradicate Attacker Control

6. Identify entry vector: IAM credentials, AS runtime flaws, supply chain/deployment, DB admin, Client registration, KMS permissions, or secret leaks.
7. Revoke suspected admin sessions/credentials, restrict KMS Sign, isolate workloads, and remove persistence.
8. Restore **code, configs, images, infrastructure, and IAM permissions** from vetted clean sources; inspect build artifacts and deployment pipelines.
9. Decide whether to replace **JWT signing keys, HMAC keys, client secrets, RS introspection credentials, and mTLS certs**.

### Phase 3 — Restore Trusted State

10. Rebuild or re-verify the **token/grant store** using integrity-verified evidence; never treat database dumps from the compromise window as unvarnished truth.
11. Determine **revoke/reissue** scope: tokens minted during the compromise window, refresh families, grants, sessions, and affected Client registrations.
12. Update **issuer trust configs, JWKS/key versions, and cache trust epochs** across all RSs; ensure RSs reject retired keys/tokens.
13. Re-enable issuance/introspection in the clean environment; test fresh tokens, scopes/audiences, bindings, expiration, and revocation.
14. Confirm **end-to-end enforcement** across RSs/regions: old tokens denied, valid new tokens work.
15. Monitor for re-intrusion, publish appropriate postmortems, and handle breach notifications if data was affected.

**Restoring availability does not mean restoring trust.** An endpoint returning traffic again can still serve corrupt metadata if deployments/keys/grant state were not properly re-vetted.

## 28. Revocation and Reissuance Strategy Depends on Compromise Scope

| Confirmed Scope | Potentially Required Actions | What to Avoid |
| --- | --- | --- |
| Only raw access tokens of one Client exposed | Revoke related tokens/grants, plug leak, and reissue | System-wide JWT issuer key rotation when unnecessary without other evidence |
| Refresh token/family exposed | Revoke refresh family/grant, inspect issued access tokens | Revoking only old tokens while attacker's successor stays active |
| Only DB holding digests of random opaque tokens leaked | Investigate metadata/privacy, assess keys/backups and impact | Assuming attackers got raw bearer tokens from digests alone |
| DB write access compromised | Restore token/grant integrity, isolate issuance, audit unauthorized tokens | Trusting current DB without comparative evidence |
| AS introspection logic compromised | Suspend/restrict issuer trust, rebuild runtime and state | Trusting `active:true` from the same compromised AS |
| JWT private key exposed | Distrust key, replace with clean key, handle live JWTs | Publishing new key while RSs trust old key indefinitely |
| AS invoked KMS Sign without authorization | Restrict Sign IAM, audit signed tokens, rotate trust/keys per risk | Assuming non-exportable keys are invulnerable |
| AS admin/CI pipeline compromised | Clean control plane, hunt persistence, re-attest configs/builds | Restarting AS and calling it solved |

**No single “revoke everything” command solves every compromise type**. If attackers retain issuance or signing rights, they can mint fresh tokens. **Remove attacker privileges before or alongside rebuilding the trust source**.

### Dealing with Tokens Issued During AS Compromise

If legitimate tokens cannot be separated from attacker-minted tokens during the compromise window, organizations may need to **invalidate the entire cohort issued in that window** or halt trusting the issuer/key until rebuilt. This carries heavy user and availability impact, yet may be necessary to restore integrity.

## 29. Common Pitfalls During Incident Key Rotation

### 29.1. RS/JWKS Desynchronization

The AS starts issuing JWTs with a new key while some RSs still trust the old key or haven't fetched the new key. If the old key leaked, they may accept forged JWTs; if the new key hasn't propagated, valid tokens fail.

Require **versioned key distribution plans verified at each RS**, plus the ability to isolate issuers while incomplete.

### 29.2. Switching HMAC Keys Breaks Lookup of Old Opaque Tokens

If token state stores `digest_v1 = HMAC(key_v1, raw_token)`, the AS cannot compute `digest_v2` from `digest_v1` alone. Emergency rotation can render old tokens un-lookupable—sometimes an **intentional security choice**, yet never an undocumented accident. Decide whether to **retain old keys temporarily in controlled zones, reissue, or revoke** based on exposure severity.

### 29.3. Leaving Old Admin Sessions Alive

Rotating signing keys without revoking compromised admin sessions or client secrets lets attackers re-request Sign privileges with the new key. **Investigate root cause and persistence before reopening access**.

### 29.4. Ignoring RS Caches

Revoked in the DB while RSs retain `active:true` caches or old keys. Enforce **trust epochs/invalidation/TTL policies** and verify old tokens fail across every RS.

## 30. Privacy and Forensics: Evidence Can Still Leak Sensitive Data

AS compromise investigations gather lots of logs. Forensics itself creates fresh risks if credentials are pasted into tickets or shared buckets.

Keep out of logs/tickets:

- Raw access tokens, refresh tokens, authorization codes, reset tokens.
- Live signed JWTs unnecessarily; full JWTs are also credentials.
- Client secrets, private keys, HMAC keys, KMS credentials, or session cookies.
- Passwords, password verifiers, MFA recovery codes.

Instead, use:

- **Request IDs, correlation IDs, grant references**, and protected **HMAC token fingerprints**;
- **Issuer, RS, Client ID, `kid`/key version**, timestamps, decision reasons;
- Image/config artifact hashes/checksums with chain-of-custody;
- Aggregate counts of anomalous scopes/audiences and access scopes.

Even fingerprints/digests and subject–Client–grant links are sensitive and enable activity correlation. Apply **least privilege, retention, encryption, and access auditing**. Never hand raw credentials to support staff over chat just to reproduce bugs.

## 31. Revocation State, Replication, and Clock Skew During Incidents

Three distinct delay sources:

1. **Revocation commit → AS read visibility:** A replica has not yet seen the revoked grant/token.
2. **AS response → RS cache expiry/invalidation:** RS still holds an `active:true` snapshot.
3. **Wall clock skew:** Nodes evaluate `exp`/`nbf` and timestamps inconsistently.

An enforcement goal can be stated:

```text
SLO:
  Sau khi trust issuer bị SUSPENDED tại control plane
  hoặc revoke token/grant được commit theo điều kiện đã nêu,
  mọi RS trong phạm vi phải ngừng cho phép token bị ảnh hưởng
  trong ngân sách thời gian đã kiểm chứng.
```

However, if an AS replica can serve stale state **indefinitely**, or RSs extend positive caches endlessly on AS timeouts, **no finite SLO can be proven**. Event invalidations lower average lag yet events can drop.

**Never merge “AS revocation” and “RS issuer suspension” into one SLO**: the second is an independent trust control that can stop even tokens not yet marked revoked at the AS.

## 32. HTTP/Errors and UX While Rebuilding Trust

| Observed RS Situation | Assessment | Potentially Appropriate Response |
| --- | --- | --- |
| Token absent | Missing credential | `401` with Bearer challenge if profile uses Bearer |
| Trusted AS returns `active:false` | Token inactive | `401 invalid_token` when appropriate |
| Valid token, missing scope | Insufficient token permissions | `403 insufficient_scope` when appropriate |
| Valid scope, missing object entitlement | Insufficient business permissions | `403` or `404` per policy |
| AS unreachable, cache TTL expired | Cannot verify | `503` or suitable infra error, deny access |
| Issuer suspended for compromise | Token source no longer trusted | Reject; `503` or contract code without exposing incident details |
| DPoP/mTLS proof mismatch | Invalid sender binding | Reject per profile |
| Request exceeds incident rate limit | Traffic throttling | `429` if applicable |

Example response:

```http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
Retry-After: 60
Content-Type: application/json

{"error":"temporarily_unavailable"}
```

This is an **example API contract**, not a mandatory OAuth rule for every RS. If recovery time is unknown, do not invent an arbitrary `Retry-After`.

**Never instruct Clients to hammer refresh retries** while the AS is suspected compromised or the issuer is suspended. Prevent refresh storms, session churn, and error messages leaking internal incident specifics.

## 33. Test Suite for AS Compromise Prevention, Detection, and Response

| Scenario | Permitted Test Method | Expected Result |
| --- | --- | --- |
| Read-only token DB leak | Use synthetic test snapshots containing no real credentials | Cannot recover raw opaque tokens if only strong HMAC/digests are stored |
| AS DB write privilege abuse | Sandbox test with separated IAM roles | Workloads lack write privileges outside their duties |
| Wrong-audience access token | RS gets metadata for valid issuer yet different audience | Reject |
| `active:true` token exceeding independent Client allowlist | Mock AS returning scope violating Client policy | Sensitive routes blocked where allowlist applies |
| Right scope, wrong tenant/object | Test principal lacking data permissions | RS denies via independently deployed policy |
| AS introspection returns `active:false` | Request hits RS | RS rejects despite prior successful caches/requests |
| AS introspection missing contract `iss`/`aud` | Send response missing mandatory fields | RS rejects without guessing |
| Issuer `SUSPENDED` | Update valid trust control plane | RS refuses to pass requests using stale positive cache |
| Attacker tries spoofing `issuer.trusted` event | Send unauthorized event in test | Control plane rejects and audits |
| Out-of-approval JWKS change | Simulate unplanned key rollout | Alerts fire and unapproved keys are not auto-trusted |
| Signing key disabled | Verifier/RS receives JWT signed by old key | Rejected within key-distrust scope |
| Unusual KMS Sign burst | Synthetic telemetry test | Independent source fires security alert |
| AS admin tries deleting audits | Check audit roles and retention | Denied; history stays intact |
| Secret manager unavailable | AS cannot retrieve keys/credentials | Does not mint tokens or return fake `active:true` |
| AS trust registry outage | RS cannot read latest trust status | Bounded policy fallback; never defaults to trusted |
| DPoP-bound token missing proof | Request carries token only | RS rejects |
| Attacker holds token and own DPoP key minted by rogue AS | Simulate AS trust compromise in test | Evaluate issuer suspension/independent policies, not DPoP alone |
| Refresh token reused post-rotation | AS family still active | Reuse detection and policy-driven revocation of active successor |
| Opaque token revoked while RS cache positive | Revoke and test all RSs | Enforced within approved budget |
| Stale AS replica | One replica returns old state | Consistency policy maintains SLO |
| Clock skew | Skew RS clock in tests | Never resurrects expired tokens or revoked trust |
| Multi-issuer sharing `sub` | Token from another issuer | Never mixes principals/permissions |
| Recovery key v2 | Clean AS issues new tokens, RS updates trust | New tokens work; old tokens blocked per decision |
| Key swap while attacker keeps admin privilege | Drill checking old IAM/sessions | Do not declare recovered while persistence remains |
| Audit/log redaction | Run issuance/introspection/revoke/recovery tests | Zero raw bearers, refreshes, or secrets saved |
| Canary revoked token | Revoke synthetic token | RSs stop accepting within SLO |
| Tabletop response | Drill assuming AS RCE + key compromise | Clear owners, isolation commands, recovery gates, and verification |

**Never run destructive tests or use production credentials outside authorized scope.** Tests should use simulated issuers/RSs/stores, vetted contracts, and non-sensitive data. In this lesson, testing **proves defensive properties**, not AS exploitation guides.

## 34. Case Study: Order and Payment API Providers Sharing One Issuer

Suppose an architecture:

- **`auth.example.test`** is the AS issuing **opaque access tokens** for `orders-api` and `billing-api`.
- **`orders-api`** needs only `orders.read`; **`billing-api`** includes `billing.refund`.
- RSs call introspection with a 15-second max positive cache.
- AS has a token store, signs JWTs for certain other Clients, and uses KMS.
- Security team maintains an **issuer trust registry** and an independent audit sink.

### Phase A — Anomalous Signals

A spike in `billing.refund` and token issuance for rare Clients occurs alongside after-hours KMS `Sign` spikes. Unclear yet whether this is a bug, new deploy, or compromise.

Operations:

1. Cross-check **independent KMS audits** against deployment approvals.
2. Inspect approved Client registrations and grant entitlements.
3. Identify relevant tokens/issuers/key versions, **logging no raw tokens**.
4. Review which refund requests RSs recorded; never treat `active:true` as sufficient proof.

### Phase B — Confirmed Compromised AS Issuance

Discovered an admin credential was abused to alter token issuance policies; multiple `billing.refund` tokens were minted out-of-band. Because the source-of-truth was compromised, **revoking a few named tokens is insufficient**.

The security control plane flips the issuer to **SUSPENDED** for sensitive RSs. RSs stop accepting tokens from the issuer per policy, overriding warm positive introspection caches. Service disruption occurs, yet trust in a compromised AS is not traded for uptime.

### Phase C — Containment and Recovery

Recovery team:

- Disables compromised admin credentials and IAM, hunts deployment persistence.
- Spins up a clean AS environment with least-privilege KMS/DB rights and independent auditing.
- Assesses affected tokens/grants/JWT signing keys.
- Revokes/reissues tokens or issuer keys per decided scope.
- Updates RS trust policies, cache epochs, JWKS, and tests APIs.
- Measures old tokens failing across every RS and checks transactional business authorization.

### Why Were DPoP/mTLS Insufficient Alone?

If an attacker merely copies a **DPoP-bound token**, lacking the private key allows RSs to block them. Yet here the attacker can **mint fresh tokens bound to keys/certificates the attacker controls**. If RSs trust the AS without independent trust/issuer policies, sender bindings still pass technically. Thus **isolating the issuer and rebuilding issuance paths** are essential.

### Why Is Object-Level Authorization Still Needed?

A `billing.refund` token should not refund any arbitrary transaction. The billing service can enforce **approval workflows, limits, and transaction links**. However, if actor identity evidence comes from the compromised AS, determine which rules are truly independent and add out-of-AS checks for high-risk actions.

## 35. Threat Model Design Exercise for a Real System

Design a SaaS system with:

- One AS managing 100 OAuth Clients;
- Multiple RSs across three regions using opaque introspection;
- One internal RS using offline JWT validation;
- DPoP for mobile, mTLS for service-to-service;
- KMS signing JWTs, token-state database, and audit sink.

### Assumed Condition

The security team discovers an AS service account may have leaked, **without yet knowing whether it has read-only DB rights, token-write rights, or KMS Sign rights**.

Requirements:

1. Build a **permission matrix for each AS workload/role** to bound blast radius.
2. Draw **trust boundaries** across AS, DB, KMS, RS, audit, and issuer registry.
3. Distinguish effects on **opaque token introspection** vs. **local JWT verification**.
4. Specify when DPoP/mTLS still helps and when it does not.
5. Define **issuer suspension triggers**, RS config update paths, and approval owners.
6. Scope revocation/reissuance for tokens, refresh families, and Client credentials.
7. Design **key/secret rotation** after persistence is eradicated.
8. Define **end-to-end tests** verifying RSs reject unauthorized tokens.
9. Set SLOs for **suspension propagation** and **revocation enforcement**.
10. Assess availability, affected user data, and notification plans.

### Analysis Table Template

| Assumed Attacker Capability | Controls Still Trusted | What Must Be Verified | Priority Response |
| --- | --- | --- | --- |
| Read-only DB | RS configs, KMS if unexposed, token HMAC digests | Are raw tokens/secrets in DB or logs? | Secure DB, privacy, key exposure assessment |
| DB write | Independent KMS/RS policies if privileges separated | Were token/grant rows altered/forged? | Isolate DB writes, restore integrity, revoke |
| Introspection process control | RS issuer registry, partial business policies | Which responses were manipulated? | Suspend issuer, rebuild AS |
| Signing oracle abuse | KMS audits, independent key registry if present | Which JWTs were signed unauthorized? | Cut Sign privileges, rotate keys/trust |
| Full AS admin/CI compromise | Independent audits, RS security control plane if truly separate | Which persistence/keys/state/registrations changed? | Isolate issuer, clean rebuild, reissue |

A strong design explicitly states **what remains unknowable** under AS compromise and **where to fail closed**. Never substitute assertions like “we encrypted tokens so we're safe” for that analysis.

## 36. Common Misconceptions

1. **“Opaque tokens cannot be forged because payloads aren't readable.”** False: a compromised AS can insert token state or return fake introspection.
2. **“Introspection always catches fake tokens, even if the AS is compromised.”** False: the attacker may control the answers.
3. **“HTTPS from the official AS proves tokens were validly issued.”** False: TLS authenticates endpoints, not uncompromised backend logic.
4. **“If the database stores only HMAC digests, DB write rights aren't dangerous.”** False: metadata/grant integrity can still be tampered with.
5. **“Valid JWT signatures mean no need to worry about signing key compromise.”** False: exposed signing keys mint valid signatures on fake tokens.
6. **“Non-exportable HSM keys make signing oracle abuse impossible.”** False: compromised Sign API access remains dangerous.
7. **“DPoP/mTLS stops the AS from minting new tokens for attackers.”** No: a compromised AS can bind fresh tokens to attacker keys.
8. **“Scope/audience in introspection equals an independent policy.”** Not if the metadata source itself is compromised.
9. **“Object authorization is always safe even with fake `sub` from AS.”** Not completely; input identities may be spoofed.
10. **“Increasing cache TTL keeps RSs safe during AS compromise.”** No: it prolongs bad decisions and revocation lag.
11. **“Deleting refresh tokens suffices while attackers keep issuance rights.”** False: attackers can mint fresh tokens directly.
12. **“Rotating signing keys inside a compromised runtime equals recovery.”** False: eradicate persistence and key-use privileges first.
13. **“Issuer-returned JWKS can always auto-update safely without review.”** Not when issuer metadata is an attack surface.
14. **“Audit logs inside the same AS DB prove independence.”** Not if AS admins can alter/delete them.
15. **“One strange IP alert proves full AS compromise.”** No: classify evidence and capabilities properly.
16. **“Issuer is SUSPENDED yet RSs can keep using warm positive caches.”** Not when emergency policy demands issuer suspension.
17. **“Fail closed means every failure returns 401 `invalid_token`.”** False: trust/outage failures may warrant other service codes.
18. **“All issuers/tenants must halt over one leaked Client secret.”** Not by default; bound the blast radius.
19. **“Same `sub` across two issuers means the same user.”** False: identities belong to issuer/trust domains.
20. **“Revoke commit at AS equals when RSs stop allowing.”** False: caches, replicas, and propagation still take time.
21. **“Investigation is impossible without logging raw bearer tokens.”** False: request IDs, HMAC fingerprints, and audit metadata fit far better.
22. **“Endpoint returning HTTP 200 again means trust is restored.”** False: verify state, keys, policies, and persistence eradication.

## 37. Self-Check Questions

1. Why does AS compromise differ from a single leaked access token?
2. List four distinct compromise tiers and privileges that cannot be assumed from each tier.
3. Which AS assets directly affect issuance, introspection, and revocation?
4. Which scenarios does hashing/HMACing opaque tokens at rest protect against, and which does it not?
5. Why is `active:true` over TLS insufficient proof of valid token issuance when the AS is compromised?
6. How does JWT signing key compromise differ from opaque token state tampering?
7. Why can non-exportable HSM keys still be abused via the `Sign` API?
8. In what cases do DPoP/mTLS stop an attacker holding only a raw token?
9. If the AS issues a new token bound to an attacker's key, can sender-constraining block that token alone?
10. Which policies can an RS enforce more independently of the AS, and what limit arises if `sub`/scope from the AS are forged?
11. When must an issuer be flipped to `SUSPENDED` instead of revoking a single token?
12. How must a trust registry be governed to remain genuinely independent of the AS?
13. Why is an AS replica or secondary endpoint in the same trust domain not necessarily independent evidence?
14. What must a JWT verifier do regarding compromised old keys and unexpired JWTs?
15. Why can rotating the HMAC key for opaque tokens make old tokens un-lookupable?
16. Which events from KMS, IAM, CI/CD, RS, and audit sinks help detect persistence?
17. When revoking tokens, which timeframe must be measured to confirm all RSs block them?
18. How can clock skew and replication lag mask or mimic AS compromise signals?
19. Why separate HTTP `401` for invalid tokens from `503` for verification failure?
20. In a tabletop exercise, who holds authority to suspend an issuer and who authorizes re-trust?
21. If an attacker obtains only one Client's secret, how do you bound revocation scope?
22. Why can audit/ticket data inadvertently leak additional tokens during response?
23. Describe the transition from **confirmed compromise** to **re-trusted issuer** with required evidence.
24. If both `billing-api` and `orders-api` trust one issuer, which controls limit impact on the high-risk API?

**Remember:** **Authorization Server compromise is an incident at the trust root issuing and verifying OAuth tokens**, not merely losing a single bearer credential. With **opaque access tokens**, an attacker with enough AS privileges can **mint forged tokens, alter grants/state, or return false introspection `active:true`**; with **JWTs**, compromised signing keys or `Sign` privileges strip valid signatures of **legitimate authorization** meaning. Classify **compromise tiers**, separate **issuer, Client, KMS, token store, and RS trust boundaries**, minimize privileges, protect independent audits, and maintain **scope/audience/object authorization**. **DPoP/mTLS** stops isolated token copying yet cannot save an AS empowered to issue tokens to attackers. Once trust is lost, **isolate the source, block issuers/tokens by scope, eradicate persistence, rotate keys in clean environments, revoke/reissue appropriately, invalidate caches, and verify enforcement across all RSs**. **Never restore access by continuing to blindly trust a freshly compromised verification source.**
