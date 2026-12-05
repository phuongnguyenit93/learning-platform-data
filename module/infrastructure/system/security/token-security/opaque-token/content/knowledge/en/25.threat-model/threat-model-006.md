# Client Compromise

In OAuth 2.0, **client compromise** is a situation where an unauthorized party **gains control over or sufficient influence over an OAuth client**, such as a browser application injected with malicious JavaScript, a mobile device infected with malware, a backend server with leaked credentials, or an attacker-controlled workload. At that point, the problem goes beyond **a stolen access token**: the attacker can also use the current session, send requests on behalf of the client, extract refresh tokens, trigger DPoP proof signing, or initiate protocol-valid transactions against the user's intent.

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, we focus on **opaque access tokens** issued by an Authorization Server (AS), verified by **Resource Servers (RS)** via **token introspection**, and bounded by **scope, audience, expiry, revocation, and caching**. Client compromise is a **threat modeling** challenge: identifying assets to protect, trust boundaries, attacker capabilities, attack paths, impacts, and which controls **do or do not** still hold after a client is compromised.

> **Key Conclusion:** **No token format can on its own rescue a client completely controlled by an attacker.** Opaque tokens force RSs to fetch state from the AS, yet do not prevent an adversary from using an extracted bearer secret. DPoP/mTLS restricts **standalone token copying**, yet if an attacker can drive the client to sign proofs or use private keys, requests can still look valid at the cryptographic layer. **Prevention, impact containment, detection, revocation, and recovery** must operate together.

## 1. Defining the Scope and Assets of the Threat Model

A threat model must state **what system is being protected** before picking defenses.

| Asset | Owner / Location | Why It Is Valuable to Attackers |
| --- | --- | --- |
| **Opaque access token** | Client holds raw token; AS holds state/metadata | Can call APIs if Bearer, unexpired, and accepted by RS |
| **Refresh token and token family** | Permitted clients hold it; AS manages state and usage history | Can mint multiple fresh access tokens if anti-replay is missing |
| **Client authentication credential** | Confidential client, secret manager/PKI | Can impersonate client at token endpoint within grant/policy |
| **DPoP/mTLS private key** | Keystore, HSM, or workload key store | Can create proofs/handshakes to use sender-constrained tokens |
| **Session cookie** | Browser/BFF and session store | Can hijack sessions or trigger actions if web boundaries are weak |
| **Authorization grant/consent** | AS | Underlying permission governing which tokens the client can request |
| **Business data and operations** | RS, application database | Reading sensitive data, altering orders, fraudulent transactions |
| **Introspection and audit events** | AS, RS, logging pipeline | Probing token states, hiding behavior, or disrupting investigations |

**The most critical asset is not always the token string**, but rather **resource access rights** and **the ability to keep minting credentials**. If a client is controlled long enough to complete valid transactions, later token revocation **does not automatically reverse a committed transaction**.

### Lesson Assumptions

- AS is the authoritative source for issuance/active state, token store, and authorization grants.
- RS validates opaque access tokens via introspection (RFC 7662) or trusted unexpired caches.
- Access tokens carry **bounded audience and scope**, explicit lifetimes, and revocation paths.
- Clients can be **public** (SPA/mobile) or **confidential** (backend/BFF).
- Attackers **do not by default control the AS, RS, or entire infrastructure**. If an attacker has compromised the AS/token store or AS private signing keys, that is a separate threat model with a broader scope.

## 2. Trust Boundaries in the OAuth 2.0 Flow

```mermaid
flowchart LR
    subgraph Z1["Thiết bị / trình duyệt / workload client"]
        APP["OAuth client"]
        TOK["Access/refresh token và key"]
        APP --- TOK
    end
    subgraph Z2["Authorization Server trust boundary"]
        AS["Token endpoint + grant policy"]
        STORE["Opaque token store + revocation"]
        AS --- STORE
    end
    subgraph Z3["Resource Server trust boundary"]
        RS["Protected API"]
        DATA["Business data + authorization"]
        RS --- DATA
    end
    subgraph Z4["Observability boundary"]
        LOG["Log / trace / audit"]
    end
    APP -->|"Grant, client auth, PKCE, DPoP/mTLS"| AS
    AS -->|"Opaque access token"| APP
    APP -->|"Authorization: Bearer hoặc DPoP"| RS
    RS -->|"Introspection có xác thực"| AS
    APP -.->|"Dữ liệu có thể bị log"| LOG
    RS -.->|"Request/decision logs"| LOG
    AS -.->|"Issuance/revocation events"| LOG
```

**Boundaries to verify:**

1. **Client → AS:** is the client authenticated properly per its type (public/confidential), grant, PKCE, redirect URI, scope/audience, and token binding?
2. **Client → RS:** can an attacker present leaked tokens or drive the client to issue valid requests?
3. **RS → AS:** is the introspection caller authenticated, metadata disclosure restricted, and the result protected?
4. **AS → token store:** are token/grant commits and revocations consistent across nodes, shards, and replicas?
5. **All components → observability:** are logs/traces/analytics capturing raw tokens, refresh tokens, client secrets, or DPoP proofs?

**Fundamental mistake:** treating the client as permanently trusted merely because it is an app “built by the company”. Client code on a user's device can be inspected or modified; backends can be breached via supply chain, runtime flaws, or leaked secrets. **The RS must always enforce server-side policies**.

## 3. Defining Specifically What “Attacker Controls Client” Means

Avoid using a generic label **compromised** to over-infer attacker capabilities:

| Level of Control | Example | What Attacker Can Do | Remaining Limits |
| --- | --- | --- | --- |
| **Holds copy of access token only** | URL/log/clipboard leak | Replay Bearer token while valid | Does not automatically hold refresh token/private key |
| **Holds refresh token** | Browser storage or app data extracted | Request fresh access tokens if AS accepts refresh | Rotation, sender constraints, grant revocation can block |
| **Executes same-origin JavaScript** | XSS, injected frontend dependency | Read JS-accessible tokens, send requests, drive UI, and possibly invoke WebCrypto keys | HttpOnly cookies/BFF reduce **token exfiltration**, yet do not block all in-session actions |
| **Controls mobile process** | Malware/hooking on device | Read memory, call APIs, ask keystore to sign | Hardware keys may be non-exportable, yet process can still use them |
| **Controls backend workload** | Compromised container/host or CI secret leak | Read env/secrets, call token endpoint, use mTLS keys | Workload IAM, KMS/HSM, network segmentation limit reach |
| **Holds sender-constrained token private key** | Exposed key file or secret backup | Mint DPoP proofs/mTLS handshakes to use tokens | Still needs active token, scope/audience, and data rights |
| **Full device and account control** | Session, keys, and user context all taken over | Almost fully act on user's behalf within account | Server-side authorization, risk scoring, and transaction controls still matter |

The model must state **duration of control**, plus capabilities to **read**, **write**, **send requests**, **read secrets**, **sign with non-exportable keys**, and **start new sessions**. Only then can you evaluate which scenarios a control like DPoP actually reduces.

## 4. Attack Tree: Goals During Client Compromise

```mermaid
flowchart TD
    ROOT["Mục tiêu: lạm dụng quyền OAuth của client"]
    ROOT --> EX["Đánh cắp credential"]
    ROOT --> USE["Dùng client đang bị điều khiển"]
    ROOT --> PERSIST["Duy trì quyền truy cập"]
    ROOT --> HIDE["Che giấu hành vi"]
    EX --> AT["Lộ access token từ log/storage/memory"]
    EX --> RT["Lộ refresh token"]
    EX --> CK["Lộ client secret hoặc PoP private key"]
    USE --> UI["Script độc hại gửi API request"]
    USE --> SIGN["Điều khiển client ký DPoP proof"]
    USE --> OP["Thực hiện thao tác nghiệp vụ sai mục đích"]
    PERSIST --> REFR["Refresh/rotation/re-authorization"]
    PERSIST --> SESS["Giữ session, thiết bị hoặc workload"]
    HIDE --> NOISE["Làm nhiễu log/telemetry"]
    HIDE --> LOW["Tận dụng scope/audience đã cấp"]
```

This is a **defensive goal tree**, not a mandatory attack sequence. An attacker can follow multiple branches; **blocking one branch does not make the client safe**. For example, keeping tokens in a BFF reduces the “steal access token from JavaScript” branch, yet malicious scripts in the browser can still call the BFF as the user while the session is valid.

### Assets and Controls per Branch

| Branch | Key Controls | Residual Considerations |
| --- | --- | --- |
| Access token exposure | Keep tokens out of URLs/logs, short TTL, narrow scope/audience, PoP | If client also holds the key, PoP no longer suffices |
| Refresh token exposure | Refresh rotation or sender constraint, reuse detection, grant revocation | Races/replay and revocation lag |
| Client secret exposure | Secret manager, workload permissions, rotation, limited client scope | Secrets do not replace user consent/grants |
| Malware using valid app | CSP/XSS controls, session controls, anti-fraud, server-side authz | Requests may look completely valid at the OAuth layer |
| Session persistence | Device/session inventory, revoke family/grant, reauth | UI logout does not automatically invalidate all tokens |
| Log/trace exposure | Redaction, retention, access controls | Previously leaked tokens still require revocation, not just deleting logs |

## 5. Two Cases That Must Be Distinguished: Token Theft vs. On-Client Misuse

### 5.1. Token Theft: Attacker Takes the Credential to Another Environment

The attacker holds **T1** (opaque Bearer token) without controlling the client anymore. If T1 is active, targets `orders-api`, and carries `orders.read`, the attacker can send the Bearer token to the API. Mitigations:

- Keep credentials out of **URI queries**, logs, and analytics; use the `Authorization` header over HTTPS.
- **Least-privilege scope**, per-RS audience, short risk-aligned TTL.
- **Sender-constrained access tokens** (DPoP/mTLS) if private keys can be shielded from the attacker.
- Fast revocation via AS; RS verifies state via introspection/properly TTL-bounded cache.

### 5.2. On-Client Misuse: Attacker Sends Requests from the Controlled Client Itself

The attacker controls JavaScript or a process authorized to use non-exportable keys. They can **call APIs using the logged-in session**, request fresh DPoP proof signing, or drive a BFF to act. In that case:

- **DPoP/mTLS can validate cleanly**, because the key-holding client itself is being misused.
- Tokens may remain `active: true` with matching audience and scope.
- Only **client/runtime hardening, anomaly detection, transaction verification, data policies, rate limits, step-up authentication**, and revoking/locking upon detection mitigate the risk.

**Never promise “turning on DPoP stops XSS from calling APIs”**. DPoP curbs replay of **isolated stolen tokens**, not user intent when the client executes malicious code.

## 6. Opaque Tokens vs. JWTs Under Client Compromise

| Aspect | Opaque Access Token | JWT Access Token |
| --- | --- | --- |
| Can the client directly read scope/audience from the token? | Usually no | Claims in JWT can be read, though claims are trusted only after verification |
| How does the RS verify validity? | AS introspection / protected verification source | Signature, issuer, audience, exp, and profile; optional state/revocation mechanism |
| Can a copied token be replayed? | **Yes** if Bearer and still valid | **Yes** if Bearer and still valid |
| Early revocation | AS can change state and introspection returns `active:false` | Self-verifying tokens do not automatically reflect revocation; needs state/issuance design |
| Does client compromise vanish due to format? | **No** | **No** |
| Can DPoP/mTLS bindings be used? | Yes, metadata supplied by AS over trusted channel | Yes, RS matches binding claim/metadata after verifying token |

An opaque token **is not an encrypted token preventing theft**; opaqueness only means client/RS do not self-interpret contents and **token authority resides at the AS**. High randomness resists token guessing, **not copying already-leaked tokens**.

**Operational advantage for incident response:** with opaque tokens, the AS can reject via introspection after revoking a grant/token, though **RS caching and replication lag still introduce delay**. Never claim revocation is always strictly instantaneous.

## 7. When Refresh Tokens Leak: Longer-Lived Risk Than Access Tokens

**Access tokens** typically have short TTLs. **Refresh tokens** let clients request fresh access tokens at the token endpoint; if stolen, attackers can attempt to maintain access even after an access token expires.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client hợp lệ
    participant AS as Authorization Server
    participant RS as Resource Server
    participant X as Attacker có bản sao refresh R1
    C->>AS: Xin access T1, refresh R1 theo grant
    AS-->>C: T1 + R1
    X->>AS: Thử refresh R1
    AS->>AS: Client auth / binding / rotation / grant state
    alt R1 không đủ bằng chứng hoặc đã consumed
        AS-->>X: Từ chối refresh theo policy
    else R1 vẫn hợp lệ và không bị ràng buộc đủ
        AS-->>X: Có nguy cơ cấp token mới
    end
    C->>RS: Gọi API bằng T1
    RS->>AS: Introspect khi cần
```

Per **RFC 9700 (OAuth 2.0 Security Best Current Practice)**, refresh tokens issued to **public clients** must be protected by **sender-constraining or refresh-token rotation** to detect/prevent replay. Crucial invariants:

1. With single-use rotation, once **R1 → R2 commits**, R1 **must never reactivate** merely to fix retry errors or rollbacks.
2. When consumed R1 is reused, the AS applies its **reuse-detection policy**, potentially revoking the entire token family. The AS often cannot tell for sure whether the later call is a legitimate retry or an attacker.
3. If the client is controlled and the attacker can **use keys or perform refreshes in-process**, sender constraints will not save it alone.
4. Revoking the **authorization grant/family** may be required; revoking only access token T1 while leaving R2 valid lets T2 be minted.
5. Revoking client secrets or logging out in the UI **does not automatically** revoke all issued access/refresh tokens; explicit policies are needed.

### Race Between Client and Attacker

If both submit R1 concurrently, the AS needs transactions/compare-and-swap so it **never issues two active refresh successors**. Never use unlocked `GET status` then `UPDATE`, as races let both requests pass. Across multi-region/sharded setups, token family consistency is a security requirement, not just data optimization.

## 8. Exposed Client Authentication Credentials Differ from Exposed Access Tokens

For a **confidential client**, the AS may use `client_secret_basic`, `private_key_jwt`, or mTLS to authenticate the client at the token endpoint. If an attacker steals this credential:

- The attacker can **prove client identity**, yet **does not automatically acquire every authorization grant** or data access of every user.
- If the client uses the **Client Credentials grant**, the attacker can request tokens within **permitted scopes/audiences** unless other policies block it.
- If only the client secret of an Authorization Code web app is stolen, the attacker still needs valid grant artifacts per flow; a client secret **does not automatically become every user's access token**.
- If the attacker acquires both the secret **and a refresh token**, risk rises substantially as they can mint new tokens in that grant context.

**Never embed client secrets in SPA JavaScript or publicly distributed mobile apps** and call them confidential clients. Public clients cannot keep shared secrets away from users or attackers inspecting app packages. Authorization Code + **PKCE** (RFC 7636) is an important defense layer, yet **PKCE does not protect access tokens sitting inside an already-compromised client**.

| Compromised Credential | Response Decision Typically Needed |
| --- | --- |
| Access token T1 | Revoke T1 and assess access across T1's audience/scope |
| Refresh token R1 | Revoke family/grant per policy; investigate replay; reauthorization may be needed |
| Client secret S1 | Rotate/disable S1; audit grants/tokens issued during suspected exposure window |
| DPoP private key K1 | Revoke tokens bound to K1, issue new key and tokens; remediate controlled device |
| mTLS certificate/private key | Invalidate credential/cert via PKI, handle bound tokens and workload trust |
| Session cookie | Terminate related sessions, check CSRF/XSS and modified data |

**Do not treat all revocation scopes as identical.** Revoking every token of every client causes needless disruption; revoking only one T1 while R1 stays leaked may be **insufficient**. Scope must follow asset exposure evidence and security requirements.

## 9. PoP Is Not Immune Once the Client Is Compromised

**DPoP (RFC 9449)** binds access tokens to a public key via `cnf.jkt`. The client proves possession with a **DPoP proof JWT** signed by its private key, containing fields such as `htm`, `htu`, `iat`, `jti`, and `ath` when calling an RS. The RS must verify the proof against AS metadata and prevent proof replay.

**mTLS certificate-bound tokens (RFC 8705)** bind tokens to a **client certificate thumbprint** in `cnf["x5t#S256"]`; the RS or trusted ingress must verify the TLS client certificate on the current connection.

| Scenario | Does DPoP/mTLS Help? | Reason |
| --- | --- | --- |
| **Only** T1 leaked via logs | Often **yes** | Attacker lacks private key/valid proof |
| T1 and DPoP private key leaked | **Insufficient** | Attacker can sign fresh proofs |
| XSS in SPA with **non-exportable** WebCrypto key | **Reduces key exfil**, does not block completely | Same-origin script can invoke signing and call APIs |
| Malware controls backend process with TLS key | **Insufficient** | Workload can execute valid mTLS requests |
| Attacker holds an **old DPoP proof** | Can block reuse if replay defense is right | `jti`, `iat`, nonce, and token hash must be checked |
| RS ignores `cnf` and checks only `active:true` | **No** | Sender constraint is neutralized |
| Token active, PoP valid, yet scope insufficient | PoP **does not resolve** | RS must still reject operation |

**Never assume hardware key protection means “every request was approved by the user”.** Hardware-backed keys curb **raw private key extraction**, yet if compromised software still holds rights to **request signatures**, an attacker can abuse the device as a **signing oracle**. Sensitive apps need user presence/transaction confirmation where feasible plus server-side checks.

## 10. Browser Client Compromise: XSS, Dependencies, and Sessions

For **SPAs**, common risk sources include:

- **XSS and DOM injection** letting malicious code run same-origin, accessing everything scripts can reach.
- **Compromised dependencies/packages or third-party scripts**; ads, analytics, or widgets with overly broad privileges.
- **Browser extensions and compromised devices**, beyond what CSP alone can fully defend.
- **Tokens in `localStorage`/`sessionStorage`/JS memory** can be read or leveraged by same-origin code; they differ in persistence yet **are not immune to XSS**.
- **Tokens in URLs** can spread via browser history, referrers, access logs, and analytics; RFC 9700 states clients **must not use URI queries** to pass OAuth access tokens.

### 10.1. Where Should Tokens Live with a Browser Involved?

| Model | Benefit | Limitation When Browser Is Compromised |
| --- | --- | --- |
| **SPA keeps tokens in JavaScript memory** | Less persistence than long-term Web Storage | XSS can still read/use tokens while scripts run |
| **SPA stores tokens in Web Storage** | Convenient reuse across reloads | Same-origin XSS can read tokens; persistence widens theft window |
| **BFF keeps access/refresh tokens server-side** | Browser never directly receives raw OAuth tokens | XSS can call BFF under user's session; session theft and CSRF remain risks |
| **`HttpOnly`/`Secure`/`SameSite` session cookie to BFF** | Prevents JS from reading cookie value directly | Browser still auto-sends cookies; requires CSRF defense, authorization, and XSS mitigation |
| **Non-exportable DPoP key in browser** | Reduces private key exfiltration via standard APIs | Same-origin code can still trigger proof signing during session |

A **BFF (Backend for Frontend)** reduces **OAuth token exposure in browsers** yet is not an “absolute safety wall”. The BFF must protect its server-side token vault/sessions, cookie flags, CSRF tokens or equivalent anti-CSRF mechanisms, origin checks, logout, business authorization, and forged-request defenses.

### 10.2. Defense-in-Depth for SPA/BFF

1. **Reduce XSS vectors:** contextual output encoding, input sanitization, avoiding HTML injection, strict CSP, Trusted Types where suitable.
2. **Control third-party scripts:** minimize dependencies, pin/audit versions, review supply chains, use SRI when applicable.
3. **Never place tokens in URLs or telemetry**; disable HTTP debug dumps capturing `Authorization` headers.
4. **Enforce correct OAuth client type:** public clients use Authorization Code + PKCE; never embed client secrets.
5. **Limit grants/scopes/audiences**, especially for tokens reading sensitive data or mutating state.
6. **Protect BFF sessions** with cookie flags, anti-CSRF, session rotation, logout, and per-route policies.
7. **Guard sensitive actions** with step-up/user confirmation or server-side transaction authorization.

## 11. Native/Mobile Clients: App Packages Are Not Secrets

Mobile apps distributed to users are **public clients** unless using a separately proven confidential authentication architecture. Attackers can:

- Decompile app packages and extract **hardcoded** strings.
- Inspect app runtime on rooted/jailbroken devices or via instrumentation tools.
- Extract data from unencrypted backups.
- Hijack IPC/deep links, WebViews, or misimplemented redirect handling.
- Invoke keystore services to sign proofs if gaining process execution rights.

**Mitigation layers:**

| Goal | Implementation | Limitation |
| --- | --- | --- |
| Avoid exposing long-lived refresh tokens | OS-protected credential storage/keystore, backup exclusions as needed | Compromised devices can still read/use at certain privilege levels |
| No embedded client secrets | Use public client + PKCE | PKCE does not protect refresh tokens post-issuance |
| Curb off-device token replay | DPoP/mTLS where suitable, keys protected in keystore | Malware can ask key to sign if controlling app |
| Ensure OAuth callbacks hit right app | Exact redirect URIs, claimed HTTPS/app links, state, and PKCE | Must check platform/version; never trust arbitrary deep links |
| Minimize permissions | Narrow scope/audience, TTL and refresh policies | Does not replace server-side authorization |
| Recover after device loss | Revoke sessions/refresh families, device inventory | Cache/revocation lag must still be accounted for |

**Device attestation, app integrity, or jailbreak/root detection are risk signals and extra defense layers**, never absolute proof a device is clean. Attestation must be verified **server-side**, protect nonces/challenges, handle unsupported devices gracefully, and never bypass API permission checks.

## 12. Confidential Backend/BFF Clients: Workload and Secret Compromise

A backend with `client_secret_basic`, mTLS, or `private_key_jwt` is typically considered a **confidential client** because infrastructure manages its credentials. Still, if the workload is compromised:

- Attackers can read **environment variables, secret mounts, or runtime configs** if process privileges allow.
- Attackers can **call secret manager/KMS/HSM** via the valid workload identity, even if private keys are non-exportable.
- Attackers can use **refresh tokens or client credentials grants** to mint new tokens with valid scopes/audiences.
- Attackers can drive **outbound API calls** and alter business inputs without exporting tokens externally.
- Attackers can tamper with telemetry, logs, and retry behavior to mask tracks or induce abnormal load.

Defenses should be built **before** an incident:

1. **Distinct workload identities** per service/environment; never share one client secret org-wide.
2. **Least privilege** across secret manager, KMS, containers, CI/CD, IAM, and network so one runtime cannot read another service's credentials.
3. **Bounded grants/scopes/audiences**: `inventory-worker` must not obtain tokens for all tenants/APIs simply upon authenticating.
4. **Short-lived workload credentials**, controlled rotation, credential binding where supported, service-to-service access policies.
5. **Egress restrictions, auditing, and anomaly detection** on token endpoints, introspection, and sensitive APIs.
6. **Immutable deployments, dependency scanning, supply-chain controls**, runtime isolation, drop host/root rights.
7. **Do not confuse service-to-service mTLS with mTLS token binding**: RS must verify `cnf` against the actual certificate.

A service may receive an `orders.read` token for the application itself (Client Credentials) **without representing a user**. If an attacker grabs that credential, the system must enforce dedicated **client permissions** and data access bounds rather than relying on a user session that does not exist in this grant.

## 13. Lateral Spread Across Microservices and Token Forwarding

Once a client is controlled, an attacker can exploit **service chains** if backends forward raw access tokens to other APIs:

```text
Compromised client --> orders-api: Bearer T-orders (aud=orders-api)
orders-api          --> billing-api: Bearer T-orders  # Sai audience
```

**Narrow token audience** curbs credential reuse at `billing-api`. Yet if both RSs check only `active:true` and ignore audience, misconfiguration turns A's token into a credential on B.

If `orders-api` must call `billing-api`, use a **token targeted to audience B**, proper service credentials, or **Token Exchange (RFC 8693)** with AS-approved delegation/actor policies. Never assume “service A is trusted so tokens sent by clients to A can be forwarded to B”.

Even with DPoP-bound tokens, forwarding tokens across boundaries requires designing **who holds the proof signing key, who acts for the user/client, and whether the AS permits delegation**. **Never let service A alter `aud` or scope claims** via headers and treat the result as a new token.

## 14. AS and RS Must Assume Clients Can Send Forged Data

A compromised client freely controls most of the HTTP requests it sends. Therefore, the following carry **zero authoritative authentication value** simply by appearing in a request:

- Self-declared `X-User-ID`, `X-Tenant-ID`, `X-Role`, or `scope`.
- `X-Audience` and `resource` on API requests if used to override AS-issued audiences.
- Self-sent `X-Forwarded-Client-Cert` or certificate text pretending to be mTLS.
- `Host` or `X-Forwarded-Host` used as expected audience/DPoP `htu` outside trusted proxy configs.
- Self-declared `client_id` unverified by AS/RS.
- Unverified `device_id`, IP, User-Agent, or attestation claims.

The RS must:

1. Extract the bearer token from **one permitted source**, typically `Authorization: Bearer` over HTTPS, rejecting query `access_token` per RFC 9700.
2. For opaque tokens, use **authenticated and authorized introspection** or a verified unexpired cache.
3. Verify `active: true`, expected audience **from RS config**, granted scopes, and expiry/revocation state per contract.
4. For sender-constrained tokens, mandate DPoP/mTLS proof **on the current request**.
5. Enforce **object-level authorization** by subject/client/tenant and operation server-side.
6. Never assume the client already checked permissions on the frontend.

**Limitation:** when an attacker controls the client and holds genuinely valid tokens/proofs, the RS may not distinguish bad intent from OAuth data alone. **Business-level** controls beyond token validation are required.

## 15. What Does Introspection Help With—and Fail to Help With—After Client Compromise?

With opaque tokens, the RS typically calls:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_TOrders&token_type_hint=access_token
```

This is an **RS → AS** request; the AS must authenticate callers and withhold token metadata from unauthorized parties.

The AS may return:

```json
{
  "active": true,
  "client_id": "inventory-worker",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999
}
```

If T-orders was revoked:

```json
{"active": false}
```

Under **RFC 7662**, `active` is the core attribute; `aud`, `scope`, `exp`, `cnf`, and other metadata depend on AS/profile/contract. **HTTP 200 on introspection does not prove a token is valid**. The RS must have enough evidence to enforce published policies, rejecting if missing.

**Introspection does not detect “an attacker is holding the token” from token state alone**. When a token is active with matching audience/scope and no sender constraint, the AS treats it as valid regardless of how the presenter got it. Detecting client compromise requires **risk signals, usage monitoring, bindings, session/grant policies, and revocation capability** beyond `active`.

## 16. Caching, Revocation, and Lag After Intrusion Detection

Revoking a token at the AS does not mean every RS immediately rejects requests, due to:

- `active: true` introspection caches at gateway/RS.
- Internal AS token/grant state caches.
- Replication lag of token stores and revocation denylists.
- RSs in other regions failing to receive invalidation events.
- In-flight requests or business operations already committed prior to revocation.

```mermaid
sequenceDiagram
    autonumber
    participant X as Attacker dùng T1
    participant RS as orders-api
    participant AS as Authorization Server
    participant SOC as Security operator
    X->>RS: Bearer T1 trước khi bị phát hiện
    RS->>AS: Introspect T1
    AS-->>RS: active=true
    Note over RS: Cache metadata có TTL
    SOC->>AS: Revoke T1 / refresh family / grant theo phạm vi
    AS->>AS: Commit trạng thái revoked
    X->>RS: Thử dùng lại T1
    Note over RS: Có thể còn cache active trước revoke
    RS-->>X: Quyết định theo TTL/policy còn hạn
    Note over RS: Cache hết hạn hoặc invalidation thành công
    X->>RS: Thử lại T1
    RS->>AS: Introspect lại
    AS-->>RS: active=false
    RS-->>X: 401 invalid_token
```

**Revocation latency** needs an explicit **SLO**: from AS revocation commit until in-scope RSs **stop accepting the credential**. Example cache TTLs of 5–20 seconds **are not universal standards**; financial or sensitive systems may need shorter online/invalidation windows.

**Never turn timeouts into `active:true`**. If the AS is unavailable and no valid unexpired cache exists, the RS **never grants access**; it can return a dependency error such as `503`. Nor must shard/replica errors **be interpreted as the token not being revoked**.

### When the Client Remains Controlled and Holds a Refresh Token

Revoking **T1** while leaving **refresh family F** active can allow T2 to be issued right after T1 is revoked. Once it is known the attacker may hold refresh tokens, consider **revoking the family/grant** and blocking issuance under that grant. If the attacker still controls the session or can re-authenticate, remediate the **root cause of client compromise** instead of issuing fresh credentials into the compromised environment.

## 17. Layered Defenses by Lifecycle Stage

| Stage | Preventive Controls | Value When Client Is Compromised |
| --- | --- | --- |
| **Pre-issuance** | Right public/confidential client type; PKCE; exact redirect match; client auth | Curbs code/token substitution and shared secret exposure |
| **During issuance** | Grant policy, narrow scope/audience, TTL, refresh policy, PoP | Limits privileges and usable window of abused tokens |
| **Client storage** | BFF/token vault, keystore/secret manager, non-exportable keys | Cuts raw token/secret extraction, though not all on-client misuse |
| **Calling RS** | HTTPS, audience/scope, introspection, PoP, object authorization | Rejects mismatched credentials and unauthorized actions |
| **Anomaly detection** | Audits, device/session signals, anomaly detection, risk-based checks | Shortens detection time |
| **Incident response** | Token/grant/family revocation, key rotation, session termination, deployment repair | Cuts persistent access and removes entry points |
| **Post-incident** | Blast radius review, log scrubbing, incident report, regression tests | Prevents recurrence and confirms control effectiveness |

**No single control replaces the whole table.** Moving tokens out of `localStorage` mitigates one threat yet does not fix XSS; DPoP stops standalone token replay yet does not stop malware; introspection enables revocation yet does not replace business authorization.

### Blast-Radius Reduction Principles

- Per-RS **token audiences**, never broad all-API tokens unnecessarily.
- Operation-minimal **scopes**; scope names do not replace per-tenant/record rights.
- **Short token TTLs** where feasible, balanced against token endpoint load and availability.
- **Separate client identities/credentials** per workload and environment.
- Grant/refresh families supporting **targeted revocation by user, client, device, or session**.
- **Forced reauthentication and step-up** paths for sensitive transactions.
- Protect **logs/traces/analytics** as data boundaries, never assuming safety simply because they sit “inside the company”.

## 18. Detecting Client Compromise: Signals and Avoiding Hasty Conclusions

The following are **risk indicators**, not conclusive proof:

| Signal | What It May Suggest | False-Positive Notes / Limits |
| --- | --- | --- |
| Consumed refresh token reused | Replay or duplicate client request | Lost responses / legitimate races also cause reuse |
| Same bearer token from unusual source | Copied token | NAT, roaming, proxies, and IP changes add noise |
| DPoP `jti` reuse or `ath` mismatch | Proof replay or client bug | Clocks/retries/distributed caches can trigger errors |
| Token with `aud` for API A sent to B | Wrong token forwarding or client misuse | SDK misconfiguration may not be an attack |
| Sudden spike in sensitive scopes/routes | Malware calling APIs | Could reflect legitimate business changes |
| Burst in Client Credentials token issuance | Client credential abuse or retry storm | AS dependency blips can drive retries |
| One user with many strange sessions/devices | Account/session compromise | Users swap devices/networks |
| High-rate API data export | Exfiltration or valid job | Must cross-check actor, workload, schedules |
| Old client secret still used post-rotation | Unupdated client or unauthorized use of old credential | Exact cutover timestamps needed |

Combine **multiple signals**: issuer, authenticated client ID, internal grant/session/family IDs, audience/scope, route, timing, error types, and correlation IDs. **Never use a single IP address or User-Agent as sole evidence**.

### Safe Audit Event Example

```json
{
  "event_type": "oauth.suspicious_client_activity",
  "timestamp": "2026-12-05T09:35:00Z",
  "client_id": "inventory-worker",
  "signal": "refresh_token_reuse_detected",
  "grant_ref": "grant-ref-demo-38",
  "family_ref": "family-ref-demo-12",
  "source_category": "unexpected_workload",
  "correlation_id": "req-demo-511",
  "triage_state": "under_review"
}
```

Never record `access_token`, `refresh_token`, `client_secret`, Authorization headers, DPoP JWTs, private keys, or lookup HMACs as **raw values** in audits. Internal identifiers must have access controls and defined retention. Metric labels require low cardinality; **never attach token fingerprints or user IDs** as metric labels.

## 19. Response Runbook When Client Compromise Is Suspected

A response plan must be actionable even before knowing whether the attacker holds **only tokens** or **full client control**:

### Step 1 — Establish Confidence and Scope

Identify client type (SPA/mobile/BFF/backend), issuer, client ID, user/grant/session, device/workload, token family, scope/audience, suspected exposure window, and called APIs. Use **correlation IDs and protected identifiers**; never paste bearer secrets into tickets or chat.

### Step 2 — Contain the Entry Point

- For SPAs: halt serving malicious scripts/dependencies, investigate XSS and affected origins.
- For mobile: assess app/package/runtime, device sessions, keystores, and hijacked sessions.
- For backends: isolate workloads, revoke identities/secrets, restrict egress, and deploy clean images.
- For BFFs: inspect session cookies, backend token vaults, CSRF, and issued requests.

While attackers still control the client, merely **issuing new tokens** hands access right back into the compromised environment.

### Step 3 — Revoke the Right Credentials and Grants

1. Revoke exposed **access tokens** via the corresponding AS mechanism.
2. If refresh tokens/token families are impacted, **revoke the family/grant** and block refreshes/token exchanges.
3. If client secrets/mTLS/DPoP keys leaked, **rotate/disable credentials**, issuing new keys/certs only after client recovery.
4. If accounts/sessions were hijacked, terminate sessions and require re-authentication per policy.
5. Never **resurrect** consumed refresh tokens or revoked tokens during deployment rollbacks.

**RFC 7009** defines the revocation endpoint for **OAuth clients** to ask the AS to revoke tokens. **User-initiated grant revocation** via an account management page is a separate product-designed administrative flow that must authenticate users and check ownership. Never treat frontend logout as automatically revoking all OAuth tokens.

### Step 4 — Confirm Revocation Enforcement at RS

Verify introspection returns `active:false` for test tokens/appropriate identifiers, check cache invalidation, RS cache TTLs, replication lag, and gateway/backend routes. **Never use leaked production tokens to “retest” in uncontrolled channels**; follow authorized investigation procedures.

### Step 5 — Audit Data Accessed

Review activity across each RS: data reads, exports, permission changes, new token minting, committed transactions. Revoking credentials does not undo business actions; **compensating actions**, customer notifications, and legal/operational workflows may be required depending on context.

### Step 6 — Controlled Recovery

Issue new tokens/secrets/keys only after confirming a **clean client or trusted replacement environment**. Monitor rejection/refresh error rates, audit decisions, and update runbooks, tests, and client permissions. Never re-enable compromised credentials just to relieve an outage.

## 20. End-to-End Scenario: SPA Injected with Malicious JavaScript

Suppose `sales-portal` is a **public SPA client** using Authorization Code + PKCE, issued opaque access token T1 with `aud=orders-api`, `scope=orders.read`, 15-minute TTL, and refresh token R1 per AS policy.

| Assumed Timestamp | Event | Security Significance |
| --- | --- | --- |
| **10:00** | User logs in and consents to `orders.read` | AS issues tokens matching grant/audience/scope |
| **10:01** | Frontend dependency receives injected script | Malicious code executes in SPA context |
| **10:02** | Script reads T1 from JS-accessible storage or calls APIs via session | Can be token theft **or** on-client misuse |
| **10:03** | Script sends `GET /orders` with T1 | RS sees valid token while unrevoked and authorized |
| **10:04** | If R1 also leaked, attacker tries refreshing | Rotation/sender constraint/reuse detection governs persistence |
| **10:05** | System detects anomalous requests/refreshes | Evaluate multiple signals, not IP alone |
| **10:06** | Responders stop malicious script, revoke related tokens/families/grants | Do not merely wipe `localStorage` and consider it fixed |
| **10:07** | RS may still hold pre-revocation `active` introspection cache | Lag must stay within SLO; caches must expire/invalidate |
| **10:08 onward** | User logs back in on remediated client | AS issues new grant/tokens if policy allows |

### What If Migrating SPA to BFF?

Raw OAuth tokens can stay server-side and **never be directly exposed to scripts**. This **cuts off one attack branch**, yet malicious scripts can still **call the BFF within the user's session**. Fix XSS, protect BFF sessions, limit permissions, maintain CSRF defenses, and guard sensitive transactions.

### What If Using DPoP?

If the script only copies T1 to another machine **without key K1**, DPoP can block off-client replay. Yet if the script runs same-origin and can invoke WebCrypto key K1 to sign fresh proofs, it can send requests **satisfying PoP**. Therefore **never claim DPoP replaces XSS prevention**.

## 21. Defensive RS Pseudocode: Never Trust Client Self-Assertions

The Python snippet below is **pseudocode** illustrating RS authorization decisions. HTTP, introspection, and PoP verification must use vetted libraries and security infrastructure; **do not deploy this directly as production middleware**.

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str


def authorize_opaque_api_request(request, *, expected_audience):
    # Bearer hoặc DPoP token được lấy từ một nguồn header đã cho phép.
    credential = parse_single_supported_access_token(request)
    if credential is None:
        return Decision(False, "missing_or_malformed_token")

    # Adapter gọi AS được xác thực; có thể dùng cache còn TTL
    # theo issuer, audience/caller và policy revocation.
    metadata = verified_introspection(credential.raw_token)
    if not isinstance(metadata, dict):
        return Decision(False, "verification_unavailable")
    if metadata.get("active") is not True:
        return Decision(False, "invalid_token")

    # expected_audience phải đến từ cấu hình RS, không từ Host/header client.
    if not exact_audience_match(metadata.get("aud"), expected_audience):
        return Decision(False, "wrong_audience")

    # Token sender-constrained phải có cnf/proof hợp lệ trên REQUEST HIỆN TẠI.
    if not sender_binding_policy_satisfied(request, credential, metadata):
        return Decision(False, "invalid_sender_proof")

    if not required_scope_and_object_policy_allow(request, metadata):
        return Decision(False, "insufficient_permission")

    return Decision(True, "allowed")
```

A full implementation must also validate **issuer, `exp`/time policy, grant/client/subject, sender key, token type, multiple Authorization headers, TLS, DPoP `ath/htm/htu/jti/iat`, mTLS certs, nonces, cache integrity, and dependency errors**. `sender_binding_policy_satisfied` must never allow access when `cnf` is missing on a PoP-required endpoint. Client compromise can still make requests pass **every OAuth check**, so the RS also needs rate limits, transaction policies, and anomaly controls.

## 22. Classifying HTTP Errors and Response States

| Scenario | Classification | Common RS/AS Response |
| --- | --- | --- |
| No Bearer credential | Missing API authentication | `401` Bearer challenge |
| Opaque token revoked/expired | `active:false` from AS | `401 invalid_token` |
| Token active but wrong audience | Not intended for RS | Typically `401 invalid_token` |
| Token active but missing scope | Missing operation privilege | `403 insufficient_scope` |
| Token has scope yet user/client lacks record rights | Object-level authorization | `403` or `404` per policy |
| Sender-constrained token lacks valid proof | Fails PoP verification | Reject per scheme/DPoP/mTLS policy |
| AS introspection unavailable, no unexpired cache | Unable to verify token | Deny access, possibly `503` |
| Client refreshes with consumed/revoked R1 | Invalid grant/token | Typically `invalid_grant` at token endpoint |
| Client authentication credential disabled | Cannot authenticate client | `invalid_client` at token endpoint |
| User revoked grant, client keeps requesting tokens | Grant no longer allowed | AS rejects per policy, never reissues old token |

Example of an RS rejecting a revoked access token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Example of a valid token with insufficient permissions:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
```

**Never return details like “token came from a hacked device” or “user X was just revoked” to public callers**. Incident details belong in access-controlled audits. Never log raw tokens or access-token hashes as metric labels.

## 23. Client Compromise Threat Model Test Matrix

| Test | Expected Outcome |
| --- | --- |
| Opaque Bearer token T1 copied before revocation | Threat model recognizes **replay risk** if scope/audience/rights allow |
| Token T1 revoked and AS returns `active:false` | RS rejects |
| RS cached `active:true` before revocation | Revocation lag bounded within TTL/invalidation SLO |
| AS introspection times out, cache expired | RS does not fail open |
| Access token leaked yet DPoP private key stayed unexposed | Attacker cannot satisfy proof with T1 alone |
| XSS controlling app can invoke non-exportable DPoP private key | Threat model does not assume PoP blocks every request |
| DPoP token sent as plain Bearer without proof | RS rejects, no downgrade |
| DPoP proof signed by key differing from `cnf.jkt` | RS rejects |
| Stale proof carrying already-used `jti` | RS rejects replay |
| mTLS token sent without verified TLS client cert | RS rejects |
| Client spoofs `X-Client-Cert` header | Trusted gateway strips/overwrites, backend distrusts |
| SPA embeds hardcoded `client_secret` | Audit flags broken public/confidential design |
| Authorization Code flow omits PKCE when required | AS rejects flow/token exchange |
| Redirect URI modified outside registered list | AS rejects; never sends code/token to wrong redirect |
| Client granted `orders.read` tries `orders.write` | RS rejects insufficient scope |
| Token `aud=orders-api` calls `billing-api` | RS rejects wrong audience |
| Token scope/audience valid, record belongs to another tenant | RS rejects object-level authorization |
| Client sends `X-Role: admin` | RS does not treat it as verified privilege |
| Refresh R1 submitted twice concurrently | AS handles race, triggers reuse handling; never mints two active successors |
| R1 leaked, only T1 revoked | Test proves family/grant handling is needed per threat model |
| Attacker holds Client Credentials client secret | AS issues only permitted scopes/audiences; alerts on anomalies |
| Backend workload controlled while secret stays non-exportable | Threat model considers KMS/HSM signing calls, not just exfil |
| BFF hides tokens from JS yet XSS remains active | Session requests still need authz/step-up and XSS mitigation |
| Client sends token via `?access_token=...` | Policy forbids query tokens; logs and gateway do not leak |
| Compromised frontend dependency patched | Affected sessions/grants/tokens must be handled, not just redeployed |
| User revokes grant, client still tries refreshing | AS blocks issuance from revoked grant |
| Transactions committed before revocation | Business response/compensation handled separately from token revocation |
| AS replica stale post-revocation | Token not accepted past SLO; consistency mechanisms hold |
| Snapshot taken before revocation restored | Replay/reconcile revocations before opening introspection |
| Audits/logs/traces/metrics | Contain no access/refresh tokens, private keys, client secrets, or `Authorization` headers |
| Key compromise and rotation K1 → K2 | Affected K1 tokens handled per policy; no arbitrary rebinding |
| Two POST requests with fresh DPoP proofs yet same side effect | Server enforces separate business idempotency |

**No real attacks on production are needed** to verify these principles. Use approved test environments, synthetic tokens, test clients, and safe scoped testing across AS, RS, gateway, cache, and audits.

## 24. Design Checklist and Self-Check Questions

**Threat model checklist:**

- Distinguish **token theft**, **refresh token exposure**, **client secret/key exposure**, **session hijack**, and **on-client misuse**; never lump all into one risk level.
- Identify **client type**: public SPA/mobile vs. confidential BFF/backend, grant types, and credential storage.
- Define **assets, boundaries, attacker capabilities, entry points, impact, detection, and recovery** per client type.
- AS validates **client auth (if required), PKCE, grant, scope, audience, TTL, refresh policy, and token binding** at issuance.
- Opaque tokens remain **bearer secrets under the Bearer scheme**; never equate hard-to-read payloads with anti-replay.
- RS verifies tokens via **authenticated introspection**, checking `active`, audience, scope, lifetime, revocation, and object authorization.
- With DPoP/mTLS, RS must verify proof/certificate **on every request** and match `cnf` from the AS; never downgrade on error.
- **Public clients hold no trustworthy embedded shared secrets**; BFFs keep tokens server-side where suitable yet still must guard sessions and CSRF.
- Implement **XSS/supply-chain protection** for SPAs, OS keystore/secure storage for mobile, least-privilege workloads/secret managers for backends.
- Distinguish **non-exportable keys** from **keys unusable by a hijacked client**; PoP does not prove user intent.
- **Refresh token rotation or sender constraints** per policy/RFC 9700, with reuse detection, atomicity, and grant/family revocation.
- Tokens carry only **necessary scope and audience**, with server-side data authorization and transaction idempotency for critical operations.
- Maintain **monitoring/risk signals** without deciding from a single IP/UA; audits record no raw credentials.
- Establish **revocation SLOs** covering AS/RS caches, replicas, invalidation, and failover; never fail open on introspection errors.
- Runbooks cover **containment, scoped revocation, key rotation, session termination, RS verification, data investigation, and client recovery**.
- Test **across layers**: leaked tokens, controlled clients, key compromises, refresh reuse, stale caches, wrong audience/scope, BFF/XSS, and AS failures.

### Self-Check Questions

1. Why can an opaque access token still returning `active:true` be abused by an attacker after client compromise?
2. How do “only the token was stolen” and “attacker is running code inside the client” differ for DPoP?
3. If a browser holds a non-exportable WebCrypto key, why can XSS still call APIs?
4. When refresh token R1 is stolen, why is revoking only access token T1 usually insufficient?
5. Why does a public SPA's client secret not carry the same meaning as a confidential backend's secret?
6. Which risks does a BFF reduce, and which risks does it **not solve**, when a browser suffers XSS?
7. Can a client holding a token with `aud=orders-api` and `scope=orders.read` access `billing-api`?
8. Under RFC 7662, does `active:true` mean the user approved the current business request?
9. During an AS outage when the RS cache TTL expires, why can requests not be allowed based on a well-formatted token?
10. If attestation reports a valid device yet an attacker controls the logged-in process, what extra controls are needed?
11. Why does revoking a token not undo already exported data or a committed transaction?
12. Should revocation effectiveness be measured from when the AS writes state or from when the last RS stops accepting the token?

**Remember:** **client compromise** can be **credential leakage** or **attackers driving the controlled client itself**; the two demand distinct defense layers. With opaque tokens, the AS decides and holds state; the RS uses introspection, checks audience/scope/expiry, and enforces object authorization. **PoP, TTL, and refresh rotation curb specific abuse paths**, without proving the client is clean or the user wanted the action. Secure architectures **minimize privilege scope, harden clients and keys, detect anomalies, revoke appropriate grants/token families, bound caches, and prepare device/workload recovery workflows**.

**Standards References:**

- **RFC 6749** — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- **RFC 6750** — *The OAuth 2.0 Authorization Framework: Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- **RFC 7009** — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- **RFC 7636** — *Proof Key for Code Exchange (PKCE)*: https://www.rfc-editor.org/rfc/rfc7636.html
- **RFC 7662** — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- **RFC 8252** — *OAuth 2.0 for Native Apps*: https://www.rfc-editor.org/rfc/rfc8252.html
- **RFC 8693** — *OAuth 2.0 Token Exchange*: https://www.rfc-editor.org/rfc/rfc8693.html
- **RFC 8705** — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- **RFC 9449** — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- **RFC 9700** — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
